# Production API release report: `main` → `develop` head

> **Type:** pre-release audit · **Prepared:** 2026-12-02 · **Base:** `origin/main` `892a9325`
> · **Release candidate:** `origin/develop` `46da1b7d` (alembic head `0109_analytics_exports`)
>
> Companion to the runbook [`PROD_API_LAUNCH.md`](./PROD_API_LAUNCH.md). This file is the
> *what changes*; the runbook is the *how*. Nothing here was deployed, merged or run against
> production. Every production fact below was read from GitHub (workflow runs, environment
> and secret **names**) or from git; no secret value and no `.env*.enc` content was read.

---

## 0. Read this first: three findings that change the plan

| # | Finding | Evidence | Consequence |
|---|---|---|---|
| **F1** | **Production is not at migration 0027. It most likely runs the 2026-09-03 image at `0010_dashboard`.** The September release (#89, merge commit `892a9325`) **never deployed**: `CD (production)` failed at *Resolve the staging-verified artifact* because no image exists for a merge-commit SHA. The last successful production deploy is commit `482df957` (2026-09-03), whose newest migration file is `0010_dashboard`. | `gh run list --workflow cd-production.yml`: 2026-09-21 `892a9325` **failure**, 2026-09-03 `482df957` **success**. `git ls-tree 482df957 alembic/versions/` ends at `0010_dashboard.py`. | The release runs **97 migrations (0010 → 0109)**, not 81, unless someone migrated prod by hand. Step 1 of the runbook asks the server (`alembic current`) before anything else. |
| **F2** | **`develop → main` cannot be a fast-forward today, and a merge commit will not deploy.** `main` holds one commit `develop` lacks: the #89 merge commit `892a9325`. Its tree is **identical** to its develop-side parent `75d4cc7c` (`git diff` is empty), so it carries no content, only history. `CD (production)` deploys only an image built for the exact SHA on `main`, and only a fast-forward keeps that SHA. | `git rev-list origin/develop..origin/main` = 1. `docs/deployment/BRANCHING.md` §4; the error text in `.github/workflows/cd-production.yml`. | "Merge commit like earlier releases" is the **exact pattern that failed in September**. The runbook replaces it with: (1) a small PR that merges `main` into `develop` (no content change), (2) wait for `CD (staging)` to build and verify that new develop head, (3) fast-forward `main` to it. See runbook §3. |
| **F3** | **The `production` GitHub environment has no required-reviewer gate.** Its only protection rule is a branch policy. `cd-production.yml` comments assume "the `production` environment applies its own required-reviewer approval". `main` has **no branch protection** at all. | `gh api …/environments`: `production rules=branch_policy`. `gh api …/branches/main/protection` → 404 *Branch not protected*. | A push to `main` deploys to production at once, with no approval click. Recommended before launch: add Adebayo as a required reviewer on the `production` environment and turn on *Require linear history* for `main` (runbook §0). |

---

## 1. Release diff `main..develop`

| Item | Value |
|---|---|
| Commits on `develop` not on `main` | **521** (`git rev-list --count origin/main..origin/develop`) |
| Commits on `main` not on `develop` | **1** (`892a9325`, the #89 merge commit, empty tree diff) |
| Last successful production deploy | `482df957`, 2026-09-03 (see F1) |
| Release candidate | `46da1b7d` "fix(test): billing renewal test no longer depends on today's date (#255)", `CD (staging)` green 2026-11-27 including *Mint the staging-verified proof* |
| Alembic heads on `develop` | exactly one: `0109_analytics_exports` |
| `.env.production.enc` | changed 5 times on `develop` since `main` (`7c25f3ac` APP_BASE_URL, `7e9416fc`, `798945e1` API_PUBLIC_URL, `79628bd1`, `deb53bfa` #232). Content not read. |

**API #232 confirmed:** "chore(env): allow www.cofoundaz.com in production CORS", MERGED
2026-11-06 into `develop` as `deb53bfa`. It reaches production only with this release.

### 1.1 Migration chain

The chain is linear (one head). Filenames are **not** in chain order after 0093. Run order
from production's likely revision:

```
0010 → 0011 → 0012 → 0013 → 0014 → 0015 → 0016 → 0017 → 0018 → 0020 → 0021 → 0022 → 0023
     → 0024 → 0025 → 0026 → 0027                                (16 steps; only if prod is at 0010, F1)
0027 → 0028 … 0058 → 0060 → 0061 … 0093 → 0095 → 0094 → 0097 → 0098 → 0096 → 0100 → 0099
     → 0103 → 0102 → 0101 → 0105 → 0106 → 0104 → 0107 → 0108 → 0109   (81 steps)
```

`0019` and `0059` do not exist (numbers skipped, not missing files). Total from `0010`: **97**;
from `0027`: **81**.

### 1.2 Migrations that touch existing data (the only ones that can hurt)

Every other migration in the range only creates new tables, indexes or nullable columns.
Production data volume is small (no real users have used the production API since September;
www and stage both call the staging API), so none of these is slow in practice. They are
listed because they **change or delete rows**, which matters for rollback.

| Migration | What it does to existing data | Risk | Reversible by `downgrade`? |
|---|---|---|---|
| `0055_mission_roadmap_backfill` | `UPDATE roadmap_tasks SET status='done'` for tasks matching a completed mission task; recomputes `roadmap_milestones.progress` | **data backfill**, small | No (the old status is not kept). Use the backup. |
| `0069_academy_content` | `DELETE FROM learning_recommendations` (regenerated from new course catalogue); backfills `certificates.holder_name`/`verify_code` then sets them `NOT NULL`; drops unique `uq_learning_reco_startup` | **destructive** (recommendations are derived data, regenerated) | Schema only; deleted rows do not come back. |
| `0072_documents_scan_status` | adds `scan_status NOT NULL DEFAULT 'pending'`, then `UPDATE document_files SET scan_status='clean'` for existing files; `url` becomes nullable; recreates FK on `signature_requests` | backfill, small | Mostly; use the backup. |
| `0048_briefing_structured` | adds a `NOT NULL DEFAULT '[]'::jsonb` column to `daily_briefings` | none: prod runs `postgres:17-alpine`, where a constant default is metadata-only | Yes |
| `0083_platform_staff` | installs trigger `audit_log_append_only`: **UPDATE/DELETE on `audit_log` now raise** | behaviour change; affects any later data copy or cleanup (see §4) | Yes (downgrade drops the trigger) |
| `0096_auth_onboarding_gaps` | adds nullable `users.terms_accepted_at`, `terms_version` | none; existing users have NULL | Yes |

No migration in the range drops a table or column that holds user data in its `upgrade()`.

**Rollback consequence.** `alembic downgrade` across 81–97 revisions is not a realistic
rollback: several steps do not restore data, and the downgrade path has never been run end to
end. **The rollback for this release is: restore the pre-release `pg_dump` + redeploy the
previous image** (runbook §6). Note also that `deploy-stack`'s built-in auto-rollback only
swaps the **image** back; by then the schema is already at the new head and the old image's
code (at 0010) will run against it. Treat an auto-rollback as "stop the bleeding", then
restore the DB.

### 1.3 Modules that are hidden in the product but still ship

Hidden on Adebayo's call (2026-11-12/13). The FE hides the pages; the **API routes and tables
ship and are reachable** by anyone with a valid token who calls them directly. Their safety
switches, and the production value they must have:

| Module | Tables (migrations) | Prod safety switch(es) | Must be in prod |
|---|---|---|---|
| **Marketplace** | `marketplace_*` (0092, 0094, 0101, 0104) | `MARKETPLACE_PAYMENTS_ENABLED` (refuses every new booking when false); `MARKETPLACE_LIVE_CHARGING_CONFIRMED` (second gate: in `ENVIRONMENT=production` **or** with an `sk_live_` key, booking is refused unless this is also true, `app/services/marketplace/bookings.py:270`); `MARKETPLACE_OPEN_APPLICATIONS` (provider self-apply) | all three **unset/false** (defaults). D-MP-3/9: charging stays off until counsel + Paystack confirm in writing. |
| **Funding** (rounds, data room, cap table, term sheets, grants) | 0090, 0095, 0099, 0102, 0107 | `FUNDING_GRANT_MATCHING_ENABLED` (weekly grant match spends AI budget and notifies founders with links to the hidden page) | **unset/false** (default). Note the `migrate` service also runs `python -m app.services.funding.grants_catalogue` (seeds the catalogue table; no notifications). |
| **Investor Readiness** | `readiness_*`, deck reviews, mock Q&A, narrative (0089, 0091, 0093, 0103) | no switch; reachable only by direct API call | n/a (hidden in FE) |
| **Analytics investor updates** | inside 0105/0108/0109 | no switch | n/a (hidden in FE) |

Other money/plan switches:

| Switch | Effect | Prod value |
|---|---|---|
| `PLAN_ENFORCEMENT` | plan gating built dark; nothing is blocked until true (D-SET-3, D-SAL-11) | **unset/false** for launch (D-SAL-11: outreach left on until Billing ships) |
| `sk_live_` refusal | Billing refuses an `sk_live_` key **outside** `ENVIRONMENT=production` (`app/services/billing/paystack.py:63`). In production a live key is allowed. | Production is the only place a live Billing key works. Decide test vs live for `PAYSTACK_SECRET_KEY` (§2). |
| `PAYMENT_PROVIDER_STUB`, `CALENDAR_PROVIDER_STUB`, `GOOGLE_SIGNIN_STUB` | in-process fakes; the code ignores the payment and calendar stubs when `ENVIRONMENT=production`, the Google sign-in stub only when `ENVIRONMENT` is `development` or `test` | **unset/false** |
| `MONO_ALLOW_LIVE` | Mono stays sandbox unless true | **unset/false** (Mono sandbox decision) |

---

## 2. Environment checklist (names only)

Production env is the decrypted `.env.production.enc`, shipped by `deploy-stack` as `.env`.
To see which names production has without printing values, Adebayo runs (locally, key in
`.env.key`): `./scripts/env.sh decrypt staging && ./scripts/env.sh decrypt production &&
make env-diff` — it prints only names and `<set>`/`(not set)`; then delete the plaintext files.
Edit → `./scripts/env.sh encrypt production` → PR (see `ENV_ENCRYPTION.md`).

**Both example files are stale:** 63 names in `app/core/config.py` are missing from
`.env.example`, and 73 from `.env.production.example` (including `JOURNAL_ENCRYPTION_KEY`,
`FINANCE_CONNECTIONS_ENCRYPTION_KEY`, `GOOGLE_CLIENT_ID/SECRET`, `PAYSTACK_*`, `MONO_*`,
`SALES_OUTREACH_*`, `API_PUBLIC_URL`). Fixing them is a follow-up (it is a non-docs change and
runs full CI).

### 2.1 Required to boot (no default; the app will not start)

| Name | Notes |
|---|---|
| `SECRET_KEY` | JWT signing. Must differ from staging. |
| `FIRST_SUPERUSER_EMAIL`, `FIRST_SUPERUSER_PASSWORD` | Settings fields without defaults. |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | compose builds `DATABASE_URL` from these. |
| `ENVIRONMENT` | default `development`; **must be `production`** (turns on the production guards above). |

### 2.2 Set for launch (optional to boot, but a feature breaks without it)

| Name | Default | Breaks without it |
|---|---|---|
| `MFA_ENCRYPTION_KEY` | none | MFA enrol/verify endpoints **500** (memory: MFA key required). Fernet, 32-byte urlsafe base64. New for prod. |
| `JOURNAL_ENCRYPTION_KEY` | none | Journal writes fail (`JournalNotConfigured`). Fernet. |
| `FINANCE_CONNECTIONS_ENCRYPTION_KEY` | none | Finance Paystack/Flutterwave connect, webhooks, sync; **also** Google Calendar token storage. Fernet. |
| `BACKEND_CORS_ORIGINS` | localhost only | Browser calls from www blocked. #232 added `https://www.cofoundaz.com`. Do **not** add stage (stage stays on staging API). |
| `APP_BASE_URL` | `""` (falls back to `SERVER_HOST`) | Email deep links, Billing return URL, paylinks, data-room share links, certificate verify links, Google sign-in return. Should be `https://www.cofoundaz.com` (7c25f3ac/#232 say it was set). |
| `API_PUBLIC_URL` | `""` (falls back to `SERVER_HOST:SERVER_PORT`) | Google sign-in + Calendar OAuth `redirect_uri`, per-connection payment webhook URLs, Mono webhook URL. Should be `https://api.cofoundaz.com`. |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | none | Google sign-in and Google Calendar sync. |
| `PAYSTACK_SECRET_KEY` (or `PAYSTACK_TEST_SECRET_KEY`) | none | Billing (subscriptions, trial card, add-ons) returns "not configured". Decide **test or live** for prod; live is allowed only in production. |
| `LLM_API_KEY` (+ `LLM_PROVIDER`, `LLM_MODEL`, `LLM_BASE_URL`) | provider `openai`, key `""` | Every AI feature (mission, briefing, chat, canvas/plan fill, assessment narrative). `LLM_DAILY_TOKEN_BUDGET` default 100000. |
| `EMAIL_BACKEND` | `console` | **Must be `smtp` or `resend`** or no email leaves (verification, reset, invites). With `resend`: `RESEND_API_KEY`. With `smtp`: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_TLS`. Both: `EMAILS_FROM_EMAIL`, `EMAILS_FROM_NAME`. |
| `MONO_SECRET_KEY`, `MONO_PUBLIC_KEY`, `MONO_WEBHOOK_SECRET` | none | Finance bank link (sandbox). Mono webhooks fail closed without the secret. |
| `SALES_OUTREACH_PROVIDER` + `SALES_OUTREACH_SMTP_*`, `SALES_OUTREACH_FROM_EMAIL`, `SALES_OUTREACH_IMAP_*`, **`SALES_OUTREACH_UNSUBSCRIBE_KEY`** | provider `""` | Sales sequences save but never send. **If `SALES_OUTREACH_PROVIDER` is set in production, `SALES_OUTREACH_UNSUBSCRIBE_KEY` is required or the app refuses to boot** (`config.py` model validator). |
| `STORAGE_BACKEND` | `local` | `local` writes to the `app_storage` volume (must be in the backup, runbook §1). `cloudinary` needs `CLOUDINARY_CLOUD_NAME/_API_KEY/_API_SECRET`. |
| `REFRESH_COOKIE_SECURE`, `REFRESH_COOKIE_SAMESITE` | `true`, `lax` | Keep defaults: www and api share the site `cofoundaz.com`. |
| `LOG_FILE_PATH` | `logs/app.log` | Already forced to `""` by `docker-compose.prod.yml` for api, worker and migrate; nothing to set. |

### 2.3 Must stay unset / false in production

`MARKETPLACE_PAYMENTS_ENABLED`, `MARKETPLACE_LIVE_CHARGING_CONFIRMED`,
`MARKETPLACE_OPEN_APPLICATIONS`, `FUNDING_GRANT_MATCHING_ENABLED`, `PLAN_ENFORCEMENT`,
`MONO_ALLOW_LIVE`, `PAYMENT_PROVIDER_STUB`, `CALENDAR_PROVIDER_STUB`, `GOOGLE_SIGNIN_STUB`,
`TEST_DATABASE_URL`. `SIGNUP_REQUIRE_TERMS` stays `true` (the FE must send `accepted_terms`). **Check before the FE switch:** do one
email sign-up on www against the prod API (runbook §7); a 422 there means the deployed FE
does not send it yet.

### 2.4 Compose/stack names (read by `docker-compose.prod.yml`, not by Settings)

`COMPOSE_PROJECT_NAME` (`cofoundaz-api-prod`), `API_PORT` (`8000`), `API_IMAGE` (pinned by CD),
`POSTGRES_*` tuning (`POSTGRES_MAX_CONNECTIONS`, `_SHARED_BUFFERS`, `_EFFECTIVE_CACHE_SIZE`,
`_WORK_MEM`, `_MAINTENANCE_WORK_MEM`), `REDIS_MAXMEMORY`, `WEB_CONCURRENCY`,
`FORWARDED_ALLOW_IPS`, `GIT_SHA`/`APP_VERSION`. `DATABASE_URL` and `REDIS_URL` are set by
compose itself.

### 2.5 Tunables with safe defaults (set only to change behaviour)

Auth limits (`ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_*`, `LOGIN_*`, `AUTH_*_PER_*`, `MFA_*`),
`TERMS_VERSION`, worker/scheduler (`WORKER_*`, `SCHEDULER_*`, `MISSION_GEN_HOUR`,
`HEALTH_NIGHTLY_HOUR`, `KPI_SNAPSHOT_HOUR`, `QUARTERLY_REASSESS_DAYS`), `SSE_*`,
`CALENDAR_SYNC_INTERVAL_MINUTES`, `FINANCE_SYNC_*`, `BILLING_TRIAL_DAYS` (14),
`BILLING_GRACE_DAYS` (7), `LLM_TIMEOUT`, `LLM_MAX_TOKENS`, `LLM_CHAT_MAX_TOKENS`,
`AI_REPLY_STALE_SECONDS`, `RATE_LIMIT_PER_MINUTE`, `ACADEMY_LINKEDIN_ORG_ID` (default
`146743971`), `SALES_OUTREACH_HOURLY_LIMIT`.

### 2.6 GitHub-side names (confirmed present, values not read)

Repo secrets: `ENV_ENCRYPTION_KEY`, `VPS_HOST`, `VPS_PORT`, `VPS_SSH_KEY`, `VPS_USERNAME`.
Env `production`: secret `DEPLOY_PATH`, variable `APP_URL=https://api.cofoundaz.com`.
Env `staging`: secret `DEPLOY_PATH`, variable `APP_URL=https://staging-api.cofoundaz.com`.

---

## 3. Provider callbacks (production values)

Built from `API_PUBLIC_URL` = `https://api.cofoundaz.com` and `API_V1_STR` = `/api/v1`
(`app/services/auth/google_oidc.py:59`, `app/services/calendar/google.py:60`,
`app/services/finance/payments/connections.py:92`, routes in `app/api/v1/api.py`).

| Provider | Where to set it | Value to add |
|---|---|---|
| Google OAuth (sign-in) | Google Cloud Console → Credentials → OAuth client → Authorized redirect URIs | `https://api.cofoundaz.com/api/v1/auth/oauth/google/callback` |
| Google OAuth (Calendar sync) | same client | `https://api.cofoundaz.com/api/v1/calendar/sync/google/callback` |
| Google OAuth origins | Authorized JavaScript origins | `https://www.cofoundaz.com` (keep `https://stage.cofoundaz.com` for staging) |
| Paystack (Cofoundaz Billing, Adebayo's own account) | Paystack dashboard → Settings → API Keys & Webhooks (test or live, matching the key) | `https://api.cofoundaz.com/api/v1/webhooks/billing/paystack` |
| Paystack / Flutterwave (per-founder Finance) | each founder's own dashboard; the app shows the URL at connect time | `https://api.cofoundaz.com/api/v1/webhooks/payments/{provider}/{connection_public_id}`, nothing for Adebayo to set |
| Mono | Mono dashboard → app → webhook URL (one per app) | `https://api.cofoundaz.com/api/v1/webhooks/mono` |
| LinkedIn | no OAuth app: certificates use the public "add to profile" link with `ACADEMY_LINKEDIN_ORG_ID` | nothing to change |

Keep the staging URLs (`https://staging-api.cofoundaz.com/...`) registered too: stage keeps
using the staging API. If the same Google client serves both, both redirect URIs must be listed.

---

## 4. Data question for Adebayo (decision needed, not decided here)

Real early testers signed up on **www**, which calls the **staging** API, so their accounts,
workspaces and work live in the **staging DB**. Production has had no real traffic since
September. When www switches to the production API, those people are not there.

| Option | What happens | For | Against |
|---|---|---|---|
| **(a) Prod starts empty; testers re-register** | Switch www to prod; tell testers to sign up again. Staging keeps their old data for reference. | Simplest and safest; no cross-env data movement; staging test junk (e2e users, seeded orgs) never reaches prod; per-env encryption keys stay separate. | Testers lose their onboarding, assessment, canvas, journal, AI history, files; friction during an early feedback period; Google-sign-in users hit "already registered?" confusion only on staging, not prod. |
| **(b) Copy staging testers into prod** | After the release, export only the named testers' users + memberships + workspaces (+ their child rows and files) from staging and load them into prod. | Testers keep their work; seamless switch. | Real work, real risk: (1) **encrypted columns** (MFA secrets, journal entries, finance/calendar tokens) were encrypted with *staging* keys, so prod must reuse the staging keys for those or the rows are unreadable; reusing keys weakens env separation; (2) uploaded files live in the staging `app_storage` volume and must be copied too; (3) ~190 tables with FKs; selecting "only testers" means walking every startup-scoped table; (4) `audit_log` is append-only (0083 trigger) and staging holds e2e/test noise; (5) staging refresh tokens and sessions do not carry over, so testers sign in again anyway; (6) needs its own script, a drill on a scratch DB, and a verification pass. Realistically several days. |
| **(c) Keep www on staging for now** | Launch the prod API (release, migrate, health) but leave www's `NEXT_PUBLIC_API_BASE_URL` on staging until a chosen date. | Zero disruption to testers today; prod API gets exercised (health, callbacks, a smoke account) before real users. | Real users keep living in a DB that CI's live E2E writes to and that test deploys reset; staging encryption keys and test-mode providers serve real people; the problem is only postponed, and grows with each new tester. |

**Recommendation (for Adebayo to accept or change): (c) now, then (a) on an announced date.**
Release and verify the production API first while www stays on staging (it de-risks the
first-ever fast-forward promotion and the provider callbacks with no user impact). Then pick
a date, tell the testers, and switch www to prod with a clean DB. Choose (b) only if specific
testers' data is valuable enough to justify a migration script and a key-sharing decision;
if so, scope it to a named list of accounts.

Questions only Adebayo can answer:
1. How many real testers are on staging, and does any of them have work they would mind losing?
2. (a), (b), (c), or (c)→(a)? If (c)→(a), the switch date.
3. Billing in prod: Paystack **test** or **live** key at launch?
