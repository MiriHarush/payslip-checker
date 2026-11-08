"""Thin layer over the LLM provider (Google Gemini).

The rest of the app calls the functions here and never imports the Gemini
SDK directly - switching provider means changing only this file.
"""

import os

from google import genai
from google.genai import types

from schemas import Payslip

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

EXTRACTION_PROMPT = """\
You extract data from the text of an Israeli payslip (in Hebrew).

Rules:
- Copy every number exactly as printed. Never calculate, round or guess.
- Personal details were replaced by placeholders such as [NAME_1] or [ID_1].
  Ignore them - they are not part of the data you return.
- Dates as YYYY-MM-DD. Percentages as plain numbers (100% -> 100).
"""

_client: genai.Client | None = None


def get_client() -> genai.Client:
    """Create the Gemini client on first use (reads GEMINI_API_KEY from the environment)."""
    global _client
    if _client is None:
        _client = genai.Client()
    return _client


def extract_payslip(redacted_text: str) -> Payslip:
    """Ask the LLM to turn redacted payslip text into a validated Payslip.

    `response_schema=Payslip` makes Gemini return JSON in exactly our shape;
    Pydantic then checks it again on our side, since a model can still be wrong.
    """
    response = get_client().models.generate_content(
        model=MODEL,
        contents=redacted_text,
        config=types.GenerateContentConfig(
            system_instruction=EXTRACTION_PROMPT,
            response_mime_type="application/json",
            response_schema=Payslip,
            temperature=0,
        ),
    )
    return Payslip.model_validate_json(response.text)
