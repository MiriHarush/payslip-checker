"""Deterministic payroll rules, in plain Python.

Principle 1 of the project: the LLM never calculates. Every number we check
is computed here - by code that can be tested and gives the same answer every time.
"""

from decimal import Decimal

from schemas import AttendanceReport

# Full-time week is 42 hours over 5 days (חוק שעות עבודה ומנוחה)
DAILY_HOURS = Decimal("8.4")
# The first 2 overtime hours of a day are paid 125%, every hour after that 150%
OVERTIME_125_LIMIT = Decimal("2")


def daily_overtime(hours: Decimal) -> tuple[Decimal, Decimal]:
    """Split one day's hours into (125% overtime hours, 150% overtime hours).

        daily_overtime(Decimal("8.4"))  -> (0, 0)
        daily_overtime(Decimal("9.4"))  -> (1.0, 0)
        daily_overtime(Decimal("11.9")) -> (2, 1.5)
    """
    overtime = max(hours - DAILY_HOURS, Decimal("0"))
    overtime_125 = min(overtime, OVERTIME_125_LIMIT)
    overtime_150 = overtime - overtime_125
    return overtime_125, overtime_150


def monthly_overtime(attendance: AttendanceReport) -> tuple[Decimal, Decimal]:
    """Total (125%, 150%) overtime hours for the month, from the attendance report."""
    total_125 = Decimal("0")
    total_150 = Decimal("0")
    for day in attendance.days:
        overtime_125, overtime_150 = daily_overtime(day.hours)
        total_125 += overtime_125
        total_150 += overtime_150
    return total_125, total_150


def count_absences(attendance: AttendanceReport, kind: str) -> int:
    """How many days of the given absence kind ("vacation" / "sick") are in the report."""
    return sum(1 for day in attendance.days if day.absence == kind)
