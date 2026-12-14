# SOP: Idea Brief, API slice C (Idea Clarity): push, stage question, all-clear, mission nudge

**What shipped:** the brief now feeds the rest of the product.
- **Push to a canvas:** Lean or Business Model, append-only, with a new canvas version per D-BB-1/4.
- **Push to Validation:** chosen candidate assumptions become `Assumption` rows, and the riskiest-assumption area goes in as `high`.
- **The stage question (D-IDEA-6):** asked once, the first time the brief is clear while the stage is `idea`; only a founder answers. Yes moves the stage and offers the Validation roadmap template without applying it.
- **The `idea_brief.all_clear` notification:** in-app only, to founders and team members (L7).
- **The Today's Mission nudge:** "Clarify your {area} (10 min)", with an `action` that opens the Idea Coach.

PR innocent98/Cofoundaz-api#264, branch `feature/idea-brief-api-c`, migration `0114_idea_brief_push_stage`. Opus review fixes M1-M3 and L4-L6 landed on the same PR (2026-12-07). FE guide: `docs/fe-integration-guide-idea-brief.md`, Part 3 (§16-22).

## Why

D-IDEA-5 and D-IDEA-6 (FE repo `docs/superpowers/specs/2026-12-02-idea-clarity-design.md`, all accepted
2026-12-03). Slices A and B made a clear brief possible. Slice C makes clarity useful: the brief reaches the canvases and Validation, and the stage (which never advanced on its own) can move once the idea is clear.

## How (key decisions)

| Decision | Choice | Why / alternative rejected |
|---|---|---|
| Canvas mapping | `problem`→Lean `problem`. `customer`→`customer_segments` on both canvases. `solution`→Lean `solution` + `unique_value_proposition`, and BMC `value_propositions`. An area goes as one item (its whole text). `alternatives` never goes to `unfair_advantage` | Design §3.5 |
| Canvas write | `push_to_canvas` locks the brief and then the canvas row (`FOR UPDATE`). It de-dups each item ignoring case and spaces, against the block and within the push. It writes through `save_canvas(..., source="idea_brief")`, so the version bump, the snapshot (cap 50) and the `business.artifact.completed` event all behave as for a manual save. `idea_brief` was added to `VERSION_SOURCES` | Append-only D-BB-4. Live sync (D-IDEA-5 b) was rejected |
| Confirm-first | `dry_run: true` returns exactly what would be added and writes nothing | The FE's confirm dialog shows the real diff |
| Repeat | 409 `NOTHING_NEW_TO_PUSH` / `ASSUMPTIONS_ALREADY_ADDED` when nothing is new. A partly new Validation push is 201 with `skipped` | The design says 409 on repeats; a partial push should still add the new ones |
| Assumption risk (accepted lead default, D-IDEA-5, lead 30 2026-12-07) | A candidate keeps the risk stored on the brief (default `medium`, which a person may have changed). The riskiest-assumption area is always `high`. Statements must match a brief candidate (422 otherwise), so a client cannot add arbitrary rows through this route | The design text says "candidates `medium`", but the stored risk is the founder's own choice; this matches the lead's brief |
| All-clear trigger | `service._mark_first_all_clear` runs inside `_commit_write` (every brief write: person, coach, re-check, restore, suggestion accept), under the brief row lock. It fires the first time the brief is 6/6, or 5/6 with `riskiest_assumption` clear. It stamps `first_all_clear_at` (a slice A column, now used) and sets `stage_suggestion=pending` if the stage is `idea`. It publishes `idea_brief.all_clear {startup_id, clear_count, stage_suggested}`. Never again after that | "First time only" (design §5). A brief that drops and clears again is not news |
| Stage answer | `POST /idea-brief/stage-suggestion/{accept\|dismiss}`, **founder only**. 404 when nothing is pending. Accept sets `startup.stage=validation`, publishes `startup.stage.changed` (no listener yet) and returns `roadmap_offer`. It is 409 `STAGE_ALREADY_CHANGED` if the stage moved elsewhere since the question was raised; the `GET` already hides such a question | Changing the stage changes what the roadmap offers |
| "Replan offered, not run" (accepted lead default, D-IDEA-6, lead 30 2026-12-07) | `roadmap_offer` lists the gallery templates for the new stage (today: `validation-sprint`), with `applied` flags. The FE applies one with the existing `POST /roadmap/templates/{id}/apply`. `/roadmap/replan/*` was **not** used: it reschedules due dates and has nothing to do with stage | A template is the stage-shaped addition the founder can choose. Regenerating the roadmap would discard their work |
| Who sees the question | Every reader of the brief sees `stage_suggestion`, with `can_answer` true only for a founder | A team member can tell the founder; mentors etc. already read the brief (D-IDEA-2) |
| Notification | `AUDIENCE["idea_brief.all_clear"] = CORE_ROLES`; a registry row "Your idea brief is clear. Ready to test it?" with `minus_actor=False`. The type has **no email category**, so `email_route` skips it: in-app only. `module_for` maps `idea_brief`→`business` | L7 |
| Mission nudge | `idea_brief.nudge.mission_nudge`: pure reads, no model call. `get_or_generate_today` adds one task (effort `small`, no roadmap link, `action={"type":"idea_coach","focus":<weakest>}`) in the slot after carried-forward tasks. It counts toward `mission_size`. The weakest area is the first `missing` in brief order, else the first `rough`. A snoozed nudge carries forward with its `action` and stops a duplicate. The existing `ai.mission.reason` job may rewrite its reason like any task's | Design §3.5 "Today's Mission (later)" |
| **Nudge scope (accepted lead default, D-IDEA-1, lead 30 2026-12-07)** | Only when the brief **exists** (it is created the first time anyone opens the Idea Brief or the coach) **and** the stage is idea, validation or unset | Nudging every workspace with no brief would change every existing tester's daily mission at once, and broke 14 existing mission tests that assume roadmap-only missions. A no-brief workspace already gets the dashboard card. Past validation, "clarify your idea" every day is noise |
| Projection | The upcoming-days projection (`mission/planning.py`) does not include the nudge | It depends on the brief on the day itself |
| Push carries the brief version (review M2) | Both pushes take a required `version` (the brief's, as the founder saw it). A mismatch is 409 `BRIEF_VERSION_CONFLICT` and nothing is written | The real push recomputed from the live brief, so text the founder never saw in the dry run could land |
| Dry run writes nothing (review L6) | A dry run uses `find_brief` (no lock, no seed; 404 without a brief) and a plain canvas read (a never-opened canvas is read as empty and returned as `canvas: null`) | The dry run used to lock, seed the brief and create an empty canvas, which the endpoint then committed |
| Canvas writers lock the row (review M1) | New `business.service.lock_canvas_for_write` (get-or-create, then `FOR UPDATE` + `populate_existing`), used by the Business Builder PUT, restore and the push. `save_canvas` now runs in a savepoint and turns an `IntegrityError` on `uq_business_canvas_version` into 409 `CANVAS_VERSION_CONFLICT` | A PUT racing a push hit the unique constraint and returned 500. The AI-suggestion path still uses `get_or_create_canvas` but is covered by the 409 safety net |
| Stage change audited and locked (review M3, L4) | Accept writes `workspace.updated` (entity `startup`, actor = the founder, `details={field: stage, from, to, source: idea_brief}`), like the Settings route. `resolve` locks the brief, then the startup row (`FOR UPDATE` + `populate_existing`) before checking the stage | A stage change had no audit trail; a concurrent Settings change could be undone |
| Stale accept closes the question (review L5) | When the stage moved elsewhere, accept marks the question `dismissed`, raises `StageAlreadyChanged` (409); the endpoint commits, then re-raises. No audit row, no stage change | The docstring promised it, but the raise rolled it back |
| Migration | `0114` revises `0112`. CHAIN NOTE: 0113 is being taken by Victoria's #254, and whichever merges second re-chains | Lead instruction |

## What's involved

| Area | Files |
|---|---|
| Migration | `alembic/versions/0114_idea_brief_push_stage.py`. It adds `idea_briefs.stage_suggestion` (varchar 12, check constraint `ck_idea_briefs_stage_suggestion`), `idea_briefs.stage_suggestion_resolved_at` and `mission_tasks.action` (JSONB) |
| Models | `app/db/models/idea_brief.py`, `app/db/models/mission.py` |
| Services | New: `app/services/idea_brief/push.py`, `stage.py`, `nudge.py`. Changed: `service.py` (`is_all_clear`, `_mark_first_all_clear` in `_commit_write`), `app/services/business/service.py` (`VERSION_SOURCES`, `lock_canvas_for_write`, `save_canvas` 409 safety net), `app/api/v1/endpoints/business.py` (PUT + restore take the canvas lock), `app/services/mission/service.py` (`_add_coach_nudge`, carries `action`, `serialize_task.action`) |
| Notifications | `app/services/notifications/audience.py`, `registry.py`, `categories.py` (`module_for`) |
| API | `app/api/v1/endpoints/idea_brief.py`: `/push/canvas`, `/push/assumptions`, `/stage-suggestion/{op}`, and `first_all_clear_at` + `stage_suggestion` on every brief response. `app/schemas/idea_brief.py` (`PushCanvas`, `PushAssumptions`) |

## Verification

- **Unit/API** (scratch Postgres): `tests/api/test_idea_brief_push_stage.py`, 34 tests after the review fixes (stale-version 409, push without version 422, dry run writes nothing, canvas race 409 not 500, the row lock on PUT/restore/push, the audit row, the stale accept closing the question). They cover:
  - canvas dry run / write / snapshot source / 409 / case-insensitive de-dup / BMC mapping / empty 409 / bad type 422;
  - assumptions dry run / risks / partial `skipped` / 409 / four 422s;
  - the 7-role matrix;
  - the first all-clear: notification to founder + TM, not the mentor, no email job, asked once;
  - 5/6 rule; past-idea stage; accept / dismiss / 409 stage moved;
  - the nudge: weakest area, no brief, 4 clear, past validation, snoozed carry without a duplicate.
- **Migration:** `tests/test_idea_brief_push_stage_migration.py` checks one head, the round trip, and that the columns and constraint are gone and back. Run on a scratch DB.
- **Touched suites:** mission (generate / today / tasks / history / PRD / re-walk / reason worker), idea brief + coach, notification audience, business and validation PRD tests. All passed locally after one test edit (`test_dashboard_audience` READ_ROLES gains the new type).
- **Live:** `e2e/test_idea_brief_push_stage.py` (real uvicorn, scratch DB, stub model) writes to `e2e/_captures/idea_brief_c/`, the source of FE guide Part 3. **FAKED:** area grades are written to the DB, because the stub cannot grade `clear`. The all-clear rule ran live on a real PATCH.
- **Lint:** black, isort, ruff, mypy, bandit and pylint (9.84) are clean. The full suite, the e2e suite, coverage and scans are left to CI.

## Operate / roll back

- Deploy runs the migration. It adds nullable columns, so no backfill is needed. Nothing to configure.
- Existing workspaces whose brief is already clear get the question and the notification on their next brief write (`first_all_clear_at` is null for them).
- **Roll back:** revert the PR, then run `alembic downgrade 0112_idea_coach_allowance`. This drops the three columns, so pending questions and the nudge's `action` are lost. The tasks stay, and so do canvases and assumptions already pushed. Stages already moved stay moved.

## Follow-ups

- The three lead calls (nudge scope, candidate risk, roadmap offer as templates) were accepted by lead 30
  on 2026-12-07 as defaults under D-IDEA-1/5/6.
- Opus review (lead 30, 2026-12-07): no High; M1-M3 and L4-L6 fixed on this PR. Deferred: L7 re-chain
  `0114` if #254's `0113` lands first; L8 the assumption de-dup race (two concurrent pushes could add the
  same statement twice; cosmetic).
- Nothing listens to `startup.stage.changed` yet. Activity feed and analytics could.
- FE 2: push buttons with a dry-run confirm, the stage prompt, the nudge deep link (`action.focus` → coach `focus`).
