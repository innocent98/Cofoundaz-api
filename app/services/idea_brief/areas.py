"""The Idea Brief's six areas (D-IDEA-8) and the clarity floors code applies (D-IDEA-3).

The areas are a code registry, like `CANVAS_BLOCKS`: keys, labels, the question each answers and
its floor rules live here, so adding an area is a code change, not a migration.

Levels: `missing` < `rough` < `clear`. A level comes from an assessment (the coach, slice B, or a
re-check) and is then capped by the floor, which code always enforces: an assessment can never
make an area clearer than its floor allows. Without an assessment (this slice) a non-empty area
is at most `rough`.
"""

import re
from dataclasses import dataclass

LEVELS = ("missing", "rough", "clear")
_RANK = {lvl: i for i, lvl in enumerate(LEVELS)}
MIN_WORDS_CLEAR = 12
MAX_AREA_CHARS = 1000


@dataclass(frozen=True)
class AreaDef:
    key: str
    label: str
    question: str
    clear_when: str = ""  # the bar for `clear`, told to the coach and the re-check (slice B)


AREAS: tuple[AreaDef, ...] = (
    AreaDef(
        "problem",
        "Problem",
        "What painful, frequent problem exists, and what happens today when someone hits it?",
        "a specific situation and what it costs (time, money, risk), not 'people struggle with X'",
    ),
    AreaDef(
        "customer",
        "Customer",
        "Who exactly has this problem, and who pays?",
        "a segment you could find and talk to this week (who, where, how many), payer named if "
        "different",
    ),
    AreaDef(
        "solution",
        "Solution",
        "What will you offer, and what is the core promise?",
        "one sentence a customer would repeat: what it does first, not every feature",
    ),
    AreaDef(
        "alternatives",
        "Alternatives",
        "What do they use today (competitors, workarounds, doing nothing), and why is yours better?",
        "at least two named alternatives, including the workaround, and the reason to switch",
    ),
    AreaDef(
        "why_now",
        "Why now",
        "What changed that makes this possible or urgent now, and why are you the one to do it?",
        "a concrete change (regulation, price, behaviour, technology) and the founder's edge",
    ),
    AreaDef(
        "riskiest_assumption",
        "Riskiest assumption",
        "Which belief, if wrong, kills the idea, and how would you test it cheaply?",
        "one falsifiable statement plus a cheap first test",
    ),
)
AREA_KEYS: tuple[str, ...] = tuple(a.key for a in AREAS)
AREAS_BY_KEY: dict[str, AreaDef] = {a.key: a for a in AREAS}

# A riskiest assumption is only clear when it says how it will be tested.
_TEST_WORDS = re.compile(
    r"\b(test|tests|testing|experiment|interview|interviews|survey|pilot|pre-?order|"
    r"landing page|waitlist|prototype|ask|asking|trial|measure|sign-?ups?)\b",
    re.IGNORECASE,
)
_LIST_SPLIT = re.compile(r"[\n,;]|\band\b|\bor\b", re.IGNORECASE)


def words(text: str) -> int:
    return len(text.split())


def floor(key: str, text: str) -> tuple[str, str | None]:
    """(the clearest level this text can reach, the hint when it can't reach `clear`)."""
    text = text.strip()
    if not text:
        return "missing", AREAS_BY_KEY[key].question
    if words(text) < MIN_WORDS_CLEAR:
        return "rough", f"Say more: at least {MIN_WORDS_CLEAR} words, with a concrete example."
    if key == "alternatives":
        items = [i for i in _LIST_SPLIT.split(text) if i.strip()]
        if len(items) < 2:
            return (
                "rough",
                "Name at least two alternatives, including the workaround people use now.",
            )
    if key == "riskiest_assumption" and not _TEST_WORDS.search(text):
        return "rough", "Say how you would test it cheaply (interviews, a landing page, a pilot)."
    return "clear", None


def cap(level: str, ceiling: str) -> str:
    return level if _RANK[level] <= _RANK[ceiling] else ceiling


def effective_level(
    key: str, text: str, assessed: str | None, assessed_hint: str | None = None
) -> tuple[str, str | None]:
    """The level shown, and the hint shown with it.

    Level: the assessment (or `rough` when none) capped by the floor. Hint: the floor's reason when
    the floor is what holds the level down; else the assessment's own "what's missing" line; and
    "Not checked yet." only for an area no assessment has looked at."""
    ceiling, hint = floor(key, text)
    if ceiling == "missing":
        return "missing", hint
    if assessed not in _RANK:
        level = cap("rough", ceiling)
        return level, hint or ("Not checked yet." if level != ceiling else None)
    level = cap(str(assessed), ceiling)
    if level == "clear":
        return level, None
    if _RANK[str(assessed)] >= _RANK[ceiling]:
        return level, hint  # the floor holds it down: its reason is what to fix first
    return level, assessed_hint or hint
