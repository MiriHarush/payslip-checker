from google.genai import errors

import llm


def overloaded() -> errors.ServerError:
    return errors.ServerError(503, {"error": {"code": 503, "message": "high demand", "status": "UNAVAILABLE"}})


def test_retry_succeeds_after_overload(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)  # don't really wait in tests
    attempts = []

    def flaky_call():
        attempts.append(1)
        if len(attempts) < 3:
            raise overloaded()
        return "ok"

    assert llm.with_retry(flaky_call) == "ok"
    assert len(attempts) == 3


def test_retry_gives_up_eventually(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)

    def always_overloaded():
        raise overloaded()

    try:
        llm.with_retry(always_overloaded)
        raise AssertionError("should have raised")
    except errors.ServerError:
        pass


def test_rate_limit_is_retried(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)
    attempts = []

    def rate_limited_once():
        attempts.append(1)
        if len(attempts) == 1:
            raise errors.ClientError(429, {"error": {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED"}})
        return "ok"

    assert llm.with_retry(rate_limited_once) == "ok"


def test_bad_request_is_not_retried(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)
    attempts = []

    def bad_request():
        attempts.append(1)
        raise errors.ClientError(400, {"error": {"code": 400, "message": "bad", "status": "INVALID_ARGUMENT"}})

    try:
        llm.with_retry(bad_request)
    except errors.ClientError:
        pass
    assert len(attempts) == 1  # gave up immediately


def test_numbers_with_thousands_separator_are_accepted():
    """An LLM may return "42,000.00"; our schema must still read it as 42000."""
    from decimal import Decimal

    from schemas import ContractTerms

    terms = ContractTerms(
        start_date="2020-01-01", job_percentage="100", base_salary="42,000.00",
        annual_vacation_days="16", monthly_sick_days="1.5", pension_employee_percent="6",
        pension_employer_percent="6.5", severance_percent="8.33", travel_allowance="0",
        notice_period_days=30,
    )
    assert terms.base_salary == Decimal("42000.00")
