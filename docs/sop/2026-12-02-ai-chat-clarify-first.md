# AI Co-Founder chat: clarify first, stay on the thread (2026-12-02)

## What shipped

The four AI Co-Founder agents now think a founder's idea through with them on the same thread
before advising, and they see the founder's own description of the idea in full.
Branch `fix/ai-chat-clarify-first` (on `develop` `46da1b7d`); PR to `develop`, not merged.
No migration, no response-shape change, no FE change.

## Why

Two early users (2026-12-02) said the AI "doesn't sync with my thoughts, it just goes to the next
thing"; they wanted help clearing up their business idea first. Root causes in the code:

| Cause | Where (before) |
|---|---|
| Shared rule said "ask a clarifying question only when it is essential" | `app/services/ai_cofounder/agents.py` `_COMMON` |
| Strategist had to give "a clear recommendation and the first concrete step" every turn; Mentor "one small next action" every turn | `agents.py` personas |
| Every user-written string, including the idea one-liner, was cut to 160 chars | `app/services/ai_cofounder/context.py` `_CAP` |
| Onboarding notes (`StartupProfile.notes`, up to 2000 chars) never reached the chat | `context.py` `_profile` |

So the model knew the idea only as a stub and was told to move to an action every turn.

## How

- **Prompts (`agents.py`).** `_COMMON` now says: stay on the thread and don't change topic unless
  the founder does; when the idea or question is vague, play back what you understood in a
  sentence or two and ask one or two focused questions, then wait; give a concrete next step only
  once their thinking is clear or when they ask. The old rules stay: concise, never invent facts,
  say what data is missing. Personas: Strategist sharpens the idea first (customer, problem, why
  now, why them) and recommends "once the picture is clear"; Finance asks which period/figure
  before calculating; Legal asks for the facts it needs (country, parties); Mentor reflects and
  asks before offering a view. Disclaimers are unchanged (still appended by code).
- **Versions.** All four agents are `agent.<key>@v2`. The version is stored on every route row
  (`prompt_version`), so v1 and v2 replies can be told apart in the data.
- **Context (`context.py`).** `_profile` clips the one-liner at `_ONE_LINER_CAP = 1000` (the
  onboarding field's own max) and adds `Founder's notes on the idea (from onboarding): …` clipped
  at `_NOTES_CAP = 1500`. Every other string keeps the 160-char `_CAP`. The worst-case extra is
  ~2.5k chars in the system prompt, separate from the 24k-char history budget.
- **Safety.** The new text goes through the same `_clip` (angle brackets escaped) and stays inside
  the `<workspace_data>` fence declared as untrusted. The chat is founder + team member only
  (`_chat_access`), so notes are shown to the model only for those roles.

Rejected: a new "idea clarity" mode or agent (a separate session designs that coach); raising
`_CAP` for every string (would bloat context with task titles and deal names for no gain).

## What's involved

| File | Change |
|---|---|
| `app/services/ai_cofounder/agents.py` | `_COMMON` and four personas rewritten; versions `@v2` |
| `app/services/ai_cofounder/context.py` | `_ONE_LINER_CAP`, `_NOTES_CAP`; `_profile` adds notes |
| `tests/services/ai_cofounder/test_clarify_first.py` | 12 new tests (prompt rules, versions, caps, notes, fence) |

## Verification

- `black --check`, `isort --check-only`, `ruff check`, `mypy app`: clean (project venv, CI commands).
- `pytest tests/services/ai_cofounder/`: 58 passed, on throwaway Postgres + Redis containers.
- **Real model, prompt level (2026-12-02):** two 2-turn conversations (Strategist with a vague
  "help market traders" idea; Mentor with "I keep jumping between ideas") sent through the v2
  `build_agent_messages` and the app's real LLM client. In all four replies the model played back
  what the founder said, asked one focused question and stayed on the topic; no unprompted next
  step. Transcripts are in the PR body.
- **Not verified:** the full path (router, orchestrator, DB context, disclaimers) with a real model;
  the check used a synthetic profile context and called the agent prompt directly. Re-check on
  staging after merge with a real workspace.

## Operate / roll back

Deploy the API; no migration or env change. Roll back by reverting the commit; the `@v1` prompts
return and the version on new route rows shows it.

## Follow-ups

- Full-path check on staging with a real workspace, then decide if the Strategist needs more tuning.
- The bigger "Idea Clarity" coach is being designed in a separate session.
- The router can still switch specialist on a clear keyword mid-thread (e.g. "runway" → Finance);
  ambiguous follow-ups already stay with the last agent. Watch whether that feels like "jumping".
