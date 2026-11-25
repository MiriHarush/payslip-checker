"""Evals: measure the whole pipeline against synthetic cases with known answers.

Two questions, measured separately:
1. Extraction - did the LLM read each document correctly? (field by field vs ground truth)
2. Detection  - did the checks catch the planted error, and only it? (no false alarms)
"""

from pydantic import BaseModel

from schemas import AttendanceReport, Payslip

# Which check should catch each planted error type
CATCHES = {
    "unpaid_overtime": "overtime_125",
    "sick_not_accrued": "sick_accrual",
    "low_pension": "pension_employer",
    "vacation_balance_error": "vacation_balance",
    "extra_vacation_day": "vacation_used",
    "unpaid_overtime_1h": "overtime_125",
    "pension_slightly_low": "pension_employer",
    "vacation_accrual_low": "vacation_accrual",    # no such check yet - let's see what happens
    "overtime_no_premium": "overtime_amounts",     # no such check yet
}


def compare_models(extracted: BaseModel, truth: BaseModel) -> list[str]:
    """Names of the fields where `extracted` differs from `truth` (works for any schema)."""
    wrong_fields = []
    for field_name in type(truth).model_fields:
        if getattr(extracted, field_name) != getattr(truth, field_name):
            wrong_fields.append(field_name)
    return wrong_fields


def compare_payslips(extracted: Payslip, truth: Payslip) -> list[str]:
    """Return the names of the fields where `extracted` differs from `truth`.

    An empty list means the extraction is perfect.

        compare_payslips(same, same)            -> []
        compare_payslips(wrong_net_pay, truth)  -> ["net_pay"]
    """
    wrong_fields = []
    for field_name in Payslip.model_fields:
        if getattr(extracted, field_name) != getattr(truth, field_name):
            wrong_fields.append(field_name)
    return wrong_fields


def compare_attendance(extracted: AttendanceReport, truth: AttendanceReport) -> int:
    """How many rows (days) were read wrong - a missing or extra row counts as wrong."""
    wrong = abs(len(extracted.days) - len(truth.days))
    for got, expected in zip(extracted.days, truth.days):
        if got != expected:
            wrong += 1
    return wrong


# ------------------------------------------------------------- summaries ---


def recall_by_error(results: list[dict]) -> dict[str, tuple[int, int]]:
    """Per planted error type: (cases where it was caught, cases with that error).

    "Caught" means the check that should catch it (CATCHES) failed.
    Cases without a planted error are skipped.

        recall_by_error([
            {"planted_error": "low_pension", "failed_checks": ["pension_employer"]},
            {"planted_error": "low_pension", "failed_checks": []},
            {"planted_error": None, "failed_checks": []},
        ])
        -> {"low_pension": (1, 2)}
    """
    summary = {}
    for result in results:
        error = result["planted_error"]
        if error is None:
            continue

        caught, total = summary.get(error, (0, 0))
        if CATCHES[error] in result["failed_checks"]:
            caught += 1
        summary[error] = (caught, total + 1)

    return summary 


def false_alarms(results: list[dict]) -> int:
    """Failed checks that are NOT explained by the planted error, over all cases."""
    count = 0
    for result in results:
        expected_failure = CATCHES.get(result["planted_error"])
        count += sum(1 for check in result["failed_checks"] if check != expected_failure)
    return count
