# Privacy

Payslip Checker handles some of the most sensitive documents a person has: payslips,
employment contracts and attendance reports. This document describes how the system
protects that data, what the public demo allows, and what is **not** solved.

## Principle

> The public site is a demonstration on synthetic data only. Real personal data is not
> supposed to reach it - and if it does, it should not leave it.

## Two modes

| | Public demo (`DEMO_MODE=true`, the default) | Local run (`DEMO_MODE=false`) |
|---|---|---|
| Sample (synthetic) employees | Yes | Yes |
| Uploading documents | **Blocked by the server** (HTTP 403) | Yes |
| Chat | **Ready-made questions only** - no free text (enforced by the server) | Free text |
| Who is responsible for the data | There is no real data | The user, on their own machine |

## Risks and mitigations

| # | Risk | What could happen | Mitigation |
|---|---|---|---|
| 1 | Uploading real documents | A visitor uploads their own payslip, contract or attendance report, and it is sent to the LLM provider | Demo mode: uploads are blocked and the upload UI is hidden, with an explanation |
| 2 | Bypassing the UI | A developer calls the API directly | The block is enforced **in the server**, not only in the UI |
| 3 | Forgetting the setting when deploying | The site goes live with uploads enabled | Demo mode is **on by default** (secure by default). Only a local run turns it off explicitly |
| 4 | Personal data typed into the chat | "My name is ..., ID ..., I earn ..." | In the demo there is **no text input**: visitors pick from ready-made questions, and the server rejects any other question (HTTP 403). In local runs, questions are redacted before anything is sent: Israeli ID numbers (validated by check digit), phone numbers and email addresses |
| 5 | A name inside a free-text question | Names in free text are not detected by the rule-based redaction | Not possible in the demo (no free text). In local runs it stays a documented residual risk - and with a local model nothing leaves the machine anyway |
| 6 | The LLM provider using the data | On Gemini's free tier, Google may use submitted content to improve its models | Everything the demo sends is synthetic data and fixed questions |
| 7 | Storing questions | Questions kept in server logs | Question text is never logged |
| 8 | Abuse and quota exhaustion | Many visitors or a bot use up the free tier (15 requests/minute), and the site breaks | The demo's inputs are a fixed set (8 samples x 6 questions), and every result is cached after its first run - so total LLM usage is bounded no matter how many visitors come |
| 9 | Visitors not realizing it is a demo | Someone treats it as a real service | A permanent banner: demo, synthetic data, do not enter personal information |

## How documents are protected in every mode

1. Text is extracted from the PDF **locally**.
2. Personal details are replaced by placeholders **locally**, before any LLM call:
   - by label (`שם העובד:`, `מספר זהות:`, `כתובת:`, `חשבון בנק:`, employer details...),
   - by pattern (any 9-digit number that passes the Israeli ID check digit, phone numbers, emails),
   - and names or addresses found by label are hidden everywhere else in the text too.
3. The placeholder-to-value mapping never leaves the server.
4. The LLM receives only the redacted text. An automated test asserts that the LLM never
   receives the employee's name or ID number.
5. Embeddings are computed on redacted text as well, so the vector database holds no personal data.

## What is not solved

- **Redaction of free text is never perfect.** A first name in the middle of a sentence will not
  be caught. This is why the public demo has no free-text input at all: the main protection is
  *not asking* for real data - not only hiding it.
- **Where your documents go in a local run depends on the model you connect.** With the default
  (Gemini's free tier) the redacted text is sent to Google, which may use it to improve its models.
  For real documents, connect a local model (for example with Ollama) and nothing leaves your
  machine - see [MODELS.md](MODELS.md). The provider is configuration, not code.
