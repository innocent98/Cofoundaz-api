# SOP: Google sign-in and Calendar connect return to the FE that started them

**What shipped:** branch `fix/google-signin-return-origin` (PR to `develop`, number on the PR). No
migration, no new setting, no response-shape change.

## Why

Reported by Adebayo, 2026-12-03: on `stage.cofoundaz.com`, Google sign-in worked but the browser
landed on `www.cofoundaz.com`.

Root cause: both FEs (www = FE `main`, stage = FE `develop`) call the **same staging API**. After
Google redirects to the API callback, the API sent the browser to
`APP_BASE_URL + /auth/google/callback`, and `APP_BASE_URL` is www. The Google Calendar connect
callback had the same bug (`APP_BASE_URL + /calendar/sync`).

## How

| Step | Google sign-in | Calendar connect |
|---|---|---|
| Start (`POST …/oauth/google/start`, `POST /calendar/sync/google/connect`) | read the request's `Origin` header; keep it **only** if it exactly matches the allow-list | same |
| Where it is kept | the server-side Redis state record (`google_signin_state:{jti}`, key `fe`) | the `fe` claim of the SECRET_KEY-signed state JWT |
| Callback | `fe_base(record["fe"])` + fixed path `/auth/google/callback` | `fe_base(state["fe"])` + fixed path `/calendar/sync` |
| Fallback | `APP_BASE_URL` (else `SERVER_HOST`) when the origin is missing, unlisted, or the state is unusable | same, including a forged / expired state |

The allow-list (`app/core/fe_origin.py`) is `BACKEND_CORS_ORIGINS` + the origin of `APP_BASE_URL`.

Key decisions:
- **Reuse `BACKEND_CORS_ORIGINS`, no new setting.** A CORS origin with `allow_credentials` can
  already read authenticated API responses, so sending a browser back to it grants nothing new,
  and staging already lists stage (or stage could not call the API at all). Nothing to configure.
- **Origin only at start, never at callback.** The callback is a public GET that Google (or an
  attacker's link) hits; an `Origin`/`Referer` on it is ignored (tested).
- **Re-checked at callback.** An origin removed from config between start and callback is not
  honoured.
- **Exact match after normalisation** (`scheme://host[:port]`, lower-cased). Anything with a
  path, query, fragment, user-info, backslash, wildcard, `null`, a non-http scheme or > 255 chars
  is refused. A `*` in CORS config does not open the list.
- **Origin header, not a body field.** The browser sets `Origin` on the cross-origin `fetch`; page
  script cannot forge it, while a body field would be caller-controlled.
- **Loopback origins count only when `APP_BASE_URL` is itself loopback** (a developer's
  machine). That covers `localhost`, `*.localhost` and any loopback or unspecified IP in any
  spelling (`127.0.0.2`, `127.1`, `0.0.0.0`, long `::1`). So a localhost entry left in a deployed
  CORS list cannot become a redirect target. Keyed on `APP_BASE_URL`, not `ENVIRONMENT`, because
  `ENVIRONMENT` defaults to `development` and a deployed .env may not set it.
- Rejected: a dedicated `FE_ORIGINS` setting (one more thing to keep in sync per environment, same
  trust level); trusting `Referer` (can be stripped by policy, carries paths).

The proof cookie and `/exchange` are unchanged: the cookie lives on the API host
(`path=/api/v1/auth/oauth/google`), so it binds the ticket to the browser whichever FE receives the
redirect. `stage.cofoundaz.com` and the staging API share the registrable domain, so the
`SameSite=Lax` cookie is sent on the `/exchange` fetch.

## What's involved

| File | Change |
|---|---|
| `app/core/fe_origin.py` (new) | `trusted_origin`, `fe_base`, `allowed_origins`, `default_base` |
| `app/services/auth/google_signin.py` | `start(..., fe_origin=)` stores `fe`; `complete_callback` returns a 4-tuple `(ticket, error, next, fe_origin)` |
| `app/api/v1/endpoints/auth/google.py` | passes `Origin` at start; `_fe_url(..., fe_origin)` uses `fe_base` |
| `app/services/calendar/connections.py` | `sign_state(..., fe_origin)` adds the `fe` claim; `state_fe_origin(state)` reads it from the verified token |
| `app/api/v1/endpoints/calendar.py` | `sync_connect` passes `Origin`; `sync_callback` redirects via `fe_base` |

Google Cloud Console: **no change.** Google only ever sees the API callback
(`{API_PUBLIC_URL}/api/v1/auth/oauth/google/callback`, `…/calendar/sync/google/callback`), which is
the same whichever FE started the flow. The FE origin is never sent to Google.

## Review (Opus, 2026-12-03)

Nothing blocking: no allow-list bypass found (the returned value is always a member of the
configured set), no callback-time input steers the target, `/exchange` CSRF binding unchanged.

| Finding | Fix |
|---|---|
| should-fix: a `http://localhost:*` CORS entry on a deployed API would be a redirect target via a crafted Calendar consent link | loopback origins excluded unless `APP_BASE_URL` is loopback; tested |
| should-fix (2nd review): `ENVIRONMENT` defaults to `development`, so an unset deployed .env reopened localhost; and 127.0.0.2 / 127.1 / 0.0.0.0 / long ::1 / `localhost.` slipped past | keyed on `APP_BASE_URL` instead; `ipaddress` + `inet_aton` loopback check; all forms tested |
| nit: no endpoint test for a validly signed calendar `fe` that is no longer listed | added |
| nit: an `APP_BASE_URL` with a path is not itself in the list | left: it is still the fallback |

## Verification

- `tests/core/test_fe_origin.py`: listed origins (case, trailing slash), and 18 refused shapes
  (lookalike hosts, scheme/port mismatch, path, query, fragment, user-info, backslash, `null`,
  `*`, malformed port, overlong); wildcard CORS; re-check at callback; `SERVER_HOST` fallback.
- `tests/api/auth/test_google_signin.py`: allowed origin lands on stage and `/exchange` still works
  (proof cookie); error outcomes also return to stage; missing / unlisted / `null` / lookalike
  origin falls back to `APP_BASE_URL`; origin dropped mid-flow falls back; a state re-signed with
  another key gives `invalid_state` on the default FE; `Origin`/`Referer` on the callback ignored.
- `tests/api/test_calendar_sync.py`: allowed origin returns to stage; missing / unlisted / `null`
  falls back (no `fe` claim signed); a forged state naming another origin lands on the default FE.
- Local: black, isort, ruff, mypy (as CI), and the touched test files (164 passed) on a scratch DB.
- **Not exercised live:** the real Google consent screen on stage. First check after deploy: sign
  in with Google on `stage.cofoundaz.com` and confirm you stay on stage; same on www.

## Operate / roll back

- Nothing to configure, provided staging's `BACKEND_CORS_ORIGINS` lists both FEs (it must already,
  or stage could not call the API). When prod gets its own API, its CORS list decides where its
  callbacks may return.
- Roll back: revert the PR. Callbacks go back to always using `APP_BASE_URL`.

## Follow-ups (same class of bug, not fixed here)

| Where | Effect on stage |
|---|---|
| `app/services/billing/flows.py:39` `callback_url()` (Paystack checkout + add card) | after paying on stage, Paystack returns the user to www `/settings?tab=billing` |
| `app/services/marketplace/bookings.py:515` (card booking, hidden module) | returns to www `/marketplace/bookings/{id}` |
| Email deep links (`app/services/auth/emails.py`, digests, invites, …) | always www: one `APP_BASE_URL` per API. Expected; goes away when prod gets its own API |

Paystack return URLs are a money path and cache the URL in idempotent operation records, so they
get their own change. `finance/payments/paylinks.py` (invoice pay links for a founder's customers)
is not a session flow and is left on `APP_BASE_URL`.
