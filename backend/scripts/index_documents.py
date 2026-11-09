"""Index all searchable documents into pgvector: every synthetic contract + labor-law rules.

Usage (needs the db container - calls the Gemini embeddings API):
    docker compose run --rm backend python -m scripts.index_documents
"""

from pathlib import Path

from db import SCHEMA, connect
from rag import index_contract, index_text_document

SYNTHETIC_DIR = Path("data/synthetic")
LABOR_LAW = Path("data/labor_law/basic_rules.txt")


def main():
    with connect() as conn:
        conn.execute(SCHEMA)
        for pdf_path in sorted(SYNTHETIC_DIR.glob("contract_*.pdf")):
            count = index_contract(conn, pdf_path)
            print(f"{pdf_path.stem}: {count} sections indexed")

        count = index_text_document(conn, LABOR_LAW, "labor_law")
        print(f"labor_law: {count} sections indexed")

        total = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
        print(f"\nRows in chunks table: {total}")


if __name__ == "__main__":
    main()
