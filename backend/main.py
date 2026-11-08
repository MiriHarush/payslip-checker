import io
import logging
import os
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from extract import extract_text
from llm import extract_payslip
from redact import redact
from schemas import PayslipAnalysis

DATABASE_URL = os.environ["DATABASE_URL"]
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: enable pgvector (idempotent, safe on every restart)
    async with await psycopg.AsyncConnection.connect(DATABASE_URL) as conn:
        await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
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


@app.post("/payslips", response_model=PayslipAnalysis)
def analyze_payslip(file: UploadFile):
    """Upload a payslip PDF -> structured payslip data.

    Pipeline: PDF -> text -> hide PII (locally) -> LLM -> validated Payslip.
    """
    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File too large (max 5 MB)")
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
    )
