"""Thin layer over the LLM provider (Google Gemini).

The rest of the app calls the functions here and never imports the Gemini
SDK directly - switching provider means changing only this file.
"""

import os

from google import genai
from google.genai import types

from schemas import ChatAnswer, Payslip

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIMENSIONS = 768  # must match vector(768) in db.py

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


def embed_texts(texts: list[str], for_query: bool = False) -> list[list[float]]:
    """Turn each text into a vector of 768 numbers that represents its meaning.

    Gemini tunes the vector to its role: a stored document ("RETRIEVAL_DOCUMENT")
    or a question searching for documents ("RETRIEVAL_QUERY").
    """
    response = get_client().models.embed_content(
        model=EMBEDDING_MODEL,
        contents=texts,
        config=types.EmbedContentConfig(
            output_dimensionality=EMBEDDING_DIMENSIONS,
            task_type="RETRIEVAL_QUERY" if for_query else "RETRIEVAL_DOCUMENT",
        ),
    )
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
    response = get_client().models.generate_content(
        model=MODEL,
        contents=f"Sources:\n{numbered}\n\nQuestion: {question}",
        config=types.GenerateContentConfig(
            system_instruction=ANSWER_PROMPT,
            response_mime_type="application/json",
            response_schema=ChatAnswer,
            temperature=0,
        ),
    )
    return ChatAnswer.model_validate_json(response.text)
