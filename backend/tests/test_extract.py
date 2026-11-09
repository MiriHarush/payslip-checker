import json
from decimal import Decimal
from pathlib import Path

import pytest

from extract import extract_text, is_visual_order

SYNTHETIC_DIR = Path(__file__).parent.parent / "data" / "synthetic"
PDFS = sorted(SYNTHETIC_DIR.glob("payslip_*.pdf"))


def fmt(value: str) -> str:
    return f"{Decimal(value):,.2f}"


@pytest.mark.parametrize("pdf_path", PDFS, ids=[p.stem for p in PDFS])
def test_extracted_text_matches_ground_truth(pdf_path: Path):
    truth = json.loads(pdf_path.with_suffix(".json").read_text(encoding="utf-8"))
    identity, payslip = truth["identity"], truth["payslip"]

    text = extract_text(pdf_path)

    # Hebrew comes out in reading order, not reversed
    assert "תלוש שכר לחודש" in text
    assert f"שם העובד: {identity['full_name']}" in text
    assert f"כתובת: {identity['address']}" in text
    assert f"מספר זהות: {identity['national_id']}" in text
    # Numbers survive intact
    assert f"סה\"כ ברוטו {fmt(payslip['gross_total'])}" in text
    assert f"שכר נטו לתשלום: {fmt(payslip['net_pay'])}" in text


@pytest.mark.parametrize(
    "text, expected",
    [
        pytest.param("10/2026 שדוחל רכש שולת", True, id="reversed_title"),
        pytest.param("םייוכינ כ\"הס 4,028.51", True, id="reversed_deductions"),
        pytest.param("תלוש שכר לחודש 10/2026", False, id="readable_title"),
        pytest.param("סה\"כ ברוטו 17,944.48\nנטו", False, id="readable_multiline"),
        pytest.param("hello 123", False, id="no_hebrew"),
        pytest.param("", False, id="empty"),
    ],
)
def test_is_visual_order(text: str, expected: bool):
    assert is_visual_order(text) is expected


def test_found_synthetic_pdfs():
    assert PDFS, f"No PDFs in {SYNTHETIC_DIR} - run scripts.generate_payslip first"
