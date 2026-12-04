"""The Idea Coach's `<brief>` block: allow-list, caps, never raises, always hidden; and the pure
merge rules (live write vs suggestion, never overwrite a person, assumptions only added)."""

import pytest

from app.schemas.ai_chat import AreaKey
from app.services.idea_brief.areas import AREA_KEYS
from app.services.idea_brief.coach import (
    MAX_COACH_AREA_CHARS,
    MAX_HINT_CHARS,
    AreaUpdate,
    BriefUpdate,
    extract_brief,
    merge_update,
)
from app.services.idea_brief.service import _blank


def _block(body: str) -> str:
    return f"So far: a problem. Who pays?\n<brief>{body}</brief>"


def test_focus_literal_matches_the_area_registry():
    assert tuple(AreaKey.__args__) == AREA_KEYS


def test_valid_block_is_parsed_and_hidden():
    text, upd = extract_brief(
        _block(
            '{"areas":{"customer":{"text":"Market traders who restock weekly",'
            '"level":"rough","missing":"How many?"}},'
            '"assumptions":[{"statement":"Traders pay monthly","risk":"high"}]}'
        )
    )
    assert text == "So far: a problem. Who pays?"
    assert upd.areas == {
        "customer": AreaUpdate("Market traders who restock weekly", "rough", "How many?")
    }
    assert upd.assumptions == [{"statement": "Traders pay monthly", "risk": "high"}]


def test_unknown_keys_bad_levels_and_junk_are_dropped():
    _text, upd = extract_brief(
        _block(
            '{"areas":{"pricing":{"text":"x","level":"clear"},'
            '"problem":{"text":"Real text","level":"perfect"},'
            '"customer":"not an object","solution":{"level":"clear","missing":"ignored"},'
            '"why_now":{"text":"   ","level":null}},'
            '"assumptions":[1,{"statement":"  "},{"statement":"Kept","risk":"extreme"}],'
            '"actions":[{"kind":"add_task"}]}'
        )
    )
    # unknown area dropped; bad level -> grade-less write; clear drops its hint; blank -> nothing
    assert upd.areas == {
        "problem": AreaUpdate("Real text", None, None),
        "solution": AreaUpdate(None, "clear", None),
    }
    assert upd.assumptions == [{"statement": "Kept", "risk": "medium"}]


def test_caps_are_enforced():
    long_text, long_hint = "w " * 1000, "h " * 500
    _t, upd = extract_brief(
        _block(
            '{"areas":{"problem":{"text":"'
            + long_text
            + '","level":"rough","missing":"'
            + long_hint
            + '"}},"assumptions":['
            + ",".join(f'{{"statement":"s{i} {"x" * 400}"}}' for i in range(12))
            + "]}"
        )
    )
    p = upd.areas["problem"]
    assert p.text is not None and len(p.text) <= MAX_COACH_AREA_CHARS
    assert p.hint is not None and len(p.hint) <= MAX_HINT_CHARS
    assert len(upd.assumptions) == 5 and all(len(a["statement"]) <= 200 for a in upd.assumptions)


@pytest.mark.parametrize(
    "raw",
    [
        "So far: x.\n<brief>{not json</brief>",
        "So far: x.\n<brief>[1, 2]</brief>",
        'So far: x.\n<brief>{"areas": {"problem": {"text": "cut off',  # never closed
        "So far: x.\n</brief> stray close",
        "So far: x.\n<BRIEF>null</BRIEF>",
    ],
)
def test_malformed_blocks_never_raise_and_are_always_hidden(raw):
    text, upd = extract_brief(raw)
    assert text.startswith("So far: x.") and "<" not in text and "brief>" not in text.lower()
    assert not upd


def test_last_block_wins_and_all_blocks_are_stripped():
    text, upd = extract_brief(
        'A <brief>{"areas":{"problem":{"text":"first"}}}</brief> B '
        '<brief>{"areas":{"problem":{"text":"second"}}}</brief>'
    )
    assert text == "A  B" and upd.areas["problem"].text == "second"


def test_non_string_input_does_not_raise():
    text, upd = extract_brief(None)  # type: ignore[arg-type]
    assert text == "" and not upd


# ---- merge rules ------------------------------------------------------------------------------


def _areas(**texts):
    out = {k: _blank() for k in AREA_KEYS}
    for key, (text, source) in texts.items():
        out[key].update(text=text, source=source)
    return out


def _seen(areas):
    return {k: areas[k]["text"] for k in AREA_KEYS}


def test_coach_writes_live_over_empty_onboarding_and_its_own_text():
    areas = _areas(problem=("Seeded one-liner", "onboarding"), solution=("Old", "coach"))
    upd = BriefUpdate(
        areas={
            "problem": AreaUpdate("Sharper problem", "rough", "Name the cost"),
            "customer": AreaUpdate("Traders", "rough", None),
            "solution": AreaUpdate("New", "clear", None),
        }
    )
    new, _a, written, suggested = merge_update(areas, [], upd, _seen(areas))
    assert written == ["problem", "customer", "solution"] and suggested == []
    assert new["problem"]["text"] == "Sharper problem" and new["problem"]["source"] == "coach"
    assert new["problem"]["assessed_level"] == "rough" and new["problem"]["checked_at"]
    assert new["problem"]["coach_written_at"] and new["problem"]["updated_by_id"] is None


@pytest.mark.parametrize("source", ["founder", "team_member", "restore"])
def test_a_persons_text_is_never_overwritten_only_suggested(source):
    areas = _areas(customer=("My own words", source))
    upd = BriefUpdate(areas={"customer": AreaUpdate("Coach words", "clear", None)})
    new, _a, written, suggested = merge_update(areas, [], upd, _seen(areas))
    assert written == [] and suggested == ["customer"]
    assert new["customer"]["text"] == "My own words" and new["customer"]["source"] == source
    assert new["customer"]["suggested_text"] == "Coach words"
    assert new["customer"]["suggested_level"] == "clear"
    assert new["customer"]["assessed_level"] is None  # its grade is for its wording, not theirs


def test_text_changed_while_the_model_ran_becomes_a_suggestion():
    areas = _areas(problem=("Edited meanwhile", "coach"))
    seen = {**_seen(areas), "problem": "What the coach saw"}
    upd = BriefUpdate(areas={"problem": AreaUpdate("Coach rewrite", "clear", None)})
    new, _a, written, suggested = merge_update(areas, [], upd, seen)
    assert (written, suggested) == ([], ["problem"])
    assert new["problem"]["text"] == "Edited meanwhile"


def test_grade_only_applies_to_unchanged_text_and_never_to_empty_areas():
    areas = _areas(problem=("Founder text", "founder"), customer=("Changed", "founder"))
    seen = {**_seen(areas), "customer": "older"}
    upd = BriefUpdate(
        areas={
            "problem": AreaUpdate(None, "clear", None),
            "customer": AreaUpdate(None, "clear", None),
            "solution": AreaUpdate(None, "clear", None),
        }
    )
    new, _a, written, _s = merge_update(areas, [], upd, seen)
    assert written == ["problem"]
    assert new["problem"]["assessed_level"] == "clear" and new["problem"]["text"] == "Founder text"
    assert new["customer"]["assessed_level"] is None and new["solution"]["text"] == ""


def test_assumptions_are_only_added_deduped_and_capped():
    have = [{"statement": "Traders pay monthly", "risk": "high"}]
    upd = BriefUpdate(
        assumptions=[
            {"statement": "traders  PAY monthly", "risk": "low"},  # duplicate after normalising
            *({"statement": f"New {i}", "risk": "medium"} for i in range(6)),
        ]
    )
    _n, out, _w, _s = merge_update(_areas(), have, upd, _seen(_areas()))
    assert out[0] == have[0] and len(out) == 5
    assert [a["statement"] for a in out[1:]] == ["New 0", "New 1", "New 2", "New 3"]


# ---- the hint shown with a level (slice B: the coach's "what's missing" reaches the FE) -------

LONG = "Market traders in one Lagos market lose a full day every week restocking from suppliers"


@pytest.mark.parametrize(
    "assessed,assessed_hint,expected",
    [
        (None, None, ("rough", "Not checked yet.")),  # never assessed
        ("rough", "Name who pays", ("rough", "Name who pays")),  # the assessment's own line
        ("rough", None, ("rough", None)),  # assessed, nothing to add: no false "not checked"
        ("missing", "Nothing usable yet", ("missing", "Nothing usable yet")),
        ("clear", "stale hint", ("clear", None)),
    ],
)
def test_hint_follows_the_assessment_when_the_floor_allows_clear(assessed, assessed_hint, expected):
    from app.services.idea_brief.areas import effective_level

    assert effective_level("problem", LONG, assessed, assessed_hint) == expected


def test_floor_reason_wins_when_the_floor_caps_the_level():
    from app.services.idea_brief.areas import effective_level

    level, hint = effective_level("problem", "Too short", "clear", "coach line")
    assert level == "rough" and hint is not None and hint.startswith("Say more")
    # the assessment agrees with the floor: the floor's reason is still what to fix first
    assert effective_level("problem", "Too short", "rough", "Name who pays")[1].startswith(
        "Say more"
    )
    # the assessment is stricter than the floor: its own line is the useful one
    assert effective_level("problem", "Too short", "missing", "Nothing usable") == (
        "missing",
        "Nothing usable",
    )


@pytest.mark.parametrize("risk", [["high"], {"level": "high"}, 3, None, "extreme"])
def test_an_odd_risk_value_falls_back_to_medium_and_keeps_the_update(risk):
    import json

    body = json.dumps(
        {
            "areas": {"customer": {"text": "Traders", "level": "rough"}},
            "assumptions": [{"statement": "Traders pay", "risk": risk}],
        }
    )
    _t, upd = extract_brief(_block(body))
    assert upd.areas["customer"].text == "Traders"
    assert upd.assumptions == [{"statement": "Traders pay", "risk": "medium"}]


def test_recent_statements_block_re_adding():
    _n, out, _w, _s = merge_update(
        _areas(),
        [],
        BriefUpdate(assumptions=[{"statement": "Deleted one", "risk": "high"}]),
        _seen(_areas()),
        {"deleted one"},
    )
    assert out == []
