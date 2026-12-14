# SOP: Idea Brief, API slice A (Idea Clarity)

**What shipped:** a per-workspace **Idea Brief** (six areas, clarity levels, history) with read/edit/
version/restore endpoints, an `idea_clarity` summary on the dashboard and the Validation overview, and a
`brief` context section that all four AI Co-Founder agents read. No model calls. Branch
`feature/idea-brief-api-a`, migration `0111_idea_briefs`. FE guide: `docs/fe-integration-guide-idea-brief.md`.

## Why

First real-user feedback (2026-12-02): the AI "just goes to the next thing", and nothing helps a founder
who is unclear about the idea get clear before Validation. The design (FE repo
`docs/superpowers/specs/2026-12-02-idea-clarity-design.md`, D-IDEA-1..8 accepted 2026-12-03) adds an
Idea Coach that writes a living brief. Slice A is the data the coach will write into, and it is useful on
its own: a saved, editable statement of the idea that every chat agent reads, instead of a one-liner.

## How (key decisions)

| Decision | Choice | Why / alternative rejected |
|---|---|---|
| Storage | One row per workspace, six areas as JSONB keyed by a code registry (`AREAS`) | Mirrors `CANVAS_BLOCKS`; adding an area (D-IDEA-8) is a code change, not a migration. Six columns rejected: per-area metadata (source, author, timestamps, coach fields) would be ~60 columns |
| Levels | Stored `assessed_level` (written only by the coach / re-check in slice B) capped by code **floors** | D-IDEA-3. Clients can never set a level (`extra="forbid"`, 422). Without an assessment a written area is at most `rough`, so slice A never shows `clear`; honest, and the FE builds the green state for slice B |
| Floors | empty → missing; < 12 words → rough; alternatives need 2 items; riskiest assumption must mention a test | Cheap, deterministic, explainable hints |
| Seeding | Lazily on first `GET`, from `startup.description` + `profile.notes` into `problem`; version 1 `actor_kind=onboarding` | No model call; existing workspaces get a brief the first time anyone opens it |
| Summaries | `clarity_summary` is a pure read: with no row it reports what the seed would be (`has_brief: false`) | The dashboard/Validation must not create rows as a side effect |
| History | Snapshot per write, cap 50, restore = a new version (`actor_kind=restore`) | Same as canvas versions (D-BB-1) |
| Concurrency | `version` on PATCH/restore → 409 `BRIEF_VERSION_CONFLICT`. Writes read the brief under a row lock (`lock_brief_for_write`: `SELECT … FOR UPDATE` + fresh values), so two writes on the same version run in turn and the second gets 409; an `IntegrityError` on `uq_idea_brief_version` in `_commit_write` is also mapped to 409, never a 500 (lead review M1) | Same contract as canvases, made race-safe |
| Roles | `IDEA_BRIEF_READ_ROLES` = every member, `IDEA_BRIEF_WRITE_ROLES` = founder + team member | D-IDEA-2 (canvas rule); author names never e-mails (`person()` → "A team member") |
| Chat context | New `brief` section (label "Your idea brief") in all 4 agents; each area goes in whole (areas are capped at 1000 on write), escaped and fenced. Once the brief has text, the profile section (`_profile_with_brief`) leaves out the one-liner and the onboarding notes **only when the brief holds them in full**, so the idea is never in the prompt twice and nothing is lost (notes longer than the 1000-char seed, or a Problem the founder rewrote, keep the onboarding text in the profile) | Lead's ask after #257 (full one-liner 1000 + notes 1500). Done by swapping the `profile` section's builder, not by editing `_profile`; #257 merged in from develop without conflict |
| No-op writes | Same text → 200, same version, no event | So the FE can send the whole form |

## What's involved

| Area | Files |
|---|---|
| Migration | `alembic/versions/0111_idea_briefs.py` (`idea_briefs`, `idea_brief_versions`); 0110 is held by the open Legal PR #254, see its CHAIN NOTE |
| Models | `app/db/models/idea_brief.py`; registered in `app/db/models/__init__.py` |
| Roles / errors | `app/db/models/enums.py` (`IDEA_BRIEF_READ_ROLES`, `IDEA_BRIEF_WRITE_ROLES`); `app/core/errors.py` (`BriefVersionConflict`) |
| Service | `app/services/idea_brief/areas.py` (registry, floors, `effective_level`), `service.py` (seed, CRUD, versions, serializers, `clarity_summary`) |
| API | `app/api/v1/endpoints/idea_brief.py`, `app/schemas/idea_brief.py`, mounted at `/idea-brief` in `app/api/v1/api.py` |
| Chat | `app/services/ai_cofounder/context.py` (`_brief`, `_in_brief`, `_profile_with_brief`, `_profile_section`, `SECTIONS`), `agents.py` (`brief` in 4 agents) |
| Summaries | `app/services/dashboard/service.py` (`idea_clarity`), `app/services/validation/service.py` (`overview` → `idea_clarity`) |
| Event | `idea_brief.updated` `{startup_id, version, changed, assumptions_changed, actor_kind, clear_count}`; no consumer yet (Analytics later) |

## Verification

- Unit/API: `tests/api/test_idea_brief.py` (seed, edit, 409/422, floors, versions + cap, restore, role matrix
  for all 7 roles, outsider + cross-workspace 403, summaries for every role), `tests/services/ai_cofounder/
  test_brief_context.py` (all 4 agents read it, profile drops the idea line, fence escaping),
  `tests/test_idea_briefs_migration.py` (one head; upgrade/downgrade/upgrade). Plus the existing AI
  Co-Founder, dashboard and Validation overview tests: 181 passed locally on a scratch Postgres.
- Migration round trip on a scratch DB, `alembic heads` = one head, `alembic check` clean.
- Live: `e2e/test_idea_brief.py` against a real uvicorn on a scratch DB with every role invited; captures
  in `e2e/_captures/idea_brief/` are the FE guide's source. A chat reply lists "Your idea brief" (stub model).
- Lint/format/type: black, isort, ruff, mypy clean. Full suite, e2e suite, coverage and scans left to CI.

## Operate / roll back

- Deploy runs the migration; nothing to configure. Existing workspaces get a brief on first open.
- Roll back: revert the PR and `alembic downgrade 0109_analytics_exports` (drops both tables; briefs are
  lost, and re-seed from onboarding if the slice comes back). If #254 has merged first, downgrade to
  whichever revision this one was re-chained onto.

## Follow-ups

- **Decided in slice B** (`docs/sop/2026-12-04-idea-coach-api-b.md`): a restore keeps each area's grade
  (it travels with its text), marks restored text `source=restore` and drops pending suggestions. Slice B also
  changed the hint rule (the assessment's own line shows unless a floor holds the level down). Original note:
  whether a restore resets `assessed_level` / `checked_at` / `hint` on the restored
  areas. Today a restore brings back the snapshot's area metadata as it was, so an old assessment comes back with
  its text; that is only correct while the text is identical to what was assessed. Slice B, which writes
  assessments, should either clear them on restore or keep them when the text matches.

- **Slice B:** done on `feature/idea-coach-api-b` (see its SOP).
- **Slice C:** done on `feature/idea-brief-api-c` (see `docs/sop/2026-12-04-idea-brief-api-c.md`); it also uses `first_all_clear_at`.
- Migration numbering: whichever of #254 / this PR merges second re-chains its `down_revision`.
