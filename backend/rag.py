"""RAG: index documents into pgvector, search them by meaning, answer with sources."""

from pathlib import Path

import psycopg

from chunking import split_into_sections
from db import to_vector
from extract import extract_text
from llm import answer_question, embed_texts
from redact import redact
from schemas import ChatResponse, ChatSource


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

NOT_FOUND = "לא מצאתי תשובה לכך בחוזה או בכללים שבידי."


def answer(conn: psycopg.Connection, question: str, document: str) -> ChatResponse:
    """Full RAG: retrieve sections from the contract and the law, then let the LLM answer.

    The question is redacted first - a user might type their ID number in it.
    """
    question, _ = redact(question)

    # Top sections from the contract and from the law, tagged with where they came from
    found = []
    for doc, limit in [(document, 3), ("labor_law", 2)]:
        for result in search(conn, question, doc, limit=limit):
            found.append({**result, "document": doc})

    relevant = [r for r in found if r["similarity"] >= MIN_SIMILARITY]
    if not relevant:
        return ChatResponse(answer=NOT_FOUND, sources=[])

    texts = []
    for r in relevant:
        source_name = "חוזה העבודה" if r["document"] != "labor_law" else "דיני עבודה"
        texts.append(f"{source_name}, סעיף {r['section_number']} - {r['title']}: {r['text']}")

    llm_answer = answer_question(question, texts)

    cited = []
    for source_id in llm_answer.source_ids:
        if 1 <= source_id <= len(relevant):  # ignore ids the model made up
            cited.append(ChatSource(**relevant[source_id - 1]))
    return ChatResponse(answer=llm_answer.answer, sources=cited)
