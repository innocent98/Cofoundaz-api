# SOP: staff read the plan catalogue; staff never onboard (widened)

**What shipped:** two small lead-31 calls (2026-12-15), branch `fix/staff-billing-plans-and-onboarding`. No migration, no env change.

| Change | Before | After |
|---|---|---|
| `GET /billing/plans` for active Admin / Super Admin | `422` (the route required an `X-Workspace-Id` header and a membership; staff have no workspace). FE #292 worked around it | `200`, the same read-only catalogue (`plans` + `addons`) a founder gets |
| Staff with a draft they got part-way through (e.g. saved step 1 while revoked) | still sent to `/onboarding` after reinstatement (#268 hid only *untouched* drafts) | hidden from `/auth/me`, refused `409 ONBOARDING_NOT_FOR_STAFF`, whatever step or name the draft reached |

## Why

1. `list_plans` depended on `require_workspace`, which reads a mandatory `X-Workspace-Id` header and resolves a membership. Staff have neither, so FastAPI answered 422 before the handler ran. The catalogue is global data, so no workspace is needed.
2. #268 limited the ghost rule to `is_untouched_draft` (no name, step ≤ 1). A draft where step 1 had been saved while revoked has step 2, so it counted as a dual-role founder. Lead call: **staff never onboard** (memory `staff-skip-onboarding`).

## How

- `require_plan_reader` (`app/api/v1/endpoints/billing.py`): active staff (`staff_role`, same check as SO4) pass with no header, and a header they send is ignored. Everyone else: the header is still required (`422` as `RequestValidationError`) and `resolve_workspace` still demands an active membership (`403`). Any member role can read, as before. The handler no longer receives a membership, so it cannot touch workspace data; the payload is unchanged.
- `is_staff_ghost_draft` (`app/services/onboarding/workspace.py`): now "own workspace whose `onboarding_completed_at` is null". Only a *completed* own workspace (a dual-role founder) or one they joined is real. Callers are unchanged (`/auth/me`, `_own_workspace`, `resolve_or_create_workspace`). The draft row is kept, not deleted (as in #268: KPIs already skip it, and there is no soft-delete path).

Rejected: using `get_verified_user` plus no workspace for everyone (would let any user without a workspace read it; harmless data, but it changes non-staff behaviour for no reason); deleting the draft on reinstate.

## What's involved

`app/api/v1/endpoints/billing.py`, `app/services/onboarding/workspace.py`; tests `tests/api/test_billing_plans_staff.py` (7), `tests/api/onboarding/test_staff_skip_onboarding.py` (the old "keep a draft they started" test became "step-1 draft is hidden", plus "completed own workspace is kept"); e2e `e2e/test_admin_staff.py` (new capture `e2e/_captures/admin_staff/staff_billing_plans.json`); guides `fe-integration-guide-settings-billing.md`, `-admin-staff.md`, `-auth-onboarding.md`.

## Verification

- Unit (scratch Postgres): 212 passed across the new file, `tests/api/onboarding/`, `tests/api/auth/test_me.py`, `test_staff_access.py`, `test_staff_users.py`. black, isort, ruff, mypy clean.
- Live: `e2e/test_admin_staff.py` on a real uvicorn against a scratch DB, the new step returned `200` for an invited Admin with no workspace header; body captured.
- Full suite and the rest of e2e: CI.

## Opus review

No blockers. Access control checked: the staff path needs an unrevoked staff row; the payload carries no workspace data; non-staff behaviour is unchanged (422 / 403). Noted, accepted: a staff member part-way through their own onboarding now gets 409 and must lose staff access to finish founding (intended, "staff never onboard"); a malformed `X-Workspace-Id` still 422s for staff (cosmetic); `_own_workspace` looks only at the newest own startup (only one can be created today).

## Operate / roll back

Revert the PR. Nothing is stored. FE: the FE #292 workaround can now be deleted.

## Follow-ups

- `GET /admin/workspaces` still lists staff-owned ghost drafts (existing SO4 follow-up).
- A staff member who really wants a founder workspace must complete onboarding while revoked or via another account; there is no path for staff to start one (by design).
