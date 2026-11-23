import json
from decimal import Decimal
from pathlib import Path

import pytest

from extract import extract_text
from redact import is_valid_israeli_id, redact, redact_ids, redact_labeled_lines, restore

SYNTHETIC_DIR = Path(__file__).parent.parent / "data" / "synthetic"


@pytest.mark.parametrize(
    "id_number, expected",
    [
        pytest.param("123456782", True, id="valid_known_test_id"),
        pytest.param("011524493", True, id="valid_leading_zero"),
        pytest.param("123456789", False, id="wrong_check_digit"),
        pytest.param("12345678", False, id="too_short"),
        pytest.param("1234567820", False, id="too_long"),
        pytest.param("12345678a", False, id="not_all_digits"),
        pytest.param("", False, id="empty"),
    ],
)
def test_is_valid_israeli_id(id_number: str, expected: bool):
    assert is_valid_israeli_id(id_number) is expected


def test_generated_ids_are_valid():
    """Every ID our generator made must pass the check."""
    for json_path in SYNTHETIC_DIR.glob("payslip_*.json"):
        truth = json.loads(json_path.read_text(encoding="utf-8"))
        assert is_valid_israeli_id(truth["identity"]["national_id"]), json_path.name


def test_redact_labeled_lines():
    mapping: dict[str, str] = {}
    text = "שם העובד: שרה כהן\nתפקיד: טכנאי\nכתובת: הרצל 5, חיפה"
    result = redact_labeled_lines(text, mapping)
    assert result == "שם העובד: [NAME_1]\nתפקיד: טכנאי\nכתובת: [ADDRESS_1]"
    assert mapping == {"[NAME_1]": "שרה כהן", "[ADDRESS_1]": "הרצל 5, חיפה"}


def test_repeated_name_is_hidden_everywhere():
    mapping: dict[str, str] = {}
    text = "שם העובד: שרה כהן\nאישור: שרה כהן חתמה על התלוש"
    result = redact_labeled_lines(text, mapping)
    assert "שרה כהן" not in result
    assert result.count("[NAME_1]") == 2


@pytest.mark.parametrize(
    "text, expected",
    [
        pytest.param("העובד 123456782 עבר", "העובד [ID_1] עבר", id="valid_id_hidden"),
        pytest.param("סכום 123456789", "סכום 123456789", id="invalid_id_kept"),
        pytest.param("מספר 1234567820", "מספר 1234567820", id="ten_digits_kept"),
        pytest.param("123456782 ושוב 123456782", "[ID_1] ושוב [ID_1]", id="same_id_same_placeholder"),
        pytest.param("ברוטו 17,944.48", "ברוטו 17,944.48", id="amounts_kept"),
    ],
)
def test_redact_ids(text: str, expected: str):
    assert redact_ids(text, {}) == expected


PDFS = sorted(SYNTHETIC_DIR.glob("payslip_*.pdf"))


@pytest.mark.parametrize("pdf_path", PDFS, ids=[p.stem for p in PDFS])
def test_no_pii_left_in_payslip(pdf_path: Path):
    """End to end: extract a real (synthetic) payslip, redact, look for leaks."""
    truth = json.loads(pdf_path.with_suffix(".json").read_text(encoding="utf-8"))
    identity, payslip = truth["identity"], truth["payslip"]
    text = extract_text(pdf_path)

    redacted, mapping = redact(text)

    for field in ["full_name", "national_id", "address", "bank_account",
                  "employer_name", "employer_company_id", "employer_address"]:
        assert identity[field] not in redacted, f"{field} leaked: {identity[field]}"
    assert f"מספר עובד: {identity['employee_number']}" not in redacted

    # Financial data must survive - the LLM needs it
    assert f"{Decimal(payslip['net_pay']):,.2f}" in redacted
    # And we can always get the original text back
    assert restore(redacted, mapping) == text


# --------------------------------------------------- Miri: redact_contacts ---

from redact import redact_contacts  # noqa: E402


@pytest.mark.parametrize(
    "text, expected",
    [
        pytest.param("טלפון 050-1234567", "טלפון [PHONE_1]", id="mobile_with_dash"),
        pytest.param("טלפון 0501234567", "טלפון [PHONE_1]", id="mobile_no_dash"),
        pytest.param("משרד 03-6123456", "משרד [PHONE_1]", id="landline"),
        pytest.param("נייד +972-52-123-4567", "נייד [PHONE_1]", id="international"),
        pytest.param("מייל dana.cohen@example.co.il", "מייל [EMAIL_1]", id="email"),
        pytest.param("050-1234567 או dana@x.com", "[PHONE_1] או [EMAIL_1]", id="phone_and_email"),
        pytest.param("050-1234567 ושוב 050-1234567", "[PHONE_1] ושוב [PHONE_1]", id="same_phone_same_placeholder"),
        pytest.param("ברוטו 17,944.48 בתאריך 01/06/2014", "ברוטו 17,944.48 בתאריך 01/06/2014", id="numbers_kept"),
    ],
)
def test_redact_contacts(text: str, expected: str):
    assert redact_contacts(text, {}) == expected
