"""Near-duplicate matching for assumption statements (Opus L8 on #264).

The coach re-extracts assumptions on every reply, and a model rarely repeats a statement
word for word ("Customers will pay $20 a month" vs "Customers will pay $20/month."). Exact
matching on lower-cased text let those through as new rows. Two statements are the same
assumption when, after folding case, punctuation, plurals and filler words, they say the same
thing: identical content words, or a high overlap of them.

Deliberately conservative, because a wrongly dropped assumption is worse than a repeated one:
statements never match when they differ in a number, or in a negation ("will pay" vs "will
not pay" are opposite assumptions that share almost every word).
"""

import re

_WORD = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)*")
_STOP = frozenset(
    "a an the of to in on at for and or is are was were be been being it its this that these "
    "those will would should could can may might do does did has have had with by as from "
    "their they them our we i you your per".split()
)
_NEGATIONS = frozenset(
    "not no never none nobody neither nor without cannot cant wont dont doesnt isnt arent "
    "wasnt werent wouldnt shouldnt couldnt didnt hasnt havent".split()
)
_SYNONYMS = {"month": "monthly", "week": "weekly", "year": "yearly", "annual": "yearly"}
_JACCARD = 0.75
_CONTAINED = 0.9  # share of the shorter statement's words found in the longer one
_MIN_CONTAINED_WORDS = 4  # containment alone needs this many words, or "pay" would swallow all


def _stem(w: str) -> str:
    w = w.replace("'", "")
    if len(w) > 4 and w.endswith("ies"):
        w = w[:-3] + "y"
    elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        w = w[:-1]
    return _SYNONYMS.get(w, w)


def _tokens(statement: str) -> tuple[frozenset[str], frozenset[str], frozenset[str]]:
    """(content words, numbers, negations) of a statement."""
    text = statement.casefold().replace("’", "'").replace("'", "")
    words, numbers, negations = set(), set(), set()
    for raw in _WORD.findall(text):
        w = raw.replace(",", "")
        if w[0].isdigit():
            numbers.add(w)
        elif w in _NEGATIONS:
            negations.add("not")
        elif w not in _STOP:
            words.add(_stem(w))
    return frozenset(words), frozenset(numbers), frozenset(negations)


def is_near_duplicate(a: str, b: str) -> bool:
    """True when `a` and `b` state the same assumption (symmetric)."""
    words_a, nums_a, neg_a = _tokens(a)
    words_b, nums_b, neg_b = _tokens(b)
    if not words_a or not words_b:
        return a.split() == b.split()
    if nums_a != nums_b or neg_a != neg_b:
        return False
    if words_a == words_b:
        return True
    shared = len(words_a & words_b)
    if shared / len(words_a | words_b) >= _JACCARD:
        return True
    small, large = (words_a, words_b) if len(words_a) <= len(words_b) else (words_b, words_a)
    return len(small) >= _MIN_CONTAINED_WORDS and shared / len(small) >= _CONTAINED


def has_near_duplicate(statement: str, others: list[str] | set[str]) -> bool:
    return any(is_near_duplicate(statement, o) for o in others)
