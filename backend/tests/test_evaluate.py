import json
from decimal import Decimal
from pathlib import Path

from evaluate import compare_payslips
from schemas import Payslip

TRUTH_JSON = Path(__file__).parent.parent / "data" / "synthetic" / "payslip_001.json"


def load_truth() -> Payslip:
    data = json.loads(TRUTH_JSON.read_text(encoding="utf-8"))
    return Payslip(**data["payslip"])


def test_identical_payslips_have_no_differences():
    truth = load_truth()
    assert compare_payslips(truth, truth) == []


def test_one_wrong_field():
    truth = load_truth()
    extracted = truth.model_copy(update={"net_pay": Decimal("1.00")})
    assert compare_payslips(extracted, truth) == ["net_pay"]


def test_several_wrong_fields_in_schema_order():
    truth = load_truth()
    extracted = truth.model_copy(update={"sick_days_accrued": Decimal("0"), "base_salary": Decimal("1")})
    assert compare_payslips(extracted, truth) == ["base_salary", "sick_days_accrued"]


def test_same_number_written_differently_is_equal():
    """Decimal("395.6") and Decimal("395.60") are the same amount."""
    truth = load_truth()
    extracted = truth.model_copy(update={"gross_total": Decimal(f"{truth.gross_total}0")})
    assert compare_payslips(extracted, truth) == []
