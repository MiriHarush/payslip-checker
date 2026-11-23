import io
import logging
from pathlib import Path
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import JSONResponse

import assistant
from analysis import extract_contract_and_attendance
from checks import run_all_checks, run_payslip_only_checks
from db import DATABASE_URL, SCHEMA, connect
from extract import extract_text
from llm import extract_payslip
from redact import redact
from schemas import ChatRequest, ChatResponse, PayslipAnalysis

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: enable pgvector and create tables (idempotent, safe on every restart)
    async with await psycopg.AsyncConnection.connect(DATABASE_URL) as conn:
        await conn.execute(SCHEMA)
    yield
    # Shutdown: nothing to clean up yet


app = FastAPI(title="Payslip Checker API", lifespan=lifespan)


@app.get("/health")
async def health():
    try:
        async with await psycopg.AsyncConnection.connect(DATABASE_URL) as conn:
            cur = await conn.execute("SHOW server_version")
            (pg_version,) = await cur.fetchone()

            cur = await conn.execute(
                "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')"
            )
            (has_vector,) = await cur.fetchone()
    except psycopg.OperationalError:
        return JSONResponse(
            status_code=503,
            content={"status": "error", "postgres_version": None, "pgvector": False},
        )

    return {"status": "ok", "postgres_version": pg_version, "pgvector": has_vector}


def analyze_pdf(content: bytes) -> PayslipAnalysis:
    """PDF bytes -> text -> hide PII (locally) -> LLM -> validated Payslip."""
    if not content.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    try:
        text = extract_text(io.BytesIO(content))
    except Exception:
        raise HTTPException(status_code=400, detail="Could not read the PDF file")
    if not text.strip():
        raise HTTPException(
            status_code=422,
            detail="No text found in the PDF - scanned payslips are not supported",
        )

    redacted, mapping = redact(text)

    try:
        payslip = extract_payslip(redacted)
    except Exception:
        logger.exception("LLM extraction failed")
        raise HTTPException(
            status_code=502,
            detail="Could not analyze the payslip right now, please try again",
        )

    return PayslipAnalysis(
        payslip=payslip,
        redacted_text=redacted,
        hidden_fields=list(mapping),
        # Only the payslip is known here - checks against other documents need them too
        findings=run_payslip_only_checks(payslip),
    )


@app.post("/payslips", response_model=PayslipAnalysis)
def analyze_payslip(file: UploadFile):
    """Upload a payslip PDF -> structured payslip data."""
    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File too large (max 5 MB)")
    return analyze_pdf(content)


# Demo mode: synthetic sample payslips anyone can try, without uploading real data.
# Results are cached in memory, so repeated demo clicks don't use LLM quota.
SAMPLES_DIR = Path("data/synthetic")
_sample_cache: dict[str, PayslipAnalysis] = {}


def sample_ids() -> list[str]:
    """["001", "002", ...] - one per synthetic payslip_XXX.pdf."""
    return sorted(p.stem.removeprefix("payslip_") for p in SAMPLES_DIR.glob("payslip_*.pdf"))


@app.get("/samples")
def list_samples() -> list[str]:
    return sample_ids()


@app.post("/samples/{sample_id}", response_model=PayslipAnalysis)
def analyze_sample(sample_id: str):
    # Only names from the list - never build a file path from raw user input
    if sample_id not in sample_ids():
        raise HTTPException(status_code=404, detail="Unknown sample")
    if sample_id not in _sample_cache:
        analysis = analyze_pdf((SAMPLES_DIR / f"payslip_{sample_id}.pdf").read_bytes())
        # Samples come with the employee's contract and attendance report: run every check
        try:
            contract, attendance = extract_contract_and_attendance(
                SAMPLES_DIR / f"contract_{sample_id}.pdf",
                SAMPLES_DIR / f"attendance_{sample_id}.pdf",
            )
        except Exception:
            logger.exception("Extracting contract/attendance failed")
            raise HTTPException(
                status_code=502,
                detail="Could not analyze the payslip right now, please try again",
            )
        analysis.findings = run_all_checks(analysis.payslip, contract, attendance)
        _sample_cache[sample_id] = analysis
    return _sample_cache[sample_id]


@app.get("/documents")
def list_documents() -> list[str]:
    """Contracts that were indexed and can be asked about, e.g. ["contract_001", ...]."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT DISTINCT document FROM chunks WHERE document LIKE 'contract_%' ORDER BY document"
        ).fetchall()
    return [row[0] for row in rows]


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    """Answer a free question about an employee - from the contract, the law and the payslip checks."""
    case_id = request.document.removeprefix("contract_")

    def get_analysis() -> PayslipAnalysis | None:
        # The employee's payslip, analyzed with all checks (cached after the first time)
        return analyze_sample(case_id) if case_id in sample_ids() else None

    try:
        with connect() as conn:
            return assistant.answer(conn, request.question, request.document, get_analysis)
    except Exception:
        logger.exception("Chat failed")
        raise HTTPException(
            status_code=502,
            detail="Could not answer right now, please try again",
        )
