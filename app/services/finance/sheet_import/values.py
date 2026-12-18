"""Dates and amounts from statement cells (design sections 4.2 and 4.3). Pure functions.

Money goes through `Decimal`, never `float`. Problems are returned as `Problem`s (shown on the
row), never raised: one bad row must not stop the preview.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Literal

from app.core.money import LEDGER_MAX_LABEL, LEDGER_MAX_MINOR
from app.services.finance.sheet_import.cells import Cell

DateOrder = Literal["dmy", "mdy"]
Direction = Literal["in", "out"]


@dataclass(frozen=True)
class Problem:
    code: str
    text: str


DATE_NOT_UNDERSTOOD = Problem("date", "Date not understood")
DATE_LOOKS_WRONG = Problem("date_range", "Date looks wrong")
DATE_ORDER_MIXED = Problem("date_order", "Dates in this column mix day/month and month/day")
AMOUNT_NOT_UNDERSTOOD = Problem("amount", "Amount not understood")
NOT_NAIRA = Problem("currency", "Not in naira")
TOO_LARGE = Problem("too_large", f"Too large for one ledger row (up to {LEDGER_MAX_LABEL})")

EARLIEST = date(2000, 1, 1)
_EXCEL_1900 = date(1899, 12, 30)
_EXCEL_1904 = date(1904, 1, 1)
_MAX_SERIAL = 2_958_465  # 9999-12-31

_MONTHS = {
    name: i
    for i, names in enumerate(
        (
            ("jan", "january"),
            ("feb", "february"),
            ("mar", "march"),
            ("apr", "april"),
            ("may",),
            ("jun", "june"),
            ("jul", "july"),
            ("aug", "august"),
            ("sep", "sept", "september"),
            ("oct", "october"),
            ("nov", "november"),
            ("dec", "december"),
        ),
        start=1,
    )
    for name in names
}
_TIME = r"(?:[ T]+\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:\s*[ap]\.?m\.?)?(?:Z|[+-]\d{2}:?\d{2})?)?"
_NUMERIC = re.compile(rf"^(\d{{1,2}})([/.-])(\d{{1,2}})\2(\d{{2}}|\d{{4}}){_TIME}$", re.I)
_ISO = re.compile(rf"^(\d{{4}})([/.-])(\d{{1,2}})\2(\d{{1,2}}){_TIME}$", re.I)
_DAY_MON = re.compile(
    rf"^(\d{{1,2}})[ ./-]?([a-z]{{3,9}})\.?[ ./,-]*(\d{{2}}|\d{{4}}){_TIME}$", re.I
)
_MON_DAY = re.compile(
    rf"^([a-z]{{3,9}})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}}){_TIME}$", re.I
)


def _year(text: str) -> int:
    value = int(text)
    return 2000 + value if len(text) == 2 else value


def _make(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


# ---- date order (design 4.2: the column is checked as a whole) ----------------------------


@dataclass(frozen=True)
class DateOrderVote:
    order: DateOrder
    decided: bool  # False: nothing in the column told day from month; day-first by default
    mixed: bool  # both orders seen: the numeric dates of the column are errors


def vote_date_order(texts: list[str]) -> DateOrderVote:
    day_first = month_first = False
    for text in texts:
        m = _NUMERIC.match(text.strip())
        if not m:
            continue
        first, second = int(m.group(1)), int(m.group(3))
        day_first |= first > 12
        month_first |= second > 12
    if day_first and month_first:
        return DateOrderVote("dmy", decided=True, mixed=True)
    if month_first:
        return DateOrderVote("mdy", decided=True, mixed=False)
    return DateOrderVote("dmy", decided=day_first, mixed=False)


# ---- dates ----------------------------------------------------------------------------------


def excel_serial(value: Decimal, *, date1904: bool) -> date | None:
    """An Excel date serial (days, the fraction is the time and is dropped)."""
    if value < 1 or value > _MAX_SERIAL:
        return None
    days = int(value)  # floor for positives
    return (_EXCEL_1904 if date1904 else _EXCEL_1900) + timedelta(days=days)


def parse_text_date(text: str, order: DateOrder) -> date | None:
    s = " ".join(text.strip().split())
    if not s:
        return None
    if m := _ISO.match(s):
        return _make(int(m.group(1)), int(m.group(3)), int(m.group(4)))
    if m := _NUMERIC.match(s):
        a, b, year = int(m.group(1)), int(m.group(3)), _year(m.group(4))
        return _make(year, b, a) if order == "dmy" else _make(year, a, b)
    if m := _DAY_MON.match(s):
        month = _MONTHS.get(m.group(2).lower())
        return _make(_year(m.group(3)), month, int(m.group(1))) if month else None
    if m := _MON_DAY.match(s):
        month = _MONTHS.get(m.group(1).lower())
        return _make(int(m.group(3)), month, int(m.group(2))) if month else None
    return None


def parse_date(
    cell: Cell, *, order: DateOrderVote, date1904: bool, today: date
) -> date | Problem | None:
    """A date, a Problem, or None when the cell is empty."""
    if cell.iso_date:
        try:
            value: date | None = datetime.fromisoformat(cell.iso_date.strip()).date()
        except ValueError:
            value = None
    elif cell.number is not None:
        # An XLSX number in the date column is an Excel serial, styled as a date or not.
        try:
            value = excel_serial(Decimal(cell.number), date1904=date1904)
        except InvalidOperation:
            value = None
    else:
        text = cell.text.strip()
        if not text:
            return None
        if order.mixed and _NUMERIC.match(" ".join(text.split())):
            return DATE_ORDER_MIXED
        value = parse_text_date(text, order.order)
    if value is None:
        return DATE_NOT_UNDERSTOOD
    if value < EARLIEST or value > today + timedelta(days=1):
        return DATE_LOOKS_WRONG
    return value


# ---- amounts --------------------------------------------------------------------------------


@dataclass(frozen=True)
class Amount:
    minor: int  # kobo, never negative
    negative: bool  # a minus sign or brackets
    direction: Direction | None  # from a CR / DR on the amount itself


_FOREIGN = re.compile(r"\$|€|£|¥|USD|EUR|GBP|US\$|CAD|GHS|KES|ZAR|CEDI|DOLLAR|POUND|EURO")
_SPACES = re.compile(r"[\s   ]+")
_GROUPED = re.compile(r"^\d{1,3}(,\d{3})+(\.\d+)?$")
_PLAIN = re.compile(r"^\d{1,30}(\.\d{1,30})?$|^\.\d{1,30}$")
_SCIENTIFIC = re.compile(r"^-?\d{1,30}(\.\d{1,30})?(E[+-]?\d{1,3})?$", re.I)
# An empty cell, or one holding only a dash (hyphen, em or en dash). The em and en dashes are
# built from code points: string literals in app/ stay dash-free (tests/platform/test_llm.py).
_EMPTY_AMOUNTS = frozenset({"", "-", "--", chr(0x2014), chr(0x2013)})
_DIRECTION_TAGS: tuple[tuple[str, Direction], ...] = (("CR", "in"), ("DR", "out"))


_MAX_MAJOR = Decimal(LEDGER_MAX_MINOR) / 100


def _to_minor(value: Decimal) -> int | Problem:
    # Bounded BEFORE any arithmetic: int() of a huge Decimal (`1E999999999`) would build a
    # billion-digit integer. Above the cap is refused without ever converting.
    if not value.is_finite():
        return AMOUNT_NOT_UNDERSTOOD
    if value > _MAX_MAJOR + 1:
        return TOO_LARGE
    minor = int((value * 100).to_integral_value(rounding=ROUND_HALF_UP))
    if minor > LEDGER_MAX_MINOR:
        return TOO_LARGE
    return minor


def _number_amount(number: str) -> Amount | Problem:
    """XLSX numeric: the stored value, rounded half-up to the kobo (Excel keeps binary floats)."""
    if not _SCIENTIFIC.match(number):
        return AMOUNT_NOT_UNDERSTOOD
    try:
        value = Decimal(number)
    except (InvalidOperation, ArithmeticError):
        return AMOUNT_NOT_UNDERSTOOD
    minor = _to_minor(abs(value))
    return minor if isinstance(minor, Problem) else Amount(minor, value < 0, None)


def _take_direction(s: str) -> tuple[str, Direction | None]:
    """A leading or trailing CR / DR is the direction."""
    for tag, side in _DIRECTION_TAGS:
        if s.endswith(tag):
            return s[: -len(tag)], side
        if s.startswith(tag):
            return s[len(tag) :], side
    return s, None


def _take_sign(s: str) -> tuple[str, bool]:
    """Brackets, a leading or trailing `-`, the naira sign and `NGN` / a leading `N`."""
    negative = False
    if s.startswith("(") and s.endswith(")"):
        negative, s = True, s[1:-1]
    if s.startswith(("-", "+")):
        negative, s = negative or s[0] == "-", s[1:]
    elif s.endswith("-"):
        negative, s = True, s[:-1]
    s = s.replace("₦", "").replace("NGN", "")
    if s.startswith("N") and s[1:2].isdigit():
        s = s[1:]
    if s.startswith("-"):  # "₦-5,000"
        negative, s = True, s[1:]
    return s, negative


def _plain_decimal(s: str) -> Decimal | None:
    if "," in s:
        if not _GROUPED.match(s):
            return None
        s = s.replace(",", "")
    if not _PLAIN.match(s):
        return None
    # More than two decimal places in typed text is refused, never rounded ("5.000" is fine).
    # Checked on the text: Decimal.quantize raises past the context's 28 digits.
    _whole, _dot, fraction = s.partition(".")
    if len(fraction.rstrip("0")) > 2:
        return None
    return Decimal(s)


def parse_amount(cell: Cell) -> Amount | Problem | None:
    """An Amount, a Problem, or None for an empty cell (empty, `-`).

    A zero amount is returned as `Amount(0, …)`: the caller decides (one side of an in/out pair
    is simply empty; a row whose only amount is zero is skipped).
    """
    if cell.number is not None:
        return _number_amount(cell.number)
    s = _SPACES.sub("", cell.text).upper()
    if s in _EMPTY_AMOUNTS:
        return None
    if s.endswith(("CR.", "DR.")):  # "5,000.00 Cr."
        s = s[:-1]
    s, direction = _take_direction(s)
    if _FOREIGN.search(s):
        return NOT_NAIRA
    s, negative = _take_sign(s)
    value = _plain_decimal(s)
    if value is None:
        return AMOUNT_NOT_UNDERSTOOD
    minor = _to_minor(value)
    return minor if isinstance(minor, Problem) else Amount(minor, negative, direction)


# ---- type column (design 4.3) ---------------------------------------------------------------

_OUT_TYPES = frozenset({"D", "DR", "DEBIT", "W", "WITHDRAWAL", "OUT"})
_IN_TYPES = frozenset({"C", "CR", "CREDIT", "L", "LODGEMENT", "DEPOSIT", "IN"})
TYPE_NOT_UNDERSTOOD = Problem("type", "Type not understood (expected debit or credit)")


def parse_type(text: str) -> Direction | Problem:
    key = re.sub(r"[^A-Z]", "", text.upper())
    if key in _OUT_TYPES:
        return "out"
    if key in _IN_TYPES:
        return "in"
    return TYPE_NOT_UNDERSTOOD
