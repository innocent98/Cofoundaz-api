# SOP: reinstated staff land on the console, not onboarding

**What shipped:** fix for the 2026-12-14 Admin re-walk finding (FE `docs/checklist/admin-rewalk.md`, top section; FE PR #287): a staff member who was revoked and then reinstated was sent to `/onboarding` at every sign-in. API branch `fix/reinstated-staff-onboarding`. No migration, no env change, no response-shape change.

## Why

| Step | What happened |
|---|---|
| 1. Super Admin revokes the staff member | `platform_staff.revoked_at` set, so `staff_role` is `null`: they are an ordinary user |
| 2. They sign in while revoked | the FE (correctly, for a non-staff user) calls `GET /onboarding/state`, which creates an empty founder draft + founder membership for them |
| 3. Super Admin reinstates them (`POST /super-admin/staff`, same row) | `staff_role` is `"admin"` again |
| 4. Every later sign-in | `GET /auth/me` listed the draft in `memberships` / `active_workspace_id`. The FE's staff landing (`lib/auth/staff.ts::staffLanding`) only sends **staff with no workspace** to the console (the SO4 dual-role rule), so it treated them as an unfinished founder and sent them to `/onboarding`, where `resolve_or_create_workspace` handed back the draft before its staff check |

Root cause: SO4 (#251) refused to *create* a staff draft, but returned any workspace a staff member already owned, including an empty draft made while they were not staff.

## How

| Piece | Change |
|---|---|
| `is_staff_ghost_draft(startup, user_id)` (`app/services/onboarding/workspace.py`) | new: the user's **own** draft that nobody started (`is_untouched_draft`: no name, step ≤ 1, not completed). The caller checks the user is staff |
| `GET /auth/me` (`app/api/v1/endpoints/auth/me.py::_me_payload`) | for active staff, such drafts are left out of `memberships`, so `active_workspace_id` is `null` and the FE's existing rule lands them on the console. No FE change needed |
| `_own_workspace` (same service) | ignores an active staff member's ghost draft, so a staff member who also joined someone's workspace gets the member state from `/onboarding/state` with or without `X-Workspace-Id` (Opus review M1) |
| `resolve_or_create_workspace` (same service) | for active staff, an untouched own draft is refused with the existing **409 `ONBOARDING_NOT_FOR_STAFF`** instead of being returned (covers all onboarding routes, and a staff member typing `/onboarding`) |

**Decisions:**
- **The stray draft is kept, not deleted.** It is hidden from staff and already left out of the console KPIs (SO4 `_customer()`: staff-owned and never onboarded). Deleting a workspace has side effects (`workspace.created` subscribers, billing trial rows) and there is no soft-delete path for startups yet; a hidden empty row is harmless. If the person is revoked again, the draft is theirs again as an ordinary user, consistent with SO4.
- **Only untouched drafts.** A staff member who started filling in their own onboarding (named startup or step ≥ 2), finished it, or joined someone else's workspace keeps the normal founder/member flow (SO4 dual-role rule, FE Opus review M1).
- Nothing changes on revoke or reinstate themselves; the fix is at read time, so it also covers older ghost drafts from before SO4.

Rejected: soft-deleting untouched drafts on reinstate (needs a startup deletion path and touches data for a read-side bug); a FE-only fix (the FE would have to guess which membership is a ghost).

## What's involved

`app/services/onboarding/workspace.py`, `app/api/v1/endpoints/auth/me.py`; tests `tests/api/onboarding/test_staff_skip_onboarding.py` (9 new, incl. parametrised); guide `docs/fe-integration-guide-auth-onboarding.md` (SO4 section: prose only, the bodies are unchanged); SOP `2026-11-18-staff-report-author-and-onboarding.md` decision line updated.

## Verification

- `test_reinstated_staff_go_back_to_the_console_not_onboarding`: through the real `POST /super-admin/staff/{id}/revoke` and `POST /super-admin/staff` (step-up codes), revoke → sign in (`/auth/me` + `/onboarding/state` → 200, draft created) → reinstate → sign in (`staff_role: "admin"`, `memberships: []`, `active_workspace_id: null`, `/onboarding/state` → 409 `ONBOARDING_NOT_FOR_STAFF`, draft still in the DB). **Fails on develop** (`memberships` lists the draft), passes with the fix.
- Opus review (staff access): no blockers; access control OK (`require_workspace` needs an explicit header + active membership, so hiding the draft grants nothing). Fixed M1 (ghost + joined workspace → member state, tested with and without the header) and added the 409-on-every-route test for a staff member holding a ghost draft.
- `test_staff_keep_a_draft_they_started_filling_in` (step 2 draft → still returned) and `test_a_staff_member_who_joined_a_workspace_keeps_it`.
- Bounded neighbours on a scratch DB: `tests/api/onboarding/test_staff_skip_onboarding.py`, `test_state.py`, `test_no_draft_for_invited.py`, `test_state_invited_members.py`, `test_complete.py`, `test_invites.py`, `tests/api/auth/test_me.py` (47 green), the reinstate test in `tests/api/test_staff_access.py`: all green. Full suite and e2e on CI.
- black, ruff, mypy, pylint on the touched files.
- Not live-captured: the reinstated-staff responses equal the existing `me_admin` and `onboarding_state_admin_409` captures (no new shape).

## Operate / roll back

Revert the PR. No migration or env change. Existing hidden drafts reappear for staff (back to the bug), nothing is lost.

## Follow-ups

- `GET /admin/workspaces` still lists staff-owned ghost drafts (existing SO4 follow-up).
- A staff member who saved onboarding step 1 while revoked has a *touched* draft and still goes to `/onboarding` after reinstatement (treated as a dual-role founder). Untouched is the common case seen in the re-walk; widen only on a lead call.
