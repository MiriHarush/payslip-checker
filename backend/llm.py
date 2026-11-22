"""Thin layer over the LLM provider (Google Gemini).

The rest of the app calls the functions here and never imports the Gemini
SDK directly - switching provider means changing only this file.
"""

import logging
import os
import time
from collections.abc import Callable

from google import genai
from google.genai import errors, types

from pydantic import BaseModel

from schemas import AttendanceReport, ChatAnswer, ContractTerms, Payslip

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


ANSWER_PROMPT = """You answer an employee's question about their employment terms.

Rules:
- Answer in simple, friendly Hebrew, in 1-3 sentences.
- Use ONLY the numbered sources you are given. Never use outside knowledge.
- Return in source_ids the numbers of the sources you actually used.
- If the sources do not answer the question, say so honestly
  ("לא מצאתי תשובה לכך בחוזה או בכללים שבידי") and return no source_ids.
- If the contract and the law differ, say what each one says.
- Never calculate amounts yourself.
"""


def answer_question(question: str, sources: list[str]) -> ChatAnswer:
    """Ask the LLM to answer `question` using only the given source texts.

    Sources are numbered from 1 in the prompt, so the model can cite them.
    """
    numbered = "\n".join(f"[{i}] {text}" for i, text in enumerate(sources, start=1))
    response = with_retry(lambda: get_client().models.generate_content(
        model=MODEL,
        contents=f"Sources:\n{numbered}\n\nQuestion: {question}",
        config=types.GenerateContentConfig(
            system_instruction=ANSWER_PROMPT,
            response_mime_type="application/json",
            response_schema=ChatAnswer,
            temperature=0,
        ),
    ))
    return ChatAnswer.model_validate_json(response.text)
