# Production API launch runbook

> **Type:** one-time launch runbook · **Prepared:** 2026-12-02 · **Status:** NOT EXECUTED
>
> Read [`PROD_API_RELEASE_REPORT.md`](./PROD_API_RELEASE_REPORT.md) first: it holds the
> release diff, the env checklist, the provider callback list and the **tester-data decision**
> (decided 2026-12-03: testers re-register; prod starts empty). Reuses [`DEPLOYMENT_GUIDE.md`](./DEPLOYMENT_GUIDE.md) §9 (backups),
> [`BRANCHING.md`](./BRANCHING.md) §4 (promotion), [`ROLLBACK.md`](./ROLLBACK.md) and
> [`ENV_ENCRYPTION.md`](./ENV_ENCRYPTION.md).
>
> **Who runs what.** Every step on the server, every merge and every env change is
> Adebayo's, on his own word. Commands are copy-paste. Production stack: `DEPLOY_PATH=/opt/cofoundaz`,
> compose project `cofoundaz-api-prod`, port `8000`. Staging (`/opt/cofoundaz-staging`, `8001`)
> is on the same VPS: **never run `down -v`**, and always pass the prod compose file and
> `.env` explicitly.

Placeholders: `<RELEASE_SHA>` = the develop commit being promoted, `<PREV_IMAGE>` = the image
production runs today, `<TS>` = the dump timestamp.

---

## 0. Pre-flight (no production change)

| # | Check | How | Pass |
|---|---|---|---|
| 0.1 | Tester data | Report §4: **decided**, testers re-register, prod starts empty | Switch date chosen; tester notice drafted (§7.0) |
| 0.2 | Prod env names complete | `./scripts/env.sh decrypt staging && ./scripts/env.sh decrypt production && make env-diff` locally, then delete both plaintext files. Compare with report §2.1-2.3 | Every "set for launch" name `<set>`; every "must stay unset" name `(not set)` or `false` |
| 0.3 | Env PR merged | edit `.env.production` → `./scripts/env.sh encrypt production` → `chore/prod-env-launch` PR into `develop` | merged, `CD (staging)` green |
| 0.4 | Gate production | GitHub → Settings → Environments → `production` → *Required reviewers*: Adebayo. Settings → Branches → `main` → *Require linear history* | `gh api repos/innocent98/Cofoundaz-api/environments --jq '.environments[]\|.name+" "+([.protection_rules[].type]\|join(","))'` shows `required_reviewers` on production |
| 0.5 | Provider callbacks added (additive, safe before launch) | Report §3 | Google redirect URIs + origins, Paystack Billing webhook, Mono webhook saved |
| 0.6 | Disk space for dumps + images | on the VPS: `df -h /opt` | ≥ 5 GB free |

---

## 1. Read production's real state, then back up

**1.1 What is production running?** (Report F1: probably the 2026-09-03 image at `0010`.)

```bash
cd /opt/cofoundaz
docker compose -f docker-compose.prod.yml --env-file .env ps
grep '^API_IMAGE=' .env
docker compose -f docker-compose.prod.yml --env-file .env exec -T api alembic current
curl -fsS http://127.0.0.1:8000/api/v1/health/ready
```

Write down `API_IMAGE` (that is `<PREV_IMAGE>`) and the alembic revision. If the revision is
not `0010_dashboard` or `0027_daily_briefings`, stop and tell the lead.

**1.2 Back up the database and the uploads volume.** Same commands as
`DEPLOYMENT_GUIDE.md` §9, plus the `app_storage` volume (user uploads; `STORAGE_BACKEND=local`).
`set -a; . ./.env` loads the passwords into this shell only; do not echo them.

```bash
cd /opt/cofoundaz && mkdir -p backups && TS=$(date -u +%Y%m%dT%H%M%SZ) && echo "$TS"
```

```bash
set -a; . ./.env; set +a; docker compose -f docker-compose.prod.yml --env-file .env exec -T -e PGPASSWORD="${POSTGRES_PASSWORD}" db pg_dump -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" -Fc > "backups/prelaunch-${TS}.dump" && ls -lh "backups/prelaunch-${TS}.dump"
```

```bash
docker run --rm -v cofoundaz-api-prod_app_storage:/data:ro -v /opt/cofoundaz/backups:/backup alpine tar czf "/backup/prelaunch-storage-${TS}.tgz" -C /data . && ls -lh "backups/prelaunch-storage-${TS}.tgz"
```

Copy both files off the VPS (the VPS is a single point of failure):

```bash
scp -P <VPS_PORT> <VPS_USER>@<VPS_HOST>:/opt/cofoundaz/backups/prelaunch-<TS>.* ~/cofoundaz-backups/
```

**1.3 Restore drill on a scratch container** (proves the dump is usable; touches nothing live).

```bash
cd /opt/cofoundaz && docker run -d --name prelaunch-restore-drill -e POSTGRES_PASSWORD=drill-only-placeholder postgres:17-alpine && sleep 8
```

```bash
docker exec -i prelaunch-restore-drill sh -c 'createdb -U postgres drill && pg_restore -U postgres -d drill --no-owner --no-acl' < "backups/prelaunch-${TS}.dump"; echo "exit=$?"
```

```bash
docker exec prelaunch-restore-drill psql -U postgres -d drill -Atc "select version_num from alembic_version; select 'users', count(*) from users; select 'startups', count(*) from startups;"
```

Run the same three counts on production and compare:

```bash
set -a; . ./.env; set +a; docker compose -f docker-compose.prod.yml --env-file .env exec -T -e PGPASSWORD="${POSTGRES_PASSWORD}" db psql -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" -Atc "select version_num from alembic_version; select 'users', count(*) from users; select 'startups', count(*) from startups;"
```

Pass: `exit=0` (warnings about roles are fine with `--no-owner`), same revision, same counts.
Then remove the scratch container:

```bash
docker rm -f prelaunch-restore-drill
```

---

## 2. Freeze

- Tell the lead: no merges into API `develop` until §5 passes (each develop push redeploys
  staging and moves the release SHA).
- Production has no real users (report §4), so no maintenance page is needed for the API.

---

## 3. The release: make `main` fast-forwardable, then fast-forward

Report F2: `main` has the empty #89 merge commit that `develop` lacks, and **a merge commit
or squash into `main` will not deploy** (that is why September's release never went out).

**3.1 Sync PR (no content change).** From the API repo, in a fresh worktree:

```bash
git fetch origin && git worktree add wt/sync-main -b chore/sync-main-into-develop origin/develop
```

```bash
cd wt/sync-main && git merge --no-ff origin/main -m "chore: merge main into develop so main can fast-forward" && git diff origin/develop --stat
```

The diff must be **empty** (the merge adds history only). Push and open the PR into `develop`:

```bash
git push -u origin chore/sync-main-into-develop && gh pr create --base develop --title "chore: merge main into develop so main can fast-forward" --body "Brings the empty #89 merge commit into develop so develop -> main is a fast-forward (see docs/deployment/PROD_API_RELEASE_REPORT.md F2). No file changes."
```

Merge it with **"Create a merge commit"** (a squash would drop the parent and defeat the
point). CI on an empty diff is the docs path. After it merges:

```bash
git fetch origin && git merge-base --is-ancestor origin/main origin/develop && echo "FF OK"
```

**3.2 Wait for staging to prove the new head.** That merge is a push to `develop`, so
`CD (staging)` builds `sha-<short7>`, deploys staging, runs the live E2E and mints
`staging-verified-<sha>`. `<RELEASE_SHA>` = `git rev-parse origin/develop`.

```bash
gh run list --repo innocent98/Cofoundaz-api --workflow cd-staging.yml --branch develop -L 1 --json headSha,status,conclusion
```

Pass: `headSha` = `<RELEASE_SHA>`, `conclusion` = `success` (all four jobs, including
*Mint the staging-verified proof*).

**3.3 Promote (fast-forward only).** Two equivalent ways; pick one.

Locally (what `BRANCHING.md` §4 describes):

```bash
git fetch origin && git push origin <RELEASE_SHA>:refs/heads/main
```

A plain push of a descendant is a fast-forward; GitHub rejects it if it is not. Or open a PR
`develop → main` and merge it with **"Rebase and merge"** only (never "Create a merge commit"
or "Squash"); with *Require linear history* on, GitHub hides the unsafe buttons.

**What CD then does** (`.github/workflows/cd-production.yml`, never builds):
1. `resolve-artifact` looks up `sha-<short7>` and `staging-verified-<RELEASE_SHA>` in GHCR,
   refuses if either is missing or they name different digests.
2. `production-deploy` (waits for the reviewer approval if §0.4 was done) runs
   `.github/actions/deploy-stack`: records `<PREV_IMAGE>`, pulls by digest, pins `API_IMAGE`,
   **runs the `migrate` one-shot** (`alembic upgrade head`, then the Academy content and the
   grants catalogue seeds), starts api + worker, polls `/api/v1/health/ready`.
3. If readiness fails it swaps the **image** back to `<PREV_IMAGE>`. The schema stays at the
   new head (see §6).

---

## 4. Watch the migration

```bash
gh run watch --repo innocent98/Cofoundaz-api $(gh run list --repo innocent98/Cofoundaz-api --workflow cd-production.yml -L 1 --json databaseId -q '.[0].databaseId')
```

On the VPS, if the run is slow or fails at step 4/6:

```bash
cd /opt/cofoundaz && docker compose -f docker-compose.prod.yml --env-file .env logs --tail=120 migrate
```

Expect 81 (from 0027) or 97 (from 0010) `Running upgrade` lines, ending at
`0108_analytics_reports -> 0109_analytics_exports`. On a near-empty DB this takes well under
a minute. The data-touching steps are `0055`, `0069`, `0072` (report §1.2).

---

## 5. Verify production

```bash
cd /opt/cofoundaz && docker compose -f docker-compose.prod.yml --env-file .env exec -T api alembic current && docker compose -f docker-compose.prod.yml --env-file .env exec -T api alembic heads
```

Pass: both print `0109_analytics_exports (head)`.

```bash
curl -fsS https://api.cofoundaz.com/api/v1/health/ready
```

Pass: 200, `"status":"ready"` (DB + Redis checks), and `"revision"` equals `<RELEASE_SHA>`
(baked into the image from `GIT_SHA`).

```bash
curl -sI -X OPTIONS https://api.cofoundaz.com/api/v1/health -H "Origin: https://www.cofoundaz.com" -H "Access-Control-Request-Method: GET" | grep -i access-control-allow-origin
```

Pass: `access-control-allow-origin: https://www.cofoundaz.com` (proves #232 is live).

```bash
cd /opt/cofoundaz && docker compose -f docker-compose.prod.yml --env-file .env ps && docker compose -f docker-compose.prod.yml --env-file .env logs --since 10m worker | tail -30
```

Pass: `api`, `worker`, `db`, `redis` up/healthy; worker polling, no tracebacks.

### 5a. Create the first Super Admin

Production starts empty, and the console needs a Super Admin. Only do this after the checks above pass.

**Prerequisite:** the person has already signed up on the production FE, verified their email, and turned **TOTP on** (Settings, Security). The command refuses an account that is unverified, inactive or without TOTP ("That account has no authenticator app. Turn on 2FA first.").

```bash
cd /opt/cofoundaz && docker compose -f docker-compose.prod.yml --env-file .env exec -T api python -m app.scripts.create_super_admin <email>
```

Pass: it prints `<email> is now a Super Admin.` (and writes an audit row). Sign in on the FE: the console is available after the TOTP step-up.

**Then a second Super Admin.** The danger zone (destructive platform actions) needs two Super Admins. Once the first is signed in, promote the second from the console **Staff** tab (the second person must also be verified with TOTP on). There is no command for the second one on purpose.

Smoke (Adebayo, in a browser or `curl`, with a **throwaway** address he owns): sign up →
verification email arrives (proves `EMAIL_BACKEND` + `APP_BASE_URL`) → sign in → onboarding
loads. Delete or keep the smoke account as he prefers.

---

## 6. Rollback

| Situation | Action |
|---|---|
| CD failed **before** step 4/6 (resolve, pull) | Nothing changed. Fix and re-push. |
| CD auto-rolled back after migrating | The old image now runs on the **new** schema. Do the full rollback below. |
| Healthy but broken in use, minutes after launch, no real data yet | Full rollback below, or fix forward through `develop` (preferred if the fix is small). |

**Full rollback = previous image + pre-release DB.** `alembic downgrade` across 81-97
revisions is not a rollback here (report §1.2).

1. Redeploy the previous image. Images built before the proof mechanism carry no
   staging-verified tag, so tick the break-glass box (`ROLLBACK.md`):

```bash
gh workflow run cd-production.yml --repo innocent98/Cofoundaz-api -f image_tag=<PREV_IMAGE_TAG> -f bypass_staging_proof=true
```

   `<PREV_IMAGE_TAG>` is the `sha-xxxxxxx` tag of `<PREV_IMAGE>` (GHCR Packages page). If
   `<PREV_IMAGE>` was recorded as a digest only, look its tag up there first.

2. Restore the DB from the pre-release dump (`DEPLOYMENT_GUIDE.md` §9 "Restore"): take a
   safety dump, stop `api` and `worker`, `pg_restore --clean --if-exists`, start them:

```bash
cd /opt/cofoundaz && docker compose -f docker-compose.prod.yml --env-file .env stop api worker
```

```bash
set -a; . ./.env; set +a; docker compose -f docker-compose.prod.yml --env-file .env exec -T -e PGPASSWORD="${POSTGRES_PASSWORD}" db pg_restore -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" --clean --if-exists < "backups/prelaunch-<TS>.dump"
```

```bash
docker compose -f docker-compose.prod.yml --env-file .env up -d api worker && curl -fsS http://127.0.0.1:8000/api/v1/health/ready
```

   `--clean` drops and recreates only the objects that are in the dump, and restores the old
   `alembic_version` row. Tables the new migrations **created** are not in the dump, so they
   stay behind: harmless to the old code, but a later retry of the release would fail on
   "table already exists". So before retrying, restore into a freshly recreated database
   instead (`dropdb` + `createdb` inside the `db` container, then `pg_restore` without
   `--clean`), which gives the retry a clean copy.

3. Restore uploads only if files were written after launch:
   `docker run --rm -v cofoundaz-api-prod_app_storage:/data -v /opt/cofoundaz/backups:/backup alpine sh -c 'cd /data && tar xzf /backup/prelaunch-storage-<TS>.tgz'`.

4. If www had already been switched (§7), switch it back first (set the FE variable back to
   `https://staging-api.cofoundaz.com/api/v1` and re-run `CD (production)` in the FE repo).

---

## 7. Switch the FE (only after §5 passes)

### 7.0 Tell the testers first (Adebayo)

Send this before the switch (email or the testers' group), with the date filled in:

> On `<SWITCH DATE>` Cofoundaz moves to its production servers. After that, please **create a
> new account** at https://www.cofoundaz.com (email or Google). Your test account and
> everything in it stays available at https://stage.cofoundaz.com if you want to look
> something up. Sorry for the re-do, and thank you for testing.

Do not copy any data from staging. Production starts empty (report §4).

### 7.1 Point www at the production API

```bash
gh variable set NEXT_PUBLIC_API_BASE_URL --repo innocent98/cofoundaz --env production --body "https://api.cofoundaz.com/api/v1"
```

```bash
gh workflow run "CD (production)" --repo innocent98/cofoundaz --ref main
```

`NEXT_PUBLIC_*` is baked in at build time (`deploy-web.yml`), so the re-run is required; a
restart alone changes nothing. `stage.cofoundaz.com` keeps the `staging` environment's value
(staging API). Verify:

```bash
curl -fsS https://www.cofoundaz.com/ -o /dev/null -w "%{http_code}\n"
```

Then in a browser on www: DevTools → Network shows calls to `api.cofoundaz.com`; a **new**
sign-up (email and Google), sign-in, and a refresh after 15 minutes (refresh cookie) all
work. An old staging account must **not** sign in on www (expected: invalid credentials);
the same account still signs in on stage.

---

## 8. Provider callbacks

Add the production values from report §3 **before** §7 (they are additive and harmless
earlier). After the switch, test each once: Google sign-in on www, Google Calendar connect,
a Billing checkout with the configured Paystack mode, a Mono sandbox link. LinkedIn needs
nothing.

---

## 9. After launch

- Tag the release: `git tag -a api-prod-2026-12-<dd> <RELEASE_SHA> -m "first production release since 2026-09"` and push the tag (labels only; tags do not deploy).
- Set up the nightly backup cron (DEPLOYMENT_GUIDE §9 says it is not wired yet) and the
  off-host copy.
- Update `BRANCHING.md`'s *NOT VERIFIED* banner with what really happened on the first
  fast-forward promotion, and this runbook's status line.
- Reconcile `docs/checklist/PROJECT_CHECKLIST.md` (*Production API launch*).
