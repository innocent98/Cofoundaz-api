# FE integration guide: Idea Brief (Idea Clarity, API slice A)

Every body below is copied from a live run of `e2e/test_idea_brief.py` against a real uvicorn server
on a scratch Postgres + Redis (captures in `e2e/_captures/idea_brief/`). IDs, timestamps and names come
from that run; all text is **placeholder** data. Long objects are trimmed with `…`; no field was retyped.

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

**What slice A cannot do yet (honest, not a bug):** nothing can mark an area **Clear** in this slice.
Levels come from the Idea Coach and the "Re-check" button, which arrive in API slice B. Until then a
written area shows **Rough** with the hint `"Not checked yet."` (or a floor hint, §5), and
`clear_count` is always 0. Build the green state now; it will light up when slice B lands.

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
| `edited_since_check` | `true` when the text changed after the last clarity check (always true for written areas in slice A). Show it as "Edited since last check" once slice B adds the Re-check button |
| `suggestion` | Always `null` in slice A. Slice B: `{text, suggested_at}` when the coach proposes new wording for an area a person edited; the FE then shows Accept / Dismiss |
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
(`coach` in slice B). At most 50 versions are kept; the oldest drop off.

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
| Passes the floor, not yet checked (all of slice A) | `"Not checked yet."` (level `rough`) |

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
- **No green yet:** in slice A every written area is amber. Do not tell users they have done
  something wrong; the hint says "Not checked yet."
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
| `clear` level and `clear_count > 0` | ⬜ unit only (needs slice B to set an assessment) | `test_an_assessed_clear_area_counts_as_clear` |
| Profile drops the one-liner once the brief has text (no duplicate in the prompt) | ⬜ unit only | `tests/services/ai_cofounder/test_brief_context.py` |
