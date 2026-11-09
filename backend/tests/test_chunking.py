import json
from pathlib import Path

import pytest

from chunking import split_into_sections
from extract import extract_text
from redact import redact

SYNTHETIC_DIR = Path(__file__).parent.parent / "data" / "synthetic"
CONTRACTS = sorted(SYNTHETIC_DIR.glob("contract_*.pdf"))


def test_one_section():
    text = "סעיף 1 - שכר\nשכר הבסיס יעמוד על 16,000 ש\"ח."
    assert split_into_sections(text) == [
        {"number": 1, "title": "שכר", "text": "שכר הבסיס יעמוד על 16,000 ש\"ח."},
    ]


def test_text_wrapped_over_two_lines_is_joined():
    text = "סעיף 4 - שעות נוספות\nעבודה בשעות נוספות תשולם\nלפי החוק."
    assert split_into_sections(text)[0]["text"] == "עבודה בשעות נוספות תשולם לפי החוק."


def test_skips_parties_and_signatures():
    text = (
        "הסכם העסקה אישי\n"
        "שם העובד: [NAME_1]\n"
        "סעיף 1 - שכר\n"
        "שכר הבסיס 9,000.\n"
        "סעיף 2 - סודיות\n"
        "העובד ישמור על סודיות.\n"
        "חתימת העובד: [NAME_1]"
    )
    assert split_into_sections(text) == [
        {"number": 1, "title": "שכר", "text": "שכר הבסיס 9,000."},
        {"number": 2, "title": "סודיות", "text": "העובד ישמור על סודיות."},
    ]


def test_no_sections():
    assert split_into_sections("טקסט בלי סעיפים") == []


@pytest.mark.parametrize("pdf_path", CONTRACTS, ids=[p.stem for p in CONTRACTS])
def test_real_contract_matches_ground_truth(pdf_path: Path):
    """End to end: PDF -> text -> redact -> sections, compared to the generator's sections."""
    truth = json.loads(pdf_path.with_suffix(".json").read_text(encoding="utf-8"))
    redacted, _ = redact(extract_text(pdf_path))

    assert split_into_sections(redacted) == truth["sections"]


def test_labor_law_document_splits_into_its_sections():
    """The same function splits our labor-law rules document."""
    text = (Path(__file__).parent.parent / "data" / "labor_law" / "basic_rules.txt").read_text(encoding="utf-8")
    sections = split_into_sections(text)

    assert [s["number"] for s in sections] == [1, 2, 3, 4, 5, 6, 7]
    assert sections[0]["title"] == "ימי מחלה"
    assert "1.5 ימי מחלה" in sections[0]["text"]
