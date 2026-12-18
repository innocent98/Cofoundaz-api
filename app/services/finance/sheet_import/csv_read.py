"""Bounded CSV reader (design section 7).

UTF-8 (a BOM is allowed), else Windows-1252 (what Excel writes on Windows); NUL bytes refused; the
delimiter is sniffed among `,` `;` tab `|`; no field longer than MAX_CELL_CHARS. The process-wide
`csv.field_size_limit` is deliberately left alone (it is global state other code shares): the
length is checked per field instead, and the input is already capped at MAX_FILE_BYTES.
"""

from __future__ import annotations

import csv
import io

from app.services.finance.sheet_import.cells import (
    MAX_CELL_CHARS,
    MAX_GRID_ROWS,
    Cell,
    Grid,
    Row,
    check_width,
    too_many_rows,
    unreadable,
)

DELIMITERS = ",;\t|"
# The sniff sample is small and line-bounded: csv.Sniffer's regexes are super-linear on long
# inputs, so it never sees more than _SNIFF_LINES lines or _SNIFF_CHARS characters.
_SNIFF_LINES = 20
_SNIFF_CHARS = 4 * 1024


def _decode(content: bytes) -> str:
    if b"\x00" in content:
        raise unreadable("it contains binary data, so it is not a CSV file.")
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    try:
        return content.decode("cp1252")
    except UnicodeDecodeError as exc:
        raise unreadable("its text encoding is not UTF-8 or Windows-1252.") from exc


def _delimiter(text: str) -> str:
    sample = "\n".join(text[: _SNIFF_CHARS * 4].splitlines()[:_SNIFF_LINES])[:_SNIFF_CHARS]
    try:
        return csv.Sniffer().sniff(sample, delimiters=DELIMITERS).delimiter
    except csv.Error:
        # No consistent delimiter: count them on the sample and take the most frequent.
        counts = {d: sample.count(d) for d in DELIMITERS}
        best = max(counts, key=lambda d: counts[d])
        return best if counts[best] else ","


def read_csv(content: bytes) -> Grid:
    text = _decode(content)
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=_delimiter(text), strict=False)
    rows: list[Row] = []
    count = 0
    width = 0
    try:
        for number, record in enumerate(reader, start=1):
            if not any(v.strip() for v in record):
                continue
            count += 1
            if count > MAX_GRID_ROWS:
                continue  # keep counting, keep nothing
            if any(len(v) > MAX_CELL_CHARS for v in record):
                raise unreadable(f"row {number} has a cell over {MAX_CELL_CHARS:,} characters.")
            while record and not record[-1].strip():
                record.pop()
            check_width(len(record))
            width = max(width, len(record))
            rows.append(Row(number, tuple(Cell(text=v) for v in record)))
    except csv.Error as exc:
        raise unreadable("its rows are not valid CSV.") from exc
    if count > MAX_GRID_ROWS:
        raise too_many_rows(count)
    return Grid(kind="csv", rows=rows, width=width)
