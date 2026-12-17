# FE integration guide: Finance spreadsheet import

Design: FE repo `docs/superpowers/specs/2026-12-17-finance-spreadsheet-import-design.md` (D-FIN-IMP-1..12, accepted
2026-12-17). The API ships in slices IMP-0, A, B, C; this guide grows one section per slice.

Every body below is copied from a live capture against a running API (`e2e/test_finance_import.py`, files in
`e2e/_captures/finance_import/`). IDs, dates and emails are placeholders from a throwaway test workspace.

All routes are under `/api/v1/finance`, need `Authorization: Bearer <token>` and `X-Workspace-Id: <workspace id>`, and
are open to Finance roles (founder, team member, accountant).

## 1. IMP-0: bigger amounts in the ledger

_Cap lowered from ₦100bn to ₦10bn in IMP-A (#284) after review, so a whole import's totals stay exact in JS;
captures re-taken live on that branch._

**What changed for the FE.** One ledger amount (a transaction, an expense, an invoice line price or total) may now be
up to **₦10,000,000,000.00**, i.e. `amount_minor <= 1000000000000` kobo. It used to be ₦21,474,836.47. No request or
response shape changed: only the limit.

**Numbers stay exact in JS.** The cap keeps every amount, and the sum of a whole import at the cap (5,000 rows,
5e15 kobo), under `Number.MAX_SAFE_INTEGER`, so plain `number` is still correct. `lib/finance/format.ts` `toMinor` already rejects
non-safe integers; no FE change is required.

### 1.1 A ₦50m transaction is accepted

`POST /transactions` → `200` (`imp0_transaction_create_50m.json`)

```json
{
  "data": {
    "id": "cd2444e6-9d1e-46e7-87c2-d8a7b6626f31",
    "date": "2026-12-17",
    "description": "Seed round",
    "category": "Funding",
    "amount_minor": 5000000000,
    "currency": "NGN",
    "direction": "in",
    "source": "manual",
    "created_at": "2026-12-17T15:05:06.143266Z",
    "updated_at": "2026-12-17T15:05:06.143266Z"
  },
  "meta": null
}
```

A ₦30m expense (`POST /expenses`, `200`, `imp0_expense_create_30m.json`) returns `"amount_minor": 3000000000`, and a
₦40m invoice with 7.5% tax (`POST /invoices`, `imp0_invoice_create_40m.json`) returns `"subtotal_minor": 4000000000,
"tax_minor": 300000000, "total_minor": 4300000000`; marking it paid posts a ₦43m inflow.

### 1.2 Cash flow adds them exactly

`GET /cash-flow` → `200` (`imp0_cash_flow.json`, trimmed to the current month)

```json
{
  "data": {
    "cash_on_hand": 6300000000,
    "monthly_burn": 0,
    "monthly_revenue": 1433333333,
    "runway_months": null,
    "runway_low": false,
    "currency": "NGN",
    "by_month": [
      "…five earlier months with 0s…",
      {
        "month": "2026-12",
        "inflow": 9300000000,
        "outflow": 3000000000,
        "net": 6300000000
      }
    ]
  },
  "meta": null
}
```

### 1.3 Errors: one kobo over the cap

`POST /transactions` or `POST /expenses` with `amount_minor: 1000000000001` → `422`
(`imp0_error_transaction_over_cap.json`, `imp0_error_expense_over_cap.json`, identical bodies):

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Please check the highlighted fields.",
    "field_errors": [
      {
        "field": "amount_minor",
        "message": "Input should be less than or equal to 1000000000000"
      }
    ]
  }
}
```

`POST /invoices` whose total (lines + tax) is over the cap → `422` (`imp0_error_invoice_total_over_cap.json`):

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invoice total exceeds the maximum allowed amount.",
    "field_errors": [
      {
        "field": "line_items",
        "message": "Invoice total exceeds the maximum allowed amount."
      }
    ]
  }
}
```

**UX the FE must surface:** the transaction and expense field message is Pydantic's raw text. Show your own copy on
`field == "amount_minor"`, e.g. "Too large for one entry (up to ₦10,000,000,000.00)".

Funding (`POST /funding/investors/{id}/record-funding`): `record_in_finance.fits_ledger` is now `false` only above
₦10bn, and the 422 message reads "Finance records up to ₦10,000,000,000.00 per entry. Enter a smaller amount, or add
the rest in Finance." (unit-tested in `tests/api/test_funding_pipeline_api.py`, not captured live).

## 2. IMP-A: parsers (no endpoints yet)

IMP-A adds no route, so there is nothing to call and nothing was captured. The parser decides the row reasons, error
codes and date-order flag the preview will return in IMP-B; this guide documents them, from live captures, when IMP-B
ships. Until then, treat the design's section 11 shapes as intent only. (Source of the parser's strings:
`app/services/finance/sheet_import/values.py` and `rows.py`; **not live-verified**, they are not reachable over HTTP yet.)

## Verification table

| Behaviour | Verified live | Source |
|---|---|---|
| ₦50m transaction stored and returned exactly | yes | `imp0_transaction_create_50m.json` |
| ₦30m expense, ₦40m + VAT invoice, mark paid | yes | `imp0_expense_create_30m.json`, `imp0_invoice_create_40m.json`, `imp0_invoice_mark_paid_43m.json` |
| Ledger list and cash flow exact to the kobo | yes | `imp0_transactions_list.json`, `imp0_cash_flow.json` |
| Over-cap 422 on transactions, expenses, invoices | yes | `imp0_error_*_over_cap.json` |
| Funding record-funding message and `fits_ledger` | no, unit test only | `tests/api/test_funding_pipeline_api.py` |
| Mono / provider rows above the old cap | no, unit test only (stub items) | `tests/services/finance/test_payments_import.py` |
| IMP-A parser behaviour | no, no endpoint yet (unit tests only) | `tests/services/finance/test_sheet_*.py` |
