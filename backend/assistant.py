"""The chat assistant: answers an employee's questions using tools.

The LLM decides WHICH tool it needs; our Python code runs it:
- search_documents: find sections in the contract and the labor-law rules (RAG)
- get_payslip_findings: run the payslip checks (checks.py) and return the results

The LLM never calculates (principle 1) - it only reads the tools' results and explains them.
"""

from collections.abc import Callable
from decimal import Decimal

import psycopg

from llm import Tool, chat_with_tools
from rag import MIN_SIMILARITY, search
from redact import redact
from schemas import ChatResponse, ChatSource, PayslipAnalysis

SYSTEM_PROMPT = """\
You are an assistant that helps an employee understand their payslip and employment terms.

Rules:
- Answer in simple, friendly Hebrew, in 1-4 sentences.
- Address the user in gender-neutral Hebrew: use plural or impersonal forms,
  never masculine or feminine singular verbs.
- Use the tools to get facts. Never answer from your own knowledge.
  - Questions about rights, rules or what the contract says -> search_documents.
  - Questions about this month's payslip, payments, gaps or mistakes -> get_payslip_findings.
- Never calculate anything yourself. Use only numbers that a tool returned.
- When you use contract or law sections, mention the section, e.g. "לפי סעיף 6 בחוזה".
- If the tools don't give an answer, say so honestly:
  "לא מצאתי תשובה לכך בחוזה, בחוק או בבדיקות התלוש".
"""


def plain(value: Decimal) -> str:
    """9.0 -> "9", 1875.00 -> "1875", 1.50 -> "1.5" - so the answer reads naturally."""
    text = f"{value:f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def answer(
    conn: psycopg.Connection,
    question: str,
    document: str,
    get_analysis: Callable[[], PayslipAnalysis | None],
) -> ChatResponse:
    """Answer a question about one employee.

    `get_analysis` returns that employee's analyzed payslip (with findings), or None
    if there is no payslip for this contract. It is a function, so the (slow) analysis
    runs only if the LLM actually asks for it.
    """
    question, _ = redact(question)  # a user might type their ID number in the question
    sources: list[ChatSource] = []

    def search_documents(query: str) -> list[dict]:
        found = []
        for doc, limit in [(document, 3), ("labor_law", 2)]:
            for result in search(conn, query, doc, limit=limit):
                if result["similarity"] >= MIN_SIMILARITY:
                    found.append({**result, "document": doc})

        for result in found:
            source = ChatSource(**result)
            if source not in sources:
                sources.append(source)
        return [
            {
                "source": "חוזה העבודה" if r["document"] != "labor_law" else "דיני עבודה",
                "section": r["section_number"],
                "title": r["title"],
                "text": r["text"],
            }
            for r in found
        ]

    def get_payslip_findings() -> dict:
        analysis = get_analysis()
        if analysis is None:
            return {"error": "no payslip available for this employee"}
        p = analysis.payslip
        return {
            "period": f"{p.period_month:02d}/{p.period_year}",
            "gross_total": plain(p.gross_total),
            "total_deductions": plain(p.total_deductions),
            "net_pay": plain(p.net_pay),
            # Plain names, so the model can't mix up which number came from where
            # (it once said the attendance report showed the payslip's number)
            "findings": [
                {
                    "check": f.check,
                    "title": f.title,
                    "ok": f.ok,
                    "should_be": plain(f.expected),
                    "on_payslip": plain(f.actual),
                    "unit": f.unit,
                    "should_be_based_on": f.sources,
                    # The same facts as one ready sentence, written by Python, not the model
                    "summary": f"{f.title}: לפי {' ו'.join(f.sources)} - {plain(f.expected)} {f.unit}, "
                               f"בתלוש - {plain(f.actual)} {f.unit}.",
                }
                for f in analysis.findings
            ],
        }

    tools = [
        Tool(
            name="search_documents",
            description="Search the employee's contract and the basic labor-law rules. "
                        "Returns the most relevant sections.",
            parameters={
                "type": "object",
                "properties": {"query": {"type": "string", "description": "What to look for, in Hebrew"}},
                "required": ["query"],
            },
            run=search_documents,
        ),
        Tool(
            name="get_payslip_findings",
            description="Get this month's payslip totals and the results of all payslip checks "
                        "(overtime vs attendance, vacation and sick days, pension). "
                        "Each finding has ok=true/false, should_be (the correct value, computed "
                        "from the documents in should_be_based_on), and on_payslip (what the "
                        "payslip actually shows). Each finding's summary states this in one "
                        "sentence - rely on it.",
            parameters={"type": "object", "properties": {}},
            run=get_payslip_findings,
        ),
    ]

    text, tools_used = chat_with_tools(question, SYSTEM_PROMPT, tools)
    return ChatResponse(answer=text, sources=sources, tools_used=tools_used)
