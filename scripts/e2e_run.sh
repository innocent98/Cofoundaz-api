#!/usr/bin/env bash
#
# Live end-to-end runner for the auth API.
#
# Boots a REAL uvicorn server against an isolated `cofoundaz_e2e` Postgres DB
# (migrated from zero) and live Redis, with EMAIL_BACKEND=file so the e2e suite
# can read one-time tokens back out of captured emails. Runs the sanity + smoke
# + journey layers, then tears the server down.
#
# Usage:  scripts/e2e_run.sh
# Requires: docker compose (db + redis), poetry, a populated .env (SECRET_KEY,
#           MFA_ENCRYPTION_KEY).
set -euo pipefail
cd "$(dirname "$0")/.."

# --- config (override via env) ---
PG_USER="${E2E_PG_USER:-user}"
PG_PASSWORD="${E2E_PG_PASSWORD:-password}"
PG_HOST="${E2E_PG_HOST:-localhost}"
PG_PORT="${E2E_PG_PORT:-5432}"
ADMIN_DB="${E2E_ADMIN_DB:-cofoundaz-api_db}"
E2E_DB="${E2E_DB:-cofoundaz_e2e}"
PORT="${E2E_PORT:-8010}"
MAIL_DIR="${E2E_MAIL_DIR:-./var/mail-e2e}"

export DATABASE_URL="postgresql://${PG_USER}:${PG_PASSWORD}@${PG_HOST}:${PG_PORT}/${E2E_DB}"
export EMAIL_BACKEND="file"
export EMAIL_FILE_DIR="${MAIL_DIR}"
# The FE origin for emailed deep links (share `/shared/{token}`, signing `/sign/{token}`,
# and auth verify/reset links). Distinct from the API origin (E2E_BASE_URL, :8010) so the
# captured emails prove the link opens an FE page, not an API route -- exactly how
# staging/prod are configured (APP_BASE_URL=https://app.cofoundaz.com). Exported to BOTH
# the uvicorn server and this pytest process so the e2e can assert the link against it.
export APP_BASE_URL="${E2E_APP_BASE_URL:-http://localhost:3000}"
# Deterministic, offline AI: both the server process and the pytest process (which
# runs the in-process worker drain for e2e/test_ai_assessment_narrative.py) use the
# stub LLM client -- no key, no network, no dependency on a real model being reachable.
export LLM_PROVIDER="stub"
export RATE_LIMIT_PER_MINUTE="100000"   # keep the limiter in the path but out of the way of journeys
export E2E_BASE_URL="http://127.0.0.1:${PORT}"
export E2E_MAIL_DIR="${MAIL_DIR}"

# The e2e server talks plain HTTP, so a Secure cookie would (correctly) never be
# sent back by the client — relax it here to exercise real cookie-transport, the
# same way a local dev server over http:// would be configured.
export REFRESH_COOKIE_SECURE="False"

# Auth-surface limits (Module 01 gap 4): every journey signs up and logs in from 127.0.0.1, so
# keep the per-route counters out of the way, like RATE_LIMIT_PER_MINUTE above. The journeys
# sign up in bulk without the Terms checkbox, so consent is not enforced on this server either
# (it is enforced, with the real defaults, by the unit tests and by e2e/test_auth_onboarding_gaps.py
# when run as described in docs/sop/auth-onboarding-gaps.md).
export AUTH_LOGIN_PER_IP_15MIN="100000" AUTH_SIGNUP_PER_IP_HOURLY="100000"
export AUTH_FORGOT_PER_IP_HOURLY="100000" AUTH_FORGOT_PER_EMAIL_HOURLY="100000"
export AUTH_RESEND_PER_IP_HOURLY="100000" AUTH_RESEND_PER_EMAIL_HOURLY="100000"
export AUTH_FORGOT_PER_EMAIL_IP_HOURLY="100000" AUTH_RESEND_PER_EMAIL_IP_HOURLY="100000"
export SIGNUP_REQUIRE_TERMS="false"
# A short grace window so the refresh journey can wait it out (the production default is 20 s). Both the
# server and the pytest process read it: the journey sleeps window + 1.5 s before replaying.
export REFRESH_GRACE_SECONDS="5"

# Self-contained MFA: generate an ephemeral Fernet key so the run never depends on
# a populated .env. (Note: a real deployment MUST set a persistent MFA_ENCRYPTION_KEY.)
export MFA_ENCRYPTION_KEY="${MFA_ENCRYPTION_KEY:-$(poetry run python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')}"

# Self-contained journal encryption: same pattern as MFA above, so Module 21's
# journal writes work in e2e. (A real deployment MUST set a persistent JOURNAL_ENCRYPTION_KEY.)
export JOURNAL_ENCRYPTION_KEY="${JOURNAL_ENCRYPTION_KEY:-$(poetry run python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')}"

# Finance payments (Paystack / Flutterwave): founder secrets are Fernet-encrypted at rest, so the
# run needs a key (an existing env value is respected). PAYMENT_PROVIDER_STUB serves canned
# provider HTTP inside the server, and is IGNORED when ENVIRONMENT=production (http.py); this
# script is local-only. The sync interval is 0 so the journey can sync twice back to back, and
# API_PUBLIC_URL makes the webhook_url the API returns point at this e2e server.
export FINANCE_CONNECTIONS_ENCRYPTION_KEY="${FINANCE_CONNECTIONS_ENCRYPTION_KEY:-$(poetry run python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')}"
export PAYMENT_PROVIDER_STUB="true"
export FINANCE_SYNC_MIN_INTERVAL_SECONDS="0"
export API_PUBLIC_URL="${E2E_BASE_URL}"
# Cofoundaz Billing (Paystack subscriptions): a throwaway test-mode key generated per run, exported to
# BOTH the server and the pytest process (the journey signs its webhook with it). It always wins over a
# developer's real key in .env, and the stubbed HTTP above answers api.paystack.co, so no run reaches Paystack.
export PAYSTACK_SECRET_KEY="sk_test_e2e_$(poetry run python -c 'import secrets; print(secrets.token_hex(12).replace("b", "c"))')"  # the Paystack stub rejects any key containing "bad"
export PAYSTACK_TEST_SECRET_KEY=""
# Marketplace checkout is off by default (D-MP-3, D-MP-9). The journey exercises it against the stubbed
# Paystack above, with the throwaway test key above signing its webhooks.
export MARKETPLACE_PAYMENTS_ENABLED="true"
# Draft contract templates no lawyer has read are off by default (D-LEG-20). The legal templates journey
# reads this too, so it asserts the same side of the gate as the server.
export LEGAL_DRAFT_TEMPLATES_VISIBLE="${LEGAL_DRAFT_TEMPLATES_VISIBLE:-true}"
# Mono bank link: fake sandbox-shaped values, set explicitly so a developer's real sandbox keys
# in .env are never used (process env beats the env file) and no run can reach Mono. The
# stubbed HTTP above answers api.withmono.com; the webhook secret is what the journey signs with.
export MONO_SECRET_KEY="test_sk_e2e_stub_key"
export MONO_PUBLIC_KEY="test_pk_e2e_stub_key"
export MONO_WEBHOOK_SECRET="e2e-mono-webhook-secret"
export MONO_ALLOW_LIVE="false"

# Calendar sync: the e2e server AND the in-process worker drain answer every Google call from the
# in-process fake (app/services/calendar/stub_transport.py). The client id/secret are placeholders;
# nothing here can reach Google, and a developer's real values in .env are overridden.
export CALENDAR_PROVIDER_STUB="true"
# Google SIGN-IN (OIDC): same idea, an in-process fake that signs real RS256 id_tokens
# (app/services/auth/google_stub.py). The consent screen itself is NOT exercised.
export GOOGLE_SIGNIN_STUB="true"
export GOOGLE_CLIENT_ID="e2e-google-client-id.apps.example"
export GOOGLE_CLIENT_SECRET="placeholder-not-a-real-secret"

# Sales outreach: the e2e server and test process must NEVER reach a real mailbox, even when a
# developer's .env holds the cPanel settings. Blank values win over .env (process env beats the
# env file in pydantic-settings). The journey points the in-process worker at an in-process fake
# SMTP server by itself.
for _v in SALES_OUTREACH_PROVIDER SALES_OUTREACH_SMTP_HOST SALES_OUTREACH_SMTP_USERNAME \
  SALES_OUTREACH_SMTP_PASSWORD SALES_OUTREACH_FROM_EMAIL SALES_OUTREACH_IMAP_HOST \
  SALES_OUTREACH_UNSUBSCRIBE_KEY; do
  export "${_v}="
done

SERVER_PID=""
SERVER_LOG="$(mktemp -t cfz-e2e-server.XXXXXX.log)"

cleanup() {
  if [[ -n "${SERVER_PID}" ]] && kill -0 "${SERVER_PID}" 2>/dev/null; then
    echo "==> stopping server (pid ${SERVER_PID})"
    kill "${SERVER_PID}" 2>/dev/null || true
    wait "${SERVER_PID}" 2>/dev/null || true
  fi
}
trap cleanup EXIT

echo "==> [sanity] docker db + redis up"
# `--wait` blocks until both services report HEALTHY via their compose
# healthchecks, rather than merely "started". This is the primary gate.
#
# Why this matters (found the hard way on a cold CI runner): the previous
# version polled `pg_isready` in a loop that `break`s on success but FELL
# THROUGH SILENTLY when it never succeeded - so a timeout looked identical to
# success. Worse, on a FIRST-EVER start Postgres runs initdb, which boots a
# temporary internal server; `pg_isready` can answer "accepting connections"
# against THAT, after which initdb stops it to start the real one. The wait
# passed and the very next psql hit nothing:
#
#   psql: error: connection to server on socket "...PGSQL.5432" failed:
#         No such file or directory
#
# It never reproduced locally because the dev volume already existed, so initdb
# never ran. Reproduced locally only after `docker compose down -v`.
if ! docker compose up -d --wait db redis; then
  echo "!! docker compose up --wait failed for db/redis" >&2
  docker compose ps
  docker compose logs --tail=50 db redis
  exit 1
fi

# Belt and braces: prove the REAL server answers a REAL query on the admin
# database - which is exactly what the next command needs. A healthcheck can pass
# against initdb's temporary server; `SELECT 1` on the target database cannot.
echo "==> [sanity] waiting for Postgres to accept queries on ${ADMIN_DB}"
db_ready=""
for _ in $(seq 1 30); do
  if docker compose exec -T db psql -U "${PG_USER}" -d "${ADMIN_DB}" -c "SELECT 1;" >/dev/null 2>&1; then
    db_ready="1"; break
  fi
  sleep 1
done
# FAIL LOUDLY on timeout. The whole point of the original bug was that this
# branch did not exist and the script carried on into a guaranteed failure with
# a confusing error thirty lines later.
if [[ -z "${db_ready}" ]]; then
  echo "!! Postgres never accepted a query on ${ADMIN_DB} after 30s" >&2
  docker compose ps
  docker compose logs --tail=50 db
  exit 1
fi

echo "==> [sanity] recreate ${E2E_DB} (clean state)"
docker compose exec -T db psql -U "${PG_USER}" -d "${ADMIN_DB}" \
  -c "DROP DATABASE IF EXISTS ${E2E_DB};" -c "CREATE DATABASE ${E2E_DB};" >/dev/null

echo "==> [sanity] alembic upgrade head on ${E2E_DB}"
poetry run alembic upgrade head >/dev/null

# The Academy catalog lives in content/academy/*.md and reaches the database through this loader
# (the deploy `migrate` step runs the same command); the learning journey reads it back over HTTP.
echo "==> [sanity] load Academy content into ${E2E_DB}"
poetry run python -m app.services.learning.content
poetry run python -m app.services.funding.grants_catalogue

echo "==> [sanity] app imports"
poetry run python -c "import app.main" >/dev/null

echo "==> [sanity] fresh mail dir ${MAIL_DIR}"
rm -rf "${MAIL_DIR}" && mkdir -p "${MAIL_DIR}"

echo "==> launching uvicorn on :${PORT}"
poetry run uvicorn app.main:app --host 127.0.0.1 --port "${PORT}" --no-access-log \
  >"${SERVER_LOG}" 2>&1 &
SERVER_PID=$!

echo "==> [sanity] waiting for /health"
ready=""
for _ in $(seq 1 40); do
  if curl -fsS "http://127.0.0.1:${PORT}/health" >/dev/null 2>&1; then ready="1"; break; fi
  if ! kill -0 "${SERVER_PID}" 2>/dev/null; then
    echo "!! server died during startup — log:"; tail -30 "${SERVER_LOG}"; exit 1
  fi
  sleep 0.5
done
if [[ -z "${ready}" ]]; then
  echo "!! server never became healthy — log:"; tail -30 "${SERVER_LOG}"; exit 1
fi
echo "==> server healthy"

# E2E_SELECT=all (default): every journey. E2E_SELECT=critical: only `-m critical` journeys, plus
# the files in E2E_AREA_FILES (space separated; the app areas a PR touches, from
# scripts/ci_e2e_select.py). Used by PR runs in CI; nightly and pushes to develop run `all`.
E2E_SELECT="${E2E_SELECT:-all}"
set +e
if [[ "${E2E_SELECT}" == "critical" ]]; then
  echo "==> running e2e suite (critical journeys)"
  poetry run pytest e2e/ -m critical -o addopts="" -v -p no:cacheprovider --durations=15
  CODE=$?
  if [[ -n "${E2E_AREA_FILES:-}" ]]; then
    echo "==> running e2e suite (touched areas: ${E2E_AREA_FILES})"
    # shellcheck disable=SC2086
    poetry run pytest ${E2E_AREA_FILES} -m "not critical" -o addopts="" -v -p no:cacheprovider
    AREA_CODE=$?
    # exit 5 = nothing left to collect (a file whose only journey is critical): not a failure
    [[ "${AREA_CODE}" == "5" ]] && AREA_CODE=0
    [[ "${CODE}" == "0" ]] && CODE="${AREA_CODE}"
  fi
else
  echo "==> running e2e suite (smoke + journeys)"
  poetry run pytest e2e/ -o addopts="" -v -p no:cacheprovider --durations=15
  CODE=$?
fi
set -e

echo "==> server log tail:"; tail -15 "${SERVER_LOG}" || true
exit "${CODE}"
