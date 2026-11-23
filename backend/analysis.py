"""The full analysis of one employee: three PDFs in, findings out.

    PDF -> text -> hide PII -> LLM extracts structured data -> Python checks

The LLM only reads documents; every comparison is done by checks.py.
"""

from pathlib import Path

from pydantic import BaseModel

from checks import run_all_checks
from extract import extract_text
from llm import extract_attendance, extract_contract_terms, extract_payslip
from redact import redact
from schemas import AttendanceReport, ContractTerms, Finding, Payslip


class CaseAnalysis(BaseModel):
    payslip: Payslip
    contract: ContractTerms
    attendance: AttendanceReport
    findings: list[Finding]


def read_redacted(pdf_path: Path) -> str:
    redacted, _ = redact(extract_text(pdf_path))
    return redacted


def analyze_case(payslip_pdf: Path, contract_pdf: Path, attendance_pdf: Path) -> CaseAnalysis:
    payslip = extract_payslip(read_redacted(payslip_pdf))
    contract = extract_contract_terms(read_redacted(contract_pdf))
    attendance = extract_attendance(read_redacted(attendance_pdf))
    return CaseAnalysis(
        payslip=payslip,
        contract=contract,
        attendance=attendance,
        findings=run_all_checks(payslip, contract, attendance),
    )


def extract_contract_and_attendance(contract_pdf: Path, attendance_pdf: Path) -> tuple[ContractTerms, AttendanceReport]:
    """The two documents the payslip is checked against."""
    contract = extract_contract_terms(read_redacted(contract_pdf))
    attendance = extract_attendance(read_redacted(attendance_pdf))
    return contract, attendance
