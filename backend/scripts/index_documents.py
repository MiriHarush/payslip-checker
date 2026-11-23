"""Index all searchable documents into pgvector: every synthetic contract + labor-law rules.

Usage (needs the db container - calls the configured embedding model):
    docker compose run --rm backend python -m scripts.index_documents
    docker compose run --rm backend python -m scripts.index_documents --reset   # after changing embedding model

--reset drops the chunks table first, so it is re-created with the current EMBEDDING_DIMENSIONS.
"""

import argparse
from pathlib import Path

from db import SCHEMA, connect
from llm import get_provider
from rag import index_contract, index_text_document

SYNTHETIC_DIR = Path("data/synthetic")
LABOR_LAW = Path("data/labor_law/basic_rules.txt")


def main():
    parser = argparse.ArgumentParser(description="Index documents for semantic search")
    parser.add_argument("--reset", action="store_true", help="Drop and re-create the chunks table first")
    args = parser.parse_args()

    print(f"Embedding with: {get_provider().describe()}\n")

    with connect() as conn:
        if args.reset:
            conn.execute("DROP TABLE IF EXISTS chunks")
            print("Dropped the chunks table")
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
