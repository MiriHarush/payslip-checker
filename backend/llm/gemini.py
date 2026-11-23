"""Adapter for Google Gemini (google-genai SDK). Reads GEMINI_API_KEY from the environment."""

from google import genai
from google.genai import errors, types
from pydantic import BaseModel

from llm.base import EMBEDDING_DIMENSIONS, MAX_TOOL_STEPS, Tool, run_tool, with_retry


def is_temporary(error: Exception) -> bool:
    """503 "high demand" and 429 "too many requests" pass if we wait."""
    if not isinstance(error, errors.APIError):
        return False
    return isinstance(error, errors.ServerError) or error.code == 429


class GeminiProvider:
    def __init__(self, model: str, embedding_model: str):
        self.model = model
        self.embedding_model = embedding_model
        self._client: genai.Client | None = None

    @property
    def client(self) -> genai.Client:
        # Created on first use, so importing the app doesn't need an API key
        if self._client is None:
            self._client = genai.Client()
        return self._client

    def describe(self) -> str:
        return f"gemini / {self.model}"

    def extract[T: BaseModel](self, text: str, schema: type[T], prompt: str) -> T:
        # response_schema makes Gemini return JSON in exactly our shape;
        # Pydantic checks it again on our side, since a model can still be wrong
        response = with_retry(lambda: self.client.models.generate_content(
            model=self.model,
            contents=text,
            config=types.GenerateContentConfig(
                system_instruction=prompt,
                response_mime_type="application/json",
                response_schema=schema,
                temperature=0,
            ),
        ), is_temporary)
        return schema.model_validate_json(response.text)

    def embed(self, texts: list[str], for_query: bool) -> list[list[float]]:
        # Gemini tunes the vector to its role: a stored document or a search question
        response = with_retry(lambda: self.client.models.embed_content(
            model=self.embedding_model,
            contents=texts,
            config=types.EmbedContentConfig(
                output_dimensionality=EMBEDDING_DIMENSIONS,
                task_type="RETRIEVAL_QUERY" if for_query else "RETRIEVAL_DOCUMENT",
            ),
        ), is_temporary)
        return [embedding.values for embedding in response.embeddings]

    def chat_with_tools(self, question: str, system_prompt: str, tools: list[Tool]) -> tuple[str, list[str]]:
        # The loop: send the conversation -> if the LLM asks for tools, run them and
        # send back the results -> repeat until it answers in plain text
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            tools=[types.Tool(function_declarations=[
                types.FunctionDeclaration(name=t.name, description=t.description, parameters_json_schema=t.parameters)
                for t in tools
            ])],
            temperature=0,
        )
        contents = [types.Content(role="user", parts=[types.Part.from_text(text=question)])]
        tools_used: list[str] = []

        for _ in range(MAX_TOOL_STEPS):
            response = with_retry(lambda: self.client.models.generate_content(
                model=self.model, contents=contents, config=config,
            ), is_temporary)
            if not response.function_calls:
                return response.text, tools_used

            # Keep the LLM's request in the conversation, then add our tools' results
            contents.append(response.candidates[0].content)
            results = []
            for call in response.function_calls:
                tools_used.append(call.name)
                result = run_tool(tools, call.name, call.args or {})
                results.append(types.Part.from_function_response(name=call.name, response={"result": result}))
            contents.append(types.Content(role="user", parts=results))

        raise RuntimeError(f"No answer after {MAX_TOOL_STEPS} tool steps")
