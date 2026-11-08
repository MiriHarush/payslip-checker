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
