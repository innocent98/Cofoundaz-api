# Legal slice 3, L3-D: the slice-1 fold-ins (API)

## What shipped
The company's legal entity card (gap row 8) and an owner plus linked documents on compliance items (gap row 22).
Branch `feature/legal-s3-foldins`, migration `0116_legal_foldins` (on `0115_legal_contracts`). PR to `develop`, not merged.

## Why
Slice 1 had no `legal_entities` table, so the completion card could show no entity data and templates could not fill
the company name or registration number. A compliance item had only audit stamps (`created_by`), no one who answers
for it and no way to attach the filing receipt. Design: FE repo `docs/superpowers/specs/2026-12-16-legal-slice3-design.md`
section 9, D-LEG-31 to D-LEG-33. Rows 9, 15 and 21 stay deferred (D-LEG-33).

## How
| Decision | Choice | Why |
|---|---|---|
| Entity write | `PUT` replaces the whole card; omitted optional fields clear | One form, one state; no partial-update ambiguity |
| Entity type and jurisdiction | closed lists (`ENTITY_TYPES`, `JURISDICTIONS`), returned as `options` by `GET` | The FE hard-codes neither; templates can rely on the codes |
| Future formation date | 422 | A company cannot have been formed tomorrow |
| Owner rule | active founder or team member of the workspace, checked on every write, 422 `owner_id` otherwise | Membership changes without the user row changing, so an FK cannot hold it. Same message for foreign, unknown and wrong-role ids, so nothing is confirmed |
| Re-sending the current owner | accepted even if they have left | An unrelated edit must never be blocked by a stale owner |
| Owner display | `owner: {id, name, active}`, `null` if none; name falls back to "A team member", never an email | Advisors read the calendar; addresses are F and TM only |
| Recurring series | next occurrence keeps the owner | The next filing is the same obligation |
| Links | `compliance_item_links`, document OR file (CHECK, as `advisor_requests` and `contracts`), partial unique indexes, CASCADE on all FKs | A double click is a no-op; a hard-deleted document takes its link. Trashed documents stay linked and read `trashed: true` |
| Link target rule | live document or file of this workspace, else 404 | A foreign id is never confirmed |
| Legal advisor | reads the calendar; a link shows `id`, `kind`, `created_at` and nothing else | The advisor has no Documents access; a name would leak it |
| Notifications | new type `legal.compliance.assigned` to the new owner only (not the assigner, not self-assign, not a repeat) | See the decision below |
| Auto-fill | `legal.jurisdiction` prefers the entity, then Formation; new specs `legal.entity_name`, `legal.reg_no` (source `legal_entity`); the AI contract review prompt prefers the entity jurisdiction too | Closes the TODOs left by L3-A and L3-B |

**Owner reminders (lead decision).** The design says due and overdue reminders "also go to the owner". They already go
to every founder, team member and legal advisor (`AUDIENCE`), and an owner is always one of those, so no recipient was
added. What changed: the reminder `data` now carries `owner_id` (the FE can mark "yours"), and the owner gets the new
`legal.compliance.assigned` notification. If the intent was that **only** the owner is reminded, that is a behaviour
change to the slice 1 audience and needs a decision.

Alternatives rejected: a join table for owners (one owner is the design); storing the owner's name (goes stale); a
`me` / `unowned` filter (the FE knows its own id; not in the design).

## What's involved
| Area | Path |
|---|---|
| Models | `app/db/models/legal.py` (`LegalEntity`, `ComplianceItemLink`, `ComplianceItem.owner_id`), `app/db/models/__init__.py` |
| Migration | `alembic/versions/0116_legal_foldins.py` |
| Schemas | `app/schemas/legal.py` (`LegalEntityPut`, `ComplianceLinkCreate`, `owner_id` on create and update) |
| Services | `app/services/legal/entity.py` (new), `app/services/legal/compliance.py` (owner check, `ItemContext` batch loader, links), `app/services/legal/contract_review.py` (`_jurisdiction`) |
| Endpoints | `app/api/v1/endpoints/legal.py`: `GET/PUT /legal/entity`, `POST /legal/compliance-items/{id}/links`, `DELETE /legal/compliance-items/{id}/links/{link_id}`, `?owner_id=` on the list |
| Notifications | `audience.py`, `categories.py`, `registry.py` (`legal.compliance.assigned`), `app/worker/handlers/scheduled.py` (`owner_id` in the reminder payload) |
| Auto-fill | `app/services/documents/generator.py`, `app/services/documents/legal_templates.py` (`_SOURCES`) |
| Tests | `tests/api/test_legal_foldins.py` (36 cases); live `e2e/test_legal_foldins.py` |
| Docs | FE guide `docs/fe-integration-guide-legal-entity-compliance-owners.md`; captures `e2e/_captures/legal_foldins/` (39) |

The list endpoint loads owners and links in two queries for the whole page (`ItemContext`), not per row.

## Verification
- Unit: `tests/api/test_legal_foldins.py` plus the existing legal suites that touch the same code
  (`test_legal.py`, `test_legal_notifications.py`, `test_legal_templates.py`, `tests/services/legal`,
  `test_legal_scheduler.py`, `test_legal_models.py`): 390 passed on a scratch Postgres (these files plus `test_legal_contracts.py`, `test_scheduled_handlers.py` and
  the notifications registry tests).
- Migration: upgrade, downgrade, upgrade round trip and `alembic check` ("No new upgrade operations detected") on a
  scratch database.
- Live: `e2e/test_legal_foldins.py` against a real uvicorn on a scratch stack, 39 captures. Nothing canned, nothing set
  in the database.
- Not live: template auto-fill through `GET /legal/templates/{key}` (no template uses the new specs yet), reminders (scheduler
  timer), email delivery of the assigned notification. All labelled in the FE guide's table.
- Lint, format and type-check as CI runs them: `black --check app tests`, `ruff check app tests`, `mypy app`.

## Operate / roll back
No env vars, no flags, no backfill: existing items have `owner_id` null and no links. Deploy runs `alembic upgrade head`.
Downgrade `0116` drops both tables and the column and is **lossy** (every entity, owner and link). The documents and
files the links pointed at are Documents rows and are not removed. The migration chains on `0115`, which is on
`develop`, so no re-chaining is needed.

## Follow-ups
- FE slice L3-4: entity card on `/legal`, owner picker and filter, linked docs on an item; add `legal_entity` to the
  FE's auto-fill source labels.
- No shipped template uses `legal.entity_name` or `legal.reg_no`; the founder and services agreements could.
- `legal.compliance.assigned` links to `/legal` only; add a per-item anchor when the FE has one.
- Owner reassignment writes no activity row (slice 1 has none for compliance edits).
