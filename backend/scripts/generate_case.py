"""Generate a synthetic employee "case": a contract and a payslip that follows it.

Usage (inside the backend container):
    python -m scripts.generate_case --seed 1 --name 001

Writes to data/synthetic/:
    contract_001.pdf + contract_001.json   (terms, sections, identity)
    payslip_001.pdf  + payslip_001.json    (payslip data, identity)
The JSON files are the ground truth: what the PDFs really contain.
"""

import argparse
import json
import random
from pathlib import Path

from faker import Faker

from scripts.generate_contract import build_contract, contract_sections, render_contract_pdf
from scripts.generate_payslip import build_identity, build_payslip, render_pdf

OUT_DIR = Path("data/synthetic")


def write_json(path: Path, data: dict):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Generate a synthetic contract + payslip")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--name", default="001", help="Suffix for the output files")
    parser.add_argument("--month", type=int, default=10)
    parser.add_argument("--year", type=int, default=2026)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    fake = Faker("he_IL")
    fake.seed_instance(args.seed)

    # Same employee in both documents; the payslip follows the contract terms
    identity = build_identity(fake, rng)
    contract = build_contract(rng, args.year)
    payslip = build_payslip(rng, args.month, args.year, contract)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    contract_path = OUT_DIR / f"contract_{args.name}"
    payslip_path = OUT_DIR / f"payslip_{args.name}"

    render_contract_pdf(contract, identity, contract_path.with_suffix(".pdf"))
    write_json(contract_path.with_suffix(".json"), {
        "contract": contract.model_dump(mode="json"),
        "sections": contract_sections(contract, identity),
        "identity": identity.model_dump(),
    })

    render_pdf(payslip, identity, payslip_path.with_suffix(".pdf"))
    write_json(payslip_path.with_suffix(".json"), {
        "payslip": payslip.model_dump(mode="json"),
        "identity": identity.model_dump(),
    })

    print(f"Wrote {contract_path}.pdf/.json and {payslip_path}.pdf/.json")


if __name__ == "__main__":
    main()
