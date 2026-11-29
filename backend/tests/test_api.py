import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import main
from schemas import Payslip

SYNTHETIC_DIR = Path(__file__).parent.parent / "data" / "synthetic"
PDF_PATH = SYNTHETIC_DIR / "payslip_001.pdf"

# No `with` block -> the startup code (database connection) does not run
client = TestClient(main.app)


@pytest.fixture(autouse=True)
def local_mode(monkeypatch):
    """Most tests exercise uploads, so run them as a local (non-demo) install."""
    monkeypatch.setattr(main, "DEMO_MODE", False)


def load_truth() -> Payslip:
    data = json.loads(PDF_PATH.with_suffix(".json").read_text(encoding="utf-8"))
    return Payslip(**data["payslip"])


@pytest.fixture
def fake_llm(monkeypatch):
    """Replace the real Gemini call with a fake that returns the ground truth.

    Records the text it received, so tests can check what would be sent.
    """
    received = []

    def fake_extract_payslip(redacted_text: str) -> Payslip:
        received.append(redacted_text)
        return load_truth()

    monkeypatch.setattr(main, "extract_payslip", fake_extract_payslip)
    return received


def upload(filename: str, content: bytes):
    return client.post("/payslips", files={"file": (filename, content, "application/pdf")})


def test_upload_payslip_returns_extracted_data(fake_llm):
    response = upload("payslip.pdf", PDF_PATH.read_bytes())

    assert response.status_code == 200
    body = response.json()
    assert Payslip(**body["payslip"]) == load_truth()
    assert "[NAME_1]" in body["hidden_fields"]


def test_llm_never_receives_pii(fake_llm):
    truth = json.loads(PDF_PATH.with_suffix(".json").read_text(encoding="utf-8"))
    upload("payslip.pdf", PDF_PATH.read_bytes())

    sent_to_llm = fake_llm[0]
    assert truth["identity"]["full_name"] not in sent_to_llm
    assert truth["identity"]["national_id"] not in sent_to_llm


def test_rejects_non_pdf(fake_llm):
    response = upload("notes.txt", b"hello, this is not a pdf")
    assert response.status_code == 400
    assert fake_llm == []  # never reached the LLM


def test_rejects_too_large_file(fake_llm):
    response = upload("big.pdf", b"%PDF" + b"0" * main.MAX_UPLOAD_BYTES)
    assert response.status_code == 413


def test_llm_failure_returns_502(monkeypatch):
    def broken_llm(redacted_text: str) -> Payslip:
        raise RuntimeError("503 UNAVAILABLE")

    monkeypatch.setattr(main, "extract_payslip", broken_llm)
    response = upload("payslip.pdf", PDF_PATH.read_bytes())
    assert response.status_code == 502


def test_chat_returns_answer_with_sources(monkeypatch):
    """The endpoint passes the question to rag.answer and returns its result."""
    from contextlib import nullcontext

    from schemas import ChatResponse, ChatSource

    def fake_answer(conn, question, document, get_analysis):
        return ChatResponse(
            answer=f"תשובה על {document}",
            sources=[ChatSource(document=document, section_number=6, title="ימי מחלה",
                                text="העובד יצבור 2 ימי מחלה", similarity=0.77)],
        )

    monkeypatch.setattr(main, "connect", lambda: nullcontext(None))
    monkeypatch.setattr(main.assistant, "answer", fake_answer)

    response = client.post("/chat", json={"document": "contract_002", "question": "כמה ימי מחלה?"})

    assert response.status_code == 200
    assert response.json()["answer"] == "תשובה על contract_002"
    assert response.json()["sources"][0]["section_number"] == 6


def test_chat_rejects_empty_question():
    response = client.post("/chat", json={"document": "contract_002", "question": ""})
    assert response.status_code == 422


def test_list_samples():
    response = client.get("/samples")
    assert response.status_code == 200
    employees = response.json()
    # Every sample is listed once, in the display order (mixed: with and without gaps)
    assert [e["id"] for e in employees] == main.DISPLAY_ORDER
    first = employees[0]
    assert first["first_name"]  # a synthetic name for the card
    assert first["seniority_years"] >= 0


def test_analyze_sample_uses_cache(fake_llm, monkeypatch):
    monkeypatch.setattr(main, "_sample_cache", {})
    monkeypatch.setattr(main, "extract_contract_and_attendance", fake_contract_and_attendance)
    first = client.post("/samples/001")
    second = client.post("/samples/001")

    assert first.status_code == 200
    assert first.json() == second.json()
    assert len(fake_llm) == 1  # the LLM was called only once


def test_unknown_sample_is_rejected(fake_llm):
    response = client.post("/samples/..%2F..%2Fetc%2Fpasswd")
    assert response.status_code == 404
    assert fake_llm == []


def fake_contract_and_attendance(contract_pdf, attendance_pdf):
    """Ground truth instead of the LLM, for sample 001."""
    from schemas import AttendanceReport, ContractTerms

    def read(kind: str) -> dict:
        return json.loads((SYNTHETIC_DIR / f"{kind}_001.json").read_text(encoding="utf-8"))

    return ContractTerms(**read("contract")["contract"]), AttendanceReport(**read("attendance")["attendance"])


def test_sample_returns_all_findings(fake_llm, monkeypatch):
    monkeypatch.setattr(main, "_sample_cache", {})
    monkeypatch.setattr(main, "extract_contract_and_attendance", fake_contract_and_attendance)

    findings = client.post("/samples/001").json()["findings"]

    assert len(findings) == 8  # every check in run_all_checks
    assert all(f["ok"] for f in findings)  # sample 001 is a correct payslip


def test_upload_runs_payslip_only_checks(fake_llm):
    findings = upload("payslip.pdf", PDF_PATH.read_bytes()).json()["findings"]
    assert [f["check"] for f in findings] == ["vacation_balance"]


def test_demo_mode_blocks_uploads(fake_llm, monkeypatch):
    monkeypatch.setattr(main, "DEMO_MODE", True)
    response = upload("payslip.pdf", PDF_PATH.read_bytes())

    assert response.status_code == 403
    assert fake_llm == []  # nothing was sent to the LLM


def test_config_reports_demo_mode(monkeypatch):
    monkeypatch.setattr(main, "DEMO_MODE", True)
    assert client.get("/config").json()["demo_mode"] is True


def test_demo_mode_is_on_by_default(monkeypatch):
    """Without the env variable, the server must start in demo mode."""
    import importlib

    monkeypatch.delenv("DEMO_MODE", raising=False)
    assert importlib.reload(main).DEMO_MODE is True


def test_demo_chat_rejects_free_text(monkeypatch):
    monkeypatch.setattr(main, "DEMO_MODE", True)
    response = client.post("/chat", json={"document": "contract_001", "question": "אני רינה, ת״ז 123456782..."})
    assert response.status_code == 403


def test_demo_chat_answers_ready_question_once(monkeypatch):
    """A ready-made question is answered once, then served from the cache (no LLM call)."""
    from contextlib import nullcontext

    from schemas import ChatResponse

    monkeypatch.setattr(main, "DEMO_MODE", True)
    monkeypatch.setattr(main, "_demo_answer_cache", {})
    monkeypatch.setattr(main, "connect", lambda: nullcontext(None))
    calls = []

    def fake_answer(conn, question, document, get_analysis):
        calls.append(question)
        return ChatResponse(answer="תשובה", sources=[], tools_used=[])

    monkeypatch.setattr(main.assistant, "answer", fake_answer)
    body = {"document": "contract_001", "question": main.DEMO_QUESTIONS[0]}

    assert client.post("/chat", json=body).status_code == 200
    assert client.post("/chat", json=body).status_code == 200
    assert len(calls) == 1


def test_config_lists_demo_questions(monkeypatch):
    monkeypatch.setattr(main, "DEMO_MODE", True)
    assert client.get("/config").json()["demo_questions"] == main.DEMO_QUESTIONS
