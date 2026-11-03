import os
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI
from fastapi.responses import JSONResponse

DATABASE_URL = os.environ["DATABASE_URL"]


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
