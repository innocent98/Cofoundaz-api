# Finance import IMP-0: ledger money columns to BIGINT (API)

## What shipped
One ledger row can now hold up to **₦10,000,000,000.00** (was ₦21,474,836.47; shipped as ₦100bn in #283, lowered
to ₦10bn in IMP-A #284 after the lead's review). Branch
`feature/finance-import-0`, migration `0117_ledger_amount_bigint` (on `0116_legal_foldins`). PR to `develop`, not merged.
First slice of the Finance spreadsheet import (design FE repo
`docs/superpowers/specs/2026-12-17-finance-spreadsheet-import-design.md`, D-FIN-IMP-10, accepted 2026-12-17).

## Why
`transactions.amount_minor` was a 32-bit `INTEGER` of kobo, so a single ledger row topped out at ₦21,474,836.47. A
funded startup's bank statement has bigger rows (a ₦50m raise), so the import could not take them; the same cap also
blocked manual entries, expenses, invoices, Mono and provider rows, and recording a funding round in Finance.

## How
| Decision | Choice | Why |
|---|---|---|
| Columns widened | `transactions.amount_minor`, `expenses.amount_minor`, `invoices.subtotal_minor`, `tax_minor`, `total_minor` | Every column whose value becomes a ledger row (an expense and a paid invoice post to the ledger). Nothing else was named by the spec |
| New cap | `app.core.money.LEDGER_MAX_MINOR = 1_000_000_000_000` (₦10bn), one constant used by every schema and service | Far above any startup row; a 5,000-row import all at the cap sums to 5e15 kobo, under `Number.MAX_SAFE_INTEGER` (2^53-1, about 9.007e15), so the import's totals stay exact as JS numbers. (₦100bn, as first shipped, let one import's total pass 2^53) |
| Error shape | unchanged: `422 VALIDATION_ERROR`, field `amount_minor` (or `line_items` for invoice totals) | The FE already handles it |
| Funding "record in Finance" | `fits_ledger` and the 422 message use the new cap and its label | Message reads "Finance records up to ₦10,000,000,000.00 per entry…" |
| Downgrade | narrows back to INTEGER, but first refuses with "Cannot narrow `<table>.<column>`…" if any row is above INTEGER | Otherwise it fails half-way with "integer out of range"; a downgrade that succeeds loses nothing |
| SQL sums | no change needed | `SUM(bigint)` returns `numeric` (a `Decimal`); every call site already wraps it in `int(...)` (`cashflow.py`, `budgets.py`, `expenses.py`, `model_inputs.py`, `payouts.py`, `analytics/resolvers.py`) |

Rejected: `NUMERIC(20,0)` (slower, returns `Decimal` from every read, not just sums); no app cap at all (a value above
2^53 would silently lose kobo in the browser); widening runway assumptions, billing and Sales deal values (not ledger
rows, not in the spec; left at INTEGER).

## What's involved
| Area | Path |
|---|---|
| Cap | `app/core/money.py` (`LEDGER_MAX_MINOR`, `LEDGER_MAX_LABEL`) |
| Models | `app/db/models/finance.py:25`, `app/db/models/expense.py:29`, `app/db/models/invoice.py:41-44` |
| Migration | `alembic/versions/0117_ledger_amount_bigint.py` |
| Schemas | `app/schemas/finance.py`, `expense.py`, `invoice.py`, `funding.py` (`RecordFunding`) |
| Services | `app/services/finance/invoices.py` (`_compute_totals`), `payments/importer.py` (oversize skip), `app/services/funding/investors.py` (record funding) |
| Tests | `tests/test_ledger_amount_bigint_migration.py` (new), `tests/api/test_finance.py`, `test_expenses.py`, `test_invoices.py`, `test_funding_pipeline_api.py`, `tests/services/finance/test_payments_import.py` |
| Live journey | `e2e/test_finance_import.py::test_ledger_amounts_above_the_old_int32_cap_journey`, captures `e2e/_captures/finance_import/imp0_*.json` |
| FE guide | `docs/fe-integration-guide-finance-import.md` section 1 |

FE: `lib/finance/format.ts` `toMinor` already returns `null` for non-safe integers and has no 32-bit cap, so no FE
change is needed; the FE shows the API's 422.

## Verification
- Migration on a scratch DB: `alembic heads` one head; upgrade, `alembic check` (no drift), downgrade -1, upgrade;
  the five columns read `bigint`. The migration test proves the downgrade guard with a ₦50m row.
- Touched tests: 200 passed (6 files + the migration test).
- Live journey against a scratch server: ₦50m raise 200, ₦30m expense 200, ₦40m + 7.5% invoice sent and marked paid,
  ledger and cash flow exact to the kobo, one kobo over the cap 422 on transactions, expenses and invoices.

## Operate / roll back
- Deploy runs the migration; each table is rewritten under an ACCESS EXCLUSIVE lock (small tables, well under a second).
- Roll back: `alembic downgrade 0116_legal_foldins`. It refuses while any row is above ₦21,474,836.47; change or
  remove those rows first.

## Follow-ups
- FE: show the 422 as "Too large for one entry (max ₦10bn)" rather than Pydantic's "less than or equal to" text.
- Runway assumptions (`hiring_spend_minor`, `one_off_costs_minor`) are still INTEGER; widen if founders hit it.
