"""The grid every reader returns, the import limits (design section 7) and the import errors."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from app.core.errors import AppError

# Design section 7. Every one of these is enforced while reading, before anything is stored.
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_DATA_ROWS = 5_000  # D-FIN-IMP-5
MAX_COLUMNS = 50
HEADER_SEARCH_ROWS = 30
RAW_HEAD_ROWS = 15
# Rows a reader keeps in memory: the data rows plus the rows a header can sit above them. A file
# with more non-empty rows is refused after counting the rest (without keeping them), so the
# message can say how many there are.
MAX_GRID_ROWS = MAX_DATA_ROWS + HEADER_SEARCH_ROWS
MAX_CELL_CHARS = 10_000  # also the CSV field limit

FileKind = Literal["xlsx", "csv"]

# Cell flags: a problem with the cell itself, shown on the row.
FORMULA_NO_VALUE = "formula_no_value"
CELL_ERROR = "cell_error"
FLAG_TEXT = {
    FORMULA_NO_VALUE: (
        "Formula with no saved value: open and save the file in Excel, then upload again"
    ),
    CELL_ERROR: "The cell shows an Excel error (#VALUE!, #REF! and so on)",
}


@dataclass(frozen=True)
class Cell:
    """One cell as read. `text` is what the founder would see (shown as `raw` in the preview).

    XLSX numeric cells also carry `number` (the cell's stored value as text, e.g. `1234.5` or
    `45642`), and `date_style` when the cell's number format is a date. A `t="d"` cell carries
    `iso_date`. CSV cells only ever have `text`.
    """

    text: str = ""
    number: str | None = None
    date_style: bool = False
    iso_date: str | None = None
    flag: str | None = None

    @property
    def empty(self) -> bool:
        return not self.text.strip() and self.number is None and self.iso_date is None


EMPTY = Cell()


@dataclass(frozen=True)
class Row:
    """A non-empty row. `number` is 1-based and matches the row number the founder sees in
    Excel (XLSX keeps its own numbering, gaps included) or the line in the CSV."""

    number: int
    cells: tuple[Cell, ...]

    def cell(self, column: int | None) -> Cell:
        if column is None or column >= len(self.cells):
            return EMPTY
        return self.cells[column]

    def texts(self) -> list[str]:
        return [c.text for c in self.cells]


@dataclass(frozen=True)
class SheetInfo:
    name: str
    index: int
    hidden: bool = False


@dataclass
class Grid:
    kind: FileKind
    rows: list[Row]
    sheets: list[SheetInfo] = field(default_factory=list)
    sheet: str | None = None
    date1904: bool = False
    width: int = 0

    def raw_head(self, count: int = RAW_HEAD_ROWS) -> list[list[str]]:
        return [r.texts() for r in self.rows[:count]]


# ---- errors (design section 11) ------------------------------------------------------------


def unreadable(reason: str) -> AppError:
    """422 IMPORT_UNREADABLE. `reason` is shown to the founder, so it names no internals."""
    return AppError("IMPORT_UNREADABLE", f"We couldn't read this file: {reason}", 422)


def too_many_rows(count: int) -> AppError:
    return AppError(
        "IMPORT_TOO_MANY_ROWS",
        f"This file has {count:,} rows; the most we can import at once is {MAX_DATA_ROWS:,}. "
        "Split it into smaller files (for example one per quarter) and upload each.",
        422,
        extra={"rows": count, "max_rows": MAX_DATA_ROWS},
    )


def mapping_invalid(field_name: str, message: str) -> AppError:
    return AppError(
        "IMPORT_MAPPING_INVALID",
        message,
        422,
        field_errors=[{"field": field_name, "message": message}],
    )


def check_width(width: int) -> None:
    if width > MAX_COLUMNS:
        raise unreadable(
            f"it has {width} columns and a statement has at most {MAX_COLUMNS}. "
            "Delete the extra columns and upload again."
        )
