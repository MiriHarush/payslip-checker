"""The checks against our synthetic cases: correct payslips must pass,
and every planted error must be caught - by the right check."""

import json
from decimal import Decimal
from pathlib import Path

import pytest

from checks import (
    check_overtime_amounts,
    check_sick_accrual,
    check_vacation_accrual,
    check_vacation_used,
    run_all_checks,
)
from schemas import AttendanceReport, ContractTerms, Payslip

SYNTHETIC_DIR = Path(__file__).parent.parent / "data" / "synthetic"
CASES = sorted(p.stem.removeprefix("payslip_") for p in SYNTHETIC_DIR.glob("payslip_*.pdf"))

# Which check should catch each planted error
CATCHES = {
    "unpaid_overtime": "overtime_125",
    "sick_not_accrued": "sick_accrual",
    "low_pension": "pension_employer",
    "vacation_balance_error": "vacation_balance",
    "extra_vacation_day": "vacation_used",
}


def load_case(case: str) -> tuple[Payslip, ContractTerms, AttendanceReport, str | None]:
    def read(kind: str) -> dict:
        return json.loads((SYNTHETIC_DIR / f"{kind}_{case}.json").read_text(encoding="utf-8"))

    payslip_data = read("payslip")
    return (
        Payslip(**payslip_data["payslip"]),
        ContractTerms(**read("contract")["contract"]),
        AttendanceReport(**read("attendance")["attendance"]),
        payslip_data.get("planted_error"),
    )


@pytest.mark.parametrize("case", CASES)
def test_case_findings(case: str):
    payslip, contract, attendance, planted_error = load_case(case)
    failed = [f.check for f in run_all_checks(payslip, contract, attendance) if not f.ok]

    if planted_error is None:
        assert failed == [], "a correct payslip must pass every check"
    else:
        assert failed == [CATCHES[planted_error]], "exactly the right check must catch the error"


# ----------------------------------------------- Miri's checks, one by one ---


def test_sick_accrual_follows_contract():
    payslip, contract, _, _ = load_case("001")
    contract = contract.model_copy(update={"monthly_sick_days": Decimal("2")})
    payslip = payslip.model_copy(update={"sick_days_accrued": Decimal("1.5")})

    finding = check_sick_accrual(payslip, contract)
    assert not finding.ok
    assert finding.expected == Decimal("2")
    assert finding.actual == Decimal("1.5")


def test_sick_accrual_never_below_law():
    """Even if a contract says 1 day, the law's 1.5 wins."""
    payslip, contract, _, _ = load_case("001")
    contract = contract.model_copy(update={"monthly_sick_days": Decimal("1")})
    payslip = payslip.model_copy(update={"sick_days_accrued": Decimal("1.5")})

    finding = check_sick_accrual(payslip, contract)
    assert finding.ok
    assert finding.expected == Decimal("1.5")


def test_vacation_used_matches_attendance():
    payslip, _, attendance, _ = load_case("001")
    finding = check_vacation_used(payslip, attendance)
    assert finding.ok
    assert finding.unit == "ימים"


def test_vacation_used_extra_day_is_caught():
    payslip, _, attendance, _ = load_case("001")
    payslip = payslip.model_copy(update={"vacation_days_used": payslip.vacation_days_used + 1})

    finding = check_vacation_used(payslip, attendance)
    assert not finding.ok
    assert finding.actual == finding.expected + 1



# ------------------------------------------- checks added after hard evals ---


def test_overtime_without_premium_is_caught():
    payslip, _, _, _ = load_case("001")
    plain = payslip.overtime_125_hours * payslip.hourly_rate  # paid at 100%, not 125%
    payslip = payslip.model_copy(update={"overtime_125_amount": plain.quantize(Decimal("0.01"))})

    finding = check_overtime_amounts(payslip)
    assert not finding.ok
    assert finding.actual < finding.expected


def test_vacation_accrual_follows_contract():
    payslip, contract, _, _ = load_case("001")
    contract = contract.model_copy(update={"annual_vacation_days": Decimal("18")})
    payslip = payslip.model_copy(update={"vacation_days_accrued": Decimal("1.50")})
    assert check_vacation_accrual(payslip, contract).ok  # 18 / 12 = 1.5

    payslip = payslip.model_copy(update={"vacation_days_accrued": Decimal("1.25")})
    finding = check_vacation_accrual(payslip, contract)
    assert not finding.ok
    assert finding.expected == Decimal("1.50")
    assert finding.check == "vacation_accrual"


def test_vacation_accrual_rounds_to_two_places():
    payslip, contract, _, _ = load_case("001")
    contract = contract.model_copy(update={"annual_vacation_days": Decimal("16")})
    payslip = payslip.model_copy(update={"vacation_days_accrued": Decimal("1.33")})
    assert check_vacation_accrual(payslip, contract).ok  # 16 / 12 = 1.333... -> 1.33


def test_vacation_accrual_never_below_law():
    """A contract with 10 days a year still accrues the law's 12 / 12 = 1 day a month."""
    payslip, contract, _, _ = load_case("001")
    contract = contract.model_copy(update={"annual_vacation_days": Decimal("10")})
    payslip = payslip.model_copy(update={"vacation_days_accrued": Decimal("1.00")})
    finding = check_vacation_accrual(payslip, contract)
    assert finding.ok
    assert finding.expected == Decimal("1.00")
