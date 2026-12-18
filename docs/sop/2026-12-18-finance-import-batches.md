# Finance import IMP-B: batches, preview, dedupe, confirm, undo, purge (API)

## What shipped

Founders can upload a bank statement (`.xlsx` or `.csv`, up to 5 MB and 5,000 rows), map its columns once per
layout, review every row against the ledger, confirm, see an import history, and undo a whole import for 30 days.
Imported rows are ledger rows with `source = "spreadsheet"`. Branch `feature/finance-import-b`, PR to `develop`
(chained on IMP-A #284, merged as `8388d942`). Lead 32 folded IMP-C (undo, housekeeping, layouts) into this slice.

Design: FE repo `docs/superpowers/specs/2026-12-17-finance-spreadsheet-import-design.md` (D-FIN-IMP-1..12, accepted
2026-12-17), sections 3, 5 to 11. Parsers: IMP-A SOP `2026-12-17-finance-import-parsers.md`.

## Why

Founders whose bank is not on Mono (or who will not link it) still have statements. Typing hundreds of rows by hand
is the alternative. The import must never count money twice: not on a re-upload, not across overlapping statements,
not against money that is already in the books from the bank feed, an invoice, an expense or a hand-typed row.

## How

| Decision | Choice | Why |
|---|---|---|
| Steps | upload (draft) → mapping → preview → ticks → confirm; nothing touches the ledger before confirm | Design 3 |
| Synchronous | every route is a plain `def`, so FastAPI runs it in its threadpool; no worker job | Design 8 (5,000 rows parse well under a second); keeps parsing off the event loop (test asserts no route is `async`) |
| File reading | bytes decide: `PK` must sniff as XLSX; OLE (`.xls` / password) and PDF get their own messages; NUL bytes refuse; anything else is read as CSV | Design 7 / D-FIN-IMP-4 |
| Scan | `get_scanner()`; anything but `clean` refuses and stores nothing | The scanner is still the no-op placeholder (same as Documents) |
| Storage | `finance-imports/{startup_id}/{batch_id}.{ext}`, private; sha256 checked on every read | Never served back; a swapped object is a 404, not a parse |
| Re-reading | the mapping, preview, ticks and confirm re-read the stored file; no parsed grid in the DB | Design 8; bounded by 5 MB |
| Dedupe 5.1 | `external_ref = "sheet:" + sha256(account|date|direction|amount|description_key|occurrence)[:40]`; partial unique index `(startup_id, external_ref) WHERE source = 'spreadsheet'`; insert `ON CONFLICT DO NOTHING` | Re-uploads and overlapping statements add nothing; two identical POS debits both land (`occurrence`) |
| Dedupe 5.3 | bank and manual ±1 day, paid-invoice inflows and expense outflows ±3 days; same direction and amount; each ledger row absorbs one sheet row (nearest date) | Count-aware (D-FIN-IMP-8): excluded by default, can be ticked back in |
| Dedupe 5.2 | an earlier `spreadsheet` row of the same account, day, direction and amount with another narration → `possible_duplicate`, included | Two real payments of one amount on one day are common |
| Precedence | `already_imported` before `matches_existing` before `possible_duplicate` | Exact beats fuzzy |
| Categories | mapped column resolved to the workspace's spelling (one `used_categories` query per preview); Paystack payouts tagged exactly as the bank feed does; the rest uncategorised | Design 6 / D-FIN-IMP-6 |
| Preview token | sha256 of file sha + mapping + ticks + the outcome (each included row's key, category, payout tag); confirm rebuilds the preview and must match | The founder never imports what they did not see (409 `IMPORT_PREVIEW_STALE`), even when the ledger changed in between (Opus M1) |
| Ticks | stored as `{"include": [...], "exclude": [...]}`, kept only for rows that exist and can be toggled; cleared when the mapping changes | Bounded JSONB; row numbers change meaning under a new mapping |
| Locks | every write takes the batch `FOR UPDATE`; confirm and undo also take `pg_try_advisory_xact_lock` per workspace (409 `IMPORT_BUSY` instead of waiting) | Design 7; the unique index is the backstop |
| Undo | deletes `transactions WHERE import_batch_id = batch AND startup_id = workspace`; 30 days (D-FIN-IMP-3); the batch keeps its summary forever | One transaction; runway refreshed |
| Re-categorised count | rows with `updated_at > created_at` (imported rows are read-only except the category) | The undo dialog states how many categories will be lost |
| Read-only rows | `spreadsheet` joins `_IMPORTED_SOURCES`: category editable, nothing else; no single-row delete | D-FIN-IMP-9 |
| Same file again | `same_file_imported` on the preview when these bytes were imported (not undone) before | The account label is part of the key, so a new label would re-add every row (Opus L4) |
| Storage I/O | the file is read before the row lock and advisory lock; deletes never raise (logged); a failed upload deletes its object | A slow store never holds a lock; a post-commit failure never 500s or stops the sweep (Opus M2, L6, L7) |
| Retention | drafts expire after 24 h; the file is deleted on discard, undo, expiry, and when the undo window ends; hourly self-managed sweep, rows committed before objects are deleted | D-FIN-IMP-12; an orphaned object is the lesser harm |
| Expired drafts | a draft older than 24 h reads as `expired` (404 on every action) even before the sweep runs | No window where a stale draft can be confirmed |
| Layouts | `finance_import_profiles` keyed by the header fingerprint; saved on confirm when `remember_layout` (default true); applied on upload when it still parses | D-FIN-IMP-2 |
| `raw_head` | `[{"row": n, "cells": [...]}]` | The live capture showed list position ≠ row number (blank lines keep their numbers) |
| Roles | `FINANCE_ROLES` (founder, team member, accountant) on every route | D-FIN-IMP-7 |
| Audit | `finance.import.confirmed`, `finance.import.undone` (entity `finance_import_batch`) | Design 9 |
| Rate limit | uploads 10 per minute per user | Design 7 |
| Export | unchanged: the ledger XLSX export already writes formula-looking text with a quote prefix; a test proves it for an imported `=HYPERLINK(...)` narration | Lead: keep formula escaping on any export |

Rejected: a worker job (no gain at 5,000 rows); keeping the parsed grid in JSONB (large rows, the file is bounded);
blocking on the advisory lock (a second click would hang instead of getting a clear 409).

## What's involved

| Area | Path |
|---|---|
| Migration | `alembic/versions/0118_finance_imports.py` (tables, `transactions.import_batch_id`, partial unique index) |
| Models | `app/db/models/finance_import.py`; `finance.py` (`import_batch_id`, index); `enums.py` (`TransactionSource.spreadsheet`) |
| Lifecycle | `app/services/finance/sheet_import/batches.py` |
| Preview + dedupe | `app/services/finance/sheet_import/preview.py` |
| Routes | `app/api/v1/endpoints/finance_imports.py` (registered in `app/api/v1/api.py`) |
| Bodies | `app/schemas/finance_import.py` (`extra="forbid"`) |
| Read-only rule | `app/services/finance/service.py` `_IMPORTED_SOURCES` |
| Housekeeping | `app/worker/scheduler.py` `_due_finance_import_housekeeping` (hourly), `handlers/scheduled.py` (self-managed) |
| Tests | `tests/api/test_finance_imports.py`; `tests/worker/test_job_transactions.py` (sweep registered) |
| Live journey | `e2e/test_finance_import.py::test_spreadsheet_import_journey`, captures `e2e/_captures/finance_import/impb_*.json` |
| FE guide | `docs/fe-integration-guide-finance-import.md` section 3 |

## Verification

- `alembic heads` = `0118_finance_imports`; upgrade, `alembic check` (no drift), downgrade -1, upgrade on a scratch DB.
- Touched tests: `tests/api/test_finance_imports.py` (46), worker scheduler/registry files, finance API and parser tests.
- Live journey against a scratch API (own DB, placeholder keys): upload CSV and XLSX, map, filter, tick, stale token,
  confirm, read-only row, history, remembered layout, possible duplicate, refusals, another workspace 404, undo.
- black, isort, ruff, mypy, bandit, semgrep as CI runs them.

## Operate / roll back

- No new env vars. The hourly sweep runs in the existing worker (`scheduled.finance.import_housekeeping`).
- Roll back: revert the PR and `alembic downgrade 0117_ledger_amount_bigint`. Imported ledger rows stay (with an
  unknown source) unless removed first; undo the batches before downgrading if they should go.

## Opus review (2026-12-18, of `fd850590`)

No HIGH. Fixed with tests: **M1** token did not cover ledger matches; **M2** file deletes could 500 after commit or
stop the sweep; **M3** 5.2 compared stored descriptions (with the ` (Ref: …)` suffix) to the bare narration, so a
mapped reference flagged a row as a possible duplicate of itself; **L4** same-file warning; **L5** 60/min limits on
preview, mapping, rows and one parse per PATCH; **L6** storage read outside the locks; **L7** orphan on failed upload;
clearer message for an undone batch. Checked and fine: scoping on every route and query, IDOR (keys server-built,
sha checked), lock order, `skip_locked` sweep, `ON CONFLICT` predicate.

## Follow-ups

- A real virus scanner (shared with Documents); a `pending` verdict is refused here until one exists.
- Opus L8: undo racing a category edit can raise `StaleDataError` (500) on the edit; map to 409.
- Opus L9: 5.3 matching is greedy in sheet order, not globally optimal (founder can tick rows back in).
- Opus L10: `charges_cover` is one query per Paystack-named credit; load the day sums once.
- **nginx body size (API #288, 2026-12-18; live on the server since 2026-12-18 as `16m` per API host, not the repo's per-route `6m`; see the nginx SOP's "What is actually live").** `deploy/nginx/conf.d/10-hardening.conf:17` sets a global
  `client_max_body_size 1m`; only `/api/v1/onboarding/logo` raises it (3m). So today the edge returns its JSON 413
  `PAYLOAD_TOO_LARGE` for any statement between 1 and 5 MB, and the app's 5 MB rule never runs. The cap does bound the
  multipart spooling the Opus review asked about. Proposal, in both `sites-available/api.cofoundaz.com.conf` and
  `staging-api.cofoundaz.com.conf`, mirroring the logo block (6m = the 5 MB rule plus multipart framing, so a slightly
  larger file still gets the app's actionable `IMPORT_TOO_LARGE` 422):

  ```nginx
  location = /api/v1/finance/imports {
      client_max_body_size 6m;
      client_body_timeout 60s;
      limit_req zone=cfz_prod_general burst=60 nodelay;   # cfz_stg_general on staging
      include snippets/cofoundaz/proxy-backend.conf;
      proxy_pass http://cofoundaz_production;             # cofoundaz_staging on staging
  }
  ```

  Exact match keeps `GET /imports` and every other route at 1m. Shipped in API #288 (merged 2026-12-18); see
  `docs/sop/2026-12-18-nginx-upload-limits.md` for the server apply steps.
- Running-balance check (a mapped Balance column is recognised and ignored in v1).
- FE: built in FE #318 (merged 2026-12-18). Still open there: a ledger "Spreadsheet" source filter and an
  "Imported" chip with the file name.

## Sheet choice (2026-12-18, after the FE #318 walk)

The walk found a dead end: a workbook whose first sheet is a cover or notes page opened on that sheet, and
`PUT /mapping` could only move to another sheet with a full mapping for it, which the founder can't give without
seeing that sheet. Two changes (`app/services/finance/sheet_import/batches.py`):

| Change | Detail |
|---|---|
| Upload picks a sheet with a header | `_grid_with_header`: the first sheet, unless it has no header row and a later **visible** sheet does; all sheets are tried inside one `read_xlsx` parse (`prefer=`), under **one decompression budget**, so a 50-sheet workbook costs no more than reading the file once (security review of #289); a damaged later sheet or a spent budget ends the search and keeps the first sheet, never fails the upload; no header anywhere keeps the first sheet |
| `PUT /imports/{id}/sheet` | `{"sheet": name}` only (`ImportSheetIn`); `set_sheet` re-reads, re-detects the header, applies a matching remembered layout, clears mapping, account label and ticks; 422 `IMPORT_MAPPING_INVALID` for an unknown sheet or a CSV; same locks, roles and 60/minute limit as `PUT /mapping` |

Rejected: letting `PUT /mapping` accept a sheet with no columns (one route, two meanings), and reading every sheet
on upload to offer a preview of each (cost grows with the sheet count for no gain).

Verification: 5 new API tests + the roles test (`tests/api/test_finance_imports.py`, 293 passed with the sheet
service tests); the live journey (`e2e/test_finance_import.py`) uploads a notes-first workbook, switches to Notes and
back, and gets the unknown-sheet 422. Captures: `impb_upload_notes_first_sheet_201.json`, `impb_sheet_put_notes.json`,
`impb_sheet_put_statement.json`, `impb_error_sheet_unknown_422.json`. FE guide section 3.2a. The guide's
too-many-rows row now says it can fail at upload (over 5,030 non-empty rows) as well as on mapping.

FE follow-up: the Columns step can call `PUT /sheet` instead of telling the founder to move the sheet to the front.
