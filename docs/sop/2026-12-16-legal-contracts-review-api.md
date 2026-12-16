# Legal slice 3, API L3-B: contracts and the AI contract review job

**What shipped:** PRD 13.3 AI Contract Review, the API half. A founder or team member points at a PDF or DOCX in
Documents (or a rich document), the API extracts its text, refuses what it cannot honestly review, and queues an
`ai.legal.contract_review` job that returns an overview and up to 20 findings with verified quotes. Contracts can be
listed, read, renamed, archived, deleted and re-reviewed; a `legal.contract.flagged` notification goes to founders and
team members; a legal advisor sees only contracts linked to a request naming them. Branch
`feature/legal-s3-contracts`, PR to `develop` (see the branch). Migration **`0115_legal_contracts`**. FE guide
`docs/fe-integration-guide-legal-contracts.md`.

**Design and decisions:** FE repo `docs/superpowers/specs/2026-12-16-legal-slice3-design.md`, slice table row L3-B.
D-LEG-23 (PDF + DOCX + Documents, no OCR), D-LEG-24 (48k character cap, never truncated), D-LEG-25 (advisor scoping),
D-LEG-26 (text pane, not PDF coordinates), D-LEG-28 (notification), D-LEG-29 (disclaimer, never "safe to sign"), all
accepted 2026-12-16.

**Migration chain:** `0115` revises `0113_legal_advisor_requests`, which was the single head (0113 itself chains after
0114). `alembic heads` shows exactly one head.

## Why

The Legal page's Review tab ran on a mock. Founders sign contracts written by the other side without a lawyer; the PRD
asks for a review that explains what they are agreeing to, without pretending to be legal advice.

## How

| Decision | Choice | Rejected |
|---|---|---|
| Where text is extracted | **In the request**, before anything is written, so scans (422 `CONTRACT_NO_TEXT`), over-long contracts (422 `CONTRACT_TOO_LONG`), wrong types and damaged files are clean HTTP errors. The text is stored on the review; the job never reads storage | Extract in the job (deck review's way): the founder would only learn "it's a scan" after polling |
| Long contracts | Refused over 48,000 characters (D-LEG-24). PDF reading stops once the text is well past the cap; PDFs over 500 pages are refused unread | Truncating: a review that silently skips the back half is worse than none |
| Dedupe | Unique `(contract_id, content_sha256)`. A file hashes by its bytes, a rich document by its current text. Same text queued/running/ready: returned, `deduplicated: true`, no tokens. Same text failed: the **same row** is re-queued (its `created_at` reset so it is "latest" again). Creating a contract for a file or document that already has an open one returns that contract | A new row per attempt: breaks the unique key and clutters history |
| The job | Registered **wrapped** (`manages_transactions=False`): only `flush()`, never commit/rollback/begin on the job's session (API #269/#271). The notification publish runs inside a nested savepoint so a failing subscriber cannot leave half-written rows, and is best effort (the model call is already paid). Tokens are debited on their own session by `metered_complete_json` and recorded in `job.result.tokens` | Self-managed: not needed, and it would join the pinned six in `test_job_transactions.py` |
| Trusting the model | Strict schema (`CONTRACT_REVIEW_SCHEMA`, collected by `test_llm_strict_schemas.py`). **Excerpt guard**: a quote must appear in the extracted text after whitespace is collapsed on both sides, else `excerpt: null, excerpt_unverified: true`. Severity/category coerced to known values, lengths cut, at most 20, sorted high, caution, fyi, counts computed server-side. Em/en dashes in the model's prose become `-`; quotes are left exactly as the contract wrote them (or the guard could not match) | Normalising quotes and apostrophes too: the FE would need the same rules to highlight |
| Prompt injection | The contract is fenced in `<contract>` tags with any `<contract>`/`</contract>` inside it removed, and the system prompt says to treat it as data | |
| Founder's words win | The model fills `contract_type` / `counterparty` on the contract only when they are empty; `governing_law` is kept on the review | |
| Advisor scoping (D-LEG-25) | One query, `contracts._visible`, used by the list and every single read: an advisor sees a contract only through an `advisor_requests` row with `contract_id` = it, naming them, not cancelled (status **or** stamp). Their shape drops `created_by`/`accepted_by` | A separate advisor route (could be left unscoped) |
| Trash | Contracts whose file or document is in the Documents trash are hidden from everyone; the purge's hard delete cascades them | Showing them: the "open original" link would be dead and the text would outlive the trash |
| Rate limit | `20/hour` shared by create and re-run, **keyed on the canonical workspace UUID** (any spelling of the header maps to one counter; an automated security review caught the raw-string key). Counted after the role check, so a refused caller never moves it | Keying on the user (codebase default): the spec asks per workspace, like the token budget |
| `advisor_requests.contract_id` | In **0115** as the spec recommends, so L3-C needs no migration for it | 0116 in L3-C |
| Endpoint and schema files | New `endpoints/legal_contracts.py` and `schemas/legal_contracts.py`, mounted under `/legal` | Adding to `legal.py`: the parallel L3-A session edits it |

## What's involved

| Area | Files |
|---|---|
| Migration | `alembic/versions/0115_legal_contracts.py`: `contracts`, `contract_reviews`, `advisor_requests.contract_id` (FK SET NULL; the two FKs form a cycle, so the model uses `use_alter`) |
| Models | `app/db/models/legal.py` (`Contract`, `ContractReview`, `AdvisorRequest.contract_id`), `app/db/models/__init__.py` |
| Review internals | `app/services/legal/contract_review.py`: extraction (pypdf, python-docx with tables in order, rich sections, DOCX inflate cap 60 MB), errors, schema, prompt, `clean_result` (excerpt guard), `reconcile`, `run_review` |
| Contracts | `app/services/legal/contracts.py`: targets, dedupe, `queue_review` (with `skip_on_budget` for L3-C's generate), scoped reads, serialisers, the D-LEG-29 `DISCLAIMER` |
| HTTP | `app/api/v1/endpoints/legal_contracts.py`, `app/schemas/legal_contracts.py`, `app/api/v1/api.py` |
| Worker | `app/worker/handlers/legal.py`, `app/worker/__main__.py` |
| Notification | `registry.py` (`legal.contract.flagged`, title "Contract review flagged {n} issues in {title}", singular, CTA "See findings", `href`), `audience.py` (`CORE_ROLES`), `categories.py` (`legal`; email off by default as a later row, not critical) |
| Columns beyond the spec table | `contract_reviews.governing_law` (the model returns it; it is per review). Contract/review statuses are `String` with CHECK constraints, not new enums |

Endpoints: `POST/GET /legal/contracts`, `GET/PATCH/DELETE /legal/contracts/{id}`, `POST/GET /legal/contracts/{id}/reviews`.

## Verification

- Unit: `tests/services/legal/test_contract_review.py` (13: PDF all pages, DOCX tables in order, rich sections, scan,
  over the cap for both formats, at the cap, unsupported, damaged, zip bomb, strict schema, prompt fence, excerpt guard,
  20 clamp and coercion, zero findings).
- API: `tests/api/test_legal_contracts.py` (31): create and every route for all 7 roles; cross-tenant 404; advisor
  scoping (linked, unlinked, second advisor, cancelled by status and by stamp alone); create from PDF, DOCX, document;
  every refusal writes nothing; the job **through `runner.run_once`**: ready with notification to F and TM only,
  singular title, fyi-only and zero findings send nothing, provider error retried to the last attempt then
  `generation_failed`, re-run reuses the row, over budget mid-flight, dedupe, new document version, dead job reconciled,
  job for a deleted contract is a no-op; patch, archive, delete keeps the file and unlinks the request, trash hides; the
  per-workspace limit including a respelled workspace id.
- Guards: `tests/worker/test_job_transactions.py` (the new wrapped handler passes the AST walk),
  `tests/platform/test_llm_strict_schemas.py`, `tests/services/notifications/` (audience map updated).
- Migration on a scratch Postgres: upgrade, `alembic check` (no drift), downgrade to 0113, upgrade; one head.
- Live: `e2e/test_legal_contracts.py` against a running server on a scratch stack, job drained in-process with a canned
  model, 40 captures in `e2e/_captures/legal_contracts/`. A few states were set in the DB (marked `DB:` in the guide).
  One **real-model** run (`E2E_REAL_LLM=1`, never in CI): NDA PDF 1,847 tokens, DOCX 2,214, template draft 2,575; no
  quote failed the guard; no dashes; no "safe to sign" (`e2e/_captures/legal_contracts_real/`).
- Lint: black, isort, ruff, mypy (CI's commands) clean; pylint on the new modules 9.87.

## Operate / roll back

No new env var. The worker must import the new handler (done in `app/worker/__main__.py`); jobs queued before a worker
restart are picked up afterwards. Uses `LLM_DAILY_TOKEN_BUDGET` like every `ai.` job. Roll back by reverting the PR and
downgrading `0115` (drops both tables and the column, lossy for contracts and reviews; Documents files and documents are
untouched). Run the downgrade before reverting the code.

## Follow-ups

- L3-C: `POST /legal/templates/{key}/generate` (use `queue_review(..., skip_on_budget=True)`), send-to-advisor (set
  `advisor_requests.contract_id` and `contracts.advisor_request_id`), accept + export + `sign_path`, the signed state on
  `GET /legal/contracts/{id}` read from `signature_requests`, and the advisor's "AI review" panel on the request detail.
- `contracts.advisor_request_id` exists but nothing writes it until L3-C; advisor scoping reads
  `advisor_requests.contract_id`, which is the source of truth.
- The jurisdiction in the prompt is the last one used in Formation; L3-D's `legal_entities.jurisdiction` should replace
  it.
- Captures live in `e2e/_captures/legal_contracts/` (underscore, as the spec and every other capture folder), not
  `legal-contracts/`.
