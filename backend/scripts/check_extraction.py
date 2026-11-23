"""Run the full pipeline on every synthetic payslip and report accuracy.

Usage (inside the backend container - calls the real Gemini API):
    python -m scripts.check_extraction
"""

import json
from pathlib import Path

from evaluate import compare_payslips
from extract import extract_text
from llm import extract_payslip, get_provider
from redact import redact
from schemas import Payslip

SYNTHETIC_DIR = Path("data/synthetic")


def main():
    total_fields = len(Payslip.model_fields)
    print(f"Model: {get_provider().describe()}\n")

    for pdf_path in sorted(SYNTHETIC_DIR.glob("payslip_*.pdf")):
        truth_data = json.loads(pdf_path.with_suffix(".json").read_text(encoding="utf-8"))
        truth = Payslip(**truth_data["payslip"])

        text = extract_text(pdf_path)
        redacted, _ = redact(text)
        extracted = extract_payslip(redacted)

        wrong = compare_payslips(extracted, truth)
        print(f"{pdf_path.name}: {total_fields - len(wrong)}/{total_fields} fields correct")
        for field in wrong:
            print(f"    {field}: got {getattr(extracted, field)}, expected {getattr(truth, field)}")


if __name__ == "__main__":
    main()
