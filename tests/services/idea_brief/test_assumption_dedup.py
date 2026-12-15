"""Near-duplicate assumption matching (Opus L8 on #264)."""

import pytest

from app.services.idea_brief.areas import AREA_KEYS
from app.services.idea_brief.coach import BriefUpdate, merge_update
from app.services.idea_brief.dedup import has_near_duplicate, is_near_duplicate


@pytest.mark.parametrize(
    "a,b",
    [
        ("Customers will pay $20 a month", "Customers will pay $20/month."),
        ("Traders will pay 2,000 naira a month", "traders will pay 2,000 naira monthly"),
        ("Suppliers already use WhatsApp Business", "The suppliers already use WhatsApp Business."),
        ("Small shops buy stock weekly", "Small shop buys stock weekly"),
        ("  Founders   skip   planning ", "founders skip planning"),
    ],
)
def test_rewordings_match(a, b):
    assert is_near_duplicate(a, b) and is_near_duplicate(b, a)


@pytest.mark.parametrize(
    "a,b",
    [
        ("Customers will pay for this", "Customers will not pay for this"),
        ("Customers will pay $20 a month", "Customers will pay $200 a month"),
        ("Suppliers answer within an hour", "Traders answer within an hour"),
        ("Traders will pay monthly", "Traders will pay yearly"),
        ("Users pay", "Users pay for storage space upgrades often"),
        ("", "anything here"),
    ],
)
def test_different_assumptions_do_not_match(a, b):
    assert not is_near_duplicate(a, b)


def test_has_near_duplicate_checks_a_collection():
    assert has_near_duplicate("Customers will pay $20/month", {"customers will pay $20 a month"})
    assert not has_near_duplicate("Customers will pay $20/month", [])


def _merge(existing, new, recent=None):
    upd = BriefUpdate(assumptions=[{"statement": s, "risk": "medium"} for s in new])
    areas = {k: {"text": "", "source": "onboarding"} for k in AREA_KEYS}
    _a, out, _w, _s = merge_update(areas, existing, upd, {}, recent)
    return [a["statement"] for a in out]


def test_re_extraction_does_not_add_a_reworded_assumption():
    have = [{"statement": "Customers will pay $20 a month", "risk": "low"}]
    assert _merge(have, ["Customers will pay $20/month."]) == ["Customers will pay $20 a month"]


def test_a_reworded_copy_of_a_deleted_assumption_stays_deleted():
    out = _merge([], ["Customers will pay $20/month."], recent={"customers will pay $20 a month"})
    assert out == []


def test_duplicates_inside_one_extraction_collapse():
    out = _merge([], ["Shops buy stock weekly", "The shops buy stock weekly.", "Shops hate fees"])
    assert out == ["Shops buy stock weekly", "Shops hate fees"]
