"""The app's single entry point to a language model.

Which provider and model are used is configuration (.env), not code:

    LLM_PROVIDER=gemini   (default)  - Google Gemini, key in GEMINI_API_KEY
    LLM_PROVIDER=openai-compatible   - any API that speaks the OpenAI format: OpenAI (GPT),
                                       Ollama (local), OpenRouter (Claude and others), LM Studio...
                                       set LLM_BASE_URL / LLM_API_KEY
    LLM_MODEL, LLM_EMBEDDING_MODEL   - model names for the chosen provider

The rest of the app imports only from here and never sees a provider's SDK.
"""

import os
from functools import cache

from pydantic import BaseModel

from llm.base import LLMProvider, Tool
from llm.gemini import GeminiProvider
from llm.openai_compatible import OpenAICompatibleProvider
from schemas import AttendanceReport, ContractTerms, Payslip

__all__ = [
    "Tool", "get_provider", "extract", "extract_payslip", "extract_attendance",
    "extract_contract_terms", "embed_texts", "chat_with_tools",
]


@cache  # one provider object for the whole run
def get_provider() -> LLMProvider:
    """Create the provider chosen in the environment (.env)."""
    provider = os.environ.get("LLM_PROVIDER", "gemini").strip().lower()

    if provider == "gemini":
        return GeminiProvider(
            model=os.environ.get("LLM_MODEL") or "gemini-3.5-flash-lite",
            embedding_model=os.environ.get("LLM_EMBEDDING_MODEL") or "gemini-embedding-001",
        )
    # "openai" is accepted too, but "openai-compatible" says what it really means
    if provider in ("openai-compatible", "openai"):
        return OpenAICompatibleProvider(
            model=os.environ["LLM_MODEL"],
            embedding_model=os.environ["LLM_EMBEDDING_MODEL"],
            base_url=os.environ.get("LLM_BASE_URL") or None,
            api_key=os.environ.get("LLM_API_KEY") or None,
        )
    raise ValueError(f"Unknown LLM_PROVIDER {provider!r} - use 'gemini' or 'openai-compatible'")


# ---------------------------------------------------------------- prompts ---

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


# ------------------------------------------------------ the app's functions ---


def extract[T: BaseModel](redacted_text: str, schema: type[T], prompt: str) -> T:
    return get_provider().extract(redacted_text, schema, prompt)


def extract_payslip(redacted_text: str) -> Payslip:
    return extract(redacted_text, Payslip, PAYSLIP_PROMPT)


def extract_attendance(redacted_text: str) -> AttendanceReport:
    return extract(redacted_text, AttendanceReport, ATTENDANCE_PROMPT)


def extract_contract_terms(redacted_text: str) -> ContractTerms:
    return extract(redacted_text, ContractTerms, CONTRACT_PROMPT)


def embed_texts(texts: list[str], for_query: bool = False) -> list[list[float]]:
    return get_provider().embed(texts, for_query)


def chat_with_tools(question: str, system_prompt: str, tools: list[Tool]) -> tuple[str, list[str]]:
    return get_provider().chat_with_tools(question, system_prompt, tools)
