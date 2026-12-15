# SOP: CodeQL scope, checklist reconcile, first Super Admin in the launch runbook

**What shipped:** three small housekeeping changes from the lead-30 follow-ups, branch `chore/codeql-tests-checklist-runbook`. No migration, no runtime change beyond one import line.

## CodeQL (41 open alerts, `security-and-quality` suite)

The scan is the `codeql.yml` workflow (not default setup). Almost every alert is a note-level code-quality rule on test or tooling code. Fix: real ones in `app/`, a config file for the rest (`.github/codeql/codeql-config.yml`, wired into the workflow with `config-file`). Security queries still run on `app/`.

| Alerts | Rule | Where | Decision |
|---|---|---|---|
| 24-33 | `side-effect-in-assert` (error) | `tests/api/test_*` (`assert client.delete(...)...`) | Test-only. pytest rewrites asserts and the suite never runs with `-O`. `tests` excluded |
| 4-11 | `catch-base-exception` | `tests/services/**/test_*concurrency*` | Test-only (threads must report any failure). Excluded |
| 13-17 | `implicit-string-concatenation-in-list` | `tests/test_*_migration.py` | Test-only (deliberate long strings). Excluded |
| 1, 34, 35, 38 | `import-and-import-from`, `unused-import`, `unnecessary-lambda` | `tests/worker`, `tests/conftest.py`, `tests/platform/test_realtime.py` | Test-only. Excluded |
| 2 | `unused-import` | `alembic/versions/0025_*` | Frozen migration. Excluded |
| 36 | `unused-import` | `alembic/env.py` (`import app.db.models`) | Deliberate side-effect import that registers the tables. Excluded |
| 3 | `clear-text-logging-sensitive-data` (error) | `scripts/gen_passlib_golden_hashes.py` | One-off tool that prints hashes of fixed test passwords (`password1`…). No real secret. `scripts` excluded |
| 18-23, 40, 41 | `ineffectual-statement` | `app/platform/{ai,email,events,storage}.py`, `llm.py` | False positive: Protocol method bodies `...` and dataclass field annotations. Rule filtered out (note-level; ruff covers real cases) |
| 39 | `import-and-import-from` | `app/api/v1/endpoints/notifications.py` | **Real, fixed**: `import app.platform.realtime as realtime` plus a `from app.platform.realtime import ...` is now `from app.platform import realtime` |
| 12 | `empty-except` | `app/main.py:65` | Stale: the alert is on an old commit (`892a932`); `develop` has no empty except there. Closes on the next scan |

The alerts only close on the next CodeQL run on `develop` (they are not dismissed by hand). If any reappear after the config lands, dismiss with the reason above.

## Checklist reconcile

`docs/checklist/PROJECT_CHECKLIST.md` was last reconciled at #252 (2026-11-18). Updated against `origin/develop` @ `f06abb8d` (through #270): Idea Brief API C ticked (#264), Legal slice 2 ticked (#270), module rows (Idea Clarity, Legal, Admin #268, Production launch: #256/#258/#267 merged, launch itself not run), migration head `0113_legal_advisor_requests`. Tallies were not recomputed. Only merged work ticked.

## Runbook

`docs/deployment/PROD_API_LAUNCH.md` §5a "Create the first Super Admin" after the post-migrate checks: prerequisites (verified, TOTP on), the exact command, pass line, and that the danger zone needs a second Super Admin promoted from the console Staff tab. Command messages checked against `app/scripts/create_super_admin.py`.

## Verification

black, ruff, mypy on `app`; `tests/api/notifications` run on a scratch DB (the module is imported by `test_stream.py`). CodeQL itself can only be proven by its CI run on this PR.

## Follow-ups

- §5 of the runbook still says `alembic heads` prints `0109_analytics_exports`; the head is now `0113_legal_advisor_requests`. Update when the release SHA is final.
- After merge, confirm the alert count on the next `develop` scan.
