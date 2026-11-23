"""The interface every LLM provider implements - the only thing the app depends on.

The app needs exactly three things from a language model:
- extract:          document text -> a validated Pydantic object (payslip, contract...)
- chat_with_tools:  answer a question, calling our Python tools when needed
- embed:            text -> a vector that represents its meaning (for RAG search)
Each provider (Gemini, OpenAI-compatible...) is an "adapter" that does these three
in its own API's way.
"""

import logging
import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel

logger = logging.getLogger(__name__)

# Length of the embedding vectors. Must match the vector(...) column in db.py -
# changing it means re-creating the chunks table and re-indexing (see docs).
EMBEDDING_DIMENSIONS = int(os.environ.get("EMBEDDING_DIMENSIONS", "768"))

MAX_TOOL_STEPS = 5

# Seconds to wait before each new attempt. Free tiers allow few requests a
# minute, so the later waits are long enough for the minute window to pass.
RETRY_DELAYS = [5, 15, 30, 60]


@dataclass
class Tool:
    """A Python function the LLM may ask us to run (tool calling)."""

    name: str
    description: str  # the LLM reads this to decide when to call the tool
    parameters: dict  # JSON schema of the arguments
    run: Callable[..., object]  # must return something JSON-serializable


class LLMProvider(Protocol):
    """What every provider adapter must offer."""

    def describe(self) -> str:
        """Human-readable name, e.g. "gemini / gemini-3.5-flash-lite"."""
        ...

    def extract[T: BaseModel](self, text: str, schema: type[T], prompt: str) -> T:
        """Turn document text into a validated `schema` object."""
        ...

    def chat_with_tools(self, question: str, system_prompt: str, tools: list[Tool]) -> tuple[str, list[str]]:
        """Answer `question`, running tools as the LLM asks. Returns (answer, tools used)."""
        ...

    def embed(self, texts: list[str], for_query: bool) -> list[list[float]]:
        """One vector of EMBEDDING_DIMENSIONS numbers per text."""
        ...


def with_retry[R](call: Callable[[], R], is_temporary: Callable[[Exception], bool]) -> R:
    """Run an LLM call; on a temporary error (overload, rate limit), wait and try again.

    Each provider says which of its errors are temporary. Permanent errors
    (bad request, wrong API key) are raised at once - trying again won't help.
    """
    for delay in RETRY_DELAYS:
        try:
            return call()
        except Exception as error:
            if not is_temporary(error):
                raise
            logger.warning("LLM busy (%s), retrying in %s seconds", type(error).__name__, delay)
            time.sleep(delay)
    return call()  # last attempt - if it fails, the error goes to the caller


def run_tool(tools: list[Tool], name: str, args: dict) -> object:
    """Run the tool the LLM asked for. A made-up tool name gets an error result, not a crash."""
    for tool in tools:
        if tool.name == name:
            return tool.run(**args)
    return {"error": f"unknown tool: {name}"}
