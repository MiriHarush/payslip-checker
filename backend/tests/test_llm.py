"""The LLM layer without a real model: retries, number parsing, provider choice."""

from decimal import Decimal

import pytest
from google.genai import errors

import llm
import llm.base
from llm.gemini import GeminiProvider
from llm.gemini import is_temporary as gemini_is_temporary
from llm.openai_compatible import OpenAICompatibleProvider


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(llm.base.time, "sleep", lambda seconds: None)  # don't really wait in tests


def overloaded() -> errors.ServerError:
    return errors.ServerError(503, {"error": {"code": 503, "message": "high demand", "status": "UNAVAILABLE"}})


def test_retry_succeeds_after_overload():
    attempts = []

    def flaky_call():
        attempts.append(1)
        if len(attempts) < 3:
            raise overloaded()
        return "ok"

    assert llm.base.with_retry(flaky_call, gemini_is_temporary) == "ok"
    assert len(attempts) == 3


def test_retry_gives_up_eventually():
    def always_overloaded():
        raise overloaded()

    with pytest.raises(errors.ServerError):
        llm.base.with_retry(always_overloaded, gemini_is_temporary)


def test_rate_limit_is_retried():
    attempts = []

    def rate_limited_once():
        attempts.append(1)
        if len(attempts) == 1:
            raise errors.ClientError(429, {"error": {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED"}})
        return "ok"

    assert llm.base.with_retry(rate_limited_once, gemini_is_temporary) == "ok"


def test_bad_request_is_not_retried():
    attempts = []

    def bad_request():
        attempts.append(1)
        raise errors.ClientError(400, {"error": {"code": 400, "message": "bad", "status": "INVALID_ARGUMENT"}})

    with pytest.raises(errors.ClientError):
        llm.base.with_retry(bad_request, gemini_is_temporary)
    assert len(attempts) == 1  # gave up immediately


def test_numbers_with_thousands_separator_are_accepted():
    """An LLM may return "42,000.00"; our schema must still read it as 42000."""
    from schemas import ContractTerms

    terms = ContractTerms(
        start_date="2020-01-01", job_percentage="100", base_salary="42,000.00",
        annual_vacation_days="16", monthly_sick_days="1.5", pension_employee_percent="6",
        pension_employer_percent="6.5", severance_percent="8.33", travel_allowance="0",
        notice_period_days=30,
    )
    assert terms.base_salary == Decimal("42000.00")


# ------------------------------------------------- choosing the provider ---


@pytest.fixture
def fresh_provider():
    """get_provider() is cached - clear it before and after each test that changes the env."""
    llm.get_provider.cache_clear()
    yield
    llm.get_provider.cache_clear()


def test_default_provider_is_gemini(monkeypatch, fresh_provider):
    for name in ["LLM_PROVIDER", "LLM_MODEL", "LLM_EMBEDDING_MODEL"]:
        monkeypatch.delenv(name, raising=False)

    provider = llm.get_provider()
    assert isinstance(provider, GeminiProvider)
    assert provider.model == "gemini-3.5-flash-lite"
    assert provider.embedding_model == "gemini-embedding-001"


def test_gemini_model_can_be_changed(monkeypatch, fresh_provider):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("LLM_MODEL", "gemini-3.5-flash")

    assert llm.get_provider().model == "gemini-3.5-flash"


def test_openai_compatible_provider(monkeypatch, fresh_provider):
    monkeypatch.setenv("LLM_PROVIDER", "openai-compatible")
    monkeypatch.setenv("LLM_MODEL", "qwen2.5:7b")
    monkeypatch.setenv("LLM_EMBEDDING_MODEL", "nomic-embed-text")
    monkeypatch.setenv("LLM_BASE_URL", "http://localhost:11434/v1")

    provider = llm.get_provider()
    assert isinstance(provider, OpenAICompatibleProvider)
    assert provider.model == "qwen2.5:7b"
    assert provider.base_url == "http://localhost:11434/v1"


def test_provider_name_is_case_insensitive(monkeypatch, fresh_provider):
    monkeypatch.setenv("LLM_PROVIDER", "Gemini")
    monkeypatch.delenv("LLM_MODEL", raising=False)
    assert isinstance(llm.get_provider(), GeminiProvider)


def test_unknown_provider_is_a_clear_error(monkeypatch, fresh_provider):
    monkeypatch.setenv("LLM_PROVIDER", "my-favorite-ai")
    with pytest.raises(ValueError, match="my-favorite-ai"):
        llm.get_provider()


def test_openai_is_accepted_as_a_short_name(monkeypatch, fresh_provider):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_MODEL", "gpt-x")
    monkeypatch.setenv("LLM_EMBEDDING_MODEL", "embed-x")
    assert isinstance(llm.get_provider(), OpenAICompatibleProvider)
