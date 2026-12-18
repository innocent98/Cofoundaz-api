# SOP: audit of every worker job for the runner-SAVEPOINT bug

**What shipped:** an audit of all ~90 registered worker handlers (and the 21 scheduler-enqueued job
types) for the bug fixed in #269 and `72b65be9`, plus a guard test that keeps it from coming back.
**Result: no further job is affected.** No production code changed. Branch
`fix/worker-job-savepoint-audit`, PR to `develop`. No migration, no config.

## Why

`app/worker/runner.py:run_once` runs each handler inside `db.begin_nested()` (a SAVEPOINT) unless the
job type is registered with `manages_transactions=True`. A handler whose call path runs
`db.commit()`, `db.rollback()` or `db.begin()` on the session it was handed closes that SAVEPOINT;
the next statement raises "Can't operate on closed transaction" and the job fails on every run. It
shipped twice because every test called the service directly, never the runner.

## How the audit was done

1. Listed every `register_handler(...)` call (`app/worker/handlers/*.py`) and the job types the
   scheduler enqueues (`app/worker/scheduler.py`, plus `marketplace.timers`).
2. Listed every `commit` / `rollback` / `begin` / `SessionLocal` use outside the API layer
   (`grep` over `app/services`, `app/platform`, `app/worker`, `app/core`).
3. Followed each handler's call path (AST call graph, then read by hand where names collided).
4. Classified each commit site: (a) endpoint-only, never reachable from a handler; (b) its own
   `SessionLocal()` session, which is the sanctioned way to commit inside a wrapped job; (c) on the
   job's own session, so the job must be self-managed.

## Findings

**Self-managed jobs (class c), all already registered `manages_transactions=True`:**

| Job type | Handler | Schedule | Why it commits | Runner-path test |
|---|---|---|---|---|
| `marketplace.timers` | `handlers/marketplace.py` | every minute | `timers.tick`: one commit per hold/booking/refund (money) | `tests/api/test_marketplace_booking.py` (#269) + guard sweep |
| `scheduled.sales.outreach_send` | `handlers/sales_outreach.py` | 5-min bucket | `reserve_step`/`deliver`: commit before each SMTP send | `tests/worker/test_sales_outreach_scheduler.py` |
| `scheduled.sales.outreach_bounces` | `handlers/sales_outreach.py` | 5-min bucket | `poll_bounces`: commit per message | same |
| `scheduled.documents.trash_purge` | `handlers/scheduled.py` → `documents/trash.py:run_purge` | daily | commits per batch | `tests/worker/test_documents_trash_purge.py` + guard sweep |
| `scheduled.finance.import_housekeeping` | `handlers/scheduled.py` → `finance/sheet_import/batches.py:run_housekeeping` | hourly | commits the row changes, then deletes stored files | `tests/api/test_finance_imports.py` + guard sweep (added 2026-12-18, IMP-B) |
| `documents.signature_finalize` | `handlers/documents_sign.py` | on demand | claims/unclaims and commits before emails | `tests/worker/test_documents_sign_finalize.py` |
| `ai.cofounder.reply` | `handlers/ai.py` → `ai_cofounder/orchestrator.py` | on demand | commits decision, debit and reply separately | `tests/worker/test_cofounder_reply_handler.py` |

**Wrapped jobs that touch a session but are safe (class b):**

| Where | Why safe |
|---|---|
| `platform/llm_budget.py:_debit_independent` (every metered LLM call: all `ai.*`, `business.*`, `validation.*`, `marketing`, `sales_ai`, `finance_model`, `readiness`, `funding` jobs) | debits through its own `SessionLocal()`, so the job's SAVEPOINT is untouched (and the debit survives a job rollback, by design) |
| `handlers/plan.py:_report_progress` (`business.plan.generate`) | progress written from its own `SessionLocal()` |

**Commit sites that no handler reaches (class a):** `readiness/service.py` (`get_score`,
`force_recompute`, `snapshot`, `put_inputs`), `readiness/{deck,qa,narrative}.py` (`get_*`/`list_*`),
`health_score/service.py` (`get_overview`, `resolve_recommendation`), `billing/flows.py`
(`change_plan`), `flags.py`, `journal/lock.py`, `funding/data_room_gate.py`, `reports/founder.py`,
`staff/*`, `support/*`, `auth/*`, and the one-off scripts/backfills. All are called from API
endpoints only. (`snapshot` names in `documents/versions.py` and `funding/term_sheets.py` are
different functions and do not commit.) The money jobs that run wrapped,
`scheduled.finance.payments_sync` and `scheduled.finance.invoice_overdue`, plus the Paystack/
Flutterwave/Mono provider calls, contain no commit on the job's session.

**All other registered handlers** (calendar, funding, learning, marketing, readiness, validation,
sales AI, scheduled per-workspace jobs, invoice/e-mail jobs, analytics) never touch the session
transaction: they `flush()` and let the runner commit.

## What changed

- `tests/worker/test_job_transactions.py` (new):
  - `test_self_managed_set_is_pinned`: the six self-managed job types are an explicit list; adding
    or dropping one fails the test until this SOP's table is updated.
  - `test_wrapped_handlers_never_touch_the_session_transaction`: AST walk over every handler
    registered *without* `manages_transactions`; fails if a call path reaches `db.commit()`,
    `db.rollback()` or `db.begin()` (sessions named `db`/`session`; own `SessionLocal()` sessions are
    ignored). This is the guard that would have caught both earlier bugs before merge.
  - `test_static_guard_sees_the_known_self_managed_jobs`: sensitivity check, the same walk must flag
    the marketplace and sales jobs.
  - `test_sweep_runs_through_the_runner_without_closing_the_savepoint`: the no-payload global
    sweeps (`qa_retention`, `analytics.purge`, `trash_purge`, `import_housekeeping`, `marketplace.timers`) run through
    `runner.run_once` and must succeed.

## Verification

Run locally on a scratch Postgres (not the dev DB): the new file, 7 tests, pass; `black --check`,
`ruff check app tests`, `mypy app` clean. CI runs the rest.

## Limits of the guard (read before trusting it)

The static walk follows a call when the callee name is unique, or, for a shared name
(`sync_connection`, `snapshot`), only the definitions in a module the caller imports. It counts
receivers named `db`/`session` only (not `self.db`), ignores `.close()` and `db.connection().commit()`,
does not follow functions passed as values (event-bus subscribers, callbacks), and skips `app/core`,
`app/db`, `app/utils`. The Opus review traced those by hand (event subscribers, SQLAlchemy listeners,
payments sync, notification/health/readiness triggers) and found none that commit. The per-workspace
jobs need a `startup_id` and are covered by the static walk only, not run empty. A job that commits
only on a rare branch is best proven by a runner-path test with that data, as #269 did.

## Operate / roll back

Tests only; nothing to deploy. Staging check, if wanted (no secrets needed): worker log lines
`[worker] job … failed: Can't operate on closed transaction` or
`select type, count(*) from jobs where status in ('queued','failed') and error ilike '%closed transaction%' group by type`.
The audit predicts only the two already-fixed jobs ever showed it.

## Follow-ups

- Latent, not reachable today (Opus review): `llm_budget._debit_independent` writes the daily usage row
  on a second session. A wrapped job that makes a successful metered call and then a second one would
  have the second session wait on the row the job's still-open transaction already wrote, and nothing
  sets a `lock_timeout` (`app/db/session.py`). No job does this now; worth a `lock_timeout` or a test
  if one is added.
- A Sales/Documents job that gains a commit later is caught by the pinned-set and static tests, not
  by a runner-path test; add one when its data path is non-trivial.
