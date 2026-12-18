"""Bounded, dependency-free .xlsx reader for the Finance spreadsheet import (design section 7).

The same trade-off as the writer beside it (`xlsx.py`): no new package. We need one sheet's cell
values, not the format, and `openpyxl` would bring a package, its `et-xmlfile` dependency, and
DTD-safe parsing only when `defusedxml` is also installed (it is not).

Safety, in the order it is applied:

1. The zip's central directory is checked first: at most MAX_ENTRIES entries, at most
   MAX_TOTAL_UNZIPPED declared in all, at most MAX_PART_UNZIPPED per entry, and a compression
   ratio of at most MAX_RATIO for any entry bigger than RATIO_FLOOR (a tiny part can legitimately
   compress further; it cannot be a bomb).
2. Only five parts are ever opened: `xl/workbook.xml`, `xl/_rels/workbook.xml.rels`, the shared
   strings, the styles and the chosen worksheet. Macros, images, external links and pivot caches
   are never read.
3. Each part is read in chunks with a running byte count, against its own cap, its declared size
   and a cap for the whole file, because central-directory sizes can lie.
4. No DTDs: a part containing `<!DOCTYPE` or `<!ENTITY` refuses the file. OOXML never needs one,
   so this removes entity expansion and external entities entirely. A part that is not UTF-8
   (a UTF-16 BOM or a NUL byte) is refused too, so the check cannot be dodged by re-encoding.
5. Parsing is `xml.etree.ElementTree.iterparse` (expat, which resolves no external entities) and
   every finished `<row>` is cleared and detached, so memory stays flat.
6. Relationship targets must resolve inside `xl/` with no `..`, no backslash and no external
   target mode. An absolute target is accepted only when it starts with `/xl/` (openpyxl and
   pandas write those).
7. Formulas are never evaluated: a cell's cached `<v>` is used; a formula with no cached value
   reads as empty and is flagged.

A password-protected .xlsx and a legacy .xls are OLE files, not zips: both are refused before
this reader runs (by the upload's sniff, IMP-B) and again here as a broken zip.
"""

from __future__ import annotations

import io
import posixpath
import re
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

# stdlib XML on purpose (design section 7: no new package; defusedxml is not installed). Safe
# because `_read_part` refuses any part containing `<!DOCTYPE` or `<!ENTITY` (or not UTF-8)
# BEFORE it reaches the parser, so no entity can be declared, and expat never resolves external
# entities. tests/services/finance/test_sheet_readers.py proves the refusal for every part read.
# nosemgrep: python.lang.security.use-defused-xml.use-defused-xml
from xml.etree.ElementTree import Element, ParseError, iterparse  # nosec B405

from app.core.errors import AppError
from app.services.finance.sheet_import.cells import (
    CELL_ERROR,
    FORMULA_NO_VALUE,
    MAX_CELL_CHARS,
    MAX_COLUMNS,
    MAX_GRID_ROWS,
    Cell,
    Grid,
    Row,
    SheetInfo,
    check_width,
    mapping_invalid,
    too_many_rows,
    unreadable,
)

MAX_ENTRIES = 100
MAX_TOTAL_UNZIPPED = 40 * 1024 * 1024
MAX_PART_UNZIPPED = 25 * 1024 * 1024
MAX_RATIO = 100
RATIO_FLOOR = 64 * 1024
MAX_SHARED_STRINGS = 200_000
MAX_SHARED_CHARS = 20_000_000
# Every part is walked with flat memory (`_walk`); this bounds the CPU. A full statement (5,030
# rows x 50 columns, each cell a <c> and a <v>) is about 510,000 elements.
MAX_XML_ELEMENTS = 2_000_000
MAX_SHEETS = 50
# A kept element (`<c>`, `<si>`) is held whole until it ends. A cell has two or three children; a
# rich-text string a few per run. Past this, one element is an attempt to hold memory.
MAX_KEPT_DESCENDANTS = 4_096
_CHUNK = 64 * 1024

_REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_STRICT_REL_NS = "http://purl.oclc.org/ooxml/officeDocument/relationships"

WORKBOOK = "xl/workbook.xml"
WORKBOOK_RELS = "xl/_rels/workbook.xml.rels"
_DEFAULT_SHARED = "xl/sharedStrings.xml"
_DEFAULT_STYLES = "xl/styles.xml"

# Built-in number formats that are dates (ECMA-376 18.8.30, plus the CJK date ids). 45-47 are
# times only and 20/21 are clock times: a time-only cell is not a statement date.
_BUILTIN_DATE_FORMATS = frozenset({14, 15, 16, 17, 22, *range(27, 37), *range(50, 59)})
_QUOTED = re.compile(r'"[^"]*"|\\.|\[[^\]]*\]|_.|\*.')
_REF = re.compile(r"^([A-Z]{1,3})(\d{1,7})$")


@dataclass
class _Budget:
    """Running count of bytes decompressed for the whole file."""

    left: int = field(default_factory=lambda: MAX_TOTAL_UNZIPPED)


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _check_directory(zf: zipfile.ZipFile) -> dict[str, zipfile.ZipInfo]:
    infos = zf.infolist()
    if len({i.filename for i in infos}) != len(infos):
        raise unreadable("the file is damaged.")
    if len(infos) > MAX_ENTRIES:
        raise unreadable("the workbook has too many parts.")
    if sum(i.file_size for i in infos) > MAX_TOTAL_UNZIPPED:
        raise unreadable("it unpacks to far more data than a statement holds.")
    for info in infos:
        if info.file_size > MAX_PART_UNZIPPED:
            raise unreadable("one of its sheets is far larger than a statement.")
        if info.file_size > RATIO_FLOOR and (
            info.compress_size == 0 or info.file_size / info.compress_size > MAX_RATIO
        ):
            raise unreadable("it is compressed in a way statements never are.")
        if info.flag_bits & 0x1:
            raise unreadable("it is password-protected. Remove the password and upload again.")
    return {i.filename: i for i in infos}


def _read_part(zf: zipfile.ZipFile, info: zipfile.ZipInfo, budget: _Budget) -> bytes:
    cap = min(MAX_PART_UNZIPPED, info.file_size, budget.left)
    out = bytearray()
    try:
        with zf.open(info) as part:
            while chunk := part.read(_CHUNK):
                out += chunk
                if len(out) > cap:
                    raise unreadable("it unpacks to more data than it declares.")
    except (zipfile.BadZipFile, OSError, EOFError, NotImplementedError) as exc:
        raise unreadable("the file is damaged.") from exc
    budget.left -= len(out)
    data = bytes(out)
    if data.startswith((b"\xff\xfe", b"\xfe\xff")) or b"\x00" in data:
        raise unreadable("a part of the workbook is not UTF-8 XML.")
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise unreadable("it contains XML features workbooks never use.")
    return data


def _walk(data: bytes, keep: frozenset[str] = frozenset()) -> Iterator[tuple[str, Element]]:
    """`("start", el)` and `("end", el)` for every element, with memory kept flat.

    Right after the caller has handled an element's end event, the element is detached from its
    parent, so a finished element is never kept: a part of millions of tiny elements costs CPU
    (bounded by MAX_XML_ELEMENTS) but not memory. Elements inside a `keep` element are left in
    place until that element ends, so the caller can read a `<c>` or `<si>` with its children;
    a kept element may hold at most MAX_KEPT_DESCENDANTS of them.
    Callers therefore read an element only on its own end event.
    """
    stack: list[Element] = []
    inside_keep = count = kept = 0
    try:
        for ev, el in iterparse(io.BytesIO(data), events=("start", "end")):  # nosec B314
            is_keep = _local(el.tag) in keep
            if ev == "start":
                count += 1
                if count > MAX_XML_ELEMENTS:
                    raise unreadable("one of its parts has far more entries than a statement.")
                if inside_keep:
                    kept += 1
                    if kept > MAX_KEPT_DESCENDANTS:
                        raise unreadable("one of its cells is far larger than a statement's.")
                stack.append(el)
                inside_keep += is_keep
                yield ev, el
                continue
            stack.pop()
            yield ev, el
            inside_keep -= is_keep
            if not inside_keep:
                kept = 0
            if not inside_keep and stack:
                stack[-1].remove(el)
                el.clear()
    except ParseError as exc:
        raise unreadable("the file is damaged.") from exc


def _resolve(target: str, mode: str | None) -> str:
    """A workbook relationship target as a zip member name inside `xl/`, or refuse."""
    if mode and mode.lower() == "external":
        raise unreadable("it points to another file.")
    if "\\" in target or ":" in target or not target:
        raise unreadable("it points outside the workbook.")
    if target.startswith("/"):
        if not target.startswith("/xl/"):
            raise unreadable("it points outside the workbook.")
        path = target[1:]
    else:
        path = "xl/" + target
    if ".." in path.split("/"):
        raise unreadable("it points outside the workbook.")
    normal = posixpath.normpath(path)
    if not normal.startswith("xl/") or normal != path:
        raise unreadable("it points outside the workbook.")
    return normal


@dataclass
class _Workbook:
    sheets: list[tuple[SheetInfo, str]]  # (info, zip member)
    date1904: bool
    shared_path: str
    styles_path: str


def _relationships(data: bytes) -> tuple[dict[str, str], str, str]:
    """(worksheet rel id -> part, shared strings part, styles part) from the workbook rels."""
    rels: dict[str, str] = {}
    shared_path, styles_path = _DEFAULT_SHARED, _DEFAULT_STYLES
    for ev, el in _walk(data):
        if ev != "end" or _local(el.tag) != "Relationship":
            continue
        rel_type = el.get("Type", "")
        target, mode = el.get("Target", ""), el.get("TargetMode")
        if rel_type.endswith("/worksheet"):
            rels[el.get("Id", "")] = _resolve(target, mode)
        elif rel_type.endswith("/sharedStrings"):
            shared_path = _resolve(target, mode)
        elif rel_type.endswith("/styles"):
            styles_path = _resolve(target, mode)
    return rels, shared_path, styles_path


def _sheet_list(data: bytes, rels: dict[str, str]) -> tuple[list[tuple[SheetInfo, str]], bool]:
    """([(sheet, part)], date1904) from workbook.xml. At most MAX_SHEETS sheets."""
    sheets: list[tuple[SheetInfo, str]] = []
    date1904 = False
    for ev, el in _walk(data):
        tag = _local(el.tag) if ev == "end" else ""
        if tag == "workbookPr":
            date1904 = el.get("date1904", "").lower() in ("1", "true")
        elif tag == "sheet":
            rid = el.get(f"{{{_REL_NS}}}id") or el.get(f"{{{_STRICT_REL_NS}}}id") or ""
            path = rels.get(rid)
            if path is None:
                continue  # a chartsheet or dialog sheet: not cells
            if len(sheets) >= MAX_SHEETS:
                raise unreadable(f"it has more than {MAX_SHEETS} sheets.")
            name = (el.get("name") or "")[:100]
            hidden = el.get("state", "visible") != "visible"
            sheets.append((SheetInfo(name=name, index=len(sheets), hidden=hidden), path))
    return sheets, date1904


def _workbook(zf: zipfile.ZipFile, names: dict[str, zipfile.ZipInfo], budget: _Budget) -> _Workbook:
    if WORKBOOK not in names or WORKBOOK_RELS not in names:
        raise unreadable("it is not an Excel workbook.")
    rels, shared_path, styles_path = _relationships(_read_part(zf, names[WORKBOOK_RELS], budget))
    sheets, date1904 = _sheet_list(_read_part(zf, names[WORKBOOK], budget), rels)
    if not sheets:
        raise unreadable("it has no sheets.")
    return _Workbook(sheets, date1904, shared_path, styles_path)


def _shared_strings(
    zf: zipfile.ZipFile, info: zipfile.ZipInfo | None, budget: _Budget
) -> list[str]:
    if info is None:
        return []
    strings: list[str] = []
    chars = 0
    for ev, el in _walk(_read_part(zf, info, budget), keep=frozenset({"si"})):
        if ev != "end" or _local(el.tag) != "si":
            continue
        # Every <t> of the item, except phonetic guides (<rPh>), in document order.
        parts: list[str] = []
        for child in el:
            kind = _local(child.tag)
            if kind == "t":
                parts.append(child.text or "")
            elif kind == "r":
                parts.extend((t.text or "") for t in child if _local(t.tag) == "t")
        text = "".join(parts)[:MAX_CELL_CHARS]
        chars += len(text)
        strings.append(text)
        if len(strings) > MAX_SHARED_STRINGS or chars > MAX_SHARED_CHARS:
            raise unreadable("it holds far more text than a statement.")
    return strings


def is_date_format(code: str) -> bool:
    """A custom number format shows a date when, outside quoted text, escapes and [..] sections,
    it has a day or year token. `m` alone is ambiguous (minutes), so it does not count."""
    bare = _QUOTED.sub("", code).lower()
    return "d" in bare or "y" in bare


def _date_styles(zf: zipfile.ZipFile, info: zipfile.ZipInfo | None, budget: _Budget) -> set[int]:
    """Indexes into cellXfs whose number format is a date."""
    if info is None:
        return set()
    custom: dict[int, str] = {}
    xfs: list[int] = []
    in_cell_xfs = False
    for ev, el in _walk(_read_part(zf, info, budget)):
        tag = _local(el.tag)
        if tag == "cellXfs":
            in_cell_xfs = ev == "start"
        elif ev == "end" and tag == "numFmt":
            try:
                custom[int(el.get("numFmtId", ""))] = el.get("formatCode", "")
            except ValueError:
                continue
        elif ev == "end" and tag == "xf" and in_cell_xfs:
            try:
                xfs.append(int(el.get("numFmtId", "0")))
            except ValueError:
                xfs.append(0)
    dates = set()
    for index, fmt in enumerate(xfs):
        if fmt in _BUILTIN_DATE_FORMATS or (fmt in custom and is_date_format(custom[fmt])):
            dates.add(index)
    return dates


def _column(ref: str | None, fallback: int) -> tuple[int, int | None]:
    """(0-based column, 1-based row or None) from a reference like `C12`."""
    if not ref:
        return fallback, None
    m = _REF.match(ref)
    if not m:
        raise unreadable("a cell reference is invalid.")
    col = 0
    for ch in m.group(1):
        col = col * 26 + (ord(ch) - 64)
    return col - 1, int(m.group(2))


def _inline_text(el: Element) -> str:
    parts: list[str] = []
    for child in el.iter():
        if _local(child.tag) == "t":
            parts.append(child.text or "")
    return "".join(parts)


def _parts(el: Element) -> tuple[str | None, bool, Element | None]:
    """(cached value, has a formula, inline string element) of a <c>."""
    value: str | None = None
    has_formula = False
    inline: Element | None = None
    for child in el:
        tag = _local(child.tag)
        if tag == "v":
            value = child.text
        elif tag == "f":
            has_formula = True
        elif tag == "is":
            inline = child
    return value, has_formula, inline


def _shared(value: str, shared: list[str]) -> Cell:
    try:
        index = int(value)
    except ValueError as exc:
        raise unreadable("a text cell is damaged.") from exc
    if not 0 <= index < len(shared):
        raise unreadable("a text cell is damaged.")
    return Cell(text=shared[index])


def _number(el: Element, value: str, date_styles: set[int]) -> Cell:
    # Never truncated: a cut-down number would read as a different amount (`5.000…0E+10` as 5).
    # The amount and date parsers refuse what they cannot read in full.
    number = value.strip()[:MAX_CELL_CHARS]
    try:
        style = int(el.get("s", "0"))
    except ValueError:
        style = 0
    return Cell(text=number, number=number, date_style=style in date_styles)


def _cell(el: Element, shared: list[str], date_styles: set[int]) -> Cell:
    kind = el.get("t", "n")
    value, has_formula, inline = _parts(el)
    if kind == "inlineStr":
        return Cell(text=_inline_text(inline)[:MAX_CELL_CHARS] if inline is not None else "")
    if not value:
        # A formula never opened in Excel has no cached value: read as empty, flagged.
        return Cell(flag=FORMULA_NO_VALUE) if has_formula else Cell()
    simple = {
        "str": lambda: Cell(text=value[:MAX_CELL_CHARS]),
        "b": lambda: Cell(text="TRUE" if value.strip() == "1" else "FALSE"),
        "d": lambda: Cell(text=value[:MAX_CELL_CHARS], iso_date=value[:MAX_CELL_CHARS]),
        "e": lambda: Cell(flag=CELL_ERROR),
    }
    if kind == "s":
        return _shared(value, shared)
    if kind in simple:
        return simple[kind]()
    return _number(el, value, date_styles)  # "n" or anything unknown


def _row_number(el: Element, fallback: int) -> int:
    try:
        number = int(el.get("r", str(fallback)))
    except ValueError as exc:
        raise unreadable("a row number is invalid.") from exc
    if number < 1:
        raise unreadable("a row number is invalid.")
    return number


@dataclass
class _SheetReader:
    shared: list[str]
    date_styles: set[int]
    rows: list[Row] = field(default_factory=list)
    width: int = 0
    count: int = 0
    next_row: int = 1
    number: int = 0
    position: int = 0
    cells: dict[int, Cell] = field(default_factory=dict)

    def start_row(self, el: Element) -> None:
        self.number = _row_number(el, self.next_row)
        self.next_row = self.number + 1
        self.position = 0
        self.cells = {}

    def cell(self, el: Element) -> None:
        column, _r = _column(el.get("r"), self.position)
        self.position = column + 1
        # Width first, before an empty cell is skipped: a row of millions of empty cells is
        # refused at column 51 instead of being walked to its end.
        if column >= MAX_COLUMNS:
            check_width(column + 1)
        cell = _cell(el, self.shared, self.date_styles)
        if not (cell.empty and cell.flag is None):
            self.cells[column] = cell

    def end_row(self) -> None:
        if not self.cells:
            return
        self.count += 1
        if self.count > MAX_GRID_ROWS:
            return  # keep counting, keep nothing
        last = max(self.cells)
        self.width = max(self.width, last + 1)
        self.rows.append(
            Row(self.number, tuple(self.cells.get(i, Cell()) for i in range(last + 1)))
        )


def _sheet_rows(data: bytes, shared: list[str], date_styles: set[int]) -> tuple[list[Row], int]:
    reader = _SheetReader(shared, date_styles)
    for ev, el in _walk(data, keep=frozenset({"c"})):
        tag = _local(el.tag)
        if tag == "row":
            reader.start_row(el) if ev == "start" else reader.end_row()
        elif tag == "c" and ev == "end":
            reader.cell(el)
    if reader.count > MAX_GRID_ROWS:
        raise too_many_rows(reader.count)
    return reader.rows, reader.width


@dataclass
class _Sheets:
    """The open workbook's sheets, read lazily, each part at most once, under one budget."""

    zf: zipfile.ZipFile
    names: dict[str, zipfile.ZipInfo]
    budget: _Budget
    book: _Workbook
    shared: list[str]
    date_styles: set[int]
    read: dict[str, tuple[list[Row], int]] = field(default_factory=dict)

    def grid(self, info: SheetInfo, path: str) -> Grid:
        if path not in self.names:
            raise unreadable("a sheet is missing from the workbook.")
        if path not in self.read:
            part = _read_part(self.zf, self.names[path], self.budget)
            self.read[path] = _sheet_rows(part, self.shared, self.date_styles)
        rows, width = self.read[path]
        return Grid(
            kind="xlsx",
            rows=rows,
            sheets=[i for i, _p in self.book.sheets],
            sheet=info.name,
            date1904=self.book.date1904,
            width=width,
        )


def _pick(
    sheets: _Sheets, candidates: list[tuple[SheetInfo, str]], prefer: Callable[[Grid], bool] | None
) -> Grid:
    """The first non-empty candidate, or with `prefer` the first visible non-empty one it accepts
    (else the first non-empty). A damaged sheet or a spent budget met while only searching for
    `prefer` ends the search instead of failing the read."""
    first: Grid | None = None
    usual: Grid | None = None
    for info, path in candidates:
        try:
            g = sheets.grid(info, path)
        except AppError:
            if usual is None:
                raise
            break
        first = first or g
        if not g.rows:
            continue
        usual = usual or g
        if prefer is None:
            break
        if not info.hidden and prefer(g):
            return g
    chosen = usual or first
    if chosen is None:  # unreachable: the workbook has at least one sheet
        raise unreadable("it has no worksheets.")
    return chosen


def read_xlsx(
    content: bytes, sheet: str | None = None, prefer: Callable[[Grid], bool] | None = None
) -> Grid:
    """One sheet of an .xlsx as a Grid: the named one, or the first visible non-empty sheet.

    With `prefer` (and no `sheet`): the first visible non-empty sheet `prefer` accepts, else the
    usual one. Every sheet is read in this one parse, under one decompression budget, so trying
    later sheets never costs more than reading the file once (security review of API #289)."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(content))
    except (zipfile.BadZipFile, OSError, ValueError) as exc:
        raise unreadable("it is not a valid .xlsx file.") from exc
    with zf:
        names = _check_directory(zf)
        budget = _Budget()
        book = _workbook(zf, names, budget)
        shared = _shared_strings(zf, names.get(book.shared_path), budget)
        date_styles = _date_styles(zf, names.get(book.styles_path), budget)
        sheets = _Sheets(zf, names, budget, book, shared, date_styles)
        if sheet is not None:
            chosen = [(i, p) for i, p in book.sheets if i.name == sheet]
            if not chosen:
                raise mapping_invalid("sheet", "That sheet is not in this workbook.")
            return _pick(sheets, chosen, None)
        candidates = [(i, p) for i, p in book.sheets if not i.hidden] or book.sheets
        return _pick(sheets, candidates, prefer)
