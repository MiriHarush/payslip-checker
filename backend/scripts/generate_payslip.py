"""Build and render a synthetic Hebrew payslip, derived from a contract.

Run through scripts.generate_case, which creates the contract and the payslip
together for one employee.

All data is fake (Faker). Tax/insurance amounts are simplified approximations,
NOT real Israeli tax law - the goal is a realistic-looking, internally
consistent payslip.
"""

import random
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from faker import Faker
from fpdf import FPDF

from payroll import count_absences, monthly_overtime
from schemas import AttendanceReport, ContractTerms, EmployeeIdentity, Payslip

FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
CENT = Decimal("0.01")
STANDARD_MONTHLY_HOURS = Decimal("182")
ROW_H = 6


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def israeli_id(rng: random.Random) -> str:
    """Random 9-digit Israeli ID number with a valid check digit."""
    digits = [rng.randint(0, 9) for _ in range(8)]
    total = 0
    for i, d in enumerate(digits):
        product = d * (1 if i % 2 == 0 else 2)
        total += product - 9 if product > 9 else product
    check = (10 - total % 10) % 10
    return "".join(map(str, digits)) + str(check)


def fake_address(fake: Faker, rng: random.Random) -> str:
    # Drop "(מושב)"-style suffixes: parentheses get mirrored in RTL PDF text
    # Faker's data has both "(מושב)" and a reversed ")מושב(" form - cut at either
    city = fake.city().split(" (")[0].split(" )")[0]
    return f"{fake.street_name()} {rng.randint(1, 120)}, {city}"


def build_identity(fake: Faker, rng: random.Random) -> EmployeeIdentity:
    return EmployeeIdentity(
        full_name=fake.name(),
        national_id=israeli_id(rng),
        address=fake_address(fake, rng),
        bank_name=rng.choice(["בנק הפועלים", "בנק לאומי", "בנק דיסקונט", "בנק מזרחי טפחות"]),
        bank_branch=str(rng.randint(100, 999)),
        bank_account=str(rng.randint(100000, 9999999)),
        employee_number=str(rng.randint(1000, 9999)),
        job_title=rng.choice(["מפתחת תוכנה", "נציג שירות", "מנהלת חשבונות", "טכנאי"]),
        employer_name=f"{fake.last_name()} מערכות בע\"מ",
        employer_company_id="51" + "".join(str(rng.randint(0, 9)) for _ in range(7)),
        employer_address=fake_address(fake, rng),
    )


# Mistakes we can plant on purpose, to test whether the checks catch them (Day 6 evals)
PLANTED_ERRORS = {
    "unpaid_overtime": "שולמו פחות שעות נוספות 125% ממה שמופיע בדוח הנוכחות",
    "sick_not_accrued": "ימי המחלה נצברו לפי החוק ולא לפי החוזה (או לא נצברו בכלל)",
    "low_pension": "המעסיק הפריש לפנסיה 5% במקום האחוז שבחוזה",
    "vacation_balance_error": "יתרת החופשה לא תואמת את החישוב (חסר יום)",
    "extra_vacation_day": "בתלוש נוכה יום חופשה אחד יותר ממה שמופיע בדוח הנוכחות",
    # Harder ones (Day 6): small differences, and mistakes no check looked for yet
    "unpaid_overtime_1h": "שולמה שעה נוספת אחת (125%) פחות ממה שבדוח הנוכחות",
    "pension_slightly_low": "הפרשת המעסיק לפנסיה נמוכה ב-0.1% מהאחוז שבחוזה",
    "vacation_accrual_low": "צבירת ימי החופשה החודשית נמוכה ממה שהחוזה קובע",
    "overtime_no_premium": "השעות הנוספות שולמו לפי שכר שעה רגיל, בלי תוספת 25%/50%",
}


def build_payslip(
    rng: random.Random,
    month: int,
    year: int,
    contract: ContractTerms,
    attendance: AttendanceReport,
    error: str | None = None,
) -> Payslip:
    """The payslip for one month, following the contract and the attendance report.

    With `error=None` the payslip is correct. With an error name from
    PLANTED_ERRORS, one realistic mistake is made on purpose.
    """
    base_salary = contract.base_salary
    hourly_rate = money(base_salary / STANDARD_MONTHLY_HOURS)

    # Hours and absences come from the attendance report
    ot125_hours, ot150_hours = monthly_overtime(attendance)
    vacation_used = Decimal(count_absences(attendance, "vacation"))
    sick_used = Decimal(count_absences(attendance, "sick"))
    work_days = len(attendance.days) - int(vacation_used) - int(sick_used)

    if error == "unpaid_overtime":
        ot125_hours = max(ot125_hours - Decimal(rng.randint(2, 4)), Decimal("0"))
    if error == "unpaid_overtime_1h":
        ot125_hours = max(ot125_hours - 1, Decimal("0"))
    if error == "extra_vacation_day":
        vacation_used += 1

    premium_125, premium_150 = Decimal("1.25"), Decimal("1.50")
    if error == "overtime_no_premium":
        premium_125 = premium_150 = Decimal("1")
    ot125_amount = money(ot125_hours * hourly_rate * premium_125)
    ot150_amount = money(ot150_hours * hourly_rate * premium_150)
    travel = contract.travel_allowance

    gross = base_salary + ot125_amount + ot150_amount + travel

    # Pension is calculated on base salary only (no overtime / travel)
    pensionable_salary = base_salary
    employer_percent = contract.pension_employer_percent
    if error == "low_pension":
        employer_percent = Decimal("5")
    if error == "pension_slightly_low":
        employer_percent -= Decimal("0.1")
    pension_employee = money(pensionable_salary * contract.pension_employee_percent / 100)
    pension_employer = money(pensionable_salary * employer_percent / 100)
    severance_employer = money(pensionable_salary * contract.severance_percent / 100)

    # Simplified approximations - not real tax brackets
    income_tax = money(gross * Decimal("0.10"))
    national_insurance = money(gross * Decimal("0.04"))
    health_tax = money(gross * Decimal("0.031"))
    total_deductions = income_tax + national_insurance + health_tax + pension_employee

    # Leave accrual comes from the contract
    vacation_accrued = money(contract.annual_vacation_days / 12)
    if error == "vacation_accrual_low":
        vacation_accrued -= Decimal("0.25")
    sick_accrued = contract.monthly_sick_days
    if error == "sick_not_accrued":
        # A common mistake: the law's 1.5 instead of the contract's better terms
        sick_accrued = Decimal("1.5") if contract.monthly_sick_days > Decimal("1.5") else Decimal("0")

    vacation_prev = Decimal(rng.randint(3, 18))
    sick_prev = Decimal(rng.randint(5, 40))
    vacation_balance = vacation_prev + vacation_accrued - vacation_used
    if error == "vacation_balance_error":
        vacation_balance -= 1

    return Payslip(
        period_month=month,
        period_year=year,
        employment_start_date=contract.start_date,
        job_percentage=contract.job_percentage,
        tax_credit_points=Decimal(rng.choice(["2.25", "2.75", "3.25", "4.25"])),
        work_days=work_days,
        regular_hours=STANDARD_MONTHLY_HOURS,
        base_salary=base_salary,
        hourly_rate=hourly_rate,
        overtime_125_hours=ot125_hours,
        overtime_125_amount=ot125_amount,
        overtime_150_hours=ot150_hours,
        overtime_150_amount=ot150_amount,
        travel_allowance=travel,
        gross_total=gross,
        income_tax=income_tax,
        national_insurance=national_insurance,
        health_tax=health_tax,
        pension_employee=pension_employee,
        total_deductions=total_deductions,
        net_pay=gross - total_deductions,
        pensionable_salary=pensionable_salary,
        pension_employer=pension_employer,
        severance_employer=severance_employer,
        vacation_days_previous_balance=vacation_prev,
        vacation_days_accrued=vacation_accrued,
        vacation_days_used=vacation_used,
        vacation_days_balance=vacation_balance,
        sick_days_previous_balance=sick_prev,
        sick_days_accrued=sick_accrued,
        sick_days_used=sick_used,
        sick_days_balance=sick_prev + sick_accrued - sick_used,
    )


def fmt(value: Decimal) -> str:
    return f"{value:,.2f}"


class HebrewPDF(FPDF):
    def __init__(self):
        super().__init__(format="A4")
        self.add_font("DejaVu", "", FONT_DIR / "DejaVuSans.ttf")
        self.add_font("DejaVu", "B", FONT_DIR / "DejaVuSans-Bold.ttf")
        # Shaping engine (uharfbuzz) + RTL so Hebrew renders in the right order
        self.set_text_shaping(use_shaping_engine=True, direction="rtl")
        self.set_auto_page_break(auto=True, margin=10)
        self.set_top_margin(8)

    def heading(self, text: str):
        self.set_font("DejaVu", "B", 12)
        self.set_fill_color(225, 232, 240)
        self.cell(0, 7, text, align="R", fill=True, new_x="LMARGIN", new_y="NEXT")
        self.ln(1)

    def field(self, label: str, value: str):
        self.set_font("DejaVu", "B", 9)
        self.cell(0, 5, f"{label}: ", align="R", new_x="LMARGIN", new_y="NEXT")
        self.set_y(self.get_y() - 5)
        self.set_font("DejaVu", "", 9)
        self.cell(150, 5, value, align="R", new_x="LMARGIN", new_y="NEXT")

    def table(self, headers: list[str], rows: list[list[str]], widths: list[int]):
        """Draw a table right-to-left: first column is the rightmost."""
        right = self.w - self.r_margin

        def draw(cells: list[str], bold: bool):
            # Break the page per row, not per cell, so a row never splits
            if self.get_y() + ROW_H > self.page_break_trigger:
                self.add_page()
            self.set_font("DejaVu", "B" if bold else "", 9)
            x = right
            y = self.get_y()
            for text, width in zip(cells, widths):
                x -= width
                self.set_xy(x, y)
                self.cell(width, ROW_H, text, border=1, align="R")
            self.set_xy(self.l_margin, y + ROW_H)

        draw(headers, bold=True)
        for row in rows:
            draw(row, bold=False)
        self.ln(2)

    def paragraph(self, text: str):
        """Wrapped body text, right-aligned."""
        self.set_font("DejaVu", "", 10)
        self.multi_cell(0, 6, text, align="R", new_x="LMARGIN", new_y="NEXT")
        self.ln(2)


def render_pdf(payslip: Payslip, identity: EmployeeIdentity, path: Path):
    pdf = HebrewPDF()
    pdf.add_page()

    pdf.set_font("DejaVu", "B", 16)
    pdf.cell(0, 8, f"תלוש שכר לחודש {payslip.period_month:02d}/{payslip.period_year}",
             align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)

    pdf.heading("פרטי המעסיק")
    pdf.field("שם המעסיק", identity.employer_name)
    pdf.field("ח.פ.", identity.employer_company_id)
    pdf.field("כתובת", identity.employer_address)
    pdf.ln(1)

    pdf.heading("פרטי העובד")
    pdf.field("שם העובד", identity.full_name)
    pdf.field("מספר זהות", identity.national_id)
    pdf.field("מספר עובד", identity.employee_number)
    pdf.field("תפקיד", identity.job_title)
    pdf.field("כתובת", identity.address)
    pdf.field("חשבון בנק", f"{identity.bank_name}, סניף {identity.bank_branch}, חשבון {identity.bank_account}")
    pdf.field("תאריך תחילת עבודה", payslip.employment_start_date.strftime("%d/%m/%Y"))
    pdf.field("אחוז משרה", f"{payslip.job_percentage:.0f}%")
    pdf.field("נקודות זיכוי", fmt(payslip.tax_credit_points))
    pdf.ln(1)

    pdf.heading("נתוני נוכחות")
    pdf.field("ימי עבודה", str(payslip.work_days))
    pdf.field("שעות רגילות", fmt(payslip.regular_hours))
    pdf.ln(1)

    pdf.heading("תשלומים")
    pdf.table(
        headers=["תיאור", "כמות", "תעריף", "סכום"],
        rows=[
            ["שכר בסיס", "", "", fmt(payslip.base_salary)],
            ["שעות נוספות 125%", fmt(payslip.overtime_125_hours),
             fmt(payslip.hourly_rate * Decimal("1.25")), fmt(payslip.overtime_125_amount)],
            ["שעות נוספות 150%", fmt(payslip.overtime_150_hours),
             fmt(payslip.hourly_rate * Decimal("1.50")), fmt(payslip.overtime_150_amount)],
            ["החזר נסיעות", "", "", fmt(payslip.travel_allowance)],
            ["סה\"כ ברוטו", "", "", fmt(payslip.gross_total)],
        ],
        widths=[70, 30, 30, 40],
    )
    pdf.field("ערך שעה", fmt(payslip.hourly_rate))
    pdf.ln(1)

    pdf.heading("ניכויים")
    pdf.table(
        headers=["תיאור", "סכום"],
        rows=[
            ["מס הכנסה", fmt(payslip.income_tax)],
            ["ביטוח לאומי", fmt(payslip.national_insurance)],
            ["מס בריאות", fmt(payslip.health_tax)],
            ["פנסיה - חלק עובד", fmt(payslip.pension_employee)],
            ["סה\"כ ניכויים", fmt(payslip.total_deductions)],
        ],
        widths=[100, 40],
    )

    pdf.heading("הפרשות מעסיק")
    pdf.field("שכר מבוטח", fmt(payslip.pensionable_salary))
    pdf.table(
        headers=["תיאור", "סכום"],
        rows=[
            ["פנסיה - חלק מעסיק", fmt(payslip.pension_employer)],
            ["פיצויים", fmt(payslip.severance_employer)],
        ],
        widths=[100, 40],
    )

    pdf.heading("יתרות ימי חופשה ומחלה")
    pdf.table(
        headers=["סוג", "יתרה קודמת", "צבירה", "ניצול", "יתרה"],
        rows=[
            ["חופשה", fmt(payslip.vacation_days_previous_balance), fmt(payslip.vacation_days_accrued),
             fmt(payslip.vacation_days_used), fmt(payslip.vacation_days_balance)],
            ["מחלה", fmt(payslip.sick_days_previous_balance), fmt(payslip.sick_days_accrued),
             fmt(payslip.sick_days_used), fmt(payslip.sick_days_balance)],
        ],
        widths=[40, 32, 32, 32, 32],
    )

    pdf.set_font("DejaVu", "B", 14)
    pdf.cell(0, 10, f"שכר נטו לתשלום: {fmt(payslip.net_pay)} ₪", align="R",
             new_x="LMARGIN", new_y="NEXT")

    pdf.output(str(path))

