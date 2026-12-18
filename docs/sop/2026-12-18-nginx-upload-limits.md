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
| `/api/v1/finance/imports` | 5 MB (IMP-B, API #285) | **not added**: #285 was still open. Follow-up below |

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

## Operate / roll back
Adebayo runs these on the VPS after this PR merges into `develop`. They only touch nginx; no container restarts.
Paths follow `docs/deployment/NGINX_TLS.md` (staging checkout `/opt/cofoundaz-staging`).

```bash
cd /opt/cofoundaz-staging && git fetch origin develop
```

```bash
sudo cp /etc/nginx/sites-available/staging-api.cofoundaz.com.conf /etc/nginx/sites-available/staging-api.cofoundaz.com.conf.bak-20261218
```

```bash
sudo cp /etc/nginx/sites-available/api.cofoundaz.com.conf /etc/nginx/sites-available/api.cofoundaz.com.conf.bak-20261218
```

```bash
sudo cp /etc/nginx/conf.d/10-hardening.conf /etc/nginx/conf.d/10-hardening.conf.bak-20261218
```

```bash
git -C /opt/cofoundaz-staging show FETCH_HEAD:deploy/nginx/sites-available/staging-api.cofoundaz.com.conf | sudo tee /etc/nginx/sites-available/staging-api.cofoundaz.com.conf >/dev/null
```

```bash
git -C /opt/cofoundaz-staging show FETCH_HEAD:deploy/nginx/sites-available/api.cofoundaz.com.conf | sudo tee /etc/nginx/sites-available/api.cofoundaz.com.conf >/dev/null
```

```bash
git -C /opt/cofoundaz-staging show FETCH_HEAD:deploy/nginx/conf.d/10-hardening.conf | sudo tee /etc/nginx/conf.d/10-hardening.conf >/dev/null
```

```bash
sudo nginx -t
```

```bash
sudo systemctl reload nginx
```

Only reload if `nginx -t` says `syntax is ok` and `test is successful`. Use `reload`, never `restart`.
`git show FETCH_HEAD:...` reads the merged file without changing the checkout. The `10-hardening.conf` copy is a
comment-only change and can be skipped.

If `/opt/cofoundaz-staging` is not a git checkout (NGINX_TLS.md allows "a checkout of this repo on the VPS, or
scp'd"), copy the files up from a local `develop` checkout instead, then `sudo cp` each one from `/tmp/` to the paths
above, and carry on with `sudo nginx -t`:

```bash
scp deploy/nginx/sites-available/staging-api.cofoundaz.com.conf deploy/nginx/sites-available/api.cofoundaz.com.conf deploy/nginx/conf.d/10-hardening.conf <vps>:/tmp/
```

**Re-check from anywhere** (a 2 MB unauthenticated POST must now reach the app and get 401, not nginx's 413):

```bash
head -c 2000000 /dev/zero > /tmp/2mb.bin && curl -s -o /dev/null -w '%{http_code}\n' -X POST -H 'Content-Type: multipart/form-data; boundary=x' --data-binary @/tmp/2mb.bin https://staging-api.cofoundaz.com/api/v1/documents/files
```

Expected `401`. Before the change it printed `413`. A 17 MB body to the same route should still print `413`.

**Roll back:** copy the `.bak-20261218` files back over the three paths, `sudo nginx -t`, `sudo systemctl reload nginx`.

**Changing an app cap later:** edit that route's block in **both** vhosts and its line in the `UPLOAD_ROUTES` table in
`verify-local.sh`, then this SOP's table.

## Follow-ups
- **`/api/v1/finance/imports` (5 MB, `6m`)**: add it in both vhosts and the harness table once API #285 (IMP-B)
  merges. #285 documents the need.
- Any new `UploadFile` route needs its own block. Nothing in CI checks this; a CI check comparing `UploadFile`
  routes to the vhost blocks would catch drift.
- Lead 32 saw nginx's **HTML** 413 on staging, but the repo's `snippets/json-errors.conf` turns 413 into the app's
  JSON envelope (the local harness confirms it). The staging host may be running an older copy of the snippets;
  worth a `diff` against `deploy/nginx/snippets/` when applying this.
- The 3 pre-existing `verify-local.sh` failures with a stub backend (above) are not investigated here.
