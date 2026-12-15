# Narrative Check: paying-customer claims

**What shipped:** the Investor Readiness Narrative Check now also challenges customer-count claims. A draft or deck saying "400 paying riders" is checked against the same paying-customer count the readiness score uses. Branch `fix/narrative-check-customer-claims` (PR open, not merged).

**Why:** the 2026-12-15 real-model check on stage found that a draft claiming "400 paying riders" was not challenged although the books showed 0 paying customers. Only money, runway, headcount, ask and growth were checked.

**How**

| Topic | Decision |
|---|---|
| Metric | New claim metric `paying_customers` ("paying customers"), unit `people`, currency null, valid range 0 to 1e9. The extraction prompt says: customers, clients, subscribers or riders who pay today; skip free users, signups, waitlists, downloads. `CLAIMS_SCHEMA` is unchanged (metric is a free string), so strict mode is unaffected. |
| Fact | `build_facts` adds `paying_customers` from `signals._paying_customers` (larger of won deals and distinct paid-invoice client emails), source `records`, says "your records show". Always present: 0 is a real answer. Imported lazily (signals imports narrative). |
| Verdict | Existing comparator: more than 25% off is high (NEEDS FIXING), 10 to 25% medium, within 10% consistent. Claim above zero against 0 is high. Message: "Your narrative says 400 paying customers; your records show 0. Fix the number or the story. Cofoundaz counts won deals and paid invoices." The extra sentence appears on mismatches only. |
| Rejected | Treating bare "users" or "riders" as paying: a free user count is not a contradiction, so the prompt only extracts paying counts. Customers paid outside Cofoundaz (cash, transfers never invoiced) will read as a mismatch; the added sentence tells the founder what is counted. |

**What's involved:** `app/services/readiness/narrative.py` (METRICS, `_value_ok`, prompt, `metric_unit`, `build_facts`, `compare`); tests in `tests/services/readiness/test_narrative.py`; FE guide section 14.7 and capture `e2e/_captures/readiness_narrative/latest_ready_paying_customers.json`. No migration, no endpoint or schema change; the FE renders `message` as is.

**Verification:** unit tests (claim kept and dropped, 400 vs 0 high with exact copy, match, no fact, fact from won deals / case-folded paid invoice clients, empty-workspace facts); `tests/platform/test_llm_strict_schemas.py` green; HTTP capture on a scratch database with a canned model reply (real comparator and facts). Not run against the real model.

**Operate / roll back:** revert the PR; stored checks keep working (an unknown metric is only a label). Old checks do not gain the new finding until re-checked.

**Follow-ups:** none open. The stage check with the real model (2026-12-15, after this deploy) extracted "400 paying riders" as `paying_customers` and returned NEEDS FIXING against both the records (0) and the deck (0).

## Update: runway copy said "months months" (fix/narrative-runway-copy)

**Why:** the same stage check showed "Your narrative says 14 months months of runway, but Cofoundaz has no figure to check it against yet." `fmt()` already writes "14 months", and #276 only dropped the repeated unit on the match/mismatch rows. The "could not verify" rows and the deck-vs-narrative rows still appended the full label ("months of runway").

**How:** `compare()` in `app/services/readiness/narrative.py` now works out the noun once per metric ("of runway" for `runway_months`, the label otherwise) and uses it for all three message kinds.

**Verification:** `test_runway_messages_never_say_months_twice` in `tests/services/readiness/test_narrative.py` covers the unverified and the deck-vs-narrative messages, and the whole file passes locally (60 tests, scratch DB).
