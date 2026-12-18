# Cofoundaz API — Master Build Checklist

> **Purpose:** the single, always-current bird's-eye map of the whole backend build — what's
> shipped, what's in progress, what's ahead. Kept as task lists so progress is visible at a
> glance. Complements per-change **specs** (`docs/superpowers/specs/`), **plans**
> (`docs/superpowers/plans/`), and **SOPs** (`docs/sop/`); this file is the index that spans
> them all and never gets archived.
>
> **Source of truth for scope:** `../Cofoundaz_Technical_PRD.md` + the UI handoff in `../cofoundaz/`.
> **Convention:** update on new scope (map it in *before* building), on planning (mirror task
> breakdown), and on shipping (check off + note PR/commit). An item is checked **only when done
> and verified**.
> **Branching (as of 2026-09-03):** new work lands `feature branch → develop → fast-forward
> main`, not `feature branch → main` directly — see `docs/deployment/BRANCHING.md`. Entries
> below dated before this that say "merged to `main`" are historically accurate under the old,
> now-retired model; leave them as written. Only entries from here on should describe the
> `develop → main` path.

## Snapshot 2026-11-18 (reconciled by lead 27; supersedes every older tally below)

> **Re-reconciled 2026-12-15** against `origin/develop` @ `f06abb8d` (merged PRs through #270): module rows, the migration head and the Idea Clarity / Legal API items below now reflect #255-#270. The done/open tallies were not recomputed.

> Reconciled against `origin/develop` @ `c8d5bd69` (merged PRs through #252), `docs/sop/`, and the FE repo's
> `docs/HANDOFF-master.md` §0a and `docs/checklist/buildout-status.md`. Rule kept: `[x]` only for merged and
> verified work; Adebayo's 2026-11-13 deferrals are marked **Deferred** (not open, not done); anything that could
> not be confirmed from git or an SOP stays `[ ]` with "(unverified)". Per-change italic notes and older
> section text that say "PR open / pending" were written at build time: every PR named in the table below is merged.

**PRD modules: 26. ✅ 19 done · ✅ 4 done for the agreed scope (rest Deferred) · 🟡 3 in progress · ⬜ 0 not started** (was 15 complete · 1 open · 10 not started on 2026-10-17).
**Checklist items: 905 done · 286 open** (was 883 · 271). 8 Deferred-by-Adebayo lines and 8 Backlog lines are collected at the end of the file.

| Module | State | Merged PRs / notes |
|---|---|---|
| 01 Auth + Onboarding | ✅ | #1-#3, Google #213, PRD gaps #227, follow-ups #247 (FE step 2 / re-walk tracked in the FE repo) |
| 02 Dashboard · 04 Mission · 05 Roadmap · 06 Health · 07 Assessment · 08 Business Builder | ✅ | PRD-completion passes 2026-10-17..20 (#129-#152), role leaks #153 |
| 03 AI Co-Founder | ✅ | seam + 6 consumers (#72-#95); MVP chat/agents/actions #226, #228, #233; extras Deferred; real model unverified |
| 09 Validation · 10 Marketing | ✅ | #103, #100-#106 + re-walk fixes |
| 11 Sales Hub | ✅ | A #165, B #172, C #166; extras Deferred |
| 12 Finance | ✅ | slices 1-5, then (a)-(e) #167 #170 #171 #176 #184, D9/D10 #186, funding-not-revenue #182 |
| 17 Academy · 18 Documents · 19 Calendar · 20 Notifications · 21 Journal | ✅ | #59, #185-#193, #119/#194/#204, #58-#74/#199, #37/#198 |
| 23 Team | ✅ | invitations, then light page #200; `/team/members` F + TM only #240 #241 |
| 24 Settings + Billing | ✅ | #195, #196, #201, #203; `PLAN_ENFORCEMENT` stays off; live webhook/resume/refund not proven (staging checks 2026-10-31) |
| 14 Funding | ✅ A-E, F + directory + B2 **Deferred** | #218 #222 #229 #235 #242; paused, hidden |
| 15 Investor Readiness | ✅ A-D | #216 #219 #221 #236; hidden until Adebayo says |
| 16 Marketplace | ✅ A-D, E-F **Deferred** | #220 #224 #234 #239; paused, hidden; charging off in production |
| 22 Analytics | ✅ A-C, D-G **Deferred** | #238 #246 #249; FE #268, shown #271, re-walk 420/420 |
| 13 Legal & Compliance | 🟡 | slice 1 #214 (0106) + #248; slice 2 Advisor Requests merged #270 (0113; supersedes #254/#265); slice 3: L3-A templates merged #279; L3-B contracts + AI review merged #280 (0115); L3-C generate + hand-offs merged #281; L3-D fold-ins PR open (0116) |
| Idea Clarity (not a PRD module; user feedback 2026-12-02) | 🟡 | design FE #280, D-IDEA-1..8 accepted 2026-12-03; API A merged (#261, 0111); API B merged (#263, 0112); API C merged (#264, 0114); FE 1 merged (#282), FE 2 planned |
| 25 Admin · 26 Super Admin | 🟡 | API done: #205-#209, #211, #212, #251, #268 (reinstated staff); FE with Samuel, his 4 PRs reverted in FE #267 pending fixes |
| Production API launch | 🟡 prepared | 2026-12-02: audit + runbook `docs/deployment/PROD_API_RELEASE_REPORT.md`, `PROD_API_LAUNCH.md` (merged #256, not executed). Testers re-register, prod starts empty (decided 2026-12-03). Prod env re-encrypted (#267) and `main` synced into develop (#258) are merged; the launch itself waits on Adebayo. Prod actually last deployed 2026-09-03 (`0010`), not #89 |

**Migration head (2026-12-17):** `0116_legal_foldins` on `0115_legal_contracts` (L3-D, PR open; `0115` is the head on develop). Numbering is no longer sequential (e.g. `0105` chains on `0101`): re-chain against `alembic heads`, never the highest number.

---

- [x] **Narrative Check challenges customer counts (2026-12-15):** branch `fix/narrative-check-customer-claims` — new `paying_customers` claim checked against the readiness score's own paying-customer signal (won deals or distinct paid-invoice clients); "400 paying riders" against none recorded is now NEEDS FIXING. SOP `docs/sop/2026-12-15-narrative-paying-customers.md`, FE guide section 14.7 updated, capture `e2e/_captures/readiness_narrative/latest_ready_paying_customers.json`. PR open, not merged.
- [x] **AI strict JSON schemas (2026-12-15):** branch `fix/ai-strict-json-schemas` — six schemas OpenAI strict mode rejected (Investor Readiness Q&A scorecard, Deck Review, grant match and draft, term-sheet extract and wording) now closed with every field required; optional term-sheet fields are nullable. `assert_strict_schema` runs in the stub and OpenAI clients, and `tests/platform/test_llm_strict_schemas.py` collects every schema in `app`. Copy: "14 months of runway", money with a currency in the Q&A context. SOP `docs/sop/2026-12-15-ai-strict-json-schemas.md`. PR open, not merged; re-check on stage with the real model after deploy.

_PDF fonts + Analytics names (2026-11-18): branch `fix/analytics-pdf-naira` — the analytics re-walk's D1 and D4. Every ReportLab PDF (analytics, document export, e-sign certificate, academy certificate, billing receipt, data-room watermark) now uses bundled DejaVu fonts (`app/core/pdf_fonts.py`, `app/assets/fonts/` + licence), so "₦7,777.00" no longer prints "?7,777.00" and Yoruba names keep their marks. Analytics names a nameless member "A team member", never "Member". Tests: `tests/core/test_pdf_fonts.py` + API tests; the e2e exports journey asserts `₦5,000.00`; both analytics guides re-captured. Follow-up: `finance/invoice_pdf.py` is still Latin-1 (amounts are "NGN …"; non-Latin client names print "?"). SOP `docs/sop/2026-11-18-pdf-unicode-fonts.md`. Merged: #252 (`c8d5bd69`, 2026-11-18)._

_Auth & Onboarding PRD gaps, API (2026-11-05): branch `feature/auth-onboarding-gaps`, migration `0096_auth_onboarding_gaps` (chained on 0092 for now; the lead re-chains after 0093 to 0095). Gaps 1, 2, 3, 4, 6, 7, 8, 11, 12, 14, 21, 22 and the note for 25 of `cofoundaz/docs/checklist/auth-onboarding-prd-gaps.md`, plus the backend half of D-AUTH-6 (cookie session mode with a CSRF guard). Live e2e `e2e/test_auth_onboarding_gaps.py`, 55 captures in `e2e/_captures/auth_onboarding_gaps/`; SOP `docs/sop/2026-11-05-auth-onboarding-gaps.md`; FE guide `docs/fe-integration-guide-auth-onboarding.md`. PR open, not merged; proxy-IP handling not verified on staging._

_AI Co-Founder MVP slice 3 (2026-11-06): branch `feature/ai-cofounder-slice-3`, migration `0100_ai_slice3` (on `0096`) — confirm-first actions (add task, update roadmap, draft document) with Undo, thumbs feedback, regenerate/retry, aggregated Suggested actions + `ai.suggestion.created` notification, `GET /ai/agents`, pin a chat to an agent. Live-verified with a scripted model; **a real model proposing actions NOT verified**. FE guide `docs/fe-integration-guide-ai-cofounder.md` §6; SOP `docs/sop/2026-11-06-ai-cofounder-slice3.md`. PR open, not merged._

_AI Co-Founder MVP slice 2 (2026-11-05): branch `feature/ai-cofounder-orchestrator`, stacked on slice 1, migration `0098_ai_orchestrator` — orchestrator + Strategist, Finance Advisor, Legal Assistant, Mentor; read-only workspace context per agent; code-appended legal/financial disclaimers; `reasoning_summary` + `sources`; Cancel (D-AI-2); `ai.cofounder.reply.completed|cancelled` events. Live-verified with the stub LLM (routing by rules, sources, disclaimers, cancel, roles); **real model quality, router accuracy and token cost NOT verified**. FE guide `docs/fe-integration-guide-ai-cofounder.md` §5; SOP `docs/sop/2026-11-05-ai-cofounder-orchestrator.md`. Slice 3 (actions, feedback, suggestions, `GET /ai/agents`) next; PR open, not merged._

_AI Co-Founder MVP slice 1 (2026-11-05): branch `feature/ai-cofounder-slice-1`, migration `0097_ai_conversation_archive` (chained on `0095`, lead re-chains) — gap rows 12, 13, 14, 10 (`query`/`topic`/`archived` params), 17 (bulk archive, unarchive, "Delete forever"; archived chats not searchable, D-AI-4). Live-verified with the stub LLM; 403s for non-F/TM roles API-tested only. FE guide `docs/fe-integration-guide-ai-conversations.md`; SOP `docs/sop/2026-11-05-ai-cofounder-conversations.md`. Slice 2 (orchestrator + 4 agents) next; PR open, not merged._

_Google sign-in and sign-up (2026-11-02): branch `feature/google-sign-in` (no migration; uses `oauth_accounts`) — `POST /auth/oauth/google/start`, `GET …/callback`, `POST …/exchange`; PKCE + signed single-use state + proof cookie, id_token verified against Google's JWKS, link by `sub`, verified-email linking (unverified sign-ups are taken over), 2FA ends in the MFA challenge, invites survive the round trip, maintenance blocks new accounts. Live e2e `e2e/test_google_sign_in.py` with Google faked; **real Google consent screen not exercised live**. SOP `docs/sop/2026-11-02-google-sign-in.md`; FE guide `docs/fe-integration-guide-google-sign-in.md`; FE brief in the FE repo `docs/fe-handoff/google-sign-in.md` (hide Apple). Adebayo must add the three redirect URIs (SOP). PR open, not merged._

_Funding is not revenue (2026-10-24): branch `fix/funding-not-revenue` — D-FIN-11: `Funding`-category inflows stay in cash on hand, the cash-flow chart and paid-in capital, but are out of `monthly_revenue`, `monthly_burn`/runway, the dashboard Revenue/Runway tiles, the AI briefing figure and a new model's `revenue_0_minor` (one change in `cashflow._trailing_3mo_totals`). No migration, no shape change. Live journey `e2e/test_finance_funding_not_revenue.py`; SOP `docs/sop/2026-10-24-funding-not-revenue.md`; FE guide `docs/fe-integration-guide-finance-funding.md` (cash-flow guide updated). FE follow-up: Funding nudge on large one-off inflows, card labels._

_Profile name (2026-10-24): branch `feature/profile-name-update` — `PATCH /auth/me` `{full_name}` (trimmed, 1-120 chars, no control chars, unknown fields ignored) returns the `GET /auth/me` shape; invited members had no way to set a name (Academy re-walk D2). Live captures `e2e/_captures/profile/`; FE guide `docs/fe-integration-guide-profile.md`; SOP `docs/sop/2026-10-24-profile-name-update.md`._

_Academy BE (2026-10-22): branch `feature/academy-be` (migration `0069_academy_content`, chained on `0068_sales_sequences` after #171/#172 merged) — Module 17 BE gaps 1, 2, 4 to 10, 13, 14, 16, 17, 20, 23, 24: real content in `content/academy/` (8 courses, 24 lessons, 6 paths, 10 articles, all `draft`) loaded by `python -m app.services.learning.content`, YouTube video object, certificate PDF + `CFZ-XXXX-XXXX-XXXX` + public `GET /verify/{code}` + LinkedIn URL, private notes, resume position, per-hero-course AI reasons, notifications, search. Live e2e + FE guide `docs/fe-integration-guide-academy.md`; SOP `docs/sop/2026-10-22-academy-be.md`. PR: see below. FE slice and re-walk next._

_Sales Hub slice B (2026-10-22): branch `feature/sales-sequences` — sequences + real SMTP sending (cPanel mailbox), IMAP bounce poller, signed unsubscribe, suppression, caps, auto-pause, AI step drafts, deal follow-up send; migration `0068_sales_sequences`; live-verified against a fake SMTP server and a synthetic DSN, **real mailbox delivery and real bounce reading NOT verified live**. SOP `docs/sop/2026-10-22-sales-sequences.md`; FE guide `docs/fe-integration-guide-sales-sequences.md`. PR open, not merged._

_Sales Hub slice C (2026-10-21): branch `feature/sales-coach-analytics` — AI role-play coach + scorecard, call prep, Sales analytics BE; migration `0064_sales_coach`; mentor 403 + over-budget states live-verified with the stub LLM (real model not yet checked). SOP `docs/sop/2026-10-21-sales-coach-analytics.md`; FE guide `docs/fe-integration-guide-sales-coach-analytics.md`. Built, awaiting review and merge._

_Finance D9 + D10 fixes (2026-10-24): branch `fix/finance-d9-d10` (no migration) — closes the two API defects of the final Finance re-check. D9: chat replies no longer stay `generating` (a failing last attempt ends the turn `failed` with a founder-visible message and an `ai.cofounder.reply.failed` event; turns older than `AI_REPLY_STALE_SECONDS` are failed on read and on the next send); the empty completion came from reasoning tokens exhausting the 800 cap, so chat now uses `LLM_CHAT_MAX_TOKENS=3000`, the client retries once with 4x the budget on `finish_reason=length`, and logs `finish_reason`. D10: every imported ledger source (bank, accounting, Paystack, Flutterwave) is category-only, PATCH and DELETE give the shared 422. Live e2e `e2e/test_finance_d9_d10.py`. **Not live-verified**: the real model answering the "levers" question (lead verifies). SOP `docs/sop/2026-10-24-finance-d9-d10.md`. PR open, not merged._

_Finance slice (e) (2026-10-24): branch `feature/finance-slice-e` (migration `0071_finance_slice_e`, after `0070_finance_model_mono`) — closes the five API asks of the Finance re-walk. Runway reads the Financial Model's hiring and one-off rows (D-FIN-12; `model_rows` in the runway response; `PUT /finance/runway/assumptions` now 422s on `hiring_plan`, `one_offs`, `capex` and unknown fields). Invoices: `account_id` client picker (workspace-validated), `notes`, `payment_details`, `POST /finance/invoices/{id}/resend` (60 s cooldown + 10/min). Advisor: numbers-only finance paragraph for Finance roles only. XLSX: transactions and model exports, no new dependency. D2: missing receipt file answers 410 `RECEIPT_FILE_MISSING` and clears `has_receipt`. Unit 3998 passed at 97.00%; live e2e `e2e/test_finance_slice_e.py` (full e2e 92 passed). **Not live-verified**: Cloudinary receipts, the Advisor's model reply, rate limits over real time. SOP `docs/sop/2026-10-24-finance-slice-e.md`; FE guide `docs/fe-integration-guide-finance-slice-e.md`. PR open, not merged._

_Finance model + Mono (2026-10-24): branch `feature/finance-model-mono` (migration `0070_finance_model_mono`, parent `0069_academy_content`, so it merges after Academy #173) — Finance BE slice (d), closes gap rows 11, 12 and 13 of `cofoundaz/docs/checklist/finance-prd-gaps.md` (BE; FE parts open) and adds the Mono bank adapter (sandbox only). Model: founder-editable assumptions (`PATCH /finance/model/{id}/assumptions`, growth, COGS, opex growth, AR/AP days, start revenue/costs, hiring plan, one-offs, capex with depreciation) and `POST /finance/model/{id}/recalculate` (deterministic, no AI call, optional `refresh_actuals`); 36 months with a yearly rollup (D-FIN-8); a real balance sheet (paid-in capital from `Funding` ledger rows, totals, `Balance check` row, `balance_check` in the API). Mono: founder-only connect from a Mono Connect `code`, account id Fernet-encrypted (D-FIN-9), sync into the ledger as `bank` rows, webhook secret check, sandbox keys only unless `MONO_ALLOW_LIVE`; D-FIN-10: bank credits naming Paystack are tagged `Paystack payout` and left out of revenue, money in and cash. **Not live-verified**: the real Mono sandbox (lead's FE walk), Mono response shapes and amount unit, real webhooks. SOP `docs/sop/2026-10-24-finance-model-mono.md`; FE guide `docs/fe-integration-guide-finance-model-mono.md`. Gap rows 11-13 BE done; FE still open._

_Finance ledger correctness (2026-10-22): branch `feature/finance-ledger-correctness` (migration `0067_finance_ledger_correctness`, after `0066` on `develop`) — Finance BE slice (c), closes gap rows 2 (SECURITY), 3, 15, 17, 18, 19, 28, 29 and 30 of `cofoundaz/docs/checklist/finance-prd-gaps.md` (BE; FE parts open): private receipts (Cloudinary `authenticated` / local never served statically; only `GET /finance/expenses/{id}/receipt` returns a 5 minute signed link; legacy rows privatised on first open), magic-byte upload check, `409` while a model is generating (row lock plus partial unique index), `GET /finance/categories` and case-folded category normalisation, D-FIN-3 budget actuals from every outflow with unbudgeted rows and variance fields, `limit`/`cursor` pagination on transactions, expenses and invoices, NGN only and positive amounts. Unit 3577 passed at 97.46% coverage; live e2e `e2e/test_finance_ledger_correctness.py` (33 captures). **Not live-verified**: real Cloudinary (upload, signed URL, legacy move) and 5 minute expiry over real time. SOP `docs/sop/2026-10-22-finance-ledger-correctness.md`; FE guide `docs/fe-integration-guide-finance-ledger.md`. PR pending. Slice (d) model shipped separately (entry above)._

_Finance invoice automation (2026-10-21): branch `feature/finance-invoice-automation` (migration `0066_finance_invoice_automation`, stacked on `feature/finance-payments-core`) — Finance BE slice (b), closes gap rows 8, 9, 10 and 24 of `cofoundaz/docs/checklist/finance-prd-gaps.md` (BE; FE parts open): invoice PDF (`GET /finance/invoices/{id}/pdf`, also attached to the invoice and reminder emails), daily overdue scan (one-shot `finance.invoice.overdue` notification, automatic client reminders every 7 days up to 8, `POST /finance/invoices/{id}/remind` with a 24 hour gap), `finance.invoice.paid` and `finance.runway.updated` events with in-app notifications for founder, team member and accountant, NGN-only invoices (D-FIN-6; D-FIN-5 recurring stays a label). Live e2e (`e2e/test_invoice_automation.py`, 36 captures; 87 e2e passed) and full unit suite 3468 passed at 97.41% coverage; the 7 day spacing, the cap of 8 and real attachment delivery are not live-verified. SOP `docs/sop/2026-10-21-finance-invoice-automation.md`; FE guide `docs/fe-integration-guide-finance-invoices-automation.md`. PR pending. Slices (c) ledger correctness and (d) model still ahead._

_Finance payments core (2026-10-21): branch `feature/finance-payments-core` (migration `0065_finance_payments_core`, stacked on `feature/sales-coach-analytics`) — Finance BE slice (a): `PaymentProvider` interface with Paystack and Flutterwave adapters, founder-only Fernet-encrypted key custody (`FINANCE_CONNECTIONS_ENCRYPTION_KEY`), `/finance/integrations` connect/sync/disconnect, idempotent NGN import (charge, fee, refund), hourly sync with row locks, invoice pay links, signed per-workspace webhooks that mark invoices paid. Live e2e uses a stub provider transport; real Paystack/Flutterwave shapes are NOT live-verified. SOP `docs/sop/2026-10-21-finance-payments-core.md`; FE guide `docs/fe-integration-guide-finance-payments.md`. Slice (b) invoice automation is shipped (entry above); (c) ledger correctness and (d) model still ahead. PR open, not merged._

_Sales Hub slice A (2026-10-21): branch `feature/sales-crm-core` — CRM core BE (stages, settings, accounts, contacts, leads + CSV import + convert, deals + stage moves, activities, stall scheduler + won/stalled notifications, overview, live Dashboard `pipeline` KPI, search, activity feed), migration `0063_sales_crm_core`, mentor 403 live-verified. SOP `docs/sop/2026-10-21-sales-crm-core.md`; FE guide `docs/fe-integration-guide-sales-crm.md`. Built, awaiting review and merge (PR to `develop` pending). Module 11 is now 🟡 open: FE-A, slice B, slice C planned._

_Marketing re-walk BE fixes (2026-10-21): branch `fix/marketing-rewalk-be` — overview idea count = newest ready run, plan-week `scheduled_at` never in the past, search hrefs to the item, content-gap `stale` flag, `GET /marketing/media/{id}/file`. SOP `docs/sop/2026-10-21-marketing-rewalk-be.md`; FE guide §15. PR to `develop` pending._

_Marketing readout figures (2026-10-21): branch `fix/marketing-readout-figures` — weekly readout figures (spend, impressions, clicks, CTR, conversions, CAC, week-on-week) computed in Python and formatted in ₦; the model only quotes them; prose is number-verified (retry once, then template); `figures` returned beside `output`. SOP `docs/sop/2026-10-21-marketing-readout-figures.md`; FE guide §11 updated. No real-model run yet. PR to `develop` pending._

_Notifications read filter (2026-10-21): branch `fix/notifications-read-filter` — every notification read path (list, unread-count, mark-read, read-all, stream initial unread) now filters by the member's current role via the single `AUDIENCE` map shared with fan-out; legacy rows hidden, not deleted. SOP `docs/sop/2026-10-21-notifications-read-filter.md`; FE guide `docs/fe-integration-guide-notifications-read-filter.md`. Closes FE re-walk gaps 12 / A5. PR to `develop` pending._

_Last reconciled: 2026-10-17 (late) · **Dashboard KPIs BE** shipped on `feat/dashboard-kpis` (Module 02: real
revenue/runway/CTR tiles, see the Module 02 section). PR to `develop` pending._

_Previous reconcile: 2026-10-17 · **python-jose → PyJWT migration MERGED** (PR #122, `bbd21f2`): pip-audit is clean with an
**empty** ignore file. **Module 13 Legal & Compliance assigned to Victoria** (issue #124, brief PR #123 `25f71da`); its
six brainstorming checkpoints were settled on #125 (2026-10-15) and she's now writing the spec. **Infra blockers:**
GitHub Actions jobs aren't starting (account billing/spending limit; every job fails in ~2s with 0 steps, still true
2026-10-17), so nothing merged since 10-12 has passed CI post-merge or been staging-verified (last green staging CD
`2ad0698`, 2026-10-02). DNS is fixed: the stale `ns1.cloudoon.com` was dropped from the `.com` delegation, though it
still appears in the zone's own NS records. Tally unchanged: 15 complete · 1 open (12) · 10 not started._

_Previous reconcile: 2026-10-12 · **Module 19 (Calendar) MERGED to `develop` via PR #119** (merge commit `6a5ab90`;
migration `0046_calendar`, single head; built by Victoria). Its FE guide was regenerated from 17 live e2e captures before
merge (e2e 66/66). The repo-wide red Security gate (`python-jose` **CVE-2026-85394**, Critical, no fix) was cleared by a
documented suppression in PR #120 (`9b6f8b9`, review date 2026-11-10); the real fix, the python-jose → PyJWT migration,
is the top backlog item. **Current module tally (supersedes the older counts below): 15 fully complete** (01–10, 17, 18,
19, 20, 21), **1 open** (12 Finance — 6/6 in-scope slices merged, Slice 6 Integrations deferred), **10 not started**
(11 · 13–16 · 22–26)._

_Previous reconcile: 2026-10-02 · **Module 12 (Finance Hub) Slice 5 (Financial Model) SHIPPED & MERGED to `develop`
via PR #113** (merge commit `3c2ac4d`; a `urllib3 2.7.0 → 2.8.0` CVE bump — `CVE-2026-97687/88/89`, commit `9845f3b`
— landed during PR CI to clear the Security check). **MODULE 12 IS NOW 6 OF 6 IN-SCOPE SLICES BUILT & MERGED**
(1 Cash Flow, 2 Runway, 3 Invoices, 4a Expenses, 4b Budgets, 5 Financial Model).
The **Integrations slice (Slice 6)** (external bank / accounting / Stripe connectors — needs OAuth infrastructure) is
the deferred external-connectors slice from the module design and is **formally deferred for now** (lead decision
2026-10-02) — deferred, **not cut**: it stays tracked and the module remains 🟡 Open until Slice 6 is built or
formally cut. Slice 5 adds a `financial_models` table, **3 endpoints under
`/finance/model`** (`POST /generate` → **202** `{id, status: "generating"}`, `GET /model` latest — `{status: "none"}`
when never generated, `GET /model/{id}`), an **`ai.finance.model` worker** (reads actuals → LLM picks six bounded,
validated/clamped assumptions → deterministic engine computes P&L, cash flow and balance sheet → `complete`; AI budget
exhausted → `failed` with `error`), and a **pure integer 3-statement engine whose balance sheet balances exactly every
month** (net-income / ΔAR / ΔAP linkage + a paid-in-capital plug; 20k-case fuzz in review). Migration
`0045_finance_model` (1 new table; single alembic head; `origin/develop` re-checked, still tops out at `0044`), 3 new
routes, same RBAC as Slices 1–4b. Slice-5 unit tests **60 passed**; full unit suite 2077 passed + 2 pre-existing failures
from the over-quota real Resend key (unrelated auth/onboarding tests; pass with `EMAIL_BACKEND=console`); live e2e
**65/65 passed** (`e2e/test_financial_model.py::test_financial_model_journey`, 5 captures; captured balance sheet
asserted balanced in all 12 months; no Resend-429 flake on the final run). **Semantics called out in the FE guide:**
202 + poll; statements `null` until `complete`; `months` top-level only (statements are `{rows}`); minor units + the
2^53 note; `failed` must be surfaced; negative cash is a signal, not a bug; sensitivity is client-side;
**XLSX export deferred (Export button FE-only)**. SOP: `docs/sop/2026-09-30-finance-slice5.md`. FE guide:
`docs/fe-integration-guide-finance-model.md` (new; every body pasted from the captures, unit-only claims labelled).
**Module tally: 13 fully complete, Module 12 now built-and-merged through Slice 5 (6 of 6 in-scope slices; only the
deferred Slice 6 Integrations/connectors work remains, deferred-for-now per the 2026-10-02 lead decision) so it stays
under 🟡 Open until Slice 6 is built or formally cut, 12 not started.**

_Previously: 2026-09-30 · **Module 12 (Finance Hub) Slice 4b (Budgets) shipped, on branch
`feat/module-12-finance-slice4b` (off `develop` after Slice 4a merged as PR #111; not yet merged, no PR opened yet) —
MODULE 12 IS NOW 5 OF 6 SLICES DONE** (1 Cash Flow, 2 Runway, 3 Invoices, 4a Expenses, 4b Budgets; **Slice 5 Financial
Model** and **Slice 6 Integrations** remain open). Slice 4b adds a `budgets` table (`category` + `period_month` +
**BIGINT** `limit_minor` + `currency` + `notes`, unique per `(startup, category, month)`), **7 endpoints under
`/finance/budgets`** (create, list `?month=` — required, get, `PATCH` limit/notes, `DELETE`, `POST draft-from-actuals`,
`POST copy-last-month`), and — the point of the slice — **actuals are derived on every read** from Slice 4a's expenses via
the shared `expense_category_totals` (one grouped query for the whole list): `spent_minor` / `variance_minor` /
`over_budget` / `percent_used` (`null` at a zero limit) are never stored or writable. **Expenses only** — a manual
outflow transaction does not count toward a budget. A "department" card is a `category`, matched **case- and
whitespace-exact**. The two seeders **skip categories already budgeted** (never overwrite) and return only what they
created; `draft-from-actuals` sets each limit to last month's category expense total, `copy-last-month` copies last
month's budgets (year rollover handled). `limit_minor` is 64-bit because budgets are aggregates. Migration
`0044_finance_budgets` (1 new table; single alembic head; up/down/up round-trip clean; `origin/develop` re-checked, still
tops out at `0043`), 7 new routes, same RBAC as Slices 1–4a. Full unit suite **2019 passed** (with
`EMAIL_BACKEND=console`; the local `.env` Resend key is over quota, which fails an unrelated auth test on a plain
run); live e2e **64/64 passed** (`e2e/test_budgets.py::test_finance_budgets_journey`, 29 new captures; no Resend-429
flake this run); black / isort / ruff / mypy clean. **Semantics called out in the FE guide:** derived fields are never
sent; spent = expenses only; category is the department and matches exactly (share one category picker with
Expenses); seeders skip existing and return only-created (refetch the list); money is minor units with a 64-bit
limit; mixed currency **not** converted and `draft-from-actuals` labels new budgets `NGN`; **the over-budget flag is
derived — there is no over-budget notification/event this slice.** SOP: `docs/sop/2026-09-30-finance-slice4b.md`. FE
guide: `docs/fe-integration-guide-finance-budgets.md` (new; every body pasted from the captures, unit-only and
source-only claims labelled).
**Module tally unchanged: 13 fully complete, 1 open (12 — Slices 1–3, 4a and 4b of 6 done; 5 Financial Model and 6
Integrations open), 12 not started.**

_Previously: 2026-09-30 · **Module 12 (Finance Hub) Slice 4a (Expenses) shipped, on branch
`feat/module-12-finance-slice4a` (off `develop` at `5b78cb0`; not yet merged, no PR opened yet).** Slice 4a adds an
`expenses` table (`vendor`, free-text `category`, `expense_date`, integer minor-unit `amount_minor`, `currency`,
`recurring` flag, `notes`, optional receipt), **8 endpoints under `/finance/expenses`** (create, list
`?category=&month=&date_from=&date_to=&recurring=`, get, `summary?month=`, `PATCH`, `DELETE`,
`POST`/`DELETE {id}/receipt`), and — the point of the slice — **every expense posts a 1:1 linked outflow into the
Slice 1 ledger** (`source="expense"`), with **edit-sync** (the same ledger row is updated in place) and
**delete-reverse**, refreshing the Slice 2 runway alert + `money.runway_live` signal, so **logging an expense moves
Cash Flow and Runway** (the composition of Slices 1–4, mirroring Slice 3's paid-invoice inflow). `_reject_invoice_managed`
was generalized to **`_reject_managed`**: `PATCH`/`DELETE /finance/transactions/{id}` on a `source="expense"` **or**
`source="invoice"` row is a 422. **Receipts** (PNG / JPEG / PDF, ≤ 10 MB) go through the storage backend; replace
deletes the old file and deleting the expense deletes the file. A **category summary** returns per-category totals +
1-dp percents. Migration `0043_finance_expenses` (1 new table; single alembic head; `origin/develop` re-checked, still
tops out at `0042`), 8 new routes, same RBAC as Slices 1–3. Full unit suite **1942 passed**; live e2e **63/63 passed**
(`e2e/test_expenses.py::test_finance_expenses_journey`, 39 new captures; no Resend-429 flake this run; asserts
cash 100M → 56M on four expenses, edit → 58M, delete → 78M, receipt files created/replaced/removed on disk); black /
isort / ruff / mypy clean. **Semantics called out in the FE guide:** an expense IS an outflow (refetch cash-flow +
runway after any write); **document once** — log a spend as an expense OR a manual transaction, never both, or it
double-counts; hide edit/delete on ledger rows with `source == "expense"` or `"invoice"`; money is minor units;
`category` is free text (case-sensitive grouping); summary `percent` is 1-dp rounded; `recurring` is a stored flag
only (**no scheduler**); `receipt_url` is a filesystem path on local storage vs an `https` URL on Cloudinary;
single-currency assumption (mixed currency **not** converted), `currency` not ISO-validated, **no idempotency key
on money POSTs (module-wide)**, concurrent-PATCH desync (no row lock), storage delete happens before the DB commit.
**Budgets (Slice 4b) are still open**, as are Slices 5 and 6. SOP: `docs/sop/2026-09-30-finance-slice4a.md`. FE guide:
`docs/fe-integration-guide-finance-expenses.md` (new; every body pasted from the captures, unit-only and source-only
claims labelled).
**Module tally unchanged: 13 fully complete, 1 open (12 — Slices 1–3 and 4a of 6 done; 4b Budgets, 5, 6 open), 12 not
started.**

_Previously: 2026-09-30 · **Module 12 (Finance Hub) Slice 3 of 6 (Invoices) shipped, on branch
`feat/module-12-finance-slice3` (off `develop` at `bb9ef1e`; not yet merged, no PR opened yet).** Slice 3 adds an
`invoices` table (server-computed subtotal / tax / total in integer minor units with half-up rounding — a
client-supplied total is ignored; `INV-<year>-<NNN>` numbering with SAVEPOINT retry; `terms` `net_15` /
`net_30` / `due_on_receipt`), **8 endpoints under `/finance/invoices`** (create draft, list `?status=`, get,
`PATCH`, `send`, `mark-paid`, `mark-unpaid`, `DELETE`), a **draft → sent → paid lifecycle with a DERIVED
`overdue` status** (sent + `due_on` < today, never stored, not settable), an **idempotent mark-paid inflow**
(row-locked; `source="invoice"`) with an **exact mark-unpaid reversal** that also refreshes the Slice 2
runway alert + `money.runway_live` signal — so **paying an invoice moves Cash Flow and Runway** (the
composition of Slices 1–3) — an **invoice-managed-transaction guard** (`PATCH`/`DELETE` on a
`source="invoice"` ledger row is a 422 "unpay the invoice instead"), and the **`email.invoice_sent` worker
job** that emails the client via Resend (amounts in **major** units). Migration `0042_finance_invoices`
(1 new table; single alembic head), 8 new routes (**191 operations** in the OpenAPI schema now), same RBAC as
Slices 1–2. Full unit suite **1725 passed** (+93); live e2e **61/61 passed**
(`e2e/test_invoices.py::test_finance_invoices_journey`, 40 new captures; no Resend-429 flake this run; the
journey uses the file email backend and proves the delivered email live); black / isort / ruff / mypy clean.
**Semantics called out in the FE guide:** totals are server-computed (builder numbers advisory); `overdue`
is derived — the FE must never PATCH a status; hide edit/delete on ledger rows with `source == "invoice"`;
money is minor units in the API but the client email shows major units; send is async/best-effort; "Download
PDF" is FE-only; single-currency assumption (mixed currency **not** converted), `currency` not ISO-validated,
and the reminder/overdue **scheduler is deferred** (`auto_remind` is a stored flag only). SOP:
`docs/sop/2026-09-29-finance-slice3.md`. FE guide: `docs/fe-integration-guide-finance-invoices.md` (new; every
body pasted from the captures, unit-only claims and the DB-backdated overdue proof labelled).
**Module tally unchanged: 13 fully complete, 1 open (12 — Slices 1–3 of 6 done), 12 not started.**
_The "Health at a glance" counters below were last hand-reconciled at Module 08 and have drifted; only the
figures quoted in this paragraph were re-measured this pass._

_Previously: 2026-09-29 · **Module 12 (Finance Hub) Slice 2 of 6 (Runway & Scenarios) shipped, on branch
`feat/module-12-finance-slice2` (off `develop` at `b973548`; not yet merged, no PR opened yet).** Slice 2 adds a
`finance_runway_settings` row per workspace (3 editable assumptions — `mom_growth_percent`,
`hiring_spend_minor`, `one_off_costs_minor` — plus the alert dedup state), **`GET /finance/runway` +
`PUT /finance/runway/assumptions`** (one call: `assumptions` + `baseline` + `horizon_months: 12` + three
scenarios `base`/`best`/`worst`, each with `runway_months`, `cash_out_date`, `avg_net_burn_minor` and a
12-point `by_month`; the PUT is partial and returns the same recomputed shape), the **`finance.runway.low`
event + in-app notification** (fires once per transition into low runway, recovery re-arms, in-app only,
shares the `_runway_is_low` predicate with Slice 1's `runway_low` flag), and an **informational,
non-scoring `money.runway_live` Health Score signal** (visible on `GET /health-score/dimensions/money`;
`value: 0` is ambiguous between cash-positive and out-of-cash, called out in the FE guide) — migration
`0040_finance_runway` (1 new table; single alembic head), 2 new routes (**183 operations** in the OpenAPI
schema now), same RBAC as Slice 1. Full unit suite **1632 passed**; live e2e **60/60 passed**
(`e2e/test_finance_runway.py::test_finance_runway_journey`, 21 new captures; no Resend-429 flake this run);
black / isort / ruff / mypy clean. **Semantics called out in the FE guide:** the Runway screen's hiring /
one-off inputs are ₦ **thousands** while the API is **kobo** (× / ÷ 100 000); scenario `runway_months` /
`cash_out_date` are `null` when the balance never reaches zero inside the 12-month horizon and `0.0` when
already out of cash; scenario runway differs from `GET /finance/cash-flow` runway (it applies the saved
assumptions). SOP: `docs/sop/2026-09-29-finance-slice2.md`. FE guide:
`docs/fe-integration-guide-finance-runway.md` (new; every body pasted from the captures, unit-only claims
labelled). **Module tally unchanged: 13 fully complete, 1 open (12 — Slices 1–2 of 6 done), 12 not started.**

_Previously: 2026-09-29 · **Module 12 (Finance Hub) Slice 1 of 6 (Cash Flow) shipped, on branch
`feat/module-12-finance-slice1` (off `develop`; not yet merged, no PR opened yet) — MODULE 12 IS NOW
OPEN.** Slice 1 adds a `transactions` ledger (`amount_minor` integer minor units + ISO `currency`;
`direction` wire values `in`/`out`, enums stored by value; `source` always `manual` this slice),
**transactions CRUD + inline categorize** (`POST/GET/PATCH/DELETE /finance/transactions`, filters
`uncategorized` / `category` / `direction` / `date_from` / `date_to`; negative or over-int32 amount and an
explicit `null` on a non-nullable PATCH field -> 422), and **`GET /finance/cash-flow`** (`cash_on_hand`,
`monthly_burn`, `monthly_revenue`, null-safe `runway_months`, `runway_low` danger flag, `currency`, and a
6-point zero-filled `by_month` series) — migration `0039_finance_transactions` (1 new table), a new
`app/services/finance/` package, 5 new routes behind `require_role(founder, team_member, accountant)`.
**FE cross-check:** the cash-flow read and money-in-minor-units are **FE-aligned**. Live e2e **59/59
passed** (`e2e/test_finance.py::test_finance_cash_flow_journey`, 5 new captures). **Semantics called out
in the FE guide:** `runway_months` is `null` both when not burning (healthy) and when out of cash while
burning (critical) — the FE must drive the danger banner from `runway_low`, never render null as
"healthy"; burn/revenue are a trailing-3-calendar-month average (÷ 3), so a startup younger than 3
months is diluted; future-dated transactions are excluded from the summary; multi-currency is **not
converted** (single-currency workspaces only). SOP: `docs/sop/2026-09-29-finance-slice1.md`. FE guide:
`docs/fe-integration-guide-finance-cashflow.md` (new; every success body pasted from the captures,
uncaptured shapes labelled). **Module 12 moves from not started to open: 13 modules fully complete, 1
open (12), 12 not started** (26 total; 09 Validation Hub is still with the junior, in review as PR #103).

_Previously: 2026-09-29 · **Module 10 (Marketing Hub) Slice 5 of 5 (Performance Analytics) shipped, on
branch `feat/module-10-marketing-slice5` (off Slice 4's merge, PR #105; not yet merged, no PR opened
yet) — MODULE 10 IS NOW FULLY COMPLETE, all 5 slices.** Slice 5 adds a `marketing_metrics` time-series
store (optional `channel` / `campaign_id` dimensions; new `MarketingMetricName` enum — `visits`,
`impressions`, `clicks`, `conversions`, `spend`; `spend`/`cac` in cents), **`POST /marketing/metrics`**
bulk ingestion (validated: enum/negative/int32-bounded `value`/foreign `campaign_id` -> 422, batch
capped at 1000), **`GET /marketing/analytics?range=7d|30d|90d`** (four widgets: `traffic_by_week`,
`cac_by_channel`, `funnel`, conversions-desc `leaderboard`; range-filtered SQL, UTC cutoff inclusive of
today, empty/zero-safe 1-dp percentage rates, tenant-scoped leaderboard join), and the **Overview
fills** — `top_channel_by_conversions`, `ai_content_ideas` and `active_campaigns` are now real values
instead of `null` — migration `0038_marketing_metrics` (1 new table), 2 new routes behind the existing
`require_role(founder, team_member)`. **FE cross-check:** the analytics read + Overview fills are
**FE-aligned**; ingestion has **no FE screen yet (API-first, provisional)**. Live e2e **58/58 passed**
(`e2e/test_marketing.py::test_marketing_analytics_journey`, 3 new captures). **Semantics called out in
the FE guide:** metrics are additive and the funnel sums all rows regardless of scope (ingesting the
same events at two scopes double-counts it — visible in the sample capture, `conversion_rate` 8.1);
`traffic_by_week` omits empty weeks (FE must gap-fill); ranges are the last N days inclusive of today
in UTC; the FE leaderboard reads `analytics.leaderboard`, not `campaign.metrics` (which stays `{}`).
SOP: `docs/sop/2026-09-29-marketing-slice5.md`. FE guide:
`docs/fe-integration-guide-marketing-analytics.md` (new; every success body pasted from the captures,
uncaptured shapes labelled). **Module 10 moves from open to fully complete: 13 modules fully complete,
0 open, 13 not started** (26 total; 09 Validation Hub is still with the junior, in review as PR #103).
Slice 4 (SEO Tools) has since merged (PR #105).

_Previously: 2026-09-29 · **Module 10 (Marketing Hub) Slice 4 of 5 (SEO Tools) shipped, on branch
`feat/module-10-marketing-slice4` (off Slice 3b's merge point, PR #104; not yet merged, no PR opened
yet):** four sub-features under `/marketing` — a **keyword tracker** (manual metrics; `volume` is a
string to match the FE `SEOKeyword` type), an **on-page checklist** (tracked pages carrying a fixed
8-item boolean checklist, merge-toggled, duplicate url per workspace -> 422 via SAVEPOINT), **brand
positioning** (1 record per workspace, server-composed `statement`, `null` when all parts blank), and
**AI content-gap suggestions** (new `content_gap` kind on `marketing_ai_generations`, worker
`ai.marketing.content_gap` grounded in tracked keywords, same `POST -> 202 -> poll` seam) — migration
`0037_seo_tools` (3 new tables), 13 new routes behind the existing `require_role(founder,
team_member)`. **FE cross-check:** keyword tracker + positioning are **FE-aligned** to the current
UI; the on-page checklist + content-gap have **no FE screen yet (build-ahead, shapes provisional)**
and are flagged as such in the FE guide. Live e2e **57/57 passed**
(`e2e/test_marketing.py::test_marketing_seo_journey`, 8 new captures). SOP:
`docs/sop/2026-09-29-marketing-slice4.md`. FE guide: `docs/fe-integration-guide-marketing-seo.md`
(new; every success body pasted from the captures, uncaptured shapes labelled). Slice 5
(Performance Analytics) remains planned. **Module 10 remains open (Slice 4 of 5 done): 12 modules
fully complete, 1 open, 13 not started — unchanged counts.**_

_Previously: 2026-09-28 · **Module 10 (Marketing Hub) Slice 3b of 5 shipped, on branch
`feat/module-10-marketing-slice3b` (off Slice 3a; not yet merged, no PR opened yet):** the second
half of the AI layer — an **AI channel-plan recommender** (standalone `objective` + `budget?` →
an 8-channel percentage split always summing to 100 + rationale, for the campaign wizard) and
**per-channel AI fit notes** (one LLM call → a fit note for all 8 channels, persisted onto the
channel rows and surfaced inline on `GET /marketing/channels`) — two new `kind` values
(`channel_plan`/`channel_fit`) on Slice 3a's `marketing_ai_generations` table, plus two nullable
columns on `marketing_channels` (migration `0036_channel_fit_notes`), 4 new `/marketing` endpoints
behind the same `require_role(founder, team_member)` dependency, same `POST -> 202 -> poll` async
pattern, metered via the same `llm_budget` guard. `normalize_channel_mix` guarantees the FE always
gets integers summing to exactly 100 (largest-remainder rounding, even-split fallback when nothing
valid — this is what the stub-provider capture actually exercises). Also closes a Slice 3a review
follow-up: `plan_week_schema()`'s `channel` field now enum-constrains to `ChannelKey`, so
`plan_week`'s `output.entries` is no longer silently empty under the stub provider. `Overview.
ai_content_ideas` stays deferred (design decision D5 — least-defined AI surface in the PRD); the
pre-existing `Overview.active_campaigns: null` gap (Slice 2 leftover) noted but out of scope here.
Slice 4 (SEO Tools) and Slice 5 (Performance Analytics) remain deferred. Per-task unit tests green
(60 passed on the focused `tests/api/` slice); live e2e **56/56 passed**
(`e2e/test_marketing.py::test_marketing_channel_ai_journey`, 5 new captures alongside Slices 1–3a's
19, plus a refreshed `plan_week_ready.json`). SOP: `docs/sop/2026-09-28-marketing-slice3b.md`. FE
guide: `docs/fe-integration-guide-marketing-channel-ai.md` (new, cross-references the Slice 1/2/3a
guides and `docs/fe-integration-guide-ai-status.md`); `docs/fe-integration-guide-marketing-copy.md`
updated for the now-populated `plan_week` capture. **Module 10 remains open (Slice 3b of 5 done):
12 modules fully complete, 1 open, 13 not started — unchanged counts.**_

_Previously: 2026-09-24 · **Module 10 (Marketing Hub) Slice 3a of 5 shipped, on branch
`feat/module-10-marketing-slice3a` (off Slice 2; not yet merged, no PR opened yet):** the first
half of the AI Content Assistant — AI **copy generation** (asset-type + tone-directed ad/social/
email copy, up to 3 variants) and AI **plan-week** (a proposed 7-day content calendar, up to 7
entries) — `marketing_ai_generations` table (migration `0035_marketing_ai_generations`,
kind-discriminated `copy`/`plan_week`), 5 new `/marketing` endpoints behind the same
`require_role(founder, team_member)` dependency Slices 1–2 built, both flows on the same
`POST -> 202 -> poll` async pattern every other AI feature in this API uses, metered via the
existing `llm_budget` guard (`error: "over_budget"` on exhaustion, same shape as every other AI
consumer). Copy truncates the model's variants to 3; plan-week drops any entry whose `channel`
isn't a valid `ChannelKey` — under the stub LLM provider this legitimately empties `plan_week`'s
`output.entries` (documented explicitly in the FE guide, not a bug; **resolved in Slice 3b**, see
above). Slice 3b (AI channel-plan recommender + fit notes), Slice 4 (SEO Tools), and Slice 5
(Performance Analytics) remain deferred to later slices. Unit **1490 passed**; live e2e **55/55
passed** (`e2e/test_marketing.py::test_marketing_ai_generation_journey`, 5 new captures alongside
Slices 1–2's 14). SOP: `docs/sop/2026-09-24-marketing-slice3a.md`. FE guide:
`docs/fe-integration-guide-marketing-copy.md` (new, cross-references the Slice 1/2 guides and
`docs/fe-integration-guide-ai-status.md`). **Module 10 remains open (Slice 3a of 5 done): 12
modules fully complete, 1 open, 13 not started — unchanged counts.**_

_Previously: 2026-09-24 · **Module 10 (Marketing Hub) Slice 2 of 5 shipped, on branch
`feat/module-10-marketing-slice2` (off Slice 1; not yet merged, no PR opened yet):** Campaigns +
Audience Segments — `campaigns`/`audience_segments`/`campaign_segments` tables (migration
`0034_campaigns_segments`), 11 new `/marketing` endpoints (6 segment + 5 campaign routes) behind
the same `require_role(founder, team_member)` dependency Slice 1 built, a guarded
`draft→active→paused/completed` campaign lifecycle (`_TRANSITIONS` table, illegal moves 422,
re-issuing the current status a silent no-op, the whole `PATCH` atomic — a reviewer-caught
partial-write gap was fixed in `79aae4d` during the build), `channel_mix` as `{ChannelKey: percent}`
against a cents `budget` (FE derives spend), and `marketing.campaign.launched`/`.completed`
events wired to in-app notifications via the existing Module 20 registry pattern (no email,
matching Slice 1's precedent). `metrics` stays `{}` until Slice 5; AI content generation, SEO
tools, and performance analytics remain deferred to Slices 3–5. Unit **1472 passed**; live e2e
**54/54 passed** (`e2e/test_marketing.py::test_marketing_campaigns_journey`, 7 new captures
alongside Slice 1's 7). SOP: `docs/sop/2026-09-24-marketing-slice2.md`. FE guide:
`docs/fe-integration-guide-marketing-campaigns.md` (new, cross-references Slice 1's calendar
guide). **Module 10 remains open (Slice 2 of 5 done): 12 modules fully complete, 1 open, 13 not
started — unchanged counts, Module 10 was already counted open since Slice 1.**_

_Previously: 2026-09-24 · **Module 10 (Marketing Hub) Slice 1 of 5 shipped, on branch
`feat/module-10-marketing-slice1` (not yet merged, no PR opened yet):** the Content Calendar +
Channels + Overview CRUD spine — `content_calendar`/`marketing_channels` tables (migration
`0033_marketing_calendar_channels`), 8 `/marketing` endpoints behind
`require_role(founder, team_member)`, a fixed 8-key lazy-seeded Channels board, and a
`marketing.post.published` event wired to an in-app notification via the existing Module 20
registry pattern. AI content generation, campaigns, SEO tools, and performance analytics are
explicitly deferred to Slices 2–5 (Overview's `active_campaigns`/`top_channel_by_conversions`/
`ai_content_ideas` stay `null` until each lands). Unit **1446 passed**; live e2e **53/53 passed**
(`e2e/test_marketing.py`, 7 captures). SOP: `docs/sop/2026-09-24-marketing-slice1.md`. FE guide:
`docs/fe-integration-guide-marketing-calendar.md` (new). **Module 10 moves from not-started to
open (in progress): 12 modules fully complete, 1 open, 13 not started.**_

_Previously: 2026-09-23 · **Two more Module-03-deferred AI consumers shipped, on branch
`feat/module-03-deferred-ai-upgrades` (not yet merged, no PR opened yet):** the Learning
Academy's (Module 17) shelf-level `recommendation_reason` on `GET /learning/recommendations`
(migration `0031_learning_recommendations`, `ai.learning.recommendations` worker) and the
Founder Journal's (Module 21) daily `prompt` on `GET /journal/prompts/today` (migration
`0032_journal_prompts`, `ai.journal.prompt` worker, grounded only in operational signals —
never journal content or mood). Both follow the same lazy-generate-then-upgrade pattern as the
dashboard briefing/mission-reason/health-recommendation/roadmap-rationale/onboarding-panel
upgrades already shipped under Module 03. **Module 03 itself has no remaining open follow-ups**
(unchanged by this pass — these two consumers live in Modules 17/21, not Module 03's own
section); this pass also fixed stale drift on the Module 17/21 checkboxes below (Module 21 had
never been flipped to `[x]` despite being merged and already counted complete in the Snapshot).
**Module 09 (Validation Hub) remains unstarted, still with the junior** — untouched by this
pass. SOP: `docs/sop/2026-09-23-deferred-ai-upgrades.md`. FE guides:
`docs/fe-integration-guide-learning-recommendations.md` (new),
`docs/fe-integration-guide-journal.md` (§1 extended). **Counts unchanged: 12 modules fully
complete, 0 open, 14 not started.**_

_Previously: 2026-09-21 · **Module 03 (AI Co-Founder)'s deferred infra follow-ups reconciled —
2 of 3 shipped, 1 dropped won't-do.** Merged (**PR #95**, commits `40996dd` →
`fa6f0cc`) — a per-workspace daily LLM token budget
(`llm_usage_daily` ledger + migration `0030`, `LLM_DAILY_TOKEN_BUDGET` config — default `15000`,
`≤0` = unlimited kill-switch — enforced via `metered_complete`/`metered_complete_json` across all 8
`ai.py` AI handlers + the business-plan generator, skip-and-keep-templated on over-budget) and a
new workspace-scoped `GET /ai/status` endpoint (today's token usage vs. budget, `over_budget`,
`resets_at`, recent failed AI-enrichment jobs). Of Slice 1's 3 named infra items: **✅ per-workspace
LLM budget/rate-limiting** is done (token-volume budgeting; call-*rate* limiting specifically was
not built — see the SOP Follow-ups) and **✅ the enrichment-status signal** is done (workspace-level
via `/ai/status`; not a per-field/per-record marker — see the SOP Follow-ups). The third,
a non-OpenAI/Anthropic `LLMClient` provider implementation, is **dropped won't-do (OpenAI-only,
2026-09-21)** — a scope decision, not a build. **Module 03 now has no remaining open follow-ups.**
SOP: `docs/sop/2026-09-21-llm-budget-ai-status.md`. FE guide:
`docs/fe-integration-guide-ai-status.md`. **Counts unchanged (Module 03 was already complete): 12
modules fully complete, 0 open, 14 not started.**_

_Previously: 2026-09-21 · **Module 03 (AI Co-Founder) marked COMPLETE** — owner decision. All
seven build slices (PR #72, #77, #81, #83, #87, #90, #92) and all six AI consumers (assessment
narrative, canvas/records `ai_fill`, mission reason + health recommendations, dashboard briefing,
roadmap rationale, onboarding panel), plus the LLM seam itself, are shipped. The three items Slice
1's Deferred list still carries **unbuilt** — a non-OpenAI/Anthropic `LLMClient` provider
implementation, per-workspace LLM budget/rate limiting, and a structured "AI enrichment failed /
still templated" signal for FE/operator — are, by owner decision, **scoped out of Module 03's
completion** and reclassified as non-blocking **deferred follow-ups**: still `- [ ]`, still listed
in the Module 03 section (Slice 1's Deferred bullet) and in the Snapshot below — not built, not
deleted, not checked off. **Counts: 12 modules fully complete, 0 open, 14 not started.**
Checklist-only reconcile — no code, migration, or test changed in this pass._

_Previously: 2026-09-21 · **Module 03 (AI Co-Founder) Onboarding AI Panel** shipped on branch
`feat/onboarding-ai-panel` (7 tasks, migration `0029_startup_profile_ai_panel`), PR to `develop` to
follow — the sixth and last of six Module-03-deferred AI consumers now built, across the seventh
and final Module-03 build slice: completing the
founder's onboarding signals (industry + stage + goals, the last of which to land via `PATCH
/onboarding/state`) now writes a templated `StartupProfile.ai_panel` (nullable Text) **synchronously
in that same request**, then enqueues a new `ai.onboarding.panel` worker job that overwrites it with
LLM prose within seconds; `GET`/`PATCH /onboarding/state` both expose the current value flat under
`data.ai_panel` (no field-nesting asymmetry, unlike the assessment narrative). This is a **one-shot,
generate-once** trigger — once `ai_panel` is non-null it is never regenerated, even if the founder
later edits industry/stage/goals (a real, separate follow-up, not started here). As a same-branch
cleanup, the dead, never-consumed `app/platform/ai.py` (`AIPanel`/`StubAIPanel`) platform seam was
retired — zero consumers existed anywhere in the repo; its wording lives on as the new
`_templated_panel()` helper. Proven live end to end (`e2e/test_onboarding_ai_panel.py`, 2 captures):
sign up → complete the three signals (templated `ai_panel` asserted, NOT `[stub-llm]`) →
in-process worker drain → `GET /onboarding/state` (AI-authored `[stub-llm]` `ai_panel` asserted),
over real HTTP (51 e2e passed total, no regression). **This closes the Module-03 AI-consumer set —
all six named consumers (assessment narrative, canvas/records `ai_fill`, mission reason + health
recommendations, dashboard briefing, roadmap rationale, onboarding panel) are now shipped, across
seven build slices.** At the time of this shipment, Module 03 itself remained open solely for
Slice 1's infra Deferred items. **Reconciled 2026-09-21 (see the banner above): the owner has since
scoped those 3 infra items (non-OpenAI/Anthropic provider implementation, per-workspace LLM
budget/rate limiting, a structured "AI enrichment failed / still templated" signal) out of Module
03's completion as non-blocking deferred follow-ups, and marked Module 03 COMPLETE. Current counts:
12 modules fully complete, 0 open, 14 not started — see Snapshot.** SOP:
`docs/sop/2026-09-21-onboarding-ai-panel.md`; FE guide (new, focused):
`docs/fe-integration-guide-onboarding-ai-panel.md`._

_Previously: 2026-09-21 · **Module 03 (AI Co-Founder) Roadmap Re-plan Rationale** shipped on
branch `feat/roadmap-replan-rationale` (7 tasks, migration `0028_roadmap_replan_rationale`), merged
(PR #90) — the fifth of six Module-03-deferred AI consumers now built: applying a
roadmap re-plan (`POST /replan/apply`) now writes a holistic, AI-authored `rationale` onto the new
`RoadmapReplan.rationale` column (nullable Text) — a **templated fallback written synchronously**
(so `apply`'s response never has to wait on the LLM) that a new `ai.roadmap.rationale` worker job
then overwrites with LLM prose within seconds; `GET /replan/history` exposes the current value on
every row (`null` for any pre-existing row, no backfill). **`apply`'s `rationale` is always the
templated value, never AI-authored** — the FE must re-fetch `GET /replan/history` to see the
upgrade; this nuance is called out explicitly in the FE guide. Uses the free-text `complete()`
seam (Slice 1), not the structured `complete_json` mode (Slice 2) — a holistic rationale is prose,
not typed fields, same choice §08.11's plan generator made. As a same-branch cleanup, the dead
`roadmap.replan` job enqueued at assessment-complete (no handler was ever registered for it) was
also removed; assessment completion still enqueues `ai.assessment.narrative` and
`ai.health.recommendations`. Proven live end to end (`e2e/test_roadmap_replan_rationale.py`, 2
captures): force a slip → preview → apply (templated `rationale` asserted) → in-process worker
drain → `GET /replan/history` (AI-authored `[stub-llm]` `rationale` asserted), over real HTTP (50
e2e passed total, no regression; 1,311 unit passed; single alembic head, no migration drift).
**This does NOT complete Module 03**: only one Module-03-deferred AI consumer remains unbuilt —
**the onboarding AI panel**. **Counts unchanged: still 11 modules fully complete, 1 open (03), 14
not started.** SOP: `docs/sop/2026-09-21-roadmap-replan-rationale.md`; FE guide (extended):
`docs/fe-integration-guide-roadmap.md` (§9)._

_Previously: 2026-09-19 · **Module 03 (AI Co-Founder) Dashboard AI Briefing** shipped on
branch `feat/dashboard-ai-briefing` (5 tasks, migration `0027_daily_briefings`), PR to `develop`
to follow — the third of five Module-03-deferred AI consumers now built: the dashboard's
`briefing`/`risks`/`opportunities` panel (previously permanently static — see Module 02's own
SOP) is now backed by a new `daily_briefings` table, lazily generated on the first
`GET /dashboard/summary` read of the day for a founder who has completed the kickoff assessment
— `status: "generating"` immediately (a placeholder row + enqueued job), `status: "ready"` once
the new `ai.dashboard.briefing` worker job writes AI-authored text via the existing
`complete_json` structured-output method. A founder who hasn't completed the kickoff assessment
still sees the original static `"empty"` shape, byte-for-byte unchanged. Proven live end to end
(`e2e/test_dashboard_ai_briefing.py`, 2 captures): enqueue → in-process worker drain → structured
LLM (stub) call → persisted `ready` row, over real HTTP (49 e2e passed total, no regression) —
this run also fixed a stale assertion in the pre-existing `e2e/test_dashboard.py` journey (a
just-assessed founder's first summary read now shows `briefing.status: "generating"`, not
`"empty"`, immediately). **This does NOT complete Module 03**: only two Module-03-deferred AI
consumers remain unbuilt — **the onboarding AI panel and the roadmap replan rationale**. **Counts
unchanged: still 11 modules fully complete, 1 open (03), 14 not started.** SOP:
`docs/sop/2026-09-19-dashboard-ai-briefing.md`; FE guide (extended):
`docs/fe-integration-guide-dashboard.md`._

_Previously: 2026-09-19 · **Module 03 (AI Co-Founder) Slice 4 (Mission Reason + Health
Recommendation AI Upgrade)** (7 tasks, no migration, merged — PR #83) — two more
Module-03-deferred AI consumers upgraded from templated/catalog text to LLM-authored text, on the
same async-upgrade pattern Slices 1–3 established: **today's mission's per-task `reason` line**
(Module 04) now gets rewritten by a new `ai.mission.reason` job enqueued whenever
`get_or_generate_today` generates a non-empty mission (gated on task count via a small
`_enqueue_mission_reason` helper, so the weekends-off empty mission enqueues nothing), and **each
health-score recommendation's `body`** (Module 06) now gets rewritten by a new
`ai.health.recommendations` job enqueued at the end of every `recompute_health_score` call — made
idempotent (and free of any LLM call at all once nothing is left to do) by a guard that only
touches `pending` rows whose `body` still equals the catalog default. Both jobs re-use Slice 2's
`complete_json` structured-output method; no new LLM capability, no migration (both fields are
pre-existing columns). Proven live end to end (`e2e/test_mission_reason.py`,
`e2e/test_health_recommendations_ai.py`): enqueue → in-process worker drain → structured LLM
(stub) call → persisted overwrite, over real HTTP (48 e2e passed total, no regression). Along the
way, live testing corrected two things the design/plan text had wrong: the mission endpoint is
`/api/v1/missions/today` (plural), and health recommendations actually materialize via
`GET /health-score`'s lazy-on-read fallback, not (reliably) the assessment-complete request itself
— a pre-existing autoflush-timing quirk in `complete_assessment`, now documented inline in both FE
guides and flagged as a follow-up, not fixed by this slice. **This does NOT complete Module 03**:
the dashboard AI briefing, onboarding AI panel, and roadmap replan rationale (the other three
Module-03-deferred AI consumers) remain unbuilt. **Counts unchanged: still 11 modules fully
complete, 1 open (03), 14 not started.** SOP: `docs/sop/2026-09-19-mission-health-ai.md`; FE
guides (extended): `docs/fe-integration-guide-mission.md`,
`docs/fe-integration-guide-health-score.md`._

_Previously: 2026-09-19 · **Module 03 (AI Co-Founder) Slice 3 (Typed Records AI Fill) MERGED
(PR #81)** (3 tasks, no migration) — a real
worker for `business.{kind}.ai_fill` (persona/revenue_stream/competitor/pricing), the job Module 08
Slice 2 has enqueued since it shipped, with no worker ever claiming it — **the last ai_fill job type
left unconsumed** now drafts up to 3 records for a kind that's completely EMPTY, via one
`complete_json` call constrained to a strict per-kind JSON Schema derived from the existing
`RECORD_SCHEMAS` Pydantic registry (`map_x`/`map_y` intentionally omitted from `competitor`), each
drafted record validated (and skipped, not failed, on a bad one) through the same `create_record`
path a manual `POST /{kind}` already uses. Required making `StubLLMClient._stub_value` genuinely
recursive (Slice 2's version only handled one level, enough for canvases' flat shape but not
records' nested `{records: [{...}]}` shape) — existing flat canvas stub behavior is unchanged and
pinned by a new regression test. Proven live end to end (`e2e/test_records_ai_fill.py`): enqueue →
in-process worker drain → structured LLM (stub) call → validated `create_record` write → `GET
/personas` shows a stub-drafted record at `data.records[0].data.name`. This does NOT complete
Module 03 or Module 08 — it closes the last unconsumed ai-fill job, but the mission reason line,
health-score recommendations, dashboard AI briefing, onboarding AI panel, and roadmap replan
rationale (all Module 03 consumers) remain unbuilt, and there's no top-up/regenerate mode for a kind
that already has some records. **Counts unchanged: still 11 modules fully complete, 1 open (03), 14
not started.** SOP: `docs/sop/2026-09-19-records-ai-fill.md`; FE guide (extended):
`docs/fe-integration-guide-ai-canvas-fill.md` (§5)._

_Previously: 2026-09-19 · **§08.11 AI Business Plan Generator MERGED (PR #79) — MODULE 08
(BUSINESS BUILDER) IS NOW FULLY COMPLETE, all 4 slices** (
5 tasks, migration `0026_business_plans`) — the multi-section generator Module 08 Slice 3 flagged as
"the ONLY Module 08 PRD sub-screen not yet shippable" is now real: a `business_plans` entity
(`generating`/`complete`/`failed`) + `POST /business-builder/plan/generate` (editor, 202, enqueues
`business.plan.generate`) + `GET /business-builder/plan` (member, latest plan status +
`document_id`). The worker handler calls Module 03 Slice 1's free-text LLM seam directly
(`get_llm_client().complete(...)`, NOT Slice 2's `complete_json` — a plan section is prose, not a
fixed schema), one call per one of 10 fixed `PLAN_SECTIONS`, each built
from a PII-free context gatherer over the startup's profile/canvases/records/assessment/roadmap),
then stores the assembled `{heading, body}` sections as a Module 18 `Document`
(`kind=business_plan`, `ai_generated=True`) and links `business_plans.document_id`, publishing
`business.plan.generated` (maps to the existing `business` notification category — no new category
needed). Proven live end to end (`e2e/test_business_plan.py`): enqueue → in-process worker drain →
10 sequential LLM (stub) calls → `create_document` → `GET /plan` shows `status: "complete"` +
`document_id` → `GET /documents/{id}` returns all 10 sections with stub bodies. This was the last
open item in Module 08 and the last PRD sub-screen dependency-blocked on Module 03 — **11 modules
now FULLY complete on `develop`-equivalent scope; only 1 remains open (03, itself now only blocked
on the still-unbuilt typed-record `ai_fill` worker and the other pre-Module-03 AI consumers, not on
any Business Builder scope)**. SOP: `docs/sop/2026-09-19-ai-business-plan-generator.md`; FE guide:
`docs/fe-integration-guide-ai-business-plan.md`. Merged to `develop` via PR #79._

_Previously: 2026-09-19 · **Module 03 (AI Co-Founder) Slice 2 (Structured Output + Canvas AI
Fill) is now MERGED** (PR #77, no migration) — a structured
(JSON-Schema-constrained) output mode on the LLM seam (`complete_json`, alongside Slice 1's
free-text `complete`) plus its first real consumer: `business.canvas.ai_fill` — the job Module 08
Slice 1 has enqueued since it shipped, with no worker ever claiming it — now drafts a canvas's
EMPTY blocks via one schema-constrained LLM call (schema derived from the existing `CANVAS_BLOCKS`
registry), never overwriting a block the founder already filled. Proven live end to end
(`e2e/test_canvas_ai_fill.py`): enqueue → in-process worker drain → structured LLM (stub) call →
merged write → `GET /canvases/{type}` shows every previously-empty block filled, `version`
incremented, `completion.status: "complete"`. This keeps Module 03 **open** (the canvas-record
`ai_fill` jobs and Module 08's §08.11 generator itself both remain unbuilt) but **unblocks §08.11 on
the capability** — the structured-output mechanism it needs now exists and is proven against a real
consumer, not just designed. SOP: `docs/sop/2026-09-19-llm-structured-output-canvas-fill.md`; new FE
guide: `docs/fe-integration-guide-ai-canvas-fill.md`.

_Previously: 2026-09-19 · **Module 20 (Notifications) Slice 4 (Real-Time SSE) is now built —
MODULE 20 IS NOW FULLY COMPLETE, all 4 slices — MERGED** (Slice 4 Real-Time SSE = PR #74, no
migration) — a Redis pub/sub backplane (a SQLAlchemy `after_commit` listener publishes every
committed notification, covering every creating call path with zero other call-site changes) plus a
one-time-ticket-authed `GET /notifications/stream` SSE endpoint now deliver notification rows to an
open app the instant they're created, closing the "the FE must poll, there is no push" gap every
prior slice's FE guide called out. Proven live across two real OS processes, not just an in-process
fake (`e2e/test_notifications_realtime.py`): the TEST process commits a notification, which publishes
through Redis to the separate SERVER process's already-open stream. This moved Module 20 from "open,
one slice left" to **fully complete — 10 modules now FULLY complete on `develop`; only 2 remain open
(03, 08)**. SOP: `docs/sop/2026-09-19-notifications-realtime-sse.md`; FE guide:
`docs/fe-integration-guide-notifications-realtime.md` (cross-linked from the Slices 1–3 guide)._

---

## Snapshot (historical, as of 2026-09-19; superseded by _Snapshot 2026-11-18_ at the top)

> ⚠️ Everything in this section predates 2026-10-12 and is kept only as history. The current tally is the
> **Snapshot 2026-11-18** block at the top of this file.

**PRD module tally: 26 total** — **13 modules FULLY complete** (10 on `develop`: 01 Auth+Onboarding · 02 Dashboard · 04 Today's Mission · 05 Roadmap, all 3 slices · 06 Health Score · 07 Assessment · 17 Learning Academy (PR #59) · 18 Documents & Templates, all 4 slices · **20 Notifications, all 4 slices** · 21 Founder Journal; plus **08 Business Builder, all 4 slices — §08.11 AI Business Plan Generator now built on `feat/ai-business-plan-generator`, merged (PR #79)**; plus **10 Marketing Hub — all 5 slices, COMPLETE 2026-09-29 (Slice 1 Content Calendar + Channels + Overview CRUD spine, PR #100; Slice 2 Campaigns + Audience Segments, PR #101; Slice 3a AI copy generation + plan-week, PR #102; Slice 3b AI channel-plan recommender + fit notes, PR #104; Slice 4 SEO Tools, PR #105; Slice 5 Performance Analytics — metrics store + ingestion + analytics aggregation + Overview fills, migration `0038_marketing_metrics`, `feat/module-10-marketing-slice5`, PR pending) — see the Module 10 section below**; plus **03 AI Co-Founder — all 7 slices, 6 AI consumers + the LLM seam; PRs #72/#77/#81/#83/#87/#90/#92 — marked COMPLETE 2026-09-21 by owner decision (assessment narrative, canvas/records `ai_fill`, mission reason + health recommendations, dashboard briefing, roadmap rationale, onboarding panel); of the 3 infra items named since Slice 1, 2 shipped 2026-09-21, merged (PR #95) (per-workspace LLM token budget, workspace-level `GET /ai/status` enrichment-status endpoint) and the third (non-OpenAI/Anthropic `LLMClient` provider implementation) is dropped won't-do (OpenAI-only, 2026-09-21) — Module 03 has no remaining open follow-ups; see the Module 03 section below**) + the Foundation/Tenancy spine + the Resend email backend. **1 open** (12 Finance Hub — **Slices 1–3, 4a, 4b and 5 done — 6 of 6 in-scope slices BUILT; only the deferred Integrations/external-connectors work remains** (Slice 5 Financial Model on `feat/module-12-finance-slice5`, migration `0045_finance_model`, PR pending); earlier: Slices 1–3, 4a and 4b done (Cash Flow on `feat/module-12-finance-slice1`; Runway & Scenarios on `feat/module-12-finance-slice2`; Invoices on `feat/module-12-finance-slice3`; Expenses on `feat/module-12-finance-slice4a`, PR #111; Budgets on `feat/module-12-finance-slice4b`, PR pending); Integrations (external connectors) deferred; Module 10 was the previous open module and completed with Slice 5). **12 not started** (09 · 11 · 13–16 · 19 · 22–26) — of these, 09 Validation Hub is with the junior (handoff + issue #62), **in review as PR #103** (changes requested: rebase onto develop + migration renumber + 2 bug fixes).

| State | Count | Modules |
|---|---|---|
| ✅ Fully complete | 13 modules (+spine) | Foundation/Tenancy spine · Auth+Onboarding (01) · Founder Dashboard (02) · Today's Mission (04) · Roadmap (05, all 3 slices) · Health Score (06) · Assessment (07) · **Business Builder (08, all 4 slices — §08.11 AI Business Plan Generator; `feat/ai-business-plan-generator`, merged (PR #79))** · **AI Co-Founder (03)** — Slice 1 (LLM seam + assessment narrative, PR #72) + Slice 2 (structured output + `business.canvas.ai_fill` worker, PR #77) merged; Slice 3 (`business.{kind}.ai_fill` typed-records worker) merged (PR #81); Slice 4 (`ai.mission.reason` + `ai.health.recommendations` workers) merged (PR #83); Slice 5 (`ai.dashboard.briefing` worker + `daily_briefings` table, migration `0027`) merged (PR #87); Slice 6 (`ai.roadmap.rationale` worker + `roadmap_replans.rationale`, migration `0028`) merged (PR #90); Slice 7 (`ai.onboarding.panel` worker + `startup_profiles.ai_panel`, migration `0029`) merged (PR #92) — SOP `docs/sop/2026-09-21-onboarding-ai-panel.md` (Slice 7), `docs/sop/2026-09-21-roadmap-replan-rationale.md` (Slice 6), `docs/sop/2026-09-19-dashboard-ai-briefing.md` (Slice 5), `docs/sop/2026-09-19-mission-health-ai.md` (Slice 4), `docs/sop/2026-09-19-records-ai-fill.md` (Slice 3), `docs/sop/2026-09-19-llm-structured-output-canvas-fill.md` (Slice 2), `docs/sop/2026-09-19-llm-seam-assessment-narrative.md` (Slice 1). All six named Module-03 AI consumers are shipped, across seven build slices (§08.11 shipped directly on Slice 1's free-text seam) — **complete; of the 3 named infra items, 2 (per-workspace LLM budget + workspace-level `GET /ai/status`) shipped 2026-09-21, merged (PR #95) and the third (non-OpenAI provider impl) is dropped won't-do (OpenAI-only, 2026-09-21) — no remaining open follow-ups in the Module 03 section** · **Learning Academy (17; PR #59)** · **Documents & Templates (18, all 4 slices; PRs #48/#50/#53/#55)** · **Notifications (20, all 4 slices; PRs #58/#60/#71/#74)** · Founder Journal (21; PR #37) · **Marketing Hub (10, all 5 slices — MODULE 10 COMPLETE)** — Slice 1 Content Calendar + Channels + Overview CRUD spine (migration `0033_marketing_calendar_channels`, PR #100) + Slice 2 Campaigns + Audience Segments (`0034_campaigns_segments`, PR #101) + Slice 3a AI copy generation + plan-week (`0035_marketing_ai_generations`, PR #102) + Slice 3b AI channel-plan recommender + fit notes (`0036_channel_fit_notes`, PR #104) + Slice 4 SEO Tools (`0037_seo_tools`, PR #105) merged to `develop`; Slice 5 Performance Analytics (`0038_marketing_metrics`, `feat/module-10-marketing-slice5`) built, PR pending — SOPs `docs/sop/2026-09-24-marketing-slice{1,2,3a}.md` + `docs/sop/2026-09-28-marketing-slice3b.md` + `docs/sop/2026-09-29-marketing-slice{4,5}.md`, FE guides `docs/fe-integration-guide-marketing-{calendar,campaigns,copy,channel-ai,seo,analytics}.md`. Also merged: Resend email backend (PR #54; live+verified on staging). Core spine + Dashboard also on `main` (PR #38). |
| 🟡 Open (started, not finished) | 1 module | **Finance Hub (12)** — Slices 1–3, 4a and 4b done (Slice 1 Cash Flow: transactions ledger + CRUD/categorize + cash-flow summary, migration `0039_finance_transactions`, `feat/module-12-finance-slice1`; Slice 2 Runway & Scenarios: persisted assumptions + 3-scenario projection + `finance.runway.low` alert + informational `money.runway_live` signal, migration `0040_finance_runway`, `feat/module-12-finance-slice2`; Slice 3 Invoices: server-computed totals + `INV-<year>-<NNN>` numbering + draft→sent→paid lifecycle with derived `overdue` + idempotent paid-inflow into Cash Flow/Runway with exact reversal + client email, migration `0042_finance_invoices`, `feat/module-12-finance-slice3`; Slice 4a Expenses: 1:1 expense↔outflow with edit-sync/delete-reverse into Cash Flow/Runway + generalized managed-transaction guard (`source` expense/invoice → 422) + receipts via storage + category summary, migration `0043_finance_expenses`, `feat/module-12-finance-slice4a`, PR #111; Slice 4b Budgets: per-category monthly limits (BIGINT `limit_minor`) with actuals **derived on read from expenses** (`spent`/`variance`/`over_budget`/`percent_used`, expenses-only, exact category match) + draft-from-actuals + copy-last-month seeders (skip-existing, year rollover), migration `0044_finance_budgets`, `feat/module-12-finance-slice4b`, PR pending); Slice 5 Financial Model: async AI job (202 + poll) — LLM sets six bounded/validated assumptions, a deterministic integer engine computes P&L / cash flow / balance sheet with an exact balance invariant (paid-in-capital plug), actuals-seeded, over-budget → `failed`, XLSX export deferred, migration `0045_finance_model`, `feat/module-12-finance-slice5`, PR pending; the Integrations (external connectors) slice is deferred — **Module 12 is 6 of 6 in-scope slices BUILT**, see the Module 12 section below. SOPs `docs/sop/2026-09-29-finance-slice{1,2,3}.md` + `docs/sop/2026-09-30-finance-slice{4a,4b,5}.md`, FE guides `docs/fe-integration-guide-finance-{cashflow,runway,invoices,expenses,budgets,model}.md`. |
| ⬜ Not started | 12 modules | Validation Hub (09) · Sales Hub (11, slice A built, in review; see its section) · Legal & Compliance (13) · Funding Hub (14) · Investor Readiness (15) · Marketplace (16, slices A to D built; see its section) · Calendar & Milestones (19) · Analytics & Reports (22) · Team Collaboration (23) · Subscription & Billing (24, payment-provider-gated) · Admin Portal (25) · Super Admin Portal (26) |

**Health at a glance:** **132 endpoints** (directly counted from the OpenAPI schema's
path×method operations, `app.openapi()["paths"]` — 110 paths, 132 operations, **up from 108
paths/130 ops** — the two new §08.11 routes, `POST /business-builder/plan/generate` and
`GET /business-builder/plan`) · **1257 unit tests** (real Postgres, up from 1245) + **45 live E2E**
(up from 44) · **97.45% coverage** (floor 95; down fractionally from 97.46% — new lines added
without a 1:1 test-line ratio, still comfortably above floor) · black 26.5.1 / isort 6.1.0 / ruff
0.16.5 / mypy clean (directly re-run this pass — 3 pre-existing unformatted files fixed in this
pass, `app/services/business/plan_context.py` / `tests/services/business/test_plan_generation.py` /
`tests/worker/test_plan_handler.py`, all left unformatted by this slice's own Tasks 1–3, which only
ran `black`/`ruff` against their own touched files; `tests/worker/test_plan_handler.py` also had an
import-order violation fixed by `isort`) · pylint **9.89/10** (directly re-run this pass,
unchanged — no new pylint findings) · bandit clean, 0 findings (directly re-run this pass) · alembic
single head `0026_business_plans` (directly re-run this pass) · radon average complexity
**A (2.36)**, every module MI **A** · hadolint / actionlint / `trivy config` / checkov all exit 0 ·
`pip-audit` clean (1 documented ignore) · zero AI-attribution trailers.

_Note: the radon/hadolint/actionlint/`trivy config`/checkov/pip-audit figures above are carried
forward unchanged from the last full lint/security sweep (not re-run in this pass — this pass's own
CI reproduction covered black/isort/ruff/mypy/pylint/bandit/pytest+coverage/alembic heads/e2e, all
directly re-run and recorded above, per `.superpowers/sdd/2026-09-19-ai-business-plan-generator/
task-5-report.md`). `docker-compose.yml`/`docker-compose.prod.yml` gained no new service in this
pass — `business.plan.generate` runs inside the existing `worker` process (see this slice's SOP's
"Operate" section), so no new `trivy config`/checkov surface was added. Endpoint count and unit/e2e
test counts are freshly re-counted this pass (2026-09-19), not carried over._

---

## ✅ Foundation & Tenancy Spine — *shipped (PR #1)*

- [x] Error framework + exception handlers + standard response envelope
- [x] Typed SQLAlchemy `Base` + model mixins (UUID, timestamps)
- [x] Real Postgres test harness (per-test transaction rollback) + coverage gate
- [x] Tenancy spine models — `users`, `startups`, `startup_profiles`, `memberships`
- [x] RBAC + tenancy resolution — `require_role`, `require_workspace`, `X-Workspace-Id`
- [x] Real `get_current_user` dependency
- [x] Jobs table + `JobDispatcher` seam + `GET /jobs/{id}` endpoint
- [x] Rate limiting
- [x] Audit log + `write_audit` helper
- [x] Initial Alembic migration `0001_initial_schema`
- [x] Platform seams: `event_bus`, `job_dispatcher`, `EmailSender`, `Storage`, `AIPanel`

## ✅ Module 01 — Auth — *shipped (PR #2)*

- [x] Signup / verify email / resend verification
- [x] Login with lockout + MFA gate
- [x] Refresh-token session service (rotation + reuse-detection → family revocation)
- [x] Refresh / logout endpoints (dual-transport JWT: httpOnly cookie + Bearer)
- [x] Forgot / reset password
- [x] `GET /auth/me` identity endpoint
- [x] MFA service + TOTP setup/challenge endpoints
- [x] OAuth (Google/Apple) + SMS MFA — `501 FEATURE_NOT_ENABLED` seams
- [x] Auth tables migration `0002_auth_tables`
- [x] Live E2E auth verification
- [ ] _Deferred:_ OAuth real providers · SMS MFA real delivery (seams in place)

## ✅ Module 01.6 — Onboarding — *shipped (PR #3)*

- [x] `InvitationStatus` enum + `invitations` model + `assessment_pending` column
- [x] Migration `0003_onboarding`
- [x] Email-verified dependency + draft-workspace resolver (lazy-create)
- [x] `GET /onboarding/state`
- [x] `PATCH /onboarding/state` (per-step autosave + validation, steps 1–4)
- [x] `POST /onboarding/logo` (Storage seam, ≤2 MB, type-checked)
- [x] `POST /onboarding/invites` (founder-only, dedupe, invite email)
- [x] `POST /onboarding/complete` (gate + `roadmap.generate`/`healthscore.initialize` jobs + idempotent)
- [x] `GET /invitations/{token}` (public preview)
- [x] `POST /invitations/accept` (email-bound)
- [x] Live E2E onboarding journey + SOP
- [ ] _Deferred:_ ~~onboarding AI panel (Module 03)~~ now shipped via **Module 03 Slice 7**
      (`ai.onboarding.panel`, 2026-09-21 — templated instant value + AI-upgrade-second, one-shot on
      signals-complete — see that module's own section) · real notification delivery (Module 20)

## ✅ Module 01 — Auth & Onboarding PRD gaps (API) — *merged: #227 (`4d7526e0`, 2026-11-06, migration 0096), follow-ups #247 (`4f96a2a2`, 2026-11-13); Google sign-in #213 (`08b34faa`, 2026-11-02)*

Source: `cofoundaz/docs/checklist/auth-onboarding-prd-gaps.md` (build-order step 1). SOP `docs/sop/2026-11-05-auth-onboarding-gaps.md`; FE guide `docs/fe-integration-guide-auth-onboarding.md`.

- [x] Gap 1 + D-AUTH-2: lockout per (email, IP), per-email ceiling, same answer for unknown emails (Redis, hashed keys)
- [x] Gap 2 (body): `retry_after_seconds` + `Retry-After`, PRD sentence with minutes (FE shows it: FE PR)
- [x] Gap 3: a successful password reset lifts the lock (every IP)
- [x] Gap 4: per-route limits (sign-up, forgot, resend, login per IP; forgot and resend per email, silent)
  - [ ] Confirm proxy IP handling on staging (`FORWARDED_ALLOW_IPS`, nginx `X-Forwarded-For`): not checkable locally
- [x] Gap 6: onboarding input validation (website, phone, goals = eight PRD chips, name/text caps, blanks refused)
- [x] Gap 7: invite per-row results `{email, status, reason, message}`, invalid addresses never stored or emailed
- [x] Gap 8: MFA ticket survives a typo (5 tries, atomic cap, single-use claim, `MFA_TICKET_EXPIRED`) + per-account cap across tickets
- [x] Gap 11: no draft startup for members or pending invitees (`pending_invite`, 409 `ONBOARDING_NOT_FOR_INVITED`); "Founder & CEO" only for founders
- [x] Gap 12: verify-resend `{sent, retry_after}`
- [x] Gap 14: `accepted_terms` required, `terms_accepted_at` + `terms_version` stored (migration `0096`)
- [x] Gap 21: welcome email after commit, once; in-app "Your workspace is ready" notice (the event had no listener)
- [x] Gap 22: invite subject `{Founder} invited you to join {Startup} on Cofoundaz`, brand colours, password-changed notice
- [x] Gap 25: note only (access tokens outlive sign-out; in the FE guide)
- [x] D-AUTH-6 backend: `X-Auth-Mode: cookie` session mode, `refresh_token: null` in the body, CSRF guard on refresh and logout, `expires_in`
- [x] Opus review fixes (2026-11-05): reuse revocation committed, CSRF token-source order, atomic reservation, known-address exemption + /64, mail caps per (email, IP), decline-invitation endpoint, backup-code race, bcrypt on unknown emails
- [x] Refresh-token grace window (`REFRESH_GRACE_SECONDS`, default 20): the previous token is accepted once rotated, new equivalent pair, reuse after the window still revokes the family — 2026-11-13, `fix/auth-privacy-followups`
- [x] Google sign-up records consent: `start` takes `accepted_terms`; a new Google account without it is refused (`?error=terms_not_accepted`), nothing created; `terms_accepted_at` + `terms_version` stored — 2026-11-13 (FE: send `accepted_terms` from the sign-up Google button / handle the error)
- [x] Google sign-in + Calendar connect return to the FE that started them (stage vs www on one staging API): `Origin` at start, allow-listed against CORS + `APP_BASE_URL`, kept in server-side/signed state, re-checked at callback, else `APP_BASE_URL` — 2026-12-03, `fix/google-signin-return-origin`, SOP `docs/sop/2026-12-03-oauth-return-to-starting-fe.md`
  - [ ] Live check on stage after deploy (sign in with Google on stage, stay on stage)
  - [ ] Follow-up: Paystack return URLs (billing checkout/add card, marketplace booking) still use `APP_BASE_URL`
- [x] Live e2e journey + captures + SOP + FE guide
- [ ] FE PR (gaps 2, 5, 8, 9, 10, 12, 13, 15, 16, 18, 20, 23, 24; 17 and 19 after D-AUTH-5 / -7): not started
- [ ] Re-walk every control on merged develop, all roles, 1440 + 375
- [ ] Deferred: consent record for Google-created accounts; backfill stale "Founder & CEO" titles; drop unused `users.failed_login_count` / `locked_until`; gap 19 AI follow-up questions; industry list validation after Adebayo edits D-AUTH-7

## ✅ Module 07 — Startup Assessment — *shipped (PR #4)*

- [x] Question bank v1 (versioned, 11 questions × 5 dimensions)
- [x] Adaptive engine — `show_if` skip-logic grammar, server-driven next-question, per-type validation
- [x] Deterministic per-dimension 0–100 scoring (clamp + neutral-50) + templated narrative
- [x] Data model — `assessments` / `assessment_answers` / `assessment_results` + migration `0004`
- [x] `POST /assessments` (start/resume, savepoint+IntegrityError→resume)
- [x] `GET /assessments/{id}/next-question`
- [x] `POST /assessments/{id}/answers` (autosave, `ON CONFLICT` upsert)
- [x] `POST /assessments/{id}/complete` (atomic claim → score → side-effects)
- [x] `GET /assessments` · `GET /assessments/{id}` · `GET /assessments/compare`
- [x] Race-safety on all 3 write paths + concurrency tests
- [x] Live E2E adaptive journey + SOP
- [x] **PRD gaps (BE), branch `feat/assessment-prd`, 2026-10-20** — SOP `docs/sop/2026-10-20-assessment-prd.md`,
      FE guide `docs/fe-integration-guide-assessment-prd.md`, migration `0060_assessment_stage_at_time`
      (chains from `0058`; re-point if Legal's `0059` merges first)
  - [x] Row 5 (security, D-ASM-1): list / detail / compare gated to founder + team member, others 403
  - [x] Row 6 (security): `assessment.completed` to founders + team members minus completer; `assessment.quarterly.due` to founders only
  - [x] Row 7 (D-ASM-2): `progress {answered, remaining, pct}` on start / next-question / answers / in-progress list rows
  - [x] Row 8: `GET /assessments?status=in_progress|completed` (422 otherwise)
  - [x] Row 9 (D-ASM-4): `/complete` returns `health {score, previous_score, delta, dimensions[]}`
  - [x] Row 11: detail `answers` grouped by dimension with prompt, human label, `changed` / `changed_from`
  - [x] Row 12 (D-ASM-3): `assessments.stage_at_time` snapshot at completion, on list + detail
  - [x] Row 13: `meta.quarterly_due` (same rule as the cron) + quarterly notification CTA "Start re-assessment" with `href` `/assessment`
  - [ ] _Open:_ gap-list rows outside this slice (FE parts, rows not assigned here); wider notification-audience review: ~~non-assessment types still reach mentors~~ done for mission / briefing / finance / marketing in the Dashboard role-leaks fix (2026-10-20)
- [ ] _Deferred:_ AI-generated narrative (Modules 03/06) · ~~quarterly re-assessment cron~~ now
      fires via **Module 20 Slice 3** (`assessment.quarterly.due`, ≥ `QUARTERLY_REASSESS_DAYS`
      since the last completed assessment — see that module's own section)

## ✅ E2E Full-Coverage Pass — *shipped (PR #5)*

- [x] Close E2E gaps: logo upload · invite preview · assessment compare
- [x] Smoke openapi assertion covers all 34 endpoints

---

## ✅ Module 06 — Health Score — *shipped (PR #6, merged `0f8523c`)*

_Explainable 0–100 score · 5 dimension sub-scores · trend history · benchmarks · ranked recommendations._

**Design (brainstorming):**
- [x] Resolve computation/recompute model → **A: inline recompute + lazy-on-read, no worker**
- [x] Reconcile dimension naming → **keep internal keys `product/market/money/legal/team` (reuse `Dimension` enum); "Financial" is `money`'s display label only**
- [x] Signal-sourcing scope → **C: build `health_signals` now (assessment-derived), weights as static versioned config, defer `health_dimensions` table**
- [x] Pre-assessment state → **A: honest pending empty-state (no row until first assessment; `healthscore.initialize` still enqueued at onboarding-complete but stays unconsumed by design)**
- [x] Recommendations engine scope → **A: rule-based + persisted (`health_recommendations`, dedupe, never resurrect dismissed)**
- [x] Benchmarks scope → **A: honest empty-state with cohort-size gate (no aggregation pipeline built now)**
- [x] Band thresholds + weekly-delta / drop / record semantics — implemented in `app/services/health_score/config.py` + `scoring.py`
- [x] `healthscore.recalculate` stub replaced by the inline recompute at assessment-complete; `healthscore.initialize` (onboarding) intentionally left as an unconsumed stub — see `docs/sop/2026-08-19-health-score.md`
- [x] Spec written → self-review → user review gate → writing-plans (`.superpowers/sdd/2026-08-19-health-score/`)
- [x] Endpoints: `GET /health-score` · `/dimensions/{dim}` · `/history?range` · `/benchmarks` · `/recommendations` · `POST /recommendations/{id}/{accept,dismiss}`
- [x] Data model: `health_scores` · `health_score_history` · `health_signals` + `health_recommendations` + migration `0005`
- [x] Events: `healthscore.updated` · `healthscore.dropped` · `healthscore.record`
- [x] Live E2E + SOP + **FE integration guide (captured live)** — `e2e/test_health_score.py`, `docs/sop/2026-08-19-health-score.md`, `docs/fe-integration-guide-health-score.md`
- [ ] _Deferred:_ real benchmark cohort aggregation · async worker for the unconsumed stub jobs (Module 05) · ~~AI-generated recommendation bodies~~ now shipped via **Module 03 Slice 4**
      (`ai.health.recommendations`, 2026-09-19 — see that module's own section) — see SOP Follow-ups

---

## ✅ Module 05 — Roadmap — *complete, all 3 slices merged to `main` (Slice 3 via PR #16)*

_Decomposed in brainstorming: each slice = its own spec → plan → build → PR._

**Slice 1 — Core** — *✅ merged (PR #7, `5fef521`)*
- [x] Scope split + locked decisions (stage-only catalog · role-based access · generate honors job contract inline · derived progress/explicit status · inline+lazy)
- [x] Enums (`RoadmapStatus`, `TaskEffort`) + 5 models (`roadmaps`/`roadmap_phases`/`roadmap_milestones`/`roadmap_tasks`/`roadmap_task_dependencies`) + factories
- [x] Migration `0006_roadmap`
- [x] `require_roles(founder, team_member)` editor dep + tenancy resolvers
- [x] Template catalog + `generate_roadmap` (create-once `ON CONFLICT` + race test) + `roadmap.generated`
- [x] `recompute_milestone_progress` + `GET /roadmap` (tree serialize + lazy generate)
- [x] `POST /roadmap/generate` (202 job) + wire inline into `complete_onboarding` (retire stub)
- [x] Phases CRUD · Milestones CRUD (+ mark-complete transition event) · Tasks CRUD (+ progress recompute)
- [x] Live E2E + SOP + FE integration guide (captured live) — `e2e/test_roadmap.py`, `docs/sop/2026-08-21-roadmap-core.md`, `docs/fe-integration-guide-roadmap.md`
- [ ] _Deferred:_ ~~`roadmap.milestone.overdue` event + notifications~~ now fires via **Module 20
      Slice 3** (once per milestone, ever — no recurring re-nudge; see that module's own section) ·
      workspace-tz base date still deferred (Slice 3's scheduler uses one global `SCHEDULER_TIMEZONE`, not per-workspace)

**Slice 2 — Dependencies + Templates** — *✅ done, merged to `main`*
- [x] Scope + locked decisions (separate gallery catalog · apply = append + dedup by template id · write-time DFS cycle detection · duplicate-edge idempotent 200 · dedicated graph endpoint)
- [x] `GALLERY_TEMPLATES` static catalog (named, industry-tagged packs) + counts helper
- [x] Migration `0007_roadmap_applied_templates` (`applied_template_keys` JSONB on `roadmaps`)
- [x] `dependencies.py` — `would_create_cycle` (DFS reachability) + `add_dependency`
- [x] `POST`/`DELETE /roadmap/tasks/{id}/dependencies` (cycle → 409 `DEPENDENCY_CYCLE`, dup → idempotent 200)
- [x] `GET /roadmap/dependencies` graph + populate tree `depends_on`/`dependency_count`
- [x] `GET /roadmap/templates` gallery + `GET /roadmap/templates/{id}` preview
- [x] `POST /roadmap/templates/{id}/apply` (append + dedup + `roadmap.template.applied`)
- [x] Live E2E extension + SOP + FE integration guide update — `e2e/test_roadmap.py` (extended), `docs/sop/2026-08-22-roadmap-deps-templates.md`, `docs/fe-integration-guide-roadmap.md` (updated)
- [ ] _Deferred:_ `add_dependency`/`apply_template` no-row-lock race under concurrent double-calls (benign, same class as Slice 1's `_next_order`) · `roadmap.template.applied` has no consumer until Module 20

**Slice 3 — AI Re-plan** — *✅ done, merged to `main` (PR #16, Tasks 1–7)* — 2026-08-27
- [x] Scope + locked decisions (slip-and-cascade along dependency DAG · stateless preview + deterministic apply · `roadmap_replans` history table + milestone marker columns · templated reason v1 · `roadmap.replan` job stays an unconsumed stub)
- [x] Migration `0008_roadmap_replan` (`roadmap_replans` table + `last_replanned_at`/`last_replan_reason` on `roadmap_milestones`) + `RoadmapReplan` model
- [x] `detect_drift` + `compute_replan` cascade engine (`REPLAN_BUFFER_DAYS = 7`, milestone-precedence DAG, max-not-sum shift propagation, templated reason)
- [x] `apply_replan` (recompute-on-apply, stale `change_id` → skipped, markers + one history row + `roadmap.replanned` event)
- [x] `POST /roadmap/replan/preview` (member) + `POST /roadmap/replan/apply {change_ids[]}` (editor)
- [x] `GET /roadmap/replan/history` + tree `roadmap.drift.slipped_count` + per-milestone `replanned` marker
- [x] Live E2E (26 passed) + smoke surface — `e2e/test_roadmap_replan.py`
- [x] SOP + FE integration guide update + checklist reconcile — `docs/sop/2026-08-26-roadmap-replan.md`, `docs/fe-integration-guide-roadmap.md` (updated)
- [ ] _Deferred:_ ~~AI-authored rationale (Module 03)~~ now shipped via **Module 03 Slice 6**
      (`ai.roadmap.rationale`, 2026-09-21 — a holistic `rationale` field, not an upgrade of the
      per-change `reason` strings below, which remain templated — see that module's own section) ·
      notification on `roadmap.replanned` (Module 20) · `roadmap.replan` job's enqueue **removed**
      2026-09-21 (dead code — no handler was ever registered for it; see Module 03 Slice 6's SOP)
      · phase/task dates not shifted in v1 · `_milestone_precedence` unscoped query · `change_ids`
      not deduped on apply — see SOP Follow-ups

---

## ✅ Module 04 — Today's Mission — *shipped, merged to `main` (PR #17)*

_A daily 1–3 task mission generated lazily-on-read from the founder's roadmap · complete/snooze/reorder/reject · custom tasks · derived streak · history + weekly % · settings. Read-only against the roadmap; migration `0009`._

**Design (brainstorming) — locked decisions:**
- [x] Generation → **inline + lazy-on-read** (`GET /missions/today` generates today's mission if none exists; no cron/worker — 06:00 cron + push deferred to Module 20)
- [x] Roadmap link → **soft, unconstrained** `mission_tasks.roadmap_task_id` (nullable UUID, **no FK**) — mission is a snapshot, decoupled from roadmap tables
- [x] Streak → **derived, not stored** (consecutive completed days ending today/yesterday)
- [x] Reason line → **templated** v1 (`"From your '{milestone}' milestone."`); AI-authored
      rewrite now shipped via **Module 03 Slice 4** (`ai.mission.reason`, 2026-09-19 — templated
      text stays the permanent fallback — see that module's own section)
- [x] Spec → self-review → plan (7 TDD tasks) — `docs/superpowers/specs/2026-08-26-todays-mission-design.md`, `docs/superpowers/plans/2026-08-26-todays-mission.md`

**Build (subagent-driven, Tasks 1–7):**
- [x] Enums (`MissionStatus`, `MissionTaskStatus`) + 3 models (`missions`/`mission_tasks`/`mission_settings`) + factories
- [x] Migration `0009_mission` (sibling of `0008_roadmap_replan` off `0007`; merge revision reconciles later)
- [x] Generation service — `get_or_generate_today` (read-only roadmap selection + carry-forward snoozed + templated reasons) + derived `streak`
- [x] `GET /missions/today` (lazy-gen + `no_roadmap` empty-state + weekends-off empty mission + streak)
- [x] `GET`/`PATCH /missions/settings` (defaults lazily created · `mission_size` clamp 1–3 → 422)
- [x] `POST /missions/tasks` (custom task, appended) + `PATCH /missions/tasks/{id}` (complete/snooze/reorder/reject)
- [x] Events: `mission.task.completed` · `mission.completed` · `mission.streak.milestone` (7/30/100)
- [x] `GET /missions/history` (per-day completed/total + rolling weekly completion %)
- [x] Access: reads = any member (mentor incl.) · writes = founder/team_member (mentor → 403) · cross-workspace → uniform 404
- [x] Live E2E (`e2e/test_mission.py`, 6 captures) + smoke openapi surface (5 mission paths)
- [x] SOP + FE integration guide (captured live) + this checklist reconcile — `docs/sop/2026-08-26-todays-mission.md`, `docs/fe-integration-guide-mission.md`
- [ ] _Deferred:_ ~~06:00 cron generation~~ now fires via **Module 20 Slice 3** (`mission.ready`,
      pre-generates + notifies past `MISSION_GEN_HOUR` local — see that module's own section); push
      notification still deferred to Module 20 Slice 4 · ~~AI-authored reason line~~ now shipped
      via **Module 03 Slice 4** (`ai.mission.reason`, 2026-09-19 — see that module's own section) ·
      real `mission.*` event delivery (Module 20) · workspace-timezone base date

## ✅ Module 08 — Business Builder: PRD completion, BE (2026-10-19; FE in session `fe-bb-prd`; gap list `cofoundaz/docs/checklist/business-builder-prd-gaps.md`, 21 rows)
Slice (a), branch `feat/business-builder-prd-a`:
- [x] Canvas `updated_by`/`updated_at`; version snapshots per save (cap 50, sources manual/ai/suggestion/restore), list/detail/restore (D-BB-1), migration 0052
- [x] Export canvas/record list → Module 18 Document, 422 `NOTHING_TO_EXPORT` (D-BB-2)
- [x] Suggestions consultant-only (D-BB-3); founder-only notification "{name} suggested changes to {artifact}" + "Review suggestions"; plan notification PRD copy
- [x] Overview `updated_at` + Business Plan row; record `updated_by`; record `fields[].type` repr leak fixed
- [x] Fixed the Monday-only `test_streak_broken_by_gap` (pinned "today")
- SOP `docs/sop/2026-10-19-business-builder-prd-a.md` · guide `docs/fe-integration-guide-business-builder-prd.md`
Slice (b), branch `feat/business-builder-prd-b` (stacked on (a)):
- [x] Comments on canvases (per block via `anchor`) and records on `/team/comments`, migration 0053; canvas body carries `id`
- [x] Per-section AI assist, append-only + deduped (D-BB-4), result in the job
- [x] Mission & Vision "Give me 3 options" job (never writes)
- [x] Personas from validation notes (no interviewee names in prompts; 422 `NO_VALIDATION_DATA`; append + dedupe by name)
- [x] Pricing AI advisor (WTP questions, model, tiers; merges competitor-record prices; advice only)
- SOP `docs/sop/2026-10-19-business-builder-prd-b.md` · guide `docs/fe-integration-guide-business-builder-prd.md` §9-15
Slice (c), branch `feat/business-builder-prd-c` (stacked on (b)):
- [x] Plan options (audience/length), readiness checklist, draft-missing, live stage progress, failed state (over budget / last-attempt failure), regenerate one section; migration 0054
- [x] Revenue projection; "Send to financial model" → Finance 3-statement model starting revenue when there are no actuals (D-BB-5 revised), `revenue_source` in model assumptions
- [x] Value Proposition fit-lines (`meta.fit_links`, text-matched, pruned on read)
- SOP `docs/sop/2026-10-19-business-builder-prd-c.md` · guide `docs/fe-integration-guide-business-builder-prd.md` §16-19

## 🟡 Module 10 — Marketing Hub: PRD completion, BE (2026-10-20; gap list `cofoundaz/docs/checklist/marketing-prd-gaps.md`, 35 rows; decisions D-MKT-1 full TM access, D-MKT-8 no external integrations)
Slice (a), branch `claude/feat-marketing-prd-a` (PR #156):
- [x] Scheduler flips due `scheduled` posts to `published` (status only), `marketing.post.published` + "Scheduled post published" / "Post published" copy (rows 3, 34)
- [x] Notification CTA "See results" + `data.href` deep links (row 4 BE)
- [x] Campaign list stats (CTR / conversion) in `metrics`, `GET /campaigns/{id}/performance` (rows 6, 7)
- [x] `campaign_id` on posts and copy generations + filters (row 8)
- [x] Metric list / delete, one scope per point, CAC by channel attributed by `channel_mix` and labelled estimated (rows 26, 27, D-MKT-7)
- [x] Interim CSV export (row 25, D-MKT-6)
- [x] Marketing-scoped post media (rows 2, 13), migration 0061
- SOP `docs/sop/2026-10-20-marketing-prd-a.md` · guide `docs/fe-integration-guide-marketing-prd.md`
Slice (b), branch `claude/feat-marketing-prd-b` (stacked on (a); PR #157):
- [x] AI context (Business Builder, personas, positioning, segments, channel fit) in all marketing prompts, placeholder ban with one retry (row 16)
- [x] Copy Refine (new linked generation) + platform length limits with `lengths` / `over_limit` (rows 17, 18, D-MKT-3)
- [x] Channel `fit_level` + `stats_30d` (row 20); channel auto-status Not started to Testing on launch (row 21, D-MKT-4)
- [x] Weekly campaign readout job (numbers-only prompt) + "Campaign performance summary ready" notification (row 5)
- [x] Keyword `source` / `metrics_updated_at` (row 22); segment definition validation + attributes route (row 24, D-MKT-5); one channel per post kept and tested (row 12, D-MKT-2)
- [ ] Real-model capture of the AI parts (no key in the build session; stub-model e2e only), see the SOP
- SOP `docs/sop/2026-10-20-marketing-prd-b.md` · guide `docs/fe-integration-guide-marketing-prd.md` §7-14

## 🟡 Module 11 — Sales Hub (2026-10-21; spec `wt-sales-design/docs/superpowers/specs/2026-10-21-sales-design.md`, plan `docs/superpowers/plans/2026-10-21-sales-crm-core.md`; decisions D-SAL-1..10)
**Status 2026-11-18: slices A (#165), B (#172) and C (#166) are merged; hand re-walk on develop done 2026-10-24 (FE repo `buildout-status.md`). Items below still marked "PR merged"/"awaiting" were written at build time. Extras deferred 2026-11-13: see _Deferred follow-ups_.**

Slice A (BE, CRM core), branch `feature/sales-crm-core` — merged (#165):
- [x] Migration `0063_sales_crm_core` (8 tables), enums, `SALES_ROLES` = founder + team member (D-SAL-2)
- [x] Settings (`stall_days` 3-90, default 14) and editable pipeline stages: lazy seed, max 10, one won + one lost, soft delete only when empty (D-SAL-4)
- [x] Accounts + contacts CRUD (http/https websites only, owners must be active members)
- [x] Leads CRUD, two-step CSV import (Redis preview, duplicates + invalid rows reported), "Make it a deal" convert (D-SAL-6)
- [x] Deals + stage moves + stage history; lost needs a reason, reopen clears closed fields (kobo, NGN)
- [x] Activities CRUD (call / email / meeting / note), activity bumps the deal stall clock
- [x] Stall scheduler + `sales.deal.stalled` and `sales.deal.won` (once per deal per day) notifications, founders + team members only (D-SAL-7)
- [x] Overview (pipeline, weighted forecast, win rate), live Dashboard `pipeline` KPI, ⌘K search (deals, accounts, contacts, leads), activity-feed rows
- [x] Permission sweep over the route table (mentor etc. 403); mentor 403 verified live
- [x] Live e2e `e2e/test_sales_a.py` (66 captures in `e2e/_captures/sales_a/`)
- [x] SOP `docs/sop/2026-10-21-sales-crm-core.md` · FE guide `docs/fe-integration-guide-sales-crm.md`
- [x] Opus review of the permission sweep and the stall scheduler; PR merged to `develop` (#165)
Planned:
- [ ] **FE-A**: Pipeline board, deal drawer, stage editor, Leads (+ CSV import), Accounts (+ account page, contact drawer, timeline)
- [x] **Slice B (BE)**, branch `feature/sales-sequences` (2026-10-22), **built, awaiting review and merge**: sequences (1 to 10 steps, merge tags validated at save), enrollments (skip reasons, manual Mark replied / Stop, stop-on-stage-change, lead convert follows), real sending from a **cPanel mailbox over SMTP** (D-SAL-1, not Resend), IMAP bounce poller (idempotent by UIDVALIDITY+UID ledger), signed public unsubscribe + List-Unsubscribe headers, workspace suppression list enforced at send time, at-most-once sends (reservation row + `SKIP LOCKED` + lease), exact caps (hourly 30 global, 100/workspace/day, 1/recipient/day via advisory lock + ledger count), bounce-rate auto-pause + founder notification + resume, "Write with AI" step drafts, deal follow-up draft + one-time send; "not configured" state (no 500); migration `0068_sales_sequences` (**re-chain onto Finance `0067` before merge**); live e2e `e2e/test_sales_b.py`; SOP `docs/sop/2026-10-22-sales-sequences.md` · FE guide `docs/fe-integration-guide-sales-sequences.md`
  - [ ] **Not verified live:** delivery through the real cPanel mailbox and reading real bounce mail over IMAP (needs the `SALES_OUTREACH_*` env on staging: one test send, one send to a dead address)
  - [ ] Opus review of unsubscribe signing, locking and caps; PR merged to `develop`
  - [ ] **Deferred 2026-11-13:** Complaint-based auto-pause / ARF reports (no complaint feed on a plain mailbox)
  - [ ] **Deferred 2026-11-13:** Send windows (business hours / weekdays): not in the spec, not enforced
- [x] **Slice C (BE)**, branch `feature/sales-coach-analytics` (2026-10-21), **built, awaiting review and merge**: role-play coach (co-founder chat protocol: 202 + `generating` + poll, 409 while replying), end-session scorecard job (discovery / objection handling / next-step close, each /10 + feedback), call prep job (one in flight per deal, regenerate), `GET /sales/analytics` (funnel by stage position, avg cycle days, win/loss reasons, activity leaderboard, 12-month closed-won revenue); migration `0064_sales_coach` (3 tables; rechain if Finance's `0064` merges first); live e2e `e2e/test_sales_c.py` (36 captures, stub LLM); SOP `docs/sop/2026-10-21-sales-coach-analytics.md` · FE guide `docs/fe-integration-guide-sales-coach-analytics.md`
  - [ ] Real-model walk (buyer realism, scorecard calibration, latency): stub only so far
- [ ] **FE-BC**: Sequences, Coach, Analytics, unsubscribe page
- [ ] **Deferred 2026-11-13:** Health Score sales signal (D-SAL-10, follow-up; needs per-stage targets)
- [ ] **Deferred 2026-11-13:** CSV import honours the mapped `source` column (today every imported lead is `csv`)

## ✅ Module 05 — Roadmap: PRD completion (2026-10-18, branch `feat/roadmap-prd`)
- [x] `POST /roadmap/milestones/{id}/breakdown` AI job (append 3-5 tasks, 409 while running, result in the job)
- [x] `GET /team/members`; `/team/comments` thread (create/list/edit/delete/resolve, mentions → notification), migration 0051
- [x] "Milestone due soon" scheduler + PRD overdue copy; dev uvicorn graceful-shutdown cap (SSE reload hang)
- SOP `docs/sop/2026-10-18-roadmap-prd.md` · guide `docs/fe-integration-guide-roadmap-prd.md`

## ✅ Module 06 — Health Score: live signals, PRD completion (2026-10-18, branch `feat/health-live-signals`)
- [x] Live-signal engine (10 signals, stage targets, blend with assessment, 14-day ramp), contributions in points
- [x] Triggers: events (15-min throttle), finance writes (immediate), stale-on-read, nightly pass
- [x] Live recommendations with `href`; AI rewrite only on new recs; real sparklines; PRD summary; drill-down target + link
- [x] History `365d` + `/history/markers`; real benchmark percentiles; PRD drop/record notifications
- [x] Fixed: refresh-on-read was rolled back; `updated_at` never advanced on upsert
- SOP `docs/sop/2026-10-18-health-live-signals.md` · guide `docs/fe-integration-guide-health-live.md`

## ✅ Module 04 — Today's Mission: PRD completion (2026-10-18, branch `feat/mission-prd`)
- [x] Delivery time drives per-workspace generation + `mission.ready` (PRD copy, first-task body, not on rest days)
- [x] `GET /missions/upcoming` (7-day projection) + `PUT /missions/upcoming/order` (`mission_rank`, migration 0050)
- [x] `GET /missions/completed` (cursor log); history `current_streak`/`best_streak`; rest days don't break streaks
- [x] Task `milestone` chip; today `empty_reason` + `assigned_to_me`; streak-milestone PRD copy
- SOP `docs/sop/2026-10-18-mission-prd.md` · guide `docs/fe-integration-guide-mission-prd.md`

## 🟡 Staging signup 500: unverified Resend domain (2026-10-21, branch `fix/staging-signup-500`)

Staging CD has been red since #152: signup returned 500 because Resend un-verified `cofoundaz.com`
(403 "domain is not verified"; the DKIM/SPF records are missing from the live DNS zone). SOP:
`docs/sop/2026-10-21-staging-signup-500-email-delivery.md`.

- [x] Root cause found with evidence (live Resend probe, DNS on ns2/ns3, env names unchanged apart from Google, code diff #151→#152 has nothing in auth)
- [x] Code: provider refusal → enveloped `503 EMAIL_DELIVERY_FAILED` on signup; verify/resend and forgot stay generic (SAVEPOINT, no token left behind). TDD, unit + live local captures
- [x] FE guide `docs/fe-integration-guide-auth-emails.md` §5a (live captures in `e2e/_captures/staging-signup-500/`)
- [ ] PR to `develop` merged (Adebayo)
- [ ] **Adebayo:** re-add the Resend DNS records for `cofoundaz.com` at the DNS host, then Verify in Resend, then re-run the failed `CD (staging)` run
- [ ] _Deferred:_ a generic `Exception` handler, so any other unhandled error is also enveloped (it is plain-text 500 today)
- [ ] _Deferred:_ a DKIM-record assertion in the deploy smoke checks

## ✅ Module 02 — Founder Dashboard: role leaks (2026-10-20, branch `fix/dashboard-role-leaks`)

_Rows 1-3, 8, 9 of the Dashboard re-walk (FE `docs/checklist/dashboard-rewalk.md`, PR #120). Rule D-MIS-8: Today's
Mission reads are founder + team member only. SOP `docs/sop/2026-10-20-dashboard-role-leaks.md` · guide
`docs/fe-integration-guide-dashboard-role-leaks.md`. PR number filled in when opened._

- [x] Row 1: `GET /dashboard/summary` returns `mission: null` + `mission_status: "restricted"` to other roles; no lazy mission generation for them
- [x] Row 2: search drops `mission_task` rows and the Today's Mission page for other roles; every other source/page audited (test-enforced)
- [x] Row 3: notification audiences narrowed: `dashboard.briefing.ready`, `mission.ready|completed|streak.milestone` (core), `finance.runway.low` (finance roles), `marketing.*` (core); every registry spec has a declared audience (test-enforced)
- [x] Row 8: briefing prompt no longer receives the Health Score number and is told not to state it
- [x] Row 9: Assessment page in search for team members
- [x] Follow-up: `GET /dashboard/activity` + live `activity.created` filtered by role (mission → core, finance → `FINANCE_ROLES`, marketing → `MARKETING_ROLES`, unclassified fails closed; SQL filter keeps cursor pages full) — PR #155 (branch `fix/dashboard-activity-feed-roles`), SOP `docs/sop/2026-10-20-dashboard-activity-roles.md`, guide section 5
- [x] `kpis.tasks_done_this_week`, `kpis.tasks_trend` (mission gate) and `calibration.assessment_complete` (assessment gate) are `null` for other roles — 2026-11-13, branch `fix/auth-privacy-followups`, SOP `docs/sop/2026-11-13-auth-privacy-followups.md`
- [x] `assessment.*` activity rows follow the assessment read gate (founder + team member), feed and live stream — 2026-11-13 (the Health Score history marker is a separate read and stays open to every role)
- [x] Health Score "Teammate joined" marker now fires (`MARKER_LABELS` keyed on the real `member.joined` action) — 2026-11-13

## ✅ Module 02 — Founder Dashboard — *merged to `main` (PR #38) + `develop`*

_The founder's home screen: `GET /dashboard/summary` (9-section aggregation of Modules 04/05/06/07)
and `GET /dashboard/activity` (keyset-paginated team feed). In-process aggregation BFF, no new
domain logic — plus one new durable primitive, `activity_log` + `write_activity()` (mirrors
`write_audit()`), wired at 8 existing action sites. Migration `0010_dashboard`. SOP:
`docs/sop/2026-08-31-dashboard.md`._

**Build (subagent-driven, Tasks 1–7):**
- [x] `ActivityLog` model + migration `0010_dashboard` (chains off `0009_mission`, sole alembic
      head) + `write_activity()` helper (`app/platform/activity.py`) + `create_activity` factory
- [x] 8 `write_activity` call sites wired into existing endpoints — `mission.task.added` ·
      `mission.task.completed` (idempotency-guarded) · `mission.task.snoozed` ·
      `mission.task.rejected` · `roadmap.milestone.completed` · `roadmap.replanned` ·
      `member.joined` · `assessment.completed` (gated on `complete_assessment`'s new `claimed`
      return value, not on the call merely succeeding, so a retried completion can't duplicate
      the feed row)
- [x] Aggregation service — `get_summary(db, startup, user)` composing Health Score / Mission /
      Roadmap / Assessment reads, with **per-section resilience**
      (`{"error": true}` marker instead of a 500 if one section's read throws)
- [x] `GET /dashboard/summary` — 9 sections: `greeting`, `health`, `mission`, `upcoming`
      (7-day roadmap-milestone window, `UPCOMING_WINDOW_DAYS`), `kpis`
      (`tasks_done_this_week` live; `revenue`/`runway`/`pipeline_value`/`campaign_performance`
      honestly `null`), `calibration`, `briefing`/`risks`/`opportunities` (honest static
      empty-states at launch — **upgraded to a live AI-generated `generating`/`ready` state
      2026-09-19, see below**)
- [x] `GET /dashboard/activity` — keyset pagination on `(created_at, id)`, opaque base64 cursor,
      `limit` clamped 1–50, `actor: {id, name} | null` (outer-joined, no N+1), malformed cursor →
      `422 VALIDATION_ERROR`
- [x] Access: both routes = any active member (founder/team_member/mentor); no writes in this
      module
- [x] Live E2E journey (`e2e/test_dashboard.py`, 2 captures) + smoke openapi surface
      (`/dashboard/summary`, `/dashboard/activity`)
- [x] SOP + FE integration guide (captured live) + this checklist reconcile —
      `docs/sop/2026-08-31-dashboard.md`, `docs/fe-integration-guide-dashboard.md`
- [x] AI briefing/risks/opportunities → **shipped 2026-09-19 as Module 03's dashboard AI
      briefing** (new `daily_briefings` table, lazy-on-read generation gated on assessment-
      complete, `ai.dashboard.briefing` worker) — see Module 03, below, and
      `docs/sop/2026-09-19-dashboard-ai-briefing.md`
- [x] **Financial/marketing KPIs, shipped 2026-10-17** (branch `feat/dashboard-kpis`, SOP
      `docs/sop/2026-10-17-dashboard-kpis.md`, guide `docs/fe-integration-guide-dashboard-kpis.md`):
      `kpis.metrics.{revenue,runway,pipeline,campaign_ctr}`, each with a `status`, read from
      Finance `cash_flow_summary` and Marketing metrics (30d CTR). Role-gated via shared
      `FINANCE_ROLES`/`MARKETING_ROLES` (also adopted by those routes), with per-tile SAVEPOINT
      isolation. Legacy scalars kept `null`. 2189 unit (97.43%) + 67 e2e green, 6 live captures.
  - [x] Pipeline real once Sales (Module 11) has a backend (shape already final) — done in Sales slice A (2026-10-21, `feature/sales-crm-core`, PR pending)
  - [ ] Revenue = all inflows (incl. raises), matching Finance. Needs a revenue category split
  - [ ] Drop legacy `kpis.revenue/runway/pipeline_value/campaign_performance` after FE reads `metrics`
  - [x] KPI deltas/sparklines + nightly `kpi_snapshots` + threshold alerts (2026-10-17, branch `feat/kpi-snapshots`,
        migration `0049_kpi_snapshots`, SOP `docs/sop/2026-10-17-kpi-snapshots.md`)
- [x] **Briefing v2, shipped 2026-10-17** (branch `feat/dashboard-briefing-v2`, stacked on #129; SOP
      `docs/sop/2026-10-17-dashboard-briefing-v2.md`; guide `docs/fe-integration-guide-dashboard-briefing-v2.md`):
      structured risks/opportunities rows + 1 to 3 actions (server-mapped hrefs), `POST /dashboard/briefing/{id}/actions/{n}/accept`
      ("Do it" → today's mission, idempotent, row-locked), `mission.empty_reason`, briefing-ready notification,
      blocks restricted to founder/TM. Migration `0048_briefing_structured`. **Fixed:** the worker never registered
      notification subscribers (job-published events were silently dropped). 2210 unit (97.47%) + 67 e2e.
- [x] **Global ⌘K search, shipped 2026-10-17** (`GET /search`, branch `feat/global-search`; SOP
      `docs/sop/2026-10-17-global-search.md`; guide `docs/fe-integration-guide-search.md`): pages + 15 data sources,
      each gated by its module's roles, private chats, literal LIKE, 5/source, 60/min.
- [ ] Dashboard PRD gaps still open (see `cofoundaz/docs/checklist/dashboard-prd-gaps.md`): realtime activity,
      KPI snapshots/deltas/threshold alerts
- [ ] _Deferred:_ realtime activity delivery (websocket/push) → Module 20 · widget-level
      role/grant filtering · `kpi_snapshots` table deliberately not built (nothing to persist
      yet — `daily_briefings` now exists, see above) · `_section`'s swallowed exceptions have no
      Sentry capture · no dedicated `app/schemas/dashboard.py` (plain-dict responses) ·
      `write_activity` call sites are manual, not event-bus-driven · workspace-timezone base
      date — see SOP Follow-ups

## ✅ Module 03 — AI Co-Founder — *Slice 1 (LLM seam + assessment narrative, PR #72) + Slice 2
(structured output + canvas ai-fill worker, PR #77) MERGED to `develop`; Slice 3 (typed records
ai-fill worker) merged (PR #81); Slice 4 (mission reason + health recommendation AI upgrade)
merged (PR #83); Slice 5 (dashboard AI briefing) merged (PR #87); Slice 6 (roadmap re-plan
rationale) merged (PR #90); Slice 7 (onboarding AI panel) merged (PR #92) — no migration on
Slices 2–4, migration `0027_daily_briefings` on Slice 5, migration
`0028_roadmap_replan_rationale` on Slice 6, migration `0029_startup_profile_ai_panel` on Slice 7.
The last unconsumed `ai_fill` job type is closed (Slice 3); the mission reason line and
health-score recommendations are now AI-upgraded (Slice 4, 2026-09-19); the dashboard AI briefing
is now live (Slice 5, 2026-09-19); the roadmap re-plan rationale is now live (Slice 6,
2026-09-21); the **onboarding AI panel is now live (Slice 7, 2026-09-21) — all six named
Module-03 AI consumers are shipped, across seven build slices.** **MODULE 03 COMPLETE** (owner
decision, 2026-09-21) — not because every item underneath it is built, but because the 3 infra
items Slice 1's Deferred list still carries (non-OpenAI/Anthropic `LLMClient` provider
implementation, per-workspace LLM budget/rate limiting, and a structured "AI enrichment failed /
still templated" signal) are scoped out of Module 03's completion as non-blocking deferred
follow-ups. **Update 2026-09-21 (`feat/llm-budget-ai-status`):** 2 of these 3 are now shipped — a
per-workspace daily LLM token budget and a workspace-level `GET /ai/status` endpoint — and the
third (non-OpenAI provider) is dropped won't-do (OpenAI-only). Module 03 has no remaining open
follow-ups; see Slice 1's Deferred bullet, updated below, and SOP
`docs/sop/2026-09-21-llm-budget-ai-status.md`*

_Slice 1: a provider-agnostic LLM seam (`app/platform/llm.py` — `LLMClient` Protocol,
`OpenAILLMClient` fail-loud, `StubLLMClient` for tests/e2e, `get_llm_client()` factory switched on
`LLM_PROVIDER`, mirroring the existing email seam's shape) plus ONE real consumer wired onto an
existing flow: assessment completion (Module 07) now enqueues an `ai.assessment.narrative` job that
asynchronously upgrades `AssessmentResult.narrative` from a templated string to an AI-generated one,
with the templated version as the permanent fallback if the AI job ever fails. No new API surface,
no new route, no migration. SOP: `docs/sop/2026-09-19-llm-seam-assessment-narrative.md`. FE guide:
`docs/fe-integration-guide-ai-assessment-narrative.md`._

**Slice 1 — LLM Seam + Assessment Narrative** — *✅ built (4 tasks, this branch)*
- [x] Design + implementation plan (`.superpowers/sdd/2026-09-19-llm-seam-assessment-narrative/`) —
      seam mirrors the email seam's shape; async job not an inline call; templated-first,
      AI-upgrade-second, templated-forever-on-failure; fail-loud client so the job's own
      retry/backoff can act on real signal
- [x] `LLM_PROVIDER`/`LLM_API_KEY`/`LLM_MODEL`/`LLM_BASE_URL`/`LLM_TIMEOUT`/`LLM_MAX_TOKENS`
      config settings (`app/core/config.py`), `gpt-5.6-luna` default, `.env.example` documented
      (provider-agnostic scheme + `LLM_BASE_URL` = full base incl. `/v1` convention)
- [x] `app/platform/llm.py` — `LLMMessage`/`LLMClient` Protocol/`StubLLMClient`/`OpenAILLMClient`/
      `get_llm_client()`; live-verified against real `gpt-5.6-luna`: sends
      `max_completion_tokens` not `max_tokens`, does NOT forward `temperature` (model 400s on any
      explicit value); `LLM_BASE_URL` full-base-incl-`/v1` convention (fixed after review caught a
      double-`/v1` bug)
- [x] `app/services/assessment/narrative.py::build_narrative_messages` — data-minimized prompt
      (dimension scores, overall score, industry, stage only — no PII) · `app/worker/handlers/
      ai.py::handle_assessment_narrative` — re-fetches result, calls the LLM, overwrites
      `narrative`, benign no-op if the result is missing · `complete_assessment` enqueues
      `ai.assessment.narrative` alongside the pre-existing `roadmap.replan`
- [x] Live E2E journey (`e2e/test_ai_assessment_narrative.py`, 2 captures) proving enqueue → job
      claim → LLM (stub) call → persisted overwrite end to end, over real HTTP with a real
      Postgres-backed in-process worker drain, zero network calls (`LLM_PROVIDER=stub` pinned in
      `scripts/e2e_run.sh`) + full existing e2e suite re-run green (42 e2e, 1216 unit)
- [x] SOP + FE integration guide (captured live, incl. a called-out field-nesting trap: `complete`
      returns `data.narrative` flat, `GET` returns `data.result.narrative` nested) + this checklist
      reconcile — `docs/sop/2026-09-19-llm-seam-assessment-narrative.md`,
      `docs/fe-integration-guide-ai-assessment-narrative.md`
- [x] structured (JSON-shaped) LLM output → **built in Slice 2** (`complete_json`, below) · every
      other deferred-to-Module-03 AI consumer (onboarding AI panel, Mission reason line, Roadmap
      replan rationale, Health Score recommendation reasons, Learning recommendations, Validation
      Hub insight synthesizer, Business Builder's typed-record `ai-fill` jobs) still unbuilt, now
      unblocked on infrastructure only
- [x] **Deferred follow-ups (scoped out of Module 03 completion, 2026-09-21) — resolved
      2026-09-21, merged (PR #95):** ✅
      **per-workspace LLM daily token budget** — `llm_usage_daily` ledger + migration `0030`,
      `LLM_DAILY_TOKEN_BUDGET` config (default `15000`, `≤0`=unlimited), `metered_complete`/
      `metered_complete_json` enforced across all 8 `ai.py` handlers + the business-plan
      generator (skip-and-keep-templated on over-budget); call-*rate* limiting (request
      frequency, as opposed to token volume) was **not** built — still a genuine gap, tracked as
      a follow-up in the SOP · ✅ **enrichment-status signal** — `GET /ai/status` (workspace-scoped:
      token usage vs. budget, `over_budget`, `resets_at`, recent failed AI-enrichment jobs); this
      is a workspace-level aggregate, not a per-field/per-record "still templated" marker on any
      individual `MissionTask`/`HealthRecommendation`/etc. — that finer-grained signal is still
      unbuilt, tracked as a follow-up in the SOP · **won't-do (2026-09-21, OpenAI-only):** a
      non-Anthropic/non-OpenAI-compatible `LLMClient` provider implementation — a scope decision,
      not a build; the existing `LLMClient` Protocol still supports adding one later if ever
      needed. **No remaining open Module-03 follow-ups.** SOP:
      `docs/sop/2026-09-21-llm-budget-ai-status.md`. FE guide:
      `docs/fe-integration-guide-ai-status.md`.

**Slice 2 — Structured Output + Canvas AI Fill** — *✅ MERGED to `develop` (PR #77;
3 tasks, no migration)*
- [x] Design + implementation plan (`.superpowers/sdd/2026-09-19-llm-structured-output-canvas-fill/`)
      — `complete_json` as a second method on the SAME `LLMClient` Protocol, not a new seam ·
      schema derived from the existing `CANVAS_BLOCKS` registry, not hand-maintained · fill-empties-
      only re-read at run time, never overwrite a user-filled block · fail-loud + job retry, no
      partial write on an LLM error
- [x] `LLMClient.complete_json(messages, *, schema: dict, max_tokens: int) -> dict`
      (`app/platform/llm.py`) — `StubLLMClient` deterministic per-property stub;
      `OpenAILLMClient` strict `response_format: {type: json_schema, strict: true}` mode,
      live-verified against real `gpt-5.6-luna` (Chat Completions supports it as-is, no Responses-
      API migration needed); `_post_chat`/`_content` DRY'd out of `complete()`, all 8 pre-existing
      `complete()` tests pass unchanged after the extraction
- [x] `canvas_json_schema(canvas_type)` (`app/services/business/canvas_defs.py`) — strict schema
      built from `CANVAS_BLOCKS` (list block → array-of-string, text block → string, every key
      required, `additionalProperties: false`) · `build_canvas_fill_messages`
      (`app/services/business/ai_fill.py`, new) — data-minimized prompt (startup name/industry/
      stage + block key/label/kind lines only, no PII)
- [x] `handle_canvas_ai_fill` (`app/worker/handlers/ai.py`), registered as
      `"business.canvas.ai_fill"` — the exact job type `POST /canvases/{type}/ai-fill` has enqueued
      since Module 08 Slice 1; re-reads the canvas's current blocks, drafts only the empty ones via
      `complete_json`, merges back only previously-empty keys present in the LLM response,
      `validate_blocks`, `version += 1`
- [x] Live E2E journey (`e2e/test_canvas_ai_fill.py`, 2 captures) proving enqueue → job claim →
      structured LLM (stub) call → schema-constrained merge → persisted write end to end, over real
      HTTP with a real Postgres-backed in-process worker drain, zero network calls
      (`LLM_PROVIDER=stub`, already exported by `scripts/e2e_run.sh` since Slice 1) + full existing
      e2e suite re-run green (44 e2e, 1245 unit)
- [x] SOP + FE integration guide (captured live, incl. the augment-never-overwrite contract and the
      two job-completion polling options) + this checklist reconcile —
      `docs/sop/2026-09-19-llm-structured-output-canvas-fill.md`,
      `docs/fe-integration-guide-ai-canvas-fill.md`
- [x] `business.{kind}.ai_fill` worker for Module 08's typed records (personas/revenue
      streams/competitors/pricing) → **shipped in Slice 3, below** (needed a Pydantic-model-driven
      schema variant, not a copy-paste of the canvas one, as flagged here) — §08.11 AI Business Plan
      Generator shipped (see Module 08, below) on this seam's free-text `complete()` method (one
      call per fixed section), not `complete_json` — the plan generator turned out not to need
      structured output after all, so it did not end up depending on this item
- [ ] _Deferred:_ no `pydantic.TypeAdapter(...).json_schema()`-based helper for a future
      Pydantic-shaped consumer (Slice 3 hand-built its schema the same way this slice hand-built
      `canvas_json_schema`) · no Anthropic `complete_json` implementation (the wire shape is
      itself an OpenAI-specific convention) · no overwrite/"regenerate everything" ai-fill mode ·
      no structured "ai-fill failed / still empty" signal beyond the existing job status — see SOP
      Follow-ups

**Slice 3 — Typed Records AI Fill** — *✅ MERGED to `develop` (PR #81; 3 tasks, no migration)*
- [x] Design + implementation plan (`.superpowers/sdd/2026-09-19-records-ai-fill/`) — records need a
      Pydantic-model-driven schema variant (`RECORD_SCHEMAS`), not a copy of Slice 2's
      dataclass-driven `canvas_json_schema` · fill-empties is a whole-kind gate (any existing record
      → no-op), not a per-block augment · validate-and-skip (not validate-and-fail) via the existing
      `create_record` path
- [x] `StubLLMClient._stub_value` made genuinely recursive (`app/platform/llm.py`) — object nodes
      recurse per property key, array nodes recurse into `items` and wrap, enum nodes short-circuit
      to the first member; flat canvas-shape behavior unchanged and pinned by a new regression test
      (`test_stub_complete_json_still_flat_for_canvas_shape`)
- [x] `record_json_schema(kind)` / `_record_item_schema(kind)` (`app/services/business/
      record_defs.py`) — strict per kind, built from `RECORD_SCHEMAS`; `competitor.map_x`/`map_y`
      intentionally omitted (AI shouldn't set UI positioning coords); enum fields constrained to
      valid members · `build_record_fill_messages(kind, *, name, industry, stage)`
      (`app/services/business/ai_fill.py`) — PII-free prompt
- [x] `handle_record_ai_fill` (`app/worker/handlers/ai.py`), registered for all 4
      `business.{kind}.ai_fill` job types — the exact job types `POST /{kind}/ai-fill` has enqueued
      since Module 08 Slice 2; whole-kind empty-gate, up to 3 records via `complete_json`, each
      validated (and skipped on failure, not aborted) through `create_record`, `db.flush()` only
- [x] Live E2E journey (`e2e/test_records_ai_fill.py`, 2 captures) proving enqueue → job claim →
      structured LLM (stub) call → validated `create_record` write end to end, over real HTTP with a
      real Postgres-backed in-process worker drain, zero network calls (`LLM_PROVIDER=stub`, already
      exported by `scripts/e2e_run.sh` since Slice 1) + full existing e2e suite re-run green
      (46 e2e, 1266 unit)
- [x] SOP + FE integration guide (extended, captured live, incl. the `data.records` field-nesting
      trap vs. canvas's flat `data.blocks`) + this checklist reconcile —
      `docs/sop/2026-09-19-records-ai-fill.md`,
      `docs/fe-integration-guide-ai-canvas-fill.md` (§5)
- [ ] _Deferred:_ no top-up/"regenerate" mode for a kind that already has some records (whole-kind
      gate only) · mission reason line and health recommendations → **shipped in Slice 4, below**
      (2026-09-19) · dashboard briefing → **shipped in Slice 5, below** (2026-09-19) · roadmap
      re-plan rationale → **shipped in Slice 6, below** (2026-09-21) · onboarding panel →
      **shipped in Slice 7, below** (2026-09-21 — the last named Module-03 AI consumer) · no
      structured "ai-fill failed /
      still empty" signal beyond the existing job status · `create_record`'s position assignment
      still not race-safe (pre-existing gap, unchanged) — see SOP Follow-ups

**Slice 4 — Mission Reason + Health Recommendation AI Upgrade** — *✅ merged (PR #83)
(7 tasks, no migration) — 2026-09-19*
- [x] Design + implementation plan
      (`.superpowers/sdd/2026-09-19-module-03-mission-health-ai/`) — same async-upgrade pattern as
      Slices 1–3, reused twice, not redesigned · mission enqueue gated on task count (skip the
      empty weekends-off mission) · health idempotency via a `body == catalog default` guard on
      `pending` rows only, with a genuine no-LLM-call fast path once nothing is left to do
- [x] `app/services/mission/ai_reason.py` (new) — `mission_reason_schema(n)` (strict,
      `reasons: [{order, reason}]`) · `build_mission_reason_messages` (PII-free) ·
      `handle_mission_reason` (`app/worker/handlers/ai.py`), registered `"ai.mission.reason"` —
      rewrites only the tasks the model returned a reason for, `[:300]` truncation, templated
      reason is the permanent fallback for any task the model skips
- [x] `_enqueue_mission_reason` helper + call site in `get_or_generate_today`
      (`app/services/mission/service.py`) — gated on `order` so the empty weekends-off mission
      enqueues nothing (keeps the function under ruff's C901 ceiling)
- [x] `app/services/health_score/ai_recommendations.py` (new) — `catalog_bodies()` ·
      `health_recommendation_schema(keys)` (strict, `key` enum-constrained to the given pending
      keys) · `build_health_recommendation_messages` (PII-free) · `handle_health_recommendations`
      (`app/worker/handlers/ai.py`), registered `"ai.health.recommendations"` — idempotent,
      `accepted`/`dismissed` rows never touched, `title` left as the catalog headline (only `body`
      personalized)
- [x] One new `job_dispatcher.enqueue(..., "ai.health.recommendations", ...)` call site at the end
      of `recompute_health_score` (`app/services/health_score/service.py`)
- [x] Live E2E (`e2e/test_mission_reason.py`, `e2e/test_health_recommendations_ai.py`, 4 captures)
      proving enqueue → in-process worker drain → structured LLM (stub) call → persisted overwrite
      end to end, over real HTTP, zero network calls (`LLM_PROVIDER=stub`) + full e2e suite
      re-run green (48 e2e, no regression)
- [x] Two live-verified corrections to the design/plan text, carried into both FE guides: the
      mission endpoint is `/api/v1/missions/today` (**plural** "missions") · health recommendations
      actually materialize via `GET /health-score`'s lazy-on-read fallback, not (reliably) the
      assessment-complete request itself — a pre-existing `complete_assessment` autoflush-timing
      quirk, documented inline (**now fixed 2026-09-19** — `db.flush()` before the inline recompute;
      `docs/sop/2026-09-19-complete-assessment-recompute-flush.md`)
- [x] SOP + FE integration guide extensions (both payloads pasted verbatim from live captures) +
      this checklist reconcile — `docs/sop/2026-09-19-mission-health-ai.md`,
      `docs/fe-integration-guide-mission.md`, `docs/fe-integration-guide-health-score.md`
- [ ] _Deferred:_ dashboard AI briefing → **shipped in Slice 5, below** (2026-09-19) · roadmap
      re-plan rationale → **shipped in Slice 6, below** (2026-09-21) · onboarding AI panel →
      **shipped in Slice 7, below** (2026-09-21 — the last named Module-03 AI consumer) · ~~the pre-existing
      `complete_assessment` same-transaction recompute no-op (autoflush timing)~~ **fixed
      2026-09-19** (`docs/sop/2026-09-19-complete-assessment-recompute-flush.md`) · no structured
      "AI upgrade pending / still templated" signal on either `MissionTask` or
      `HealthRecommendation` · the live e2e only proves the single-item-rewrite path
      (deterministic stub); the multi-item path is unit-tested only — see SOP Follow-ups

**Slice 5 — Dashboard AI Briefing** — *✅ merged (PR #87)
(5 tasks, migration `0027_daily_briefings`) — 2026-09-19*
- [x] Design + implementation plan
      (`docs/superpowers/specs/2026-09-19-dashboard-ai-briefing-design.md`,
      `docs/superpowers/plans/2026-09-19-dashboard-ai-briefing.md`) — same async-upgrade pattern
      as Slices 2–4, applied to a new table rather than an existing column, since Module 02 never
      persisted `briefing`/`risks`/`opportunities` · lazy-on-read generation gated on
      assessment-complete, mirroring Mission's own lazy-generation shape and race guard
- [x] `daily_briefings` table + migration `0027_daily_briefings` (chains off
      `0026_business_plans`, sole alembic head) + `BriefingStatus` enum
      (`generating`/`ready`/`failed`) + `DailyBriefing` model (`app/db/models/dashboard.py`),
      unique on `(startup_id, briefing_date)`
- [x] `app/services/dashboard/ai_briefing.py` (new) — `dashboard_briefing_schema()` (strict, 3
      required string fields) · `build_dashboard_briefing_messages` (PII-free: startup
      name/industry/stage + health score/band + mission/upcoming/weekly-task counts)
- [x] `gather_briefing_context` + `get_or_generate_briefing` + `_briefing_blocks`
      (`app/services/dashboard/service.py`) — assessment-complete gate (no assessment → original
      static `"empty"` shape, unchanged), lazy create + enqueue-once,
      `IntegrityError`-race-guarded (mirrors `_get_or_generate_today_race_safe`),
      `_section_isolated`-wrapped so a briefing failure can't 500 the dashboard; `get_summary`
      wired to the new `_briefing_blocks(...)` output
- [x] `handle_dashboard_briefing` (`app/worker/handlers/ai.py`), registered
      `"ai.dashboard.briefing"` — idempotent on `status == generating`, `complete_json` call,
      overwrites all 3 fields + flips `status = ready`, `db.flush()` only
- [x] Live E2E journey (`e2e/test_dashboard_ai_briefing.py`, 2 captures) proving enqueue →
      in-process worker drain → structured LLM (stub) call → persisted `ready` row end to end,
      over real HTTP, zero network calls (`LLM_PROVIDER=stub`) + full e2e suite re-run green
      (49 e2e, no regression) — also fixed a stale `"empty"` assertion in the pre-existing
      `e2e/test_dashboard.py` journey (now `"generating"` immediately post-assessment) and
      regenerated its capture
- [x] SOP + FE integration guide extension (both `"generating"`/`"ready"` payloads pasted
      verbatim from live captures, plus a callout distinguishing this feature's `[stub-llm]`
      markers from Slice 4's unrelated ones in the same capture) + this checklist reconcile —
      `docs/sop/2026-09-19-dashboard-ai-briefing.md`, `docs/fe-integration-guide-dashboard.md`
- [ ] _Deferred:_ roadmap re-plan rationale → **shipped in Slice 6, below** (2026-09-21) ·
      onboarding AI panel → **shipped in Slice 7, below** (2026-09-21 — the last named Module-03
      AI consumer) ·
      `briefing`/`risks`/`opportunities` remain single prose strings, not structured lists · no
      06:00 prewarm / scheduled regeneration (purely lazy-on-read) · no intra-day regeneration
      once a day's row exists · `BriefingStatus.failed` defined but never written (no structured
      "generation failed" signal to the FE) · the race-guard path is unit-covered only, not proven
      under real concurrency — see SOP Follow-ups

**Slice 6 — Roadmap Re-plan Rationale** — *✅ merged (PR #90)
(7 tasks, migration `0028_roadmap_replan_rationale`) — 2026-09-21*
- [x] Design + implementation plan
      (`docs/superpowers/specs/2026-09-21-roadmap-replan-rationale-design.md`,
      `docs/superpowers/plans/2026-09-21-roadmap-replan-rationale.md`) — same async-upgrade
      pattern as Slices 1–5, applied to a new column on the existing `RoadmapReplan` row rather
      than a new table · free-text `complete()` chosen over `complete_json` (a holistic rationale
      is prose, not typed fields, same choice §08.11's plan generator made) · opportunistic
      same-branch removal of the dead `roadmap.replan` enqueue (no handler ever existed for it)
- [x] `roadmap_replans.rationale` (nullable `Text`) + migration `0028_roadmap_replan_rationale`
      (chains off `0027_daily_briefings`, sole alembic head)
- [x] `app/services/roadmap/ai_rationale.py` (new) — `build_roadmap_rationale_messages(*, stage,
      name, industry, changes)` (PII-free: startup name/industry/stage + shifted milestones'
      titles/dates/reasons only)
- [x] `_templated_rationale(summary, snapshot)` + `apply_replan` wiring
      (`app/services/roadmap/replan.py`) — writes the templated instant-fallback `rationale` into
      the new `RoadmapReplan` row synchronously, enqueues `ai.roadmap.rationale` once per applied
      re-plan, returns `rationale` in the apply result dict
- [x] `handle_roadmap_rationale` (`app/worker/handlers/ai.py`), registered
      `"ai.roadmap.rationale"` — re-fetches the replan row, one `complete()` call, overwrites
      `rationale`, `db.flush()` only; benign no-op if the row is missing
- [x] `GET /replan/history` (`app/api/v1/endpoints/roadmap.py`) — each row gains `"rationale":
      r.rationale`; no new route, no status-code change
- [x] Removed the dead `job_dispatcher.enqueue(db, "roadmap.replan", ...)` at
      `app/services/assessment/service.py` (no handler was ever registered for it) — assessment
      completion still enqueues `ai.assessment.narrative` + `ai.health.recommendations`;
      `tests/api/assessment/test_complete.py` and
      `tests/services/assessment/test_complete_concurrency.py` (incl. its docstring) updated to
      assert the new completion-job set and that `roadmap.replan` is no longer enqueued
- [x] Live E2E journey (`e2e/test_roadmap_replan_rationale.py`, 2 captures) proving force-a-slip →
      preview → apply (templated `rationale` asserted) → in-process worker drain → `GET
      /replan/history` (AI-authored `[stub-llm]` `rationale` asserted) end to end, over real HTTP,
      zero network calls (`LLM_PROVIDER=stub`) + full e2e suite re-run green (50 e2e, no
      regression); full non-e2e suite re-run — 1,311 passed; single alembic head, no drift
- [x] SOP + FE integration guide extension (both `apply`/`history` payloads pasted verbatim from
      live captures, incl. the apply-is-templated / history-is-AI-authored nuance called out
      explicitly) + this checklist reconcile — `docs/sop/2026-09-21-roadmap-replan-rationale.md`,
      `docs/fe-integration-guide-roadmap.md` (§9)
- [ ] _Deferred:_ onboarding AI panel → **shipped in Slice 7, below** (2026-09-21 — the last named
      Module-03 AI consumer) · per-change `reason` strings inside `changes[]` remain templated, not
      AI-upgraded (only the holistic record-level `rationale` was added) · the `roadmap.replan`
      job type is gone, not repurposed (Module 05 Slice 3's SOP had already ruled out ever
      auto-draining it) · no structured "AI enrichment failed / still templated" signal · the
      live e2e only proves the single-replan path; a re-plan with more than 3 shifted milestones
      (the `_templated_rationale` "and N more" branch) is unit-tested only — see SOP Follow-ups

**Slice 7 — Onboarding AI Panel** — *✅ merged (PR #92)
(7 tasks, migration `0029_startup_profile_ai_panel`) — 2026-09-21*
- [x] Design + implementation plan
      (`.superpowers/sdd/2026-09-21-onboarding-ai-panel/`) — no PRD text for this slice (scope
      came from the onboarding UI comp's existing calibration-panel concept) · one-shot
      generate-once trigger lives in `apply_step`, gated on "`ai_panel` was null," since (unlike
      every prior slice) there was no existing "apply"-style write path to piggyback on · dead
      `app/platform/ai.py` (`AIPanel`/`StubAIPanel`) seam retired in the same branch, its wording
      preserved as the new templated fallback
- [x] `startup_profiles.ai_panel` (nullable `Text`) + migration
      `0029_startup_profile_ai_panel` (chains off `0028_roadmap_replan_rationale`, sole alembic
      head)
- [x] `app/services/onboarding/ai_panel.py` (new) — `_templated_panel(industry, stage)` (instant
      deterministic fallback, reuses the retired seam's wording) · `build_onboarding_panel_messages(*,
      industry, stage, goals)` (PII-free — no founder name/role/country/phone)
- [x] `_maybe_generate_ai_panel` (`app/services/onboarding/steps.py`), called at the end of every
      `apply_step` — one-shot: no-ops once `ai_panel` is non-null, and until industry + stage +
      goals are all set; writes the templated value + enqueues `ai.onboarding.panel` exactly once
      · `serialize_state` (`app/services/onboarding/workspace.py`) gains `"ai_panel"`, shared
      flat by both `GET`/`PATCH /onboarding/state` (no field-nesting asymmetry)
- [x] `handle_onboarding_panel` (`app/worker/handlers/ai.py`), registered
      `"ai.onboarding.panel"` — re-fetches the startup, one `complete()` call, overwrites
      `ai_panel`, `db.flush()` only; benign no-op if the startup/profile is missing
- [x] Retired the dead, never-consumed `app/platform/ai.py` (`AIPanel`/`StubAIPanel`) +
      `tests/platform/test_ai.py` — confirmed zero consumers repo-wide before deletion
- [x] Live E2E journey (`e2e/test_onboarding_ai_panel.py`, 2 captures) proving sign-up → complete
      the three signals (templated `ai_panel` asserted) → in-process worker drain → `GET
      /onboarding/state` (AI-authored `[stub-llm]` `ai_panel` asserted) end to end, over real
      HTTP, zero network calls (`LLM_PROVIDER=stub`) + full e2e suite re-run green (51 e2e, no
      regression)
- [x] SOP + FE integration guide (new, focused; both `state_templated`/`state_after_drain`
      payloads pasted verbatim from live captures) + this checklist reconcile —
      `docs/sop/2026-09-21-onboarding-ai-panel.md`,
      `docs/fe-integration-guide-onboarding-ai-panel.md`
- [ ] _Deferred:_ **this closes the Module-03 AI-consumer set — all six named consumers are now
      shipped, across seven build slices.** Module 03 itself is now marked **COMPLETE** (owner
      decision, 2026-09-21) — the non-OpenAI/Anthropic provider implementation and per-workspace
      LLM budget/rate limiting (named since Slice 1) were, at the time of this slice, still
      unbuilt; **reconciled 2026-09-21 on `feat/llm-budget-ai-status`:** the per-workspace LLM
      token budget and a workspace-level `GET /ai/status` enrichment-status endpoint are now
      shipped, and the non-OpenAI provider item is dropped won't-do (OpenAI-only) — no remaining
      open Module-03 follow-ups; see this module's own Slice 1 Deferred bullet and the Snapshot
      above · no regenerate-on-edit (the one-shot guard is permanent; changing
      industry/stage/goals after the panel exists does not re-trigger it) · no interactive chat
      panel (a single one-time greeting, not a two-way conversation) · no *per-field* "AI
      enrichment failed / still templated" signal specific to `ai_panel` (the new `/ai/status`
      endpoint is a workspace-level aggregate, not a per-record marker) · the live e2e only
      proves the single-panel happy path; the no-op paths (missing startup, LLM failure) are
      unit-tested only — see SOP Follow-ups

## ✅ Module 08 — Business Builder — *all 4 slices — MODULE 08 COMPLETE (PR #39, PR #46, PR #47,
`feat/ai-business-plan-generator` — Slice 4/§08.11 merged (PR #79)). Slice 4, the AI Business Plan
Generator (§08.11), was the last open PRD sub-screen, blocked on Module 03 (AI Co-Founder) end to
end — it now ships using Module 03 Slice 1's free-text LLM seam directly (`complete()`, one call
per fixed section), not the structured-output mode Slice 2 built for canvas ai-fill; see Slice 4
below for why. The `business.canvas.ai_fill` job Slice 1 enqueues has a real worker (Module 03
Slice 2, above), and the typed-record `business.{kind}.ai_fill` job (Slice 2, below) now does too
(Module 03 Slice 3, merged (PR #81)) — every ai-fill job Module 08
enqueues now has a real handler.*

_Slice 1: five structured strategy canvases (`business_model`/`lean`/`value_prop`/`mission_vision`/
`swot`), each a generic `business_canvases` row + an in-code block registry. Optimistic-concurrency
versioned full-replace saves, derived completion, and an AI-fill job seam deliberately left
unconsumed until Module 03. Migration `0011_business_canvases`. SOP:
`docs/sop/2026-09-01-business-builder-canvas.md`.
Slice 2: four typed-artifact record kinds (`persona`/`revenue_stream`/`competitor`/`pricing`), each
a generic `business_records` row + an in-code Pydantic schema registry, under a uniform `{kind}`
CRUD surface. Same full-replace-PUT and deferred-ai-fill-job conventions as Slice 1; `GET
/overview` now returns 9 rows (5 canvas + 4 record). Migration `0012_business_records`. SOP:
`docs/sop/2026-09-04-business-builder-records.md`.
Slice 3: a non-editor member (PRD's `business_consultant` "suggest mode") can propose a
`canvas_update`/`record_create`/`record_update`/`record_delete` via `POST /suggestions`; a founder
or team_member reviews (`GET /suggestions?status=pending`) and resolves
(`POST /suggestions/{id}/approve|reject`) — applied through the SAME Slice 1/2 write functions, so
the existing full-replace and optimistic-concurrency contracts apply to a suggestion's approval for
free. Plus the competitor positioning map: editable 2×2 axes (`business_positioning_maps`, a new
singleton-per-startup table) and `map_x`/`map_y` on the existing `CompetitorData` record (no new
table for coordinates). Migrations `0013_business_suggestions`, `0014_business_positioning_maps`.
SOP: `docs/sop/2026-09-08-business-builder-slice3.md`._

**Slice 1 — Canvas Core** — *✅ merged to `develop` (PR #39, Tasks 1–6)*
- [x] Scope + locked decisions (generic table + `CANVAS_BLOCKS` code registry, not 5 tables ·
      optimistic-concurrency version counter, not a row lock · PUT is full-replace, not a merge ·
      completion derived on read, not cached · ai-fill enqueue-only, real worker deferred to
      Module 03) — `.superpowers/sdd/2026-09-01-business-builder-canvas/`
- [x] `CanvasType` enum + `BusinessCanvas` model + migration `0011_business_canvases` (chains off
      `0010_dashboard`, sole alembic head) + standalone `startup_id` index
- [x] `CANVAS_BLOCKS` block registry (`app/services/business/canvas_defs.py`) — 5 canvas types,
      `BlockDef{key,label,kind}`, `empty_blocks()` scaffold
- [x] Canvas service — `get_or_create_canvas` (lazy-get/create) · `validate_blocks` (per-block-kind
      422) · `save_canvas` (version check → full-replace merge, pinned by a dedicated test →
      `business.artifact.completed` on the not-complete→complete transition only) · `completion`
      (derived `filled_blocks`/`total_blocks`/`completion_pct`/`status`) · `overview`
- [x] `GET /business-builder/overview` (member, read-only, creates no rows) · `GET
      /business-builder/canvases/{type}` (member, lazy-creates on first read; unknown type → 404)
- [x] `PUT /business-builder/canvases/{type}` (editor; stale `version` → 409
      `CANVAS_VERSION_CONFLICT`; bad block → 422; **full-replace**, not a partial merge — an
      omitted block key resets to empty)
- [x] `POST /business-builder/canvases/{type}/ai-fill` (editor; 202, enqueues
      `business.canvas.ai_fill` job, writes no canvas row; job stays `queued` — no worker yet)
- [x] Access: reads = any active member (mentor incl.) · writes = founder/team_member (mentor →
      403 `FORBIDDEN`)
- [x] Live E2E journey (`e2e/test_business_builder.py`, 6 captures) + smoke openapi surface (3
      business-builder paths)
- [x] SOP + FE integration guide (captured live) + this checklist reconcile —
      `docs/sop/2026-09-01-business-builder-canvas.md`,
      `docs/fe-integration-guide-business-builder.md`
- [x] real `business.canvas.ai_fill` worker → **shipped, Module 03 Slice 2** (see Module 03 above,
      `docs/sop/2026-09-19-llm-structured-output-canvas-fill.md`)
- [x] AI Business Plan Generator (§08.11) → **shipped, Slice 4 below**
      (`feat/ai-business-plan-generator`, merged (PR #79))
- [ ] _Deferred:_ canvas version history (no row-level history table) · no
      `business.artifact.completed` consumer yet · no `write_activity` call site for canvas saves
      (doesn't show up in the dashboard activity feed) · JSONB doesn't preserve `blocks` key order
      (documented in the FE guide, not a bug) — see SOP Follow-ups

**Slice 2 — Typed Artifacts** — *✅ merged to `develop` (PR #46, Tasks 1–6)*
- [x] Scope + locked decisions (generic `business_records` table + `RECORD_SCHEMAS` Pydantic
      registry, not 4 tables · real Pydantic model validation per kind, not a hand-rolled checker ·
      PUT is full-replace, not a merge, same as Slice 1 · record-kind overview rows are binary
      (`count >= 1` → complete), no partial "continue" state · ai-fill enqueue-only, real worker
      deferred to Module 03) — `.superpowers/sdd/2026-09-04-business-builder-records/`
- [x] `RecordKind`/`ThreatLevel`/`PricingModelType` enums + `BusinessRecord` model + migration
      `0012_business_records` (chains off `0011_business_canvases`, sole alembic head) +
      standalone `startup_id` index + composite `(startup_id, kind, position)` index
- [x] `RECORD_SCHEMAS` registry (`app/services/business/record_defs.py`) — 4 Pydantic v2 models
      (`PersonaData`/`RevenueStreamData`/`CompetitorData`/`PricingData` + nested `PricingTier`),
      each `extra="forbid"`; `fields(kind)` descriptor incl. enum `choices` (FE dropdown source)
- [x] Records service — `validate` (Pydantic → 422 `field_errors`) · `create_record`
      (position-by-count append, `business.artifact.completed` on a kind's first record only) ·
      `update_record` (full-replace, pinned by a dedicated test) · `delete_record` ·
      `list_records` (ordered) · `overview()` extended with the 4 record-kind rows
- [x] `GET /business-builder/{kind}` (member; `{records, fields}`; unknown kind → 404) · `POST
      /business-builder/{kind}` (editor; 201; bad `data` → 422 `VALIDATION_ERROR`)
- [x] `PUT /business-builder/{kind}/{record_id}` (editor; **full-replace**, not a partial merge —
      an omitted field resets to its schema default; unknown/cross-tenant id → 404) · `DELETE
      /business-builder/{kind}/{record_id}` (editor; `{deleted: true}`)
- [x] `POST /business-builder/{kind}/ai-fill` (editor; 202, enqueues `business.{kind}.ai_fill`
      job, writes no record synchronously — the job now has a real worker, see below)
- [x] `GET /business-builder/overview` extended — 9 rows total (5 canvas + 4 record kinds);
      record rows: `{type, label, status, completion_pct, count}`, `status`/`completion_pct`
      derived from `count >= 1`
- [x] Access: reads = any active member (mentor incl.) · writes = founder/team_member (mentor →
      403 `FORBIDDEN`) — same as Slice 1
- [x] Live E2E journey (`e2e/test_business_builder.py::test_business_builder_records_journey`,
      10 new captures) + the pre-existing Slice 1 journey re-verified (its `/overview` assertions
      widened for the 4 new record rows) + smoke openapi surface (3 new `{kind}` paths)
- [x] SOP + FE integration guide (captured live) + this checklist reconcile —
      `docs/sop/2026-09-04-business-builder-records.md`,
      `docs/fe-integration-guide-business-builder.md` (§6–§11)
- [x] AI Business Plan Generator (§08.11) → **shipped, Slice 4 below**
      (`feat/ai-business-plan-generator`, merged (PR #79)) — did not end up needing this slice's
      typed-record `ai_fill` capability
- [x] real `business.{kind}.ai_fill` worker → **shipped, Module 03 Slice 3** (see Module 03 above,
      `docs/sop/2026-09-19-records-ai-fill.md`; merged (PR #81)) —
      needed a Pydantic-model-driven schema variant, not a copy-paste of the canvas one, exactly as
      flagged here
- [ ] _Deferred:_ Module 12 (Revenue) sync for
      `revenue_stream` records · no reorder/`PATCH .../{id}/reorder` endpoint (`position` is
      append-only) · `create_record`'s position assignment is not race-safe (no unique constraint
      on `(startup_id, kind, position)`, unlike Slice 1's race-safe `get_or_create_canvas`) ·
      `test_put_cross_tenant_404` is not yet a genuine cross-tenant test (asserts against an
      unknown id, not a real second tenant's record; same gap for `DELETE`) · JSONB doesn't
      preserve `data` key order (documented in the FE guide, not a bug) — see SOP Follow-ups

**Slice 3 — Suggestions + Positioning Map** — *✅ merged to `develop` (PR #47, Tasks 1–6)*
- [x] Scope + locked decisions (suggestions apply through the EXISTING Slice 1/2 write functions,
      not a parallel apply path · `base_version` pinned at create time vs. `current` recomputed
      live at every read — two different mechanisms, not the same snapshot · positioning
      coordinates live on the competitor RECORD (`map_x`/`map_y`), not a separate points table ·
      `PositioningMapSave` carries `axes` only — no way to set coordinates through the map
      endpoint, by design · any active member can suggest, only `_editor` can approve/reject, same
      role split as every other Business Builder write) —
      `.superpowers/sdd/2026-09-08-business-builder-suggestions/`
- [x] `SuggestionOp`/`SuggestionStatus` enums + `BusinessSuggestion`/`BusinessPositioningMap`
      models + migrations `0013_business_suggestions`, `0014_business_positioning_maps` (chain off
      `0012_business_records`, sole alembic head) + `CompetitorData.map_x`/`map_y` (no migration —
      new JSONB keys on the existing `data` column)
- [x] Suggestions service (`app/services/business/suggestions.py`) — `create_suggestion` (per-op
      target/payload validation, `base_version` capture for `canvas_update`) · `list_suggestions`
      (status filter) · `_current` (live diff-view read) · `serialize_suggestion` · `_apply`
      (dispatches to `save_canvas`/`create_record`/`update_record`/`delete_record`) ·
      `approve_suggestion`/`reject_suggestion` (pending → approved/rejected state machine)
- [x] Positioning service (`app/services/business/positioning.py`) — `get_or_create_map`
      (race-safe lazy-create, mirrors `get_or_create_canvas`) · `validate_axes` · `update_axes` ·
      `assemble_map` (joins map axes with every competitor's coordinates)
- [x] `POST /business-builder/suggestions` (any member; per-op 404/422) · `GET
      /business-builder/suggestions` (any member; `?status=` filter, unknown status → 404)
- [x] `POST /business-builder/suggestions/{id}/approve` (editor; applies via `_apply()`; 409
      `SUGGESTION_NOT_PENDING` / 409 `CANVAS_VERSION_CONFLICT` / 404 target-gone) · `POST
      /business-builder/suggestions/{id}/reject` (editor; 409 `SUGGESTION_NOT_PENDING`)
- [x] `GET /business-builder/positioning-map` (any member; lazy-creates axes row) · `PUT
      /business-builder/positioning-map` (editor; axes only — coordinates via the EXISTING
      `POST`/`PUT /competitors`, not a new route)
- [x] Access: suggest = any active member · approve/reject/PUT-axes = founder/team_member
      (`business_consultant`/mentor/accountant/legal_advisor/investor → 403 `FORBIDDEN` on
      resolve, same as every other Business Builder write)
- [x] Live E2E journeys (`e2e/test_business_builder.py::test_business_suggestions_journey`,
      `::test_business_positioning_map_journey`, 25 new captures — both 409s and the 403
      exercised live, not just derived from source) + full existing suite re-run green (32 e2e, 824
      unit) + smoke openapi surface
- [x] SOP + FE integration guide (every body captured live, zero source-derived error rows) + this
      checklist reconcile — `docs/sop/2026-09-08-business-builder-slice3.md`,
      `docs/fe-integration-guide-business-builder-suggestions.md`
- [x] **AI Business Plan Generator (PRD §08.11)** → **shipped, Slice 4 below**
      (`feat/ai-business-plan-generator`, merged (PR #79)) — `POST /business-builder/plan/generate`,
      `business_plans` entity, `business.plan.generated` event. Was dependency-blocked on Module 03
      (AI Co-Founder) entirely; Module 03 Slice 1
      (`docs/sop/2026-09-19-llm-seam-assessment-narrative.md`) built the LLM seam this generator
      calls directly (`complete()`, free-text — see Slice 4 for why the Slice 2 structured-output
      mode wasn't needed here). The document-store half of the dependency landed on
      `feat/documents-templates` (Module 18 Slice 1 — see below), whose
      `create_document(..., ai_generated=True, kind=business_plan)` seam this generator now calls.
      This was the last Module 08 PRD sub-screen not yet shippable — **Module 08 is now fully
      complete, all 4 slices.**
- [ ] _Deferred:_ reject-reason field
      on `POST .../reject` (no structured "why" today) · no server-computed suggestion diff
      summary beyond raw `current`/`payload` · no notification wired to
      `business.suggestion.created`/`approved`/`rejected` (events fire, no consumer yet) — see SOP
      Follow-ups

**Slice 4 — AI Business Plan Generator (§08.11)** — *✅ MERGED to `develop` (PR #79;
5 tasks, migration `0026_business_plans`)*
- [x] Design + implementation plan
      (`.superpowers/sdd/2026-09-19-ai-business-plan-generator/`) — fixed 10-section outline
      (`PLAN_SECTIONS`), not an LLM-decided structure · section-by-section free-text `complete()`
      calls, not one giant prompt or `complete_json` (a plan section is prose, not a fixed schema
      — Slice 2's structured mode doesn't fit this shape) · plan stored as a Module 18 `Document`
      (`kind=business_plan`), not a new bespoke table for content · async worker job, same
      enqueue-then-drain pattern as every other AI consumer on this seam
- [x] `BusinessPlanStatus` enum (`generating`/`complete`/`failed`) + `BusinessPlan` model
      (`startup_id`, `status`, `document_id`, `created_by_id`) + migration `0026_business_plans`
      (chains off `0025_roadmap_milestone_due_idx`, sole alembic head)
- [x] `PLAN_SECTIONS` — 10 fixed sections (`app/services/business/plan_defs.py`: Executive
      Summary, Problem & Opportunity, Solution & Product, Market & Customers, Business Model,
      Go-to-Market, Competition, Team, Financials & Projections, Roadmap & Milestones), each a
      `{key, heading, guidance}` · `build_plan_context` (`app/services/business/plan_context.py`)
      — PII-free context gatherer over the startup's profile/canvases/records/latest completed
      assessment/roadmap phases+milestones · `build_section_messages` — per-section prompt builder
- [x] `handle_plan_generate` (`app/worker/handlers/plan.py`), registered as
      `"business.plan.generate"` — benign no-op if the plan row is missing or already resolved;
      one `client.complete(...)` call per `PLAN_SECTIONS` entry; assembles `[{heading, body}]`,
      calls `create_document(..., kind=business_plan, ai_generated=True)`, links
      `plan.document_id`, flips `status` to `complete`, publishes `business.plan.generated`
- [x] `POST /business-builder/plan/generate` (editor; 202, `{plan_id, status: "generating"}`,
      enqueues `business.plan.generate`) · `GET /business-builder/plan` (any active member; latest
      plan `{id, status, document_id, created_at}`, 404 if none yet)
- [x] `business.plan.generated` event maps to the existing `business` notification category — no
      new category needed (`tests/services/notifications/test_plan_notification.py`)
- [x] Live E2E journey (`e2e/test_business_plan.py`, 3 captures) proving enqueue → in-process
      worker drain → 10 sequential LLM (stub) calls → `create_document` → `GET /plan` shows
      `status: "complete"` + `document_id` → `GET /documents/{id}` returns all 10 sections with
      stub bodies, over real HTTP with a real Postgres-backed worker drain, zero network calls
      (`LLM_PROVIDER=stub`, already exported by `scripts/e2e_run.sh` since Module 03 Slice 1) +
      full existing e2e suite re-run green (45 e2e, 1257 unit)
- [x] SOP + FE integration guide (captured live) + this checklist reconcile —
      `docs/sop/2026-09-19-ai-business-plan-generator.md`,
      `docs/fe-integration-guide-ai-business-plan.md`
- [ ] _Deferred:_ no plan history/list endpoint (only the latest plan is retrievable — regenerating
      creates a new row but the old one and its document are not surfaced) · a plan stuck
      `generating` after the worker's retries are exhausted never flips to `failed` in v1 (no
      terminal-failure transition wired yet, despite the enum having the value) · no incremental
      per-section progress signal (the FE only sees `generating` → `complete`, not "3 of 10
      sections done") · sections are free text, not structured financials (no numeric revenue/cost
      fields a dashboard could chart) · no PDF/export format, Document markdown only ·
      regenerating a plan is just a fresh `POST` (no per-section regenerate, no diff against the
      previous version) · remaining Module 03 AI consumers (typed-record `ai_fill` → **shipped,
      Module 03 Slice 3**, see above; mission reason + health-score recommendations → **shipped,
      Module 03 Slice 4**; dashboard briefing → **shipped, Module 03 Slice 5**; roadmap re-plan
      rationale → **shipped, Module 03 Slice 6** (2026-09-21); onboarding AI panel → **shipped,
      Module 03 Slice 7** (2026-09-21) — **all six named Module-03 AI consumers, across all seven
      build slices, are now shipped**; Learning recommendations and
      Validation Hub's insight synthesizer remain separately deferred, unblocked on
      infrastructure only, not yet started — see `docs/sop/2026-09-19-llm-seam-assessment-narrative.md`
      and `docs/sop/2026-09-19-ai-business-plan-generator.md`) — see SOP Follow-ups

## ✅ Module 18 — Documents & Templates — *all 4 slices MERGED — MODULE 18 COMPLETE: Slice 1
(Library Core) PR #48 · Slice 2 (Upload & Files) PR #50 · Slice 3 (Sharing) PR #53 · Slice 4
(E-signature) PR #55*

_Module 18 has no detailed textual PRD entry — scope recovered from the UI comp
(`Documents & Templates.dc.html`), decomposing into four slices: Library Core (a document store +
in-code template registry), Upload & Files (Cloudinary-backed binary storage), Sharing (external
tokenized read links), and E-signature (this slice, tokenized signing links) — **all four now
built**, closing out Module 18. Slice 1 is also the `create_document` seam Module 08's AI Business
Plan Generator (§08.11, now shipped) calls — see that module's entry above. SOPs:
`docs/sop/2026-09-09-documents-templates-slice1.md`,
`docs/sop/2026-09-10-documents-files-slice2.md`,
`docs/sop/2026-09-12-documents-sharing-slice3.md`,
`docs/sop/2026-09-14-documents-esignature-slice4.md`._

**Slice 1 — Document Library Core** — *✅ merged to `develop` (PR #48, Tasks 1–5)*
- [x] Scope + locked decisions (generic `documents` table + JSONB `sections` array, canvas
      pattern, not a normalized child table · optimistic-concurrency `version` counter, full-
      replace `PUT`, same as Business Builder · in-code `DOCUMENT_TEMPLATES` registry, not a DB
      table, same as `CANVAS_BLOCKS` · `folder` is a freeform string column, not a `folders`
      table · no export/uploads/sharing/e-sign in this slice) —
      `.superpowers/sdd/2026-09-09-documents-templates-slice1/`
- [x] `DocumentKind`/`DocumentStatus` enums + `Document` model + migration `0016_documents`
      (chains off `0015_business_positioning_maps`, sole alembic head) + standalone
      `startup_id`/`created_by_id` indexes + composite `(startup_id, kind)` index
- [x] `DOCUMENT_TEMPLATES` registry (`app/services/documents/template_defs.py`) — 5 templates
      (Business Plan/Pitch Deck/Financial Model/Meeting Notes/One-Pager), `instantiate()` (assigns
      section ids, empty bodies), `catalog()`/`template_view()`
- [x] Document service (`app/services/documents/service.py`) — `validate_sections` (shape check +
      id assignment, 422 on bad shape) · `create_document` (the Module 08 AI-generator seam,
      publishes `document.created`) · `list_documents` (kind/folder/status filters) ·
      `get_document` (tenant-scoped 404) · `update_document` (version check → 409
      `DOCUMENT_VERSION_CONFLICT`, else full-replace + version bump) · `delete_document` ·
      `serialize_summary`/`serialize_document` (the summary-vs-full split)
- [x] `GET /document-templates` · `GET /document-templates/{key}` (member; unknown key → 404) ·
      `GET /documents?kind=&folder=&status=` (member; **summaries only, no `sections`**; unknown
      filter value → 404)
- [x] `POST /documents` (editor; 201; `template_key` seeds `kind`/`title`/`sections`, else
      explicit/blank) · `GET /documents/{id}` (member; full document **with `sections`**) · `PUT
      /documents/{id}` (editor; full-replace; stale `version` → 409
      `DOCUMENT_VERSION_CONFLICT`) · `DELETE /documents/{id}` (editor; `{deleted: true}`)
- [x] Access: reads = any active member · writes = founder/team_member (mentor → 403
      `FORBIDDEN`) — same `require_workspace`/`_editor` split as Business Builder
- [x] Live E2E journey (`e2e/test_documents.py::test_documents_journey`, 9 captures: templates
      catalog + detail → create-from-template → get → full-replace edit (version bump) → stale-
      version 409 → folder-filtered list (summary shape confirmed) → delete → 404) + full existing
      suite re-run green (34 e2e, 961 unit) + smoke openapi surface
- [x] SOP + FE integration guide (every payload/status/error captured live except the 403 write-
      role row, cited from a passing unit test) + this checklist reconcile —
      `docs/sop/2026-09-09-documents-templates-slice1.md`,
      `docs/fe-integration-guide-documents-templates.md`
- [x] Slice 2 (Upload & Files) landed — Cloudinary-backed storage is now available; merged (PR #50).
- [x] Slice 3 (Sharing) landed — external tokenized share links are now available; merged (PR #53).
- [x] Slice 4 (E-signature) landed — tokenized-link signing is now available, completing Module 18;
      see below.
- [x] `business_plans.document_id` FK wired → **shipped, Module 08 §08.11 (AI Business Plan
      Generator)** — see that module's entry above
- [ ] _Deferred:_ no per-section endpoints (always full-replace `PUT`) · no `folders`
      table/folder management UI · no user-authored templates (registry is read-only, in-code) —
      see SOP Follow-ups

**Post-launch hardening — Documents BE-A (access + integrity)** — *built 2026-10-24 on
`fix/documents-access`, PR to `develop` open (merge after `feature/finance-slice-e`; migration
`0072_documents_scan_status`)* — SOP `docs/sop/2026-10-24-documents-be-a-access-integrity.md`; closes
gap-list rows 1–6, 25, 37 (D-DOC-1..4)
- [x] Every authenticated Documents route (documents, files, shares, signature requests, templates)
      founder + team member only, reads included (`DOCUMENT_ROLES`); search + activity gated the same
- [x] `document.shared` / `document.signature.*` audience = sender/owner; nothing in-app for `requested`
- [x] Magic-byte sniffing, `text/markdown` allowed, 15 MB unchanged; `scan_status` + no-op scanner hook;
      signing gated on `clean`
- [x] File delete refused (409) while any signature request exists; FK no longer cascades
- [x] `signed_ip` / `signed_user_agent` returned to editors
- [x] Security review fixes: files stored private, no `url` anywhere, 5-minute signed download links
      (editors `GET .../{id}/download`; signers `GET /sign/{token}/file` only while the token is
      active), `files_backfill` job, migration trusts only signature-referenced files, rate limits on
      all public Documents routes, row lock + post-commit object delete, no-op scanner warning,
      public responses trimmed
- [x] Tests: route × role matrix, integrity, sniff, scanner, notifications; live journey
      `e2e/test_documents_access.py`; four FE guides updated from live captures
- [x] _BE-B shipped below_ · [x] _BE-C shipped below_ · [x] _BE-D shipped below (#190, #191 merged)_
- [ ] _Deferred:_ a real malware scanner behind `get_scanner()` · FE: hide Documents for non-F/TM roles (row 27)

**Documents BE-B (library core)** — *built 2026-10-25 on `feature/documents-library-core`, PR to
`develop` (migration `0073_documents_library_core`, after `0072`)* — SOP
`docs/sop/2026-10-25-documents-be-b-library-core.md`, FE guide `docs/fe-integration-guide-documents-library.md`;
closes gap-list rows 7, 8, 9, 11, 14, 20, 21, 22, 28 (D-DOC-1, D-DOC-3)
- [x] Versions (row 7): `document_versions` snapshot on create / save / restore, list + get + restore
      (restore = new version), `document.version.created` event, existing documents backfilled with their
      current version
- [x] Trash (row 8): soft delete for documents and files, `GET /documents/trash`, restore, permanent delete,
      30-day daily purge job (`scheduled.documents.trash_purge`, self-managed worker handler); a file with a
      signature request still cannot be trashed
- [x] Rename / move / tag (row 9): `PATCH /documents/{id}` and `/files/{id}`, tags (10 max), nested folder
      paths; download = BE-A's signed link
- [x] Inline content route (row 11): `GET /documents/files/{id}/content` + `viewer` hint (BE: done; FE viewer open)
- [x] Search (row 20): `q` over title / body / tags (documents) and name / tags (files), `tag` filter
- [x] Folders (row 21): `document_folders`, create / rename (re-points the subtree and its items) / delete-if-empty,
      counts + uncategorised + trash buckets, standard structure
- [x] Summary fields (row 22): `owner`, `tags`, `share_count`, `mime`, `trashed_at`, `purges_at`
- [x] Notifications (row 28): names + titles in copy, `href` in payloads, `document.version.created`,
      `document.grant.created`
- [x] Per-person grants + Shared with me (row 14, D-DOC-1): view / comment, by member or by email (binds on
      verified sign-up or next call), owner / F+TM list + change + revoke, grantee-only `/documents/shared-with-me`
      routes, comments, trashed / revoked invisible, token link unchanged ("anyone with the link")
- [x] Tests: route × role matrix extended, library + grants + purge + notifications + migration tests, live
      journey `e2e/test_documents_library.py`; one Opus access-control review, findings fixed
- [ ] _Deferred:_ grants on files · "Can edit" grants · extracted text search for files · real malware scanner ·
      revoking a member's grants when member removal ships · pruning old versions

**Documents BE-C (templates, generator, export)** — *built 2026-10-25 on `feature/documents-templates-export`, PR to
`develop` (migration `0074_documents_templates_export`, after `0073`; new dependency `python-docx`, so the shared stack needs
`docker compose build api worker`)* — SOP `docs/sop/2026-10-25-documents-be-c-templates-export.md`, FE guide
`docs/fe-integration-guide-documents-templates-export.md`; closes gap-list rows 12, 13, 18 (D-DOC-4)
- [x] Export (row 12): `POST /documents/{id}/export` (`pdf` | `docx`) stores a private, scanned file with
      `source_document_id` / `source_version`; same version + format returns the same file (200); F+TM only, trashed 404;
      so an exported file can be sent for signature like an upload
- [x] Generator (row 13): `GET /document-templates/{key}` returns `form` (auto-filled from the startup profile and Business
      Builder, empty, AI-draftable); `POST /documents/templates/{key}/instantiate` creates the document; optional AI
      section draft as worker job `ai.documents.template_draft` (metered, never overwrites text, fails visibly);
      `POST /documents/{id}/ai-draft` retries (429 `AI_BUDGET_EXHAUSTED` over budget)
- [x] Legal templates (row 18): categories Legal / Financial / Pitch / Operational; NDA, contractor agreement, founder
      agreement and SAFE as structured drafts; `disclaimer` returned by the API and printed on exports (D-DOC-4)
- [x] Summary fields: `type`, `disclaimer` (documents); `type`, `origin`, `source_*` (files)
- [x] Tests: export, templates and AI-job tests, render unit tests, migration test, route × role matrix; live journey
      `e2e/test_documents_templates_export.py`; one Opus review, findings fixed
- [ ] _Deferred:_ sharing a file (token link / grant on files) · TrueType font for non-Latin PDF text · counsel-reviewed
      clause text · executed-PDF stamping and DOCX signing (BE-D)

**Documents BE-D (e-sign v2 + link shares)** — *✅ merged 2026-10-25 (#190 `0075`, review fixes #191 `0076`); worker storage volume fix `fix/worker-shared-storage`
(migration `0075_documents_esign_v2`, after `0074`; new dependency `pypdf`, so the shared stack needs
`docker compose build api worker`, and the **worker must run** for executed PDFs)* — SOP
`docs/sop/2026-10-25-documents-be-d-esign-v2.md`, FE guide `docs/fe-integration-guide-documents-esign-v2.md`
(live-captured); closes gap-list rows 15, 16 (minus field placement), 17, 31, 37 (D-DOC-2)
- [x] Executed PDF (row 15): original pages + signature page + audit certificate (signers, emails, viewed / signed times, IP,
      user agent, SHA-256, legal caveat); private `DocumentFile` (`origin: "executed"`); worker job
      `documents.signature_finalize` (self-managed, resumable); emailed with the PDF to every signer and the sender;
      editor link `GET .../signature-requests/{id}/executed`, signer link `GET /sign/{token}/executed` (90 days)
- [x] Signing order (row 16): `sequential`, next link released and emailed only after the previous signature, waiting
      signers unreachable; custom `message` (default sentence stored), header-injection safe; Viewed state (`viewed_at`)
- [x] Request detail (rows 31, 37): `sent_at`, `expires_at`, per-signer `status` (waiting / pending / viewed / signed),
      `notified_at` / `viewed_at` / `signed_at`, `signed_ip`, `signed_user_agent` (editors only), `document_hash`,
      `executed`, `legal_caveat`; copy a signer's link again (derived token, hashed at rest, remind rotates)
- [x] Link shares (row 17): "anyone with the link" (no email), custom `expires_at` or days or never, list / change expiry /
      revoke / copy again, for documents **and uploaded files**; `GET /shared/{token}/file`; real `share_count` on files
- [x] BE-C exports are signable (PDF export); **DOCX: require a PDF export first** (`422 PDF_REQUIRED`)
- [x] Review fixes (migration `0076_documents_signer_link_audit`): row-lock on signing (no stuck-awaiting race), link-handout audit on detail + certificate, `LINK_NOT_RECOVERABLE`
      for pre-v2 signers, `legacy` executed state, `expires_in_days` 1–365, per-party email claim, any malformed PDF is `PDF_UNREADABLE`
- [x] Tests: API, worker through `run_once`, PDF, links, storage, migration, route × role matrix; live journey
      `e2e/test_documents_esign_v2.py`
- [x] Worker shares the uploads volume (`app_storage:/app/var/storage`) in both compose files: without it the finalize job
      could not read the signed file in the containerised stack (found in the FE live walk; in-process tests could not see it)
- [x] Stuck-job recovery (re-walk D2): `python -m app.services.documents.requeue_finalize [--dry-run]` re-queues completed v2
      requests with no executed file or unsent emails (skips live jobs, idempotent); `executed.state: "failed"` when every finalize
      job is dead; tests incl. `run_once`; live capture in the FE guide
- [ ] _Deferred:_ **field placement** (needs the PDF viewer, row 11 FE, + Q2) · draw-a-signature · rebuild-executed action ·
      reminder timers · real malware scanner · per-person grants on files

**Slice 2 — Upload & Files** — *✅ merged to `develop` (PR #50, Tasks 1–5)*
- [x] Scope + locked decisions (separate `document_files` table, not columns bolted onto
      `documents` · `Storage` protocol extended with `delete` · Cloudinary behind that protocol,
      `resource_type="raw"` for deterministic delete · allowlist-by-content-type + 15 MB cap,
      enforced server-side against actual streamed bytes, not a trusted `Content-Length` · no
      attachments-to-document FK in this slice) —
      `.superpowers/sdd/2026-09-10-documents-files-slice2/`
- [x] `Storage.delete` added to the protocol · `CloudinaryStorage` (`save`/`delete`, both
      `resource_type="raw"`) alongside the existing `LocalStorage` · `get_storage()` switches on
      `settings.STORAGE_BACKEND` (`app/platform/storage.py`)
- [x] `DocumentFile` model + migration `0017_document_files` (chains off `0016_documents`, sole
      alembic head) + standalone `startup_id`/`uploaded_by_id` indexes + composite
      `(startup_id, folder)` index
- [x] File service (`app/services/documents/files.py`) — `EXT_BY_CONTENT_TYPE` allowlist ·
      `upload_file` (storage key + save + row + `document.file.uploaded` event) · `list_files`
      (folder filter, newest-first) · `get_file` (tenant-scoped 404) · `delete_file` (storage
      delete + row delete + `document.file.deleted` event) · `serialize_file` (one shape, no
      summary/full split)
- [x] `POST /documents/files` (editor; `multipart/form-data`, field `file` + form field `folder`;
      201; allowlist/15 MB-cap violations → 422 `VALIDATION_ERROR`) · `GET /documents/files?folder=`
      (member; summaries) · `GET /documents/files/{id}` (member) · `DELETE /documents/files/{id}`
      (editor; `{deleted: true}`) — registered ahead of `/documents/{document_id}` so the literal
      `files` segment isn't shadowed (regression-tested)
- [x] Access: reads = any active member · writes = founder/team_member (mentor → 403 `FORBIDDEN`)
      — same `require_workspace`/`_editor` split as Slice 1
- [x] Live E2E journey (`e2e/test_documents.py::test_documents_files_journey`, 6 captures: upload
      (multipart PDF + folder) → folder-filtered list → get → disallowed-type 422 → delete → 404)
      + full existing suite re-run green (35 e2e, 978 unit) — both upload and delete confirmed to
      persist (`db.commit()` verified via a follow-up `GET` after each write)
- [x] SOP + FE integration guide (every payload/status/error captured live except the 403 write-
      role row and the 15 MB-cap row, both cited from passing unit tests) + this checklist
      reconcile — `docs/sop/2026-09-10-documents-files-slice2.md`,
      `docs/fe-integration-guide-documents-files.md`
- [ ] _Deferred:_ **DEPLOY FOLLOW-UP — set `STORAGE_BACKEND=cloudinary` +
      `CLOUDINARY_CLOUD_NAME`/`CLOUDINARY_API_KEY`/`CLOUDINARY_API_SECRET` in
      `.env.staging.enc`/`.env.production.enc` before this slice reaches either environment** —
      without it, uploads silently fall back to `LocalStorage` (ephemeral, not shared across
      replicas) with no startup-time warning · attachments-to-document FK (no `document_id` link
      from a file to a specific document yet) · no content/malware scanning · no file versioning
      (re-upload creates a new row, not an in-place update) · no per-file access level beyond the
      tenant's member/editor split — Slice 3 (Sharing) shipped external share links for
      structured `documents` only, not `document_files`; file sharing remains a follow-up (see
      Slice 3's own SOP Follow-ups) — see SOP Follow-ups

**Slice 3 — Sharing** — *✅ merged to `develop` (PR #53, Tasks 1–4)*
- [x] Scope + locked decisions (external expiring-link/token model, View/Comment only, mirroring
      the existing invitation-token pattern (`token_urlsafe(32)` + `hash_token` sha256 + uniform
      404) · `comment` tier stored but functionally `view` until a comment entity exists · `edit`
      not offered — anonymous edits can't be attributed in version history · shares target
      structured `documents` only, not `document_files` · email via the existing `EmailSender`
      seam, not blocked on Module 20) —
      `.superpowers/sdd/2026-09-12-documents-sharing-slice3/`
- [x] `ShareAccess` enum (`view`/`comment`) + `DocumentShare` model + migration
      `0018_document_shares` (chains off `0017_document_files`, sole alembic head) + standalone
      `startup_id`/`document_id`/`shared_by_id` indexes + unique `token_hash` + composite
      `(startup_id, created_at)` index
- [x] Sharing service (`app/services/documents/shares.py`) — `create_share` (token gen + hash +
      row + `document.shared` event, returns the raw token) · `list_shares` (per-document) ·
      `list_workspace_shares` (per-startup overview) · `revoke_share` (`document.share.revoked`
      event) · `open_shared` (hash lookup, uniform 404 for unknown/expired/revoked, sets
      `last_viewed_at`) · `serialize_share` (derives `status`, omits `token_hash`)
- [x] `POST /documents/{id}/shares` (editor; 201; JSON body `{email, access_level?,
      expires_in_days?}`; builds the link, emails it, response returns `link` **once**) · `GET
      /documents/{id}/shares` (member; per-document "Shared with" list, no `link`) · `DELETE
      /documents/{id}/shares/{share_id}` (editor; `{revoked: true}`) · `GET /documents/shares`
      (member; workspace "Shared with others" overview, `document_id` on each row; registered
      ahead of `/documents/{document_id}` so the literal `shares` segment isn't shadowed) · `GET
      /shared/{token}` (**public, no auth at all**; returns `{document, access_level,
      expires_at}`; uniform 404 unknown/expired/revoked; persists `last_viewed_at`)
- [x] Access: authenticated reads = any active member · authenticated writes = founder/team_member
      (mentor → 403 `FORBIDDEN`) — same `require_workspace`/`_editor` split as Slices 1–2; the
      public open route has no auth dependency at all, by design
- [x] Live E2E journey (`e2e/test_documents.py::test_documents_sharing_journey`, 6 captures:
      create (returns `link`, cross-checked against the raw link parsed out of the captured share
      email in the file mail dir) → public open with zero auth headers → per-document list
      (`last_viewed_at` now set) → workspace overview (`document_id` present) → revoke → public
      open → 404) + full existing suite re-run green (36 e2e, 992 unit)
- [x] SOP + FE integration guide (every payload/status/error captured live except the rows listed
      unit-only in that guide's verification table — non-editor 403, cross-tenant revoke,
      unknown/expired-token 404, and the `expires_in_days: 0`/`null` "never expires" case) + this
      checklist reconcile — `docs/sop/2026-09-12-documents-sharing-slice3.md`,
      `docs/fe-integration-guide-documents-sharing.md`
- [x] **FE-origin link fix (2026-09-19, PR #73)** — the emailed
      share link (and Slice 4's signing links) now build off `APP_BASE_URL` (the FE origin), falling
      back to `SERVER_HOST` only when unset, mirroring `auth/emails.py`. So `/shared/:token` and
      `/sign/:token` are the **FE routes** the app must serve; the emailed link opens them, and the
      FE page then calls `GET /api/v1/shared/{token}` / `GET`+`POST /api/v1/sign/{token}`. Verified
      live in the e2e (captured `share_email.json`/`signature_email.json` show the FE origin) + 4 new
      unit tests. `APP_BASE_URL` already set to the FE origin on staging/prod. —
      `docs/sop/2026-09-19-document-emails-fe-links.md`, both FE guides updated (§6/routes)
- [ ] _Deferred:_ Edit access tier + member-scoped ACL editing · Comment feature (tier stored, not
      yet functional) · sharing uploaded files (`document_files`, Slice 2) · wrap the share-create
      email send in `try`/`except` so a transient SMTP failure can't 500 an otherwise-valid create
      (Slice 4's signature-request email send was built correctly wrapped from the start — see its
      SOP "How") — see SOP Follow-ups

**Slice 4 — E-signature** — *✅ MERGED to `develop` (PR #55; Tasks 1–4) — completes Module 18*
- [x] Scope + locked decisions (build-your-own tokenized-link signing, not a third-party e-sign
      provider · sign uploaded files (`document_files`), not structured `documents` · typed-name
      simple signature + audit trail (name/timestamp/IP/user-agent), no drawn-signature image · no
      draft state — create sends immediately · default 14-day expiry · any-order signing, `position`
      display-only · migration `0020_signatures`, chaining off `0018_document_shares` with `0019`
      intentionally skipped, reserved for another engineer's Module 17 work) —
      `.superpowers/sdd/2026-09-14-documents-esignature-slice4/`
- [x] `SignatureRequestStatus` enum (`awaiting`/`complete`/`cancelled`, `expired` derived not
      stored) + `SignatureRequest`/`SignatureSigner` models + migration `0020_signatures` (chains
      off `0018_document_shares`, sole alembic head) + standalone `startup_id`/`file_id`/
      `created_by_id`/`request_id` indexes + unique `token_hash` + composite
      `(startup_id, created_at)` index
- [x] E-signature service (`app/services/documents/signatures.py`) — `create_request` (≥1-signer
      required else 422; fresh token per signer; `document.signature.requested` event) ·
      `list_requests`/`get_request` (tenant-scoped) · `cancel_request` (409 `SIGNATURE_NOT_ACTIVE`
      guard) · `unsigned_signers`/`reissue_unsigned` (remind rotates unsigned signers' tokens —
      the OLD link stops working) · `open_for_signing` (uniform 404
      unknown/expired/cancelled/complete/already-signed) · `record_signature` (audit fields;
      flips to `complete` + `completed_at` the instant every signer has signed) ·
      `request_status` (derives `expired`) · `serialize_request` (never emits `token_hash`,
      never emits `signed_ip`/`signed_user_agent` either — audit trail is captured, not exposed)
- [x] `POST /documents/files/{id}/signature-requests` (editor; 201; body `{signers, title?,
      expires_in_days?}`; response returns `signer_links` **once**) · `GET
      /documents/signature-requests` (member; full `signers` array per row, not summary-shaped) ·
      `GET /documents/signature-requests/{id}` (member) · `POST
      /documents/signature-requests/{id}/remind` (editor; rotates unsigned tokens, re-emails) ·
      `POST /documents/signature-requests/{id}/cancel` (editor; 409 if not active) · `GET`/`POST
      /sign/{token}` (**public, no auth at all**; view returns file + request + signer identity;
      sign takes `{typed_name}`, records IP/user-agent, returns the full updated request) —
      registered ahead of `/documents/{document_id}` so the literal `signature-requests` segment
      isn't shadowed
- [x] Access: authenticated reads = any active member · authenticated writes = founder/team_member
      (mentor → 403 `FORBIDDEN`) — same `require_workspace`/`_editor` split as Slices 1–3; both
      public signing routes have no auth dependency at all, by design
- [x] Live E2E journey (`e2e/test_documents.py::test_documents_esignature_journey`, 11 captures:
      upload → create 2-signer request (`signer_links` returned once, cross-checked against the
      captured signature emails) → view + sign each signer publicly (first stays `awaiting`,
      second flips to `complete`) → re-opening a signed token 404s → get + list both show `2 of 2`
      + `complete` → a second request created then cancelled, its signer's link 404s afterward) +
      full existing suite re-run green (37 e2e, 1016 unit)
- [x] SOP + FE integration guide (every payload/status/error captured live except the rows listed
      unit-only in that guide's verification table — non-editor 403, cross-tenant cancel, unknown-
      token 404, expired-clock derivation, remind's token rotation, and the already-complete 409
      guard) + this checklist reconcile — `docs/sop/2026-09-14-documents-esignature-slice4.md`,
      `docs/fe-integration-guide-documents-esignature.md`
- [ ] _Deferred:_ third-party provider for certificate-based signing (v1 is a simple electronic
      signature — typed name + audit trail, not notarized/certificate-based) · drawn-signature
      image · signing structured `documents` (needs a freeze-to-file step first) · ordered/
      sequential signing enforcement (`position` is display-only today) · decline-to-sign ·
      owner in-app notification on completion (events publish, unconsumed until Module 20) ·
      ~~same `SERVER_HOST`/FE-link gap as Slice 3~~ **FIXED 2026-09-19** — signing links now use
      `APP_BASE_URL` (FE origin); see the Slice 3 fix line above and
      `docs/sop/2026-09-19-document-emails-fe-links.md` ·
      the audit trail (`signed_ip`/`signed_user_agent`) is captured but never exposed via any API
      response · no generated "signed certificate" PDF for the comp's Download CTA — see SOP
      Follow-ups

## ✅ Module 20 — Notifications — *ALL 4 SLICES SHIPPED — MODULE 20 COMPLETE (In-App Feed PR #58;
Email + Preferences + Worker PR #60; Scheduler/Cron PR #71 (migrations `0024_scheduled_runs` →
`0025_roadmap_milestone_due_idx`); Real-Time SSE PR #74, no migration)* — 2026-09-19

_Module 20 decomposed into 4 slices (agreed 2026-09-14, `docs/superpowers/specs/
2026-09-14-notifications-feed-design.md`): **1 In-app feed + fan-out** (the platform event bus
becomes a real same-transaction dispatcher and ~15 domain events fan out to per-user rows — ✅
merged), **2 Email delivery + per-user preferences** (Resend backend already existed; this slice
adds the preferences model/endpoints, the in-transaction enqueue, and a new background `worker`
process — ✅ merged), **3 Scheduler/cron** (mission 06:00, roadmap-overdue, quarterly
re-assessment — enqueues into Slice 2's SAME `jobs` table/worker, no new infrastructure — ✅ built),
**4 Real-time (SSE) delivery** (a Redis pub/sub backplane + `after_commit` publish + a
`GET /notifications/stream` SSE endpoint, one-time ticket auth, no new infrastructure — ✅ built,
this pass — MODULE 20 NOW COMPLETE). Nearly every already-shipped module (Dashboard, Roadmap,
Mission, Health Score, Documents, Business Builder, Assessment, onboarding) had a "real notification
delivery — Module 20" deferred line in its own SOP; Slice 1 retired the in-app half, Slice 2 added
the email half, Slice 3 retired the "06:00 cron / overdue / quarterly re-assess" lines, and Slice 4
retires the remaining "no real-time delivery, the FE must poll" lines (device/closed-app push
remains a genuinely separate, still-unbuilt follow-up — see Slice 4's SOP Follow-ups). SOPs:
`docs/sop/2026-09-14-notifications-feed-slice1.md`,
`docs/sop/2026-09-15-notifications-email-delivery.md`,
`docs/sop/2026-09-18-notifications-scheduler.md`,
`docs/sop/2026-09-19-notifications-realtime-sse.md`._

**Slice 1 — In-App Feed + Fan-Out** — *🟢 MERGED to `develop` (PR #58, Tasks 1–6 +
final-review fix wave)*
- [x] Scope + locked decisions (real synchronous same-transaction event bus, not a queue — a
      notification exists iff the triggering action committed · per-handler `db.begin_nested()`
      savepoint + try/except so a notification bug never breaks the triggering action · data-driven
      registry, one file, ~15 rows · recipient default = active members minus actor, overridable per
      event · generic per-type copy, not per-instance rendering · in-app delivery only this slice ·
      migration `0021_notifications`, `0019` reserved/skipped for a concurrent Module 17 branch) —
      `.superpowers/sdd/2026-09-14-notifications-feed-slice1/`
- [x] `app/platform/events.py` — `EventBus.publish` gains a `db: Session` parameter and now
      dispatches to subscribed handlers inside a per-handler savepoint; `subscribe(event, handler)`
      added — 32 `event_bus.publish(...)` call sites (28 in `app/services/**`, 4 in
      `app/api/v1/endpoints/**`) mechanically updated to the new signature, behavior-preserving for
      every caller with no registered handlers
- [x] `Notification` model + migration `0021_notifications` (chains off `0020_signatures`, sole
      alembic head) + standalone `user_id`/`startup_id` indexes + composite
      `(user_id, startup_id, created_at)` index for the feed query
- [x] Notifications service (`app/services/notifications/service.py`) — `create_notifications`
      (bulk-insert per recipient) · `list_notifications` (keyset pagination on
      `(created_at, id) desc`, `limit` clamped `[1, 50]`) · `unread_count` · `mark_read` (404
      cross-user, idempotent) · `mark_all_read` (bulk update, returns count) ·
      `serialize_notification`
- [x] Registry (`app/services/notifications/registry.py`) — `SPECS` dict, 15 v1 handled events
      (`document.shared`, `document.signature.{requested,signed,completed}`,
      `business.suggestion.{created,approved,rejected}`, `business.artifact.completed`,
      `roadmap.replanned`, `roadmap.milestone.completed`, `mission.completed`,
      `mission.streak.milestone`, `healthscore.dropped`, `assessment.completed`,
      `workspace.member.joined`) · `register()` subscribes all 15 at import time, called from
      `app/api/v1/api.py`
- [x] `GET /notifications?unread=&limit=&cursor=` (feed, keyset pagination) · `GET
      /notifications/unread-count` (bell badge) · `POST /notifications/{id}/read` (404 if not the
      caller's row) · `POST /notifications/read-all` (`{marked: N}`) — all four scoped strictly to
      `(membership.user_id, membership.startup_id)`, verified user + `require_workspace`
- [x] Live E2E journey (`e2e/test_notifications.py::test_notifications_journey`, 19 captures):
      founder A invites teammate B (a REAL second active member) → B accepts → A shares a document
      twice → B's feed shows exactly 2 unread `document.shared` rows (`data.shared_by_id` = A) → A's
      own feed has **zero** `document.shared` rows (actor exclusion, fixed in `42e00ef` — see below)
      → keyset pagination (`limit=1` → non-null `next_cursor` → the other row + `next_cursor: null`)
      → mark-read (idempotent) → unknown-id 404 → **cross-user 404** (A's own `workspace.member.
      joined` row 404s for B) → `read-all` → unread-count → 0 → full feed still shows both rows, now
      `read: true` + full existing suite re-run green (38 e2e, 1036 unit)
- [x] SOP + FE integration guide (every payload/status/error captured live except the 13 event
      types' `data` shape and a handful of shared-dependency rows, all cited in that guide's
      verification table) + this checklist reconcile —
      `docs/sop/2026-09-14-notifications-feed-slice1.md`,
      `docs/fe-integration-guide-notifications.md`
- [x] **Final-review fix wave (`42e00ef`)** — fixed the actor-exclusion known gap above: added an
      actor-identifying payload key (`shared_by_id`/`created_by`/`actor_id`) at the 6 publish sites
      for events with a genuine member actor (`document.shared`, `document.signature.requested`,
      the 3 `business.suggestion.*` events, `roadmap.milestone.completed`) and recognized
      `roadmap.replanned`'s existing `applied_by` key in `_actor()` — 7 events now genuinely exclude
      the actor; confirmed live (`e2e/_captures/notifications/actor_excluded_from_own_action.json`,
      superseding the deleted `actor_not_excluded_known_gap.json`) and by a new unit test using the
      real `document.shared` payload shape. Passive/system events (missions, health score, signature
      completion, etc.) intentionally left notify-all — no member actor exists to exclude. Also
      hardened `create_notifications` to give each fanned-out row its own `dict(data)` copy instead
      of sharing one dict object. 1036 unit / 38 e2e green, `ruff`/`black`/`mypy` clean. SOP + FE
      guide updated in the same pass.
- [ ] _Deferred:_ richer per-type/per-instance titles (today: one fixed string per event type) ·
      notification grouping/digest · ~~Slices 3–4 (scheduler/cron, real-time/push)~~ both since
      shipped (Slice 3 above; Slice 4, `docs/sop/2026-09-19-notifications-realtime-sse.md`) — see SOP
      Follow-ups

**Slice 2 — Email Delivery + Preferences + Worker** — *✅ MERGED to `develop` (PR #60; migration
`0022_notifications_email`; the minimal job worker other slices/modules now build on)*
- [x] Scope + locked decisions (in-transaction enqueue at the same fan-out point Slice 1 already
      writes in-app rows from — a rolled-back triggering action enqueues no email, same guarantee
      as the in-app row · a separate background `worker` process claims + sends, never inline in
      the request · opt-out preferences model, `master_email` + 5 categories, all default ON ·
      at-least-once email delivery accepted as a waiver, not built around · migration
      `0022_notifications_email`, chains off `0021_notifications`, sole head) —
      `.superpowers/sdd/2026-09-15-notifications-email-delivery/`
- [x] `notification_preferences` table (`user_id`/`startup_id` FKs, unique per pair,
      `master_email` bool default true, `categories` JSONB default `{}`) + `jobs.attempts`/
      `jobs.run_after` columns, migration `0022_notifications_email`
- [x] Category catalog (`app/services/notifications/categories.py`) — 5 categories (`documents`,
      `business`, `roadmap_missions`, `health_assessment`, `team`) covering all 15 v1 event types,
      same map powers both the preferences gate and Slice 1's email deep-link path
- [x] Preferences service (`app/services/notifications/preferences.py`) — `effective_preferences`
      (defaults-merged, always all 5 keys present) · `set_preferences` (genuine partial merge) ·
      `email_enabled` (the enqueue-time gate: `master_email AND categories[category]`)
- [x] `GET`/`PUT /api/v1/notifications/preferences` — verified user + `require_workspace`, same
      auth convention as Slice 1's 4 routes; unknown category key → `422 VALIDATION_ERROR`
      (request-level `field_validator`, nothing partially applied)
- [x] Registry enqueue (`app/services/notifications/registry.py::_handle`) — captures
      `create_notifications`'s return value, enqueues one `email.notification` job per opted-in
      recipient, in the SAME transaction/savepoint as the in-app rows
- [x] Worker (`app/worker/`) — `runner.py` (claim via `SELECT ... FOR UPDATE SKIP LOCKED`,
      per-job `db.begin_nested()` isolation, exponential backoff capped at 1h,
      `WORKER_MAX_ATTEMPTS`=5 terminal failure, stale-`RUNNING` reaper) · `handlers/email.py`
      (re-fetches the notification + recipient, HTML-escapes title/body, validates the deep-link
      URL scheme) · `__main__.py` (poll loop, graceful `SIGTERM`/`SIGINT` shutdown) · new `worker`
      service in `docker-compose.yml`/`docker-compose.prod.yml` (dev: `build:`; prod: `image:`,
      0.5 CPU/512M limit, no published ports) · `DEPLOYMENT_GUIDE.md` resource/connection tables
      updated
- [x] Live E2E journey (`e2e/test_notifications_email.py::test_email_delivery_and_preferences`, 4
      captures): mirrors Slice 1's A/B setup verbatim → B's preferences default all-ON → A shares a
      document → queue drained in-process (looped `run_once` — the shared e2e `jobs` table has a
      backlog from every earlier test, so a single batch under-drains) → B's mailbox has the new
      email, subject verified, captured (`delivered_email.json`) → B turns `documents` email OFF
      (`preferences_documents_off.json`) → A shares again → drain again → B's mailbox count
      UNCHANGED (no new job enqueued) → `GET /preferences` reflects the toggle
      (`preferences_get.json`) → unknown category `PUT` → `422`, captured
      (`preferences_put_unknown_category_422.json`) · full suite re-run green (39 e2e, up from 38)
- [x] SOP + FE integration guide extension (every payload/status/error captured live) + this
      checklist reconcile — `docs/sop/2026-09-15-notifications-email-delivery.md`,
      `docs/fe-integration-guide-notifications.md` §9 "Preferences & email (Slice 2)"
- [x] Full local CI reproduction green before commit: `black`/`isort`/`ruff` (12 pre-existing
      unformatted files from Tasks 1–7 fixed in this pass, plus one `ruff` `C420` finding in
      `categories.py` and one `mypy` missing-annotation finding in `worker/__main__.py`'s SIGTERM
      handler) · `mypy` clean · `pylint` 9.89/10 (≥ 9.5 floor) · `bandit` clean · 1057 unit passed,
      97.66% coverage (≥ 95% floor) · exactly one alembic head · 39 e2e passed — see
      `.superpowers/sdd/2026-09-15-notifications-email-delivery/task-8-report.md` for the full
      per-gate breakdown
- [ ] _Deferred:_ at-least-once email delivery (a worker crash between a successful Resend send and
      its `_finalize_success` commit can re-send — accepted waiver, mitigated later by an
      idempotency key if it becomes a real problem) · preferences are not retroactive (no "cancel a
      pending email" path) · no per-notification email-delivery status exposed via the API · same
      generic per-type (not per-instance) copy limitation as Slice 1 — see SOP Follow-ups

**Slice 3 — Scheduler / Cron** — *✅ MERGED to `develop` (PR #71;
migrations `0024_scheduled_runs` → `0025_roadmap_milestone_due_idx`, chain off
`0023_learning`; `0025` is the sole head)* — 2026-09-18
- [x] Design + decisions (`.superpowers/sdd/2026-09-18-notifications-scheduler/`, design doc
      `docs/superpowers/specs/2026-09-18-notifications-scheduler-design.md`) — scheduler = a
      throttled tick inside the existing `worker` loop, no new container · a DB claim ledger
      (`scheduled_runs`, unique `(task_key, scope_key, period_key)`) makes firing once-per-period
      safe, leader-free · tick claims + enqueues into Slice 2's SAME `jobs` table; handlers do the
      work + publish · one config timezone (`SCHEDULER_TIMEZONE`) for the 06:00 check, per-workspace
      tz deferred · overdue fires once per milestone, ever (no daily/weekly re-nudge) · quarterly
      only for workspaces with a prior completed assessment
- [x] `scheduled_runs` ledger table + migration `0024_scheduled_runs` (`app/db/models/
      scheduled_run.py`)
- [x] `app/worker/scheduler.py` — `_claim` (once-per-period, savepoint insert), three detectors
      (`_due_missions` past `MISSION_GEN_HOUR`; `_due_overdue_milestones` past `due_on` + not done;
      `_due_quarterly` last completed assessment ≥ `QUARTERLY_REASSESS_DAYS` old, excluding
      in-progress and soft-deleted startups), `scheduler_tick(db, *, now)` — per-item isolated,
      commits once, returns count enqueued
- [x] `app/worker/handlers/scheduled.py` — three job handlers (`handle_mission_generate`,
      `handle_roadmap_overdue`, `handle_assessment_quarterly`), each re-checking before publishing
      (overdue re-fetches the milestone — no stale-notification publish if it was completed/deleted
      between enqueue and run) — publish `mission.ready`, `roadmap.milestone.overdue`,
      `assessment.quarterly.due`
- [x] `app/worker/__main__.py::main_loop` — throttled `scheduler_tick` call (`SCHEDULER_INTERVAL`,
      default 60s, monotonic-clock gated) alongside the existing `run_once` poll
- [x] Registry (`app/services/notifications/registry.py`) — 3 new `SPECS` rows, all-active-members
      recipients (no actor — these are scheduled/system events); categories
      (`app/services/notifications/categories.py`) — `mission.ready`/`roadmap.milestone.overdue` →
      `roadmap_missions`, `assessment.quarterly.due` → `health_assessment` (both pre-existing
      categories, no 6th category added)
- [x] Config (`app/core/config.py`) — `SCHEDULER_TIMEZONE` (default `UTC`), `MISSION_GEN_HOUR`
      (default `6`), `SCHEDULER_INTERVAL` (default `60`), `QUARTERLY_REASSESS_DAYS` (default `90`)
- [x] Whole-branch-review perf hardening (F1/F2) — detectors pre-filter already-claimed scopes so a
      steady-state tick issues no doomed re-`INSERT`s (overdue de-duped in SQL via `NOT EXISTS`;
      missions/quarterly via a bounded in-memory set; `_claim` retained as the concurrency backstop)
      + migration `0025_roadmap_milestone_due_idx` indexes `roadmap_milestones(due_on)` for the
      overdue detector's per-tick range filter — now the sole alembic head
- [x] Live E2E journey (`e2e/test_notifications_scheduler.py::
      test_scheduled_mission_ready_notification`, 1 capture): founder onboards to a generated
      roadmap → scheduler tick at 07:00 UTC (past `MISSION_GEN_HOUR`) → worker queue drained
      in-process → `mission.ready` notification in the founder's feed, `data == {startup_id,
      mission_id}`, captured (`mission_ready_feed.json`) → a same-day re-tick does NOT duplicate it
      (proves the claim ledger). `roadmap.milestone.overdue`/`assessment.quarterly.due` are NOT
      reachable from a fresh e2e signup (need a backdated milestone / an assessment >90 days old) —
      honestly labelled unit-only in the FE guide + SOP rather than faked, backed by
      `tests/worker/test_scheduled_handlers.py`'s exact-payload assertions
- [x] SOP + FE integration guide extension (new §10 "Scheduled / time-based notifications") + this
      checklist reconcile — `docs/sop/2026-09-18-notifications-scheduler.md`,
      `docs/fe-integration-guide-notifications.md` §10
- [x] Full local CI reproduction green before commit: `black`/`isort`/`ruff` (5 pre-existing
      unformatted files from Tasks 1–6 fixed in this pass, plus one `ruff` `F401` finding and 4
      `mypy` missing-annotation findings in `app/worker/scheduler.py`'s detectors) · `mypy` clean ·
      `pylint` 9.89/10 (≥ 9.5 floor, unchanged — no new findings in scheduler code) · `bandit` clean
      · 1199 unit passed, 97.76% coverage (≥ 95% floor) · exactly one alembic head
      (`0024_scheduled_runs`) · 41 e2e passed — see `.superpowers/sdd/
      2026-09-18-notifications-scheduler/task-7-report.md` for the full per-gate breakdown
- [ ] _Deferred:_ single global `SCHEDULER_TIMEZONE`, not per-workspace (D3 — no tz field on
      `Startup` today) · overdue fires once per milestone ever, no recurring re-nudge (D5) ·
      quarterly only for workspaces with a prior completed assessment, never for a
      never-assessed workspace (D6) · roadmap TASK overdue out of scope, milestones only · the
      claim/enqueue non-atomicity gap (safe for mission generation via its lazy fallback, not
      mitigated for overdue/quarterly — see SOP "How") · an overdue/quarterly job that exhausts
      `WORKER_MAX_ATTEMPTS` leaves its `"once"` claim in place, so that occurrence never re-fires
      (F3 — within the D5 once-ever contract; a future worker-DLQ/alerting slice should surface a
      terminal-failed `scheduled.*` job rather than this loop retrying forever) — see SOP Follow-ups

**Slice 4 — Real-Time SSE Delivery** — *✅ MERGED to `develop` (PR #74;
no migration — sole alembic head unchanged, `0025_roadmap_milestone_due_idx`)* —
2026-09-19, **MODULE 20 NOW FULLY COMPLETE (all 4 slices)**
- [x] Design + decisions (`.superpowers/sdd/2026-09-19-notifications-realtime-sse/`, design doc
      `docs/superpowers/specs/2026-09-19-notifications-realtime-sse-design.md`) — Server-Sent Events
      over a Redis pub/sub backplane, not websocket (one-way server→client, `EventSource` gives
      auto-reconnect for free) · publish happens in a SQLAlchemy `after_commit` listener so an event
      fires only for an actually-committed row, across every caller (request/worker/scheduler) ·
      one-time ticket auth (native `EventSource` can't set `Authorization`; a token in the URL would
      leak into logs) · reconcile-not-replay (no `Last-Event-ID`/server event log — FE re-fetches the
      feed on reconnect) · fail-soft publish (SSE is a live optimization, the DB row + email job stay
      the durable path) · device/closed-app push explicitly out of scope, a separate later slice
- [x] Realtime seam (`app/platform/realtime.py`, new) — `channel_for(startup_id, user_id)` ·
      fail-soft `publish_notification` (sync, via the existing `get_redis()` client) ·
      `mint_stream_ticket`/`consume_stream_ticket` (one-time `SET NX EX` / `GETDEL` ticket pair,
      `SSE_TICKET_TTL`) · async `subscription(channel)` context manager over a lazily-imported
      `redis.asyncio` pubsub (no new dependency — already ships with `redis`)
- [x] Publish-on-commit (`app/services/notifications/service.py` + `app/db/session.py`) —
      `create_notifications` stashes one `(channel, payload)` per created row in
      `db.info["pending_realtime"]` after flush; new `after_commit`/`after_rollback` listeners on
      `SessionLocal` publish the stash (or drop it, no phantom events, on rollback) — automatically
      covers every notification-creating call path with zero other call-site changes
- [x] `POST /notifications/stream-ticket` (mints a ticket for the caller's own
      `(user_id, startup_id)`) · `GET /notifications/stream?ticket=...` (consumes the ticket, 401
      `INVALID_TICKET` if bad/expired/reused; re-checks active membership, 403 `FORBIDDEN`; then an
      SSE `StreamingResponse` — initial authoritative `event: unread`, live `event:
      notification.created` frames identical in shape to a `GET /notifications` row via the existing
      `serialize_notification`, `: heartbeat` comments every `SSE_HEARTBEAT_INTERVAL`,
      `X-Accel-Buffering: no`, no request-scoped DB session held open across the stream)
- [x] Config (`app/core/config.py`) — `SSE_TICKET_TTL` (default 30s), `SSE_HEARTBEAT_INTERVAL`
      (default 20s)
- [x] Live E2E journey (`e2e/test_notifications_realtime.py::
      test_realtime_notification_delivery`, 2 captures) — the one path a fake-pubsub unit test
      cannot prove: a founder opens the SSE stream against the SERVER process; the TEST process then
      creates + commits a notification, which fires `after_commit` IN THE TEST PROCESS → Redis
      `PUBLISH` → the server process's already-subscribed stream forwards it down the open
      connection — a genuine two-OS-process round trip through Redis, not two objects sharing a fake.
      Hard `t.join(timeout=8.0)` + `assert not t.is_alive()` so a stalled stream fails loudly rather
      than hangs the suite. Captured `stream_ticket.json` (ticket mint) + `stream_frame.json` (the
      received `notification.created` frame)
- [x] SOP + new FE integration guide + this checklist reconcile —
      `docs/sop/2026-09-19-notifications-realtime-sse.md`,
      `docs/fe-integration-guide-notifications-realtime.md` (new, cross-linked from
      `docs/fe-integration-guide-notifications.md`'s §0/§7, whose stale "no real-time delivery"
      claims are corrected in place rather than left to silently rot)
- [x] Full local CI reproduction green before commit: `black`/`isort`/`ruff` (2 pre-existing
      unformatted files fixed in this pass — `tests/api/notifications/test_stream.py`, left
      unformatted by Task 3's narrower per-file check, and the new e2e test file) · `mypy app` clean
      (156 files) · `pylint` 9.89/10 (≥ 9.5 floor, unchanged — this task added no `app/` code) ·
      `bandit` clean, 0 findings · **1227 unit tests passed, 97.36% coverage** (≥ 95% floor) ·
      exactly one alembic head (`0025_roadmap_milestone_due_idx`, unchanged from `develop` — no
      migration in this slice) · **43 e2e passed** (up from 42) — see `.superpowers/sdd/
      2026-09-19-notifications-realtime-sse/task-4-report.md` for the full per-gate breakdown
- [ ] _Deferred:_ device/web push (VAPID/FCM/APNs) for a CLOSED app — the other half of "push",
      genuinely unbuilt, its own later slice · no `Last-Event-ID` replay / server-side event log
      (reconcile-via-refetch only) · one Redis pubsub connection per open SSE stream, not a shared
      per-node subscriber (fine at current scale, a scaling optimization if connection counts grow) ·
      no read-state fan-out across a user's own open tabs — see SOP Follow-ups

## ✅ Module 17 — Learning Academy — *MERGED to `develop` (PR #59; migration `0023_learning`)*

_A learning hub inside the workspace: a read-only, versioned **in-code catalog** of courses
(ordered lessons), learning paths and articles — **labelled placeholder content; real content is
required before go-live** — plus per-person, per-workspace enrolments, lesson progress and
certificates. Eight routes under `/learning`, founders and team members only (reads included).
Deterministic recommendations with continue watching, race-safe automatic enrolment, derived course
and path progress. Migration `0022_learning`. Spec:
`docs/superpowers/specs/2026-09-11-learning-academy-design.md` (decisions D1–D10 agreed with the
lead). SOP: `docs/sop/2026-09-14-learning-academy.md`._

**Build (Tasks 1–6):**
- [x] Scope + locked decisions D1–D10, agreed with the lead on GitHub (in-code catalog, moving to
      the DB with Module 25.4 · deterministic recommendations, Health Score key deferred ·
      certificate record + credential code + job stub, no PDF · lesson notes deferred · continue
      watching inside recommendations · founders + team members only · enrolment unique per
      workspace · labelled placeholder catalog · auto-enrol on lesson completion · course % and
      path % formula) — spec + plan under `docs/superpowers/`
- [x] `CourseLevel` enum + `Enrollment`/`LessonProgress`/`Certificate` models + migration
      `0022_learning` (chains off `0021_notifications`, so the chain runs `0018` → `0020` → `0021`
      → `0022`; sole alembic head, `alembic check` clean) — unique `(startup_id, user_id,
      course_id)` on enrolments and certificates, unique `(startup_id, user_id, lesson_id)` on
      lesson progress, unique `credential_code`, `ck_enrollments_progress_range` (0–100), `CASCADE`
      FKs + `startup_id`/`user_id` indexes
- [x] In-code catalog (`app/services/learning/catalog.py`, `LEARNING_CATALOG_VERSION = 1`) — 6
      stage-tagged courses (one per stage, three levels), 2 paths, 2 articles, every title prefixed
      `[Placeholder] ` · stable ids · lesson ids unique catalog-wide · durations derived
- [x] Service write path (`app/services/learning/service.py`) — `get_or_create_enrollment`
      (SAVEPOINT + re-select on `IntegrityError`, as `get_or_create_canvas`) · `complete_lesson`
      (auto-enrol + enrolment row lock `FOR UPDATE`, so concurrent completions can't store a stale
      %) · course % = `round(100 × completed ÷ total)` · one certificate at 100%
      (`secrets.token_urlsafe(16)`) + `learning.course.completed` event +
      `learning.certificate.generate` job
- [x] Service read path — `recommended_courses` (stage filter, completed excluded,
      `RECOMMENDATION_SORT_KEYS` level → catalog order; no stage → beginner courses) ·
      `continue_watching` · path % = `round(mean of course %)`, unenrolled = 0, halves to even ·
      course / path / article views
- [x] 8 routes — `GET /learning/recommendations` · `GET /learning/courses` ·
      `GET /learning/courses/{course_id}` · `GET /learning/paths` · `GET /learning/articles` ·
      `POST /learning/enrollments` (201 first time, 200 on a repeat) ·
      `PATCH /learning/lessons/{lesson_id}/progress` (`completed: true` only, `false` → 422;
      `certificate` key always present) · `GET /learning/certificates` — both writes `db.commit()`
- [x] Access: every route = founder/team_member (mentor, accountant, legal_advisor,
      business_consultant, investor → 403) + verified email; progress is personal and per
      workspace — access matrix and isolation unit-tested
- [x] Tests — 124 learning unit/API tests (models 7 · migration 2 · catalog 6 · service 13 ·
      concurrency 3 · browse 11 · API 82) · full project suite on the latest `develop`: 1,160
      passed, coverage 97.97% (floor 95) · ruff / black / mypy clean
- [x] Smoke openapi surface — the 8 learning routes added to `e2e/test_smoke.py`
- [ ] Live E2E journey (`e2e/test_learning.py`, written: onboard → recommendations → catalog +
      course → enrol 201/200 → continue watching → lesson 1 = 50% → lesson 2 = 100% + certificate
      → shelf and continue watching cleared → paths / articles / certificates; 11 captures) —
      **not yet run**; how to run the e2e suite on Windows is with the lead
- [x] SOP — `docs/sop/2026-09-14-learning-academy.md`
- [ ] FE integration guide (`docs/fe-integration-guide-learning.md`) — waits on the live e2e
      captures
- [ ] _Deferred:_ **Replace the placeholder catalog with real content — REQUIRED before go-live** ·
      move the catalog into the DB when Module 25.4 lands · Health Score signal as a
      recommendation sort key · PDF rendering, sharing and a public certificate verification
      endpoint (jobs are enqueued, nothing renders them) · private lesson notes ·
      ~~AI recommendations + reason line (Module 03)~~ · notifications (Module 20) · video hosting
      (`video_ref` only) · un-completing a lesson — see SOP Follow-ups
- [x] **AI shelf-level `recommendation_reason` (Module 03 deferred AI upgrade)** — shipped
      2026-09-23 on `feat/module-03-deferred-ai-upgrades` (migration `0031_learning_recommendations`,
      `ai.learning.recommendations` worker). Struck through above; see its own reconcile entry
      under "Upcoming" and SOP `docs/sop/2026-09-23-deferred-ai-upgrades.md`. Per-course reasons
      and a Health-Score-weighted recommendation sort key remain unbuilt follow-ups.

**Academy BE gaps (2026-10-22, branch `feature/academy-be`, migration `0069_academy_content`; PR pending):**
- [x] D-ACA-1 content: `content/academy/` markdown (8 courses x 3 lessons covering all 6 stages, 6 stage paths, 10 articles; every file `review_status: draft`, exposed by the API) + idempotent loader `python -m app.services.learning.content` (validates, upserts by slug, prunes; wired into the prod `migrate` step; `content/` copied into the image) — gap 6
- [x] Content review (2026-10-25): Adebayo approved all 48 files; every file is now `review_status: reviewed` (`chore/academy-content-reviewed`)
- [x] Catalog moved to the DB (`academy_courses`, `academy_lessons`, `academy_paths`, `academy_articles`); `[Placeholder]` titles gone; course `description` + `outcomes` (gap 4); paths embed ordered courses with progress (gap 13)
- [x] D-ACA-2 video: strict 11-character YouTube id, `video: {provider, id, embed_url}` or `null`, never `placeholder://` — gap 5 (BE half)
- [x] D-ACA-5 certificates: `learning.certificate.generate` handler registered (jobs no longer fail "no handler"), reportlab PDF with QR, `GET /learning/certificates/{id}/pdf` owner only (404 for anyone else, 409 until rendered), `holder_name` + `CFZ-XXXX-XXXX-XXXX` credential ID, public rate-limited `GET /verify/{code}` (minimal fields), LinkedIn add-to-profile URL (`ACADEMY_LINKEDIN_ORG_ID` hook) — gaps 1, 7, 17
- [x] Articles: `GET /learning/articles/{id}` reader with `related`, `?q=&tag=` filters — gap 8
- [x] Private lesson notes `GET/PUT /learning/lessons/{id}/notes` (per user, never searched, never in prompts) — gaps 2, 14
- [x] D-ACA-4 progress: optional `position_s`; course summary `last_lesson_id`, `next_lesson_id`, `position_s`; `continue_watching` only started courses — gap 16
- [x] D-ACA-3 recommendations: stage + Assessment/Validation gaps, one reason per hero course, regenerated on stage or gap change, strict-schema walker test, fenced prompt inputs — gap 9
- [x] Notifications `learning.course.completed` and `learning.course.recommended` (F + TM, in-app) — gap 10
- [x] Global search indexes courses and articles (F + TM), never notes — gap 20
- [x] Live e2e `e2e/test_learning.py` (captures + a real PDF), FE guide `docs/fe-integration-guide-academy.md`, SOP — gap 23
- [x] Gap 24 decided: `learning.course.completed` stays an audit event + notification; no Roadmap or Health coupling
- [ ] FE slice (rows 3, 11, 12, 15, 18, 19, 21, 22 and the FE halves of 4 to 8, 10, 13, 14, 17), then the live re-walk with a real video, a downloaded PDF and a LinkedIn link that opens
- [x] LinkedIn company id `146743971` is the `ACADEMY_LINKEDIN_ORG_ID` default (2026-10-24, branch `chore/academy-linkedin-org-id`); certificates link the Cofoundaz page
- [ ] Adebayo's review of the 8 courses and 10 articles (flip `review_status`), real videos (`video:` front-matter)
- [ ] _Deferred:_ team-progress view, CMS (Module 25.4), embedded PDF font for non-Latin names, a revoke endpoint

## 🟢 Module 09 — Validation Hub — *shipped on branch `feat/validation-hub`, in review (PR #103)*

_The "prove it before you build it" workspace: assumptions on a four-column board (untested →
testing → validated/invalidated), experiments and smoke tests with their metrics, interview notes,
and surveys answered **by the public**. Sixteen member routes under `/api/v1/validation` for
founders and team members only, plus **two unauthenticated routes** — read a survey form by token,
and submit an answer set. Migration `0041_validation` (renumbered five times as 03/08/10/Finance-12 merged ahead).
Spec `docs/superpowers/specs/2026-09-20-validation-hub-design.md` (D1–D10 agreed with the lead),
plan `docs/superpowers/plans/2026-09-20-validation-hub.md`, SOP
`docs/sop/2026-09-24-validation-hub.md`._

**Build (Tasks 1–7):**
- [x] Scope + locked decisions D1–D10 agreed with the lead (token-addressed public endpoint with a
      public read alongside it · 20/minute per-route rate limit · anonymous responses, repeats
      allowed · MVP feedback cut from v1 · AI synthesizer and script generation stubbed as enqueued
      jobs · JSONB question schema with caps · free assumption transitions, events only on a real
      change · derived evidence counts · JSONB assumption links)
- [x] Six enums + five models (`assumptions`, `experiments`, `interviews`, `surveys`,
      `survey_responses`) + migration `0041_validation` (chains off `0040_finance_runway`, sole
      alembic head, `alembic check` clean) — per-table `startup_id` indexes, unique
      `surveys.token_hash`, CASCADE FKs, server-side defaults, **no `user_id` on responses**
- [x] Question/answer validation (`app/services/validation/questions.py`) — types
      `choice|scale|nps|open`, server-assigned stable ids kept across edits, caps of 50 questions,
      20 options and 4 000 characters per open answer, a blank answer rejected for a required
      question; every message safe to show the public
- [x] Assumptions + experiments service — free status transitions publishing
      `validation.assumption.validated|invalidated` only on an actual change into those states ·
      `evidence_counts` derived on read from linked experiments and interviews · `link_ids`
      rejecting assumptions outside the workspace (422) and dropping repeats · smoke-test
      conversion returning 0.0 rather than dividing by zero, and capped at 100%
- [x] Interviews + surveys service — filters by segment, verdict and assumption; survey token
      minted on first open, only its SHA-256 hash stored, raw value returned **once**; analytics
      with per-option counts (including unpicked options), scale/NPS counts + averages, answered
      counts for open questions, and a completion rate that counts only non-blank answers
- [x] Public surface (`app/services/validation/public.py`) copying Module 18's share/sign pattern —
      uniform 404 for unknown/draft/closed, acknowledgement-only reply, nothing about the
      respondent stored beyond `submitted_at`
- [x] **`Limiter` moved from `app/main.py` to `app/core/rate_limit.py`** (behaviour unchanged) so
      endpoint modules can carry per-route limits without a circular import; the public submit
      routes each take one at `20/minute` — the project's first. `tests/api/test_rate_limit_key.py`
      had its import updated to the new home
- [x] 16 member routes + 2 public routes + schemas + router registration at `prefix="/validation"`;
      write handlers commit
- [x] Tests — 148 validation tests (models 6 · migration 2 · questions 9 · assumptions 8 ·
      experiments 10 · interviews 6 · surveys 8 · public 7 · API 92) · full project suite **1,695
      passed**, coverage **97.12%** (floor 95) · ruff / black / mypy clean
- [x] Smoke openapi surface — the fourteen validation route shapes added to `e2e/test_smoke.py`
- [ ] Live E2E journey (`e2e/test_validation.py`, written: onboard → assumption → survey built and
      opened → **public form read and answered with no authentication** → wrong token 404 →
      analytics → experiment + interview linked → assumption validated with evidence count 2; 12
      captures) — **not yet run**; the e2e runner needs Poetry on the host, so CI runs it first
- [x] SOP — `docs/sop/2026-09-24-validation-hub.md`
- [x] **Review round 1 (2026-09-29, PR #103)** — rebased onto `develop` and renumbered
      `0035_validation` → `0039_validation` off `0038_marketing_metrics` (single head restored) · PR
      retargeted `main` → `develop` · later renumbered `0039_validation` → `0041_validation` off
      `0040_finance_runway` after Finance Slices 1–2 merged · blank answers rejected for required open questions and
      excluded from the completion rate · `link_ids` dedupes · `/scripts/generate` validates its
      assumption links · explicit `20/minute` on the public read · conversion capped at 100%.
      _Deferred with reasons:_ a live 429 test, and a size cap on an experiment's `config`/`metrics`
      JSONB. _Noted:_ the public routes key their limit on source IP, so `X-Forwarded-For` must be
      set and trusted behind nginx — see SOP Operate
- [ ] FE integration guide (`docs/fe-integration-guide-validation.md`) — written from the response
      builders with a provenance note; **regenerate from the real captures after the first e2e run**
- [ ] _Deferred:_ AI Insight Synthesizer + interview-script generation (stubs enqueue
      `validation.synthesize` / `validation.scripts.generate`, nothing drains them until Module 03)
      · hosted smoke-test pages · MVP feedback + theme clustering (PRD 09.7) · a members-only route
      to read raw open answers · delete routes · survey token rotation/expiry and response
      de-duplication · a join table for assumption links · notifications (Module 20) subscribing to
      the validation events — see SOP Follow-ups

## ✅ Module 23 — Team — *invitations 2026-10-17; light page merged: #200 (`a8832a15`, 2026-10-29); `GET /team/members` founder + team member only: #240 (2026-11-12); lead re-walk 2026-11-12 partial (FE fixes tracked in the FE repo)*
- [x] `POST /team/invitations` (founder, any time, 1 to 20 rows, PRD roles; 10/min per user + 50/workspace/day) and a real
      `/invite/{token}` link in the invitation email (previously token-only). Branch `feat/workspace-invites`; SOP
      `docs/sop/2026-10-17-team-invitations.md`; guide `docs/fe-integration-guide-team-invitations.md`.
- [x] Members list / role change / remove / leave / resend-revoke invite / audit (#200, light page, PRD overridden 2026-10-29)
- [ ] _Not built (PRD 23.1-23.5 beyond the light page):_ grants matrix, team tasks, directory (unverified whether Adebayo wants them; not in the deferral list)

## ✅ Module 19 — Calendar — *MERGED to `develop` (PR #119, `6a5ab90`, 2026-10-12; migration `0046_calendar`)*

_The planning layer: **events** of four types (milestone / meeting / deadline / task) on a
per-workspace calendar, plus a **read-only projection of Roadmap's existing milestones**. Six
routes under `/api/v1/calendar` for founders and team members only — **accountant is deliberately
excluded**, unlike Finance. The single list endpoint (`date_from` + `date_to` + optional `type`)
powers Month, Week **and** Agenda; grouping and formatting stay on the front end. Migration
`0046_calendar` (one new table). Spec
`docs/superpowers/specs/2026-10-05-module-19-calendar-design.md` (D1–D13 agreed with the lead),
plan `docs/superpowers/plans/2026-10-06-module-19-calendar.md`, SOP
`docs/sop/2026-10-06-calendar.md`._

**Build (Tasks 1–5):**
- [x] Scope + locked decisions D1–D13 agreed with the lead (milestones are a read-only Roadmap
      projection, never a second table · no cross-module aggregation · external sync deferred ·
      founder + team_member writes and reads · naive wall-clock dates and times · no domain events ·
      `description` capped at 2 000 · `all_day` + a time → 422 · single events only · the
      "+ Milestone" button creates a calendar **event**, not a roadmap milestone · `all_day`
      declared, never inferred · the Milestones tab reads one store and writes to another)
- [x] FE cross-check against the real prototype (`../cofoundaz`, cloned 2026-10-06) — the mock
      contradicts the API in five places (time shown three different ways, a literal `'All day'`
      string, `type` capitalized in Agenda but lowercase elsewhere, `dueDate` as pre-formatted
      prose, and the Milestones tab mixing two stores); all five written into the FE guide
- [x] One enum + one model (`calendar_events`) + migration `0046_calendar` (chains off
      `0045_finance_model`, sole alembic head, `alembic check` clean) — `startup_id` and
      `created_by` indexes plus a composite `(startup_id, event_date)` for the range query,
      `created_by` **SET NULL** so a departing user does not take the team's calendar, naive
      `Time` columns, `all_day` server-default `false`
- [x] Events service (`app/services/calendar/service.py`) — range + type filtered list ordered
      `event_date ASC, start_time ASC **NULLS FIRST**, created_at ASC` (untimed and all-day events
      sort to the top of their day); `_check_times` shared between create and update, with update
      validating the **merged** row so a partial PATCH cannot leave a state a create would refuse
- [x] Milestones projection (`app/services/calendar/milestones.py`) — the three-table join
      `RoadmapMilestone → RoadmapPhase → Roadmap` filtered on `Roadmap.startup_id`, which **is**
      the tenancy boundary since `RoadmapMilestone` has no `startup_id`; `calendar_status` derived
      from `status` + `due_on` in a deliberate order (done beats overdue beats in-progress).
      Mirrors `_due_overdue_milestones` but deliberately drops its `Startup.deleted_at` join (that
      function scans every workspace) and its config-dependent `_local(now)` clock
- [x] 6 routes + schemas + router registration at `prefix="/calendar"`; write handlers commit;
      `HH:MM` guaranteed by a `field_serializer` rather than by convention at each call site
- [x] Tests — 61 calendar tests (models 6 · migration 2 · events service 20 · milestones service
      16 · API 17) · ruff / black / mypy clean · single head `0046_calendar`
- [x] Smoke openapi surface — the three calendar route shapes added to `e2e/test_smoke.py`
- [ ] Live E2E journey (`e2e/test_calendar.py`, written: onboard → four events across a month
      (timed, all-day, untimed, milestone-typed) → Month range → Week range → type filter → read
      → move the time → clear it with an explicit null → all-day-plus-a-time 422 → merged-row PATCH
      422 → delete → milestones projection → cross-tenant 404; 17 captures) — **not yet run**; the
      e2e runner needs Poetry on the host, so CI runs it first
- [x] Full project suite — **2,140 passed, 0 failed** (api 942 · services 600 ·
      db/core/platform/worker 557 · Alembic round-trips 41), run in four parts because one
      invocation now exceeds the driving tool's 30-minute limit; a single combined run also reached
      93% with 2,011 passed and 0 failed before being stopped on time
- [ ] Coverage figure — **not captured locally** (only printed at the end of a complete run, which
      never finished inside the time limit); CI enforces the 95% floor on the PR and the number
      goes into the SOP from there
- [x] SOP — `docs/sop/2026-10-06-calendar.md`
- [x] FE integration guide (`docs/fe-integration-guide-calendar.md`) — **regenerated from 17 live
      captures** (`e2e/_captures/calendar/`, e2e 66/66, 2026-10-12); unit-only claims labelled, §5
      verification table
- [ ] _Follow-up:_ POST cross-field time-rule 422 returns `field: ""` + `"Value error, "` prefix
      (PATCH names `start_time`); make create name the field so the modal can highlight it
- [ ] _Deferred:_ multi-day events (one `event_date`, no `end_date`) · external Google/Outlook/Apple
      sync, and with it the whole Sync tab · cross-module aggregation into the Agenda · the reminder
      scheduler and its domain events · sync preferences · recurring events · unioning roadmap
      milestones with milestone-typed events into one Milestones list (v2) · pagination or a span
      cap on the events list · `tasksInfo`, `AgendaItemData.subtitle` and the quarter-count header
      (no backend source) — see SOP Follow-ups

### Module 19 — Calendar: PRD completion, BE (2026-10-27, branch `feature/calendar-be`, migration `0079_calendar_meetings_sync`)

_Gap list `cofoundaz/docs/checklist/calendar-prd-gaps.md` (rows B1 to B13). Decisions D-CAL-1 to D-CAL-9 there. SOP
`docs/sop/2026-10-27-calendar-be-meetings-sync.md`, FE guide `docs/fe-integration-guide-calendar-v2.md`. The earlier "Deferred" items
for multi-day events, external sync and the reminder scheduler are now built (below). PR pending._

- [x] Feed `GET /calendar/feed?date_from&date_to&layers` (milestone, compliance (empty until Legal), meeting, team, marketing, external, busy), 366-day cap
- [x] Event fields: `end_date`, `timezone`, `location`, `video_url`, `visibility` (private = creator + invitees)
- [x] Meetings: CRUD, attendees (internal by email match, external), agenda, invites with `.ics` (REQUEST/CANCEL, SEQUENCE), invited-only read for other roles
- [x] AI summary (D-CAL-1, no bot): paste notes, summary + decisions + action items, per-item assignee, "Add all to tasks", retry after a failure
- [x] Reminder rules (PRD defaults, founder edits, reset) + scheduler scan + 3 notifications (`calendar.reminder`, `.meeting.invited`, `.meeting.summary_ready`)
- [x] Google sync: per-user OAuth with signed single-use state, Fernet tokens, refresh, `needs_attention`, pull (incremental + 410 resync), push (hash diff, edit, delete), direction + calendar picker, Sync now, disconnect + revoke, 15-minute worker job
- [x] Milestones: `days_left`, `tasks_done/total`, `summary`
- [x] Tests: 81 new (sync 32, meetings 26, feed/reminders 23) + live e2e `e2e/test_calendar_meetings_sync.py` against the in-process Google fake
- [ ] **Real Google round trip with a test user** (cannot run headless; Adebayo) and Google verification (D-CAL-3)
- [ ] _Deferred:_ Outlook sync (paths reserved), meeting bot, compliance layer data (Legal), dashboard Upcoming and global search reading the feed (B14), recurring events

**Dev-environment note (2026-10-06):** the local dev database was still stamped `0038_validation`,
the number Module 09 carried on its branch before being renumbered to `0041_validation` at merge,
so Alembic refused to run and the database was also missing all six Finance tables. Rebuilt from
zero. The test suite builds its own schema from the models, so nothing was lost.

## 🟡 Module 13 — Legal & Compliance — *slice 1 MERGED: #214 (`3386fc06`, 2026-11-13, migration `0106_legal`), disclaimer fix #248; slice 2 (Advisor Requests) BUILT by Victoria and finished by us on `fix/legal-advisor-requests-finish` (migration `0113_legal_advisor_requests`, chained after `0114`; review Lows applied 2026-12-14; supersedes #254/#265); slice 3 in progress (L3-A merged #279, L3-B PR #280)*

_Three data-backed surfaces under `/api/v1/legal`: **entity formation** (a per-jurisdiction
checklist whose steps live in code — only progress is stored), the **IP tracker** (trademarks,
patents, copyrights, domains, with a derived `expired`), and the **compliance calendar** (filings
with a derived due status, drift-free recurrence and an optional private proof of filing), plus two
scheduled reminders. The first module whose **read set is wider than its write set**: founder +
team member + **legal advisor** read, founder + team member write. Spec
`docs/superpowers/specs/2026-10-17-module-13-legal-compliance-slice1-design.md` (D1–D24), plan
`docs/superpowers/plans/2026-10-22-module-13-legal-compliance-slice1.md`, SOP
`docs/sop/2026-11-13-legal-compliance-slice1.md`, gap list FE repo
`docs/checklist/legal-prd-gaps.md` (47 rows, D-LEG-1..8)._

**Build (Tasks 1–7):**
- [x] Six checkpoints settled with the lead (2026-10-15) — legal-advisor read-only on all three
      surfaces · `legal_entities` deferred · recurrence in scope · IP → compliance link deferred ·
      "today" is the UTC date, shared by the derived statuses and the reminders · two jurisdictions
      with honest content rather than ten with placeholders
- [x] Four enums + `LEGAL_ROLES` + three models + migration `0107_funding_grants` — `legal_formation_progress`
      (unique on `(startup_id, jurisdiction, step_key)`, so a row's existence **is** the tick and
      switching jurisdiction never wipes ticks), `ip_assets`, `compliance_items` (self-referential
      `previous_item_id` with a UNIQUE that makes a second spawn a no-op, `anchor_day` for the
      recurrence anchor, composite `(startup_id, due_on)`)
- [x] Formation catalog in code (`catalog.py`, like `health_score/config.py`) + progress service +
      three routes; money as integer minor units + ISO-4217 code, both `null` meaning "fee unknown"
      rather than a `0` that reads as "free"
- [x] IP asset CRUD with `expired` **derived** from `renewal_on` against today — the FE's add drawer
      cannot create it, so it is never stored
- [x] Compliance item CRUD with derived `upcoming`/`due_soon`/`overdue`/`done`, and recurrence
      anchored on the stored day-of-month so a series on the 31st reads 31 Jan → 28 Feb → **31 Mar**
      rather than drifting backwards
- [x] Optional proof of filing — **magic-byte sniff that ignores the client's `Content-Type`**,
      `save_private`, and the row carries the API route rather than a storage address
- [x] Two scheduled reminders (compliance 14/7/1 + overdue; IP renewal 14/7/1) reusing `_claim` for
      idempotency, collapsing to the most urgent threshold and burning the looser ones via
      `also_claim`; notifications scoped through `AUDIENCE`, which drives the read filter as well as
      fan-out
- [x] Tests — **211 legal tests** (models 13 · services 101 · API 52 + proof 16 + notifications 9 ·
      worker 18 · migration 2) · ruff / black / isort / mypy (533 files) / bandit clean · one
      alembic head
- [x] Live E2E journey (`e2e/test_legal.py`) — **run and passing**, 20 captures in
      `e2e/_captures/legal/`. Note `scripts/e2e_run.sh` cannot run on a Windows host (it needs
      `docker compose` **and** `poetry`, which live on opposite sides of the container wall); boot
      uvicorn inside `cfz-test` instead — see SOP Verification
- [x] FE integration guide `docs/fe-integration-guide-legal.md` — every body pasted verbatim from
      those captures
- [x] **Review round 1 (2026-11-13)** — migration re-chained `0067` → `0087` → `0104` → `0106_legal`
      as develop moved five times in a day (its numbering is no longer sequential: `0105` chains on
      `0101`, `0102` on `0103`, so re-chain against `alembic heads`, never the highest number) · the
      pushed file had been renamed without its contents being committed, leaving two heads · proof
      upload hardened after Finance gained `sniff_receipt`/`save_private` *subsequent* to the copy ·
      merged from `develop` with a merge commit, no force-push
- [x] **Finish round (2026-11-13)** — D-LEG-5 built: `GET …/compliance-items/{id}/proof` streams the
      private file (reader roles, 404 for none/cross-tenant, 403 excluded roles) · IP renewal and
      compliance reminders re-arm when the date moves (`scope_key` carries the date) · D-LEG-6 built:
      overdue is a critical type, legal events in the Deadlines filter · CI fixes (em dash, audience
      test, CodeQL asserts) · live journey re-run, two new captures · D-LEG-1..8 are lead defaults
- [ ] **Deferred 2026-11-13 (tech-debt sweep):** CodeQL assert-with-request pattern — 25 sites in the legal tests. The job is **report-only by
      design** (`codeql.yml`) and the pattern appears **858 times across 104 test files**, so this is
      a repo-wide convention question, not a legal one
- [ ] _Deferred:_ `legal_entities` + the entity summary card (PRD 13.1) · IP renewal → linked
      compliance item (PRD 13.4) · `owner` and linked docs on a compliance item (PRD 13.5) · proof as
      a Documents record (`proof_doc_id`) rather than a key on the row · scheduler batch cap +
      `ScheduledRun` anti-join, deleting stored proof after the commit — see SOP Follow-ups
**Slice 2 — 13.6 Legal Advisor Requests (gap rows 41 to 47), built 2026-11-22, lead-reviewed and remediated 2026-12-07:**
- [x] Product calls first, as asked: `D-LEG-9..15` (accepted 2026-11-18) and `D-LEG-16..18`
      (accepted 2026-11-19 with two conditions), all in FE repo `docs/checklist/legal-prd-gaps.md`.
      `D-LEG-16` came out of reading Documents before writing code: `DocumentGrant` and
      `DocumentVersion` exist only for rich documents, so neither covers the uploaded PDF a
      founder actually wants reviewed
- [x] One table + status enum + migration `0113_legal_advisor_requests` — nullable `document_id` /
      `file_id` with `ck_advisor_requests_target` enforcing exactly one, mirroring
      `ck_document_shares_target`; `returned_file_id` for the draft that comes back
- [x] Founder side: create (validating the attachment, the scan and the advisor's live membership
      **before** the insert), list with a `status` filter, read
- [x] **Reads scoped by role in one place** — writers see the workspace's requests, an advisor sees
      only the ones naming them, and another advisor gets the same **404** as a foreign id. Caught
      as over-exposure in review of my own task 2 commit, where `_legal_reader` let any advisor
      read every request in full shape
- [x] The attachment read: **the request is the permission**, so no grant row and no share token,
      and cancelling ends access with nothing to revoke. A rich document is rendered to PDF the
      way the data room renders one, carrying the not-legal-advice footer
- [x] Review Lows applied 2026-12-14: one request is a **404** for any role outside Legal and any
      non-member (D-LEG-16); ASCII download name drops `\`; the draft upload is stored before the
      row lock and the status re-read under it; deleting a document or file removes its request
      threads (and the 0113 downgrade does); re-chained 0113 after 0114
- [x] Comment thread on the shared `comments` table (`entity_type="advisor_request"`), no new
      table; the advisor's **first comment** moves the request to `in_review` (D-LEG-17)
- [x] Reviewed draft through **Documents' own upload** (15 MB cap, its allowlist, magic-byte sniff,
      virus scan) per the lead's condition 2, which is why a lawyer can return a `.docx` where
      slice 1's proof sniff took PNG / JPEG / PDF only. **`D-LEG-12`, settled 2026-12-04 after I
      was first overruled and then upheld:** a draft against a **rich document** writes a new
      `DocumentVersion` authored by **the requester** (an advisor can author none, since every
      document write is founder + team member), with `announce=False` so the return notification
      is not doubled; a draft against an **uploaded file** writes none, because file versioning
      does not exist in Documents
- [x] Cancel, terminal: 409 on a repeat and 409 on a completed review, no reopen (D-LEG-14)
- [x] Notification to the named advisor (row 47), delivery narrowed by a recipient function and
      listed in `DIRECT` rather than `READ_ROLES` — the coverage test caught that
- [x] Row 39's API half needs **no new endpoint**: 13.3 calls `POST /advisor-requests` with the
      contract's id, and finds advisors from `GET /team/members`. Documented as §9 of the FE guide
- [x] Tests — **140 legal** (89 API + 29 notification + 22 model and migration) and the **129**
      notification-subsystem tests, run in full because the copy fix touched shared `registry.py`
      · ruff / black / isort / mypy (567 files) / bandit clean · pylint 9.84 · `alembic check`
      reports no new upgrade operations, and the chain applies from an empty database
- [x] Live E2E `e2e/test_legal_advisor_requests.py` — **passed on the first run**, and
      **regenerated in full on 2026-12-07** against the post-review code: 16 captures in
      `e2e/_captures/legal_advisor_requests/`, every id and timestamp in the FE guide traced back
      to that one run
- [x] FE guide `docs/fe-integration-guide-legal-advisor-requests.md` (bodies verified against the
      captures) · SOP `docs/sop/2026-11-22-legal-advisor-requests.md`
- [x] **Review remediation (2026-12-07):** row lock on the three mutating paths · `_own_comment`
      admits `advisor_request` · rate limits on the four write/render routes · an unclean file on
      create is **422 with a `field_errors` entry**, not 409 · `comment_count` on the founder
      shape for row 46's copy · the `legal.advisor_request.returned` notification to
      `CORE_ROLES` · the new category starts with email **off** (D-NOT-2) except the advisor's own
      `created` mail
- [x] **Two things the re-capture caught that no test had:** `comment_count` leaked into the
      advisor's shape, because that serializer works by subtraction and so fails open (now pinned
      to its exact eleven keys) · the return title read "with 1 comments" and called a nameless
      external lawyer "A team member". The plural bug had been **asserted as correct** by my own
      test, which is why review could not see it
- [ ] _Follow-ups:_ `MAX_DRAFT_BYTES` duplicates Documents' private 15 MB cap · repeated requests
      to one advisor do not collapse into a single notification · Low-2, Low-4, Low-5, Low-6 and
      Low-8 left as pre-existing and shared with Documents — see SOP Follow-ups

- [ ] _Not this slice (kept for the record):_ 13.2 / 13.3 / 13.6 Their FE pages exist against the mock hook; the gap list itemises
      them as rows 27–47

### Slice 3: Contract Templates and AI Contract Review (design accepted 2026-12-16, D-LEG-19..33)

- [x] **L3-A: template catalogue** (2026-12-16, branch `feature/legal-s3-templates`, merged #279 `60d784b2`): ten
      Markdown templates in `content/legal_templates/`, six new drafts behind
      `LEGAL_DRAFT_TEMPLATES_VISIBLE`, `GET /legal/templates` and `/{key}`, `legal.jurisdiction` auto-fill.
      SOP `docs/sop/2026-12-16-legal-templates-api.md`, FE guide `docs/fe-integration-guide-legal-templates.md`.
- [x] **L3-B: contracts and the AI contract review job** (2026-12-16, branch `feature/legal-s3-contracts`, migration
      `0115_legal_contracts`, merged #280 `f5ebe482`). SOP `docs/sop/2026-12-16-legal-contracts-review-api.md`, FE guide
      `docs/fe-integration-guide-legal-contracts.md`
  - [x] `contracts`, `contract_reviews`, `advisor_requests.contract_id` (in 0115, so L3-C needs none); round trip + `alembic check` clean
  - [x] PDF + DOCX (tables in order) + rich document text extraction; 422 no text / too long (48k, never truncated) / unsupported / unreadable; 409 not clean
  - [x] `POST/GET/PATCH/DELETE /legal/contracts`, `POST/GET /legal/contracts/{id}/reviews`; dedupe by content hash; 20/hour per workspace (canonical UUID key)
  - [x] `ai.legal.contract_review` job, wrapped (no commit in the SAVEPOINT), tested through `runner.run_once`; strict schema; excerpt guard; budget pre-flight 429; `reconcile()`
  - [x] `legal.contract.flagged` to F + TM (D-LEG-28); legal advisor scoped to linked live requests (D-LEG-25)
  - [x] 44 new tests; live journey (40 captures, canned model) + one real-model run (1.8k to 2.6k tokens per short contract)
  - [x] Opus review fixes on #280: 12k completion limit, a reply cut off at it fails once (`output_truncated`, no paid retries); pre-flight needs room for a worst-case review (create, re-run and in the job); success debit on its own session; `legal.contract.flagged` in-app only (never emailed); extraction stops past the cap, DOCX body over 10 MB refused; 8 new tests, live journey re-run (captures unchanged)
- [x] **L3-D: slice-1 fold-ins** (2026-12-17, branch `feature/legal-s3-foldins`, migration `0116_legal_foldins`, PR open, not merged). SOP `docs/sop/2026-12-17-legal-foldins-api.md`, FE guide `docs/fe-integration-guide-legal-entity-compliance-owners.md` (39 live captures)
  - [x] `legal_entities` + `GET/PUT /legal/entity` (F + TM write, LA reads, others 403); `options` lists in the response; feeds `legal.jurisdiction`, `legal.entity_name`, `legal.reg_no` auto-fill and the contract review prompt (gap row 8, D-LEG-31)
  - [x] `compliance_items.owner_id` (live F or TM, else 422), `?owner_id=` filter, series keeps its owner; `compliance_item_links` (document or file, one CHECK, idempotent add, `POST/DELETE /compliance-items/{id}/links`); advisor sees links without names (gap row 22, D-LEG-32)
  - [x] `legal.compliance.assigned` to the new owner; reminders carry `owner_id` (the owner already received them)
  - [x] 36 tests + live journey (39 captures); round trip + `alembic check` clean
  - [ ] Rows 9, 15, 21 deferred (D-LEG-33)
- [x] **L3-C: generate and the two hand-offs** (2026-12-16, branch `feature/legal-s3-handoffs`, no migration, PR to
      `develop` open, not merged). SOP `docs/sop/2026-12-16-legal-generate-handoffs-api.md`, FE guide
      `docs/fe-integration-guide-legal-generate-handoffs.md` (41 live captures, canned model)
  - [x] `POST /legal/templates/{key}/generate`: document + `source=template` contract + one review (D-LEG-22); over budget the draft is kept and the review is `skipped_budget`; required fields enforced after auto-fill; hidden drafts 404 in production; founder agreement 404
  - [x] `POST /legal/contracts/{id}/send-to-advisor` (D-LEG-30): slice 2 `create_request` in-process, linked both ways, slice 2 notification; shares slice 2's 30/hour counter; request detail returns `contract_id`
  - [x] `POST /legal/contracts/{id}/accept` (D-LEG-27): gate reads the review of the text being signed (by content hash; Opus review fix); 422 `HIGH_RISK_NOT_ACKNOWLEDGED` (with `high`), 422 `CONTRACT_NOT_REVIEWED` unless confirmed, PDF export for documents (deduped per version), 422 `CONTRACT_NOT_SIGNABLE` for DOCX, 409 `CONTRACT_ARCHIVED`, `sign_path`
  - [x] `signature` on every contract, read from Documents' signature requests (awaiting, complete, cancelled)
  - [x] Slice 2 docstring: an unscanned file is a 422 on `file_id`, not a 409 (gap row 57)
  - [x] 43 new API test cases (every role, other workspace 404, hidden draft in production, high-risk confirm, DOCX refusal, signed state); live journey incl. a real public signature
- [ ] Name a lawyer to review the template text (D-LEG-20), and set
      `LEGAL_DRAFT_TEMPLATES_VISIBLE=true` in the staging env file

## ✅ Deployment & Infrastructure — *on `chore/production-deployment-hardening` (PR #18, open)*

_Production docker/compose hardening, CI/CD pipeline rework, and a real readiness endpoint —
verified locally, and the CI workflows have now had a first real run on GitHub
(which found four defects, since fixed). Nothing has touched a real VPS. See
`docs/sop/2026-08-27-production-deployment-hardening.md`._

- [x] `docker-compose.prod.yml` — no host-published Postgres/Redis, `migrate` one-shot gated by
      `service_completed_successfully`, resource limits, json-file log rotation, own compose
      project name so `down -v` can't touch the dev stack's volumes. **Superseded 2026-08-29:**
      the project name is now `${COMPOSE_PROJECT_NAME:-cofoundaz-api-prod}` and the fixed
      `container_name:` keys are gone, so one file serves both stacks — see the nginx section
- [x] `docker-compose.yml` made honestly dev-only
- [x] Production `Dockerfile` rewritten — Poetry 2.2.1 (was 1.8.4, couldn't read the
      lock-version 2.1 lockfile), tini + gunicorn/uvicorn workers, `libpq-dev`/pip/setuptools/wheel
      removed from the runtime image (396 MB → 376 MB)
- [x] `poetry.lock` un-gitignored and git-staged for reproducible builds
- [x] `.dockerignore` inverted to deny-by-default; `.env.production.example` added; real-looking
      `SECRET_KEY` in `.env.example` replaced with a placeholder
- [x] CI (`ci.yml`): 1 job → **10**. First pass took it to 6 — `lint` (now incl. mypy), `test` on Postgres 17 with a 95%
      coverage gate, `migrations` (single-head + fresh upgrade + `alembic check` + downgrade
      round-trip), `e2e`, `security` (gitleaks + Semgrep + pip-audit), `build` (image + smoke +
      Trivy); plus a shared `setup-python-poetry` composite action, SHA-pinned actions,
      least-privilege `permissions:` and concurrency groups. The scanning wave added 4 more —
      `quality`, `trivy-repo`, `dependency-review`, `sonarcloud` — leaving 8 jobs fully parallel,
      `sonarcloud` on `needs: [test]`, and `build` on
      `needs: [lint, quality, test, migrations, e2e, security, trivy-repo]`
- [x] **CI restructured to be event-dependent** (2026-09-03) — `sonarcloud` and `trivy-repo`
      removed outright (see the cost-model comment atop `ci.yml`: `sonarcloud` was inert with no
      `SONAR_TOKEN` and had never produced a finding; `trivy-repo` duplicated `pip-audit` on CVEs
      and duplicated the image scan already inside `build`), leaving **8 jobs** split by what
      each *event* can actually prove rather than all 8 firing on both `push` and `pull_request`.
      `lint` / `test` / `security` run on every push to `develop` **and** on a non-draft PR into
      `develop` (~5 min) — the safety net for a direct push that bypasses PR review entirely.
      `migrations` / `e2e` / `quality` / `build` / `dependency-review` run **PR-only** (~+6 min);
      re-running them on the merge commit would re-test a tree that was green minutes earlier.
      `build` now needs `[lint, quality, test, migrations, e2e, security]` (`trivy-repo` dropped
      from the list along with the job). Draft PRs cost nothing — every job carries an explicit
      `github.event.pull_request.draft == false` guard, and GitHub does not skip drafts on its
      own. `main` is absent from every trigger in this file: a PR from `develop` to `main` runs
      nothing, and neither does a push to `main` (that fires `cd-production.yml` instead) —
      because `main` is required to be a fast-forward of `develop`, the tree arriving there
      already passed the full suite once, and re-running it would bill for testing the same tree
      a third time. Previously ~100 runs across 3 days exhausted the private repo's 2,000
      min/month Free-tier allowance and every job started failing in 2 seconds with zero steps —
      indistinguishable from a real failure unless you know to check the billing page. See
      `docs/deployment/BRANCHING.md`
- [x] `GET /api/v1/health/ready` — checks Postgres + Redis, `503` naming the failed dependency,
      no DSN leak (7 tests); `/health` kept as a cheap liveness check
- [x] Security-exception scaffolding — `.trivyignore` / `.github/security/pip-audit-ignores.txt`
      created, currently suppress nothing
- [x] Semgrep (CI ruleset, severity ERROR) verified clean locally — exit 0, no findings
- [ ] **Code scanning** — `codeql.yml` authored, `actionlint` clean, **NEVER EXECUTED**
      (CodeQL cannot run locally). Own workflow: needs a weekly cron, which in
      `ci.yml` would run the whole pipeline weekly). Python `security-and-quality`
      suite, report-only. Complements Semgrep: CodeQL does interprocedural
      dataflow/taint tracking, Semgrep is single-window pattern matching
- [x] **Quality scanning** — `quality` job: pylint wired up at last (it was a
      declared dev dep CI never ran) with a scoped `[tool.pylint]` config,
      **9.94/10** measured, gate `--fail-under=9.5`; radon complexity/MI report
      (301 blocks, average **A (2.30)**, every module MI **A**); hadolint on the
      Dockerfile at the strictest threshold
- [x] Complexity gate via ruff `C901` (`max-complexity = 12`; measured worst is
      `validate_answer` at 11) — one enforcer, radon reports only
- [x] **bandit** Python SAST in the `security` job — 3 findings, all false
      positives, fixed with inline `# nosec` + written reasons; now exits 0
- [x] **hadolint** — DL3066 FIXED (`USER 1000:1000`, not ignored); only DL3008
      ignored, with justification in `.hadolint.yaml`. Exits 0
- [x] **Trivy beyond the image** — `trivy fs` (report-only; finds the locked graph
      incl. unfixable `ecdsa CVE-2024-23342`, plus 0 secrets) and `trivy config`
      (BLOCKS; **0 misconfigurations** on the hardened Dockerfile)
- [x] **SBOM** — CycloneDX 1.7 from the built image, **174 components** (173 library +
      1 operating-system), ~301 KB — generated and counted locally
- [ ] SBOM as a *workflow artifact* (`sbom-cyclonedx-<sha>`, 90-day retention) —
      **NOT VERIFIED**, never uploaded; likewise the SLSA provenance + SBOM
      attestations CD attaches to the GHCR manifest, since no GHCR push has happened.
      cosign signing was deliberately declined — CD deploys the digest it just built,
      and without a `cosign verify` gate that can refuse a deploy a signature is ceremony
- [ ] **`dependency-review`** job on pull requests — authored (blocks a PR that
      *introduces* a high-severity or copyleft-licensed dependency); **NEVER EXECUTED**,
      it needs a real PR to diff a manifest against a base commit
- [ ] **`.github/dependabot.yml`** — pip / github-actions / docker, authored; what keeps
      the SHA and digest pins moving rather than rotting (pinning *without* an update
      mechanism is strictly worse than not pinning). **NEVER RUN** — needs enabling, and
      the Docker digest PRs specifically need confirming (see follow-ups)
- [x] Distinct SARIF `category:` per scan mode (semgrep / codeql / trivy-fs /
      trivy-config / trivy-image) so Security-tab results don't overwrite
- [x] All **18** Action SHA pins verified against the live GitHub API — zero
      mismatches; every action input validated against its pinned `action.yml`
- [x] `make quality` / `make scan` / `make sbom` reproduce the CI scanning locally —
      `make quality` exit 0; `make scan` runs 6 stages (bandit PASS, Semgrep PASS,
      gitleaks "no leaks found", `trivy config` PASS, `trivy fs` 7 HIGH and continues
      as report-only, `trivy image` 6 HIGH → exit 1, blocking as designed)
- [x] `bandit ^1.9.4` + `radon ^6.0.1` added as dev deps — resolution clean, **8 installs,
      0 updates** to existing packages; `pylint` was already declared but CI never ran it
- [x] **`python-multipart` 0.0.20 → 0.0.32** (approved) — only that package moved
      (122 packages before and after). `trivy image` **6 → 3**, `pip-audit`
      **16 → 10**, `trivy fs` **7 → 4**. Live consumer is the `/onboarding/logo`
      multipart upload (not login, which is a JSON body); re-verified via 4 logo
      unit tests, 11 auth e2e journeys and the onboarding upload journey
- [x] **Checkov** wired for `github_actions` — **47 passed / 0 failed / 1
      documented skip**; caught `CKV_GHA_7` on `cd.yml` first run. NOT used for
      compose: Checkov 3.3.15 has no `docker_compose` framework (verified — zero
      results), so a compose job there could never fail. **`cd.yml` was since
      deleted and split** (2026-09-03) — the same documented
      `checkov:skip=CKV_GHA_7` comment, with reasoning updated for each
      workflow's actual shape, now lives in both `cd-staging.yml`'s and
      `cd-production.yml`'s `workflow_dispatch` blocks
- [x] **VPS target spec CONFIRMED at 4 vCPU / 8 GB / 80 GB SSD** — restated in
      `docker-compose.prod.yml` and `docs/deployment/` as a confirmed spec rather
      than an assumption. Nominal CPU sums to 4.5 but `api` and `migrate` are
      mutually exclusive (`service_completed_successfully`), so real peaks are
      2.5 (migrating) and **exactly 4.0** (steady state); memory 5632M of 8192M
      leaves 2560M for host + page cache. Connections 42/100 (42%)
- [x] ~~**Staging → production gated pipeline** (2026-08-28) — CD restructured to
      `build-and-push` → `staging-deploy` → `staging-e2e` → `production-deploy`;
      production requires an explicitly-green staging gate and deploys the SAME
      digest staging proved, not a rebuild. Both deploys share one composite
      action (`.github/actions/deploy-stack`) so the logic cannot drift~~ —
      **superseded 2026-09-03.** Promotion needed to become a deliberate act
      (a push to `develop` and a push to `main` are two different events, not
      one event driving both stacks), and that broke the single-workflow
      `needs:` chain this item describes. See **CI/CD — branching restructure
      (staging/production split)** below for the replacement design: two
      workflows plus a registry-carried proof instead of a job dependency.
- [x] **Encrypted environment files** — `scripts/env.sh` (6 subcommands, 3-tier key
      discovery, AES-256-CBC + PBKDF2 100k), `make env-*` wrappers, `.gitignore`
      re-allows `*.enc` while still denying `.env` / `.env.staging` /
      `.env.production` / `.env.key` (proved with `git add --dry-run`)
- [x] **Two corrections to earlier assumptions** — `DEPLOY_PATH` is now a
      per-GitHub-Environment secret so no server path lives in the repo (the
      documented `/opt/cofoundaz-api` never existed); and the deployed env file
      is `.env`, not `.env.production`, throughout compose/Makefile/docs
- [x] **Live staging E2E gate** — `E2E_REMOTE=1` auto-deselects mailbox-dependent
      tests by fixture closure, prints every deselection, and errors if that would
      leave zero tests. Verified `13 passed, 14 deselected` against a live server
- [x] `docs/deployment/ENV_ENCRYPTION.md` + DEPLOYMENT_GUIDE / GITHUB_ACTIONS_SETUP /
      ROLLBACK updated; SOP `docs/sop/2026-08-28-staging-pipeline-env-encryption.md`.
      **2026-09-03 branching restructure** further updated `ROLLBACK.md` and added
      `docs/deployment/BRANCHING.md` (new); SOP
      `docs/sop/2026-09-03-cicd-branching-restructure.md`
- [ ] **SonarCloud** — `sonar-project.properties` committed but INERT; the job
      skips cleanly until a `SONAR_TOKEN` secret exists. Needs a SonarCloud
      account (could not be created here)
- [x] `.gitleaksignore` baselines the one historical `SECRET_KEY` committed to `.env.example` in
      `36ee5d51`; gitleaks over all 158 commits then passes clean
- [x] Full production stack verified locally end-to-end — migration gate, resource limits
      (`docker inspect`), read-only rootfs, graceful shutdown (1s, exit 0), readiness
      `200`→`503` on Redis outage
- [ ] `cd.yml` — **deleted 2026-09-03**, split into the workflows below; superseded, not
      renamed. See **CI/CD — branching restructure (staging/production split)** below
- [ ] `cd-staging.yml` (build/push GHCR + SSH deploy to staging + live E2E gate + mint
      `staging-verified-*` / `verified-sha256-*` proof tags) — authored, **never executed on
      GitHub**
- [ ] `cd-production.yml` (resolve a staging-verified digest + SSH deploy to production; no
      build step at all) — authored, **never executed on GitHub**
- [ ] `live-e2e.yml` (reusable live E2E; called by `cd-staging.yml`, also runnable standalone via
      `workflow_dispatch` against either environment) — authored, **never executed on GitHub**
- [ ] `scripts/ghcr_digest.sh` (resolves a GHCR tag/digest to its manifest digest via the
      registry v2 API; exit 0/2/1 = resolved/missing/error) — authored, **never executed against
      the real registry**
- [ ] _Deferred:_ Trivy/pip-audit CVE debt (`python-multipart`, `starlette`, `ecdsa` via
      `python-jose`) — CI expected red until triaged · real VPS deploy (SSH, nginx, UFW, GHCR
      push/pull) never attempted · CPU reservations are no-ops outside Swarm (memory
      reservations do apply) · `UvicornWorker` deprecated upstream (works on uvicorn 0.32.1)

## ✅ CI hardening & dependency debt — *shipped on `ci/exercise-image-cmd-and-dep-fixes` (2026-08-29)*

_The image's own `CMD` had never been executed by anything. SOP:
`docs/sop/2026-08-29-image-cmd-gate-and-dependency-fixes.md`._

- [x] **Image-CMD gate** (`scripts/image_cmd_check.sh`, BLOCKS in `ci.yml`'s `build` job) —
      runs the image with NO command override against throwaway Postgres/Redis on a
      user-defined network. Asserts the gunicorn `CMD` is still declared, the uvicorn
      worker class loads, `WEB_CONCURRENCY` really drives the worker count (set to 3, not
      the baked default 4, so a hardcoded `--workers` cannot pass), the container reaches
      Docker `healthy` on the image's own HEALTHCHECK timings, `/health` 200,
      `/api/v1/health/ready` 200 with both dependencies ok (JSON-parsed, not grepped), no
      worker churn, and **SIGTERM drains to exit 0, not 137**
- [x] Gate proven to bite before being trusted — an image hardcoding `--workers 2` fails on
      worker count; an image whose PID 1 swallows SIGTERM fails on exit 137, **having passed
      every other assertion**
- [x] Also runnable locally as `make image-check`; `make ci-local` grows a 7th stage
- [x] **PR #22** — `emails` 0.6 → 1.1.2 landed with a real fix: 1.x makes the `mail_from`
      ADDRESS non-optional, and `(None, None)` builds **no `From` header at all**, which
      every MTA rejects while `send()`'s discarded result hides it. Unset
      `EMAILS_FROM_EMAIL` now raises instead of being cast away. `app/platform/email.py`
      → 100% covered (it had **no** SMTP tests before)
- [x] **PR #19** — dev-tooling group landed (mypy 2.3.1, black 26.5.1, pylint 4.0.7,
      ruff 0.16.5, isort 6.1.0, pytest-asyncio 1.4.0, pytest-cov 7.1.0, ipython 9.17.0).
      Its "19 errors" were **ruff `UP042`, not mypy** — ruff runs first, so mypy never
      executed on that PR. Fixed by migrating 19 enums to `enum.StrEnum` after proving it
      safe: `name == value` everywhere, SQLAlchemy persists by name, `alembic check` shows
      no drift, no `str()`/f-string of any member in `app/`, and all 25 live API captures
      unchanged
- [x] **Weekend CI bug fixed** — six `test_mission_generate.py` tests asserted on generated
      mission tasks without pinning the date, so they passed Mon–Fri and failed **every
      Saturday and Sunday** on unmodified `main` (the service correctly returns an empty
      "weekends off" mission). A `weekday` fixture shifts the service's today forward to
      Monday on weekends and is a no-op on a weekday
- [ ] **PR #24 (`gunicorn` 26.2.0) — verified but NOT merged.** Workers, readiness,
      `--graceful-timeout` and graceful-stop exit 0 all hold, but gunicorn ≥ 25.1.0 starts a
      control socket by default under `$HOME`, and our `read_only: true` production container
      logs `[ERROR] Control server error: ... Read-only file system` on **every boot**.
      Needs `--no-control-socket` added to the Dockerfile `CMD` **in the same commit** — the
      flag does not exist in 23.0.0, so landing it first breaks startup outright
- [x] **PR #20 (`production-minor`) unblocked** (2026-08-29) — fastapi 0.136.3 → **0.141.1**,
      uvicorn 0.32.1 → **0.52.4**, httpx 0.27.2 → **0.28.1**, python-dotenv → 1.2.3. The
      blocker was slowapi losing every `include_router` route to fastapi 0.137's
      `_IncludedRouter` (upstream `laurentS/slowapi#281` is open with three unmerged PRs;
      0.1.10 is still broken), fixed in-tree by `app/core/rate_limit.py` with a boot-time
      self-check that refuses to start if resolution breaks. Ceiling `<0.137.0` → `<0.142.0`,
      still bounded on purpose. Measured: first 429 at request **121** under uvicorn for both
      the authenticated-user and anonymous-IP key; **480 × 200** under gunicorn with 4 workers.
      See SOP `2026-08-29-fastapi-ceiling-slowapi-included-router.md`
- [ ] _Deferred:_ migrate off the deprecated `uvicorn.workers` module to `uvicorn-worker`
      — **now unblocked**: `0.4.0` needs `uvicorn>=0.36.0` and the pin is `^0.52.4` as of
      2026-08-29. `uvicorn.workers` still ships in 0.52.4 and `make image-check` passes on
      it, so this is no longer urgent, but the module is on borrowed time ·
      widen the image-CMD gate to also run `alembic upgrade head` through the image ·
      `SC2329` false positive on `cleanup()` in `scripts/e2e_run.sh`

## ✅ passlib → direct bcrypt (unblocks bcrypt 5.0.0) — *shipped on `chore/bcrypt-5-passlib-migration` (2026-08-29)*

_PR #23 (`bcrypt` 4.3.0 → 5.0.0) killed every login test. SOP:
`docs/sop/2026-08-29-passlib-to-bcrypt5-migration.md`._

- [x] **Diagnosed, not assumed** — the `ValueError: password cannot be longer than 72 bytes`
      is raised while hashing a **9-character** password. It comes from passlib's own
      bcrypt backend self-test (`detect_wrap_bug`, a hardcoded 255-byte secret), so the
      backend never initialises and **every** call fails regardless of password length
- [x] Confirmed terminal, not a wait: **passlib's latest release is 1.7.4, 2020-10-08**
      (PyPI JSON API — no 1.7.5, no 2.x). Alternative was pinning `bcrypt<5` forever
- [x] **`pwdlib` evaluated and rejected on evidence** — its `BcryptHasher.verify` is a bare
      `bcrypt.checkpw` passthrough with no truncation and no option to enable it, so **63 of
      126** golden passlib hashes raise under it. It would still need our wrapper
- [x] **`app/core/security.py` calls `bcrypt` directly**; `passlib` removed from
      `pyproject.toml`/`poetry.lock`. Cost 12 / `$2b$` pinned explicitly so a future bcrypt
      release cannot silently move the cost factor. Public signatures unchanged
- [x] **Backward compatibility proven empirically, not asserted** — 126 hashes generated by
      the REAL pre-migration passlib 1.7.4 + bcrypt 4.3.0 (14 passwords × costs 4/8/10/12/13 ×
      idents `$2a$`/`$2b$`/`$2y$`), committed as `tests/fixtures/passlib_golden_hashes.json`
      with `scripts/gen_passlib_golden_hashes.py` as provenance. **126 verified, 0 mismatched,
      0 raised.** A provenance test stops the fixture being regenerated to hide a failure
- [x] **72-byte limit handled deliberately** — truncate on verify (mandatory: passlib
      truncated silently, so over-limit users' stored hashes cover only 72 bytes), reject on
      set. Truncation is on **UTF-8 bytes, not characters** — `"密" * 30` is 30 chars but 90
      bytes, and naive character-slicing still raised on 36 of the 126 hashes
- [x] `validate_password_strength` gains a byte-based upper bound on signup/reset **only**,
      never login (a login cap would lock out existing over-limit users). New additive error
      `PASSWORD_TOO_LONG` (422) — **FE/mobile must handle it**
- [x] `verify_password` returns `False` on a malformed stored hash instead of raising, so one
      corrupt row cannot 500 the login path; logged for ops without hash or password
- [x] Verified: **713 unit tests** (410 baseline all still green + 303 new), coverage 98.39%
- [x] Verified: **27 e2e**, covering the real login, MFA, lockout and reset journeys
- [x] Verified: black, isort, ruff and mypy clean; pylint 9.94; bandit and semgrep clean;
      `poetry check --lock` ok
- [x] No security regression: `pip-audit` identical before/after · `trivy config` 0 ·
      `trivy fs` unchanged (1 HIGH = the accepted `ecdsa` advisory) · `trivy image` exit 0 ·
      production image smoke-tested (bcrypt 5.0.0, passlib absent, `$2b$12$`)
- [ ] _Deferred:_ argon2 is now a clean additive next step (hashes are self-identifying by
      prefix, so prefix-dispatch + rehash-on-login needs **no** data migration) ·
      `scripts/gen_passlib_golden_hashes.py` cannot run on current deps (passlib gone) —
      throwaway-venv recipe is in its docstring

---

## ✅ Edge — nginx, TLS & two stacks on one VPS — *on `feat/nginx-edge-tls`*

_The front door, plus the compose blocker that made a second stack impossible. Everything
below is verified LOCALLY — a real nginx parsing and serving the real configuration against
the real application. **No VPS, no DNS, no certificate, no real handshake.** See
`docs/sop/2026-08-29-nginx-edge-two-stack-compose.md` and
`docs/deployment/NGINX_TLS.md`._

- [x] **Two stacks on one host** — `docker-compose.prod.yml` parameterised: project name from
      `COMPOSE_PROJECT_NAME` (default unchanged), all four `container_name:` keys removed
      (a fixed container name is global to the daemon, so it collides regardless of project),
      `API_PORT` per environment — production 8000, staging 8001
- [x] **Volume separation proven, not assumed** — both stacks up simultaneously; distinct
      containers, networks, ports and volumes; a marker row written into each Postgres and read
      back from the correct one; `down -v` on staging destroyed only staging's three volumes and
      production's marker row survived
- [x] Every reference to the old container names audited — `deploy-stack` already resolved via
      `docker compose … ps -q api`; `Makefile` goes through `$(PROD_COMPOSE)`; only prose in
      three docs named them
- [x] **Bug found and fixed:** `API_PORT` was read as `grep … | cut … || echo 8000` in three
      places. `||` tests the last command and `cut` exits 0 on empty input, so a missing
      `API_PORT` gave `http://127.0.0.1:/…` and rolled the deploy back for the wrong reason.
      Fixed in `deploy-stack/action.yml`, `cd.yml` and the `Makefile`. (`cd.yml` was since
      deleted and split into `cd-staging.yml` / `cd-production.yml` / `live-e2e.yml` — the same
      `sed -n 's/^API_PORT=//p' .env | tail -n 1` fix now lives in `live-e2e.yml`'s rate-limiter
      reset step; the other two never re-derive `API_PORT` themselves)
- [x] **nginx configuration version-controlled** in `deploy/nginx/` — http-level `conf.d/`
      (TLS, hardening, upstreams, rate-limit zones), shared `snippets/`, thin per-host vhosts,
      an ACME bootstrap vhost, and a `default_server` catch-all using `ssl_reject_handshake`
- [x] TLS 1.2 floor, ECDHE-only ciphers, session cache with tickets off, HTTP/2, HTTP→HTTPS
      301, HSTS **without `preload`** on either host (an apex-wide, irreversible decision that
      is not a subdomain's to make)
- [x] Security headers on every response including 4xx/5xx (`always`), strict `default-src
      'none'` CSP for the API, a separate relaxed CSP for the docs pages
- [x] `client_max_body_size` — `1m` globally, `3m` on `= /api/v1/onboarding/logo`, sized so a
      2–3 MB upload reaches the app and gets its actionable 422 instead of nginx's HTML 413
- [ ] **Per-route upload limits for every file route** (2026-12-18, `fix/nginx-upload-limits`, PR open, not
      applied to the VPS) — lead 32 found every upload over 1 MB 413'd at the edge on live staging (Documents
      15 MB included). 10 more `location` blocks in both vhosts, each just above its app cap (`3m`/`6m`/`11m`/`16m`),
      global `1m` kept; avatar keeps the auth zone. `verify-local.sh`: `nginx -t` clean, 41 new per-route checks pass
      on both hosts. See `docs/sop/2026-12-18-nginx-upload-limits.md`
  - [x] Applied on the VPS 2026-12-18, **but not as these files**: the server runs one Certbot file
        (`/etc/nginx/sites-available/cofoundaz`), so Adebayo added `client_max_body_size 16m;` to the two API
        blocks there. Live: 2 MB reaches the app (400/401), 17 MB gets nginx's HTML 413. See the SOP's
        "What is actually live"
  - [ ] Move the server onto the repo's `deploy/nginx/` layout (JSON 413, rate zones, headers), or make the repo
        match the real file
  - [x] Add `/api/v1/finance/imports` (`6m`) after API #285 (IMP-B) merged (2026-12-18)
- [x] Edge rate limiting as a coarse backstop ~15× above the app's per-user budget, in separate
      zones per environment; staging's auth zone deliberately looser so the CD gate cannot 429
      itself
- [ ] **`live-e2e.yml` can now be dispatched against `environment: production`, whose auth zone
      is NOT loosened.** An on-demand production run can therefore 429 itself in a way the
      staging-only gate cannot — the workflow's own "Warn about writing to production" step says
      so, but the edge config does nothing to prevent it. Not a blocker (it is an opt-in
      diagnostic path, not the promotion gate), but a 429 from a production `live-e2e.yml` run
      should be read as "the zone is doing its job", not "the suite is broken"
- [x] JSON error pages for 413/429/502/503/504 in the app's own `{"error":{"code",…}}` envelope,
      with `proxy_intercept_errors off` so the application's own bodies pass through untouched
- [x] gzip on; brotli and HTTP/3 shipped **commented** with the exact enablement steps — both
      fail to parse on an nginx without the module/build, so neither may be enabled blind
- [x] `deploy/nginx/test/verify-local.sh` — real nginx, real backends, self-signed certs at the
      real cert paths: **`nginx -t` clean, 35 assertions, 0 failures**
- [x] `docs/deployment/NGINX_TLS.md` — DNS, first-time setup, certbot `--webroot`, renewal and
      how to prove it before it matters, the port map, and 502/504/handshake troubleshooting
- [x] `DEPLOYMENT_GUIDE.md` / `GITHUB_ACTIONS_SETUP.md` corrected — **nginx is a hard
      prerequisite for the staging E2E gate**, and therefore for reaching production at all.
      Neither document said so
- [ ] **`X-Forwarded-For` defect — diagnosed and proven, deliberately NOT fixed here.** Behind
      nginx every unauthenticated request keys the app's limiter on the Docker bridge gateway,
      so login/signup/forgot-password share one 120/min bucket for the whole internet. The fix
      is one env var, `FORWARDED_ALLOW_IPS=*`, in each encrypted `.env` — Adebayo's action.
      (A CIDR does **not** work: gunicorn rejects it and the container crash-loops.) Documented
      in `.env.production.example` and NGINX_TLS.md §11
- [ ] **Staging posture decided, not enforced** — recommendation is no auth: `noindex`, full
      TLS/header parity, rate limits, docs served (the gate needs `openapi.json`; production
      404s all three). Basic auth is documented and ready to uncomment, with the CD credential
      path verified against the pinned httpx — but it is **off**
- [ ] _Deferred:_ nothing has touched a real VPS — no certificate, no handshake, no SSL Labs
      grade, no certbot renewal, HTTP/3 and brotli never parsed by a capable nginx · the nginx
      upstreams hardcode 8000/8001 while the stacks read `API_PORT` from `.env`, with nothing
      enforcing agreement · no off-host certificate-expiry monitoring · `deploy/nginx/` is not
      linted by CI

---

## 🟢 CI/CD — branching restructure (staging/production split) — *merged to `develop` as PR #42 (`f96172c`); `main` untouched at `0de05f4`*

_The single `cd.yml` (build → staging → staging-e2e → production, gated by a same-workflow
`needs:` chain) is deleted. Staging and production now promote on separate events —
`push: [develop]` and `push: [main]` — so the gate that used to be a job dependency had to move
into something both runs can see: a proof carried on the GHCR manifest itself. Nothing below has
touched a real VPS, a real GHCR push, or a real GitHub Actions run — see the unchecked items at
the end. SOP: `docs/sop/2026-09-03-cicd-branching-restructure.md`._

- [x] `ci.yml` retargeted to `[develop]` only (`push` + `pull_request`), restructured to be
      event-dependent rather than firing the same 8 jobs on both events — see the "CI restructured
      to be event-dependent" item under **Deployment & Infrastructure** above for the full job
      split (`lint`/`test`/`security` always, `migrations`/`e2e`/`quality`/`build`/
      `dependency-review` PR-only, nothing on `main`)
- [x] `codeql.yml` retargeted to `[develop]` (`push` + `pull_request`, matching `ci.yml`'s
      reasoning: `main` is a fast-forward of an already-analysed `develop` commit); weekly cron
      (Mondays 04:17 UTC) unchanged
- [x] **`cd-staging.yml`** (new) — `push: [develop]` + `workflow_dispatch` (`image_tag` rollback
      input). `build-and-push` → `staging-deploy` → `staging-e2e` (calls `live-e2e.yml`) →
      `mark-staging-verified`. The only workflow in the repo that builds and pushes an
      application image
- [x] **`cd-production.yml`** (new) — `push: [main]` + `workflow_dispatch` (`image_tag` +
      `bypass_staging_proof` rollback inputs). `resolve-artifact` → `production-deploy`. **Has no
      build step at all** — it can only ever redeploy bytes `cd-staging.yml` already built and
      already proved. The `v*.*.*` tag trigger from the old `cd.yml` is removed entirely; a
      version tag no longer builds or deploys anything — tagging a release is now a labelling act
      on a commit already running in production
- [x] **`live-e2e.yml`** (new) — the old `staging-e2e` job body, extracted into a reusable
      workflow (`workflow_call`, input `environment`) also directly `workflow_dispatch`-able
      against `staging` or `production`. The rate-limiter reset (restarts the `api` service to
      clear slowapi's per-worker `MemoryStorage`) is staging-only; a production run instead prints
      an explicit warning that it creates real, non-cleaned-up user/workspace rows and does not
      reset the limiter — see the new item under **Edge** above about it being able to 429 itself
- [x] **Registry-carried staging-verified proof** — `mark-staging-verified` mints two tags on the
      SAME tested manifest via `docker buildx imagetools create`, then asserts (does not assume)
      both resolve back to the tested digest: `staging-verified-<full 40-char commit sha>`
      ("was this commit verified?", used by the automatic push-to-`main` path) and
      `verified-sha256-<64-hex digest>` ("were these bytes verified?", used by a manual rollback,
      which supplies a short tag like `sha-a1b2c3d` that the full commit SHA cannot be recovered
      from). Nothing else in the repository can mint either tag
- [x] `cd-production.yml`'s `resolve-artifact` — on a push to `main`, resolves `sha-<short7>` and
      `staging-verified-<full sha>`, fails loudly if either is absent (naming "not a fast-forward"
      as the likely cause) or if the two digests disagree, then deploys by digest. **No bypass
      exists on this path.** On `workflow_dispatch`, resolves the given tag, looks for
      `verified-sha256-<its digest>`, and refuses unless `bypass_staging_proof` is also ticked —
      which emits a `::warning` and records the bypass in the deployment summary
- [x] **`scripts/ghcr_digest.sh`** (new) — HEADs the GHCR v2 manifest API for a tag or digest;
      exit 0 = resolved (digest on stdout), 2 = does not exist, 1 = anything else, so a
      credentials outage is never misreported as a missing/un-promotable image
- [x] Docs updated to match: `docs/deployment/ROLLBACK.md` (§2 rewritten — a manual rollback no
      longer redeploys through staging first; it trusts the registry-carried proof instead, with
      a `bypass_staging_proof` break-glass path for pre-mechanism images, and an explicit
      gains/losses note on what re-proving-live-at-rollback-time was traded for), plus a new
      `docs/deployment/BRANCHING.md` describing the full promotion model, and this checklist entry
- [ ] **Delete the stale `GHCR_PULL_TOKEN` repository secret** — referenced by nothing after the
      fix above, and a long-lived `read:packages` credential. Settings → Secrets and variables →
      Actions. **NOT DONE** — Adebayo's action
- [ ] **Required reviewers on the `production` Environment** — `protection_rules: []` today, yet
      `cd-production.yml:58-59`, `cd-production.yml:291-292` and `live-e2e.yml:59-62` all treat it
      as *the* production gate. Until it exists, `bypass_staging_proof` can deploy an unverified
      image unattended and a Live E2E dispatch against production signs up real users with no
      prompt. **NOT DONE** — Settings → Environments → `production`, Adebayo's action
- [ ] **Branch protection on `main` requiring LINEAR HISTORY** — required for the fast-forward
      promotion model to hold (a squash merge or merge commit mints a new SHA that was never
      built, so `resolve-artifact` fails loudly rather than silently deploying stale bytes).
      **NOT DONE** — Settings → Branches → `main`, Adebayo's action
- [x] **Create the `develop` branch** — created; PR #42 merged into it 2026-09-03 (`f96172c`)
- [x] **First push to `develop`** — RAN (run `33776562659`). `ci.yml`'s event-dependent triggers
      and `cd-staging.yml`'s `build-and-push` both went green; **`staging-deploy` FAILED** at
      `docker login` with `username is empty`, and `staging-e2e` + `mark-staging-verified` were
      skipped. Cause: the split reverted both `deploy-stack` call sites to the removed
      `GHCR_PULL_*` PAT pair (`GHCR_PULL_USERNAME` has never existed → `""`) **and** dropped
      `permissions: packages: read` from both deploy jobs. See the item below
- [x] **GHCR-auth regression fixed** — `ghcr_username`/`ghcr_token` restored to
      `github.actor` / `secrets.GITHUB_TOKEN`, `packages: read` restored on `staging-deploy` and
      `production-deploy`, a fail-fast preflight added to `.github/actions/deploy-stack` (a
      composite action does not enforce `required: true` — an unset secret silently becomes `""`,
      which is why this only surfaced *after* the scp had landed on the VPS), and the invalid
      `script_stop:` input dropped. `actionlint` + `shellcheck` clean; preflight proven to fail on
      the real condition and pass on the fixed wiring. SOP:
      `docs/sop/2026-09-03-cd-ghcr-auth-regression.md`. **NOT VERIFIED in CI** — needs a push to
      `develop`; the identical bug was also live on the untriggered production path
- [ ] **Re-run `cd-staging.yml` after the fix** — still the first real GHCR pull from a VPS.
      **NEVER SUCCEEDED**
- [ ] **First fast-forward promotion, `develop` → `main`** — would be the first real execution of
      `cd-production.yml`'s `resolve-artifact` gate. **NEVER RUN**, and cannot happen until the
      item above has produced a `staging-verified` tag for it to resolve
- [ ] _Deferred:_ every existing "never touched a real VPS" item under **Deployment &
      Infrastructure** and **Edge** above applies identically here — this restructure changes
      *how* the gate is enforced, not whether the underlying deploy has ever run for real
- [x] **Retry the image pull on deploy** (2026-12-18, `ci/deploy-pull-retry`): `docker pull` in
      `.github/actions/deploy-stack/action.yml` tries 4 times (10/20/30 s waits) after two deploys failed that
      day on "connection reset by peer" from ghcr.io. FE `deploy/web-deploy.sh` gets the same in its own PR.
      See `docs/sop/2026-12-18-deploy-pull-retry.md`

---

## ✅ Module 10 — Marketing Hub — *ALL 5 SLICES SHIPPED — MODULE 10 COMPLETE (Slices 1–4 merged via PRs #100/#101/#102/#104/#105; Slice 5 built on `feat/module-10-marketing-slice5`, PR pending)*

Content Calendar + Channels + Overview CRUD spine (Slice 1), then Campaigns + Audience Segments
(Slice 2), then the full AI Content Assistant — AI copy generation + AI plan-week (Slice 3a),
then the AI channel-plan recommender + per-channel fit notes (Slice 3b), then SEO Tools (Slice 4),
then Performance Analytics (Slice 5). Follows the same slice
discipline as Modules 03/08/18/20: CRUD spine first, AI layer seamed-and-deferred, analytics last.
Migrations `0033_marketing_calendar_channels` → `0034_campaigns_segments` →
`0035_marketing_ai_generations` → `0036_channel_fit_notes` → `0037_seo_tools` →
`0038_marketing_metrics`. SOPs (Slice 4/5: `docs/sop/2026-09-29-marketing-slice4.md`,
`docs/sop/2026-09-29-marketing-slice5.md`; FE guides `-seo.md` / `-analytics.md`):
`docs/sop/2026-09-24-marketing-slice1.md`, `docs/sop/2026-09-24-marketing-slice2.md`,
`docs/sop/2026-09-24-marketing-slice3a.md`, `docs/sop/2026-09-28-marketing-slice3b.md`. FE guides:
`docs/fe-integration-guide-marketing-calendar.md`,
`docs/fe-integration-guide-marketing-campaigns.md`,
`docs/fe-integration-guide-marketing-copy.md`,
`docs/fe-integration-guide-marketing-channel-ai.md` (all cross-referenced). Design specs:
`docs/superpowers/specs/2026-09-24-module-10-marketing-slice1-design.md`,
`docs/superpowers/specs/2026-09-24-module-10-marketing-slice2-design.md`,
`docs/superpowers/specs/2026-09-28-module-10-marketing-slice3b-design.md`.

- [x] **Slice 1 — Content Calendar + Channels core** — *shipped on `feat/module-10-marketing-slice1`
      (commits `545f7f2`→`eef03d8`), unit **1446 passed**, e2e **53/53 passed***
  - [x] Enums (`ContentStatus`, `ChannelStatus`, 8-value `ChannelKey`) + `ContentCalendarEntry`/
        `MarketingChannel` models, migration `0033` (`content_calendar`, `marketing_channels`
        tables — the PRD's `channels` name was reserved to avoid a future collision)
  - [x] Calendar service: create/list (date-range + channel + status filters)/get/update/delete;
        `status=scheduled` requires `scheduled_at` (422 otherwise, enforced identically on create
        and update); publish transition (`PATCH status:"published"`) sets `published_at` once and
        is idempotent on repeat (no re-fire, no duplicate notification)
  - [x] Channels: fixed 8-key board, lazy-seeded on first `GET /marketing/channels`
        (SAVEPOINT + re-select race guard, mirrors `get_or_create_enrollment`); `PATCH
        /channels/{key}` updates status/notes but does **not** itself seed — 404s if called before
        the workspace's first `GET /channels` (documented sharp edge, not a defect — see the SOP's
        Follow-ups)
  - [x] Overview stat strip: `scheduled_this_week` + `active_channels` computed live;
        `active_campaigns`/`top_channel_by_conversions`/`ai_content_ideas` explicit `null`
        constants naming which later slice fills each (S2/S5/S3)
  - [x] `/marketing` endpoints (8 routes) behind `require_role(founder, team_member)`; every other
        role gets 403 — no granular per-module "Marketing grant" yet (deferred, no per-module
        grant infra exists anywhere in this codebase)
  - [x] `marketing.post.published` domain event → in-app notification (`_members_minus_actor`,
        "Scheduled post published: {title}") via the existing Module 20 event/registry pattern; no
        email channel wired for this event in Slice 1
  - [x] Tests: `tests/db/test_marketing_models.py` (2) + `tests/test_marketing_migration.py` (2) +
        `tests/services/marketing/test_calendar_service.py` (8) +
        `tests/services/marketing/test_channel_service.py` (4) + `tests/api/test_marketing.py`
        (49 parametrized RBAC/CRUD cases) +
        `tests/services/notifications/test_marketing_notification.py` (2) +
        `e2e/test_marketing.py::test_marketing_journey` (7 live captures under
        `e2e/_captures/marketing/`)
- [x] **Slice 2 — Campaigns + Audience Segments** — *shipped on `feat/module-10-marketing-slice2`
      (commits `9ff939c`→`76657e3`), unit **1472 passed**, e2e **54/54 passed***
  - [x] Enums (`CampaignObjective` — 4 values, `CampaignStatus` — 4 values) + `AudienceSegment`/
        `Campaign`/`CampaignSegment` models, migration `0034_campaigns_segments` (`audience_segments`,
        `campaigns`, `campaign_segments` tables — id shortened from the brief's
        `0034_marketing_campaigns_segments`, which exceeded Alembic's 32-char
        `version_num` column limit)
  - [x] Segments service: create/get/list/update/delete + used-by (`GET
        /segments/{id}/campaigns`); `persona_id` validated as a `persona`-kind Business Builder
        record (Module 08) in this workspace, one query covering both "wrong kind" and
        "cross-tenant" as the same 422
  - [x] Campaigns service: create/get/list/update/delete; `channel_mix` is `{ChannelKey: percent}`
        (0–100, not required to sum to 100) against a cents `budget` — FE derives per-channel
        spend; `segment_ids` validated per-workspace, join rows fully replaced (dedupe +
        order-preserved) on every write that touches them
  - [x] Guarded lifecycle: `_TRANSITIONS` table — `draft→active` (launches, sets `launched_at`)
        and `active→completed` (sets `completed_at`) each fire a `marketing.campaign.*` event;
        `active↔paused` silent; anything else → 422; re-issuing the current status is a silent
        no-op; a reviewer-caught partial-write gap (fields from an illegal `PATCH` still landing
        before the status check failed) was fixed in `79aae4d` — the whole `PATCH` is now atomic
  - [x] `/marketing` endpoints (11 new routes: 6 segment + 5 campaign) behind the same
        `require_role(founder, team_member)` dependency Slice 1 already built — no new RBAC wiring
  - [x] `marketing.campaign.launched`/`marketing.campaign.completed` domain events → in-app
        notifications (`_members_minus_actor`, `"Campaign launched: {name}"` /
        `"Campaign completed: {name}"`) via the existing Module 20 event/registry pattern; no
        email channel wired for either event, matching Slice 1's precedent
  - [x] Tests: `tests/services/marketing/test_segments_service.py` (7) +
        `tests/services/marketing/test_campaigns_service.py` (9) +
        `tests/api/test_marketing_campaigns.py` (5) +
        `tests/services/notifications/test_marketing_campaign_notification.py` (2) +
        `e2e/test_marketing.py::test_marketing_campaigns_journey` (7 live captures under
        `e2e/_captures/marketing/`, alongside Slice 1's 7)
  - [x] `metrics` stays an explicit `{}` on every campaign — Slice 5 is what fills it
- [x] **Slice 3a — AI Content Assistant: copy generation + plan-week** — *shipped on
      `feat/module-10-marketing-slice3a` (commits `d7096e2`→`1ff400f`), unit **1490 passed**,
      e2e **55/55 passed***
  - [x] Enums (`MarketingGenerationKind`, `MarketingGenerationStatus`, 5-value `AssetType`,
        4-value `CopyTone`) + unified `MarketingAiGeneration` model (kind-discriminated —
        `copy`/`plan_week` share one table), migration `0035_marketing_ai_generations`
  - [x] Prompt/schema builders (`app/services/marketing/ai_prompts.py`): `copy_schema` +
        `build_copy_messages`, `plan_week_schema` + `build_plan_week_messages`
  - [x] AI generation service: `create_copy_generation` (validates `audience_segment_id`
        per-workspace), `create_plan_week_generation`, kind-scoped `get_generation` (a
        `plan_week` id via the copy route, or vice versa, 404s), `list_copy_generations`
        (copy-kind history only, no plan-week history endpoint)
  - [x] `ai.marketing.copy` (fills up to 3 variants, truncated) + `ai.marketing.plan_week`
        (fills up to 7 entries, dropping any with a `channel` outside `ChannelKey`) worker
        handlers; shared over-budget failure path (`status:"failed"`, `error:"over_budget"`)
        deduped across both in `fdde2b9`
  - [x] `POST /marketing/copy/generate` + `GET /marketing/copy/generations` +
        `GET /marketing/copy/generations/{id}` + `POST /marketing/calendar/plan-week` +
        `GET /marketing/calendar/plan-week/{id}` (5 new routes) behind the same
        `require_role(founder, team_member)` dependency; 403 asserted on both `{id}` GET routes
        too, not just the mutating ones
  - [x] Tests: `tests/services/marketing/test_ai_prompts.py` (5) +
        `tests/services/marketing/test_ai_content_service.py` (7) +
        `tests/worker/test_marketing_ai_handlers.py` (4) + `tests/api/test_marketing_ai.py` (5) +
        `e2e/test_marketing.py::test_marketing_ai_generation_journey` (5 live captures under
        `e2e/_captures/marketing/`)
  - [x] FE compositions documented (no new endpoints): Save-to-calendar/"Add all" =
        `POST /marketing/calendar-entries` (S1) per kept plan-week entry; Write-with-AI =
        `copy/generate` then `PATCH /marketing/calendar-entries/{id}` (S1)
  - [x] `Overview.ai_content_ideas` stays an explicit `null` after 3a — unchanged by this slice;
        deferred again by 3b (see below) — its meaning is still the least-defined AI surface in
        the PRD
- [x] **Slice 3b — AI channel-plan recommender + per-channel fit notes** — *shipped on
      `feat/module-10-marketing-slice3b` (commits `39eb2d3`→`bc56aee`), unit tests green per-task
      (60 passed on the focused `tests/api/` slice), e2e **56/56 passed***
  - [x] `MarketingGenerationKind` gains `channel_plan`/`channel_fit` (fits the existing 12-char
        column, no enum-length migration) + `marketing_channels.ai_fit_note`/
        `fit_note_generated_at` columns, migration `0036_channel_fit_notes`
  - [x] Prompt/schema builders: `channel_plan_schema` + `build_channel_plan_messages`,
        `channel_fit_schema` + `build_channel_fit_messages`; `plan_week_schema()`'s `channel` field
        gained an `enum` constraint (closes the Slice 3a review follow-up — plan-week entries no
        longer silently empty under the stub provider)
  - [x] AI generation service: `create_channel_plan_generation` (standalone, not tied to a
        `campaign_id` — D1), `create_channel_fit_generation` (one job, all 8 channels — D2); both
        reuse Slice 3a's kind-scoped `get_generation`/`serialize_generation` unchanged
  - [x] `ai.marketing.channel_plan` (normalizes `channel_mix` to sum-to-100 via largest-remainder
        rounding, even-split fallback when nothing valid, rejects non-finite/negative/bool values)
        + `ai.marketing.channel_fit` (lazy-seeds the 8 channels before the budget check, writes
        `ai_fit_note`/`fit_note_generated_at` per valid key, keeps a channel's prior note when its
        key is omitted from the model's response) worker handlers
  - [x] `POST /marketing/channel-plan/recommend` + `GET
        /marketing/channel-plan/recommendations/{id}` + `POST /marketing/channels/fit-notes/generate`
        + `GET /marketing/channels/fit-notes/{id}` (4 new routes) behind the same
        `require_role(founder, team_member)` dependency; `GET /marketing/channels` now surfaces
        `ai_fit_note`/`fit_note_generated_at` inline per card, no endpoint code change needed
  - [x] Tests: `tests/db/test_marketing_channel_fit_columns.py` +
        `tests/test_marketing_slice3b_migration.py` (4) +
        `tests/services/marketing/test_ai_prompts.py` (10, 5 new) +
        `tests/services/marketing/test_ai_content_service.py` (9, 2 new) +
        `tests/worker/test_marketing_ai_handlers.py` (15, 11 new) +
        `tests/api/test_marketing_ai.py` + `tests/api/test_marketing.py` (6 new across both) +
        `e2e/test_marketing.py::test_marketing_channel_ai_journey` (5 live captures under
        `e2e/_captures/marketing/`; refreshed Slice 3a's `plan_week_ready.json` in the same run)
  - [x] `Overview.ai_content_ideas` stays an explicit `null` after 3b too (D5 — deliberately
        deferred, not this slice's job); the pre-existing `Overview.active_campaigns: null` gap
        (never wired up despite Slice 2 shipping campaigns) noted as out-of-scope-for-3b, tracked
        in the follow-ups below
- [x] **Slice 4 — SEO Tools** — *shipped on `feat/module-10-marketing-slice4` (commits
      `050824d`→`00b5373`), e2e **57/57 passed*** (PRD 10.6). FE cross-check: **keyword tracker +
      brand positioning are FE-aligned to the current UI; on-page checklist + AI content-gap are
      build-ahead — no FE screen consumes them yet, shapes provisional.**
  - [x] Enum `MarketingGenerationKind.content_gap` (11 chars, fits the 12-char column) + models
        `SeoKeyword`/`TrackedPage`/`BrandPositioning`, migration `0037_seo_tools` (`seo_keywords`,
        `tracked_pages` `UNIQUE(startup_id,url)`, `brand_positioning` `UNIQUE(startup_id)`)
  - [x] **Keyword tracker** *(FE-aligned)* — `GET/POST /marketing/keywords`, `PATCH/DELETE
        /marketing/keywords/{id}`; manual metrics; `volume` is a **string** (`"2.4K"`, matches FE
        `SEOKeyword.volume`); `difficulty` 0–100 (out-of-range → 422); snake_case fields
        (`current_rank`/`target_page`) mapped to FE camelCase; `PATCH {"keyword": null}` → 422
        (fix `215b583`)
  - [x] **On-page checklist** *(build-ahead, provisional)* — `GET/POST /marketing/seo/pages`,
        `PATCH/DELETE /marketing/seo/pages/{id}`; fixed 8 items (`title_tag`, `meta_description`,
        `h1`, `keyword_in_intro`, `image_alt`, `internal_links`, `url_slug`, `mobile_friendly`)
        seeded all-false; `PATCH` merge-toggles a partial `{item: bool}` (unknown key → 422);
        `completed`/`total` server-computed; duplicate url per workspace → 422 via SAVEPOINT
        (fix `f7c1051`)
  - [x] **Brand positioning** *(FE-aligned)* — `GET/PUT /marketing/positioning`; 1 row per
        workspace; 5 fields + server-composed `statement`; `GET` before any `PUT` → 200 all-null
        (never 404); all-blank `PUT` keeps `statement: null` (fix `6be03a6`); `PUT` is full-replace
  - [x] **AI content-gap** *(build-ahead, provisional)* — `POST /marketing/seo/content-gaps/generate`
        (202) → poll `GET /marketing/seo/content-gaps/{id}`, history `GET
        /marketing/seo/content-gaps`; `ai.marketing.content_gap` worker grounded in the 10 most
        recent tracked keywords; output `{gaps: [{title, target_keyword, angle}]}` (max 7);
        `over_budget` failure via the shared helper; kind-mismatch → 404; "Write it" = FE
        composition into `POST /marketing/copy/generate` (no new endpoint)
  - [x] All routes behind the existing `require_role(founder, team_member)` (403 otherwise)
  - [x] Tests: `tests/db/test_seo_models.py` + `tests/test_seo_tools_migration.py` +
        `tests/services/marketing/test_ai_prompts.py` (+2) +
        `tests/worker/test_marketing_ai_handlers.py` (+2) + `tests/api/test_marketing_seo.py` +
        `e2e/test_marketing.py::test_marketing_seo_journey` (8 live captures under
        `e2e/_captures/marketing/`)
  - [x] Docs: SOP `docs/sop/2026-09-29-marketing-slice4.md`; FE guide
        `docs/fe-integration-guide-marketing-seo.md` (checklist + content-gap sections flagged
        build-ahead/provisional)
- [x] **Slice 5 — Performance Analytics** — *shipped on `feat/module-10-marketing-slice5`
      (commits `05bc501`→`6a63054`, 2026-09-29), migration `0038_marketing_metrics`, e2e **58/58
      passed*** — **completes Module 10**
  - [x] `MarketingMetricName` enum (`visits`, `impressions`, `clicks`, `conversions`, `spend`) +
        `MarketingMetric` model / `marketing_metrics` table (optional `channel` + `campaign_id`
        dimensions, `Date` `ts`, int `value`; `spend`/`cac` in cents), migration
        `0038_marketing_metrics`
  - [x] `POST /marketing/metrics` — validated bulk ingest, returns `{"created": n}`; enum /
        negative / `value` over int32 / foreign `campaign_id` → 422; batch capped at 1000 (fix
        `d42df91`: 422 not 500). **API-first / provisional — no FE ingestion screen yet**
  - [x] `GET /marketing/analytics?range=7d|30d|90d` (default `30d`) — `traffic_by_week`
        (`date_trunc` week, empty weeks omitted), `cac_by_channel` (`cac` null at 0 conversions),
        `funnel` (1-dp percentage rates, zero-safe), `leaderboard` (conversions-desc); UTC cutoff
        inclusive of today; tenant-scoped leaderboard join (`7adec5b`); bad `range` → 422
  - [x] Overview fills — `top_channel_by_conversions` (all-time, channel-scoped, else `null`),
        `ai_content_ideas` (gaps in ready content-gap generations), `active_campaigns` (function-local
        `analytics` import in `service.py` to avoid the service↔analytics cycle)
  - [x] Documented data-model semantics: metrics additive + funnel sums all scopes (double-counts if
        the same events are ingested at two scopes); `traffic_by_week` needs FE gap-fill; FE
        leaderboard reads `analytics.leaderboard`, not `campaign.metrics` (stays `{}`)
  - [x] All routes behind the existing `require_role(founder, team_member)` (403 otherwise)
  - [x] Tests: `tests/db/test_marketing_metric_model.py` + `tests/test_marketing_metrics_migration.py`
        + `tests/api/test_marketing_analytics.py` (17) +
        `e2e/test_marketing.py::test_marketing_analytics_journey` (3 live captures under
        `e2e/_captures/marketing/`)
  - [x] Docs: SOP `docs/sop/2026-09-29-marketing-slice5.md`; FE guide
        `docs/fe-integration-guide-marketing-analytics.md` (ingestion flagged API-first /
        provisional)
- [x] **✅ MODULE 10 COMPLETE — all 5 slices shipped** (Slices 1–4 merged to `develop`; Slice 5 PR
      pending). Analytics export is not part of this module — it belongs to Module 22.

**Deferred within the Slice 1 CRUD spine itself** (tracked in the Deferred follow-ups section
below): auto-publish at `scheduled_at` (manual `PATCH` only today); multi-channel entries (single
`ChannelKey` per entry today); media upload integration with Module 18 (`media_ref` is an
untouched opaque string slot); granular per-module Marketing grant.

**Deferred within Slice 3a itself** (tracked in the Deferred follow-ups section below): no inline
"Refine" on a generation's output; no server-side link between a generation and the calendar
entry it informs (FE compositions track that association client-side); no history-list endpoint
for `plan_week` (unlike copy's). ~~stub-provider `plan_week` entries are always empty~~ **resolved
in Slice 3b** — `plan_week_schema()`'s `channel` field now enum-constrains to `ChannelKey`, so
`output.entries` is populated under the stub too; see the Slice 3b SOP.

**Deferred within Slice 3b itself** (tracked in the Deferred follow-ups section below): no
history-list endpoint for `channel_plan`/`channel_fit` (same YAGNI reasoning as plan-week); no
server-side link between a channel-plan recommendation and the campaign it informs; inline
"Refine" still unbuilt; stub-provider `channel_mix` is always the even-split fallback, never a
differentiated recommendation (real-provider behavior unaffected — see the SOP).

**Deferred within Slice 4 itself** (tracked in the Deferred follow-ups section below): no external
SEO-provider sync (keyword metrics are manual); on-page checklist + content-gap have no FE screen
yet (build-ahead, shapes provisional until the FE is built); partially-filled positioning `PUT`
composes the template with blank gaps (untested edge).

**Deferred within Slice 5 itself** (tracked in the Deferred follow-ups section below): analytics
export (Module 22); ad-platform auto-ingestion; an FE ingestion screen (ingestion is API-first /
provisional); funnel additive-scope guidance (double-counts when the same events are ingested at two
scopes); metric dedupe/correction (ingestion is append-only); the `campaign.metrics` JSONB is now
dead weight.

**Deferred within the Slice 2 CRUD spine itself** (tracked in the Deferred follow-ups section
below): segment rule execution against real data (`definition` is an opaque, unevaluated JSON
blob; `est_size` is manually entered, not computed); no campaign Content step (attach/generate
assets, link calendar entries); no `cancelled` terminal status (only `draft`/`active`/`paused`/
`completed` exist, `completed` is the only terminal state).

---

## 🟡 Module 12 — Finance Hub — *IN-SCOPE BUILD COMPLETE: 6 of 6 slices SHIPPED — Slices 1–3, 4a, 4b and 5 (Cash Flow on `feat/module-12-finance-slice1`; Runway & Scenarios on `feat/module-12-finance-slice2`; Invoices on `feat/module-12-finance-slice3`; Expenses on `feat/module-12-finance-slice4a`, PR #111; Budgets on `feat/module-12-finance-slice4b`, PR #112; Financial Model on `feat/module-12-finance-slice5`, PR pending); Integrations (external bank/accounting connectors) deferred*

Follows the same slice discipline as Modules 03/08/10/18/20: ledger + read spine first, then the
projections/AI layer, then the money-in/money-out documents, then integrations. PRD 12.x. Slice 1
migration `0039_finance_transactions`; Slice 2 migration `0040_finance_runway`; Slice 3 migration
`0042_finance_invoices`; Slice 4a migration `0043_finance_expenses`; Slice 4b migration `0044_finance_budgets`; Slice 5 migration `0045_finance_model`. SOPs:
`docs/sop/2026-09-29-finance-slice1.md`, `docs/sop/2026-09-29-finance-slice2.md`,
`docs/sop/2026-09-29-finance-slice3.md`, `docs/sop/2026-09-30-finance-slice4a.md`,
`docs/sop/2026-09-30-finance-slice4b.md`, `docs/sop/2026-09-30-finance-slice5.md`. FE guides:
`docs/fe-integration-guide-finance-cashflow.md`, `docs/fe-integration-guide-finance-runway.md`,
`docs/fe-integration-guide-finance-invoices.md`, `docs/fe-integration-guide-finance-expenses.md`,
`docs/fe-integration-guide-finance-budgets.md`, `docs/fe-integration-guide-finance-model.md`.
Design specs / plans: `docs/superpowers/specs/2026-09-29-module-12-finance-slice{1,2,3}-design.md` +
`docs/superpowers/specs/2026-09-30-module-12-finance-slice4{a,b}-design.md`,
`docs/superpowers/plans/2026-09-29-module-12-finance-slice{1,2,3}.md` +
`docs/superpowers/plans/2026-09-30-module-12-finance-slice4{a,b}.md`.

- [x] **Slice 1 — Cash Flow (PRD 12.1)** — *shipped on `feat/module-12-finance-slice1` (commits
      `540f2f0`→`1fea1c6` + docs), e2e **59/59 passed**, single alembic head `0039_finance_transactions`*
  - [x] Enums (`TransactionDirection` `in`/`out`, `TransactionSource` `manual`/`bank`/`accounting`/
        `stripe`) stored by value (`values_callable`) + `Transaction` model, migration `0039`
        (`transactions` table; `(startup_id, date)` index; `external_ref` reserved for integrations)
  - [x] Money as `amount_minor` (int, `0..2_147_483_647`) + ISO `currency`; `direction` carries the
        sign; FE maps the code to a symbol (₦) and divides by 100
  - [x] Transactions CRUD: `POST/GET/PATCH/DELETE /finance/transactions`; list filters
        `uncategorized` / `category` / `direction` / `date_from` / `date_to`; inline categorize is a
        PATCH; `source` forced to `manual`; explicit `null` on a non-nullable PATCH field -> 422
        (`category` may be null); cross-tenant -> 404
  - [x] `GET /finance/cash-flow`: `cash_on_hand`, `monthly_burn`, `monthly_revenue`,
        `runway_months` (float | null), `runway_low`, `currency`, 6-point zero-filled `by_month`
  - [x] Null-safe runway + `runway_low` fires when out of cash while burning; trailing-3-calendar-month
        average (÷ 3); future-dated transactions excluded; UTC dates
  - [x] RBAC `founder` / `team_member` / `accountant` (others 403); `_validation` in
        `app/services/finance/errors.py`
  - [x] Tests: model + migration + `tests/api/test_finance.py`; e2e `test_finance_cash_flow_journey`
        with 5 captures
  - [x] FE integration guide (captures verbatim) + SOP
- [x] **Slice 2 — Runway & Scenarios (PRD 12.2)** — *shipped on `feat/module-12-finance-slice2` (commits
      `d758e03`→`5db85c7` + docs), unit **1632 passed**, e2e **60/60 passed**, single alembic head
      `0040_finance_runway`*
  - [x] `FinanceRunwaySettings` model + migration `0040_finance_runway` (one row per workspace: 3
        assumptions + `alert_is_low` / `alert_last_fired_at`; unique index on `startup_id`) — `66ce13c`
  - [x] Scenario projection engine (`runway_math.py`, `scenario_config.py`): base / best (+10 pp,
        costs × 0.90) / worst (−10 pp, costs × 1.15) over a 12-month horizon; fractional runway via
        zero-crossing interpolation; `null` = never runs out, `0.0` = already out — `753a86f`
  - [x] Shared `_runway_is_low` predicate (one source for `cash_flow_summary.runway_low` and the alert)
  - [x] Projection uses true unclamped monthly costs + zero-cash runway fix; baseline-split
        regression guard — `aa14810`, `f07379d`
  - [x] `GET /finance/runway` + `PUT /finance/runway/assumptions` (partial update, returns the same
        recomputed payload; growth `0..1000`, minor units `0..2_147_483_647`; explicit null → 422; GET
        creates no row; first-writer race adopts the winner's row) — `c4fd43d`
  - [x] `finance.runway.low` event + in-app notification: fires once on transition into low runway,
        recovery re-arms, all active members, in-app only — `e054318`
  - [x] Informational non-scoring `money.runway_live` Health-Score signal (`contribution` 0; refreshed on
        transaction writes and rebuilt on Health Score recompute) — `02ff300`
  - [x] Tests: scenarios (11), API (19), alert (3), signal (7), model (2), migration (1);
        e2e `test_finance_runway_journey` with 21 captures (incl. fire-once, re-arm, out-of-cash)
  - [x] FE integration guide (captures verbatim; ₦-thousands vs kobo trap, null vs `0.0`, signal value-0
        ambiguity, notification rules) + SOP
- [x] **Slice 3 — Invoices (PRD 12.3)** — *shipped on `feat/module-12-finance-slice3` (commits
      `ddc8f38`→`df88409` + docs), unit **1725 passed**, e2e **61/61 passed**, single alembic head
      `0042_finance_invoices`*
  - [x] `Invoice` model + migration `0042_finance_invoices` (one table: FK `startup_id` CASCADE, FK
        `transaction_id` SET NULL + unique, unique `(startup_id, number)`; `InvoiceStatus` `draft`/`sent`/`paid`,
        `InvoiceTerms` `net_15`/`net_30`/`due_on_receipt`; `TransactionSource.invoice` needs no DDL) — `99348de`
  - [x] Create/list/get with **server-computed totals** (client total ignored; subtotal = Σ qty×unit, tax
        half-up, int32 cap → 422) + `INV-<year>-<NNN>` numbering (max+1, SAVEPOINT retry on collision) —
        `fd418a9`, `18abebe`
  - [x] Edit (draft only; `auto_remind` any time) / delete (draft only) / send (sets `issued_on` + `due_on`,
        status `sent`, enqueues the email) with strict 422 state machine — `f3b6466`
  - [x] **Derived `overdue`** (sent + `due_on` < today UTC; never stored, `?status=` filters on the derived
        value, not settable via PATCH)
  - [x] Mark-paid: **idempotent** inflow (row lock + `transaction_id` guard, `source="invoice"`, category
        `Revenue`, dated paid-day) / mark-unpaid: **exact reversal** (deletes the inflow) — `9dbf23a`
  - [x] Runway hook refresh on mark-paid/unpaid (alert + `money.runway_live` signal) — Cash Flow **and**
        Runway move when an invoice is paid — `da0a73d`
  - [x] Invoice-managed-transaction guard (`PATCH`/`DELETE` on a `source="invoice"` row → 422 "unpay the
        invoice instead") — `2916c2c`
  - [x] `email.invoice_sent` worker job (Resend/file backend; HTML-escaped, CRLF-stripped subject; amounts in
        **major** units) — `50ac413`, `06d2bc1`
  - [x] RBAC `founder` / `team_member` / `accountant` (others 403); cross-tenant 404
  - [x] Tests: API (50), transitions (17), paid-cashflow (13), email (7), model (5), migration (1);
        e2e `test_finance_invoices_journey` with 40 captures (lifecycle, paid→cash-flow+runway, reversal,
        delivered email, guard 422s, derived overdue) — `df88409`
  - [x] FE integration guide (captures verbatim; server totals, derived overdue, paid→cash-flow/runway,
        invoice-managed txns, minor-vs-major money, FE-only PDF, limitations) + SOP
- [x] **Slice 4a — Expenses (PRD 12.4, first half)** — *shipped on `feat/module-12-finance-slice4a` (commits
      `d2133e2`→`c9552a1` + docs), unit **1942 passed**, e2e **63/63 passed**, single alembic head
      `0043_finance_expenses`*
  - [x] `Expense` model + migration `0043_finance_expenses` (one table: FK `startup_id` CASCADE, FK `created_by`
        SET NULL, FK `transaction_id` SET NULL + unique, composite `(startup_id, expense_date)` index;
        `TransactionSource.expense` needs no DDL) — `d2133e2`
  - [x] Create/list/get with filters (`category` / `month` / `date_from` / `date_to` / `recurring`), int32 cap +
        explicit-null-on-required 422 — `a442763`
  - [x] **Every expense posts a 1:1 linked outflow** (`source="expense"`) into Cash Flow — cash-on-hand, burn,
        by-month series, and Runway all move; runway alert + `money.runway_live` signal refreshed in the same
        transaction — `a442763`, `159ef26`
  - [x] Edit **syncs the same ledger row in place** (`transaction_id` stable) / delete **reverses the outflow** and
        removes the receipt file; runway hooks on both — `bfaa66b`
  - [x] **Generalized managed-transaction guard** `_reject_managed` (`PATCH`/`DELETE /finance/transactions/{id}` on
        `source` `expense` or `invoice` → 422) — `bfaa66b`, `42905c6`
  - [x] Category summary `GET /finance/expenses/summary?month=` (per-category totals + 1-dp percents, sorted total
        desc; empty/all-zero month → `rows: []`; route declared before `/{id}`) — `a442763`
  - [x] Receipts: `POST`/`DELETE /finance/expenses/{id}/receipt` (PNG/JPEG/PDF ≤ 10 MB, replace deletes old file
        after saving the new, delete-cascade) via the storage backend — `b5c84b6`
  - [x] RBAC `founder` / `team_member` / `accountant` (others 403); cross-tenant 404
  - [x] Tests: API (27) + receipts (12) + services/cash-flow incl. `autoflush=False` (14) + model (4) + migration (1);
        e2e `test_finance_expenses_journey` with 39 captures (create → outflow → cash-flow/runway, edit-sync,
        delete-reverse, guard 422s, receipt create/replace/remove/cascade on disk) — `c9552a1`
  - [x] FE integration guide (captures verbatim; expense→outflow→cash-flow/runway table, document-once rule,
        managed transactions, receipts, summary rounding, limitations) + SOP
- [x] **Slice 4b — Budgets (PRD 12.4, second half)** — *shipped on `feat/module-12-finance-slice4b` (commits
      `d9f15f7`→`c652835`, e2e `6fb59fc`, + docs), unit **2019 passed**, e2e **64/64 passed**, single alembic head
      `0044_finance_budgets`*
  - [x] `Budget` model + migration `0044_finance_budgets` (one table: FK `startup_id` CASCADE, FK `created_by` SET
        NULL, **BIGINT** `limit_minor`, unique `(startup_id, category, period_month)`, composite
        `(startup_id, period_month)` index; up/down/up round-trip verified) — `d9f15f7`, `c652835`
  - [x] CRUD: `POST` / `GET` (list `?month=` required, and one) / `PATCH` / `DELETE` `/finance/budgets`; duplicate (category, month)
        → 422 with the session surviving (SAVEPOINT); `PATCH` only `limit_minor`/`notes`, explicit-null limit → 422;
        cross-tenant 404 — `3936944`
  - [x] **Actuals derived on read** via the shared `expense_category_totals` (one grouped query for the list;
        `category_summary` refactored onto it — single source of truth with the Expenses summary):
        `spent_minor` / `variance_minor` / `over_budget` / `percent_used` (`null` at a zero limit), **expenses only**
        (a manual outflow does not count), category matched **case- and whitespace-exact** — `3936944`
  - [x] `POST /budgets/draft-from-actuals` (limit = last month's category expense total, currency `NGN`) and
        `POST /budgets/copy-last-month` (category/limit/currency, notes not copied): **skip already-budgeted
        categories, never overwrite, return only-created**, `_prev_month` year rollover, per-insert savepoint against
        a concurrent seeder — `53189ef`
  - [x] **64-bit limit** (budgets are aggregates; a draft sum can exceed int32) — `c652835`
  - [x] RBAC `founder` / `team_member` / `accountant` (others 403); cross-tenant 404
  - [x] Tests: API (30 fn) + actuals (5) + seeding (13) + model (3) + migration (1) = 77 cases; e2e
        `test_finance_budgets_journey` with 29 captures (draft → this-month expenses → derived spent/variance/
        over_budget/percent, manual outflow + lower-case category NOT counted, create/PATCH flips `over_budget`,
        zero limit, 5B limit, copy-last-month skip-existing, delete, error shapes) — `6fb59fc`
  - [x] FE integration guide (captures verbatim; derived fields, expenses-only actuals, category-is-department
        exact matching, seeder skip-existing/only-created, 64-bit limit, limitations) + SOP
- [x] **Slice 5 — Financial Model (PRD 12.5)** — *shipped on `feat/module-12-finance-slice5` (commits
      `2c7e963`→`74cbf8e`, + e2e + docs), slice unit tests **60 passed**, e2e **65/65 passed**, single alembic head
      `0045_finance_model`*
  - [x] `FinancialModel` model + `FinancialModelStatus` + migration `0045_finance_model` (one table) — `2c7e963`
  - [x] Deterministic integer 3-statement engine (P&L / cash flow / balance sheet), **exact balance invariant** per
        month (net-income / ΔAR / ΔAP linkage + paid-in-capital plug; asserted in-engine; 20k-case fuzz in review) — `e774e33`
  - [x] Assumptions JSON schema + prompt builder + `validate_assumptions` (never raises; coerces + clamps the six
        keys so bad LLM output cannot break the engine) — `02b0bb6`
  - [x] `POST /finance/model/generate` (**202**), `GET /finance/model` (latest / `none`), `GET /finance/model/{id}`;
        RBAC founder / team_member / accountant, cross-tenant 404 — `4c216a0`
  - [x] `ai.finance.model` worker: actuals-seeded, metered LLM, engine, `complete`; over-budget → `failed`
        consistently (never stuck `generating`) — `c8f157b`, `74cbf8e`
  - [x] Live e2e `test_financial_model_journey` (none → 202 → generating → drain → complete → balance-sheet
        balances live in all 12 months → by-id), 5 captures
  - [x] FE integration guide (202 + poll, `failed` state, statement shape, minor units + 2^53 note, AI-assisted-but-
        deterministic, client-side sensitivity, XLSX deferred) + SOP
- [ ] **Slice 6 — Integrations (bank / accounting / Stripe)** *(**deferred** — the external-connectors slice from the
      module design; needs OAuth infrastructure; uses the reserved `source` values and `external_ref`. Not part of the
      Slice 1–5 in-scope build, which is complete.)*

**Deferred within Slice 5 itself** (tracked in the Deferred follow-ups section below): XLSX export (`openpyxl`);
36-month horizon; server-side sensitivity; itemised opex; bank-account actuals (via the Integrations slice); no
concurrent-generation dedup; currency hardcoded `NGN`; paid-in-capital plug is a pragmatic startup model (not full
GAAP); trailing-window revenue counts financing inflows; the `failed` path, RBAC 403 and cross-tenant 404 are
unit-verified only (stub-LLM e2e always completes).

**Deferred within Slice 4b itself** (tracked in the Deferred follow-ups section below): over-budget
event / notification (the flag is derived on read only); `draft-from-actuals` labels new budgets `NGN` regardless
of the expenses' currency; category matching is case- and whitespace-exact (no normalisation / vocabulary);
mixed currency not converted; `spent_for` does a whole-month group-by per single-budget read; no department
entity, rollover or annual budgets; budget service tests lack `autoflush=False` variants; 403 / cross-tenant 404 /
January rollover / partial-seed month are unit-verified only (no live capture).

**Deferred within Slice 4a itself** (tracked in the Deferred follow-ups section below): ~~Budgets (Slice 4b)~~ now
shipped; recurring-expense scheduler (`recurring` is a stored flag only); concurrent PATCH desync on one expense (no row
lock); no idempotency key on money POSTs (module-wide); mixed currency not converted; `currency` not
ISO-validated; storage delete before DB commit (module-wide); receipt content type trusted from the header;
future-dated expenses in the summary but not in cash-flow; 403 / cross-tenant 404 / Cloudinary URL / oversize
receipt / runway-notification firing are unit- or source-verified only (no live capture).

**Deferred within Slice 1 itself** (tracked in the Deferred follow-ups section below): multi-currency
conversion / mixed-currency summary (sums add unlike currencies as one unit); revenue-vs-financing
split (`monthly_revenue` counts all inflow); transactions list is unpaginated; DELETE, the
`category`/`direction`/date filters and error bodies are unit/source-verified only (no live capture).

**Deferred within Slice 3 itself** (tracked in the Deferred follow-ups section below): reminder/overdue
scheduler (`auto_remind` is a stored flag only); server-side PDF (FE-only); Client/CRM entity; mixed-currency
not converted; `currency` not ISO-validated; `send`/`PATCH`/`DELETE` use an unlocked fetch (double-tap Send can
queue two emails; PATCH lost-update — `mark-paid`/`mark-unpaid` DO lock); the no-op mark-paid path re-runs the
runway hooks (harmless); no `invoice.*` domain events; real-Resend delivery, RBAC 403, cross-tenant 404 and the
low-runway transition via an invoice payment are unit-verified only (no live capture).

**Deferred within Slice 2 itself** (tracked in the Deferred follow-ups section below): concurrent
double-fire race on the low-runway alert (unlocked read); first transaction mutation creates a settings
row without a PUT; +1 `cash_flow_summary` per transaction mutation; `money.runway_live` has no
`unique(startup_id, key)` constraint (self-heals); signal can appear before a completed assessment;
`money.runway_live` value 0 is ambiguous (cash-positive vs out-of-cash); no email category for
`finance.runway.low` (in-app only); 403 / over-int32 422 / PATCH-DELETE alert hook / other-member
fan-out are unit-verified only (no live capture).

---

## 🟡 Idea Clarity (Idea Coach + Idea Brief) — *slice A merged (#261, `0111`); slice B merged (#263, `0112`); slice C PR open on `feature/idea-brief-api-c` (2026-12-04, `0114`)*

Design + decisions in the FE repo: `docs/superpowers/specs/2026-12-02-idea-clarity-design.md`, `docs/checklist/idea-clarity-plan.md`
(D-IDEA-1..8 accepted 2026-12-03). SOP `docs/sop/2026-12-03-idea-brief-api-a.md`; FE guide `docs/fe-integration-guide-idea-brief.md`.

- [x] **API A** (merged #261, develop c9283246, 2026-12-04): `idea_briefs` + `idea_brief_versions`; area registry + floors; seed from onboarding on first read; `GET/PATCH /idea-brief`, versions, restore; `IDEA_BRIEF_READ_ROLES` (all) / `IDEA_BRIEF_WRITE_ROLES` (F + TM); `idea_brief.updated`; `brief` context section for the 4 agents (profile drops the idea line once the brief has text); `idea_clarity` on dashboard summary + Validation overview; tests (7-role matrix), live e2e + FE guide, SOP
- [x] **API B** (merged #263, develop 1a3cd0eb, 2026-12-04; review Lows L1-L4 fixed): SOP `docs/sop/2026-12-04-idea-coach-api-b.md`, FE guide Part 2
  - [x] `idea_coach` pinned-only agent (`agent.idea_coach@v1`); router, Ask-agent and bench exclude it
  - [x] `POST /idea-brief/coach` start (201, canned opener) / resume (200); `coach_conversation_id` on the brief
  - [x] `<brief>` parser (allow-list, caps, never raises, always hidden) + apply rules in the final write (live vs suggestion)
  - [x] `focus` on coach messages; 8-message coach history
  - [x] `POST /idea-brief/recheck` (`idea.brief.assess`), 409 / 429
  - [x] suggestion accept / dismiss
  - [x] D-IDEA-7 allowance: 60k coach tokens free of credits, still in the daily budget (`0112`)
  - [x] restore rule (slice A review L2) + hint rule
  - [x] tests (7-role matrix), migration round trip, live e2e captures, FE guide Part 2, SOP
  - [ ] real-model dogfood (3 placeholder founders) before FE 2
- [x] **API C** (merged #264 `ebb00e4f`, 2026-12-07, `0114_idea_brief_push_stage`; assumption de-dup 2026-12-15): SOP `docs/sop/2026-12-04-idea-brief-api-c.md`, FE guide Part 3
  - [x] `POST /idea-brief/push/canvas` (Lean / BMC, append-only, canvas version `idea_brief`, `dry_run`, 409 repeat)
  - [x] `POST /idea-brief/push/assumptions` (brief candidates + riskiest as `high`, `skipped`, `dry_run`, 409 / 422)
  - [x] Assumption de-dup (2026-12-15, branch `fix/idea-brief-assumption-dedup`, Opus L8): coach re-extraction and the Validation push skip reworded near-duplicates (SOP `docs/sop/2026-12-15-idea-brief-assumption-dedup.md`)
  - [x] first all-clear (6/6 or 5/6 with riskiest): `first_all_clear_at`, `stage_suggestion`, `idea_brief.all_clear` in-app notification F + TM (no email)
  - [x] `POST /idea-brief/stage-suggestion/{accept|dismiss}` founder only; accept → stage `validation` + `roadmap_offer` (templates, not applied)
  - [x] Today's Mission nudge "Clarify your {area} (10 min)" with `action` (brief must exist; stage idea/validation/unset)
  - [x] tests (7-role matrix), migration round trip, live e2e captures (grades faked), FE guide Part 3, SOP
  - [x] lead calls accepted (lead 30, 2026-12-07); Opus review: no High, M1-M3 + L4-L6 fixed; L7 re-chain + L8 deferred
- [ ] FE 1 / FE 2 and the every-control re-walk (tracked in the FE repo `buildout-status.md`)

## 🟡 Finance spreadsheet import (design accepted 2026-12-17, D-FIN-IMP-1..12; spec FE repo `docs/superpowers/specs/2026-12-17-finance-spreadsheet-import-design.md`, FE #310)

Founders upload a `.xlsx` / `.csv` statement, map columns, preview, confirm into the ledger as `spreadsheet` rows; undo
within 30 days. FE guide `docs/fe-integration-guide-finance-import.md`. One PR per slice, chained.

- [x] **API IMP-0: ledger money columns to BIGINT** (D-FIN-IMP-10) — merged #283 (`0009c873`, 2026-12-17), migration
  `0117_ledger_amount_bigint`; SOP `docs/sop/2026-12-17-ledger-amount-bigint.md`
  - [x] `transactions.amount_minor`, `expenses.amount_minor`, `invoices.subtotal/tax/total_minor` to BIGINT
  - [x] one cap `LEDGER_MAX_MINOR` (₦100bn in #283; lowered to ₦10bn in IMP-A after review) in schemas, invoice totals, provider importer, funding record
  - [x] downgrade refuses while a row exceeds INTEGER; up/down/up + `alembic check` on a scratch DB
  - [x] live journey + FE guide section 1; FE `toMinor` checked (safe-integer guard, no change)
- [x] **API IMP-A: parsers** (no endpoints, no migration) — merged #284 (`8388d942`, 2026-12-18);
  SOP `docs/sop/2026-12-17-finance-import-parsers.md`
  - [x] bounded stdlib XLSX reader (zip entry/size/ratio caps, streamed byte count, no DTD, rels inside `xl/`, cached formula values, 1900/1904 serials)
  - [x] CSV reader (UTF-8/BOM then cp1252, NUL refused, delimiter sniff, field size limit)
  - [x] dates (dmy/mdy column vote, month names, ISO, serials, sanity window), amounts (Decimal, CR/DR, brackets, naira only, cap)
  - [x] skip rules (empty, repeated header, summary, continuation lines), header detection, mapping suggestion, fingerprint
  - [x] hostile and bank-shaped fixtures built in tests (221 tests)
  - [x] lead Opus review (no HIGH; M1 flat-memory walk, M2 sheet cap, L1 no truncation, L2 ₦10bn cap fixed; 2026-12-17)
- [x] **API IMP-B: batches, preview, confirm, undo, purge** (migration `0118_finance_imports`) — merged #285
  (`6f5e812f`, 2026-12-18); SOP `docs/sop/2026-12-18-finance-import-batches.md`. Lead 32 folded
  IMP-C's undo, housekeeping and profiles into this slice.
  - [x] batches + profiles tables, `spreadsheet` source, `import_batch_id`, `uq_transactions_startup_sheet_ref`
  - [x] upload (sniff, scan, private storage, 5 MB, 5,000 rows), mapping, preview, rows, confirm, list, get, discard
  - [x] dedupe 5.1 exact / 5.2 possible duplicate / 5.3 other sources (count-aware); categorisation + payout tagging
  - [x] preview token, advisory lock + `FOR UPDATE`, audit, runway refresh, rate limit; roles F, TM, accountant
  - [x] undo within 30 days; draft expiry 24 h; file purge after the undo window (hourly job); profiles list/delete
  - [x] parsing runs in the threadpool (all routes are `def`); ledger XLSX export keeps narrations as text
  - [x] live journey + FE guide section 3 (captures `e2e/_captures/finance_import/impb_*.json`)
  - [x] Opus review (auth, IDOR, races, dedupe, purge): no HIGH, M1-M3 fixed, L8-L10 deferred (SOP); CI green; merged
  - [x] nginx `6m` for the upload route — API #288 (merged 2026-12-18). Live server instead has `16m` per API host (2026-12-18), so 5–16 MB statements reach the app's own size error
  - [ ] Sheet choice: upload skips a header-less first sheet; `PUT /imports/{id}/sheet` (FE #318 walk finding 1) — branch `fix/finance-import-sheet-switch`
- [x] **API IMP-C** folded into IMP-B (above) on lead 32's scope, 2026-12-18
- [x] **FE IMP-1 + IMP-2** — merged FE #318 (`1e2afd1d`, 2026-12-18); walk 49/50 (FE `docs/checklist/finance-import-fe-walk.md`)
  - [ ] FE: use `PUT /sheet` on the Columns step; ledger "Spreadsheet" filter and "Imported" chip

## 🟡 Tools directory (design accepted 2026-12-18, D-TOOL-1..7; spec FE repo `docs/superpowers/specs/2026-12-18-tools-directory-design.md`, FE #320)

A free, staff-curated directory of startup tools: every signed-in user reads it; Featured tools by our team ("by
Beyric", never "built by Cofoundaz"); Connect for Paystack / Flutterwave; staff manage it in Admin › Tools. FE guide
`docs/fe-integration-guide-tools.md`.

- [ ] **API A: list, clicks, Admin CRUD, reorder, logo, seeds** (migration `0119_tools`) — branch `feature/tools-api`,
  PR open (not merged); SOP `docs/sop/2026-12-18-tools-directory-api.md`
  - [x] `tools` + `tool_clicks`, five seed rows; up/down/up + `alembic check` on a scratch DB
  - [x] `GET /tools?category=&q=` (any role, no workspace header; featured, order, name; cap 200)
  - [x] `POST /tools/{id}/click` 204, 60/min per user
  - [x] Admin (`moderation`): list with 7/30/all click counts, create, patch, hide/show, `PUT /order`, logo (PNG/JPEG/WebP, ≤1 MB, no SVG); reason + audit on every write
  - [x] validation: https + public host, Connect allow-list, unique slug, name unique ignoring case, maker never names Cofoundaz
  - [x] unit/API tests (63) + migration tests (2); live journey + 30 captures; FE guide
  - [ ] CI green on the PR; lead check; merged
- [ ] **FE A** (FE repo): `/tools`, sidebar RESOURCES item, remove the Marketplace mock, Admin › Tools, walk (6 roles, 1440 and 375)

## ⬜ Upcoming (from PRD — mapped as we reach each)

- [x] **Module 03 — AI Co-Founder** — *✅ MODULE 03 COMPLETE (owner decision, 2026-09-21)*: Slice 1
      (LLM seam + assessment narrative, PR #72) + Slice 2
      (structured output + canvas ai-fill worker, PR #77) merged; Slice 3 (typed records ai-fill
      worker, closing the last unconsumed ai-fill job type) merged (PR #81); Slice 4 (mission
      reason + health recommendation AI upgrade) merged (PR #83); Slice 5 (dashboard AI briefing)
      merged (PR #87); Slice 6 (roadmap re-plan rationale) merged (PR #90); Slice 7 (onboarding
      AI panel) merged (PR #92); see its own section above.
      All six named Module-03 AI consumers and the LLM seam are shipped, across seven build
      slices. Of the 3 infra items named since Slice 1: per-workspace LLM token budget and a
      workspace-level enrichment-status endpoint (`GET /ai/status`) shipped 2026-09-21 on
      `feat/llm-budget-ai-status` (SOP `docs/sop/2026-09-21-llm-budget-ai-status.md`); the
      non-OpenAI/Anthropic provider implementation is dropped won't-do (OpenAI-only,
      2026-09-21) — no remaining open Module-03 follow-ups
- [x] **Module 20 — Notifications** — *✅ ALL 4 SLICES BUILT — MODULE 20 COMPLETE*: Slice 1
      (In-App Feed + Fan-Out) merged (PR #58); Slice 2 (Email Delivery + Preferences + Worker)
      merged (PR #60); Slice 3 (Scheduler/Cron) merged (PR #71, migrations `0024_scheduled_runs` →
      `0025_roadmap_milestone_due_idx`); Slice 4 (Real-Time SSE) merged (PR #74, no migration);
      see its own section above.
      Device/closed-app push remains a genuinely separate, still-unbuilt follow-up (Slice 4 SOP)
- [x] **Module 17 — Learning Academy** — *✅ MERGED to `develop` (PR #59); see its own section above.* **2026-09-23:** its Module-03-deferred AI upgrade (shelf-level `recommendation_reason`, templated→AI on `GET /learning/recommendations`) shipped on `feat/module-03-deferred-ai-upgrades` (migration `0031_learning_recommendations`, commits `5035f56`→`2fb6501`) — SOP `docs/sop/2026-09-23-deferred-ai-upgrades.md`, FE guide `docs/fe-integration-guide-learning-recommendations.md` · brief `docs/handoff/module-17-learning-academy.md` · planned blueprint `docs/architecture/planned/modules-17-21-junior-handoff.md`
- [x] **Module 20 — Notifications PRD gaps (FE hand-off pass)** — **built 2026-10-29** on `feature/notifications-be-gaps` (migration `0081_notifications_gaps`; PR pending): server filters + counts, priority/module on rows, archive/restore, per-category In app + Email grid with locked critical alerts, working digest and quiet hours. SOP `docs/sop/2026-10-29-notifications-prd-gaps.md`, FE guide `docs/fe-integration-guide-notifications-inbox.md`.
- [x] **Module 23 — Team page (light, PRD overridden 2026-10-29)** — **built** on `feature/team-be-gaps` (no migration; PR pending): role change, remove, leave, invitation list / resend / revoke, Documents grants revoked on removal, Audit tab + CSV, comments index. Tasks, Directory and the grants matrix deliberately not built. SOP `docs/sop/2026-10-29-team-manage.md`, FE guide `docs/fe-integration-guide-team.md`.
- [x] **Module 21 — Founder Journal** — *✅ MERGED (PR #37); this line was stale — the Snapshot above (and the module tally) already counted it complete, this checkbox had just never been flipped.* **2026-09-23:** its Module-03-deferred AI upgrade (daily `prompt`, static→AI on `GET /journal/prompts/today`, grounded only in operational signals — never journal content or mood) shipped on `feat/module-03-deferred-ai-upgrades` (migration `0032_journal_prompts`, commits `f9f9b01`→`1797088`) — SOP `docs/sop/2026-09-23-deferred-ai-upgrades.md`, FE guide `docs/fe-integration-guide-journal.md` §1 · brief `docs/handoff/module-21-founder-journal.md` · planned blueprint `docs/architecture/planned/modules-17-21-junior-handoff.md`
- [x] **Module 10 — Marketing Hub** — *✅ ALL 5 SLICES BUILT — MODULE 10 COMPLETE (2026-09-29)*: Slice 1
      (Content Calendar + Channels + Overview CRUD spine, migration
      `0033_marketing_calendar_channels`), Slice 2 (Campaigns + Audience Segments,
      `0034_campaigns_segments`), Slice 3a (AI copy generation + plan-week,
      `0035_marketing_ai_generations`), Slice 3b (AI channel-plan recommender + fit notes,
      `0036_channel_fit_notes`), Slice 4 (SEO Tools, `0037_seo_tools`) and Slice 5 (Performance
      Analytics, `0038_marketing_metrics`) all merged to `develop`
      (PRs #100/#101/#102/#104/#105/#106); see its own section above. SOPs
      `docs/sop/2026-09-24-marketing-slice{1,2,3a}.md` + `docs/sop/2026-09-28-marketing-slice3b.md` +
      `docs/sop/2026-09-29-marketing-slice{4,5}.md`, FE guides
      `docs/fe-integration-guide-marketing-{calendar,campaigns,copy,channel-ai,seo,analytics}.md`.
- [x] **Module 09 — Validation Hub** — *🟢 shipped, merged to `develop` (PR #103, migration `0041_validation`); see its own section above* · brief `docs/handoff/module-09-validation-hub.md`
- [x] **Module 12 — Finance Hub** — *✅ COMPLETE: Slices 1–5 (2026-09-30) plus the later slices (a) payments core #167, (b) invoice automation #170, (c) ledger correctness #171, (d) model + Mono #176, (e) #184, D9/D10 #186; the once-deferred Integrations slice is shipped as (a)/(d) (Paystack, Flutterwave, Mono sandbox)* (earlier note, Slices 1–3 and 4a): Slice 1 transactions
      ledger + CRUD/categorize + cash-flow summary (migration `0039_finance_transactions`,
      `feat/module-12-finance-slice1`); Slice 2 Runway & Scenarios — persisted assumptions, 3-scenario
      projection, `finance.runway.low` alert, informational `money.runway_live` signal (migration
      `0040_finance_runway`, `feat/module-12-finance-slice2`); Slice 3 Invoices — server-computed totals, INV
      numbering, draft→sent→paid lifecycle + derived overdue, idempotent paid-inflow into Cash Flow/Runway with
      exact reversal, client email (migration `0042_finance_invoices`, `feat/module-12-finance-slice3`); Slice 4a
      Expenses — 1:1 expense↔outflow with edit-sync/delete-reverse into Cash Flow/Runway, generalized managed
      guard, receipts via storage, category summary (migration `0043_finance_expenses`,
      `feat/module-12-finance-slice4a`, PR #111); Slice 4b (Budgets, migration `0044_finance_budgets`, PR #112) and Slice 5 (Financial Model, migration `0045_finance_model`, `feat/module-12-finance-slice5`, PR pending) built; Integrations deferred; see its own section
      above. SOPs `docs/sop/2026-09-29-finance-slice{1,2,3}.md` + `docs/sop/2026-09-30-finance-slice4a.md`,
      FE guides `docs/fe-integration-guide-finance-{cashflow,runway,invoices,expenses}.md`.
- [x] **Module 19 — Calendar** — *✅ merged 2026-10-12 (PR #119); see its own section above* · brief `docs/handoff/module-19-calendar.md`
- [ ] **Module 13 — Legal & Compliance** — *🟡 Slice 1 merged (#214, migration `0106_legal`, 211 tests, live e2e + 20 captures); Slice 2 (Advisor Requests) built on `feature/legal-advisor-requests` (migration `0113_legal_advisor_requests`, 140 tests, live e2e + 16 captures, PR #254 open and remediated 2026-12-07); see its own section above. Slice 3 (templates + AI review) not started* · brief `docs/handoff/module-13-legal-compliance.md` · gap list FE repo `docs/checklist/legal-prd-gaps.md`
  - [ ] Slice 1 — Entity Formation checklist (code-defined catalog + per-startup progress) · IP Tracker CRUD ·
        Compliance Calendar CRUD (derived status, optional proof upload) · 14/7/1-day + overdue reminders on the scheduler
        · **settled (#125):** legal_advisor read-only · `legal_entities` deferred · **recurrence IN** (anchor-day
        `relativedelta`, idempotent spawn via unique `previous_item_id`) · IP renewals = scheduler scans `renewal_on` (no
        linked row) · today = UTC date, no re-arm on date move · NG + US-DE only, figures transcribed then **verified by
        Adebayo before prod** · IP status stored drafting/filed/registered, expired derived · FE must send stable step keys
  - [x] Slice 2 — Legal Advisor Requests, merged #270 `fed0aa19` 2026-12-14 (13.6: external `legal_advisor` role, scoped access, document versions)
  - [ ] Slice 3 — Contract Templates + AI Contract Review (13.2/13.3: LLM jobs, PDF/DOCX parsing)
- [ ] Remaining PRD modules — to be mapped into their own sections as scope firms up

**Reference docs:** system architecture blueprint `docs/architecture/system-architecture.md` (sync/verify after each module); planned-module blueprints under `docs/architecture/planned/`.

---

## Deferred follow-ups (tracked, non-blocking)

### Deferred AI upgrades (unblocked by Module 03)

Each is a small "seam it, defer it" AI slice inside an otherwise-complete (or in-progress)
module. Module 03's LLM seam, structured output, async-upgrade worker pattern, and the
per-workspace token budget all exist — so none of these are *blocked*. They
follow the established async-upgrade pattern (templated fallback written synchronously, an
`ai.*` worker job overwrites it via `complete*()`), and each is metered through
`app/platform/llm_budget.py`. **Modules 17 and 21 shipped 2026-09-23** on
`feat/module-03-deferred-ai-upgrades`; Module 09 remains with the junior.

- [x] **Module 17 — AI-picked learning recommendations** — **shipped 2026-09-23** as the
      shelf-level `recommendation_reason` (templated→AI on `GET /learning/recommendations`;
      migration `0031_learning_recommendations`, `ai.learning.recommendations` worker). Was v1
      deterministic stage-tag matching; the AI reason-line is now built. SOP
      `docs/sop/2026-09-23-deferred-ai-upgrades.md`, FE guide
      `docs/fe-integration-guide-learning-recommendations.md`. Per-course reasons +
      Health-Score-weighted sort key remain unbuilt follow-ups.
- [x] **Module 21 — Journal PRD gaps (FE hand-off pass)** — **built 2026-10-29** on `feature/journal-be-gaps` (migration `0080_journal_gaps`; PR pending): by-date read, richer list + month filter, stats, mood range + annotations, rule-based insights + supportive card, prompt dismiss + library, settings, optional passcode lock (`423 JOURNAL_LOCKED`), export, permanent delete, retros, opt-in reminder notifications. SOP `docs/sop/2026-10-29-journal-prd-gaps.md`, FE guide `docs/fe-integration-guide-journal.md` (regenerated from live captures). FE: hand-off brief `cofoundaz/docs/fe-handoff/journal.md`.
- [x] **Module 21 — AI context-aware journal prompts** — **shipped 2026-09-23** as the daily
      `prompt` upgrade (static→AI on `GET /journal/prompts/today`, grounded only in operational
      signals — never journal content or mood; migration `0032_journal_prompts`,
      `ai.journal.prompt` worker). SOP `docs/sop/2026-09-23-deferred-ai-upgrades.md`, FE guide
      `docs/fe-integration-guide-journal.md` §1. Mood/journal-aware prompts (behind consent)
      remain an unbuilt follow-up.
- [ ] **Module 09 — Validation Hub AI insight synthesizer** (`POST /validation/synthesize`) +
      interview-script generation (`POST /validation/scripts/generate`). Both are enqueue-a-job
      seams; v1 enqueues / ships plain CRUD. **In progress with the junior** (handoff + issue
      #62). Brief: `docs/handoff/module-09-validation-hub.md`.

### Tools directory API A follow-ups

- [x] Rename "Beyric Note Taker" to "Note Taker" (Adebayo, 2026-12-18): migration `0120_tools_note_taker_name`
- [x] Drop the "by Beyric" maker line from Luran AI and Note Taker (Adebayo, 2026-12-18): migration `0121_tools_drop_maker_line`
- [x] Real logos for Luran AI, Note Taker, GitHub, Flutterwave (Adebayo, 2026-12-18): migration `0122_tools_seed_logos` + FE PR 323 static files
- [ ] Paystack logo (site blocks automated downloads): upload in Admin › Tools
- [ ] Adebayo to confirm the seeded price labels for Luran AI and Note Taker (seeded `paid`)
- [ ] `DELETE /admin/tools/{id}/logo` (logos can only be replaced today); old logo file is not deleted on replace
- [ ] Link checking for stale tool URLs (design §7)

### Module 10 (Marketing Hub) Slice 1 follow-ups

Deferred by the Slice 1 design spec, not gaps introduced by accident — tracked here so Slices
2–5 (and any interim hardening) can pick them up deliberately. SOP:
`docs/sop/2026-09-24-marketing-slice1.md`.

- [ ] Auto-publish at `scheduled_at` — today's status transitions are manual `PATCH` only; would
      hook Module 20's cron/scheduler infra.
- [ ] Multi-channel calendar entries — `ContentCalendarEntry.channel` is a single `ChannelKey`
      today; broadening to multiple channels per entry needs a model change, not a mechanical
      extension.
- [ ] Media upload integration with Module 18 — `media_ref` is an untouched opaque string slot,
      not fetched/validated server-side yet.
- [ ] Granular per-module "Marketing grant" — access is workspace-wide founder/team_member today;
      no per-entry ownership or narrower grant (no per-module grant infra exists anywhere in this
      codebase yet). **Still open after Slice 2** — segments/campaigns hang off the same
      workspace-wide dependency, no narrower grant added.
- [ ] `PATCH /marketing/channels/{key}` 404s if called before that workspace's first
      `GET /marketing/channels` (which lazy-seeds the 8 rows) — documented as a deliberate
      write-path-simplicity tradeoff in the FE guide, not fixed here; a future pass could make
      `PATCH` auto-seed instead.

### Module 10 (Marketing Hub) Slice 2 follow-ups

Deferred by the Slice 2 design spec, not gaps introduced by accident — tracked here so Slices
3–5 (and any interim hardening) can pick them up deliberately. SOP:
`docs/sop/2026-09-24-marketing-slice2.md`.

- [x] AI channel-plan recommender for `channel_mix` — *shipped in Slice 3b*
      (`POST /marketing/channel-plan/recommend` → `GET
      /marketing/channel-plan/recommendations/{id}`, standalone, objective + stage → an 8-channel
      split summing to 100 + rationale). `channel_mix` on the campaign itself is still 100%
      manually entered — the recommendation is applied to the wizard's sliders client-side, no
      server-side write to the campaign row. See `docs/sop/2026-09-28-marketing-slice3b.md`.
- [x] `top_channel_by_conversions` filled — *shipped in Slice 5* (Overview fills; see
      `docs/sop/2026-09-29-marketing-slice5.md`). Campaign `metrics` deliberately **stays `{}`**:
      per-campaign numbers live in `GET /marketing/analytics` → `leaderboard` instead (see the
      Slice 5 follow-ups for the `campaign.metrics` JSONB cleanup).
- [ ] Segment rule execution — `AudienceSegment.definition` is stored/returned as an opaque JSON
      blob with no engine evaluating it against real user/customer data; `est_size` is a
      manually-entered number, not computed from the definition.
- [ ] Campaign Content step — no attach/generate-assets flow and no link from a campaign to
      specific Slice 1 calendar entries yet; the PRD's "Content" step of campaign planning is
      unbuilt.
- [ ] No `cancelled` terminal status — only `draft`/`active`/`paused`/`completed` exist;
      `completed` is the only terminal state, with no server-side "abandon this campaign"
      transition distinct from delete.

### Module 10 (Marketing Hub) Slice 3a follow-ups

Deferred by the Slice 3a design spec, not gaps introduced by accident — tracked here so Slice 3b
(and later slices) can pick them up deliberately. SOP:
`docs/sop/2026-09-24-marketing-slice3a.md`.

- [ ] Inline "Refine" on a generation's output — no endpoint to iterate on an existing
      generation (e.g. "make variant 2 punchier"); a founder must start a brand-new generation.
- [ ] No generation↔calendar-entry link persisted server-side — both FE compositions
      (Write-with-AI, Save-to-calendar/Add-all) are pure client-side orchestration over existing
      endpoints; "written with AI" provenance, if wanted, must be tracked client-side.
- [ ] No history-list endpoint for `plan_week` (unlike copy's `GET /copy/generations`) — a founder
      can poll a plan-week id they already have, but not browse past plan-week generations.
- [x] ~~Stub-provider `plan_week` entries are always empty~~ — *resolved in Slice 3b*
      (`plan_week_schema()`'s `channel` field now carries an `"enum"` constraint listing the 8
      `ChannelKey` values; `StubLLMClient._stub_value` already honored `enum` fields, so the stub
      now emits a valid `ChannelKey` and entries survive the worker's filter — `output.entries` is
      populated under the stub too. See `docs/sop/2026-09-28-marketing-slice3b.md` and the updated
      `docs/fe-integration-guide-marketing-copy.md` §5.)
- [x] AI channel-plan recommender + fit notes for `channel_mix` — *shipped in Slice 3b* (tracked
      above under Slice 2 follow-ups too, since it fills a Slice-2-owned field).

### Module 10 (Marketing Hub) Slice 3b follow-ups

Deferred by the Slice 3b design spec, not gaps introduced by accident — tracked here so Slice
3c/4/5 (and any interim hardening) can pick them up deliberately. SOP:
`docs/sop/2026-09-28-marketing-slice3b.md`.

- [ ] `Overview.ai_content_ideas` stays an explicit `null` — deferred per design decision D5 as
      "the least-defined AI surface" in the PRD; no committed slice number yet.
- [ ] `Overview.active_campaigns` stays `null` — a pre-existing Slice-2 leftover (campaigns shipped
      in Slice 2, but `overview()` never wires a live count for this field); noticed during Slice
      3b design but explicitly out of scope for that slice. Whichever slice picks it up should wire
      a real `Campaign.status == active` count, same shape as `active_channels`'s existing count.
- [ ] No history-list endpoint for `channel_plan` or `channel_fit` (design decision D1/D2 — YAGNI,
      same reasoning as plan-week's missing history list).
- [ ] No server-side link between a channel-plan recommendation and the campaign it informs — pure
      client-side orchestration (FE applies the split to the wizard's sliders).
- [ ] Inline "Refine" on a generation's output — still unbuilt, carried over from Slice 3a.
- [ ] Stub-provider `channel_mix` is always the even-split fallback (13/12 across the 8 channels),
      never a differentiated recommendation — `channel_plan_schema()`'s per-channel values are
      plain `integer`s with no `enum` (unlike a name-like field, an arbitrary percentage has no
      small fixed vocabulary to enumerate), so the stub always emits `0` for every channel and
      `normalize_channel_mix`'s all-zero fallback always fires. A real fix would need a
      `StubLLMClient` change (e.g. a per-property stub-value override), not attempted here as it's
      out of this slice's scope; real-provider behavior is unaffected. See the FE guide's boxed
      note and the SOP's Follow-ups.

### Module 10 (Marketing Hub) Slice 4 follow-ups

Deferred by the Slice 4 design spec, not gaps introduced by accident. SOP:
`docs/sop/2026-09-29-marketing-slice4.md`.

- [ ] External SEO-provider sync — keyword `volume`/`difficulty`/`current_rank` are founder-entered
      today; a provider integration + refresh job is a separate future slice.
- [ ] FE screens for the **on-page checklist** and **AI content-gap** — both are build-ahead (no
      screen consumes them yet); reconcile the FE guide and API shapes when the FE is built.
- [ ] Partially-filled brand-positioning `PUT` composes the statement template with blank gaps;
      `statement` is `null` only when all five parts are blank — untested edge, decide whether to
      require all five parts.
- [ ] `DELETE /marketing/seo/pages/{id}` has no dedicated test or e2e capture.

### Module 10 (Marketing Hub) Slice 5 follow-ups

Deferred by the Slice 5 design spec, not gaps introduced by accident. SOP:
`docs/sop/2026-09-29-marketing-slice5.md`. None block Module 10 being complete.

- [ ] Analytics export — belongs with Module 22 (Analytics & Reports).
- [ ] Ad-platform auto-ingestion (Google/Meta/etc. sync + refresh job) — metrics only enter via
      `POST /marketing/metrics` today.
- [ ] FE ingestion screen — none exists; `POST /marketing/metrics` is API-first / provisional and may
      change when one (or auto-ingestion) lands.
- [ ] Funnel additive-scope guidance — the funnel sums every row regardless of scope, so ingesting the
      same events at two scopes double-counts it (e.g. `conversion_rate` 8.1 in the sample capture);
      decide whether to enforce one scope per event, derive the funnel from a single scope, or add a
      dedupe/idempotency key.
- [ ] Metric dedupe / correction — ingestion is append-only; no update/delete endpoint.
- [ ] Missing tests: analytics-route 403 and the 1000-point ingest cap (both enforced, neither has a
      dedicated test).
- [ ] `campaign.metrics` JSONB — stays `{}` and is now dead weight; remove or populate once the FE
      confirms it reads `analytics.leaderboard`.

### Module 12 (Finance Hub) Slice 1 follow-ups

Deferred by the Slice 1 design spec, not gaps introduced by accident. SOP:
`docs/sop/2026-09-29-finance-slice1.md`. None block Slice 2.

- [x] Runway scenarios + `finance.runway.low` event + Health-Score finance signal — **done in Slice 2** (2026-09-29).
- [ ] Multi-currency conversion — summary sums `amount_minor` across currencies as one unit; needs a
      reporting currency + FX source.
- [ ] Mixed-currency summary — `currency` is only the most common one; no test exercises mixed
      currencies today.
- [ ] Revenue-vs-financing split — `monthly_revenue` counts every inflow, including a fundraise inside
      the trailing-3-month window.
- [ ] Transactions list pagination — currently returns the full filtered set.
- [ ] Missing live captures / tests: DELETE, the `category`/`direction`/`date_from`/`date_to` filters,
      and the 422/403/404 bodies are unit- or source-verified only.

### Module 12 (Finance Hub) Slice 2 follow-ups

Known non-blocking gaps, none introduced by accident. SOP: `docs/sop/2026-09-29-finance-slice2.md`.

- [ ] Concurrent double-fire race on `finance.runway.low` — `evaluate_runway_alert` reads
      `alert_is_low` unlocked, so two concurrent transaction commits can each publish. Fix:
      `with_for_update()` (+ `populate_existing`) on the settings row in the alert path.
- [ ] First transaction mutation creates a `finance_runway_settings` row without a PUT (alert dedup
      needs the row); harmless defaults `0/0/0`.
- [ ] +1 `cash_flow_summary` per transaction mutation (alert + signal each run it) — consolidate if it
      shows in profiles.
- [ ] `money.runway_live` has no `unique(startup_id, key)` constraint (delete-then-add upsert; a
      concurrent pair could leave two rows — self-heals on next write/recompute).
- [ ] `money.runway_live` can appear before a completed assessment (`score: null`) — FE must not assume
      signal ⇒ score.
- [ ] `money.runway_live` value `0` is ambiguous (cash-positive vs out-of-cash) — consider a sentinel or
      second key.
- [ ] No email category for `finance.runway.low` — in-app only.
- [ ] Fundraises count as revenue in scenario projections (inherits the Slice 1 revenue-vs-financing
      gap above).
- [ ] Unit-only (no live capture): 403 for non-finance roles + accountant access; over-int32 422;
      PATCH/DELETE running the alert hook; alert fan-out to other members; empty-workspace runway
      response (scenario `runway_months` `0.0`).

### Module 12 (Finance Hub) Slice 3 follow-ups

Known non-blocking gaps, none introduced by accident. SOP: `docs/sop/2026-09-29-finance-slice3.md`.

- [ ] Reminder / overdue **scheduler** — `auto_remind` is stored but nothing sends reminders; `overdue` is
      only derived on read. Needs a Module 20 scheduler job + email category + `invoice.overdue` notification.
- [ ] Server-side **PDF** — "Download PDF" is FE-only; no `GET /finance/invoices/{id}/pdf`.
- [ ] **Client / CRM entity** — `client_name` / `client_email` are free text per invoice.
- [ ] **Mixed currency not converted** — a foreign-currency invoice's inflow adds raw minor units into
      cash-on-hand / burn / revenue / runway (inherits the Slice 1 multi-currency gap above).
- [ ] `currency` **not ISO-4217-validated** — only length 1–3.
- [ ] `send` / `PATCH` / `DELETE` use an **unlocked fetch** — a double-tap Send can queue two
      `email.invoice_sent` jobs (two client emails); concurrent PATCHes can lose an update.
      `mark-paid` / `mark-unpaid` DO lock. Fix: `_get_invoice_locked` in `send_invoice` / `update_invoice`,
      or dedupe the job by `invoice_id`.
- [ ] No-op `mark-paid` (already paid) still **re-runs the runway hooks** — harmless self-healing, two
      extra `cash_flow_summary` computations per retry.
- [ ] No **`invoice.*` domain events** (`sent` / `paid` / `overdue`) — nothing reaches the notification
      feed or Health Score.
- [ ] Invoice `number` can be reused after deleting the newest draft (max-suffix + 1).
- [ ] Invoices list is unpaginated (full set, `created_at` desc).
- [ ] Unit-only (no live capture): real-Resend delivery of the invoice email; 403 for non-finance roles +
      accountant access; cross-tenant 404; half-up rounding; SAVEPOINT number retry; int32 overflow 422;
      runway alert/signal refresh on paid/unpaid; the row lock. The live `overdue` proof backdates `due_on`
      directly in the DB.

### Module 12 (Finance Hub) Slice 4a follow-ups

Known non-blocking gaps, none introduced by accident. SOP: `docs/sop/2026-09-30-finance-slice4a.md`.

- [x] ~~**Budgets (Slice 4b)**~~ — shipped (see Slice 4b follow-ups below). Matching is on the free-text,
      case- and whitespace-exact `category`; no normalisation was added.
- [ ] **Recurring-expense scheduler** — `recurring` is a stored, filterable flag only; nothing generates the next
      occurrence. Needs a Module 20 scheduler job.
- [ ] **Concurrent PATCH on one expense can desync it from its outflow** — `update_expense` reads without a row
      lock. Fix: `with_for_update()` + `populate_existing` in `update_expense` / `delete_expense`.
- [ ] **No idempotency key on money POSTs — module-wide** (`/finance/expenses`, `/finance/transactions`,
      `/finance/invoices`): a client retry can double-post. Cross-slice fix: Redis cache + in-flight sentinel.
- [ ] **Mixed currency not converted** — summary and each outflow add raw minor units (inherits the Slice 1
      multi-currency gap above).
- [ ] `currency` **not ISO-4217-validated** — only length 1–3.
- [ ] **Storage delete happens before the DB commit** (module-wide, matches Documents) — a rare commit failure can
      leave a row pointing at a deleted receipt file or orphan a stored file.
- [ ] **Receipt content type trusted from the header** — not sniffed from the bytes.
- [ ] **Future-dated expenses** appear in the category summary but not in cash-flow (`date <= today`).
- [ ] No **`expense.*` domain events**; expenses list is unpaginated.
- [ ] Unit-only (no live capture): 403 for non-finance roles + accountant access; cross-tenant 404; oversize
      (> 10 MB) receipt 422; `date_from`/`date_to` filters; runway alert/signal refresh through an expense; the
      Cloudinary `https` receipt URL (e2e ran local storage).

### Module 12 (Finance Hub) Slice 4b follow-ups

Known non-blocking gaps, none introduced by accident. SOP: `docs/sop/2026-09-30-finance-slice4b.md`.

- [ ] **Over-budget event / notification** — `over_budget` is derived on read only; no `finance.budget.over` event,
      in-app notification or email. Natural shape: a fire-once / re-arm Module 20 notification on the transition
      into over-budget, triggered from the expense create/edit/delete hooks (like `finance.runway.low`).
- [ ] **`draft-from-actuals` labels new budgets `NGN`** regardless of the category's expense currency (not the
      prevailing currency). Fix with the reporting-currency work.
- [ ] **Category matching is case- and whitespace-exact** — a mismatch silently shows 0 spent. FE owns a shared
      category picker for now; a normalised key or a shared `categories` table is a cross-slice change.
- [ ] **Mixed currency not converted** — `spent_minor` sums raw minor units across currencies (inherits the Slice 1
      multi-currency gap above).
- [ ] **`spent_for` does a whole-month group-by per single-budget read** (`GET`/`POST`/`PATCH` one budget). Filter the
      helper by category for the single-budget paths if it ever matters (the list already does one grouped query).
- [ ] **Department ≠ category modelling, unspent rollover and annual / quarterly budgets** not built.
- [ ] `currency` **not ISO-4217-validated**; **no idempotency key on `POST /finance/budgets`** (module-wide); list
      unpaginated; `copy-last-month` does not carry `notes`.
- [ ] **Budget service tests lack `autoflush=False` variants** (Slice 4a's expense tests have them) — add for
      `create_budget` / `_seed_missing`.
- [ ] Unit-only (no live capture): 403 for non-finance roles + accountant access; cross-tenant 404 / list
      isolation; the January → December seeder rollover; a partial-seed month; a draft whose sum exceeds int32.

### Module 12 (Finance Hub) Slice 5 follow-ups

Known non-blocking gaps, none introduced by accident. SOP: `docs/sop/2026-09-30-finance-slice5.md`.

- [ ] **XLSX export** — deferred (`openpyxl`); the FE Export button is FE-only for now.
- [ ] **36-month horizon** — v1 is 12 months (`horizon_months` column already exists).
- [ ] **Server-side sensitivity** — v1 sensitivity is client-side.
- [ ] **Itemised opex** — opex is a single line; no per-category opex.
- [ ] **Bank-account actuals** — via the deferred Integrations (external connectors) slice.
- [ ] **No concurrent-generation dedup** — two POSTs create two models and two LLM jobs.
- [ ] **Currency hardcoded `NGN`**; no multi-currency conversion.
- [ ] **Paid-in-capital plug** — pragmatic startup model, not full GAAP.
- [ ] **Financing counted as revenue** in the trailing-3-month seed (inherits the Slice 1 revenue-vs-financing gap).
- [ ] Unit-only (no live capture): the `failed` path (AI budget exceeded), RBAC 403 + accountant access, cross-tenant
      404, real-LLM (non-stub) numbers.

- [x] **Resend email backend** — shipped (PR #54, `cddafdc`). `ResendEmailSender` behind `EmailSender`, `EMAIL_BACKEND=resend`, httpx (no new dep), fail-loud; `RESEND_API_KEY` now a real Settings field; share-create notification made best-effort. SOP `docs/sop/2026-09-12-resend-email-backend.md`. **Deploy:** set `EMAIL_BACKEND=resend` + `RESEND_API_KEY` + a Resend-verified `EMAILS_FROM_EMAIL` in `.env.staging.enc`/`.env.production.enc`; verify a real send in staging (not exercised live — mocked in tests).
- [ ] `complete_assessment` should return `job_ids` (parity with `complete_onboarding`)
- [ ] Index `assessments.created_by` FK
- [ ] `compare` error distinction (in-progress vs not-found) if FE needs it
- [ ] `team_size` scoring tie edge case
- [ ] `MFA_ENCRYPTION_KEY` must be set per environment (empty → 500)
- [x] Commit `poetry.lock` (currently gitignored) before reproducible deploy — *un-gitignored and
      git-staged 2026-08-27; still needs an actual commit, nothing is committed yet*
- [ ] `LocalStorage` returns a filesystem path, not an HTTP URL — `logo_url` not FE-renderable until a URL-returning storage backend lands
- [ ] No async worker draining `jobs` yet (Modules 05/06 decide)
- [ ] Trivy: **3 HIGH** remaining (all `starlette` 0.46.2; was 6 before the
      `python-multipart` bump). 0 CRITICAL, zero OS-package findings. Nothing
      suppressed in `.trivyignore`; CI's `build` job is expected red until triaged
- [x] ~~`pip-audit`: **10 advisories** remaining~~ — **0 as of 2026-10-12**, nothing suppressed (PyJWT migration). Historical: — `starlette` (9) + `ecdsa` 0.19.2
      (`PYSEC-2026-1325`, no fix, via `python-jose`); was 16. Nothing suppressed
      in `.github/security/pip-audit-ignores.txt`
- [x] **Migrated `python-jose` → `PyJWT`** (2026-10-12, **merged PR #122 `bbd21f2`**). Removed python-jose,
      ecdsa, rsa and pyasn1; cleared **both** `CVE-2026-85394` and `PYSEC-2026-1325`, so
      `.github/security/pip-audit-ignores.txt` is empty and pip-audit is clean with no suppressions. Contract suite
      `tests/core/test_jwt_contract.py` (13 tests, committed red-first) proves pre-deploy tokens still authenticate.
      SOP `docs/sop/2026-10-12-python-jose-to-pyjwt-migration.md`
- [ ] _Follow-up:_ confirm staging/prod `SECRET_KEY` ≥ 32 bytes, then consider PyJWT `enforce_minimum_key_length`
- [ ] Refactor `validate_answer` (`app/services/assessment/engine.py`) so ruff's
      `max-complexity` can drop 12 → the common default of 10. It is the only
      function above 10
- [ ] Enable SonarCloud (create project, replace the CHANGE_ME `projectKey` /
      `organization`, add `SONAR_TOKEN`) — see `docs/deployment/GITHUB_ACTIONS_SETUP.md`
- [ ] Triage the first CodeQL baseline, then decide whether to promote it from
      report-only to blocking via branch-protection code-scanning requirements
- [ ] Confirm Dependabot actually opens Docker **digest** PRs — the digest lives in
      an `ARG PYTHON_IMAGE=...` default rather than a bare `FROM` literal, which its
      Docker parser is not guaranteed to follow. If nothing appears within two
      weeks of enabling, refresh by hand and treat as unverified
- [ ] **Both compose files remain unscanned by any IaC tool.** `trivy config`
      targets Dockerfile/K8s/Terraform/CloudFormation/Helm; Checkov 3.3.15 has no
      `docker_compose` framework at all. Closing this needs a compose-specific
      linter, not another general IaC scanner
- [x] ~~`starlette` 0.46.2 — **3 HIGH** blocking `trivy image`~~ — **resolved.** The tree is
      on starlette **1.6.0** (pin `>=1.3.1,<2.0.0`), and `make scan` is clean: the only HIGH
      left in `trivy fs` is `ecdsa` CVE-2024-23342 (transitive via `python-jose`, no fixed
      version published, report-only). Verified 2026-08-29 alongside the fastapi bump
- [ ] **GitHub Actions billing block (2026-10-14 →, still on 2026-10-17):** no job starts. Fix in GitHub Billing & plans,
      then re-run the `develop` CI (`38643446554`) and the `CD (staging)` run for `25f71da`
- [ ] **Staging not verified since `2ad0698` (2026-10-02):** Calendar (#119) and PyJWT (#122) have never passed the live
      staging gate; `develop` is 261 commits / 38 merges ahead of `main`. Re-verify on staging before any prod promotion
- [ ] DNS residual: remove `ns1.cloudoon.com` from the zone's own apex NS records (it's already out of the `.com`
      delegation; it still serves a stale serial-`2026101001` zone)
- [ ] **Rate limits are per-worker, not global.** slowapi uses in-memory `MemoryStorage`, so
      the real ceiling in production is `WEB_CONCURRENCY × RATE_LIMIT_PER_MINUTE`
      (measured: 4 workers × 120 = **480**, not 120). Pre-existing, not a regression, but now
      quantified. Redis is already a dependency — pointing slowapi's storage at it would make
      the limit global and exact. Do this before the limit is treated as a security control
      rather than an abuse damper
- [ ] **Only 13 of 27 e2e tests gate production.** The other 14 need
      `EMAIL_FILE_DIR` on the same machine as the test run (they reach the
      `mailbox` fixture, mostly via `make_verified_user`), which a remote runner
      does not have. The full local suite still runs against a local server — but only in
      `ci.yml`'s `e2e` job, which is **PR-only** as of the 2026-09-03 event split (never on a
      push to `develop` — see the cost-model comment atop `ci.yml`), so it is not a safety net
      for a direct push the way `lint`/`test`/`security` are. Widening the live gate needs
      mail-dir transport over SSH or an on-VPS runner
- [ ] **No secret has been created yet.** `.env.staging.enc` / `.env.production.enc`
      do not exist and `ENV_ENCRYPTION_KEY` is not in GitHub — the one-time setup
      in `docs/deployment/ENV_ENCRYPTION.md` §4 is Adebayo's to run
- [ ] `APP_URL` must be set as a **staging** environment variable, not only
      production — the staging gate (`live-e2e.yml`, called from `cd-staging.yml`) uses it as
      `E2E_BASE_URL`. Production's `APP_URL` now also feeds `live-e2e.yml` when it is dispatched
      on demand with `environment: production`
- [ ] The staging/production deploy path has **never run against a real VPS** — no
      SSH deploy, no scp, no GHCR pull from a server; neither `cd-staging.yml` (4 jobs:
      `build-and-push` → `staging-deploy` → `staging-e2e` → `mark-staging-verified`) nor
      `cd-production.yml` (2 jobs: `resolve-artifact` → `production-deploy`) has ever executed
- [ ] CodeQL, `dependency-review` and SonarCloud have **never executed** — none can
      run locally; first signal comes from the first GitHub Actions run/PR
- [ ] The `SECRET_KEY` committed to `.env.example` in `36ee5d51` is public in git history and must
      be treated as compromised — confirm no deployed environment ever used it; clearing it from
      history needs `git-filter-repo` + force-push + everyone re-cloning
- [ ] Production deploy path (`docker-compose.prod.yml`, hardened `Dockerfile`,
      `cd-production.yml`) has never been exercised against a real VPS — no SSH deploy, no
      nginx, no UFW, no GHCR push/pull; the workflows have never executed on GitHub
- [ ] `deploy.resources.reservations.cpus` is declarative-only outside Swarm (verified
      `CpuShares`/`CpuQuota`/`CpuPeriod` all `0` on Compose v2.40.3) — memory reservations do apply
- [ ] `uvicorn.workers.UvicornWorker` is deprecated upstream in favour of the `uvicorn-worker`
      package — works today on uvicorn 0.32.1
- [ ] Local venv runs Python 3.14 while the project targets 3.11 (CI uses 3.11) — pre-existing,
      not introduced by the deployment hardening pass
- [ ] **`FORWARDED_ALLOW_IPS=*` is not set in any real environment.** Until it is added to
      `.env.staging` / `.env.production` and re-encrypted, the app's anonymous rate limit is a
      single global bucket and `X-Forwarded-Proto` is not honoured behind nginx
- [ ] nginx upstream ports (8000/8001 in `deploy/nginx/conf.d/20-upstreams.conf`) and each
      stack's `API_PORT` must agree; nothing enforces it. Disagreement shows up as a 502 on one
      vhost only. A deploy-time assertion would close it
- [ ] No certificate-expiry monitoring from off-host — certbot can fail silently on a rate limit
      or a DNS change
- [ ] `deploy/nginx/` has no CI coverage. A job running just `nginx -t` inside the nginx
      container would be cheap and is not done


## Validation Hub PRD completion (2026-10-19)
- [x] Slice (a) BE: overview + riskiest nudge, Design experiment (AI draft), hosted smoke-test pages at `/p/{slug}`
      (slug reservation, visit/click/signup capture, waitlist), server verdict, milestone notification, deletes
      (branch `feat/validation-prd-a`, migration 0056, guide `docs/fe-integration-guide-validation-prd-a.md`)
- [x] Slice (a) FE (#114) + live re-walk on develop (2026-10-19, `cofoundaz/docs/checklist/validation-rewalk.md`)
- [x] Slice (b) BE: interview scripts + Insight Synthesizer (branch `feat/validation-prd-b`, migration 0057, guide
      `docs/fe-integration-guide-validation-prd-b.md`, SOP `docs/sop/2026-10-19-validation-prd-b.md`)
  - [x] `interview_scripts`: AI job saves a 6-10 question script with tips; list/get/edit (stable question ids)/delete
  - [x] `insight_reports`: synthesizer over interviews and/or open survey answers (no names, no closed answers),
        verbatim-only quotes, suggestions only for real assumptions that change status
  - [x] Per-suggestion Apply (row lock, 409 on repeat); `validation.insight.detected` + PRD notification to founders + team members
  - [x] Tests first (20), e2e journey + captures, real-model captures
- [ ] Slice (b) FE (sub-session) + live re-walk
- [x] Slice (c) BE: MVP feedback (D-VAL-2/3) + BE bits of rows 9 and 10 (branch `feat/validation-prd-c`, migration 0058,
      guide `docs/fe-integration-guide-validation-prd-c.md`, SOP `docs/sop/2026-10-19-validation-prd-c.md`)
  - [x] Inbox: interview quotes + open survey answers mirrored in (read-only, dismiss/restore), manual entries
        tagged interview / in_app / email
  - [x] AI theme clustering runs; "{theme} mentioned {n}× across {m} sources" derived on read; Send to roadmap (once)
  - [x] Synthesizer `source=feedback`; open survey answers endpoint; share-link rotation; `linked_experiments`
  - [x] Tests first, e2e journey + captures, real-model captures
- [ ] Slice (c) FE (sub-session) + live re-walk


## Settings + Billing (2026-10-27)
Gap list and D-SET questions: `cofoundaz/docs/checklist/settings-prd-gaps.md`.
- [x] (a) Settings BE: profile edit + avatar, change password, 2FA status/disable/new backup codes, sessions list/revoke, workspace
      settings + logo, notification digest/quiet-hours storage (branch `feature/settings-be`, migration 0077, guide
      `docs/fe-integration-guide-settings.md`, SOP `docs/sop/2026-10-27-settings-be-account.md`)
  - [x] Tests first (53), e2e journey + captures
  - [ ] FE sub-session + live re-walk of every control (1440 + 375, every role)
- [x] (b) Billing BE on Paystack, built to the recommended defaults (branch `feature/settings-billing`, migration 0078, guide
      `docs/fe-integration-guide-settings-billing.md`, SOP `docs/sop/2026-10-27-settings-be-billing.md`); D-SET-1 to 14 accepted by Adebayo 2026-10-29
  - [x] Plans, checkout + callback verify, HMAC-verified idempotent webhook, subscription state (trial/grace/cancel/scheduled downgrade), prorated upgrade
  - [x] Usage meters, invoices + PDF receipts, cards, credit-pack add-ons, billing details, notifications, plan gate (dark) on Sales outreach
  - [x] Opus review of webhook/money/plan-gate paths, findings fixed
  - [ ] Live Paystack round trip (hosted checkout, real charge, real webhook delivery); FE sub-session + re-walk; flip `PLAN_ENFORCEMENT`
- [ ] Deferred: digest sender + quiet hours enforcement; account deletion/export; AI preferences/memory; SMS 2FA

## AI preferences (Settings S8, 2026-10-30)
- [x] `GET/PATCH /ai/settings` (proactive suggestions, daily briefing, tone) that change behaviour; migration 0082; guide
      `docs/fe-integration-guide-ai-settings.md`; SOP `docs/sop/2026-10-30-ai-preferences.md`
  - [x] Briefing off: no generation/trigger, no notification; suggestions off: briefing actions + opportunities hidden, course-recommended notification skipped; tone in chat and briefing prompts
  - [ ] FE wiring + live re-walk; verify tone with the real model
- [ ] Deferred: "What I remember" / Forget / Clear all (needs a memory store)


## ✅ Admin + Super Admin portals (Modules 25, 26): API slices A-E, Tickets and Reports MERGED (#205, #206, #207, #208, #209, #211, #212; migrations 0083-0088); staff fixes SO1/SO4 #251. **FE in progress (Samuel); his four PRs were reverted in FE #267 pending fixes**

Spec `cofoundaz/docs/superpowers/specs/2026-10-31-admin-portals-design.md` (D-ADM-1..13). Slice A blocks every other admin slice. SOP `docs/sop/2026-10-31-admin-staff-access.md`, FE guide `docs/fe-integration-guide-admin-staff.md`.

### Slice A: staff access, staff routes, audit explorer (API)
- [x] `platform_staff` table + migration 0083 (role, scopes[], invited_by, revoked_at)
- [x] `require_staff(scope)` / `require_super_admin`: role read from the DB per request, TOTP required, non-staff get the unknown-route 404
- [x] Fresh single-use TOTP step-up on each Super Admin mutation (window recorded in the SOP)
- [x] `/super-admin/staff` list, invite (and reinstate), revoke; required reason on every mutation via `write_audit`
- [x] `python -m app.scripts.create_super_admin <email>`
- [x] `audit_log` append-only trigger (checked first: no job or test deletes rows)
- [x] `/super-admin/audit` explorer (actor, action, workspace, date filters, cursor) + audited CSV export
- [x] `get_current_user` rejects tokens with a `typ` claim (calendar OAuth state could be used as a bearer token)
- [x] Unit tests, live e2e journey, live-captured FE guide, SOP, Opus review fixes
- [x] CI green on the PR, merged (#205, 2026-10-31)

### Slices (all API slices merged)
- [x] B: Users, Workspaces (read-only), Dashboard KPIs (#206)
- [x] C: Billing overrides (refund, credit, extend trial, comp): #207
- [x] D: Feature flags: #208
- [x] E: Maintenance mode + global sign-out with a second approver: #209
- [x] Tickets #211, Reported issues #212; expert vetting shipped with Marketplace slice A (#220)
- [ ] FE for both consoles: Samuel; reverted in FE #267 pending a fix list (API side done)
- [ ] Content CMS (not built; unverified whether still wanted)

### Admin slice D: Feature flags (2026-10-31, branch `feature/admin-feature-flags`, migration 0084, PR pending)

SOP `docs/sop/2026-10-31-admin-feature-flags.md`, FE guide `docs/fe-integration-guide-admin-flags.md`.
- [x] `feature_flags` table (key, name, description, stage beta/ga/internal, enabled, rollout %, workspace allow-list)
- [x] Stable bucketing and `is_enabled(db, key, workspace_id)`; unknown flag is off
- [x] Super Admin list, create, update, impact preview; step-up, reason, audit row on each write
- [x] `GET /flags`: the app's on-only map for the current workspace
- [x] Unit tests (26), live e2e journey safe for the shared e2e database, Opus review (no High; Mediums fixed)
- [x] CI green on the PR, merged (#208, 2026-10-31)
- [ ] Follow-ups: check-before-step-up ordering, flag archive/delete, plan/stage targeting (P7b), wiring features to flags

### Deferred follow-ups (slice A)
- [ ] Emailed staff invite for people without an account yet
- [ ] Block TRUNCATE on `audit_log`; separate immutable audit store; hardware-key MFA

### Admin slice B: Users, Workspaces, Dashboard KPIs (2026-10-31, branch `feature/admin-users-workspaces`, no migration, PR pending)

Built to the accepted calls P1 to P13 (Adebayo, "Accept all defaults"). SOP `docs/sop/2026-10-31-admin-users-workspaces.md`, FE guide `docs/fe-integration-guide-admin-users.md` (and PATCH + `last_login_at` in `fe-integration-guide-admin-staff.md`).
- [x] Users: search (email, name, workspace, ids), filters, profile with sessions and subscription, `can` flags
- [x] Suspend (signs out at once, blocks sign-in, kills reset and verification links), unsuspend (restores the right state)
- [x] Send password reset, resend verification (60 s cooldown, send-failure rollback)
- [x] A fresh code and a reason on every staff mutation (P1); staff-on-staff limits (P2)
- [x] Workspaces list and read-only detail (P11)
- [x] Dashboard KPIs with the P3 definitions (deltas only where history exists)
- [x] `PATCH /super-admin/staff/{id}` (P9) and `last_login_at` on staff rows (S14)
- [x] Suspension also holds at MFA challenge, refresh and password reset; `POST /auth/verify` no longer lifts it
- [x] Unit tests, live e2e journey, Opus review (no High or Medium; Lows fixed)
- [x] CI green on the PR, merged (#206, 2026-10-31)
- [ ] Follow-ups: daily platform snapshots for paid conversion and MRR deltas

### Admin slice C: Billing overrides (2026-10-31, branch `feature/admin-billing-overrides`, migration `0085_billing_overrides`, on develop after #206 merged, PR draft)

Decisions from Adebayo ("use defaults"): credit = AI credits, comp = paid plan for N days, refund = internal entry. SOP `docs/sop/2026-10-31-admin-billing-overrides.md`, FE guide `docs/fe-integration-guide-admin-billing.md`.
- [x] `billing_overrides` ledger + `comped` + `refunded_minor` (migration 0084, refund cap check)
- [x] Refund recorded as pending (partial/full, over-refund guard incl. pending); founder sees it only after staff mark it done, then the invoice flips to `refunded` (Adebayo "Accept all four")
- [x] Credit (AI credits visible in Usage at once)
- [x] Extend trial (1-60 days, 90-day cap)
- [x] Comp (lapses by itself; founder cancel/resume/change blocked; MRR excludes it)
- [x] Step-up + reason + audit row + `request_id` idempotency + locks on every override
- [x] Unit tests, live e2e journey, live-captured FE guide, SOP, Opus review fixes
- [x] CI green, merged (#207, 2026-11-02)
- [ ] FE console page (junior dev) and founder-app handling of `comped` / `refunded_minor`
- [ ] Follow-ups: cancel a pending refund, four-eyes on mark-done, Paystack refund call, "end comp" route, credit clawback on add-on refund, comp expiry notice

### Admin slice E: maintenance mode and global sign-out (2026-10-31, branch `feature/admin-danger-zone`, migration `0086_admin_danger_zone`, PR pending)

SOP `docs/sop/2026-10-31-admin-danger-zone.md`, FE guide `docs/fe-integration-guide-admin-danger-zone.md`. Chained on 0085_billing_overrides.
- [x] Approval requests: request, approve, reject, cancel, expiry (1 h), list; requester never decides; step-up, reason, audit on each
- [x] Maintenance mode: one middleware, allow-list (sign-in, staff, health, webhooks), 503 `MAINTENANCE_MODE`; public `GET /platform/status`
- [x] Switching it off: any one Super Admin alone (never needs a second person)
- [x] Global sign-out: revokes all sessions, kills existing access tokens (`iat` cutoff), staff sign back in; open streams close
- [x] Unit tests, live e2e (leaves maintenance off even on failure), three Opus reviews with fixes
- [x] CI green on the PR, merged (#209, 2026-11-02)
- [ ] Follow-ups: smoke-page signups during maintenance (product call), DB-clock cutoff if the API scales out


### Admin Tickets: founder Help intake + staff Support (2026-11-02, branch `feature/admin-tickets`, migration `0087_support_tickets`, PR pending)

SOP `docs/sop/2026-11-02-admin-tickets.md`, FE guide `docs/fe-integration-guide-admin-tickets.md`, calls T1 to T8 in the SOP. Gap rows A16, A17, A18, A9, A3 and P4.
- [x] Models + migration 0087 (tickets, thread messages, staff-only notes, canned replies; ticket-number sequence)
- [x] Founder: open, list, read, reply (reopens within 14 days), rate limits, email on staff reply and resolve
- [x] Staff: queue tabs + filters + search (P13), SLA states, assign, priority, internal notes, canned CRUD, escalate (reason), resolve, reopen; audit row per action
- [x] Dashboard `needs_attention` count (A9) at `/admin/dashboard/attention`
- [x] 45 API tests incl. IDOR and guard matrix; live e2e + captured FE guide; Opus review fixed; merged #211 (2026-11-02)
- [ ] FE: Settings > Help entry and Support tab (brief `docs/fe-handoff/admin-support-tickets.md`, FE dev)
- [ ] Deferred: attachments, AI triage, email-in, assignee notification, de-escalate, SLA on resolution

### Admin Reported issues: founder "report this" + staff moderation queue (2026-11-02, branch `feature/admin-reports`, migration `0088_content_reports` on `0087`, PR pending)

SOP `docs/sop/2026-11-02-admin-reports.md`, FE guide `docs/fe-integration-guide-admin-reports.md`, calls R1 to R12 in the SOP. PRD 25.5, gap row A21. Rebased on develop after Tickets (#211).
- [x] Models + migration 0088 (content reports, removed-by-moderation flag on comments and AI messages)
- [x] Founder: report an AI reply or a comment (reason, note), one live report per item, rate limit, `GET /reports/mine`
- [x] Staff (`moderation` scope + Super Admin): queue tabs Open / Escalated / Closed, filters, search, detail with the snippet only; dismiss, escalate (reason), remove and restore (step-up); only a Super Admin decides escalations; audit row per action
- [x] Authors see "Removed by moderation" in comments, the threads index and AI chats; removed comments can't be edited
- [x] 33 API tests incl. IDOR and no-source-thread checks; live e2e + captured FE guide; merged #212 (2026-11-02)
- [ ] FE: Report action on AI replies and comments, and the Admin Reports tab (brief `docs/fe-handoff/admin-reported-issues.md`, FE dev)
- [ ] Deferred: Marketplace reviews, author/reporter notifications, withdraw own report, Sales Coach and Marketing AI output reports, repeat-offender view
- [x] SO1 (2026-11-18, merged #251 `3f3e8f12`, branch `fix/staff-report-author-and-onboarding`): a nameless author reads "A team member", never their email (SOP `docs/sop/2026-11-18-staff-report-author-and-onboarding.md`)
- [x] SO4 (same branch + FE `fix/staff-skip-onboarding`): `/auth/me` `staff_role`; onboarding 409 `ONBOARDING_NOT_FOR_STAFF` for staff; console KPIs leave out staff-owned workspaces and staff sign-ups; FE routes staff to the console
- [ ] Follow-up: hide staff-owned ghost workspaces from `GET /admin/workspaces` (or soft-delete them) if Adebayo wants
- [x] Reinstated staff (2026-12-14, branch `fix/reinstated-staff-onboarding`, re-walk FE #287): an untouched own draft (made while revoked) is hidden from a staff member's `/auth/me` and refused 409 by onboarding, so they land on the console; draft kept, KPIs already skip it (SOP `docs/sop/2026-12-14-reinstated-staff-onboarding.md`)
- [x] Staff plans + staff never onboard (2026-12-15, branch `fix/staff-billing-plans-and-onboarding`): `GET /billing/plans` answers 200 to active staff with no workspace header (was 422); any unfinished own draft is hidden from staff, even one at step 1 (SOP `docs/sop/2026-12-15-staff-billing-plans-and-onboarding.md`)


## CI pipeline speed (2026-11-05, merged #215)
- [x] Measure before-timings (last green develop pushes + a full PR run) — in the SOP/PR body
- [x] Path filter + always-reporting `CI gate`; docs-only PR skips the heavy jobs
- [x] Unit suite in 4 `pytest-split` shards, coverage combined, 95% gate on the combined number
- [x] `critical` e2e marker on 10 journeys; PRs run critical + touched areas; push/nightly run all
- [x] Poetry `.venv` cache (already in place) and PR `concurrency` cancel-in-progress verified
- [ ] Enable Dependency graph + set `ENABLE_CODE_SCANNING=true` (Adebayo; SOP `docs/sop/2026-11-05-ci-pipeline-speed.md`)
- [x] Date-dependent tests fixed (2026-12-07, `fix/develop-red-billing-e2e`): billing e2e fixed `paid_at` lapsed the plan from 2026-12-04; marketplace slots e2e + unit broke on Saturdays. SOP `docs/sop/2026-12-07-date-bomb-tests-billing-marketplace.md`

---

## ✅ Module 15 — Investor Readiness (design accepted 2026-11-05; API slices A, B, C, D MERGED: A #216, B #219, D #221, C #236 `f7073893`; sidebar visibility is Adebayo's call, stays hidden per 2026-11-12)

Design: `cofoundaz/docs/superpowers/specs/2026-11-05-investor-readiness-design.md`; gaps and D-IR-1..7 (all accepted):
`cofoundaz/docs/checklist/investor-readiness-prd-gaps.md`. Order: A, then B and D in parallel, then C, then FE, re-walk, unhide.

- [x] **Slice A: score + history** (`feature/readiness-score`, migration `0089_readiness_scores`, SOP `docs/sop/2026-11-05-investor-readiness-score.md`, FE guide `docs/fe-integration-guide-investor-readiness.md`)
  - [x] 23-signal table reusing Health readers; weights, bands, 69 cap until model + reviewed deck + proof (D-IR-2); reviewed deck met by slice B
  - [x] `readiness_scores`, `readiness_score_history`, `readiness_inputs`
  - [x] `GET /readiness/score`, `POST /readiness/score/recompute`, `GET /readiness/history`, `GET /readiness/snapshot`, `GET`/`PUT /readiness/inputs`
  - [x] Roles per D-IR-4 (founder + team member read, founder writes), a test per role
  - [x] Triggers: events, stale-on-read (15 min), nightly; `readiness.updated`; `readiness.improved` notification
  - [x] Unit + API + live e2e journey; migration round trip; live-captured FE guide
- [x] **Slice B: deck review** (`feature/readiness-deck-review`, migration `0091_readiness_deck_reviews`, SOP `docs/sop/2026-11-06-investor-readiness-deck-review.md`, FE guide section 12)
  - [x] Upload via Documents, `POST/GET /readiness/deck-reviews`, job `ai.readiness.deck_review` under the AI budget, dedupe by content hash, versions
  - [x] pypdf extraction, layout-check Design score (D-IR-5), prompt-injection fence, clamped model output
  - [x] pypdfium2 thumbnails with signed links; Story signals; `pitch_deck_reviewed` must-have; history log and marker
  - [x] Unit + API (all roles) + live e2e journey (canned model); migration round trip
  - [ ] _Not verified:_ a real model run (quality, token cost), Cloudinary thumbnails
- [x] **Slice D: Mock Q&A** (`feature/readiness-mock-qa`, migration `0093_readiness_mock_qa`, SOP `docs/sop/2026-11-06-investor-readiness-mock-qa.md`, FE guide section 13)
  - [x] `POST/GET /readiness/qa-sessions`, answer and end routes; 10 answers per session; 40k-token start gate; one open session; investor personas and context from real signals
  - [x] Scoring job `ai.readiness.qa_score` under the AI budget; ratings clamped, strongest/weakest/overall decided in code; failed calls billed so retries are not free
  - [x] Roles per D-IR-4/7: founder everything, team member ratings and counts only (tested: no words leak), others 403
  - [x] `story.mock_qa` signal, History log + markers, "Mock Q&A session summary ready" notification (founders)
  - [x] `expected_turn` double-submit guard, continue-time budget gate, failed scoring re-queueable; 90-day purge (transcript, context and scorecard text; daily job) tested; migration round trip; live e2e (stub investor, scripted scorer)
  - [ ] _Not verified:_ a real model run (questions, ratings, token cost); the purge job on a live worker
- [x] **Slice C: narrative check** (`feature/readiness-narrative`, migration `0103_readiness_narrative`, SOP `docs/sop/2026-11-06-investor-readiness-narrative.md`, FE guide section 14) — PR open 2026-11-06
  - [x] `readiness_narrative` (one draft per workspace), `narrative_checks` (claims, use of funds, facts, findings, tokens)
  - [x] `GET/PUT /readiness/narrative`, `POST /readiness/narrative/check` (202 queued / 200 in progress or reused), `GET /readiness/narrative/checks/latest`
  - [x] Job `ai.readiness.narrative_check` under the AI budget; one extraction call; quote and value verified in code; targets dropped; 10,000-token pre-flight
  - [x] Facts builder (books, model, team, Funding round) and comparator (10% / 25% bands, deck vs draft, unverified); claims reused for free when the text is unchanged
  - [x] `story.narrative` and `financials.use_of_funds` signals; `readiness.narrative.checked` forces a refresh; History log and marker
  - [x] Roles per D-IR-4 (all 7 roles tested); Opus review, 10 findings fixed; migration round trip
  - [x] Live e2e journey, extraction **on the real model** (1,329 tokens per check), live-captured FE guide
  - [ ] _Follow-up:_ slice B and D JSON schemas are not OpenAI strict-mode valid (found by this slice's real run)
- [ ] FE pass built on `feature/investor-readiness-fe` per the FE buildout table (merge and lead re-walk: see FE repo checklist; unverified here); **unhide only on Adebayo's word**
- [ ] Real-model re-runs (deck review, mock Q&A, narrative check) after the OpenAI top-up
- [ ] _Deferred:_ Academy "Learn how" link per gap · revenue growth and non-NGN revenue signals · founder agreement linked to a signature

---

## 🟡 Module 14 — Funding Hub (design accepted 2026-11-05; slices A-E MERGED: A #218, B #222, C #229, D #235, E #242 `2915cfc7` (0107); **paused**, stays hidden; F, fund directory and B2 deferred 2026-11-13)

Design: `cofoundaz/docs/superpowers/specs/2026-11-05-funding-hub-design.md`; gaps and D-FUND-1..8 (all accepted):
`cofoundaz/docs/checklist/funding-prd-gaps.md`. Order: A, B, C, D, E, F, then FE pass, every-control re-walk, unhide with Investor Readiness.

- [x] **Slice A: round + pipeline** (`feature/funding-pipeline`, migration `0090_funding_core`, stacked on `feature/readiness-score`; SOP `docs/sop/2026-11-05-funding-pipeline.md`, FE guide `docs/fe-integration-guide-funding.md`)
  - [x] `funding_rounds` (one unfinished per workspace), `investors`, `investor_events`
  - [x] `GET/PUT /funding/round`, `GET /funding/overview`, investors CRUD, `POST .../stage`, `GET/POST .../events`
  - [x] Seven fixed stages, Passed reason required, stage history, `stage_entered_at`, reorder
  - [x] Header bar: soft (Term Sheet) vs committed, uncapped %, suggested target hint (18 months of burn, NGN only)
  - [x] One currency per round (NGN/USD), locked once amounts exist
  - [x] `POST .../record-funding`: founder-confirmed Finance `Funding` inflow, once only; offer on commit, never automatic (L3)
  - [x] `funding.round.committed_changed` notification (F + TM minus actor); `funding` Scale module gate behind `PLAN_ENFORCEMENT`
  - [x] Roles F + TM (D-FUND-5), a test per role; unit + API + migration tests; live e2e journey; live-captured FE guide
  - [ ] **Deferred 2026-11-13:** Investor directory (D-FUND-1 b): "Find investors"
- [x] **Slice B: data room** (`feature/funding-data-room`, migration `0095_funding_data_room`, chained on 0093; SOP `docs/sop/2026-11-05-funding-data-room.md`, FE guide `docs/fe-integration-guide-funding-data-room.md`) — security-critical, PR open 2026-11-05
  - [x] `data_room_folders`, `data_room_items` (reference a Documents file or rich Document), `data_room_shares` (token hash only), `data_room_challenges` (keyed-hash codes), `data_room_views` (access log)
  - [x] Founder routes: `GET /data-room`, `POST /data-room/setup`, folder + item CRUD, shares CRUD + revoke, `GET /data-room/access-log`; F + TM only (D-FUND-5)
  - [x] Public viewer `/funding/dr/{token}`: meta, `otp`, `verify` (email + 6-digit code, no accounts, D-FUND-3), `tree`, `items/{id}/open`, `items/{id}/content`, `heartbeat`
  - [x] Serve-time authorisation on every item request (revoked, expired, removed item or folder, narrowed scope, trashed or non-clean Documents file); uniform 404 for dead links
  - [x] Brute-force limits: per share (5 codes/hour, 5 tries/code, 10 failures lock 15 min) and per IP (slowapi); no email enumeration
  - [x] PDF watermark with viewer email + time at serve time, fail closed (D-FUND-8); 2-minute signed content tickets; downloads off by default
  - [x] `funding.dataroom.viewed` event and notification (one per share per day, F + TM); heartbeat durations
  - [x] 71 API tests + migration tests; live e2e journey; live-captured FE guide
  - [ ] Pitch-deck pinned item and `readiness` share scope (needs Investor Readiness; spec section 9) · investor accounts B2 (not needed under D-FUND-3 a)
- [x] **Slice C: cap table** (`feature/funding-cap-table`, migration `0099_funding_cap_table`, chained on 0100; SOP `docs/sop/2026-11-06-funding-cap-table.md`, FE guide `docs/fe-integration-guide-funding-cap-table.md`) — money path, founder only, PR open 2026-11-06
  - [x] `cap_holders`, `cap_entries` (stock, options, SAFEs, notes with shape CHECKs), `cap_scenarios`, `cap_audit`
  - [x] Founder only (D-FUND-5): team members and every other role 403 on every route; Scale module gate
  - [x] Ledger: fully-diluted toggle, vesting, accrued note interest, basis points by largest remainder
  - [x] Deterministic round engine: post/pre-money SAFE caps, discounts, MFN, notes, pool top-up in the pre-money, up to 5 rounds; explicit rounding; 34 hand-derived worked examples
  - [x] Scenarios (snapshots), audit trail with before/after, workspace row lock on every write, round currency locked once amounts exist
  - [x] 147 API tests, live e2e journey, live-captured FE guide
  - [ ] Data room snapshot of the cap table (needs a decision: Documents is open to team members) · "apply this round" to the ledger · SAFE row from a Committed investor (L3 second half)
- [x] **Slice D: term sheets** (`feature/funding-term-sheets`, migration `0102_funding_term_sheets`, chained on 0103; SOP `docs/sop/2026-11-07-funding-term-sheets.md`, FE guide `docs/fe-integration-guide-funding-term-sheets.md`) — founder only, PR open 2026-11-07
  - [x] `term_sheets` (typed or extracted; proposals are not the sheet until confirmed), `term_sheet_audit`
  - [x] Founder only (D-FUND-5): every other role 403; Scale module gate
  - [x] Deterministic rules table (D-FUND-6): 7 rules, strict thresholds, unstated terms never flag, fixed wording is never a verdict
  - [x] PDF extraction job (proposes values + source quotes), confirm step, dedupe by file hash, dead-job reconcile, daily AI allowance
  - [x] Optional AI wording job that cannot move a number; fixed text always present
  - [x] Comparison of 2 to 6 confirmed sheets (best and worst per term, derived ownership), audit trail, `funding.term_sheet.added` (founders minus actor)
  - [x] Round currency also locked by term sheet amounts; slice C lows folded in (carry the previous round's currency; duplicated solver line)
  - [x] Unit + API tests, live e2e journey (canned model), live-captured FE guide
  - [ ] "Ask a Legal Advisor to review" is a FE link to Documents e-review · a real model's extraction accuracy not yet exercised
- [x] **Slice E: grants** (`feature/funding-grants`, migration `0107_funding_grants` chained on 0104_marketplace_fulfilment (re-chained 2026-11-13); SOP `docs/sop/2026-11-13-funding-grants.md`, FE guide `docs/fe-integration-guide-funding-grants.md`) — F + TM, PR open 2026-11-13, module stays hidden
      Opus review fixes 2026-11-13: weekly match + notification behind `FUNDING_GRANT_MATCHING_ENABLED` (default off), no workspace lock across the model call, draft write re-checks under row lock, failed-extraction cap only on extract
  - [x] Catalogue loader from the approved CSV (15 rows, `verified_on` and `source_url` kept), idempotent sync, run in the deploy migrate step
  - [x] Plain country/sector/stage prefilter, model scores the best ten with a one line reason, plain fallback when the model fails or the allowance is spent
  - [x] Weekly match job per ISO week + on-demand refresh (deduplicated), `funding.grant.matched` notification
  - [x] Dismiss / not relevant / restore persist across runs
  - [x] Start application (starter questions), tracker with statuses, expired and stale flags, grants added by hand
  - [x] Draft with AI per question (overwrite guard, never clobbers typed text, dead-job reconcile)
  - [x] Four #235 lows folded in (failed-extraction cap, quote unescape, no-round currency skip, reconcile audit row)
  - [x] 32 API tests + catalogue + migration tests, live e2e journey (canned model), live-captured FE guide
  - [ ] A real model's scoring and drafting quality not yet exercised · automatic re-verification of catalogue rows
- [ ] **Deferred 2026-11-13:** Slice F: Copilot meeting-prep, analytics, readiness banner, calendar link
- [ ] **Deferred 2026-11-13:** investor directory ("Find investors", D-FUND-1 b) and B2 investor accounts
- [ ] FE pass (six pages real; Samuel's brief FE #246) and lead re-walk of every control: not done; module stays hidden
- [ ] _Deferred:_ Finance ledger 32-bit amount cap (a ₦90M raise cannot be one entry) · Health Score signals from Funding · investor updates (Module 22.3) · exit/waterfall modelling


## 🟡 Module 16 — Marketplace (design accepted 2026-11-05; slices A-D MERGED: A #220, B #224, C #234 `e59e1d6f`, D #239; **paused after D**; E and F deferred 2026-11-13)

Design: `cofoundaz/docs/superpowers/specs/2026-11-05-marketplace-design.md`; D-MP-1..9 all accepted. Order: A → B → C → D → E; F after D. **Production card charging stays off until counsel and Paystack confirm in writing (D-MP-3, D-MP-9).** The sidebar entry stays hidden until the whole page ships.

- [x] **Slice A: providers and vetting** (`feature/marketplace-providers`, migration `0092_marketplace_providers` on `0091`, SOP `docs/sop/2026-11-05-marketplace-providers.md`, FE guide `docs/fe-integration-guide-marketplace-providers.md`; PR open, not merged)
  - [x] `marketplace_providers`, `marketplace_files`, `marketplace_provider_portfolio`
  - [x] `require_provider` guard (DB-read, 403 `NOT_A_PROVIDER` / `PROVIDER_REJECTED` / `PROVIDER_NOT_APPROVED`)
  - [x] Staff invite (single-use hashed token, 14 days, resend, revoke) and open applications behind `MARKETPLACE_OPEN_APPLICATIONS`
  - [x] Provider profile, portfolio, submit; credential upload (magic-byte sniff, private storage, 15 MB), audited staff reads, files erased on reject
  - [x] Admin vetting queue: per-category checklist (D-MP-6), approve / reject / request changes / suspend / unsuspend with reason + step-up, deterministic pre-screen, provider emails, audit rows
  - [x] Unit + API tests, migration round trip, live e2e journey, live-captured FE guide
- [x] **Slice B: listings and directory** (`feature/marketplace-listings`, migration `0094_marketplace_listings` on `0095`, SOP `docs/sop/2026-11-05-marketplace-listings.md`, FE guide `docs/fe-integration-guide-marketplace-listings.md`; PR open, not merged)
  - [x] `marketplace_listings` (+ pending revision, D-MP-L8), `marketplace_availability_rules` / `_exceptions`, provider `min_notice_h` / `buffer_min`
  - [x] Slot generator with timezone/DST/exception worked examples (21 tests)
  - [x] Expert `/provider/listings` and `/provider/availability`; deterministic listing pre-screen; kobo money with earnings preview
  - [x] Admin listing queue with diff: approve / reject / request changes (reason), unlist / relist (reason + step-up); self-act guard
  - [x] Founder `/marketplace/providers|listings|slots` for founder + team member: approved + active only, allow-list payloads, filters, sort, paging
  - [x] `content_reports` item types `listing` / `provider` / `review`; remove unlists a listing
  - [x] Unit + API tests, migration round trip, live e2e journey, live-captured FE guide
- [x] **Slice C: booking and checkout** (`feature/marketplace-booking`, migration `0101_marketplace_booking` on `0102_funding_term_sheets` (re-chained after #235 merged), SOP `docs/sop/2026-11-06-marketplace-booking.md`, FE guide `docs/fe-integration-guide-marketplace-booking.md`; PR open, not merged; **production charging stays off** until counsel and Paystack confirm in writing, D-MP-3/9)
  - [x] `marketplace_bookings` (snapshots), `marketplace_orders` (CHECK-enforced split and refund bounds), append-only `marketplace_ledger_entries` (trigger), `marketplace_webhook_events`, `marketplace_consents`
  - [x] Booking with idempotency key, 15-minute slot hold, double-booking protection (expert row lock + slot check + unique index), ToS consent, own-booking guard, saved card
  - [x] Paystack `mp_` references; signed webhook dispatcher that re-verifies every payment with Paystack; idempotent apply; late-payment revive or auto-refund
  - [x] Expert accept / decline (48 h), timers (hold, unanswered, refund retry), refunds keyed by Paystack id with lost-answer reconcile, `refund.failed` / `refund.processed`
  - [x] JSON receipts (not a tax invoice), orders list, `MARKETPLACE_PAYMENTS_ENABLED` switch
  - [x] Two Opus reviews of the money path, all findings fixed; unit + API + migration + live e2e; live-captured FE guide
  - [x] Slice B lows: getattr-in-assert hoisted, stale `review` flag dropped
  - [x] Final Opus review (1 high, 2 medium, 4 low) fixed 2026-11-06: payment mismatch flagged + staff attention queue, retryable webhook (409 / non-2xx), verify-before-expire, signed refund settle, saved-card status handling, second live-charging gate, replay re-check after locks, audit `startup_id`, honest refund email copy; awaiting Lead 24's check of the fix diff and the 0099 re-chain
  - [x] Round three (Opus fix-check, 2026-11-07): N3 verify failures after a charge → `PAYMENT_UNCONFIRMED`; N1 mismatch closes the checkout (`payment_review`); N2/N4/N6 bounded, per-hold, failure-isolated `expire_unpaid`; L5 consent `ON CONFLICT`; N5 webhook dedupe on both refund ids; SOP contradiction fixed. N2's real Paystack status code is unconfirmed
- [x] **Slice D: fulfilment and messaging** (`feature/marketplace-fulfilment`, migration `0104_marketplace_fulfilment` on `0107_funding_grants`, SOP `docs/sop/2026-11-07-marketplace-fulfilment.md`, FE guide `docs/fe-integration-guide-marketplace-fulfilment.md`; PR open, not merged; no money moves in this slice)
  - [x] `marketplace_deliveries`, `marketplace_threads`, `marketplace_messages`, `marketplace_booking_documents` (+ file `thread_id`, booking `overdue_notified_at`, order `attention_resolved_at/by`, timer indexes)
  - [x] Deliver, complete, accept, request changes (revision rounds from the listing snapshot, `REVISION_LIMIT_REACHED`); accept publishes `marketplace.delivery.accepted` for slice E
  - [x] Timers: unmarked session delivered, delivery auto-released (7 days / 48 hours), overdue package notice; `SKIP LOCKED`, per-booking commit
  - [x] Conversations before and on a booking, unread counts, read marking, rate limits and a daily cap; files (brief / message / delivery) with an access matrix and one shared "was paid" predicate
  - [x] "Attach from Documents" as an expiring, revocable booking link (not `document_grants`, see SOP), revoked on every ending
  - [x] Calendar meeting + `.ics` for accepted consultations, cancelled when a booking closes
  - [x] Founder in-app notifications (new `marketplace` preferences row) and expert emails; no message text in either
  - [x] The three #234 lows: `unverified_close` auto-clears and a staff resolve action (step-up for money flags, audited with IP), log wording, late-mismatch email replay test
  - [x] Opus review findings (paid-only threads and expert reads, read paths that wrote, auto-release arithmetic, step-up, `auto_released` replay, no text in notifications, rate limits, indexes) fixed in `8e6d59b5`
  - [x] Unit + API + migration tests; live e2e with captures (clock moved by SQL for the timer steps, labelled in the guide); live-captured FE guide
  - [ ] _Open question (Adebayo):_ keep the founder's in-app "overdue package" notice?
- [x] **Fix 2026-12-14** (`fix/marketplace-timers-job`): the worker's `marketplace.timers` job failed on every run since #234 (handler committed inside the runner SAVEPOINT); now registered `manages_transactions=True`, quiet no-op when nothing is due, runner-path tests. SOP `docs/sop/2026-12-14-marketplace-timers-job.md`
- [x] **Audit 2026-12-15** (`fix/worker-job-savepoint-audit`): every registered worker job checked for the runner-SAVEPOINT bug (#269); none further affected; guard tests in `tests/worker/test_job_transactions.py`. SOP `docs/sop/2026-12-15-worker-job-savepoint-audit.md`
- [ ] **Deferred 2026-11-13:** Slice E: settlement and disputes (payout accounts, Transfers, refunds with amount, disputes, chargeback offset, reconciliation) — Opus review per task; needs counsel + Paystack
- [ ] **Deferred 2026-11-13:** Slice F: reviews, matches, tools and purchases
- [ ] FE passes FE-1..FE-4 (founder directory/bookings, reviews/purchases/tools, provider portal, Admin queues + Super Admin console), lead every-control re-walk, unhide the sidebar entry last
- [ ] _Deferred (slice A):_ licence-expiry and yearly re-vet reminder job · counsel's expert terms (replace `draft-2026-11`) · re-apply path for a rejected expert · swap the Documents no-op scanner for a real one before public credential uploads



## ✅ Module 22 — Analytics & Reports, wave 1 (design accepted 2026-11-12; slices A #238 (0105), B #246 (0108), C #249 (0109) MERGED; FE wave 1 #268, shown in the sidebar #271, lead re-walk 420/420 on 2026-11-18; D-G deferred 2026-11-13)

Design: `cofoundaz/docs/superpowers/specs/2026-11-12-analytics-reports-design.md` (FE PR #248); gaps and D-ANA-1..9 (all accepted 2026-11-12, lead defaults L1-L12):
`cofoundaz/docs/checklist/analytics-reports-prd-gaps.md`. Waves: 1 = A, B, C; 2 = D, E; 3 = F; G closes; then FE passes and an every-control re-walk.

- [x] **Slice A: catalog + Overview + custom metrics** (`feature/analytics-slice-a`, migration `0105_analytics_custom_metrics`, chained on 0101; SOP `docs/sop/2026-11-12-analytics-slice-a.md`, FE guide `docs/fe-integration-guide-analytics.md`)
  - [x] Metric catalog in code (19 platform metrics), per-metric hub authorisation (founder/team all, accountant finance only, others 403)
  - [x] Resolvers over Finance, Sales, Marketing, Validation, Health, Mission, Roadmap, Funding; periods, comparison, series; 5-minute cache (no_data never cached)
  - [x] `GET /analytics/overview|by-hub|metrics-catalog`, `POST /analytics/metrics/resolve`, custom metrics CRUD (D-ANA-2 b)
  - [x] Nightly point-metric snapshot into `kpi_snapshots`; rule-based Working/Watch notes
  - [x] 30 API tests, migration round trip, live e2e journey, live-captured FE guide; Opus D-ANA-4 review 2026-11-12: no critical/high/medium, lows fixed (custom-key oracle, date bounds, rate limit, no_data cache, TM captures)
  - [ ] Plan gate exercised with `PLAN_ENFORCEMENT` on · nightly snapshot seen live · workspace timezone
- [x] **Slice B: reports + runs + shares** (`feature/analytics-slice-b`, migration `0108_analytics_reports`, chained on 0107; PR open 2026-11-13, not merged; SOP `docs/sop/2026-11-13-analytics-slice-b.md`, FE guide `docs/fe-integration-guide-analytics-reports.md`)
  - [x] `analytics_reports` (blocks, optimistic-lock `version`, soft delete), `analytics_report_shares`, `analytics_report_runs` (frozen snapshots)
  - [x] 3 template chips; CRUD, duplicate, stateless preview, run job (`analytics.report.run`), runs list/read, founder-only shares
  - [x] Per-metric authorisation on preview, run, share and every read (locked blocks redacted at read time, fail closed); tenancy 404s; 409 on stale save
  - [x] Events/notifications `analytics.report.generated`, `analytics.report.shared`
  - [x] 15 API tests + migration round trip + live e2e journey + live-captured FE guide
  - [ ] Restore of a soft-deleted report · Preferences row for the two notification kinds · Analytics grant for team members (no grant system yet)
- [x] **Slice C: exports** (`feature/analytics-exports`, migration `0109_analytics_exports`, chained on 0108; PR open 2026-11-13, not merged; SOP `docs/sop/2026-11-13-analytics-slice-c.md`, FE guide `docs/fe-integration-guide-analytics-exports.md`)
  - [x] `analytics_exports` (30-day expiry, `hubs` in the file, private `file_key`, download count)
  - [x] Report export PDF / XLSX from a frozen run (new run, or `run_id` of a finished run for the accountant); data tables XLSX / CSV over catalog metrics
  - [x] `analytics.export.render` job (runs the pending run once under a row lock, renders under the requester's role, fails closed); renderer with formula guard and PDF escaping
  - [x] `GET /exports`, `GET /exports/{id}`, authorised + audited `GET /exports/{id}/download` (410 expired, 409 pending/failed, 403 on a role change, 404 not yours)
  - [x] Daily `scheduled.analytics.purge` (files at 30 days, runs at 90 days); event + notification `analytics.export.created` to the requester
  - [x] 12 API tests + renderer tests + migration round trip + live e2e journey + live-captured FE guide
  - [ ] Opus security review (lead) · Cloudinary download checked on staging · notification `module` mapping + Preferences row
- [ ] **Deferred 2026-11-13:** D schedules
- [ ] **Deferred 2026-11-13:** E investor updates (+ `investors.email`)
- [ ] **Deferred 2026-11-13:** F board decks
- [ ] **Deferred 2026-11-13:** G benchmarks, AI wording, plan gate, glue, unhide
- [x] Wave 1 FE pass, every-control re-walk on merged develop (FE #268, #271; 420/420, 6 roles, 1440 + 375; 2026-11-18)


---

## ✅ Module 03 — AI Co-Founder MVP (chat, agents, actions) — *merged 2026-11-06*

Design decisions D-AI-1..6 accepted 2026-11-05 (MVP slice, polling + Cancel, aggregate suggestions, archive + Delete forever, memory deferred, unbuilt tabs hidden). Gap list `cofoundaz/docs/checklist/ai-cofounder-prd-gaps.md`.

- [x] Slice 1: conversation management, archive, search, bulk archive, "Delete forever" — #226 (`c6ed4d37`, migration 0097); SOP `docs/sop/2026-11-05-ai-cofounder-conversations.md`
- [x] Slice 2: orchestrator + Strategist, Finance Advisor, Legal Assistant, Mentor; disclaimers, sources, Cancel — #228 (`c431cda4`, 0098); SOP `docs/sop/2026-11-05-ai-cofounder-orchestrator.md`
- [x] Slice 3: confirm-first actions with Undo, feedback, regenerate, aggregated Suggested actions, `GET /ai/agents` — #233 (`5dcda40d`, 0100); SOP `docs/sop/2026-11-06-ai-cofounder-slice3.md`
- [x] Live-verified with the stub / scripted model; FE walked 2026-11-12 (FE repo `ai-cofounder-rewalk.md`)
- [ ] Real-model run (router accuracy, action proposals, token cost): not verified; waits for the OpenAI top-up
- [ ] **Deferred 2026-11-13:** memory ("What I remember"), attachments, slash commands
- [ ] **Clarify-first chat (2026-12-02, user feedback):** agents stay on the founder's thread, play back and ask 1-2 questions when the idea is vague, give a next step only once it is clear; prompts `@v2`; profile context now carries the one-liner (up to 1000 chars) and onboarding notes (up to 1500) — branch `fix/ai-chat-clarify-first`, SOP `docs/sop/2026-12-02-ai-chat-clarify-first.md`. Unit-tested; real model checked at prompt level (plays back, asks, stays on thread); **full path on staging NOT verified**; PR open, not merged

---

## ⏸ Deferred by Adebayo, 2026-11-13 (not open, not done; revisit only on his word)

Source: FE `docs/HANDOFF-master.md` §0a and `docs/checklist/buildout-status.md`. These are decisions to pause, not gaps. Detail sits on the module sections above.

- [ ] **Deferred** Analytics D (schedules), E (investor updates), F (board decks), G (benchmarks, AI wording, plan gate, unhide)
- [ ] **Deferred** Funding F (Copilot prep, analytics, readiness banner, calendar link), fund directory, B2 investor accounts
- [ ] **Deferred** Marketplace E (settlement and disputes) and F (reviews, matches, tools); Marketplace is paused after D
- [ ] **Deferred** Sales extras: complaint auto-pause, send windows, Health sales signal, CSV `source` column
- [ ] **Deferred** AI Co-Founder extras: memory, attachments, slash commands
- [ ] **Deferred** Platform: per-workspace timezones, malware scanner for uploads, Outlook calendar sync, push notifications
- [ ] **Deferred** Tech-debt sweep: ~858 CodeQL assert sites, slowapi Redis storage, Trivy CVEs
- [ ] **Hidden by decision (2026-11-12):** Marketplace, Investor Readiness, Funding and Analytics investor updates stay out of the sidebar even when complete; unhide only on Adebayo's word (Analytics wave 1 is shown since 2026-11-18)

---

## ⬜ Backlog (identified, not started; not on Adebayo's deferral list)

- [ ] **Production API launch and the develop → main release**: planned, not started; on hold, date is Adebayo's (plan in FE `docs/HANDOFF-master.md`, lead-23 block)
- [ ] Legal slice 3: Contract Templates (13.2) + AI Contract Review (13.3) — after slice 2
- [ ] Admin + Super Admin FE fixes (Samuel; four PRs reverted in FE #267, fix list in FE repo) and every-control re-walk
- [ ] Real-model re-runs after the OpenAI top-up: AI Co-Founder chat, Investor Readiness deck review, mock Q&A, narrative check
- [ ] Hide staff-owned ghost workspaces from `GET /admin/workspaces` (if Adebayo wants it; SOP `2026-11-18-staff-report-author-and-onboarding.md`)
- [ ] `finance/invoice_pdf.py` is still Latin-1: non-Latin client names print "?" (SOP `2026-11-18-pdf-unicode-fonts.md`)
- [ ] Enable Dependency graph and `ENABLE_CODE_SCANNING=true` (Adebayo; CI SOP)
- [ ] Confirm proxy IP handling on staging (`FORWARDED_ALLOW_IPS`, nginx `X-Forwarded-For`) for the per-IP lockout

---

## Recently merged, cross-cutting (2026-11-12 to 2026-11-18)

- [x] Member e-mails only for founder + team member: `/team/members` #240; suggestions and calendar attendees #241 (SOP `2026-11-12-member-email-leaks.md`)
- [x] Auth/privacy follow-ups #247 (`4f96a2a2`, 2026-11-13): refresh grace window, Google consent record, dashboard + health-marker role gates, "Teammate joined" marker
- [x] Staging live E2E collection fixes #244, #245 (2026-11-13)
- [x] Staff fixes SO1 / SO4 #251 (2026-11-18); PDF fonts bundled for the naira sign #252 (2026-11-18)
- [x] Dependency CVEs: mako #225, dnspython 2.9.0 #197 and 2.9.2 #250 (CVE-2026-128089, 2026-11-18)
- [x] Funding grants catalogue draft for review #237 (docs; not seeded until approved, then loaded by #242)
