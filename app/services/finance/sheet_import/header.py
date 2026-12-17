"""Header row detection, mapping suggestion and the layout fingerprint (design 3, 4.1, D-FIN-IMP-2).
Pure functions over a Grid."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import date

from app.services.finance.sheet_import.cells import HEADER_SEARCH_ROWS, Grid, Row
from app.services.finance.sheet_import.values import parse_date, vote_date_order

_NON_ALNUM = re.compile(r"[^0-9a-z]+")
_CURRENCY_TOKENS = frozenset({"ngn", "naira", "n"})


def fold(text: str) -> str:
    """Case-insensitive, punctuation and spaces folded: `Trans. Date` -> `transdate`."""
    return _NON_ALNUM.sub("", text.casefold())


def _fold_header(text: str) -> str:
    # `Debit (NGN)`, `Amount (₦)`, `Credit - Naira`: the currency tag says nothing about the role.
    tokens = [t for t in _NON_ALNUM.split(text.casefold()) if t]
    kept = [t for t in tokens if t not in _CURRENCY_TOKENS] or tokens
    return "".join(kept)


def _words(*words: str) -> frozenset[str]:
    return frozenset(fold(w) for w in words)


DATE = "date"
DESCRIPTION = "description"
OUT = "out"
IN = "in"
AMOUNT = "amount"
TYPE = "type"
REFERENCE = "reference"
CATEGORY = "category"
BALANCE = "balance"

# Design 4.1. Checked in this order, so a cell is given one role.
ROLE_WORDS: dict[str, frozenset[str]] = {
    DATE: _words(
        "date", "trans date", "transaction date", "txn date", "posting date", "post date",
        "value date", "tran date", "date posted",
    ),
    DESCRIPTION: _words(
        "narration", "description", "details", "transaction details", "remarks", "particulars",
        "memo", "beneficiary",
    ),
    OUT: _words(
        "debit", "debits", "withdrawal", "withdrawals", "dr", "money out", "paid out",
        "debit amount",
    ),
    IN: _words(
        "credit", "credits", "deposit", "deposits", "lodgement", "lodgements", "cr", "money in",
        "paid in", "credit amount",
    ),
    AMOUNT: _words("amount", "amount ngn", "amount (₦)", "value", "transaction amount"),
    TYPE: _words("type", "dr/cr", "d/c", "debit/credit", "transaction type"),
    REFERENCE: _words(
        "reference", "ref", "ref no", "reference number", "transaction ref", "cheque no",
        "session id",
    ),
    CATEGORY: _words("category", "class", "account head"),
    BALANCE: _words(
        "balance", "running balance", "available balance", "closing balance", "ledger balance"
    ),
}  # fmt: skip
_VALUE_DATE = fold("value date")


def role_of(text: str) -> str | None:
    key = _fold_header(text)
    if not key:
        return None
    for role, words in ROLE_WORDS.items():
        if key in words:
            return role
    return None


def fingerprint(header: list[str]) -> str:
    """sha256 of the folded header cells in order (trailing empty cells ignored)."""
    cells = [fold(c) for c in header]
    while cells and not cells[-1]:
        cells.pop()
    return hashlib.sha256("|".join(cells).encode()).hexdigest()


@dataclass(frozen=True)
class Suggestion:
    """A suggested mapping (design section 11 shape, minus sheet, header row and account)."""

    date_column: int | None
    description_column: int | None
    amount_mode: str | None  # "signed", "split", "typed", or None when no amount was found
    amount_column: int | None
    in_column: int | None
    out_column: int | None
    type_column: int | None
    reference_column: int | None
    category_column: int | None
    balance_column: int | None  # recognised and ignored in v1

    def as_mapping_fields(self) -> dict[str, int | str | None]:
        return {
            "date_column": self.date_column,
            "description_column": self.description_column,
            "amount_mode": self.amount_mode,
            "amount_column": self.amount_column,
            "in_column": self.in_column,
            "out_column": self.out_column,
            "type_column": self.type_column,
            "reference_column": self.reference_column,
            "category_column": self.category_column,
        }


def suggest_mapping(header: list[str]) -> Suggestion:
    found: dict[str, list[int]] = {}
    for index, text in enumerate(header):
        role = role_of(text)
        if role:
            found.setdefault(role, []).append(index)

    def first(role: str) -> int | None:
        return found.get(role, [None])[0]

    dates = found.get(DATE, [])
    # Transaction date over value date: it is when the money moved from the founder's view.
    date_column = next((i for i in dates if fold(header[i]) != _VALUE_DATE), first(DATE))
    amount_column, in_column, out_column, type_column = first(AMOUNT), first(IN), first(OUT), None
    if in_column is not None and out_column is not None:
        mode: str | None = "split"
        amount_column = None
    elif amount_column is not None and first(TYPE) is not None:
        mode, type_column, in_column, out_column = "typed", first(TYPE), None, None
    elif amount_column is not None:
        mode, in_column, out_column = "signed", None, None
    elif (in_column is None) != (out_column is None):
        # Only one of debit / credit: a one-sided export, read as a signed amount column.
        mode = "signed"
        amount_column = in_column if in_column is not None else out_column
        in_column = out_column = None
    else:
        mode = None
    return Suggestion(
        date_column=date_column,
        description_column=first(DESCRIPTION),
        amount_mode=mode,
        amount_column=amount_column,
        in_column=in_column,
        out_column=out_column,
        type_column=type_column,
        reference_column=first(REFERENCE),
        category_column=first(CATEGORY),
        balance_column=first(BALANCE),
    )


def header_score(row: Row) -> int:
    return sum(1 for c in row.cells if role_of(c.text))


_LOOKAHEAD = 3


def _first_date_parses(grid: Grid, position: int, column: int, today: date) -> bool:
    """The first of the next few rows with something in `column` holds a date. A blank line or
    a wrapped narration under the header does not hide it."""
    for row in grid.rows[position + 1 : position + 1 + _LOOKAHEAD]:
        cell = row.cell(column)
        if cell.empty:
            continue
        order = vote_date_order([cell.text])
        return isinstance(parse_date(cell, order=order, date1904=grid.date1904, today=today), date)
    return False


def detect_header(grid: Grid, *, today: date) -> int | None:
    """The header row's 1-based number, or None (the founder then picks one from the raw rows).

    Among the first HEADER_SEARCH_ROWS rows, the best-scoring row that scores at least 2 and is
    followed by a row whose suggested date column parses as a date (the first of the next
    _LOOKAHEAD rows with a value in that column). Ties go to the earliest row.
    """
    candidates = grid.rows[:HEADER_SEARCH_ROWS]
    best: tuple[int, int] | None = None  # (score, row number)
    for position, row in enumerate(candidates):
        score = header_score(row)
        if score < 2 or (best is not None and score <= best[0]):
            continue
        date_column = suggest_mapping(row.texts()).date_column
        if date_column is None:
            continue
        if _first_date_parses(grid, position, date_column, today):
            best = (score, row.number)
    return best[1] if best else None
