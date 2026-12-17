"""The column mapping, and every data row parsed into a status (design 3, 4.3, 4.4, 11).

Statuses here are the parser's: `ok`, `skipped` and `error`. The dedupe statuses
(`already_imported`, `possible_duplicate`, `matches_existing`) are added on top in IMP-B.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from app.services.finance.sheet_import.cells import (
    FLAG_TEXT,
    MAX_DATA_ROWS,
    Grid,
    Row,
    mapping_invalid,
    too_many_rows,
)
from app.services.finance.sheet_import.header import fold
from app.services.finance.sheet_import.values import (
    Amount,
    DateOrder,
    DateOrderVote,
    Direction,
    Problem,
    parse_amount,
    parse_date,
    parse_type,
    vote_date_order,
)

AmountMode = Literal["signed", "split", "typed"]
Status = Literal["ok", "skipped", "error"]

DESCRIPTION_MAX = 300  # transactions.description is String(300)
CATEGORY_MAX = 120
ACCOUNT_LABEL_MAX = 80

SUMMARY_WORDS = frozenset(
    fold(w)
    for w in (
        "opening balance", "closing balance", "balance b/f", "balance c/f", "brought forward",
        "carried forward", "total", "sub-total", "subtotal", "grand total",
    )
)  # fmt: skip

SKIP_REPEATED_HEADER = Problem("repeated_header", "Repeated header")
SKIP_SUMMARY = Problem("summary", "Summary row")
SKIP_ZERO = Problem("zero", "Zero amount")
NO_DESCRIPTION = Problem("description", "No description")
NO_DATE = Problem("date_missing", "No date")
NO_AMOUNT = Problem("amount_missing", "No amount")
BOTH_SIDES = Problem("both_sides", "Both money in and money out are filled")


@dataclass(frozen=True)
class Mapping:
    """Which column is which (design section 11). Columns are 0-based; `header_row` is 1-based."""

    header_row: int
    date_column: int
    description_column: int
    amount_mode: AmountMode
    amount_column: int | None = None
    positive_is: Direction = "in"
    in_column: int | None = None
    out_column: int | None = None
    type_column: int | None = None
    reference_column: int | None = None
    category_column: int | None = None
    date_order: DateOrder | None = None  # None: decided from the column (day-first by default)
    account_label: str | None = None
    sheet: str | None = None

    def used_columns(self) -> dict[str, int]:
        names = {
            "date_column": self.date_column,
            "description_column": self.description_column,
            "amount_column": self.amount_column,
            "in_column": self.in_column,
            "out_column": self.out_column,
            "type_column": self.type_column,
            "reference_column": self.reference_column,
            "category_column": self.category_column,
        }
        return {k: v for k, v in names.items() if v is not None}


def validate_mapping(mapping: Mapping, grid: Grid) -> None:
    """422 IMPORT_MAPPING_INVALID naming the first bad key."""
    numbers = {r.number for r in grid.rows}
    if mapping.header_row not in numbers:
        raise mapping_invalid("header_row", "Pick the row that holds the column names.")
    for name, column in mapping.used_columns().items():
        if not 0 <= column < max(grid.width, 1):
            raise mapping_invalid(name, "That column is not in the sheet.")
    seen: dict[int, str] = {}
    for name, column in mapping.used_columns().items():
        if column in seen:
            raise mapping_invalid(name, "Each column can only be used once.")
        seen[column] = name
    if mapping.amount_mode == "signed" and mapping.amount_column is None:
        raise mapping_invalid("amount_column", "Pick the amount column.")
    if mapping.amount_mode == "split" and (mapping.in_column is None or mapping.out_column is None):
        missing = "in_column" if mapping.in_column is None else "out_column"
        raise mapping_invalid(missing, "Pick both the money in and the money out columns.")
    if mapping.amount_mode == "typed" and (
        mapping.amount_column is None or mapping.type_column is None
    ):
        missing = "amount_column" if mapping.amount_column is None else "type_column"
        raise mapping_invalid(missing, "Pick the amount column and the debit/credit column.")
    if mapping.account_label is not None and len(mapping.account_label) > ACCOUNT_LABEL_MAX:
        raise mapping_invalid("account_label", "Keep the account name under 80 characters.")


@dataclass(frozen=True)
class Parsed:
    date: date
    description: str  # with the reference suffix, at most DESCRIPTION_MAX
    description_base: str  # without the suffix: the dedupe key is built from this (IMP-B)
    amount_minor: int
    direction: Direction
    reference: str | None
    category: str | None
    account_label: str | None


@dataclass
class ParsedRow:
    row: int
    status: Status
    reason: Problem | None
    parsed: Parsed | None
    raw: list[str]
    warnings: list[Problem] = field(default_factory=list)


@dataclass
class ParseResult:
    rows: list[ParsedRow]
    header: list[str]
    date_order: DateOrderVote
    empty_rows: int


def _trimmed(cells: list[str]) -> list[str]:
    while cells and not cells[-1]:
        cells.pop()
    return cells


def _tidy(text: str) -> str:
    return " ".join(text.split())


def _with_reference(description: str, reference: str | None) -> str:
    if not reference:
        return description[:DESCRIPTION_MAX]
    suffix = f" (Ref: {reference})"
    if len(suffix) > DESCRIPTION_MAX // 2:
        suffix = f" (Ref: {reference[: DESCRIPTION_MAX // 2 - 8]})"
    return description[: DESCRIPTION_MAX - len(suffix)] + suffix


def _amount(row: Row, m: Mapping) -> tuple[int, Direction] | Problem:
    """(kobo, direction), or the Problem that keeps the row out (SKIP_ZERO is a skip)."""

    def read(column: int | None) -> Amount | Problem | None:
        return parse_amount(row.cell(column))

    if m.amount_mode == "split":
        money_in, money_out = read(m.in_column), read(m.out_column)
        for side in (money_in, money_out):
            if isinstance(side, Problem):
                return side
        has_in = isinstance(money_in, Amount) and money_in.minor > 0
        has_out = isinstance(money_out, Amount) and money_out.minor > 0
        if has_in and has_out:
            return BOTH_SIDES
        if not has_in and not has_out:
            return SKIP_ZERO if money_in is not None or money_out is not None else NO_AMOUNT
        side = money_in if has_in else money_out
        if not isinstance(side, Amount):  # unreachable: has_in/has_out checked the type
            return NO_AMOUNT
        return side.minor, side.direction or ("in" if has_in else "out")

    amount = read(m.amount_column)
    if amount is None:
        return NO_AMOUNT
    if isinstance(amount, Problem):
        return amount
    if amount.minor == 0:
        return SKIP_ZERO
    if amount.direction is not None:  # a CR / DR on the amount wins over everything else
        return amount.minor, amount.direction
    if m.amount_mode == "typed":
        kind = parse_type(row.cell(m.type_column).text)
        return kind if isinstance(kind, Problem) else (amount.minor, kind)
    positive: Direction = m.positive_is
    negative: Direction = "out" if positive == "in" else "in"
    return amount.minor, negative if amount.negative else positive


def _has_amount(row: Row, m: Mapping) -> bool:
    columns = (m.in_column, m.out_column) if m.amount_mode == "split" else (m.amount_column,)
    return any(not row.cell(c).empty for c in columns)


class _RowParser:
    """Turns one data row into a ParsedRow (or folds it into the previous one)."""

    def __init__(self, grid: Grid, mapping: Mapping, header: list[str], today: date) -> None:
        self.grid, self.m, self.today = grid, mapping, today
        self.header_key = _trimmed([fold(t) for t in header])
        self.used = sorted(set(mapping.used_columns().values()))
        self.vote = vote_date_order([r.cell(mapping.date_column).text for r in grid.rows])
        if mapping.date_order is not None:
            self.vote = DateOrderVote(mapping.date_order, decided=True, mixed=False)
        self.rows: list[ParsedRow] = []
        self.empty_rows = 0
        self.last_ok: ParsedRow | None = None

    def feed(self, row: Row) -> None:
        if all(row.cell(c).empty and row.cell(c).flag is None for c in self.used):
            self.empty_rows += 1
            return
        warnings = [Problem(flag, FLAG_TEXT[flag]) for c in self.used if (flag := row.cell(c).flag)]
        description = _tidy(row.cell(self.m.description_column).text)
        date_cell = row.cell(self.m.date_column)
        if (
            date_cell.empty
            and date_cell.flag is None
            and not self._has_skip_reason(row, description)
        ):
            if self._continue_previous(row, description):
                return
        status, reason, parsed = self._classify(row, description)
        item = ParsedRow(row.number, status, reason, parsed, row.texts(), warnings)
        self.rows.append(item)
        self.last_ok = item if status == "ok" else None

    def _has_skip_reason(self, row: Row, description: str) -> bool:
        return (
            _trimmed([fold(t) for t in row.texts()]) == self.header_key
            or fold(description) in SUMMARY_WORDS
            or _has_amount(row, self.m)
        )

    def _continue_previous(self, row: Row, description: str) -> bool:
        """A dateless, amountless row right after a parsed row extends its narration (some bank
        exports wrap a long narration onto a second row)."""
        last = self.last_ok
        if not description or last is None or last.parsed is None:
            return False
        p = last.parsed
        base = _tidy(f"{p.description_base} {description}")[:DESCRIPTION_MAX]
        last.parsed = Parsed(
            p.date,
            _with_reference(base, p.reference),
            base,
            p.amount_minor,
            p.direction,
            p.reference,
            p.category,
            p.account_label,
        )
        return True

    def _classify(self, row: Row, description: str) -> tuple[Status, Problem | None, Parsed | None]:
        if _trimmed([fold(t) for t in row.texts()]) == self.header_key:
            return "skipped", SKIP_REPEATED_HEADER, None
        if fold(description) in SUMMARY_WORDS:
            return "skipped", SKIP_SUMMARY, None
        date_cell = row.cell(self.m.date_column)
        if date_cell.empty and date_cell.flag is None and _has_amount(row, self.m):
            return "skipped", SKIP_SUMMARY, None  # an amount with no date: a total line
        when = parse_date(date_cell, order=self.vote, date1904=self.grid.date1904, today=self.today)
        if when is None:
            return "error", NO_DATE, None
        if isinstance(when, Problem):
            return "error", when, None
        money = _amount(row, self.m)
        if isinstance(money, Problem):
            return ("skipped" if money == SKIP_ZERO else "error"), money, None
        if not description:
            return "error", NO_DESCRIPTION, None
        reference = _tidy(row.cell(self.m.reference_column).text) or None
        base = description[:DESCRIPTION_MAX]
        return (
            "ok",
            None,
            Parsed(
                date=when,
                description=_with_reference(base, reference),
                description_base=base,
                amount_minor=money[0],
                direction=money[1],
                reference=reference,
                category=_tidy(row.cell(self.m.category_column).text)[:CATEGORY_MAX] or None,
                account_label=_tidy(self.m.account_label or "") or None,
            ),
        )


def parse_rows(grid: Grid, mapping: Mapping, *, today: date) -> ParseResult:
    """Every row below the header, parsed with `mapping`. Raises IMPORT_MAPPING_INVALID for a bad
    mapping and IMPORT_TOO_MANY_ROWS above MAX_DATA_ROWS; a bad ROW is never raised."""
    validate_mapping(mapping, grid)
    header_index = next(i for i, r in enumerate(grid.rows) if r.number == mapping.header_row)
    header = grid.rows[header_index].texts()
    data = grid.rows[header_index + 1 :]
    if len(data) > MAX_DATA_ROWS:
        raise too_many_rows(len(data))
    parser = _RowParser(
        Grid(grid.kind, data, grid.sheets, grid.sheet, grid.date1904, grid.width),
        mapping,
        header,
        today,
    )
    for row in data:
        parser.feed(row)
    return ParseResult(
        rows=parser.rows, header=header, date_order=parser.vote, empty_rows=parser.empty_rows
    )
