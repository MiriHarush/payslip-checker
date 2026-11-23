"""Database connection and schema."""

import os

import psycopg

from llm.base import EMBEDDING_DIMENSIONS

DATABASE_URL = os.environ["DATABASE_URL"]

# One row per chunk (a contract section). `text` is already redacted - no PII
# is stored next to the embeddings. vector(N) is the pgvector column type; N comes from
# EMBEDDING_DIMENSIONS and must match the embedding model.
SCHEMA = f"""
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS chunks (
    id             SERIAL PRIMARY KEY,
    document       TEXT NOT NULL,
    section_number INT NOT NULL,
    title          TEXT NOT NULL,
    text           TEXT NOT NULL,
    embedding      vector({EMBEDDING_DIMENSIONS}) NOT NULL
);

-- Index for fast "nearest embeddings" search with cosine distance
CREATE INDEX IF NOT EXISTS chunks_embedding_idx
    ON chunks USING hnsw (embedding vector_cosine_ops);
"""


def connect() -> psycopg.Connection:
    return psycopg.connect(DATABASE_URL)


def to_vector(values: list[float]) -> str:
    """Format a list of numbers the way pgvector expects: '[0.1,0.2,...]'."""
    return "[" + ",".join(str(v) for v in values) + "]"
