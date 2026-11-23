"""Run the evals: 30 synthetic employees, end to end, with the configured LLM.

Usage (inside the backend container - 3 LLM calls per case):
    python -m scripts.run_evals              # the full set
    python -m scripts.run_evals --limit 3    # a quick try

The eval set (data/evals/) is generated once from fixed seeds, so every run and every
model is measured on exactly the same cases. Results go to data/eval_results/.
"""

import argparse
import json
import re
import time
from datetime import datetime
from pathlib import Path

from analysis import analyze_case
from evaluate import compare_attendance, compare_models, false_alarms, recall_by_error
from llm import get_provider
from schemas import AttendanceReport, ContractTerms, Payslip
from scripts.generate_case import generate_case
from scripts.generate_payslip import PLANTED_ERRORS

EVAL_DIR = Path("data/evals")
RESULTS_DIR = Path("data/eval_results")

CORRECT_CASES = 10
CASES_PER_ERROR = 4  # x 5 error types = 20 cases with a planted error


def eval_set() -> list[tuple[int, str, str | None]]:
    """(seed, name, planted error) for every case - fixed, so runs are comparable."""
    cases = [(100 + i, f"e{i:03d}", None) for i in range(1, CORRECT_CASES + 1)]
    seed = 200
    for error in sorted(PLANTED_ERRORS):
        for _ in range(CASES_PER_ERROR):
            seed += 1
            cases.append((seed, f"e{seed:03d}", error))
    return cases


def ensure_eval_set(cases: list[tuple[int, str, str | None]]) -> None:
    for seed, name, error in cases:
        if not (EVAL_DIR / f"payslip_{name}.pdf").exists():
            generate_case(seed, name, out_dir=EVAL_DIR, error=error)


def read_truth(kind: str, name: str) -> dict:
    return json.loads((EVAL_DIR / f"{kind}_{name}.json").read_text(encoding="utf-8"))


def run_case(name: str, planted_error: str | None) -> dict:
    started = time.time()
    try:
        result = analyze_case(
            EVAL_DIR / f"payslip_{name}.pdf",
            EVAL_DIR / f"contract_{name}.pdf",
            EVAL_DIR / f"attendance_{name}.pdf",
        )
    except Exception as error:  # a failed case is recorded, not fatal for the whole run
        return {"case": name, "planted_error": planted_error, "error": str(error)[:200], "failed_checks": []}

    return {
        "case": name,
        "planted_error": planted_error,
        "failed_checks": [f.check for f in result.findings if not f.ok],
        "payslip_wrong_fields": compare_models(result.payslip, Payslip(**read_truth("payslip", name)["payslip"])),
        "contract_wrong_fields": compare_models(result.contract, ContractTerms(**read_truth("contract", name)["contract"])),
        "attendance_wrong_rows": compare_attendance(
            result.attendance, AttendanceReport(**read_truth("attendance", name)["attendance"])
        ),
        "attendance_rows": len(read_truth("attendance", name)["attendance"]["days"]),
        "seconds": round(time.time() - started, 1),
    }


def summarize(results: list[dict]) -> dict:
    ok = [r for r in results if "error" not in r]
    payslip_fields = len(Payslip.model_fields) * len(ok)
    contract_fields = len(ContractTerms.model_fields) * len(ok)
    attendance_rows = sum(r["attendance_rows"] for r in ok)
    recall = recall_by_error(ok)
    caught = sum(c for c, _ in recall.values())
    planted = sum(t for _, t in recall.values())
    return {
        "cases": len(results),
        "failed_runs": len(results) - len(ok),
        "extraction": {
            "payslip_fields_correct": f"{payslip_fields - sum(len(r['payslip_wrong_fields']) for r in ok)}/{payslip_fields}",
            "contract_fields_correct": f"{contract_fields - sum(len(r['contract_wrong_fields']) for r in ok)}/{contract_fields}",
            "attendance_rows_correct": f"{attendance_rows - sum(r['attendance_wrong_rows'] for r in ok)}/{attendance_rows}",
        },
        "detection": {
            "planted_errors_caught": f"{caught}/{planted}",
            "by_error": {error: f"{c}/{t}" for error, (c, t) in sorted(recall.items())},
            "false_alarms": false_alarms(ok),
        },
        "avg_seconds_per_case": round(sum(r["seconds"] for r in ok) / max(len(ok), 1), 1),
    }


def save(out: Path, data: dict) -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Run the end-to-end evals")
    parser.add_argument("--limit", type=int, help="Only the first N cases")
    parser.add_argument("--summarize", type=Path, help="Only (re)compute the summary of a saved results file")
    args = parser.parse_args()

    if args.summarize:
        data = json.loads(args.summarize.read_text(encoding="utf-8"))
        data["summary"] = summarize(data["cases"])
        save(args.summarize, data)
        print(f"Model: {data['model']}\n" + json.dumps(data["summary"], indent=2, ensure_ascii=False))
        return

    cases = eval_set()
    ensure_eval_set(cases)
    if args.limit:
        cases = cases[: args.limit]

    model = get_provider().describe()
    print(f"Model: {model}   Cases: {len(cases)}\n", flush=True)

    results = []
    for _, name, planted_error in cases:
        result = run_case(name, planted_error)
        results.append(result)
        status = f"ERROR {result['error']}" if "error" in result else (
            f"found {result['failed_checks'] or '-'}  extraction misses: "
            f"payslip {len(result['payslip_wrong_fields'])}, contract {len(result['contract_wrong_fields'])}, "
            f"attendance {result['attendance_wrong_rows']}"
        )
        print(f"{name}  planted: {planted_error or '-':24} {status}", flush=True)

    # Save the raw results first - the summary can always be recomputed from them
    slug = re.sub(r"[^a-z0-9.]+", "-", model.lower()).strip("-")
    out = RESULTS_DIR / f"{slug}.json"
    data = {"model": model, "date": datetime.now().isoformat(timespec="minutes"), "cases": results}
    save(out, data)
    print(f"\nSaved {out}")

    data["summary"] = summarize(results)
    save(out, data)
    print(json.dumps(data["summary"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
