"""Build and render a synthetic Hebrew employment contract.

Run through scripts.generate_case. All data is fake. The terms vary between
employees (e.g. 1.5 or 2 sick days a month) so the checks have something to
compare against.
"""

import random
from datetime import date
from decimal import Decimal
from pathlib import Path

from schemas import ContractTerms, EmployeeIdentity
from scripts.generate_payslip import HebrewPDF, fmt


def build_contract(rng: random.Random, year: int) -> ContractTerms:
    return ContractTerms(
        start_date=date(rng.randint(1980, year - 1), rng.randint(1, 12), 1),
        job_percentage=Decimal("100"),
        base_salary=Decimal(rng.randrange(9000, 80001, 500)),
        annual_vacation_days=Decimal(rng.choice([12, 14, 16, 18, 20])),
        monthly_sick_days=Decimal(rng.choice(["1.5", "1.5", "2"])),
        pension_employee_percent=Decimal("6"),
        pension_employer_percent=Decimal(rng.choice(["6.5", "7", "7.5"])),
        severance_percent=Decimal(rng.choice(["8.33", "6"])),
        travel_allowance=Decimal(rng.choice([0, 225, 315, 450])),
        notice_period_days=rng.choice([30, 30, 60]),
    )


def contract_sections(contract: ContractTerms, identity: EmployeeIdentity) -> list[dict]:
    """The numbered sections of the contract: [{"number", "title", "text"}, ...]."""
    if contract.travel_allowance > 0:
        travel_text = f"העובד יקבל החזר הוצאות נסיעה בסך {fmt(contract.travel_allowance)} ש\"ח לחודש."
    else:
        travel_text = "העובד אינו זכאי להחזר הוצאות נסיעה."

    sections = [
        ("תפקיד ותחילת עבודה",
         f"העובד יועסק בתפקיד {identity.job_title} החל מיום {contract.start_date:%d/%m/%Y}."),
        ("היקף משרה ושעות עבודה",
         f"העובד יועסק ב-{contract.job_percentage:.0f}% משרה, חמישה ימים בשבוע, 182 שעות בחודש."),
        ("שכר",
         f"שכר הבסיס החודשי של העובד יעמוד על {fmt(contract.base_salary)} ש\"ח ברוטו, "
         "וישולם עד היום התשיעי של כל חודש."),
        ("שעות נוספות",
         "עבודה בשעות נוספות תשולם לפי חוק שעות עבודה ומנוחה: 125% עבור שתי השעות הנוספות "
         "הראשונות ביום, ו-150% עבור כל שעה נוספת מעבר לכך."),
        ("חופשה שנתית",
         f"העובד יהיה זכאי ל-{contract.annual_vacation_days:.0f} ימי חופשה בתשלום בכל שנת עבודה, "
         "שייצברו באופן יחסי בכל חודש."),
        ("ימי מחלה",
         f"העובד יצבור {contract.monthly_sick_days} ימי מחלה בגין כל חודש עבודה. "
         "דמי מחלה ישולמו לפי חוק דמי מחלה."),
        ("פנסיה ופיצויים",
         f"המעסיק יפריש לקרן פנסיה {contract.pension_employer_percent}% משכר הבסיס, "
         f"וכן {contract.severance_percent}% לפיצויים. משכר העובד ינוכו "
         f"{contract.pension_employee_percent}% לקרן הפנסיה."),
        ("החזר הוצאות נסיעה", travel_text),
        ("הודעה מוקדמת",
         f"כל צד רשאי להביא הסכם זה לסיומו בהודעה מוקדמת בכתב של {contract.notice_period_days} ימים."),
        ("סודיות",
         "העובד מתחייב לשמור בסודיות כל מידע שיגיע אליו במסגרת עבודתו, גם לאחר סיום ההעסקה."),
    ]
    return [
        {"number": number, "title": title, "text": text}
        for number, (title, text) in enumerate(sections, start=1)
    ]


def render_contract_pdf(contract: ContractTerms, identity: EmployeeIdentity, path: Path):
    pdf = HebrewPDF()
    pdf.add_page()

    pdf.set_font("DejaVu", "B", 16)
    pdf.cell(0, 10, "הסכם העסקה אישי", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.heading("הצדדים להסכם")
    pdf.field("שם המעסיק", identity.employer_name)
    pdf.field("ח.פ.", identity.employer_company_id)
    pdf.field("כתובת", identity.employer_address)
    pdf.ln(1)
    pdf.field("שם העובד", identity.full_name)
    pdf.field("מספר זהות", identity.national_id)
    pdf.field("כתובת", identity.address)
    pdf.ln(3)

    for section in contract_sections(contract, identity):
        pdf.set_font("DejaVu", "B", 11)
        pdf.cell(0, 7, f"סעיף {section['number']} - {section['title']}", align="R",
                 new_x="LMARGIN", new_y="NEXT")
        pdf.paragraph(section["text"])

    pdf.ln(4)
    pdf.field("חתימת המעסיק", identity.employer_name)
    pdf.field("חתימת העובד", identity.full_name)

    pdf.output(str(path))
