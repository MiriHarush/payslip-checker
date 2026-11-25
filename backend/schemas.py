from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, Field


def parse_number(value: object) -> object:
    """Accept "42,000.00" as well as "42000.00" - an LLM may copy the thousands separator."""
    if isinstance(value, str):
        return value.replace(",", "").strip()
    return value


# A Decimal that also accepts numbers written with thousands separators
Number = Annotated[Decimal, BeforeValidator(parse_number)]


class Payslip(BaseModel):
    """Financial data of a single monthly payslip (v1: one fixed format).

    Contains no PII - this is what the LLM extracts and what our Python
    calculation tools will check.
    """

    period_month: int = Field(ge=1, le=12)
    period_year: int

    # Employment terms - drive entitlements (vacation, recuperation pay)
    employment_start_date: date
    job_percentage: Number
    tax_credit_points: Number  # explained only, income tax is not verified in v1

    # Attendance summary printed on the payslip
    work_days: int
    regular_hours: Number

    # Payments
    base_salary: Number
    hourly_rate: Number
    overtime_125_hours: Number
    overtime_125_amount: Number
    overtime_150_hours: Number
    overtime_150_amount: Number
    travel_allowance: Number
    gross_total: Number

    # Deductions
    income_tax: Number
    national_insurance: Number
    health_tax: Number
    pension_employee: Number
    total_deductions: Number

    net_pay: Number

    # Employer contributions (not deducted from the employee)
    pensionable_salary: Number
    pension_employer: Number
    severance_employer: Number

    # Leave: previous balance + accrued - used = balance
    vacation_days_previous_balance: Number
    vacation_days_accrued: Number
    vacation_days_used: Number
    vacation_days_balance: Number
    sick_days_previous_balance: Number
    sick_days_accrued: Number
    sick_days_used: Number
    sick_days_balance: Number


class ContractTerms(BaseModel):
    """The employment terms written in a personal employment contract.

    The law sets minimums; a contract may give more (never less). The checks
    on Day 5 compare the payslip against these terms and the law.
    """

    start_date: date
    job_percentage: Number
    base_salary: Number
    annual_vacation_days: Number
    monthly_sick_days: Number
    pension_employee_percent: Number
    pension_employer_percent: Number
    severance_percent: Number
    travel_allowance: Number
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


class Finding(BaseModel):
    """The result of one check."""

    check: str  # short id, e.g. "overtime_125"
    title: str  # Hebrew title shown to the user
    ok: bool
    expected: Number  # what the payslip should show
    actual: Number  # what the payslip shows
    unit: str  # "שעות", "ימים" or "₪"
    sources: list[str]  # where "expected" comes from, e.g. ["דוח נוכחות"]


class PayslipAnalysis(BaseModel):
    """Response of POST /payslips."""

    payslip: Payslip
    # The exact text that was sent to the LLM - lets the user verify no PII left
    redacted_text: str
    # Placeholders that were hidden, e.g. ["[NAME_1]", "[ID_1]"] - never the real values
    hidden_fields: list[str]
    # Results of the payslip checks (more checks run when contract + attendance are known)
    findings: list[Finding] = []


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


class ChatResponse(BaseModel):
    """Response of POST /chat."""

    answer: str
    sources: list[ChatSource]
    # Tools the LLM called, e.g. ["search_documents", "get_payslip_findings"]
    tools_used: list[str] = []


class AttendanceDay(BaseModel):
    """One work day in an attendance report."""

    day: date
    hours: Number  # hours worked; 0 on an absence day
    absence: Literal["vacation", "sick"] | None = None  # only these two values are allowed


class AttendanceReport(BaseModel):
    """A monthly attendance report (דוח נוכחות): one row per work day."""

    month: int = Field(ge=1, le=12)
    year: int
    days: list[AttendanceDay]


class SampleEmployee(BaseModel):
    """A synthetic demo employee, as shown on its card (all details are made up)."""

    id: str  # "001" - also the suffix of its documents (contract_001...)
    first_name: str
    seniority_years: int
    base_salary: Number
