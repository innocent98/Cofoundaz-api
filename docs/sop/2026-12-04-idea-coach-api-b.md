# SOP: Idea Coach, API slice B (Idea Clarity)

**What shipped:** the **Idea Coach**, a pinned-only 5th AI agent that asks one question at a time and
writes the Idea Brief as it goes (live, as versions; a person's text gets an Accept / Dismiss suggestion
instead); `POST /idea-brief/coach` with a canned opener; a `focus` chip on coach messages; an 8-message
coach history; "Re-check my brief" (`idea.brief.assess` job); suggestion accept/dismiss; and the
D-IDEA-7 free allowance (the first 60,000 coach tokens per workspace cost no plan credits but still
count toward the daily AI budget). Branch `feature/idea-coach-api-b`, migration
`0112_idea_coach_allowance`. FE guide: `docs/fe-integration-guide-idea-brief.md` Part 2 (§9-15).

## Why

User feedback (2026-12-02): the AI "just goes to the next thing", and an unclear founder gets no help
getting clear before Validation. The design (FE repo `docs/superpowers/specs/2026-12-02-idea-clarity-design.md`,
D-IDEA-1..8 accepted 2026-12-03) adds a coach that stays on the idea. Slice A built the brief; slice B
is the coach that fills it.

## How (key decisions)

| Decision | Choice | Why / alternative rejected |
|---|---|---|
| Shape | A 5th `Agent` (`idea_coach`, `agent.idea_coach@v1`, `pinned_only=True`, no actions) on the existing chat machinery | Spec L1. Reuses the metered job, Cancel, 409s, privacy, archive/delete. A routable agent was rejected (the router re-decides per message, the original complaint); its own flow was rejected (duplicates reviewed machinery) |
| Router exclusion | `ROUTABLE` (agents without `pinned_only`) is what the LLM router may name and what carry-over accepts; `POST /ai/conversations` with `agent_key=idea_coach` is 422; the bench hides it | A coach conversation is reachable only via `POST /idea-brief/coach` |
| Prompt | Coach persona stands alone (no `_COMMON`), plus code-built `extra`: the six areas with their "clear" bar (`AreaDef.clear_when`) and the `<brief>` block format; `focus` adds one line naming an allow-listed area | The chat agents' common text ("give a next step once clear") contradicts "never jump ahead" |
| `<brief>` parser | `coach.extract_brief`: like `<actions>`; last block wins, JSON object, allow-listed area keys and levels, text capped 600, hint 160, ≤5 assumptions of 200, unknown keys dropped, **never raises**, every block (also unclosed / stray `</brief>`) stripped from the shown reply | Runs after the paid call. **Opus review requested** |
| Apply rules (D-IDEA-4) | `merge_update` (pure) + `apply_coach_update` (one savepoint, never raises) in the orchestrator's final write, only when the reply was stored (`changed`): an empty / onboarding / coach-written area is written live (`source: coach`, grade set, a new version `actor_kind=coach`); an area a person wrote (`founder`, `team_member`, `restore`) **or whose text changed while the model ran** gets `suggested_text/level/hint` instead; a grade-only update lands only on unchanged text; assumptions are only ever added (deduped, cap 5) | Human text is never overwritten; the coach never grades text it did not see |
| Opener | `POST /idea-brief/coach`: under the brief row lock, return the caller's active coach conversation (200) or create one with `topic=idea`, title "Idea Coach" and a stored assistant message (201). No model call | Spec L2 (a narrow exception to "no empty conversations"); the lock makes "one active per member" race-safe |
| History | 8 messages for coach conversations (`COACH_HISTORY_TURNS`), 20 for the others | Spec L3: the brief carries the state |
| Re-check | `POST /idea-brief/recheck` → 202 + job; 409 `RECHECK_IN_PROGRESS` while one is queued/running (checked under the brief row lock); 429 `AI_BUDGET_EXHAUSTED` up front when today's budget is spent. The job: one `metered_complete_json` (`idea.brief.assess@v1`, areas clipped + escaped + fenced), then grades only areas whose text is unchanged since the call was built; a version `actor_kind=recheck` | D-IDEA-3 |
| Suggestions | `POST /idea-brief/areas/{key}/suggestion/{accept\|dismiss}` (write roles), 404 when none pending. Accept puts the coach text in with its grade, `source=coach` (the coach may refine it live afterwards), `updated_by` = the acceptor | Spec §6 |
| Hints (changes slice A's display rule) | `effective_level` now takes the stored hint: floor reason when the floor holds the level down (assessed ≥ ceiling); else the assessment's own line; `"Not checked yet."` only when never assessed | Before this the coach's hint could never show (found in the live capture) |
| Restore (closes slice A review L2) | Keep each area's grade (it is in the snapshot with the text it graded); restored changed text is `source=restore` + `updated_by` the restorer; drop all pending suggestions | A restore is a person's choice: the coach may only suggest over it |
| Free allowance (D-IDEA-7) | `idea_briefs.coach_free_tokens_used` + `llm_usage_daily.credit_exempt_tokens`. After each coach call (also a cancelled turn, a conversation deleted mid-call, and a re-check) `grant_allowance` locks the brief, frees `min(spent, 60k − used)` via `llm_budget.exempt_from_credits`, which locks today's usage row and clamps the exempt total to `tokens_used`. `billing/usage.py` bills `GREATEST(tokens_used − credit_exempt_tokens, 0)`. The daily budget still reads `tokens_used` | The abuse guard stays; billed credits can never go negative. **Opus review requested (billing meter)** |
| Opus review Lows (fixed) | L1: a person's edit clears that area's pending suggestion (no stale Accept over new text). L2: an odd `risk` (list/dict) falls back to `medium` instead of dropping the update. L3: the coach never re-adds an assumption seen in the last 10 versions but no longer in the brief (a person deleted it). L4: staff workspace `ai_credits_30d` uses `billing.usage.billable_tokens`, so free coach tokens don't show as spent | Lead review of #263 |
| Reason line | Coach replies say "because you are working on your idea brief" | "because you asked for this specialist" was wrong for the coach |

## What's involved

| Area | Files |
|---|---|
| Migration | `alembic/versions/0112_idea_coach_allowance.py` (two integer columns, default 0); chained on `0111_idea_briefs`; CHAIN NOTE for #254 (0110) |
| Models | `app/db/models/idea_brief.py` (`coach_free_tokens_used`), `app/db/models/llm_usage.py` (`credit_exempt_tokens`) |
| Billing meter | `app/platform/llm_budget.py` (`exempt_from_credits`; `metered_complete(usage=)`), `app/services/billing/usage.py` (`_billable`) |
| Coach | `app/services/idea_brief/coach.py` (parser, merge/apply, opener, start, suggestions, allowance), `recheck.py` (job), `areas.py` (`clear_when`, `effective_level` hint rule), `service.py` (`_blank` suggestion fields, restore rule, serializer) |
| Chat machinery | `app/services/ai_cofounder/agents.py` (`pinned_only`, `idea_coach`, `ROUTABLE`), `router.py`, `orchestrator.py` (`_CoachTurn`, history cap, `_coach_extra`, final write), `prompts.py` (`extra`, no `_COMMON` for pinned-only), `service.py` (`focus`, 422 for Ask Idea Coach), `bench.py`, `topics.py` (`idea`) |
| API | `app/api/v1/endpoints/idea_brief.py` (`/coach`, `/recheck`, `/areas/{key}/suggestion/{op}`, `coach_conversation_id` + `coach_allowance` on every brief response), `app/api/v1/endpoints/ai.py` + `app/schemas/ai_chat.py` (`focus`) |
| Worker | `app/worker/handlers/ai.py` registers `idea.brief.assess` (runner-managed transaction) |
| Stub model | `app/platform/llm.py`: for an `agent.idea_coach@v1` prompt the stub returns one fixed turn with a `<brief>` block and 1,500 tokens, so local runs and e2e exercise the parser and the allowance |

## Verification

- Unit/API (scratch Postgres): `tests/services/idea_brief/test_coach_block.py` (parser allow-list, caps,
  malformed and unclosed blocks, merge rules, hint rules), `tests/api/test_idea_coach.py` (start/resume,
  opener, router/Ask/bench exclusion, 7-role matrix, privacy + cross-workspace 404, live write, suggestion
  accept/dismiss, injected block can't touch actions or a person's text, failing brief write still stores
  the reply, 8-message history, `focus` 422s, allowance free / capped at 60k / not for other agents /
  cancelled turn, meter clamp, re-check flow + 409 + 429 + edited-during-call + nothing-to-check, restore
  rule), `tests/test_idea_coach_allowance_migration.py` (one head, round trip, columns gone and back).
  With the touched AI Co-Founder, Idea Brief, billing and worker tests: 300+ passed locally.
- Migration round trip on a scratch DB; `alembic heads` = one head.
- Live: `e2e/test_idea_coach.py` (real uvicorn, scratch DB, stub model) → `e2e/_captures/idea_coach/`,
  the FE guide's Part 2 source. Credits 0 after a 1,500-token coach turn while `/ai/status` counts 1,500.
- black, isort, ruff, mypy clean; bandit clean on the touched packages. Full suite, e2e suite, coverage
  and scans left to CI.
- **Not verified:** coaching quality with a real model (the stub writes a fixed turn). Plan a 3-founder
  dogfood on placeholder workspaces before FE 2.

## Operate / roll back

- Deploy runs the migration (adds two columns with default 0); nothing to configure. The allowance is a
  code constant (`COACH_FREE_TOKENS = 60_000`).
- Roll back: revert the PR and `alembic downgrade 0111_idea_briefs` (drops both columns; tokens already
  exempted count as billed credits again). Existing coach conversations stay; with the code reverted
  `idea_coach` is not in `AGENTS`, so a new message there is routed like any chat (the orchestrator only
  honours a pin it knows). Archive them if rolling back for good.

## Follow-ups

- **Opus review** (lead): `app/services/idea_brief/coach.py` (parser + apply rules + allowance),
  `app/platform/llm_budget.py` + `app/services/billing/usage.py` (meter), `orchestrator.py` final write.
- Regenerate does not resend `focus` (the job payload of the original turn is not stored on the message).
- A coach call that **fails** (billed on its own session by `_debit_independent`) is not made free.
- `idea_brief.updated` from the coach carries `changed` only for live writes, not for suggestions.
- Real-model dogfood (3 founders) before FE 2; the prompt is versioned for that.
- Slice C: push to canvas / assumptions, stage suggestion + `idea_brief.all_clear`, mission nudge.
