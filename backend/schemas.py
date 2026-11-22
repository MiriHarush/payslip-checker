from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field


class Payslip(BaseModel):
    """Financial data of a single monthly payslip (v1: one fixed format).

    Contains no PII - this is what the LLM extracts and what our Python
    calculation tools will check.
    """

    period_month: int = Field(ge=1, le=12)
    period_year: int

    # Employment terms - drive entitlements (vacation, recuperation pay)
    employment_start_date: date
    job_percentage: Decimal
    tax_credit_points: Decimal  # explained only, income tax is not verified in v1

    # Attendance summary printed on the payslip
    work_days: int
    regular_hours: Decimal

    # Payments
    base_salary: Decimal
    hourly_rate: Decimal
    overtime_125_hours: Decimal
    overtime_125_amount: Decimal
    overtime_150_hours: Decimal
    overtime_150_amount: Decimal
    travel_allowance: Decimal
    gross_total: Decimal

    # Deductions
    income_tax: Decimal
    national_insurance: Decimal
    health_tax: Decimal
    pension_employee: Decimal
    total_deductions: Decimal

    net_pay: Decimal

    # Employer contributions (not deducted from the employee)
    pensionable_salary: Decimal
    pension_employer: Decimal
    severance_employer: Decimal

    # Leave: previous balance + accrued - used = balance
    vacation_days_previous_balance: Decimal
    vacation_days_accrued: Decimal
    vacation_days_used: Decimal
    vacation_days_balance: Decimal
    sick_days_previous_balance: Decimal
    sick_days_accrued: Decimal
    sick_days_used: Decimal
    sick_days_balance: Decimal


class ContractTerms(BaseModel):
    """The employment terms written in a personal employment contract.

    The law sets minimums; a contract may give more (never less). The checks
    on Day 5 compare the payslip against these terms and the law.
    """

    start_date: date
    job_percentage: Decimal
    base_salary: Decimal
    annual_vacation_days: Decimal
    monthly_sick_days: Decimal
    pension_employee_percent: Decimal
    pension_employer_percent: Decimal
    severance_percent: Decimal
    travel_allowance: Decimal
    notice_period_days: int


class EmployeeIdentity(BaseModel):
    """PII printed on the payslip. Never sent to the LLM."""

    full_name: str
    national_id: str
    address: str
    bank_name: str
    bank_branch: str
    bank_account: str
    employee_number: str
    job_title: str
    employer_name: str
    employer_company_id: str
    employer_address: str


class PayslipAnalysis(BaseModel):
    """Response of POST /payslips."""

    payslip: Payslip
    # The exact text that was sent to the LLM - lets the user verify no PII left
    redacted_text: str
    # Placeholders that were hidden, e.g. ["[NAME_1]", "[ID_1]"] - never the real values
    hidden_fields: list[str]


class ChatRequest(BaseModel):
    """Body of POST /chat."""

    document: str  # which contract to ask about, e.g. "contract_002"
    question: str = Field(min_length=1, max_length=500)


class ChatSource(BaseModel):
    """One section the answer is based on - shown to the user as a citation."""

    document: str  # "contract_002" or "labor_law"
    section_number: int
    title: str
    text: str
    similarity: float


class ChatAnswer(BaseModel):
    """What the LLM returns: the answer and which numbered sources it used."""

    answer: str
    source_ids: list[int]


class ChatResponse(BaseModel):
    """Response of POST /chat."""

    answer: str
    sources: list[ChatSource]


class AttendanceDay(BaseModel):
    """One work day in an attendance report."""

    day: date
    hours: Decimal  # hours worked; 0 on an absence day
    absence: str | None = None  # None, "vacation" or "sick"


class AttendanceReport(BaseModel):
    """A monthly attendance report (דוח נוכחות): one row per work day."""

    month: int = Field(ge=1, le=12)
    year: int
    days: list[AttendanceDay]
