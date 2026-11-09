"""Ask a question and see what the contract says and what the law says.

Usage (needs the db container and indexed documents):
    docker compose run --rm backend python -m scripts.search contract_002 "כמה ימי מחלה מגיעים לי?"
"""

import sys

from db import connect
from rag import search


def show(heading: str, results: list[dict]):
    print(heading)
    for result in results:
        print(f"  {result['similarity']:.3f}  סעיף {result['section_number']} - {result['title']}")
        print(f"         {result['text']}\n")


def main():
    document, question = sys.argv[1], sys.argv[2]
    print(f"Question: {question}\n")

    with connect() as conn:
        show(f"=== Contract ({document}) ===", search(conn, question, document, limit=2))
        show("=== Labor law ===", search(conn, question, "labor_law", limit=1))


if __name__ == "__main__":
    main()
