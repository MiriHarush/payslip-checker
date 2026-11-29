# Payslip Checker

[![CI](https://github.com/MiriHarush/payslip-checker/actions/workflows/ci.yml/badge.svg)](https://github.com/MiriHarush/payslip-checker/actions/workflows/ci.yml)

**An AI system that reads an Israeli payslip, the employment contract and the attendance report,
cross-checks them, and flags what doesn't add up** - for example, *"the attendance report shows
9 overtime hours at 125%, the payslip paid 5"* - and explains every line in plain Hebrew.

> **Live demo: [payslip-checker-five.vercel.app](https://payslip-checker-five.vercel.app)** -
> synthetic employees only, see [Privacy](#privacy). The demo is fully static: every analysis
> and answer was precomputed (`scripts/build_static_demo.py`), so no model or API key runs online.

![The demo: the payslip paid 5 overtime hours at 125%, the attendance report shows 9](docs/screenshot.png)

## What it does

1. **Reads three documents** - payslip, contract and attendance report (PDF, Hebrew).
2. **Checks the payslip** against the contract, the attendance report and basic labor law:
   overtime hours and pay, vacation and sick-day accrual, vacation used, balances, pension.
3. **Shows the findings** - what was expected, what the payslip shows, and the source of the rule.
4. **Answers questions** - *"Was all my overtime paid?"*, *"How much notice do I need to give?"* -
   citing the contract section or the law it is based on.

## The key design decision: the LLM reads, Python calculates

```mermaid
flowchart LR
    PDF[3 PDFs<br/>payslip · contract · attendance] --> TXT[Text extraction<br/>pdfplumber + bidi fix]
    TXT --> RED[PII redaction<br/>local, rule-based]
    RED --> LLM[LLM<br/>structured extraction]
    LLM --> PYD[Pydantic<br/>validation]
    PYD --> CHK[Deterministic checks<br/>plain Python]
    CHK --> UI[Findings in the UI]

    RED --> EMB[Embeddings] --> PG[(Postgres + pgvector<br/>contract & labor-law sections)]
    Q[Question] --> AG[LLM with tools]
    AG -- search_documents --> PG
    AG -- get_payslip_findings --> CHK
    AG --> ANS[Answer + cited sources]
```

- **The language model never calculates.** It only reads documents into typed data
  (Pydantic schemas, enforced through structured output) and explains results in words.
  Every number that is checked is computed by deterministic Python in
  [`backend/checks.py`](backend/checks.py) - testable, and the same answer every time.
- **Personal details never reach the model.** Names, ID numbers (validated by check digit),
  addresses, bank details, phone numbers and employer details are replaced with placeholders
  *locally*, before any LLM call - including before computing embeddings. A test asserts that
  the model never receives the employee's name or ID.
- **Tool calling for questions.** The chat model gets two tools - search the contract and the
  labor-law rules (RAG over pgvector), or run the payslip checks - decides which it needs, and
  explains the result. It cites the sections it used.
- **The model is configuration, not code.** A small provider interface (extract / chat with
  tools / embed) with two adapters: Google Gemini, and any OpenAI-compatible API - OpenAI,
  OpenRouter, or a **local model with Ollama**, where nothing leaves your machine.
  See [docs/MODELS.md](docs/MODELS.md).

## Evals

How do we know it works? Synthetic employees with **known, planted mistakes**, run end to end
(PDF → extraction → checks) against the real model, and scored.

| Eval set | What it contains | Planted errors caught | False alarms | Extraction accuracy |
|---|---|---|---|---|
| **Basic** - 30 employees | clear mistakes (e.g. 5 overtime hours paid instead of 9) | **20 / 20** | 0 | 100% |
| **Hard** - 20 employees, before | small differences, and mistakes no check looked for yet | 8 / 16 | 0 | 100% |
| **Hard** - after adding two checks | | **16 / 16** | 0 | 100% |

_Model: `gemini-3.5-flash-lite`. Extraction accuracy covers 1,600 payslip fields, 500 contract
terms and 1,050 attendance rows. Details: [docs/EVALS.md](docs/EVALS.md)._

What the evals taught us:

- **A perfect score on an easy set is suspicious.** The basic set scored 100%, so we built a
  harder one - and it found two kinds of mistakes **no check was looking for**: overtime paid
  without the 125%/150% premium, and vacation accrued below the contract. Extraction was still
  100%, which pointed at the checks, not the model. Two new checks closed the gap.
- **Constraints belong in the schema, not the prompt.** The model sometimes wrote an absence as
  `"מחלה"` instead of `"sick"`. Restricting the field to an enum fixed it; asking nicely in the
  prompt did not.
- **Limitation:** all cases are synthetic and share one layout. These numbers are an upper
  bound on clean data, not a claim about real payslips from every payroll system.

```bash
docker compose run --rm backend python -m scripts.run_evals --set basic
docker compose run --rm backend python -m scripts.run_evals --set hard
```

## Privacy

| Level | Setup | Where your documents go |
|---|---|---|
| 🟢 Most private | Local model (Ollama) | Nowhere - they stay on your machine |
| 🟡 Private by contract | Paid API tier | To the provider, under terms that exclude training (check your provider) |
| 🔴 Synthetic data only | Free API tier | The provider may use them to improve its models |

**The public demo** runs on a free tier, so it is locked to synthetic data: uploads are blocked
and the chat offers ready-made questions only - both **enforced by the server**, and on by default
(`DEMO_MODE=true`). Free text and uploads are available when you run it locally with a model you
trust. Full threat model and what is *not* solved: [docs/PRIVACY.md](docs/PRIVACY.md).

## Run it locally

Requires [Docker Desktop](https://www.docker.com/products/docker-desktop/).

```bash
git clone https://github.com/MiriHarush/payslip-checker.git
cd payslip-checker
cp .env.example .env          # then set GEMINI_API_KEY, or another model - see docs/MODELS.md
docker compose up -d --build
docker compose run --rm backend python -m scripts.index_documents
```

Open http://localhost:3000. To upload your own documents and ask free-text questions, set
`DEMO_MODE=false` in `.env` and run `docker compose up -d` again - and use a model you trust
with real data.

## Tech stack

- **Backend:** Python 3.12, FastAPI, Pydantic, psycopg 3
- **AI:** Gemini or any OpenAI-compatible model; structured output, tool calling, embeddings
- **Search:** PostgreSQL 16 + pgvector (HNSW index, cosine distance)
- **Frontend:** Next.js 15, TypeScript, Tailwind CSS - Hebrew, right-to-left
- **Infra:** Docker Compose; GitHub Actions CI (tests, lint, types, build on every push); Vercel
- **Quality:** 120 pytest tests (LLM mocked), end-to-end evals with the real model

## Project structure

```
backend/
  main.py             API: payslip analysis, samples, chat
  llm/                provider interface + Gemini / OpenAI-compatible adapters
  extract.py          PDF -> text (Hebrew direction fix)
  redact.py           local PII redaction
  checks.py           deterministic payslip checks
  payroll.py          payroll rules (overtime split, absences)
  assistant.py        chat with tools
  rag.py, chunking.py contract & labor-law search (pgvector)
  evaluate.py         eval metrics
  scripts/            synthetic data generators, indexing, evals
  tests/
frontend/             Next.js app
docs/                 PRIVACY.md, MODELS.md
```

## Synthetic data

Every employee, contract, attendance report and payslip in this repository is **made up**
(generated with Faker from fixed seeds). No real payslip was used at any point.
Tax amounts in the synthetic payslips are simplified approximations, not real tax brackets.

## What's next

- More payslip layouts from different payroll systems, and an eval set per layout
- A separate provider for embeddings (some chat providers have none)
- Evals for local models, side by side with the hosted one

## License

[MIT](LICENSE)
