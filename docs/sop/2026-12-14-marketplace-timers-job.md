# SOP: the `marketplace.timers` worker job failed on every run

**What shipped:** a one-line registration fix in the worker handler, a quieter log, and two tests
that run the job through the real worker runner. Branch `fix/marketplace-timers-job`, PR to
`develop`. No migration, no config change.

## Why (root cause)

The scheduler enqueues `marketplace.timers` once a minute, unconditionally, on every environment
that runs the worker (dev, staging, and production via `docker-compose.prod.yml`'s `worker`).

The runner (`app/worker/runner.py:run_once`) runs each handler inside `db.begin_nested()` (a
SAVEPOINT) unless the handler was registered with `manages_transactions=True`. But
`timers.tick` commits as it goes: every pass starts with `expire_unpaid`, which reads candidates and
then calls `db.commit()` before talking to Paystack. That commit closed the SAVEPOINT, and the next
statement raised:

```
Can't operate on closed transaction inside context manager.  Please complete the context manager before emitting further commands.
```

So every tick failed, was re-queued with backoff, and retried up to `WORKER_MAX_ATTEMPTS`, while a new
job was enqueued each minute: a steady stream of `[worker] job … (marketplace.timers) failed` warnings.

It went unnoticed because every existing timer test calls `timers.tick(db, …)` directly, never
through the runner. Present since slice C (#234, `e59e1d6f`, 2026-11-12). The Sales outreach jobs had
the same bug and the same fix earlier (`72b65be9`).

**Impact beyond log noise:** on any environment with real bookings (staging, where payments run on
Paystack test keys), none of the timers ever completed past the first read: lapsed holds weren't
expired, the 48-hour acceptance window didn't expire bookings or refund them, refund retries,
consultation hand-over, auto-release and overdue notices never ran. Production has
`MARKETPLACE_PAYMENTS_ENABLED=false`, so no bookings exist there and nothing was owed, but the job
would have failed every minute after launch.

## How

- `app/worker/handlers/marketplace.py`: `register_handler(..., manages_transactions=True)`, as for
  the other handlers that commit per unit (Sales send/bounce, Documents trash purge, e-sign finalize,
  AI co-founder reply). The runner then calls it outside the SAVEPOINT, and on failure only rolls
  back the uncommitted tail; `tick` already commits each hold, booking and refund on its own.
- The per-minute summary logs at INFO only when something happened, DEBUG when all counts are 0.
- **Not gated on the Marketplace flags (deliberate).** With Marketplace off the job finds nothing and
  succeeds (six indexed SELECTs). Gating it on `MARKETPLACE_PAYMENTS_ENABLED` would strand money:
  refunds and expiries owed on bookings taken while payments were on must still run after the switch
  is turned off.

## What's involved

| File | Change |
|---|---|
| `app/worker/handlers/marketplace.py` | `manages_transactions=True`; INFO/DEBUG log level; docstring with the why |
| `tests/api/test_marketplace_booking.py` | `_timers_job_through_the_runner` helper + 2 tests: clean no-op with nothing due; a lapsed hold expired (booking `expired`, order `failed`) via `runner.run_once` |
| `docs/checklist/PROJECT_CHECKLIST.md` | Module 16 line |

## Verification

- Reproduced on a scratch Postgres 17 + Redis (Homebrew, own ports, not the shared stack) migrated to
  head (`0114`) at develop `646ff06e`: `scheduler_tick` then `run_once` left the job `queued` with the
  error above. After the fix: the retried job and a fresh one both `succeeded`, `error=None`.
- The two new tests failed before the fix with the exact worker error and pass after.
- `tests/api/test_marketplace_booking.py` (70) and `tests/worker/test_runner.py` +
  `test_entrypoint.py` (15) pass, except one pre-existing failure that also fails on clean develop on
  this Mac (`test_a_consultation_booking_holds_the_slot_and_returns_a_checkout_url`, a slot-time
  assertion; unrelated). black, isort, ruff, mypy clean. CI runs the full suite.

## Operate / roll back

Nothing to configure. After deploy, the worker log should stop showing
`(marketplace.timers) failed`. Roll back by reverting the PR (the job goes back to failing; no data
impact either way beyond the timers not running).

Old failed/queued `marketplace.timers` rows in `jobs` are harmless: queued ones succeed on their next
retry; failed ones are history.

## Follow-ups

- Other handlers whose service commits internally should be checked the same way (a runner-path
  test per scheduled job would catch it). Not audited here.
- The pre-existing local failure of the consultation-booking slot test on this Mac (passes or fails
  by machine clock/timezone); CI is the authority.
