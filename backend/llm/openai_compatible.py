"""Adapter for any API that speaks the OpenAI chat format.

One adapter covers many providers - only the base URL, model and key change:
- OpenAI:               base_url unset,                    key from platform.openai.com
- Ollama (local):       base_url http://host:11434/v1,     no key - nothing leaves the machine
- OpenRouter:           base_url https://openrouter.ai/api/v1  (Claude, Llama, Mistral...)
- LM Studio, vLLM:      their local /v1 address
"""

import json

from openai import APIConnectionError, InternalServerError, OpenAI, RateLimitError
from pydantic import BaseModel

from llm.base import EMBEDDING_DIMENSIONS, MAX_TOOL_STEPS, Tool, run_tool, with_retry


def is_temporary(error: Exception) -> bool:
    """Overload, rate limit, or a server that is still starting (e.g. Ollama loading a model)."""
    return isinstance(error, (RateLimitError, InternalServerError, APIConnectionError))


class OpenAICompatibleProvider:
    def __init__(self, model: str, embedding_model: str, base_url: str | None = None, api_key: str | None = None):
        self.model = model
        self.embedding_model = embedding_model
        self.base_url = base_url
        # Local servers like Ollama ignore the key, but the SDK requires one
        self.client = OpenAI(base_url=base_url, api_key=api_key or "not-needed")

    def describe(self) -> str:
        return f"openai-compatible / {self.model}" + (f" @ {self.base_url}" if self.base_url else "")

    def extract[T: BaseModel](self, text: str, schema: type[T], prompt: str) -> T:
        response = with_retry(lambda: self.client.chat.completions.create(
            model=self.model,
            temperature=0,
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": text},
            ],
            # Ask for JSON in exactly our schema; Pydantic checks it again below
            response_format={
                "type": "json_schema",
                "json_schema": {"name": schema.__name__, "schema": schema.model_json_schema()},
            },
        ), is_temporary)
        return schema.model_validate_json(response.choices[0].message.content)

    def embed(self, texts: list[str], for_query: bool) -> list[list[float]]:
        response = with_retry(lambda: self.client.embeddings.create(
            model=self.embedding_model,
            input=texts,
            dimensions=EMBEDDING_DIMENSIONS,
        ), is_temporary)
        vectors = [item.embedding for item in response.data]

        # Some models ignore `dimensions`. A wrong length would fail later in the
        # database with a confusing error - fail here with a clear one instead.
        if vectors and len(vectors[0]) != EMBEDDING_DIMENSIONS:
            raise ValueError(
                f"{self.embedding_model} returned {len(vectors[0])} dimensions, expected "
                f"{EMBEDDING_DIMENSIONS}. Set EMBEDDING_DIMENSIONS={len(vectors[0])} and re-index."
            )
        return vectors

    def chat_with_tools(self, question: str, system_prompt: str, tools: list[Tool]) -> tuple[str, list[str]]:
        tool_specs = [
            {"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.parameters}}
            for t in tools
        ]
        messages: list[dict] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question},
        ]
        tools_used: list[str] = []

        for _ in range(MAX_TOOL_STEPS):
            response = with_retry(lambda: self.client.chat.completions.create(
                model=self.model, messages=messages, tools=tool_specs, temperature=0,
            ), is_temporary)
            message = response.choices[0].message
            if not message.tool_calls:
                return message.content or "", tools_used

            # Keep the LLM's request in the conversation, then one "tool" message per result
            messages.append(message.model_dump(exclude_none=True))
            for call in message.tool_calls:
                tools_used.append(call.function.name)
                args = json.loads(call.function.arguments or "{}")
                result = run_tool(tools, call.function.name, args)
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": json.dumps(result, ensure_ascii=False),
                })

        raise RuntimeError(f"No answer after {MAX_TOOL_STEPS} tool steps")
