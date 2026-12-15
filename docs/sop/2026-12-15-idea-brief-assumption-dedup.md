# SOP: Idea Brief assumption de-duplication (L8)

**What shipped:** re-extraction and push no longer add near-duplicate assumptions. Branch `fix/idea-brief-assumption-dedup`. No migration, no response-shape change.

## Why

Opus L8 / Victoria on #264. The coach re-extracts candidate assumptions on every reply, and the model rewords them ("Customers will pay $20 a month" then "Customers will pay $20/month."). Matching was exact on lower-cased text, so each rewording became a new candidate (and a new Validation row once pushed). The concurrent-push race in the L8 note is already closed: `push_to_assumptions` holds the brief row lock, so a second push sees the first's committed rows.

## How

New `app/services/idea_brief/dedup.py::is_near_duplicate`: fold case, punctuation, plurals, filler words and "month/monthly"-type synonyms, then match on identical content words, Jaccard ≥ 0.75, or ≥ 90% of a shorter (≥ 4 word) statement contained in the other. **Never matches when numbers differ or when only one side has a negation**, so "will pay" vs "will not pay" and "$20" vs "$200" stay separate.

| Where | Change |
|---|---|
| `coach.merge_update` | new statement is skipped when it near-matches the brief's candidates, the recently deleted ones (a person's delete stays deleted), or one added earlier in the same batch |
| `push.push_to_assumptions` | a statement that near-matches an assumption already in Validation is `skipped` (all skipped: 409 `ASSUMPTIONS_ALREADY_ADDED`) |

Conservative on purpose: a wrongly dropped assumption costs more than a repeated one. Rejected: embedding/LLM similarity (cost, non-determinism); changing `Assumption` storage (no unique key to rely on).

## What's involved

`app/services/idea_brief/{dedup,coach,push}.py`; tests `tests/services/idea_brief/test_assumption_dedup.py` (matcher, merge), `tests/api/test_idea_brief_push_stage.py` (push skips a reworded existing row); FE guide `fe-integration-guide-idea-brief.md` (prose).

## Verification

159 tests green on a scratch DB across `tests/services/idea_brief`, `test_idea_brief.py`, `test_idea_coach.py`, `test_idea_brief_push_stage.py`; black, isort, ruff, mypy clean. Full suite on CI.

## Operate / roll back

Revert the PR. Nothing stored.

## Follow-ups

- Manual creation of an assumption in Validation (not via the brief) still has no de-dup; out of scope.
- Thresholds are heuristics; tune from real briefs if a false match is reported.
