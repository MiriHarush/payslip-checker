"""Generate a synthetic employee "case": contract, attendance report and payslip.

Usage (inside the backend container):
    python -m scripts.generate_case --seed 1 --name 001
    python -m scripts.generate_case --seed 5 --name 005 --error unpaid_overtime

Writes to data/synthetic/:
    contract_001.pdf   + contract_001.json    (terms, sections, identity)
    attendance_001.pdf + attendance_001.json  (one row per work day)
    payslip_001.pdf    + payslip_001.json     (payslip data, identity, planted error)
The JSON files are the ground truth: what the PDFs really contain.
"""

import argparse
import json
import random
from pathlib import Path

from faker import Faker

from scripts.generate_attendance import build_attendance, render_attendance_pdf
from scripts.generate_contract import build_contract, contract_sections, render_contract_pdf
from scripts.generate_payslip import PLANTED_ERRORS, build_identity, build_payslip, render_pdf

OUT_DIR = Path("data/synthetic")


def write_json(path: Path, data: dict):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def generate_case(
    seed: int,
    name: str,
    out_dir: Path = OUT_DIR,
    error: str | None = None,
    month: int = 10,
    year: int = 2026,
) -> None:
    """Write one employee's contract, attendance report and payslip (PDF + ground-truth JSON)."""
    rng = random.Random(seed)
    fake = Faker("he_IL")
    fake.seed_instance(seed)

    # Same employee in all documents; the payslip follows the contract and the attendance
    identity = build_identity(fake, rng)
    contract = build_contract(rng, year)
    attendance = build_attendance(rng, month, year)
    payslip = build_payslip(rng, month, year, contract, attendance, error=error)

    out_dir.mkdir(parents=True, exist_ok=True)
    contract_path = out_dir / f"contract_{name}"
    attendance_path = out_dir / f"attendance_{name}"
    payslip_path = out_dir / f"payslip_{name}"

    render_contract_pdf(contract, identity, contract_path.with_suffix(".pdf"))
    write_json(contract_path.with_suffix(".json"), {
        "contract": contract.model_dump(mode="json"),
        "sections": contract_sections(contract, identity),
        "identity": identity.model_dump(),
    })

    render_attendance_pdf(attendance, identity, attendance_path.with_suffix(".pdf"))
    write_json(attendance_path.with_suffix(".json"), {
        "attendance": attendance.model_dump(mode="json"),
        "identity": identity.model_dump(),
    })

    render_pdf(payslip, identity, payslip_path.with_suffix(".pdf"))
    write_json(payslip_path.with_suffix(".json"), {
        "payslip": payslip.model_dump(mode="json"),
        "identity": identity.model_dump(),
        "planted_error": error,  # None = a correct payslip
    })


def main():
    parser = argparse.ArgumentParser(description="Generate a synthetic contract + attendance + payslip")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--name", default="001", help="Suffix for the output files")
    parser.add_argument("--month", type=int, default=10)
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--error", choices=sorted(PLANTED_ERRORS), help="Plant one mistake in the payslip")
    args = parser.parse_args()

    generate_case(args.seed, args.name, error=args.error, month=args.month, year=args.year)
    error_note = f" (planted error: {args.error})" if args.error else ""
    print(f"Wrote case {args.name}: contract, attendance, payslip{error_note}")


if __name__ == "__main__":
    main()
