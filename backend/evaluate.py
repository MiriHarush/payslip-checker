"""Measure how well the pipeline extracts payslips, against the ground truth.

This is the seed of the Day 6 evals.
"""

from schemas import Payslip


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
