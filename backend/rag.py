"""RAG: index documents into pgvector and search them by meaning."""

from pathlib import Path

import psycopg

from chunking import split_into_sections
from db import to_vector
from extract import extract_text
from llm import embed_texts
from redact import redact


def index_sections(conn: psycopg.Connection, document: str, sections: list[dict]) -> int:
    """Embed sections and store them as rows in `chunks`.

    Re-indexing the same document replaces its old rows. Returns the number of sections.
    """
    # The title helps the embedding: "שכר: שכר הבסיס החודשי..." is clearer than the body alone
    vectors = embed_texts([f"{s['title']}: {s['text']}" for s in sections])

    conn.execute("DELETE FROM chunks WHERE document = %s", (document,))
    for section, vector in zip(sections, vectors):
        conn.execute(
            """
            INSERT INTO chunks (document, section_number, title, text, embedding)
            VALUES (%s, %s, %s, %s, %s::vector)
            """,
            (document, section["number"], section["title"], section["text"], to_vector(vector)),
        )
    conn.commit()
    return len(sections)


def index_contract(conn: psycopg.Connection, pdf_path: Path) -> int:
    """Contract PDF -> text -> hide PII -> sections -> rows. Document name: "contract_002"."""
    redacted, _ = redact(extract_text(pdf_path))
    return index_sections(conn, pdf_path.stem, split_into_sections(redacted))


def index_text_document(conn: psycopg.Connection, path: Path, document: str) -> int:
    """A plain-text document already written in "סעיף N - כותרת" format (e.g. labor law)."""
    text = path.read_text(encoding="utf-8")
    return index_sections(conn, document, split_into_sections(text))


def search(conn: psycopg.Connection, question: str, document: str, limit: int = 3) -> list[dict]:
    """Find the sections of `document` closest in meaning to `question`.

        search(conn, "כמה ימי חופש מגיעים לי?", "contract_002")
        -> [{"section_number": 5, "title": "חופשה שנתית", "text": "...", "similarity": 0.81}, ...]
    """
    question_vector = to_vector(embed_texts([question], for_query=True)[0])

    
    sql = """
    select section_number, title, text, 1 - (embedding <=> %s:: vector ) AS similarity 
    FROM chunks
    WHERE document = %s
    ORDER BY embedding <=> %s:: vector
    LIMIT %s
    """

    rows = conn.execute(sql, (question_vector, document, question_vector, limit)).fetchall()
    return [
        {"section_number": number, "title": title, "text": text, "similarity": round(similarity, 3)}
        for number, title, text, similarity in rows
    ]


# Below this similarity a section is not really about the question.
# Measured: unrelated questions ("מה מזג האוויר?") score < 0.58, related ones > 0.72.
MIN_SIMILARITY = 0.65
