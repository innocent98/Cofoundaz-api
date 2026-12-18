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

## 2. IMP-A: parsers (no endpoints)

IMP-A added no route. Its row reasons, error codes and the date-order flag are returned by the IMP-B preview and are
documented, from live captures, in section 3.

## 3. IMP-B: upload, map, review, confirm, history, undo

### 3.0 What the founder does, and the states

On **Finance > Integrations > Spreadsheet import** the founder uploads one `.xlsx` or `.csv` statement, says which
column is which (once per layout: it is remembered), reviews exactly what will be added, and confirms. Imported rows
land in the ledger as `source: "spreadsheet"`, behave like bank-feed rows everywhere, and can be removed as a whole
batch for 30 days.

Everything is synchronous: no polling anywhere. Batch `status`:

| Status | Means | FE |
|---|---|---|
| `draft` | uploaded, not confirmed; nothing is in the ledger | Columns / Review steps; `draft_expires_at` (24 h) |
| `imported` | rows are in the ledger | Done step; Import history row with Undo until `undo_until` |
| `undone` | the rows were removed | history row "Undone by … on …" |
| `expired` | a draft left for 24 hours; its file is gone | history row, no actions; any call on it is a 404 |

A discarded draft (`DELETE`) is gone entirely (404 afterwards, not in the list).

### 3.1 `POST /imports` (multipart, field `file`): upload

Rate limit 10 per minute per user. **201.** The header row was found under the bank's title rows, a mapping was
suggested, nothing is mapped yet (`mapping: null`), so the FE opens the **Columns** step pre-filled from
`suggested_mapping`. Capture `impb_upload_201.json`, `raw_head` trimmed to 5 of its 12 entries:

```json
{
  "data": {
    "batch": {
      "id": "ec191bc8-c238-4787-8c7d-34bb6eed83ca",
      "status": "draft",
      "filename": "access-statement.csv",
      "file_kind": "csv",
      "size_bytes": 527,
      "file_retained": true,
      "sheets": [],
      "sheet": null,
      "header_row": 4,
      "account_label": null,
      "profile": null,
      "summary": null,
      "date_from": null,
      "date_to": null,
      "created_by": {
        "id": "132141d0-9256-42ba-a773-52e4b9b3ed01",
        "name": "Ada Founder"
      },
      "created_at": "2026-12-18T10:49:52.286072+00:00",
      "draft_expires_at": "2026-12-19T10:49:52.286072+00:00",
      "imported_at": null,
      "undo_until": null,
      "undone_at": null,
      "undone_by": null
    },
    "raw_head": [
      {
        "row": 1,
        "cells": [
          "ACCESS BANK STATEMENT"
        ]
      },
      {
        "row": 2,
        "cells": [
          "Account",
          "placeholder-0000000000"
        ]
      },
      {
        "row": 4,
        "cells": [
          "Date",
          "Narration",
          "Reference",
          "Amount",
          "Balance"
        ]
      },
      {
        "row": 5,
        "cells": [
          "12/12/2026",
          "Opening balance",
          "",
          "",
          "1000000.00"
        ]
      },
      {
        "row": 6,
        "cells": [
          "13/12/2026",
          "POS LUNCH SPOT",
          "R-001",
          "-5000.00",
          "995000.00"
        ]
      }
    ],
    "header": [
      "Date",
      "Narration",
      "Reference",
      "Amount",
      "Balance"
    ],
    "suggested_mapping": {
      "sheet": null,
      "header_row": 4,
      "date_column": 0,
      "description_column": 1,
      "amount_mode": "signed",
      "amount_column": 3,
      "in_column": null,
      "out_column": null,
      "type_column": null,
      "reference_column": 2,
      "category_column": null,
      "positive_is": "in",
      "date_order": null,
      "balance_column": 4
    },
    "mapping": null,
    "same_file_imported": null,
    "date_order": null,
    "totals": null,
    "rows": [],
    "next_cursor": null,
    "preview_token": null
  },
  "meta": null
}
```

**Traps:**

- `raw_head[].row` is the row number in the file (a blank line keeps its number: there is no row 3 above). Use
  `row`, **not the list position**, when the founder clicks the header row, and send it as `header_row`.
- `suggested_mapping.balance_column` is shown for information only; do not send it back (the mapping body refuses
  unknown keys).
- `sheets` is `[]` and `sheet` is `null` for a CSV. For an XLSX, `sheets` lists every sheet and `sheet` is the one
  read. **Which sheet is read (2026-12-18):** the first sheet, unless it has no header row (a cover or notes page)
  and a later visible sheet has one; then that sheet. Capture `impb_upload_notes_first_sheet_201.json`, trimmed: a
  `Notes` sheet first, and the upload opened `Statement`:

```json
{
  "data": {
    "batch": {
      "sheets": [
        {"name": "Notes", "index": 0, "hidden": false},
        {"name": "Statement", "index": 1, "hidden": false}
      ],
      "sheet": "Statement",
      "header_row": 4
    }
  }
}
```

  To show another sheet, use `PUT /imports/{id}/sheet` (3.2a), not the mapping. The single-sheet capture
  `impb_upload_xlsx_201.json`:

```json
{
  "batch.sheets": [
    {
      "name": "Statement",
      "index": 0,
      "hidden": false
    }
  ],
  "batch.sheet": "Statement",
  "batch.header_row": 4,
  "suggested_mapping": {
    "sheet": "Statement",
    "header_row": 4,
    "date_column": 0,
    "description_column": 2,
    "amount_mode": "split",
    "amount_column": null,
    "in_column": 5,
    "out_column": 4,
    "type_column": null,
    "reference_column": 1,
    "category_column": null,
    "positive_is": "in",
    "date_order": null,
    "balance_column": 6
  }
}
```

- When the layout is **remembered** (same header row as an earlier confirmed import), `mapping` is already set,
  `batch.profile` names the layout, and the response carries the full preview: go straight to **Review**, with a
  "Change columns" action. Capture `impb_upload_again_remembered_layout.json` (excerpt):

```json
{
  "mapping": {
    "sheet": null,
    "in_column": null,
    "date_order": null,
    "header_row": 4,
    "out_column": null,
    "amount_mode": "signed",
    "date_column": 0,
    "positive_is": "in",
    "type_column": null,
    "account_label": "Access current",
    "amount_column": 3,
    "category_column": null,
    "reference_column": 2,
    "description_column": 1
  },
  "batch.profile": {
    "id": "b9ef62d0-b2b0-4b94-949f-7a5c6e517890",
    "label": "Access current"
  },
  "totals": {
    "rows": 9,
    "empty_rows": 0,
    "to_import": 1,
    "money_in_minor": 0,
    "money_out_minor": 4850000,
    "paystack_payouts": 0,
    "date_from": "2026-12-15",
    "date_to": "2026-12-15",
    "by_status": {
      "ok": 1,
      "already_imported": 4,
      "possible_duplicate": 0,
      "matches_existing": 0,
      "skipped": 2,
      "error": 2
    }
  }
}
```

- `same_file_imported` is non-null when these exact bytes were already imported (and not undone) in this workspace.
  Rows only count as `already_imported` for the **same account label**, so with another label every row is new: show
  "You imported this file on {imported_at} as {account_label}. Importing it again under another account adds every
  row twice." Capture `impb_upload_again_remembered_layout.json`: `{"id": "ec191bc8-c238-4787-8c7d-34bb6eed83ca", "filename": "access-statement.csv", "account_label": "Access current", "imported_at": "2026-12-18T10:49:52.446424+00:00"}`.
- `header_row: null` means no header was found: the founder picks it from `raw_head`.
- JSON key order inside `mapping` is not stable (it comes back from a JSONB column). Read keys by name.

### 3.2 `PUT /imports/{id}/mapping`: set the columns, get the preview

Body (all column numbers are 0-based; `header_row` is the 1-based file row; unknown keys are a 422):

```json
{"header_row": 4, "date_column": 0, "description_column": 1, "amount_mode": "signed", "amount_column": 3,
 "reference_column": 2, "account_label": "Access current"}
```

Optional keys: `sheet` (XLSX), `date_order` (`"dmy"` / `"mdy"`; omit to let the column decide), `positive_is`
(`"in"` default, `"out"` for card exports), `in_column` + `out_column` (`amount_mode: "split"`), `type_column`
(`amount_mode: "typed"`), `category_column`, `account_label` (max 80; part of the duplicate key).

**200.** Capture `impb_mapping_put.json`; removed keys `batch`, `raw_head`, `header`, `suggested_mapping` (same as
3.1), and `rows` trimmed to 5 of 9:

```json
{
  "data": {
    "mapping": {
      "header_row": 4,
      "date_column": 0,
      "description_column": 1,
      "amount_mode": "signed",
      "amount_column": 3,
      "positive_is": "in",
      "in_column": null,
      "out_column": null,
      "type_column": null,
      "reference_column": 2,
      "category_column": null,
      "date_order": null,
      "account_label": "Access current",
      "sheet": null
    },
    "same_file_imported": null,
    "date_order": {
      "order": "dmy",
      "decided": true,
      "mixed": false
    },
    "totals": {
      "rows": 9,
      "empty_rows": 0,
      "to_import": 4,
      "money_in_minor": 25000000,
      "money_out_minor": 5850000,
      "paystack_payouts": 0,
      "date_from": "2026-12-13",
      "date_to": "2026-12-15",
      "by_status": {
        "ok": 4,
        "already_imported": 0,
        "possible_duplicate": 0,
        "matches_existing": 1,
        "skipped": 2,
        "error": 2
      }
    },
    "rows": [
      {
        "row": 5,
        "status": "skipped",
        "include": false,
        "can_toggle": false,
        "reason": {
          "code": "summary",
          "text": "Summary row"
        },
        "warnings": [],
        "parsed": null,
        "raw": [
          "12/12/2026",
          "Opening balance",
          "",
          "",
          "1000000.00"
        ]
      },
      {
        "row": 6,
        "status": "ok",
        "include": true,
        "can_toggle": true,
        "reason": null,
        "warnings": [],
        "parsed": {
          "date": "2026-12-13",
          "description": "POS LUNCH SPOT (Ref: R-001)",
          "reference": "R-001",
          "amount_minor": 500000,
          "direction": "out",
          "category": null,
          "paystack_payout": false
        },
        "raw": [
          "13/12/2026",
          "POS LUNCH SPOT",
          "R-001",
          "-5000.00",
          "995000.00"
        ]
      },
      {
        "row": 10,
        "status": "matches_existing",
        "include": false,
        "can_toggle": true,
        "reason": {
          "code": "manual",
          "text": "Matches a transaction you added by hand",
          "transaction_id": "ecd4cff2-f428-4cfa-a06c-d20955d93580"
        },
        "warnings": [],
        "parsed": {
          "date": "2026-12-16",
          "description": "CASH DEPOSIT (Ref: R-005)",
          "reference": "R-005",
          "amount_minor": 9000000,
          "direction": "in",
          "category": null,
          "paystack_payout": false
        },
        "raw": [
          "16/12/2026",
          "CASH DEPOSIT",
          "R-005",
          "90000.00",
          "1281500.00"
        ]
      },
      {
        "row": 11,
        "status": "error",
        "include": false,
        "can_toggle": false,
        "reason": {
          "code": "amount",
          "text": "Amount not understood"
        },
        "warnings": [],
        "parsed": null,
        "raw": [
          "16/12/2026",
          "Bad amount row",
          "R-006",
          "12.345"
        ]
      },
      {
        "row": 12,
        "status": "error",
        "include": false,
        "can_toggle": false,
        "reason": {
          "code": "currency",
          "text": "Not in naira"
        },
        "warnings": [],
        "parsed": null,
        "raw": [
          "17/12/2026",
          "USD CARD",
          "R-007",
          "$100"
        ]
      }
    ],
    "next_cursor": null,
    "preview_token": "PLACEHOLDER-sha256-preview-token-not-a-secret0000000000000000000"
  },
  "meta": null
}
```

Changing the mapping **clears the founder's ticks** (row numbers mean other things under another mapping).

**Row `status`** and what the FE does:

| `status` | `include` default | `can_toggle` | Meaning |
|---|---|---|---|
| `ok` | true | true | new row |
| `possible_duplicate` | true | true | an earlier import of this account has the same day, direction and amount with another narration: show the warning, founder decides |
| `matches_existing` | false | true | looks like money already in the books (`reason.code`: `bank_feed`, `invoice`, `expense`, `manual`; `reason.transaction_id` is that ledger row) |
| `already_imported` | false | **false** | this exact row was imported before |
| `skipped` | false | false | `reason.code`: `summary`, `repeated_header`, `zero` |
| `error` | false | false | `reason.code`: `date`, `date_range`, `date_order`, `amount`, `currency`, `too_large`, `type`, `both_sides`, `description`, `date_missing`, `amount_missing` |

`possible_duplicate` (capture `impb_preview_possible_duplicate.json`, first row):

```json
{
  "row": 2,
  "status": "possible_duplicate",
  "include": true,
  "can_toggle": true,
  "reason": {
    "code": "possible_duplicate",
    "text": "An earlier import has the same amount on this day"
  },
  "warnings": [],
  "parsed": {
    "date": "2026-12-14",
    "description": "TRF CLIENT A LTD",
    "reference": null,
    "amount_minor": 25000000,
    "direction": "in",
    "category": null,
    "paystack_payout": false
  },
  "raw": [
    "14/12/2026",
    "TRF CLIENT A LTD",
    "X-9",
    "250000.00",
    "1240000.00"
  ]
}
```

**`preview_token` in these captures is a placeholder.** The real value is 64 lowercase hex characters (a sha256
fingerprint of the preview, not a credential). The capture writer masks it because secret scanners flag any 64-hex
string named "token". Treat it as opaque and send back exactly what the last preview or PATCH returned.

**Token trap:** the token covers what confirm would write, including the ledger matches. If a bank sync, a deleted
row or a new Paystack charge changes a row's status or category after the preview, confirm returns
`IMPORT_PREVIEW_STALE`: re-fetch the preview, show it, and let the founder confirm again.

**Totals trap:** `totals.by_status` counts statuses, **not ticks**. A `matches_existing` row ticked back in still
counts under `matches_existing`. Use `totals.to_import`, `money_in_minor`, `money_out_minor`, `date_from` and `date_to`
(all of the ticked rows) for the Review tiles and the "Add N transactions" button.

`date_order.decided: false` means no date in the column told day from month: show "Dates read as day/month (17/12 is
17 December)" with the switch (send `date_order` in the mapping). `mixed: true` means the column has both; those rows
are errors.

### 3.2a `PUT /imports/{id}/sheet`: show another sheet (no mapping needed)

Added 2026-12-18 (FE #318 walk finding 1). An XLSX only. Body `{"sheet": "<name from batch.sheets>"}` (1-100
characters, no other keys). The API reads that sheet, finds its header row again, applies a remembered layout if one
matches (as on upload), and **clears the mapping, the account label and the row ticks**, because they belonged to the
other sheet. The response has the same shape as the upload (3.1). Roles: founder, team member, accountant (403
otherwise). Rate limit 60/minute.

Switching to a sheet with no header row: capture `impb_sheet_put_notes.json`, trimmed (`same_file_imported`,
`date_order`, `next_cursor` and the rest of `batch` left out):

```json
{
  "data": {
    "batch": {
      "id": "c00d1f42-2b31-41ea-8773-25d9c09e3f2c",
      "status": "draft",
      "sheets": [
        {"name": "Notes", "index": 0, "hidden": false},
        {"name": "Statement", "index": 1, "hidden": false}
      ],
      "sheet": "Notes",
      "header_row": null
    },
    "raw_head": [
      {"row": 1, "cells": ["Exported from online banking"]},
      {"row": 2, "cells": ["Keep this file private"]}
    ],
    "header": null,
    "suggested_mapping": null,
    "mapping": null,
    "preview_token": null,
    "totals": null,
    "rows": []
  }
}
```

`header_row: null` and `suggested_mapping: null` mean the Columns step asks the founder to click the header row in
`raw_head` (then `PUT /mapping` with that `header_row` and this `sheet`). Switching back: capture
`impb_sheet_put_statement.json`, trimmed:

```json
{
  "data": {
    "batch": {"sheet": "Statement", "header_row": 4},
    "header": ["Trans. Date", "Reference", "Narration", "Value Date", "Debit", "Credit", "Balance"],
    "suggested_mapping": {
      "sheet": "Statement",
      "header_row": 4,
      "date_column": 0,
      "description_column": 2,
      "amount_mode": "split",
      "amount_column": null,
      "in_column": 5,
      "out_column": 4,
      "type_column": null,
      "reference_column": 1,
      "category_column": null,
      "positive_is": "in",
      "date_order": null,
      "balance_column": 6
    },
    "mapping": null,
    "preview_token": null
  }
}
```

Errors: an unknown sheet (capture `impb_error_sheet_unknown_422.json`, verbatim):

```json
{
  "error": {
    "code": "IMPORT_MAPPING_INVALID",
    "message": "That sheet is not in this workbook.",
    "field_errors": [
      {
        "field": "sheet",
        "message": "That sheet is not in this workbook."
      }
    ]
  }
}
```

A CSV batch gets the same code with "Only Excel workbooks have sheets to choose from." on `field: "sheet"` (**not
live**: unit test `test_switch_sheet_refuses_an_unknown_sheet_and_a_csv`). A confirmed, expired or other workspace's
batch answers as for `PUT /mapping` (409 / 404).

**Trap:** a sheet switch clears the mapping, so `preview_token` is `null` until the founder sets the columns again.
The FE must not keep an old token across a switch.

### 3.3 `GET /imports/{id}/preview?status=&cursor=`: more rows

100 rows a page. `status` is one of the six statuses; `cursor` is the `next_cursor` of the previous page (a row
number as a string; `null` on the last page). Returns the same shape as 3.2. Capture
`impb_preview_matches_existing.json` with `status=matches_existing`; removed keys `batch`, `raw_head`, `header`,
`suggested_mapping`, `mapping`:

```json
{
  "data": {
    "same_file_imported": null,
    "date_order": {
      "order": "dmy",
      "decided": true,
      "mixed": false
    },
    "totals": {
      "rows": 9,
      "empty_rows": 0,
      "to_import": 4,
      "money_in_minor": 25000000,
      "money_out_minor": 5850000,
      "paystack_payouts": 0,
      "date_from": "2026-12-13",
      "date_to": "2026-12-15",
      "by_status": {
        "ok": 4,
        "already_imported": 0,
        "possible_duplicate": 0,
        "matches_existing": 1,
        "skipped": 2,
        "error": 2
      }
    },
    "rows": [
      {
        "row": 10,
        "status": "matches_existing",
        "include": false,
        "can_toggle": true,
        "reason": {
          "code": "manual",
          "text": "Matches a transaction you added by hand",
          "transaction_id": "ecd4cff2-f428-4cfa-a06c-d20955d93580"
        },
        "warnings": [],
        "parsed": {
          "date": "2026-12-16",
          "description": "CASH DEPOSIT (Ref: R-005)",
          "reference": "R-005",
          "amount_minor": 9000000,
          "direction": "in",
          "category": null,
          "paystack_payout": false
        },
        "raw": [
          "16/12/2026",
          "CASH DEPOSIT",
          "R-005",
          "90000.00",
          "1281500.00"
        ]
      }
    ],
    "next_cursor": null,
    "preview_token": "PLACEHOLDER-sha256-preview-token-not-a-secret0000000000000000000"
  },
  "meta": null
}
```

### 3.4 `PATCH /imports/{id}/rows`: tick and untick

Body `{"include": [row numbers], "exclude": [row numbers]}` (each at most 5,000). Rows that cannot be toggled, or do
not exist, are ignored. **200** with the new totals and a **new `preview_token`**: keep it, the old one is now stale.
Capture `impb_rows_patch.json`, `batch` removed:

```json
{
  "data": {
    "totals": {
      "rows": 9,
      "empty_rows": 0,
      "to_import": 4,
      "money_in_minor": 34000000,
      "money_out_minor": 1000000,
      "paystack_payouts": 0,
      "date_from": "2026-12-13",
      "date_to": "2026-12-16",
      "by_status": {
        "ok": 4,
        "already_imported": 0,
        "possible_duplicate": 0,
        "matches_existing": 1,
        "skipped": 2,
        "error": 2
      }
    },
    "preview_token": "PLACEHOLDER-sha256-preview-token-not-a-secret0000000000000000000"
  },
  "meta": null
}
```

### 3.5 `POST /imports/{id}/confirm`

Body `{"preview_token": "<from the last preview or PATCH>", "remember_layout": true}` (`remember_layout` defaults to
true). The API re-reads the file, re-checks duplicates against the ledger as it is now, and inserts every ticked row
in one transaction. **200** with the batch. `summary.added` can be lower than `to_import` if another import added the
same rows in between (`summary.duplicates_at_confirm`). Capture `impb_confirm_200.json`:

```json
{
  "data": {
    "id": "ec191bc8-c238-4787-8c7d-34bb6eed83ca",
    "status": "imported",
    "filename": "access-statement.csv",
    "file_kind": "csv",
    "size_bytes": 527,
    "file_retained": true,
    "sheets": [],
    "sheet": null,
    "header_row": 4,
    "account_label": "Access current",
    "profile": {
      "id": "b9ef62d0-b2b0-4b94-949f-7a5c6e517890",
      "label": "Access current"
    },
    "summary": {
      "rows": 9,
      "added": 4,
      "by_status": {
        "ok": 4,
        "error": 2,
        "skipped": 2,
        "already_imported": 0,
        "matches_existing": 1,
        "possible_duplicate": 0
      },
      "date_order": {
        "mixed": false,
        "order": "dmy",
        "decided": true
      },
      "empty_rows": 0,
      "money_in_minor": 34000000,
      "money_out_minor": 1000000,
      "paystack_payouts": 0,
      "duplicates_at_confirm": 0
    },
    "date_from": "2026-12-13",
    "date_to": "2026-12-16",
    "created_by": {
      "id": "132141d0-9256-42ba-a773-52e4b9b3ed01",
      "name": "Ada Founder"
    },
    "created_at": "2026-12-18T10:49:52.286072+00:00",
    "draft_expires_at": null,
    "imported_at": "2026-12-18T10:49:52.446424+00:00",
    "undo_until": "2027-01-17T10:49:52.446424+00:00",
    "undone_at": null,
    "undone_by": null,
    "undo": {
      "allowed": true,
      "rows": 4,
      "recategorised_rows": 0
    }
  },
  "meta": null
}
```

A ledger row it created (capture `impb_transactions_after_confirm.json`):

```json
{
  "id": "1faad675-e8b3-4793-9e55-d2c13b580fbb",
  "date": "2026-12-16",
  "description": "CASH DEPOSIT (Ref: R-005)",
  "category": null,
  "amount_minor": 9000000,
  "currency": "NGN",
  "direction": "in",
  "source": "spreadsheet",
  "created_at": "2026-12-18T10:49:52.430302Z",
  "updated_at": "2026-12-18T10:49:52.430302Z"
}
```

### 3.6 `GET /imports` and `GET /imports/{id}`: Import history

`GET /imports?limit=&cursor=` is newest first, keyset-paged (`next_cursor`). Capture `impb_imports_list.json`:

```json
{
  "data": {
    "imports": [
      {
        "id": "ec191bc8-c238-4787-8c7d-34bb6eed83ca",
        "status": "imported",
        "filename": "access-statement.csv",
        "file_kind": "csv",
        "size_bytes": 527,
        "file_retained": true,
        "sheets": [],
        "sheet": null,
        "header_row": 4,
        "account_label": "Access current",
        "profile": {
          "id": "b9ef62d0-b2b0-4b94-949f-7a5c6e517890",
          "label": "Access current"
        },
        "summary": {
          "rows": 9,
          "added": 4,
          "by_status": {
            "ok": 4,
            "error": 2,
            "skipped": 2,
            "already_imported": 0,
            "matches_existing": 1,
            "possible_duplicate": 0
          },
          "date_order": {
            "mixed": false,
            "order": "dmy",
            "decided": true
          },
          "empty_rows": 0,
          "money_in_minor": 34000000,
          "money_out_minor": 1000000,
          "paystack_payouts": 0,
          "duplicates_at_confirm": 0
        },
        "date_from": "2026-12-13",
        "date_to": "2026-12-16",
        "created_by": {
          "id": "132141d0-9256-42ba-a773-52e4b9b3ed01",
          "name": "Ada Founder"
        },
        "created_at": "2026-12-18T10:49:52.286072+00:00",
        "draft_expires_at": null,
        "imported_at": "2026-12-18T10:49:52.446424+00:00",
        "undo_until": "2027-01-17T10:49:52.446424+00:00",
        "undone_at": null,
        "undone_by": null
      }
    ],
    "next_cursor": null
  },
  "meta": null
}
```

`GET /imports/{id}` adds an `undo` block for an imported batch: whether undo is still allowed, how many rows it will
remove, and how many of them were given a category since (those categories are lost). Capture `impb_import_get.json`:

```json
{
  "data": {
    "id": "ec191bc8-c238-4787-8c7d-34bb6eed83ca",
    "status": "imported",
    "filename": "access-statement.csv",
    "file_kind": "csv",
    "size_bytes": 527,
    "file_retained": true,
    "sheets": [],
    "sheet": null,
    "header_row": 4,
    "account_label": "Access current",
    "profile": {
      "id": "b9ef62d0-b2b0-4b94-949f-7a5c6e517890",
      "label": "Access current"
    },
    "summary": {
      "rows": 9,
      "added": 4,
      "by_status": {
        "ok": 4,
        "error": 2,
        "skipped": 2,
        "already_imported": 0,
        "matches_existing": 1,
        "possible_duplicate": 0
      },
      "date_order": {
        "mixed": false,
        "order": "dmy",
        "decided": true
      },
      "empty_rows": 0,
      "money_in_minor": 34000000,
      "money_out_minor": 1000000,
      "paystack_payouts": 0,
      "duplicates_at_confirm": 0
    },
    "date_from": "2026-12-13",
    "date_to": "2026-12-16",
    "created_by": {
      "id": "132141d0-9256-42ba-a773-52e4b9b3ed01",
      "name": "Ada Founder"
    },
    "created_at": "2026-12-18T10:49:52.286072+00:00",
    "draft_expires_at": null,
    "imported_at": "2026-12-18T10:49:52.446424+00:00",
    "undo_until": "2027-01-17T10:49:52.446424+00:00",
    "undone_at": null,
    "undone_by": null,
    "undo": {
      "allowed": true,
      "rows": 4,
      "recategorised_rows": 1
    }
  },
  "meta": null
}
```

### 3.7 `POST /imports/{id}/undo`

Removes every ledger row of the batch and deletes the stored file. **200.** Capture `impb_undo_200.json`:

```json
{
  "data": {
    "id": "ec191bc8-c238-4787-8c7d-34bb6eed83ca",
    "status": "undone",
    "filename": "access-statement.csv",
    "file_kind": "csv",
    "size_bytes": 527,
    "file_retained": false,
    "sheets": [],
    "sheet": null,
    "header_row": 4,
    "account_label": "Access current",
    "profile": {
      "id": "b9ef62d0-b2b0-4b94-949f-7a5c6e517890",
      "label": "Access current"
    },
    "summary": {
      "rows": 9,
      "added": 4,
      "by_status": {
        "ok": 4,
        "error": 2,
        "skipped": 2,
        "already_imported": 0,
        "matches_existing": 1,
        "possible_duplicate": 0
      },
      "date_order": {
        "mixed": false,
        "order": "dmy",
        "decided": true
      },
      "empty_rows": 0,
      "money_in_minor": 34000000,
      "money_out_minor": 1000000,
      "removed_on_undo": 4,
      "paystack_payouts": 0,
      "duplicates_at_confirm": 0
    },
    "date_from": "2026-12-13",
    "date_to": "2026-12-16",
    "created_by": {
      "id": "132141d0-9256-42ba-a773-52e4b9b3ed01",
      "name": "Ada Founder"
    },
    "created_at": "2026-12-18T10:49:52.286072+00:00",
    "draft_expires_at": null,
    "imported_at": "2026-12-18T10:49:52.446424+00:00",
    "undo_until": "2027-01-17T10:49:52.446424+00:00",
    "undone_at": "2026-12-18T10:49:53.613832+00:00",
    "undone_by": {
      "id": "132141d0-9256-42ba-a773-52e4b9b3ed01",
      "name": "Ada Founder"
    }
  },
  "meta": null
}
```

After an undo the same file can be imported again (its rows are free).

### 3.8 `DELETE /imports/{id}`: discard a draft

Drafts only. **200** `{"data": {"deleted": true}, "meta": null}`; the batch is gone (404) and so is its file.

### 3.9 Remembered layouts: `GET /import-profiles`, `DELETE /import-profiles/{id}`

Capture `impb_import_profiles.json`:

```json
{
  "data": {
    "profiles": [
      {
        "id": "b9ef62d0-b2b0-4b94-949f-7a5c6e517890",
        "label": "Access current",
        "account_label": "Access current",
        "mapping": {
          "in_column": null,
          "date_order": null,
          "out_column": null,
          "amount_mode": "signed",
          "date_column": 0,
          "positive_is": "in",
          "type_column": null,
          "account_label": "Access current",
          "amount_column": 3,
          "category_column": null,
          "reference_column": 2,
          "description_column": 1
        },
        "last_used_at": "2026-12-18T10:49:52.702559+00:00",
        "created_at": "2026-12-18T10:49:52.430302+00:00"
      }
    ]
  },
  "meta": null
}
```

`DELETE /import-profiles/{id}` **200** `{"data": {"deleted": true}, "meta": null}` (capture
`impb_import_profile_delete.json`). Deleting a layout does not touch any batch or ledger row.

### 3.10 Errors

Every body below is a capture (`e2e/_captures/finance_import/<file>`), except where marked.

| When | Status | Body |
|---|---|---|
| `.xls` or password-protected workbook | 422 | `{"error": {"code": "IMPORT_FILE_TYPE", "message": "This is an old Excel file (.xls) or a password-protected workbook. Open it in Excel, remove any password, save it as .xlsx or CSV, and upload it again.", "field_errors": []}}` |
| PDF | 422 | `{"error": {"code": "IMPORT_FILE_TYPE", "message": "PDF statements can't be imported yet. Download the statement from your bank as Excel or CSV instead.", "field_errors": []}}` |
| over 5 MB | 422 | `{"error": {"code": "IMPORT_FILE_TOO_LARGE", "message": "The file must be 5 MB or smaller. Split it into smaller files (for example one per quarter) and upload each.", "field_errors": []}}` |
| over 5,000 data rows: **at upload** when the file has more than 5,030 non-empty rows (5,000 + 30 rows of room above the header), otherwise **on mapping** when the rows under the chosen header pass 5,000 (the capture is the mapping case; the upload case was seen in the FE #318 walk and unit tests) | 422 | `{"error": {"code": "IMPORT_TOO_MANY_ROWS", "message": "This file has 5,001 rows; the most we can import at once is 5,000. Split it into smaller files (for example one per quarter) and upload each.", "field_errors": [], "rows": 5001, "max_rows": 5000}}` |
| bad mapping | 422 | `{"error": {"code": "IMPORT_MAPPING_INVALID", "message": "Each column can only be used once.", "field_errors": [{"field": "description_column", "message": "Each column can only be used once."}]}}` |
| confirm with a stale token | 409 | `{"error": {"code": "IMPORT_PREVIEW_STALE", "message": "The preview changed since you last saw it. Review it again, then confirm.", "field_errors": []}}` |
| confirm, map, tick or preview a confirmed batch | 409 | `{"error": {"code": "IMPORT_ALREADY_CONFIRMED", "message": "This import has already been confirmed.", "field_errors": []}}` |
| preview a confirmed batch | 409 | `{"error": {"code": "IMPORT_ALREADY_CONFIRMED", "message": "This import has already been confirmed.", "field_errors": []}}` |
| confirm with nothing ticked | 422 | `{"error": {"code": "IMPORT_NOTHING_TO_IMPORT", "message": "No rows are ticked to import.", "field_errors": []}}` |
| undo a draft or an undone batch | 409 | `{"error": {"code": "IMPORT_NOT_UNDOABLE", "message": "Only an imported batch can be undone.", "field_errors": []}}` |
| another workspace's batch or layout; an expired or discarded draft | 404 | `{"error": {"code": "NOT_FOUND", "message": "Not found.", "field_errors": []}}` |
| edit an imported ledger row (other than its category) | 422 | `{"error": {"code": "VALIDATION_ERROR", "message": "Imported transactions are read-only except the category.", "field_errors": [{"field": "source", "message": "Imported transactions are read-only except the category."}]}}` |
| **not live:** another confirm or undo of this workspace is running | 409 | `IMPORT_BUSY`, "Another import is being confirmed or undone. Try again in a moment." (a race; `tests/api/test_finance_imports.py::test_busy_when_another_confirm_or_undo_holds_the_workspace`) |
| **not live:** undo after 30 days | 409 | `IMPORT_UNDO_EXPIRED`, "The 30 days to undo this import are over; it is permanent." (needs 30 days; unit test) |
| **not live:** the virus scanner blocked the file | 422 | `IMPORT_FILE_BLOCKED`, "This file didn't pass our safety check, so it wasn't imported." (the scanner is still a no-op placeholder; unit test) |
| **edge (nginx), verified live 2026-12-18:** body over **16 MB** (the live server's limit per API host; a 2 MB body now reaches the app) | 413 | **HTML, not JSON**: `content-type: text/html`, body `<html><head><title>413 Request Entity Too Large</title></head>…nginx/1.24.0 (Ubuntu)…</html>`. The repo's JSON `PAYLOAD_TOO_LARGE` snippet is not installed on the server. Files between 5 and 16 MB reach the app and get its own size error. The FE already maps both forms to "File is too large" (`lib/api/finance-import.test.ts`) |
| Finance role missing (mentor, investor) | 403 | the standard role error (unit test; not captured here) |

`IMPORT_TOO_MANY_ROWS` puts `rows` and `max_rows` **at the top level of `error`**, beside `code`, not inside
`field_errors`.

### 3.11 UX the FE must surface

1. **Dates** may be a guess (`date_order.decided: false`): show "Dates read as day/month" with the switch on Columns,
   and repeat the date range on Review.
2. **Matched rows are left out by default**: "N rows look like ones already in your books (from your bank feed,
   invoices, expenses or ones you added by hand) and are left out. Tick any you want to add anyway."
3. **Possible duplicates are included by default**: show the warning on the row.
4. **Undo removes the whole batch** and the categories given since: the dialog states `undo.rows`,
   `undo.recategorised_rows` and `undo_until`.
5. **Not in naira**, **Too large**, **Amount not understood** rows cannot be imported: show `reason.text`.
6. **Paystack payouts** (`parsed.paystack_payout: true`, category "Paystack payout") are not revenue: label them on
   Review. (Not live: needs Paystack charges in the workspace; unit test.)
7. **Formula cells with no saved value** read as empty with a warning in `warnings[]` (`formula_no_value`): show "open
   and save in Excel" (from IMP-A; not live).
8. **Drafts expire after 24 hours** (`draft_expires_at`); the file is then deleted.
9. **Ledger:** `source: "spreadsheet"` rows are read-only except the category (3.10); add "Imported" and a
   "Spreadsheet" source filter.
10. **Sheets:** offer every sheet in `batch.sheets` (hidden ones marked) and switch with `PUT /sheet` (3.2a). Say
   that switching starts the columns again. When `header_row` is `null`, ask the founder to click the header row.

## Verification table

| Behaviour | Verified live | Source |
|---|---|---|
| ₦50m transaction stored and returned exactly | yes | `imp0_transaction_create_50m.json` |
| ₦30m expense, ₦40m + VAT invoice, mark paid | yes | `imp0_expense_create_30m.json`, `imp0_invoice_create_40m.json`, `imp0_invoice_mark_paid_43m.json` |
| Ledger list and cash flow exact to the kobo | yes | `imp0_transactions_list.json`, `imp0_cash_flow.json` |
| Over-cap 422 on transactions, expenses, invoices | yes | `imp0_error_*_over_cap.json` |
| Funding record-funding message and `fits_ledger` | no, unit test only | `tests/api/test_funding_pipeline_api.py` |
| Mono / provider rows above the old cap | no, unit test only (stub items) | `tests/services/finance/test_payments_import.py` |
| IMP-A parser behaviour | yes, through the IMP-B preview | `impb_mapping_put.json` (+ `tests/services/finance/test_sheet_*.py`) |
| Upload CSV and XLSX, header under title rows, suggestion | yes | `impb_upload_201.json`, `impb_upload_xlsx_201.json` |
| Mapping, preview statuses, reasons, totals, date order | yes | `impb_mapping_put.json` |
| Preview page filtered by status | yes | `impb_preview_matches_existing.json` |
| Tick / untick, new token | yes | `impb_rows_patch.json` |
| Confirm, stale token, confirm twice, nothing to import | yes | `impb_confirm_200.json`, `impb_error_confirm_*.json`, `impb_error_nothing_to_import_422.json` |
| Ledger rows `source: spreadsheet`, read-only except category | yes | `impb_transactions_after_confirm.json`, `impb_error_imported_row_read_only_422.json` |
| Import history and one batch with `undo` block | yes | `impb_imports_list.json`, `impb_import_get.json` |
| Remembered layout applied on re-upload; `already_imported` | yes | `impb_upload_again_remembered_layout.json` |
| `possible_duplicate` | yes | `impb_preview_possible_duplicate.json` |
| Discard, layouts list, another workspace 404 | yes | `impb_discard_draft.json`, `impb_import_profiles.json`, `impb_error_other_workspace_404.json` |
| `.xls`, PDF, over 5 MB, over 5,000 rows, bad mapping | yes | `impb_error_*_422.json` |
| Upload skips a notes first sheet; `PUT /sheet` there and back; unknown sheet 422 | yes | `impb_upload_notes_first_sheet_201.json`, `impb_sheet_put_notes.json`, `impb_sheet_put_statement.json`, `impb_error_sheet_unknown_422.json` |
| `PUT /sheet` on a CSV; mapping and ticks cleared in the DB | no, unit tests | `tests/api/test_finance_imports.py::test_switch_sheet_*` |
| Undo, undo twice | yes | `impb_undo_200.json`, `impb_error_undo_again_409.json` |
| `IMPORT_BUSY`, `IMPORT_UNDO_EXPIRED`, `IMPORT_FILE_BLOCKED`, 403 roles | no, unit tests | `tests/api/test_finance_imports.py` |
| Draft expiry (24 h) and file purge (30 days) | no, unit tests (timers) | `tests/api/test_finance_imports.py` |
| Paystack payout tagging | no, unit test (needs Paystack charges) | `tests/api/test_finance_imports.py` |
| Count-aware bank-feed / invoice / expense matching | partly: manual match live; bank, invoice, expense unit tests | `impb_mapping_put.json`, `tests/api/test_finance_imports.py` |
