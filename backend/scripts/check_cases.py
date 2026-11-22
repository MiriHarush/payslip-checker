"""End-to-end check of every synthetic case, from the PDFs, with the real LLM.

Usage (inside the backend container - calls the Gemini API, 3 calls per case):
    python -m scripts.check_cases

For each case: were the planted errors caught, and were there false alarms?
"""

import json
from pathlib import Path

from analysis import analyze_case
from schemas import AttendanceReport, ContractTerms

SYNTHETIC_DIR = Path("data/synthetic")


def main():
    caught = missed = false_alarms = 0

    for payslip_pdf in sorted(SYNTHETIC_DIR.glob("payslip_*.pdf")):
        case = payslip_pdf.stem.removeprefix("payslip_")
        planted = json.loads(payslip_pdf.with_suffix(".json").read_text(encoding="utf-8"))["planted_error"]

        result = analyze_case(
            payslip_pdf,
            SYNTHETIC_DIR / f"contract_{case}.pdf",
            SYNTHETIC_DIR / f"attendance_{case}.pdf",
        )
        failed = [f.check for f in result.findings if not f.ok]

        # Extraction accuracy for the two new document types
        truth_contract = ContractTerms(**json.loads((SYNTHETIC_DIR / f"contract_{case}.json").read_text(encoding="utf-8"))["contract"])
        truth_attendance = AttendanceReport(**json.loads((SYNTHETIC_DIR / f"attendance_{case}.json").read_text(encoding="utf-8"))["attendance"])
        extraction = "extraction ok" if (result.contract == truth_contract and result.attendance == truth_attendance) else "EXTRACTION DIFFERS"

        if planted:
            if failed:
                caught += 1
            else:
                missed += 1
        extra = len(failed) - (1 if planted and failed else 0)
        false_alarms += max(extra, 0)

        print(f"{case}  planted: {planted or '-':24} found: {', '.join(failed) or '-':30} {extraction}")

    print(f"\nPlanted errors caught: {caught}/{caught + missed}   False alarms: {false_alarms}")


if __name__ == "__main__":
    main()
