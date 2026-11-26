# Evals

How well does the pipeline find mistakes in payslips? Measured on synthetic employees with
**known, planted mistakes**, run end to end with the real model:

```
3 PDFs -> text -> PII redaction -> LLM extraction -> Pydantic validation -> Python checks
```

Two things are measured separately, so a miss can be traced to its cause:

- **Extraction** - did the model read each document correctly? Field by field against the
  generator's ground truth (payslip fields, contract terms, attendance rows).
- **Detection** - did the checks catch the planted mistake, with the check meant for it, and
  nothing else? (Recall per error type, and false alarms.)

## Eval sets

Both sets are generated from fixed seeds (`scripts/run_evals.py`), so every run and every model
is measured on exactly the same employees. A published set is never changed - a new one is added.

| Set | Employees | Planted mistakes |
|---|---|---|
| **basic** | 10 correct + 4 x 5 error types | 2-4 overtime hours (125%) unpaid, employer pension 5% instead of the contract's, sick days accrued by the law instead of the contract, vacation balance off by a day, an extra vacation day deducted |
| **hard** | 4 correct + 4 x 4 error types | one overtime hour unpaid, pension 0.1% below the contract, vacation accrued below the contract, overtime paid without the 125%/150% premium |

## Results - `gemini-3.5-flash-lite`

| | Basic | Hard (before) | Hard (after) |
|---|---|---|---|
| Planted mistakes caught | **20 / 20** | 8 / 16 | **16 / 16** |
| False alarms | 0 | 0 | 0 |
| Payslip fields read correctly | 960 / 960 | 640 / 640 | 640 / 640 |
| Contract terms read correctly | 300 / 300 | 200 / 200 | 200 / 200 |
| Attendance rows read correctly | 630 / 630 | 420 / 420 | 420 / 420 |

Per error type, hard set: one unpaid overtime hour 4/4, pension 0.1% low 4/4,
vacation accrual low 0/4 -> **4/4**, overtime without premium 0/4 -> **4/4**.

Raw results per case: `backend/data/eval_results/`.

## What the evals found

The basic set scored 100%, which says little - the mistakes were large and the layout clean.
The hard set found two mistakes that **no check was looking for**:

1. **Overtime paid without the premium.** The hours matched the attendance report, so the hour
   checks passed - but they were paid at 100%. Fix: `check_overtime_amounts` compares the money.
2. **Vacation accrued below the contract.** The balance still added up (previous + accrued -
   used), so the balance check passed. Fix: `check_vacation_accrual` compares the accrual to the
   contract, never below the law's minimum.

Extraction stayed at 100%, which pointed at the checks rather than the model. After the two
checks were added, the hard set went from 8/16 to 16/16, and the basic set stayed at 0 false
alarms (regression check).

Earlier, during development, the evals also caught model behavior: the model sometimes wrote an
absence as `"מחלה"` instead of `"sick"`, and numbers with thousands separators. Both were fixed
in the schema (an enum, and a number type that accepts separators), not in the prompt.

## Limitations

- All employees are synthetic and share **one layout** of each document. These numbers are an
  upper bound on clean data, not a claim about real payslips from every payroll system.
- Income tax and national insurance are not checked (they need full tax-bracket logic).
- Absence types are limited to vacation and sick days.
- One model was evaluated. Local models are supported but were not measured here.

## Running

```bash
docker compose run --rm backend python -m scripts.run_evals --set basic
docker compose run --rm backend python -m scripts.run_evals --set hard
# if the provider was overloaded for some cases:
docker compose run --rm backend python -m scripts.run_evals --retry-failed data/eval_results/<file>.json
```

Each case makes 3 LLM calls. On Gemini's free tier (15 requests/minute, 500/day) a full basic
run takes about 10 minutes and a large share of the daily quota.
