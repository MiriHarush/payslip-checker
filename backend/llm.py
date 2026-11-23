"""Thin layer over the LLM provider (Google Gemini).

The rest of the app calls the functions here and never imports the Gemini
SDK directly - switching provider means changing only this file.
"""

import logging
import os
import time
from collections.abc import Callable
from dataclasses import dataclass

from google import genai
from google.genai import errors, types

from pydantic import BaseModel

from schemas import AttendanceReport, ContractTerms, Payslip

logger = logging.getLogger(__name__)

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIMENSIONS = 768  # must match vector(768) in db.py

# Shared by every extraction: copy, don't calculate; ignore placeholders
EXTRACTION_RULES = """\
Rules:
- Copy every number exactly as printed. Never calculate, round or guess.
- Personal details were replaced by placeholders such as [NAME_1] or [ID_1].
  Ignore them - they are not part of the data you return.
- Dates as YYYY-MM-DD. Percentages as plain numbers (100% -> 100).
- Numbers without thousands separators (42000.00, not 42,000.00).
"""

PAYSLIP_PROMPT = "You extract data from the text of an Israeli payslip (in Hebrew).\n\n" + EXTRACTION_RULES

ATTENDANCE_PROMPT = (
    "You extract data from the text of an Israeli monthly attendance report (in Hebrew).\n"
    "Return one entry per row of the table, in order. For the absence field: "
    'the note "חופשה" means "vacation", "מחלה" means "sick", and an empty note means null.\n\n'
    + EXTRACTION_RULES
)

CONTRACT_PROMPT = (
    "You extract the employment terms from the text of an Israeli personal employment contract (in Hebrew).\n"
    "annual_vacation_days is per year, monthly_sick_days is per month, and all percents are "
    "plain numbers. If the contract gives no travel allowance, travel_allowance is 0.\n\n"
    + EXTRACTION_RULES
)

_client: genai.Client | None = None


def get_client() -> genai.Client:
    """Create the Gemini client on first use (reads GEMINI_API_KEY from the environment)."""
    global _client
    if _client is None:
        _client = genai.Client()
    return _client


# Seconds to wait before each new attempt. The free tier allows 15 requests a
# minute, so the later waits are long enough for the minute window to pass.
RETRY_DELAYS = [5, 15, 30, 60]


def is_temporary(error: errors.APIError) -> bool:
    """503 "high demand" and 429 "too many requests" pass if we wait.
    Other client errors (e.g. 400 bad request, 403 bad API key) won't - don't retry them.
    """
    return isinstance(error, errors.ServerError) or error.code == 429


def with_retry[R](call: Callable[[], R]) -> R:
    """Run an LLM call; on a temporary error, wait and try again."""
    for delay in RETRY_DELAYS:
        try:
            return call()
        except errors.APIError as error:
            if not is_temporary(error):
                raise
            logger.warning("LLM busy (%s), retrying in %s seconds", error.code, delay)
            time.sleep(delay)
    return call()  # last attempt - if it fails, the error goes to the caller


def extract[T: BaseModel](redacted_text: str, schema: type[T], prompt: str) -> T:
    """Ask the LLM to turn redacted document text into a validated `schema` object.

    `response_schema=schema` makes Gemini return JSON in exactly our shape;
    Pydantic then checks it again on our side, since a model can still be wrong.
    """
    response = with_retry(lambda: get_client().models.generate_content(
        model=MODEL,
        contents=redacted_text,
        config=types.GenerateContentConfig(
            system_instruction=prompt,
            response_mime_type="application/json",
            response_schema=schema,
            temperature=0,
        ),
    ))
    return schema.model_validate_json(response.text)


def extract_payslip(redacted_text: str) -> Payslip:
    return extract(redacted_text, Payslip, PAYSLIP_PROMPT)


def extract_attendance(redacted_text: str) -> AttendanceReport:
    return extract(redacted_text, AttendanceReport, ATTENDANCE_PROMPT)


def extract_contract_terms(redacted_text: str) -> ContractTerms:
    return extract(redacted_text, ContractTerms, CONTRACT_PROMPT)


def embed_texts(texts: list[str], for_query: bool = False) -> list[list[float]]:
    """Turn each text into a vector of 768 numbers that represents its meaning.

    Gemini tunes the vector to its role: a stored document ("RETRIEVAL_DOCUMENT")
    or a question searching for documents ("RETRIEVAL_QUERY").
    """
    response = with_retry(lambda: get_client().models.embed_content(
        model=EMBEDDING_MODEL,
        contents=texts,
        config=types.EmbedContentConfig(
            output_dimensionality=EMBEDDING_DIMENSIONS,
            task_type="RETRIEVAL_QUERY" if for_query else "RETRIEVAL_DOCUMENT",
        ),
    ))
    return [embedding.values for embedding in response.embeddings]


@dataclass
class Tool:
    """A Python function the LLM may ask us to run (tool calling)."""

    name: str
    description: str  # the LLM reads this to decide when to call the tool
    parameters: dict  # JSON schema of the arguments
    run: Callable[..., object]  # must return something JSON-serializable


MAX_TOOL_STEPS = 5


def chat_with_tools(question: str, system_prompt: str, tools: list[Tool]) -> tuple[str, list[str]]:
    """Let the LLM answer `question`, calling our tools as many times as it needs.

    The loop: send the conversation -> if the LLM asks for tools, run them and
    send back the results -> repeat until it answers in plain text.
    Returns (answer, names of the tools that were called).
    """
    by_name = {tool.name: tool for tool in tools}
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
        response = with_retry(lambda: get_client().models.generate_content(
            model=MODEL, contents=contents, config=config,
        ))
        if not response.function_calls:
            return response.text, tools_used

        # Keep the LLM's request in the conversation, then add our tools' results
        contents.append(response.candidates[0].content)
        results = []
        for call in response.function_calls:
            tools_used.append(call.name)
            result = by_name[call.name].run(**(call.args or {}))
            results.append(types.Part.from_function_response(name=call.name, response={"result": result}))
        contents.append(types.Content(role="user", parts=results))

    raise RuntimeError(f"No answer after {MAX_TOOL_STEPS} tool steps")
