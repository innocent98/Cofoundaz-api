# SOP: Production API launch prep (docs only)

**What shipped:** a release audit and a launch runbook for the first production API release
since September. Docs only; nothing deployed, merged or run on a server. Branch
`chore/prod-api-launch-prep`.

| File | Purpose |
|---|---|
| `docs/deployment/PROD_API_RELEASE_REPORT.md` | release diff `main..develop`, migration chain + risky migrations, hidden modules and their prod switches, env-name checklist, provider callbacks, the tester-data decision |
| `docs/deployment/PROD_API_LAUNCH.md` | step-by-step runbook: pre-flight, backup + restore drill, sync PR + fast-forward promotion, migration watch, verification, rollback, FE switch, callbacks |

## Why

Adebayo lifted the hold on the production launch on 2026-12-02. The API on `main` had not
moved since September while `develop` gained 521 commits, and real testers use www today.

## Key findings (each changed the plan)

| Finding | Effect |
|---|---|
| The 2026-09-21 release (#89, a merge commit) **never deployed**: `CD (production)` found no image for its SHA. Last good prod deploy is `482df957` (2026-09-03), schema likely `0010_dashboard`. | 97 migrations, not 81; runbook §1.1 reads `alembic current` first. |
| `main` has 1 commit `develop` lacks (the empty #89 merge), so `develop → main` cannot fast-forward, and a merge commit cannot deploy. | Runbook §3: sync PR merges `main` into `develop` (empty diff), staging proves the new head, then fast-forward `main`. |
| `production` environment has no required reviewer; `main` has no branch protection. | Runbook §0.4 adds both before promotion. |
| Both `.env*.example` files miss 63/73 names that `config.py` reads. | Report §2 is the authoritative name list until the examples are fixed. |

## How

Read-only investigation: `git` (rev-lists, tree diffs, migration `down_revision` parsing),
`gh` (workflow runs, environment/secret **names**, branch protection), and source reads of
`app/core/config.py`, the deploy action and the compose file. No secret value and no
`.env*.enc` content was read.

Rejected: "merge commit like earlier releases" (fails the staging-verified gate, as in
September); force-resetting `main` to `develop` (needs a force-push and rewrites `main`'s
history, while the sync PR achieves the same with an ordinary merge).

## Verification

Facts are cited in the report with the command that produced them. The runbook has **not**
been executed; its status line says so. Docs-only PR: CI runs only the always-on `ci-gate`.

## Operate / roll back

Revert the PR to remove the docs; nothing else changed.

## Follow-ups

- Tester data DECIDED 2026-12-03: testers re-register, prod starts empty (report §4, runbook §7.0).
- Adebayo: Paystack test vs live, env PR (`.env.production.enc`), merge the sync PR, gate `production`, switch date + tester notice.
- Update `.env.example` and `.env.production.example` with the missing names (code PR).
- Nightly backup cron + off-host copy (DEPLOYMENT_GUIDE §9, still unwired).
- After launch: correct `BRANCHING.md`'s *NOT VERIFIED* banner and this runbook's status.
