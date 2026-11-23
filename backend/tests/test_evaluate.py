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


# ------------------------------------------------- Miri: recall_by_error ---

from evaluate import false_alarms, recall_by_error  # noqa: E402


def test_recall_counts_caught_and_total():
    results = [
        {"planted_error": "low_pension", "failed_checks": ["pension_employer"]},
        {"planted_error": "low_pension", "failed_checks": []},
        {"planted_error": None, "failed_checks": []},
    ]
    assert recall_by_error(results) == {"low_pension": (1, 2)}


def test_recall_needs_the_right_check():
    """Another check failing doesn't count - the error must be caught by the check meant for it."""
    results = [{"planted_error": "unpaid_overtime", "failed_checks": ["vacation_balance"]}]
    assert recall_by_error(results) == {"unpaid_overtime": (0, 1)}


def test_recall_several_error_types():
    results = [
        {"planted_error": "unpaid_overtime", "failed_checks": ["overtime_125"]},
        {"planted_error": "sick_not_accrued", "failed_checks": ["sick_accrual"]},
        {"planted_error": "unpaid_overtime", "failed_checks": ["overtime_125"]},
    ]
    assert recall_by_error(results) == {"unpaid_overtime": (2, 2), "sick_not_accrued": (1, 1)}


def test_recall_with_no_planted_errors():
    assert recall_by_error([{"planted_error": None, "failed_checks": []}]) == {}


def test_false_alarms():
    results = [
        {"planted_error": None, "failed_checks": ["overtime_125"]},                      # 1 false alarm
        {"planted_error": "low_pension", "failed_checks": ["pension_employer"]},         # expected - 0
        {"planted_error": "low_pension", "failed_checks": ["pension_employer", "x"]},    # 1 extra
    ]
    assert false_alarms(results) == 2
