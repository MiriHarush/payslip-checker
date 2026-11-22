"""Payslip checks: compare the payslip against the contract, the attendance report and the law.

Every check is plain, deterministic Python (principle 1 - the LLM never calculates).
Each one checks ONE thing and returns a Finding: ok, or a gap with the numbers.
The LLM only explains the findings in words.
"""

from decimal import Decimal

from pydantic import BaseModel

from payroll import count_absences, monthly_overtime
from schemas import AttendanceReport, ContractTerms, Payslip

# Minimums from the law (see data/labor_law/basic_rules.txt)
LAW_MONTHLY_SICK_DAYS = Decimal("1.5")
LAW_PENSION_EMPLOYER_PERCENT = Decimal("6.5")

# Money is compared with a 1-agora tolerance, for rounding
MONEY_TOLERANCE = Decimal("0.01")


class Finding(BaseModel):
    """The result of one check."""

    check: str  # short id, e.g. "overtime_125"
    title: str  # Hebrew title shown to the user
    ok: bool
    expected: Decimal  # what the payslip should show
    actual: Decimal  # what the payslip shows
    unit: str  # "שעות", "ימים" or "₪"
    sources: list[str]  # where "expected" comes from, e.g. ["דוח נוכחות"]


# ---------------------------------------------------------------- examples ---


def check_overtime_125(payslip: Payslip, attendance: AttendanceReport) -> Finding:
    """125% overtime hours in the payslip = what the attendance report adds up to."""
    expected_125, _ = monthly_overtime(attendance)
    return Finding(
        check="overtime_125",
        title="שעות נוספות 125%",
        ok=payslip.overtime_125_hours == expected_125,
        expected=expected_125,
        actual=payslip.overtime_125_hours,
        unit="שעות",
        sources=["דוח נוכחות", "חוק שעות עבודה ומנוחה"],
    )


def check_overtime_150(payslip: Payslip, attendance: AttendanceReport) -> Finding:
    """150% overtime hours in the payslip = what the attendance report adds up to."""
    _, expected_150 = monthly_overtime(attendance)
    return Finding(
        check="overtime_150",
        title="שעות נוספות 150%",
        ok=payslip.overtime_150_hours == expected_150,
        expected=expected_150,
        actual=payslip.overtime_150_hours,
        unit="שעות",
        sources=["דוח נוכחות", "חוק שעות עבודה ומנוחה"],
    )


def check_pension_employer(payslip: Payslip, contract: ContractTerms) -> Finding:
    """The employer's pension deposit is at least the contract's percent, and at least the law's.

    The contract can give more than the law, never less - so the higher of the two counts.
    """
    percent = max(contract.pension_employer_percent, LAW_PENSION_EMPLOYER_PERCENT)
    expected = (payslip.pensionable_salary * percent / 100).quantize(MONEY_TOLERANCE)
    return Finding(
        check="pension_employer",
        title="הפרשת המעסיק לפנסיה",
        ok=payslip.pension_employer >= expected - MONEY_TOLERANCE,
        expected=expected,
        actual=payslip.pension_employer,
        unit="₪",
        sources=["החוזה", "צו ההרחבה לפנסיה חובה"],
    )


def check_vacation_balance(payslip: Payslip) -> Finding:
    """Vacation: previous balance + accrued - used = new balance."""
    expected = (
        payslip.vacation_days_previous_balance
        + payslip.vacation_days_accrued
        - payslip.vacation_days_used
    )
    return Finding(
        check="vacation_balance",
        title="יתרת ימי חופשה",
        ok=payslip.vacation_days_balance == expected,
        expected=expected,
        actual=payslip.vacation_days_balance,
        unit="ימים",
        sources=["התלוש"],
    )


# ------------------------------------------------------- written by Miri ---


def check_sick_accrual(payslip: Payslip, contract: ContractTerms) -> Finding:
    """Sick days accrued this month = the contract's monthly sick days,
    but never less than the law's 1.5.
    """
    expected = max(contract.monthly_sick_days, LAW_MONTHLY_SICK_DAYS)
    return Finding(
        check="sick_accrual",
        title="צבירת ימי מחלה",
        ok=payslip.sick_days_accrued == expected,
        expected=expected,
        actual=payslip.sick_days_accrued,
        unit="ימים",
        sources=["החוזה", "חוק דמי מחלה"],
    )


def check_vacation_used(payslip: Payslip, attendance: AttendanceReport) -> Finding:
    """Vacation days used in the payslip = vacation days in the attendance report."""
    expected = Decimal(count_absences(attendance, "vacation"))
    return Finding(
        check="vacation_used",
        title="ימי חופשה שנוצלו",
        ok=payslip.vacation_days_used == expected,
        expected=expected,
        actual=payslip.vacation_days_used,
        unit="ימים",
        sources=["דוח נוכחות"],
    )


# -------------------------------------------------------------- run all ---


def run_all_checks(payslip: Payslip, contract: ContractTerms, attendance: AttendanceReport) -> list[Finding]:
    return [
        check_overtime_125(payslip, attendance),
        check_overtime_150(payslip, attendance),
        check_vacation_used(payslip, attendance),
        check_vacation_balance(payslip),
        check_sick_accrual(payslip, contract),
        check_pension_employer(payslip, contract),
    ]
