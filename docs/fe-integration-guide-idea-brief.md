# FE integration guide: Idea Brief + Idea Coach (Idea Clarity, API slices A and B)

Part 1 (§1-8) is the brief (slice A). **Part 2 (§9-15) is the Idea Coach (slice B)**, captured from
`e2e/test_idea_coach.py`.

Every body below is copied from a live run of `e2e/test_idea_brief.py` against a real uvicorn server
on a scratch Postgres + Redis (captures in `e2e/_captures/idea_brief/`). IDs, timestamps and names come
from that run; all text is **placeholder** data. Long objects are trimmed with `…`; no field was retyped.

**Changed by slice B since Part 1 was captured** (Part 1's bodies are from the slice A run and are kept
as they were): every brief response (GET, PATCH, restore) now also carries `coach_conversation_id` and
`coach_allowance` (§10.2), a `suggestion` is `{text, level, suggested_at}` (§10.4), hints can come from
the coach (§5), and a restore marks restored areas `source: "restore"` and keeps their grades (§10.7).

Design and decisions: FE repo `docs/superpowers/specs/2026-12-02-idea-clarity-design.md` and
`docs/checklist/idea-clarity-plan.md` (D-IDEA-1..8 accepted 2026-12-03).

## 1. What this is, in the FE's terms

The **Idea Brief** is one shared page per workspace that says what the idea is, in six areas:
Problem, Customer, Solution, Alternatives, Why now, Riskiest assumption. Each area has a clarity
level: **Missing** (grey), **Rough** (amber) or **Clear** (green), with a one-line hint, and the
brief has a headline "Idea clarity: N of 6 clear". It is the first tab of Business Builder
("Idea Brief"), a dashboard card, and a non-blocking banner on the Validation Hub (FE 1).

- The brief is created the first time anyone opens it, **seeded from onboarding**: the one-liner
  and the onboarding notes become the Problem area. Nothing else is filled.
- Founders and team members edit it; **every other member reads it** (D-IDEA-2, same rule as the
  canvases).
- Every save is a version you can list, preview and restore.
- The AI Co-Founder chat now reads the brief: a reply's sources show **"Your idea brief"**.

**Levels (updated for slice B):** an area turns **Clear** only once the Idea Coach or "Re-check my
brief" grades it (Part 2). An area nobody has graded yet shows **Rough** with the hint
`"Not checked yet."` (or a floor hint, §5).

## 2. Endpoints

All under `/api/v1`, with `Authorization: Bearer <token>` and `X-Workspace-Id`. Envelope
`{data, meta}` on success, `{error: {code, message, field_errors}}` on failure.

| Method + path | Who | Success |
|---|---|---|
| `GET /idea-brief` | every member | 200, the brief (creates + seeds it on first call) |
| `PATCH /idea-brief` | founder, team member | 200, the brief |
| `GET /idea-brief/versions` | every member | 200, newest first |
| `GET /idea-brief/versions/{n}` | every member | 200, one version with its texts |
| `POST /idea-brief/versions/{n}/restore` | founder, team member | 200, the brief (a NEW version) |
| `GET /dashboard/summary` | every member | gains `idea_clarity` |
| `GET /validation/overview` | founder, team member (unchanged) | gains `idea_clarity` |

### 2.1 `GET /idea-brief` (first call: seeded)

`get_seeded.json`:

```json
{
  "data": {
    "id": "27317500-6113-4ad5-9b07-3c01d13a2283",
    "version": 1,
    "clarity": {
      "clear_count": 0,
      "total": 6,
      "rough_keys": [
        "problem"
      ],
      "missing_keys": [
        "customer",
        "solution",
        "alternatives",
        "why_now",
        "riskiest_assumption"
      ]
    },
    "areas": [
      {
        "key": "problem",
        "label": "Problem",
        "question": "What painful, frequent problem exists, and what happens today when someone hits it?",
        "text": "Placeholder: an app that helps market traders restock without wasted trips\n\nPlaceholder notes: suppliers rarely confirm stock, so traders travel and come back empty.",
        "level": "rough",
        "hint": "Not checked yet.",
        "source": "onboarding",
        "updated_by": null,
        "updated_at": "2026-12-03T20:29:10.724271+00:00",
        "edited_since_check": true,
        "suggestion": null
      },
      {
        "key": "customer",
        "label": "Customer",
        "question": "Who exactly has this problem, and who pays?",
        "text": "",
        "level": "missing",
        "hint": "Who exactly has this problem, and who pays?",
        "source": null,
        "updated_by": null,
        "updated_at": null,
        "edited_since_check": false,
        "suggestion": null
      },
      …solution, alternatives, why_now, riskiest_assumption: same shape, "level": "missing"…
    ],
    "assumptions": [],
    "updated_at": "2026-12-03T20:29:10.718654+00:00",
    "updated_by": null
  },
  "meta": null
}
```

Field notes:

| Field | Meaning |
|---|---|
| `areas` | Always all six, always in this order. Render them in array order; do not sort |
| `label`, `question` | Card title and the placeholder / helper text for an empty area |
| `level` | `missing` \| `rough` \| `clear`. The only thing that sets the badge colour |
| `hint` | One line to show under the badge. For a missing area it is the question; for a rough one it says what is missing. `null` only when `level` is `clear` and there is no coach hint |
| `source` | Who wrote the current text: `onboarding` \| `founder` \| `team_member` (`coach`, `restore` later). `null` for an empty area |
| `updated_by` | `{id, name}` or `null`. **Never an e-mail** (a member with no profile name is `"A team member"`) |
| `edited_since_check` | `true` when the text changed after the last clarity check (by the coach or a re-check). Show "Edited since last check" next to the Re-check button (§10.5) |
| `suggestion` | `null`, or `{text, level, suggested_at}` when the coach proposes new wording for an area a person wrote; the FE shows Accept / Dismiss (§10.4) |
| `version` | Send it back on every PATCH and restore |

### 2.2 `PATCH /idea-brief`

Send only the areas you change, each as `{"text": "..."}`, plus the current `version`. `assumptions`
is optional; when sent it **replaces** the whole list (at most 5, `risk` = `low` | `medium` |
`high`, default `medium`).

Request (from the journey):

```json
{
  "version": 1,
  "areas": {
    "customer": {"text": "Placeholder: fabric traders in a large city market who restock every week and pay suppliers in cash; the trader pays, not the supplier"},
    "alternatives": {"text": "Phone calls"}
  },
  "assumptions": [
    {"statement": "Placeholder: traders will pay a monthly fee", "risk": "high"},
    {"statement": "Placeholder: suppliers will update stock daily"}
  ]
}
```

Response 200 (`patch_founder.json`, trimmed to the changed parts):

```json
{
  "data": {
    "version": 2,
    "clarity": {
      "clear_count": 0,
      "total": 6,
      "rough_keys": ["problem", "customer", "alternatives"],
      "missing_keys": ["solution", "why_now", "riskiest_assumption"]
    },
    "areas": [
      …,
      {
        "key": "alternatives",
        "label": "Alternatives",
        "question": "What do they use today (competitors, workarounds, doing nothing), and why is yours better?",
        "text": "Phone calls",
        "level": "rough",
        "hint": "Say more: at least 12 words, with a concrete example.",
        "source": "founder",
        "updated_by": {
          "id": "3ca8e9c6-7ae8-4569-bf6d-986b24c7ece8",
          "name": "Placeholder Founder"
        },
        "updated_at": "2026-12-03T20:29:10.742128+00:00",
        "edited_since_check": true,
        "suggestion": null
      },
      …
    ],
    "assumptions": [
      {"risk": "high", "statement": "Placeholder: traders will pay a monthly fee"},
      {"risk": "medium", "statement": "Placeholder: suppliers will update stock daily"}
    ],
    "updated_by": {"id": "3ca8e9c6-7ae8-4569-bf6d-986b24c7ece8", "name": "Placeholder Founder"},
    …
  }
}
```

(The pretty-printed JSON above is re-indented for reading; key order inside `assumptions` items is
`risk, statement` exactly as captured.)

A team member's edit (`patch_team_member.json`) is the same shape with `"source": "team_member"`;
that member had no profile name, so `"updated_by": {"id": "47a5b9aa-…", "name": "A team member"}`.

Rules the FE must follow:

- **Sending text that equals what is stored changes nothing**: 200, same `version`, no new history
  row. Fine to send the whole form.
- **Whitespace-only text clears the area** (it goes back to `missing`).
- Text is trimmed; max **1000** characters per area (show a counter).
- A client cannot set `level`, `hint`, `source` or anything else: extra keys are a 422 (§3).

### 2.3 Versions

`GET /idea-brief/versions` (`versions_list.json`, newest first; trimmed to one entry shape):

```json
{
  "data": {
    "versions": [
      {
        "version": 3,
        "actor_kind": "team_member",
        "actor": {
          "id": "47a5b9aa-e232-4c45-bba3-16316d734377",
          "name": "A team member"
        },
        "created_at": "2026-12-03T20:29:10.804872+00:00",
        "clarity": {
          "clear_count": 0,
          "total": 6,
          "rough_keys": ["problem", "customer", "solution", "alternatives"],
          "missing_keys": ["why_now", "riskiest_assumption"]
        }
      },
      …version 2 (actor_kind "founder")…,
      {
        "version": 1,
        "actor_kind": "onboarding",
        "actor": null,
        "created_at": "2026-12-03T20:29:10.718654+00:00",
        "clarity": { … }
      }
    ]
  },
  "meta": null
}
```

`actor_kind`: `onboarding` (the seed, `actor: null`) | `founder` | `team_member` | `restore`
(`coach` and `recheck` since slice B). At most 50 versions are kept; the oldest drop off.

`GET /idea-brief/versions/1` (`version_1.json`) adds the texts and the assumptions:

```json
{
  "data": {
    "version": 1,
    "actor_kind": "onboarding",
    "actor": null,
    "created_at": "2026-12-03T20:29:10.718654+00:00",
    "clarity": { … },
    "areas": [
      {
        "key": "problem",
        "label": "Problem",
        "text": "Placeholder: an app that helps market traders restock without wasted trips\n\nPlaceholder notes: suppliers rarely confirm stock, so traders travel and come back empty."
      },
      {"key": "customer", "label": "Customer", "text": ""},
      …
    ],
    "assumptions": []
  },
  "meta": null
}
```

**Trap:** a version's areas carry only `key`, `label`, `text`; no per-area `level`. Use the
version's `clarity` object for its badges (`rough_keys` / `missing_keys`; anything else is clear).

`POST /idea-brief/versions/1/restore` with `{"version": 3}` (the brief's CURRENT version, not the
one being restored) returns the brief at `"version": 4` (`restore_v1.json`). Restore writes the old
content back as a **new** version (`actor_kind: "restore"` in the list); the restored areas keep the
`source` / `updated_by` they had in that snapshot (here `problem` is `source: "onboarding"` again and
the other areas are empty with `source: null`), and `assumptions` returns to that snapshot's list
(here `[]`). Tell the user it replaced the current text, and offer the previous version from the
list if they want it back.

### 2.4 `idea_clarity` on the dashboard and the Validation overview

Both carry the same object. It is a **pure read**: before anyone opens the brief, it reports what the
seed would be and `has_brief` is `false`; nothing is created.

Before (`dashboard_idea_clarity_before.json`, identical inside `validation_overview_before.json`):

```json
{
  "has_brief": false,
  "clear_count": 0,
  "total": 6,
  "rough_keys": [
    "problem"
  ],
  "missing_keys": [
    "customer",
    "solution",
    "alternatives",
    "why_now",
    "riskiest_assumption"
  ]
}
```

After, as read by an **investor** (every role gets it; `dashboard_idea_clarity_after_investor.json`):

```json
{
  "has_brief": true,
  "clear_count": 0,
  "total": 6,
  "rough_keys": [
    "problem",
    "customer"
  ],
  "missing_keys": [
    "solution",
    "alternatives",
    "why_now",
    "riskiest_assumption"
  ]
}
```

Where it sits:

- **Dashboard:** `data.idea_clarity`, a sibling of `calibration` (`GET /dashboard/summary`). If the
  section fails to load it is `null`, like the other sections.
- **Validation:** `data.idea_clarity` inside `GET /validation/overview` (`validation_overview_before.json`):

```json
{
  "data": {
    "assumptions": {"untested": 0, "testing": 0, "validated": 0, "invalidated": 0},
    "live_experiments": 0,
    "responses_collected": 0,
    "idea_clarity": { "has_brief": false, "clear_count": 0, "total": 6, "rough_keys": ["problem"], "missing_keys": [ … ] },
    "riskiest_untested": null
  },
  "meta": null
}
```

Map keys to labels with the `label` values from `GET /idea-brief` (or this fixed table: `problem`
Problem, `customer` Customer, `solution` Solution, `alternatives` Alternatives, `why_now` Why now,
`riskiest_assumption` Riskiest assumption).

### 2.5 The chat now cites the brief

A Strategist reply after the brief has text (`chat_reply_sources.json`, the reply message's `sources`):

```json
[
  {"key": "profile", "label": "Your startup profile"},
  {"key": "brief", "label": "Your idea brief"},
  {"key": "roadmap", "label": "Your roadmap"},
  {"key": "mission", "label": "Today's mission"}
]
```

All four agents read it. Link the "Your idea brief" source chip to the Idea Brief tab. A workspace
whose brief has never been opened, or is empty, gets no `brief` source (the profile still carries
the one-liner then). FAKED in this capture: the model (stub); it proves the source, not the answer.

## 3. Errors

| When | Status | Body (captured) |
|---|---|---|
| Stale `version` on PATCH or restore | 409 | `patch_stale_409.json` below |
| Unknown area key | 422 | `patch_unknown_area_422.json` |
| Any extra field (e.g. `level`) | 422 | `patch_level_field_422.json` |
| Area text over 1000 chars | 422 | `patch_too_long_422.json` |
| Read-only role writes (PATCH or restore) | 403 | `patch_mentor_403.json` |
| Version number that does not exist | 404 | `version_missing_404.json` |

```json
{"error": {"code": "BRIEF_VERSION_CONFLICT", "message": "Your idea brief was changed elsewhere. Reload and reapply your edits.", "field_errors": []}}
```

```json
{"error": {"code": "VALIDATION_ERROR", "message": "'pricing' is not an area of the idea brief.", "field_errors": [{"field": "areas.pricing", "message": "'pricing' is not an area of the idea brief."}]}}
```

```json
{"error": {"code": "VALIDATION_ERROR", "message": "Please check the highlighted fields.", "field_errors": [{"field": "areas.solution.level", "message": "Extra inputs are not permitted"}]}}
```

```json
{"error": {"code": "VALIDATION_ERROR", "message": "Keep it under 1000 characters.", "field_errors": [{"field": "areas.solution.text", "message": "Keep it under 1000 characters."}]}}
```

```json
{"error": {"code": "FORBIDDEN", "message": "You don't have permission to do that.", "field_errors": []}}
```

```json
{"error": {"code": "NOT_FOUND", "message": "Not found.", "field_errors": []}}
```

Assumption errors (unit-tested, not captured live): more than 5 → 422 field `assumptions`; empty
statement → 422 field `assumptions.{i}.statement`; a statement over 200 chars → 422 same field;
an unknown risk → 422 from request validation (field `assumptions.{i}.risk`).

## 4. Roles

| Role | Read brief + versions | Edit / restore | Dashboard `idea_clarity` | Validation `idea_clarity` |
|---|---|---|---|---|
| founder, team member | ✅ | ✅ | ✅ | ✅ |
| mentor, accountant, legal advisor, business consultant, investor | ✅ | 403 | ✅ | — (Validation is F + TM only) |

Read-only roles: hide the edit controls and the Restore button; show the brief read-only.

## 5. The clarity rules the FE should explain (floors)

Code caps every level; nothing can be clearer than these allow:

| Rule | Hint returned |
|---|---|
| Empty text | the area's `question` (level `missing`) |
| Fewer than 12 words | `"Say more: at least 12 words, with a concrete example."` |
| Alternatives naming fewer than two things | `"Name at least two alternatives, including the workaround people use now."` |
| Riskiest assumption that says nothing about a test | `"Say how you would test it cheaply (interviews, a landing page, a pilot)."` |
| Passes the floor, not yet graded by the coach or a re-check | `"Not checked yet."` (level `rough`) |
| Graded (slice B), and the floor is not what holds the level down | the coach's / re-check's own "what's missing" line (e.g. `"How many traders, and where would you find them this week?"`, captured in §10.3) |
| Graded as clear | `null` |

When a floor and a grade disagree, the floor wins: a grade can never make an area clearer than its
floor, and the floor's reason is the hint whenever the floor is what caps the level.

Only the first two and the last were captured live; the alternatives and riskiest-assumption
hints are unit-tested (`tests/api/test_idea_brief.py::test_floors_cap_the_assessed_level`) and
come from `app/services/idea_brief/areas.py`.

## 6. UX consequences the FE must surface

- **Concurrent edits:** two people editing the brief → the second save gets 409
  `BRIEF_VERSION_CONFLICT`. Keep the user's typed text, reload the brief, and let them reapply. Never
  silently drop their text.
- **Restore replaces text:** confirm before restoring ("This replaces the current brief with version N.
  You can restore the current one from the history afterwards.").
- **Opening the brief creates it:** the first `GET` makes version 1 from onboarding. The dashboard
  card and Validation banner do not; they read `has_brief: false`. Show "Start your idea brief" when
  `has_brief` is false.
- **Ungraded is not wrong:** until the coach or a re-check grades an area it is amber with
  "Not checked yet." Do not tell users they have done something wrong.
- **Validation banner (L6):** show it while `clear_count < 4` or `riskiest_assumption` is not clear;
  dismissable per user for 7 days (client-side); never block Validation.

## 7. Field-nesting traps

- `level` lives on each area in `GET /idea-brief`, but **not** on a version's areas; versions carry a
  `clarity` object instead (§2.3).
- `updated_at` / `updated_by` exist both on the brief (latest write by anyone) and on each area
  (who last wrote that area). The seeded Problem has an area `updated_at` but `updated_by: null`.
- `assumptions` items are `{statement, risk}`; key order in the JSON is not meaningful.
- `idea_clarity` is under `data` on both the dashboard and Validation, never nested in `kpis`.
- `suggestion` is present and `null`, never absent, so a later non-null value needs no schema change.

## 8. Verification table

| Behaviour | Verified live | Where |
|---|---|---|
| First GET seeds Problem from one-liner + notes, version 1, history `onboarding` | ✅ | `get_seeded.json`, `versions_list.json` |
| PATCH areas + assumptions, version bump, author names | ✅ | `patch_founder.json`, `patch_team_member.json` |
| 409 stale version | ✅ | `patch_stale_409.json` |
| 422 unknown area / extra field / too long | ✅ | the three `patch_*_422.json` |
| 422 assumption errors | ⬜ unit only | `tests/api/test_idea_brief.py::test_bad_patches_are_422` |
| Versions list, one version, missing version 404, restore as a new version | ✅ | `versions_list.json`, `version_1.json`, `version_missing_404.json`, `restore_v1.json` |
| Five read-only roles read 200, write and restore 403, no e-mail in the body | ✅ (all five asserted; mentor captured) | `get_mentor.json`, `patch_mentor_403.json` |
| Dashboard + Validation `idea_clarity`, pure read before the brief exists | ✅ | `dashboard_idea_clarity_*.json`, `validation_overview_before.json` |
| Chat reply cites "Your idea brief" | ✅ (stub model) | `chat_reply_sources.json` |
| No-op PATCH keeps the version | ⬜ unit only | `test_patch_with_no_change_is_a_noop` |
| Version cap 50 | ⬜ unit only (cap lowered to 3 in the test) | `test_versions_are_capped` |
| `clear` level and `clear_count > 0` | ⬜ unit only (the stub model never grades clear) | `test_an_assessed_clear_area_counts_as_clear`, `tests/api/test_idea_coach.py::test_coach_turn_writes_the_brief_live_and_hides_the_block` |
| Profile drops the one-liner once the brief has text (no duplicate in the prompt) | ⬜ unit only | `tests/services/ai_cofounder/test_brief_context.py` |

---

# Part 2: Idea Coach (API slice B)

Every body below is copied from a live run of `e2e/test_idea_coach.py` (real uvicorn, scratch Postgres +
Redis; captures in `e2e/_captures/idea_coach/`). All text is **placeholder**. Long objects are trimmed
with `…`; no field was retyped.

**FAKED in this run:** the model. `LLM_PROVIDER=stub` returns one fixed coach turn (the reply text and
its `<brief>` block, marked `[stub-llm]`) costing a fixed 1,500 tokens, and the re-check's grades are
the stub's first enum value (`missing`, hint `"[stub-llm] missing"`). So the captures prove the **shapes,
rules and money**, not coaching quality. A real-model dogfood is planned before FE 2 ships.

## 9. What the coach is, in the FE's terms

The **Idea Coach** is a chat that asks one question at a time across the six areas and **fills the
Idea Brief as you talk**. FE 2 shows it as a split view: the chat on the left, the live brief on the
right (at 375 px a "Chat / Brief" toggle).

- It is an AI chat like the AI Co-Founder's, on the same endpoints (`/ai/conversations/...`): post a
  message (202), poll the conversation, Cancel, Regenerate all work unchanged. Only **starting** it is
  new: `POST /idea-brief/coach`.
- Each member has **their own** coach conversation (private, like every AI chat); the **brief** it
  writes is shared by the workspace.
- It opens with a fixed first question (no AI call, no wait).
- After each reply the brief may have changed: **re-fetch `GET /idea-brief`** when a coach reply
  turns `ready`.
- The coach **never overwrites a person's words**. If a founder or team member wrote an area, the
  coach's wording arrives as a **suggestion** on that area with Accept / Dismiss.
- **Area chips** ("Talk about: Customer") send the next message with `focus`, and the coach switches
  to that area.
- **"Re-check my brief"** grades all written areas in one AI call, without chatting.
- The first **60,000 coach tokens per workspace are free** of plan credits (about one full session
  plus re-checks). They still count toward today's AI limit.
- Who: founder and team member only. Mentor, accountant, legal advisor, business consultant and
  investor read the brief but get 403 on everything in this part.

## 10. Endpoints

| Method + path | Who | Success | Errors |
|---|---|---|---|
| `POST /idea-brief/coach` | F, TM | **201** created (with opener) / **200** resumed, AI chat conversation shape | 403 |
| `POST /ai/conversations/{id}/messages` | creator (F, TM) | 202, unchanged; new optional `focus` | 422 `focus`, 409 `REPLY_IN_PROGRESS`, 404 |
| `POST /idea-brief/areas/{key}/suggestion/accept` | F, TM | 200, the brief | 404 nothing pending / unknown area, 403 |
| `POST /idea-brief/areas/{key}/suggestion/dismiss` | F, TM | 200, the brief | 404, 403 |
| `POST /idea-brief/recheck` | F, TM | 202 `{job_id, status}` | 409 `RECHECK_IN_PROGRESS`, 429 `AI_BUDGET_EXHAUSTED`, 403 |
| `GET /idea-brief` (slice A) | every member | now also `coach_conversation_id`, `coach_allowance` | |

### 10.1 `POST /idea-brief/coach`: start (201) or resume (200)

The same call does both: it returns the caller's active coach conversation (200), or creates one with
the opener (201). An **archived** coach conversation is not resumed; the next call creates a new one.
Captured `coach_start_201.json`:

```json
{
  "data": {
    "id": "6164fe91-1df0-4a0e-bf46-c734e2a5584e",
    "title": "Idea Coach",
    "topic": "idea",
    "pinned_agent_key": "idea_coach",
    "archived_at": null,
    "created_at": "2026-12-04T09:42:29.998593+00:00",
    "updated_at": "2026-12-04T09:42:29.998593+00:00",
    "messages": [
      {
        "id": "5198bc96-5383-411d-a409-e44e17246fdb",
        "role": "assistant",
        "status": "ready",
        "content": "Let's get your idea clear. I'll ask one thing at a time and keep your idea brief up to date as we go. First, the problem. You wrote: \"Placeholder: an app that helps market traders restock without wasted trips\". Who hits this problem, and what happens today when they do?",
        "removed_by_moderation": false,
        "agent": {
          "key": "idea_coach",
          "name": "Idea Coach"
        },
        "reasoning_summary": null,
        "disclaimer": null,
        "sources": null,
        "actions": [],
        "feedback": null,
        "created_at": "2026-12-04T09:42:29.998593+00:00"
      }
    ]
  },
  "meta": null
}
```

The second call returned **200** with the same `id` (`coach_resume_200.json`). The opener quotes the
Problem area (up to 280 chars); with an empty Problem it asks *"What painful problem are you solving,
who hits it, and what happens today?"* instead (unit-tested, `test_opener_without_a_problem_asks_for_it`).

Note: the opener is an assistant message with **no user message before it** (it is the only
conversation type that starts with the AI).

### 10.2 `GET /idea-brief` gains two fields

From `get_brief_with_coach.json` (areas trimmed):

```json
{
  "data": {
    "id": "392fc883-ff82-4600-bdc9-a00cf7ce573a",
    "version": 1,
    "clarity": {
      "clear_count": 0,
      "total": 6,
      "rough_keys": [
        "problem"
      ],
      "missing_keys": [
        "customer",
        "solution",
        "alternatives",
        "why_now",
        "riskiest_assumption"
      ]
    },
    "areas": "…",
    "assumptions": [],
    "updated_at": "2026-12-04T09:42:29.998593+00:00",
    "updated_by": null,
    "coach_conversation_id": "6164fe91-1df0-4a0e-bf46-c734e2a5584e",
    "coach_allowance": {
      "free_tokens": 60000,
      "used": 0,
      "left": 60000
    }
  },
  "meta": null
}
```

| Field | Meaning |
|---|---|
| `coach_conversation_id` | The **caller's** active coach conversation, or `null`. Always `null` for read-only roles. Use it for "Continue with the coach" vs "Start with the coach" |
| `coach_allowance` | Workspace-wide: `free_tokens` (60,000), `used`, `left`. Shown for every role. Optional copy: "Your first coaching session is free" while `left > 0` |

These two are also on the responses of PATCH, restore and suggestion accept/dismiss (the same brief
shape everywhere).

### 10.3 A coach turn, with a `focus` chip

```http
POST /api/v1/ai/conversations/{conversation_id}/messages
{"content": "Placeholder answer: traders in one market", "focus": "customer"}
```

`focus` is optional; one of `problem`, `customer`, `solution`, `alternatives`, `why_now`,
`riskiest_assumption`. Response 202 (`coach_message_202.json`), exactly the AI chat shape:

```json
{
  "data": {
    "id": "91a8cf69-764e-4f87-a5ac-b308adb16bde",
    "role": "assistant",
    "status": "generating",
    "content": "",
    "removed_by_moderation": false,
    "agent": null,
    "reasoning_summary": null,
    "disclaimer": null,
    "sources": null,
    "actions": [],
    "feedback": null,
    "created_at": "2026-12-04T09:42:30.054533+00:00"
  },
  "meta": null
}
```

Poll `GET /ai/conversations/{id}` until that message is `ready`. The reply (`coach_thread_after_turn.json`,
last message). The `<brief>` block the model wrote is **already removed** from `content`:

```json
{
  "id": "91a8cf69-764e-4f87-a5ac-b308adb16bde",
  "role": "assistant",
  "status": "ready",
  "content": "So far: market traders lose stock money to late supplier deliveries. [stub-llm] Who exactly has this problem, and who would pay to fix it?",
  "removed_by_moderation": false,
  "agent": {
    "key": "idea_coach",
    "name": "Idea Coach"
  },
  "reasoning_summary": "Answered by the Idea Coach because you are working on your idea brief. I used: Your startup profile, Your idea brief.",
  "disclaimer": null,
  "sources": [
    {
      "key": "profile",
      "label": "Your startup profile"
    },
    {
      "key": "brief",
      "label": "Your idea brief"
    }
  ],
  "actions": [],
  "feedback": null,
  "created_at": "2026-12-04T09:42:30.054533+00:00"
}
```

Then re-fetch the brief. The coach wrote **Customer** live (`source: "coach"`, `updated_by: null`)
and added a candidate assumption (`brief_after_coach_turn.json`, Customer area and the new fields):

```json
{
  "data": {
    "version": 2,
    "clarity": {
      "clear_count": 0,
      "total": 6,
      "rough_keys": [
        "problem",
        "customer"
      ],
      "missing_keys": [
        "solution",
        "alternatives",
        "why_now",
        "riskiest_assumption"
      ]
    },
    "areas": [
      "…",
      {
        "key": "customer",
        "label": "Customer",
        "question": "Who exactly has this problem, and who pays?",
        "text": "[stub-llm] Market traders in one city market who restock weekly from a few suppliers; the trader pays.",
        "level": "rough",
        "hint": "How many traders, and where would you find them this week?",
        "source": "coach",
        "updated_by": null,
        "updated_at": "2026-12-04T09:42:30.114592+00:00",
        "edited_since_check": false,
        "suggestion": null
      },
      "…"
    ],
    "assumptions": [
      {
        "risk": "high",
        "statement": "[stub-llm] Traders will pay a monthly fee to avoid stockouts."
      }
    ],
    "coach_allowance": {
      "free_tokens": 60000,
      "used": 1500,
      "left": 58500
    }
  }
}
```

- `hint` on a coach-written area is now the coach's own "what's missing" line (shown with its level),
  unless a code floor holds the level down, in which case the floor's reason wins (§5, updated below).
- `edited_since_check: false`: the coach graded the text it wrote.
- The coach wrote a new **version** (`actor_kind: "coach"`, `actor: null` in the history list). Restore
  undoes a coach write like any other.

### 10.4 Suggestions: the coach never overwrites a person

The founder edited Customer, then answered the coach again. The coach's new wording became a
suggestion, and the founder's text stayed (`brief_with_suggestion.json`, Customer area):

```json
{
  "key": "customer",
  "label": "Customer",
  "question": "Who exactly has this problem, and who pays?",
  "text": "Placeholder: fabric traders in one city market, written by the founder",
  "level": "rough",
  "hint": "Say more: at least 12 words, with a concrete example.",
  "source": "founder",
  "updated_by": {
    "id": "8db79727-f2db-4f8b-89d8-229a16823923",
    "name": "Placeholder Founder"
  },
  "updated_at": "2026-12-04T09:42:30.216019+00:00",
  "edited_since_check": true,
  "suggestion": {
    "text": "[stub-llm] Market traders in one city market who restock weekly from a few suppliers; the trader pays.",
    "level": "rough",
    "suggested_at": "2026-12-04T09:42:30.274424+00:00"
  }
}
```

`suggestion` is `{text, level, suggested_at}`. `level` is the level the area **would** have with that
text. The same happens when the area changed while the coach was answering (the coach never grades or
rewrites text it did not see).

**Accept** (`POST /idea-brief/areas/customer/suggestion/accept`, `suggestion_accept.json`, Customer area):
the coach's text replaces the person's, `suggestion` is cleared, `updated_by` is the person who
accepted, and the version goes up. After an accept, `source` is `"coach"`, so the coach may keep
refining that area live.

```json
{
  "data": {
    "version": 5,
    "areas": [
      "…",
      {
        "key": "customer",
        "label": "Customer",
        "question": "Who exactly has this problem, and who pays?",
        "text": "[stub-llm] Market traders in one city market who restock weekly from a few suppliers; the trader pays.",
        "level": "rough",
        "hint": "How many traders, and where would you find them this week?",
        "source": "coach",
        "updated_by": {
          "id": "8db79727-f2db-4f8b-89d8-229a16823923",
          "name": "Placeholder Founder"
        },
        "updated_at": "2026-12-04T09:42:30.310718+00:00",
        "edited_since_check": false,
        "suggestion": null
      },
      "…"
    ],
    "…": "…"
  }
}
```

**Dismiss** (`…/suggestion/dismiss`, `suggestion_dismiss.json`): the person's text stays and the
suggestion is cleared (also a new version):

```json
{
  "data": {
    "version": 8,
    "areas": [
      "…",
      {
        "key": "customer",
        "label": "Customer",
        "question": "Who exactly has this problem, and who pays?",
        "text": "Placeholder: fabric traders in one city market, written by the founder",
        "level": "rough",
        "hint": "Say more: at least 12 words, with a concrete example.",
        "source": "founder",
        "updated_by": {
          "id": "8db79727-f2db-4f8b-89d8-229a16823923",
          "name": "Placeholder Founder"
        },
        "updated_at": "2026-12-04T09:42:30.351454+00:00",
        "edited_since_check": true,
        "suggestion": null
      },
      "…"
    ],
    "…": "…"
  }
}
```

Nothing pending (or an unknown area key) → 404 (`suggestion_none_404.json`):

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Not found.",
    "field_errors": []
  }
}
```

### 10.5 "Re-check my brief"

`POST /idea-brief/recheck` → 202 (`recheck_202.json`):

```json
{
  "data": {
    "job_id": "92a3d380-6fdf-4aed-b74e-3c3312fe0095",
    "status": "queued"
  },
  "meta": null
}
```

A second click while it is queued or running → 409 (`recheck_in_progress_409.json`):

```json
{
  "error": {
    "code": "RECHECK_IN_PROGRESS",
    "message": "Your idea brief is already being checked.",
    "field_errors": []
  }
}
```

Poll `GET /jobs/{job_id}` (every 2 s is fine; it is one AI call). Done (`recheck_job_done.json`):

```json
{
  "data": {
    "id": "92a3d380-6fdf-4aed-b74e-3c3312fe0095",
    "type": "idea.brief.assess",
    "status": "succeeded",
    "result": {
      "status": "ready",
      "checked": [
        "problem",
        "customer"
      ],
      "version": 10
    },
    "error": null
  },
  "meta": null
}
```

`result.status` is one of `ready` (with `checked`: the areas graded, and the new `version`),
`nothing_to_check` (every area is empty; no AI call), `over_budget` (the daily AI limit ran out
before the call; nothing changed) or `gone`. Then **re-fetch the brief**. In this run the stub graded
everything `missing` (`brief_after_recheck.json`, first two areas):

```json
[
  {
    "key": "problem",
    "level": "missing",
    "hint": "[stub-llm] missing",
    "edited_since_check": false
  },
  {
    "key": "customer",
    "level": "missing",
    "hint": "[stub-llm] missing",
    "edited_since_check": false
  }
]
```

That `"[stub-llm] missing"` hint is the stub's; a real model returns a short line such as "Name who pays".
When today's AI limit is already spent, the button gets **429 `AI_BUDGET_EXHAUSTED`** immediately
(unit-tested, `test_recheck_is_refused_when_the_budget_is_spent`; not captured live).

### 10.6 The free coach allowance (D-IDEA-7)

After one coach turn (1,500 stub tokens) the plan credit meter shows **0 used**
(`GET /billing/usage` → `ai_credits`, `billing_usage_ai_credits_after_coach.json`):

```json
{
  "used": 0,
  "limit": 500,
  "percent": 0,
  "from_packs": 0,
  "tokens_per_credit": 50
}
```

…while the **daily AI limit did count them** (`GET /ai/status`, `ai_status_budget_after_coach.json`):

```json
{
  "tokens_used_today": 1500,
  "daily_budget": 100000,
  "over_budget": false,
  "resets_at": "2026-12-05T00:00:00+00:00",
  "recent_enrichment_failures": []
}
```

Once `coach_allowance.left` reaches 0, coach turns bill credits like any other AI use (unit-tested:
`test_allowance_stops_at_60k_and_then_bills_normally`). Re-check tokens count toward the allowance
too. Other agents never get it.

### 10.7 Restore after the coach has written (changed in slice B)

Restoring a version now **keeps each area's grade** (it is stored in the snapshot with the text it
graded; floors still cap it), marks every area whose text changed as `source: "restore"` with
`updated_by` = the person who restored (so the coach will only *suggest* over it from then on), and
drops every pending suggestion. `edited_since_check` turns `true` on those areas. Captured
`restore_after_coach.json` (restoring version 2, the first coach write; Customer area):

```json
{
  "data": {
    "version": 9,
    "areas": [
      "…",
      {
        "key": "customer",
        "label": "Customer",
        "question": "Who exactly has this problem, and who pays?",
        "text": "[stub-llm] Market traders in one city market who restock weekly from a few suppliers; the trader pays.",
        "level": "rough",
        "hint": "How many traders, and where would you find them this week?",
        "source": "restore",
        "updated_by": {
          "id": "8db79727-f2db-4f8b-89d8-229a16823923",
          "name": "Placeholder Founder"
        },
        "updated_at": "2026-12-04T09:42:30.470989+00:00",
        "edited_since_check": true,
        "suggestion": null
      },
      "…"
    ],
    "…": "…"
  }
}
```

### 10.8 History and the bench

Coach conversations have `topic: "idea"`, so `GET /ai/conversations?topic=idea` lists them
(`history_topic_idea.json`, trimmed):

```json
{
  "data": [
    {
      "id": "6164fe91-1df0-4a0e-bf46-c734e2a5584e",
      "title": "Idea Coach",
      "topic": "idea",
      "pinned_agent_key": "idea_coach",
      "archived_at": null
    }
  ],
  "meta": null
}
```

`idea` is now a valid `topic` filter (add an "Idea" chip to AI History). The Idea Coach is **not** in
`GET /ai/agents`, so the bench does not show it; open it from the brief.

## 11. Errors (slice B)

| When | Status | Body (captured) |
|---|---|---|
| `focus` not one of the six keys | 422 | `focus_unknown_422.json` (below) |
| `focus` on a non-coach conversation | 422 | `focus_not_coach_422.json` (below) |
| "Ask Idea Coach" via `POST /ai/conversations` with `agent_key: "idea_coach"` | 422 | `ask_idea_coach_422.json` (below) |
| A read-only role calls coach / recheck / suggestion | 403 | `coach_mentor_403.json` (below) |
| A team member opens the founder's coach conversation | 404 | `tm_reads_founder_coach_404.json` (the usual `NOT_FOUND`) |
| Nothing pending to accept or dismiss | 404 | §10.4 |
| Re-check already running | 409 | §10.5 |
| Re-check with today's AI limit spent | 429 `AI_BUDGET_EXHAUSTED` | unit only |

`focus_unknown_422.json`:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Please check the highlighted fields.",
    "field_errors": [
      {
        "field": "focus",
        "message": "Input should be 'problem', 'customer', 'solution', 'alternatives', 'why_now' or 'riskiest_assumption'"
      }
    ]
  }
}
```
`focus_not_coach_422.json`:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "focus is only for Idea Coach conversations.",
    "field_errors": [
      {
        "field": "focus",
        "message": "Only for Idea Coach conversations."
      }
    ]
  }
}
```
`ask_idea_coach_422.json`:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Open the Idea Coach from your idea brief to talk to it.",
    "field_errors": []
  }
}
```
`coach_mentor_403.json`:

```json
{
  "error": {
    "code": "FORBIDDEN",
    "message": "You don't have permission to do that.",
    "field_errors": []
  }
}
```

## 12. Roles (slice B)

| Role | Start / talk to the coach | Accept / dismiss suggestion | Re-check | `coach_conversation_id` |
|---|---|---|---|---|
| founder, team member | ✅ (own conversation) | ✅ | ✅ | their own, or `null` |
| mentor, accountant, legal advisor, business consultant, investor | 403 | 403 | 403 | always `null` |

A mentor's `GET /idea-brief` coach fields (`mentor_brief_coach_fields.json`):

```json
{
  "coach_conversation_id": null,
  "coach_allowance": {
    "free_tokens": 60000,
    "used": 4500,
    "left": 55500
  }
}
```

Read-only roles see the suggestions (`suggestion` is on the brief for everyone) but must not get
Accept / Dismiss buttons.

## 13. UX consequences the FE must surface (slice B)

- **The brief changes under the user's eyes.** A coach reply can rewrite an area the coach wrote
  earlier. Re-fetch on every `ready` reply, and highlight areas whose text changed (compare with the
  previous fetch). If the user is editing an area at that moment, keep their draft: their save will
  get 409 `BRIEF_VERSION_CONFLICT` (slice A), so reload and let them reapply.
- **Suggestions need a decision.** Show "Coach suggests…" with the suggested text and its level, and
  Accept / Dismiss. Accept **replaces** the person's words (confirm if the texts differ a lot); the old
  text stays in the version history.
- **Hints now come from the coach.** A non-clear area's hint is either a floor reason (§5) or the
  coach's own line. Show it as-is.
- **Re-check is one paid AI call.** Disable the button while the job runs (409 otherwise) and show
  "Checking your brief…"; on `over_budget` say "Today's AI limit is used up, try again tomorrow".
- **The allowance runs out.** When `coach_allowance.left` is 0, coaching costs plan credits like the
  rest of the AI; consider a one-line note in the coach panel. Do not block it.
- **Area chips steer, they don't skip.** After a chip the coach asks about that area; the reply may
  still mention others.

## 14. Field-nesting traps (slice B)

- The coach conversation is an AI chat: its messages are at `data.messages` (conversation endpoints),
  not on the brief. The brief only carries `coach_conversation_id`.
- `suggestion.level` is the level of the **suggested** text; the area's own `level` is for the current
  text. Don't swap them.
- A coach-written area has `source: "coach"` and `updated_by: null`; after an accept it has
  `source: "coach"` **and** `updated_by` set (the person who accepted).
- `coach_allowance` is workspace-wide (same numbers for every member); `coach_conversation_id` is
  per caller.
- `focus` is a field of the **message** body, not of the conversation; it is not echoed back.

## 15. Verification table (slice B)

| Behaviour | Verified live | Where |
|---|---|---|
| Start 201 with opener (no AI call), resume 200 same id | ✅ | `coach_start_201.json`, `coach_resume_200.json` |
| `coach_conversation_id` + `coach_allowance` on the brief | ✅ | `get_brief_with_coach.json` |
| Coach turn with `focus`: 202, reply ready, `<brief>` hidden, brief written live as a version | ✅ (stub model) | `coach_message_202.json`, `coach_thread_after_turn.json`, `brief_after_coach_turn.json` |
| Person's text → suggestion; accept; dismiss; 404 none pending | ✅ (stub model) | `brief_with_suggestion.json`, `suggestion_accept.json`, `suggestion_dismiss.json`, `suggestion_none_404.json` |
| Coach tokens free of credits, still in the daily limit | ✅ (stub cost) | `billing_usage_ai_credits_after_coach.json`, `ai_status_budget_after_coach.json` |
| Allowance stops at 60k, then bills | ⬜ unit only | `test_allowance_stops_at_60k_and_then_bills_normally` |
| Cancelled coach turn: billed, still free, brief untouched | ⬜ unit only | `test_a_cancelled_coach_turn_is_billed_and_still_free` |
| 422 `focus` (unknown, non-coach), 422 Ask Idea Coach | ✅ | the three `*_422.json` |
| Re-check 202, 409 while queued, job result, brief graded | ✅ (stub grades) | `recheck_202.json`, `recheck_in_progress_409.json`, `recheck_job_done.json`, `brief_after_recheck.json` |
| Re-check 429 over budget; area edited during re-check is skipped | ⬜ unit only | `test_recheck_is_refused_when_the_budget_is_spent`, `test_recheck_skips_an_area_edited_while_the_model_ran` |
| Mentor 403 on coach / recheck / suggestion, `coach_conversation_id: null` | ✅ (mentor; all five roles unit-tested) | `coach_mentor_403.json`, `mentor_brief_coach_fields.json`, `test_role_matrix` |
| Team member gets their own coach; 404 on the founder's | ✅ | `tm_reads_founder_coach_404.json` |
| Restore keeps grades, marks restored text `restore`, drops suggestions | ✅ | `restore_after_coach.json`, `test_restore_keeps_grades_…` |
| History `topic=idea`; coach not on the bench | ✅ | `history_topic_idea.json` |
| Router never picks the coach; injected block can't touch actions or a person's text | ⬜ unit only | `test_router_never_picks_the_coach_…`, `test_an_injected_brief_cannot_write_…` |
| 8-message history for the coach | ⬜ unit only | `test_history_is_capped_at_eight_messages_for_the_coach` |
| Coaching quality with a real model | ⬜ not verified | dogfood planned before FE 2 |

