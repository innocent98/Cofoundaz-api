# Legal slice 3, API L3-C: generate from a template, and the advisor and e-sign hand-offs

**What shipped:** the last API slice of Legal slice 3's contract work. A founder or team member generates a contract
from a Legal template (the draft opens already queued for AI review), sends any contract to their legal advisor as a
slice 2 request the advisor can read the AI review through, and accepts a contract on to e-signature (a PDF and the
Documents signing path). Every contract now reports its signed state, read from Documents. Branch
`feature/legal-s3-handoffs`, PR to `develop` (see the branch). **No migration** (`advisor_requests.contract_id` came in
`0115`). FE guide `docs/fe-integration-guide-legal-generate-handoffs.md`.

**Design and decisions:** FE repo `docs/superpowers/specs/2026-12-16-legal-slice3-design.md` §3.3, §5.1, §5.2, slice row
L3-C. D-LEG-22 (one review after generate, the draft kept over budget), D-LEG-27 (high risk confirm, PDF only),
D-LEG-30 (send to advisor through slice 2), all accepted 2026-12-16. Gap rows 31, 39 (API half), 54, 57, 58.

## Why

Generate was a Documents-only action with no review, and the review screen's two hand-off buttons only showed a toast
(gap row 39). The PRD routes them into slice 2 advisor requests and Module 18 e-signatures.

## How

| Decision | Choice | Rejected |
|---|---|---|
| Generate engine | The Documents generator (`create_from_template`, `want_ai=False`) plus L3-B's `queue_review(skip_on_budget=True)`. One transaction: a refusal writes nothing; over the allowance the draft and contract are kept and the review is `skipped_budget` | A job for generation (gap row 58: the text is fixed, so it is synchronous) |
| What can be generated | `templates.get_legal_template`: the Legal catalogue only. Unknown key, a draft template where `LEGAL_DRAFT_TEMPLATES_VISIBLE` is off (production), and the founder agreement (`group: none`, Documents only) are all 404. `templates.detail` now uses the same helper | Generating anything Documents can |
| Required fields | **Enforced** on generate: every `required` field still empty after auto-fill is a 422, one field error per field (`values.<key>`, "Fill in {label}."). Documents' own instantiate leaves `[Label]` in the text for the founder to edit; a Legal draft goes straight to review and signature, and the first live capture showed "the laws of [Governing law]" | Leaving it to the FE (lead call, see Follow-ups) |
| Send to advisor | Builds an `AdvisorRequestCreate` (subject "Review: {title}", the contract's own document or file) and calls slice 2's `create_request`, so its rules hold unchanged: live `legal_advisor` (422 `advisor_user_id`), scanned file (422 `file_id`), 404 foreign or trashed. Sets `advisor_requests.contract_id` (the source of truth for the advisor's access, D-LEG-25) and `contracts.advisor_request_id` (the newest request). Publishes slice 2's `legal.advisor_request.created` before commit, as slice 2's route does | A new request type |
| Its rate limit | `30/hour`, scope `legal-advisor-request-create`, default key: **the same counter** as `POST /legal/advisor-requests` (design §5.1) | A separate counter (would double the off-platform mail budget) |
| Which review gates accept | **The review of the text being signed**, matched by `content_sha256` exactly as `queue_review` keys reviews (file bytes; a document's current extracted text, computed under the document row lock so the checked text is the exported text). `ready` with high findings: 422 `HIGH_RISK_NOT_ACKNOWLEDGED` unless `acknowledge_high_risk`. No ready review of this text (none, queued, running, failed, skipped, too long): 422 `CONTRACT_NOT_REVIEWED` (with `review_status`) unless `acknowledge_unreviewed`, so accept stays possible after an explicit confirm (D-LEG-27). Ready and no high: no confirm. **Fix from the lead's Opus review of #281**: the first cut gated on the newest ready review by `created_at`, which re-review dedupe defeats (v1 high, v2 clean, back to v1: dedupe returns v1's old row, the newest ready is v2's, and v1's risky text was exported with no confirm) | Gating on the newest review by time; refusing accept outright when unreviewed (D-LEG-27 allows accept after an API-enforced confirm) |
| Accept file | Document contract: `export_document(fmt="pdf")` under the document row lock (deduped per version, so accepting twice returns the same file). File contract: the uploaded PDF; DOCX 422 `CONTRACT_NOT_SIGNABLE` (signatures take PDF only). Re-accepting refreshes `accepted_by` / `accepted_at` | Converting DOCX to PDF (no converter; out of scope) |
| Archived contracts | Send and accept are **409 `CONTRACT_ARCHIVED`**. Accepting an archived contract would otherwise silently un-archive it | Allowing both (lead call, see Follow-ups) |
| Signed state | `signature` on every contract output, from `contracts.signatures_for` (one query for a list): newest `SignatureRequest` on the file, or on any PDF exported from the document (`source_document_id`). Status is Documents' own value (`awaiting` / `complete` / `cancelled`), `signed_at` = `completed_at` | Copying it onto the contract (a second source of truth, design §5.2) |
| Request detail | Slice 2's serializer adds `contract_id` (founder and advisor shapes; the advisor key-set test updated). The FE fetches the review through `GET /legal/contracts/{id}`, which the advisor can read only while the request is live | Embedding the review in the request (two copies of scoping) |
| Route placement | `endpoints/legal_contracts.py` (L3-B's router, mounted under `/legal`), service `services/legal/handoffs.py` | `legal.py`: the parallel L3-D session edits it; only the slice 2 docstring line changed there |

## What's involved

| Area | Files |
|---|---|
| Service | `app/services/legal/handoffs.py` (new: `generate`, `send_to_advisor`, `accept`, errors), `app/services/legal/contracts.py` (`signatures_for`, `signature_out`, `contract_out(signatures=)`), `app/services/legal/templates.py` (`get_legal_template`), `app/services/legal/advisor_requests.py` (`contract_id` in the request shape) |
| HTTP | `app/api/v1/endpoints/legal_contracts.py` (three routes, the list's batched signatures), `app/api/v1/endpoints/legal.py` (docstring only, gap row 57), `app/schemas/legal_contracts.py` (`ContractGenerate`, `ContractSendToAdvisor`, `ContractAccept`, all closed) |
| Tests | `tests/api/test_legal_generate_handoffs.py` (new), `tests/api/test_legal_advisor_requests.py` (advisor key set + `contract_id`) |
| Live | `e2e/test_legal_generate_handoffs.py`, captures `e2e/_captures/legal_handoffs/` (39) |

Endpoints: `POST /legal/templates/{key}/generate` (201), `POST /legal/contracts/{id}/send-to-advisor` (201),
`POST /legal/contracts/{id}/accept` (200). New error codes: `HIGH_RISK_NOT_ACKNOWLEDGED` (422, `error.high`),
`CONTRACT_NOT_REVIEWED` (422, `error.review_status`), `CONTRACT_NOT_SIGNABLE` (422), `CONTRACT_ARCHIVED` (409).

## Verification

- API: `tests/api/test_legal_generate_handoffs.py`, 25 tests / 43 cases. The gate: revert to risky text after a newer
  clean review still needs the high risk confirm; edited unreviewed text and a queued review need
  `acknowledge_unreviewed` (the high risk flag does not do); a clean current review needs nothing. Also: every role on generate, send and accept;
  other workspace 404 on both hand-offs (403 on generate, whose workspace is the caller's header); hidden draft 404 in
  production with nothing written, grandfathered `nda` still served, draft served with the flag on; founder agreement,
  non-Legal and unknown keys 404; bad and missing required values 422 with nothing written; over budget keeps the draft
  and a later re-run reuses the row; send links both ways, request detail `contract_id` for founder and advisor, the
  advisor then reads the review, slice 2 notification; send keeps slice 2's rules (mentor and unknown advisor, unscanned
  file, closed body); archived 409 on both; high risk 422 with count and singular copy, then 200; no high risk needs no
  confirm; generated draft exports one PDF per version; DOCX 422; signed state awaiting then complete on list and
  detail, file and document contracts. Reviews drained through `runner.run_once`.
- Touched suites: `tests/api/test_legal_contracts.py`, `test_legal_advisor_requests.py`, `test_legal_templates.py`,
  `tests/services/legal/` (322 passed) on a scratch Postgres and Redis.
- Live: the journey above against uvicorn on a scratch stack (own Postgres and Redis containers, migrated from zero),
  canned model, 41 captures (incl. `CONTRACT_NOT_REVIEWED` on a budget-skipped draft), including a real Documents signature request signed through the public `/sign/{token}`
  route. `DB:` states: allowance spent, unscanned file.
- Lint: black, isort, ruff, mypy (CI's commands) clean.
- Not exercised: a real scanner's timing (the scanner is a no-op, exports are `clean` at once); the production 404 for
  a hidden draft live (unit only); the shared 30/hour counter driven to 429 (unit pins scope and limit).

## Operate / roll back

No env var, no migration, no worker change. Production keeps `LEGAL_DRAFT_TEMPLATES_VISIBLE` off, so only the four
grandfathered drafts can be generated there. Roll back by reverting the PR; rows it wrote (`source=template`
contracts, linked requests, accepted states) stay valid under L3-B.

## Follow-ups

- Lead calls made here, to confirm: required fields enforced on generate (422); send and accept refuse archived
  contracts (409 `CONTRACT_ARCHIVED`); an unreviewed current text needs its own confirm (`acknowledge_unreviewed`).
- `contract_type` is left for the model to fill on generated contracts; the template already says what it is
  (`nda`, `contractor`, ...). A key-to-type map on generate would make the list right before the review finishes.
- A generated draft over 48k characters would be refused as `CONTRACT_TOO_LONG` with nothing written. Not reachable
  with today's templates and caps (5,000 per `longtext`, 500 per `text`), so not special-cased.
- FE L3-2 (Templates) and FE L3-3 (Hand-offs) build against the guide.
