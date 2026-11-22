"""Build and render a synthetic monthly attendance report (דוח נוכחות).

Run through scripts.generate_case. Simplifications: Sunday-Thursday work week,
no holidays, a normal day is exactly 8.4 hours.
"""

import calendar
import random
from datetime import date
from decimal import Decimal
from pathlib import Path

from payroll import DAILY_HOURS
from schemas import AttendanceDay, AttendanceReport, EmployeeIdentity
from scripts.generate_payslip import HebrewPDF, fmt

# Python's weekday(): Monday=0 ... Sunday=6. Israeli work week: Sunday-Thursday
WORK_WEEKDAYS = {6, 0, 1, 2, 3}
HEBREW_DAYS = {6: "ראשון", 0: "שני", 1: "שלישי", 2: "רביעי", 3: "חמישי"}
ABSENCE_LABELS = {"vacation": "חופשה", "sick": "מחלה"}


def build_attendance(rng: random.Random, month: int, year: int) -> AttendanceReport:
    _, days_in_month = calendar.monthrange(year, month)
    work_days = [
        date(year, month, d) for d in range(1, days_in_month + 1)
        if date(year, month, d).weekday() in WORK_WEEKDAYS
    ]

    # A few absence days, and overtime on at least 3 other days
    shuffled = rng.sample(work_days, len(work_days))
    vacation_days = set(shuffled[: rng.randint(0, 3)])
    remaining = shuffled[len(vacation_days):]
    sick_days = set(remaining[: rng.randint(0, 2)])
    remaining = remaining[len(sick_days):]
    overtime_days = set(remaining[: rng.randint(3, 8)])

    days = []
    for day in work_days:
        if day in vacation_days:
            days.append(AttendanceDay(day=day, hours=Decimal("0"), absence="vacation"))
        elif day in sick_days:
            days.append(AttendanceDay(day=day, hours=Decimal("0"), absence="sick"))
        elif day in overtime_days:
            extra = Decimal(rng.choice(["1", "1.5", "2", "2.5", "3", "3.5"]))
            days.append(AttendanceDay(day=day, hours=DAILY_HOURS + extra))
        else:
            days.append(AttendanceDay(day=day, hours=DAILY_HOURS))
    return AttendanceReport(month=month, year=year, days=days)


def render_attendance_pdf(attendance: AttendanceReport, identity: EmployeeIdentity, path: Path):
    pdf = HebrewPDF()
    pdf.add_page()

    pdf.set_font("DejaVu", "B", 16)
    pdf.cell(0, 9, f"דוח נוכחות לחודש {attendance.month:02d}/{attendance.year}",
             align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)

    pdf.field("שם המעסיק", identity.employer_name)
    pdf.field("שם העובד", identity.full_name)
    pdf.field("מספר עובד", identity.employee_number)
    pdf.ln(2)

    rows = []
    for day in attendance.days:
        rows.append([
            day.day.strftime("%d/%m/%Y"),
            HEBREW_DAYS[day.day.weekday()],
            fmt(day.hours),
            ABSENCE_LABELS.get(day.absence, ""),
        ])
    pdf.table(headers=["תאריך", "יום", "שעות", "הערה"], rows=rows, widths=[40, 30, 30, 40])

    total = sum((day.hours for day in attendance.days), Decimal("0"))
    pdf.field("סה\"כ שעות בחודש", fmt(total))

    pdf.output(str(path))
