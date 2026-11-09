"""Play with embeddings: rank a few contract clauses by similarity to a question.

Usage (inside the backend container - calls the Gemini API):
    python -m scripts.embedding_demo "כמה ימי חופש מגיעים לי?"
"""

import math
import sys

from google import genai
from google.genai import types

MODEL = "gemini-embedding-001"

CLAUSES = [
    "סעיף 4 - שכר: שכר הבסיס החודשי יעמוד על 16,000 ש\"ח ברוטו.",
    "סעיף 6 - חופשה שנתית: העובד יהיה זכאי ל-18 ימי חופשה בתשלום בכל שנת עבודה.",
    "סעיף 7 - ימי מחלה: העובד יצבור 2 ימי מחלה בגין כל חודש עבודה.",
    "סעיף 8 - פנסיה: המעסיק יפריש 7.5% משכר הבסיס לקרן פנסיה.",
    "סעיף 9 - הודעה מוקדמת: כל צד רשאי להביא את ההסכם לסיומו בהודעה של 30 יום מראש.",
]


def embed(texts: list[str]) -> list[list[float]]:
    """Turn each text into a list of 768 numbers that represent its meaning."""
    client = genai.Client()  # keep a reference - an unreferenced client is closed too early
    response = client.models.embed_content(
        model=MODEL,
        contents=texts,
        config=types.EmbedContentConfig(output_dimensionality=768),
    )
    return [embedding.values for embedding in response.embeddings]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """How similar two vectors are: 1 = same meaning, around 0.5 = unrelated."""
    dot = sum(x * y for x, y in zip(a, b))
    length_a = math.sqrt(sum(x * x for x in a))
    length_b = math.sqrt(sum(y * y for y in b))
    return dot / (length_a * length_b)


def main():
    question = sys.argv[1]
    question_vector, *clause_vectors = embed([question] + CLAUSES)

    print(f"Question: {question}")
    print(f"Its vector starts with: {[round(v, 3) for v in question_vector[:5]]} ... ({len(question_vector)} numbers)\n")

    scores = [(cosine_similarity(question_vector, v), clause) for v, clause in zip(clause_vectors, CLAUSES)]
    ranked = sorted(scores, reverse=True)

    best_score, best_clause = ranked[0]
    print(f"Best match ({best_score:.3f}):\n  {best_clause}\n")

    print("All clauses, most similar first (this is a ranking, not an answer):")
    for score, clause in ranked:
        print(f"  {score:.3f}  {clause}")


if __name__ == "__main__":
    main()
