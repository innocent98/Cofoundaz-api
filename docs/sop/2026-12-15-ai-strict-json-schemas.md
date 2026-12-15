# SOP: AI JSON schemas valid for OpenAI strict mode

**What shipped:** six JSON schemas that OpenAI strict mode rejects are fixed, a validator
(`assert_strict_schema`) now guards every schema the app sends, and two copy bugs are fixed.
Branch `fix/ai-strict-json-schemas`, PR to `develop`. No migration, no config, no API shape change.

## Why

`OpenAILLMClient.complete_json` (`app/platform/llm.py`) sends every schema as `response_format:
json_schema` with `strict: true`. Strict mode needs every object closed (`additionalProperties:
false`) and `required` listing ALL its properties; an optional field must be nullable instead. The
stub model ignores the schema, so CI never noticed. On stage (2026-12-15, real model) the Investor
Readiness mock Q&A scorecard never finished: the provider rejected the schema, the job retried
until it failed with `generation_failed`.

## How

| Schema | File | Change |
|---|---|---|
| `SCORE_SCHEMA` (Q&A scorecard) | `app/services/readiness/qa.py` | closed, all required |
| `REVIEW_SCHEMA` (Deck Review) | `app/services/readiness/deck.py` | closed, all required |
| `MATCH_SCHEMA`, `DRAFT_SCHEMA` (grants) | `app/services/funding/grants.py` | closed, all required |
| `EXTRACT_SCHEMA` (term sheet) | `app/services/funding/term_extract.py` | every term nullable (null = "not stated"); `quotes` was an open map, now an object naming each quotable field (nullable) |
| `WORDING_SCHEMA` (term sheet) | same | closed, all required |

All other schemas (readiness narrative, finance assumptions, calendar summary, canvas and record
builders, Idea Brief, AI Co-Founder routing, Sales, Marketing, Validation, Mission, Health, Journal,
Learning, Roadmap, Dashboard) were already valid; the scan found nothing beyond the six.

Helpers in `app/platform/llm.py`: `strict_object(properties, optional=())` builds a closed object
with all keys required (optional ones nullable), `nullable(node)`, `strict_schema_problems(schema)`
returns every violation with its path, `assert_strict_schema(schema, name)` raises. Both clients
call it before use, so a bad schema now fails loudly at once (and in every stub-backed test)
instead of retrying against the provider. `clean_extraction` already ignored `None` values, so the
nulls need no parser change; a test pins it. The extraction prompt now says "set to null" instead of
"leave out". The AI Co-Founder router's inline schema moved into `route_schema()` so it can be
collected.

Copy: Narrative Check said "14 months months of runway" (the formatter already adds "months", and
the metric label also began with "months"; `compare` in `narrative.py` now says "of runway" there).
The mock Q&A context shows money signals with their currency ("₦514,816") via `_signal_figure` in
`qa.py`.

## Verification

`tests/platform/test_llm_strict_schemas.py`: validator unit tests; one test imports every module
under `app`, collects every module-level `*_SCHEMA` constant and every `*_schema` builder (builders
that need arguments are called with every enum member or representative input), and fails naming
the schema and path; a source scan fails if any `schema=` call site is not covered. Also updated
tests for term-sheet nulls, runway copy and Q&A money context. Checks run locally: black, isort,
ruff, mypy, and the touched test files. CI runs the rest.

## Operate / roll back

Revert the PR; nothing persisted changes. After deploy, a mock Q&A session that failed with
`generation_failed` can be re-scored with **Try scoring again** in the app; no data fix needed.

## Follow-ups

Re-run the Q&A scorecard and Deck Review on stage with the real model. Not verified live here.
