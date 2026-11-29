"""Precompute everything the public demo can show, as static JSON files.

The demo's inputs are a closed set - 8 synthetic employees x 6 ready-made questions -
so every possible result can be computed once, ahead of time. The public site then
serves these files: no backend, no database, no LLM, no API key online.

Usage (needs the db container and the LLM; resumable - files that exist are skipped):
    docker compose run --rm backend python -m scripts.build_static_demo

Writes to data/static_demo/ - then copy it to frontend/public/demo/, which is committed:
    config.json                      demo mode + the ready-made questions
    samples.json                     the employee cards
    samples/<id>.json                payslip analysis with findings
    chat/contract_<id>/<n>.json      answer to ready-made question number n
"""

import json
from pathlib import Path

import main
from schemas import ChatRequest

OUT_DIR = Path("data/static_demo")


def write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def main_() -> None:
    if not main.DEMO_MODE:
        raise SystemExit("Run with DEMO_MODE=true - the static demo must match the public demo")

    write(OUT_DIR / "config.json", {"demo_mode": True, "demo_questions": main.DEMO_QUESTIONS})
    employees = main.list_samples()
    write(OUT_DIR / "samples.json", [e.model_dump(mode="json") for e in employees])
    print(f"{len(employees)} employees, {len(main.DEMO_QUESTIONS)} questions each\n", flush=True)

    for employee in employees:
        analysis_file = OUT_DIR / "samples" / f"{employee.id}.json"
        if not analysis_file.exists():
            analysis = main.analyze_sample(employee.id)
            write(analysis_file, analysis.model_dump(mode="json"))
        gaps = [f["check"] for f in json.loads(analysis_file.read_text(encoding="utf-8"))["findings"] if not f["ok"]]
        print(f"{employee.id} {employee.first_name}: analysis ready, gaps: {gaps or '-'}", flush=True)

        document = f"contract_{employee.id}"
        for number, question in enumerate(main.DEMO_QUESTIONS):
            answer_file = OUT_DIR / "chat" / document / f"{number}.json"
            if answer_file.exists():
                continue
            response = main.chat(ChatRequest(document=document, question=question))
            write(answer_file, response.model_dump(mode="json"))
            print(f"   q{number}: {response.answer[:70]}", flush=True)

    print(f"\nDone. Files in {OUT_DIR}")


if __name__ == "__main__":
    main_()
