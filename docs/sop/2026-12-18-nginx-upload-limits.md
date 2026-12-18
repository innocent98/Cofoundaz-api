# nginx: per-route body limits for every file upload (API)

## What shipped
Each API route that accepts a file now has its own nginx `location` with a `client_max_body_size` just above the
app's own size cap, in **both** vhosts (`api.cofoundaz.com.conf`, `staging-api.cofoundaz.com.conf`). The global
`client_max_body_size 1m` stays. Branch `fix/nginx-upload-limits`, PR to `develop` (not merged). **Nothing is live
until Adebayo copies the files to the VPS and reloads nginx** (commands below). Production API is not launched yet,
so the production vhost takes effect at launch.

## Why
`deploy/nginx/conf.d/10-hardening.conf` sets a global `client_max_body_size 1m`, and only
`location = /api/v1/onboarding/logo` raised it (to `3m`). Every other upload over 1 MB was refused by nginx with
413 before it reached the app. Lead 32 confirmed this on live staging on 2026-12-18: an unauthenticated POST to
`https://staging-api.cofoundaz.com/api/v1/documents/files` returned 401 (the app) at 500 KB, and nginx's HTML 413 at
2 MB. So Documents (15 MB cap, D-DOC-3) and every other upload above 1 MB could not work. The finance-import
session (API #285, IMP-B, 5 MB spreadsheets) found it first.

## How
| Decision | Choice | Why |
|---|---|---|
| Global default | unchanged, `1m` | The API is JSON. Raising the global limit to the largest upload would give every endpoint a 16 MB DoS budget it has no use for |
| Per-route limit | app cap + about 1 MB (2 MB cap gets `3m`, 15 MB gets `16m`) | Multipart framing adds a little on top of the file. A file just over the app cap still reaches the app and gets its JSON 422 with a clear message, instead of nginx's 413. nginx only stops a huge POST; the app owns the product rule |
| Matching | `location =` for fixed paths; a one-segment regex (`[^/]+`) where the path carries an id | Tight: `/documents/files` does not raise `/documents/files/{id}/...`. `[^/]+` instead of a strict UUID pattern, so a malformed id still reaches the app's own 422 instead of falling to the 1 MB default |
| Timeout | `client_body_timeout 60s` per upload block (global is `15s`) | Same as the logo block: a large upload on a weak mobile link can pause longer than 15s between reads |
| Rate-limit zone | general zone, like the logo block. **Except avatar**, which keeps the auth zone | `/api/v1/auth/me/avatar` was served by `location ^~ /api/v1/auth/` (auth zone). An `=` match beats `^~`, so a copy of the logo block would have quietly moved it to the looser general zone. Kept on the auth zone so this change does not loosen rate limiting |
| Marketplace / provider files | one `16m` limit | The app's cap depends on the form field `purpose` (avatar 5 MB, brief/message 10 MB, other 15 MB). nginx cannot see the form field, so it uses the largest |
| Duplication | 10 explicit blocks per vhost, no shared snippet | Matches the existing per-vhost style (zones and upstream differ per host); every route is greppable. The local harness checks both hosts so a typo in one is caught |

## Route / cap / limit table
| Route (POST) | App cap (source) | nginx limit |
|---|---|---|
| `/api/v1/onboarding/logo` | 2 MB, `_MAX_BYTES` `app/api/v1/endpoints/onboarding/logo.py:17` | `3m` (existing) |
| `/api/v1/auth/me/avatar` | 2 MB, `_AVATAR_MAX` `app/api/v1/endpoints/auth/me.py:170` | `3m` (auth zone) |
| `/api/v1/workspace/logo` | 2 MB, `_LOGO_MAX` `app/api/v1/endpoints/workspace.py:32` | `3m` |
| `/api/v1/sales/leads/import/preview` | 2 MB, `MAX_BYTES` `app/services/sales/csv_import.py:25` | `3m` |
| `/api/v1/marketing/media` | 5 MB, `MAX_MEDIA_BYTES` `app/services/marketing/media.py:22` | `6m` |
| `/api/v1/legal/compliance-items/{item_id}/proof` | 10 MB, `MAX_PROOF_BYTES` `app/services/legal/compliance.py:38` | `11m` |
| `/api/v1/finance/expenses/{expense_id}/receipt` | 10 MB, `MAX_RECEIPT_BYTES` `app/services/finance/expenses.py:116` | `11m` |
| `/api/v1/legal/advisor-requests/{request_id}/reviewed-draft` | 15 MB, `MAX_DRAFT_BYTES` `app/services/legal/advisor_requests.py:500` | `16m` |
| `/api/v1/documents/files` | 15 MB, `_MAX_FILE_BYTES` `app/api/v1/endpoints/documents.py:150` (D-DOC-3) | `16m` |
| `/api/v1/provider/files` | 5/10/15 MB by `purpose`, `app/services/marketplace/files.py:72` | `16m` |
| `/api/v1/marketplace/files` | 5/10/15 MB by `purpose`, `app/services/marketplace/files.py:72` | `16m` |
| `/api/v1/finance/imports` | 5 MB, `MAX_FILE_BYTES` `app/services/finance/sheet_import/cells.py:11` | `6m` (added 2026-12-18 after #285 merged) |

Found by `grep -rn "UploadFile\|File(" app/api/v1/endpoints/` (11 hits, 11 routes above plus the logo). The two raw
`request.stream()` routes are the billing and payment webhooks, which cap themselves at 256 KB and stay under the
1 MB default.

## What's involved
| Area | Path |
|---|---|
| Production vhost | `deploy/nginx/sites-available/api.cofoundaz.com.conf` (upload blocks after the logo block) |
| Staging vhost | `deploy/nginx/sites-available/staging-api.cofoundaz.com.conf` (same place) |
| Global default comment | `deploy/nginx/conf.d/10-hardening.conf` (comment only; `1m` unchanged) |
| Local harness | `deploy/nginx/test/verify-local.sh` (new per-route table: just under passes, just over is 413, both hosts) |
| No app code, no migration, no env change | |

## Verification
`deploy/nginx/test/verify-local.sh` (real `nginx:1.27-alpine`, both vhosts byte-for-byte, self-signed certs at the
real paths, a stub backend on 18000/18001):
- `nginx -t`: **syntax is ok, test is successful.**
- **41 new assertions pass:** for each of the 10 routes, on both hosts, a body 300 KB under the limit reaches the
  backend (200 from the stub) and a body 300 KB over it is 413. Plus: a 1.5 MB body to a non-upload staging route
  (`/api/v1/documents/folders`) is still 413, so the global default still applies.
- Result 73 passed, 3 failed. The 3 failures (`production proxies to its backend`, `staging: /api/v1/redoc is
  served`, and the docs CSP check that depends on it) **also fail on unchanged `origin/develop`** (32 passed, 3
  failed) with the same stub. They come from the local harness environment, not from this change.
- Not verified: anything on the real VPS. That needs the steps below.

## What is actually live (2026-12-18, read from the server)

**The server does not run the repo's nginx files.** Lead 32 read the VPS (`vmi3513172`, `169.58.188.170`, where
`api`, `staging-api`, `stage` and `www` all resolve) over SSH on 2026-12-18:

| Repo assumption | What the server has |
|---|---|
| `sites-available/api.cofoundaz.com.conf` + `staging-api.cofoundaz.com.conf` | **one** Certbot-managed file, `/etc/nginx/sites-available/cofoundaz` (both API hosts plus `waiting.cofoundaz.com`), enabled by symlink |
| `conf.d/10-hardening.conf`, `snippets/cofoundaz/*` (JSON errors, rate zones, headers) | `conf.d/` is empty; none of the repo snippets are installed |
| `/opt/cofoundaz-staging` is a git checkout | it is not (`git fetch` fails), so the earlier "git show FETCH_HEAD" steps could never work |
| per-route `location` blocks | each API host is a single `location /` proxying to `127.0.0.1:8000` (prod) / `:8001` (staging) |
| no limit → 1 MB | true: no `client_max_body_size` anywhere, so nginx's default 1 MB applied to every upload |

So the per-route vhosts in this PR's repo files are **not** what was applied. What was applied is the smallest
change that fixes uploads on the real file: one line, `client_max_body_size 16m;` (the largest app cap, Documents
15 MB), after each `server_name api.cofoundaz.com;` / `server_name staging-api.cofoundaz.com;`. It lands in the two
HTTPS blocks and, harmlessly, the two port-80 redirect blocks (4 lines). It is in the Cofoundaz file only, not
`conf.d/`, because that would raise the limit for the other sites on this VPS too. Each route's own smaller cap is
still enforced by the app.

**Live result (2026-12-18, after Adebayo's reload):**

| Probe (unauthenticated) | Before | After |
|---|---|---|
| 2 MB of zeros → staging `/documents/files` and `/finance/imports` | 413 (nginx) | **400** `{"detail":"There was an error parsing the body"}`: the app (zeros are not valid multipart) |
| a small valid multipart → staging `/finance/imports` | 401 | 401 `{"error":{"code":"UNAUTHORIZED","message":"Not authenticated.","field_errors":[]}}` |
| 17 MB → staging `/finance/imports` | 413 | **413**, nginx's **HTML** page (`content-type: text/html`), not the repo's JSON envelope |
| 2 MB → prod `api.cofoundaz.com/...` | | 404: the prod API image predates these routes (prod API not launched), not nginx |

## Operate / roll back

What Adebayo ran on the VPS (2026-12-18). These touch only the Cofoundaz nginx file; no container restarts.

```bash
sudo cp /etc/nginx/sites-available/cofoundaz /etc/nginx/sites-available/cofoundaz.bak-20261218
```

```bash
sudo sed -i 's/^\(\s*\)server_name \(staging-\)\?api\.cofoundaz\.com;$/&\n\1client_max_body_size 16m;/' /etc/nginx/sites-available/cofoundaz
```

```bash
grep -c "client_max_body_size 16m" /etc/nginx/sites-available/cofoundaz
```

(expect `4`), then `sudo nginx -t` and, only if it passes, `sudo systemctl reload nginx` (never `restart`). Keep the
backup in `sites-available/`: nginx loads every file in `sites-enabled/`, so a `.bak` there would load as a live
site.

**Roll back:**

```bash
sudo cp /etc/nginx/sites-available/cofoundaz.bak-20261218 /etc/nginx/sites-available/cofoundaz && sudo nginx -t && sudo systemctl reload nginx
```

**Re-check from anywhere:** a 2 MB POST must reach the app (400 or 401), not nginx's 413:

```bash
head -c 2000000 /dev/zero > /tmp/2mb.bin && curl -s -o /dev/null -w '%{http_code}\n' -X POST -H 'Content-Type: multipart/form-data; boundary=x' --data-binary @/tmp/2mb.bin https://staging-api.cofoundaz.com/api/v1/documents/files
```

**The repo files** (`deploy/nginx/`, per-route limits, JSON errors, hardening) remain the intended target layout.
Moving the server onto them is a separate, larger change (snippets, rate zones, headers, cert paths) with its own
test plan; see Follow-ups.

## Follow-ups
- **Server vs repo drift (2026-12-18):** the VPS runs a Certbot-made single file, not `deploy/nginx/`. Either move
  the server onto the repo layout (planned, tested change) or make the repo describe the real file. Until then the
  edge 413 is HTML, rate limiting and security headers from the repo are not in force, and `verify-local.sh` tests a
  config the server does not run.
- `sites-enabled/` holds `procksolutions.com.ng.conf.bak-contact`, which nginx loads as a live site (not Cofoundaz's).
- Any new `UploadFile` route needs its own block. Nothing in CI checks this; a CI check comparing `UploadFile`
  routes to the vhost blocks would catch drift.
- Lead 32 saw nginx's **HTML** 413 on staging, but the repo's `snippets/json-errors.conf` turns 413 into the app's
  JSON envelope (the local harness confirms it). The staging host may be running an older copy of the snippets;
  worth a `diff` against `deploy/nginx/snippets/` when applying this.
- The 3 pre-existing `verify-local.sh` failures with a stub backend (above) are not investigated here.
