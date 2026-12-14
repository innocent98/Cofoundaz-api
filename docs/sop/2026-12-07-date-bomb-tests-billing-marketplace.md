# SOP: three date-dependent tests fixed (billing e2e, marketplace slots e2e + unit)

**What shipped:** test-only fixes for three tests that failed depending on the date. Branch
`fix/develop-red-billing-e2e`. No app code changed. Earlier fixes of the same kind: #259 and #262.

## Why (root cause)

| Test | Symptom in CI | Root cause |
|---|---|---|
| `e2e/test_billing.py::test_billing_journey` (develop red since `1a3cd0eb`, run 47328724621) | `GET /billing/subscription` → `canceled`, expected `active` (line 145) | The faked Paystack `charge.success` had a **fixed** `paid_at` of `2026-10-27T12:00Z`. The server anchors the period on `paid_at` (`flows._activate`), so the period ended on 2026-11-27. `subs.apply_transitions` lapses an `active` plan with no renewal `BILLING_GRACE_DAYS` (7) after the period end. That is **2026-12-04 12:00 UTC**. The red run reached this test at 12:05 UTC. The previous green run (`c9283246`) ran at 09:22 the same morning. |
| `e2e/test_marketplace_listings.py::test_marketplace_listings_journey` (Legal PR #265, run 47536314514) | `len(slots) == 4` got 8 | `monday, tuesday = _next(0), _next(1)` picked each weekday separately, starting from today + 3. **On a Saturday** today + 3 is a Tuesday, so "tuesday" fell 6 days *before* "monday". The blocked day was not the Tuesday being queried, and its 4 slots came back as well. |
| `tests/api/test_marketplace_directory.py::test_slots_follow_the_schedule_exceptions_and_timezone` (same run) | 422 "`to` must not be before `from`" | The same pattern (`next_weekday(0), next_weekday(1)`): on a Saturday `to` (Tue) < `from` (Mon). |

**Not a regression from #263 (Idea Coach).** The merge only happened to land after the billing
deadline. `billable_tokens` and `llm_budget` play no part in it. **Not a product bug either.**
Anchoring the period on Paystack's `paid_at` is right for real webhooks, which arrive close to the
payment (Paystack retries for up to 72 h). The marketplace failures run only on Saturdays. #265's run
was on Sat 2026-12-05, and develop just had no Saturday push yet.

## How

- `e2e/test_billing.py`: new `_now_iso()` helper. Both `paid_at` values (the checkout charge, and the
  renewal, which had the same bomb set for 2027-01-03) are now "now" in Paystack's
  `...000Z` format.
- Both marketplace tests: Tuesday = Monday + 1 day, so they are always one consecutive pair.
- Rejected: freezing time with a library. The e2e runs against a real uvicorn process, so the
  server's clock can't be frozen from the test. A date that moves with the run is simpler and correct.

## What's involved

`e2e/test_billing.py`, `e2e/test_marketplace_listings.py`,
`tests/api/test_marketplace_directory.py`. The committed captures in `e2e/_captures/` were not
regenerated. CI regenerates them on each run. The FE billing guide's sample dates are illustrative.

## Verification (local, scratch Postgres + Redis on spare ports, never the dev DB)

- black / isort / ruff / mypy: the CI commands, clean.
- `tests/api/test_marketplace_directory.py`: 37 passed.
- Saturday proof: a pytest plugin pinned the test module's `date.today()` to Sat 2026-12-05. The
  **old** slot test failed with CI's exact 422. The **fixed** one passed.
- Live e2e (uvicorn with `scripts/e2e_run.sh`'s env): the **old** billing journey failed with CI's
  `'canceled' == 'active'` (today is past the bomb). The **fixed** billing journey and the marketplace
  listings journey both passed on a fresh DB.

## Operate / roll back

Nothing to deploy. Reverting brings back the red develop CI.

## Follow-ups

- Other fixed dates in e2e payloads could become the same kind of bomb whenever the server reads
  them as "now". A sweep with `grep -rnE '"20[0-9]{2}-' e2e/` is worth doing when the next one shows up.
