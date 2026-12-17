"""Builds .xlsx and .csv fixtures for the spreadsheet import tests. No real statements are kept in
the repo: every bank-shaped and hostile file is made here, byte by byte.

Cell values in `rows`:
  str                      -> shared string (t="s")
  int | float | Decimal    -> number
  Date(serial)             -> number styled as a date (numFmtId 14)
  Formula(text, cached)    -> <f> with an optional cached <v>
  Inline(text)             -> t="inlineStr"
  Iso("2026-11-01")        -> t="d"
  ErrorCell()              -> t="e"
  None                     -> no cell
"""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass, field
from decimal import Decimal
from xml.sax.saxutils import escape

MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
T_SHEET = f"{REL}/worksheet"
T_SHARED = f"{REL}/sharedStrings"
T_STYLES = f"{REL}/styles"


@dataclass
class Date:
    serial: float


@dataclass
class Formula:
    text: str
    cached: str | None = None


@dataclass
class Inline:
    text: str


@dataclass
class Iso:
    value: str


@dataclass
class ErrorCell:
    value: str = "#VALUE!"


@dataclass
class SheetSpec:
    name: str
    rows: list[list[object]]
    hidden: bool = False
    first_row: int = 1  # Excel row number of rows[0]


@dataclass
class Book:
    sheets: list[SheetSpec]
    date1904: bool = False
    custom_date_format: str | None = None  # adds style 2 with this numFmt code
    extra_parts: dict[str, bytes] = field(default_factory=dict)
    sheet_target: str | None = None  # override the first sheet's rels Target
    sheet_target_mode: str | None = None


def col_letter(index: int) -> str:
    letters = ""
    index += 1
    while index:
        index, rem = divmod(index - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def _sheet_xml(spec: SheetSpec, strings: dict[str, int], custom: bool) -> str:
    out = [f'<worksheet xmlns="{MAIN}"><sheetData>']
    for offset, row in enumerate(spec.rows):
        number = spec.first_row + offset
        cells = []
        for ci, value in enumerate(row):
            ref = f"{col_letter(ci)}{number}"
            if value is None:
                continue
            if isinstance(value, str):
                idx = strings.setdefault(value, len(strings))
                cells.append(f'<c r="{ref}" t="s"><v>{idx}</v></c>')
            elif isinstance(value, Date):
                style = 2 if custom else 1
                cells.append(f'<c r="{ref}" s="{style}"><v>{value.serial}</v></c>')
            elif isinstance(value, Formula):
                v = f"<v>{escape(value.cached)}</v>" if value.cached is not None else ""
                cells.append(f'<c r="{ref}"><f>{escape(value.text)}</f>{v}</c>')
            elif isinstance(value, Inline):
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{escape(value.text)}</t></is></c>')
            elif isinstance(value, Iso):
                cells.append(f'<c r="{ref}" t="d"><v>{value.value}</v></c>')
            elif isinstance(value, ErrorCell):
                cells.append(f'<c r="{ref}" t="e"><v>{value.value}</v></c>')
            elif isinstance(value, (int, float, Decimal)):
                cells.append(f'<c r="{ref}"><v>{value}</v></c>')
            else:
                raise TypeError(value)
        out.append(f'<row r="{number}">{"".join(cells)}</row>')
    out.append("</sheetData></worksheet>")
    return "".join(out)


def build_xlsx(book: Book) -> bytes:
    strings: dict[str, int] = {}
    custom = book.custom_date_format is not None
    sheet_xml = [_sheet_xml(s, strings, custom) for s in book.sheets]
    sst = "".join(f"<si><t>{escape(s)}</t></si>" for s in strings)
    num_fmts = (
        f'<numFmts count="1"><numFmt numFmtId="164" formatCode="{escape(book.custom_date_format)}"/></numFmts>'
        if custom
        else ""
    )
    extra_xf = '<xf numFmtId="164"/>' if custom else ""
    styles = (
        f'<styleSheet xmlns="{MAIN}">{num_fmts}'
        f'<cellXfs><xf numFmtId="0"/><xf numFmtId="14"/>{extra_xf}</cellXfs></styleSheet>'
    )
    pr = '<workbookPr date1904="1"/>' if book.date1904 else "<workbookPr/>"
    sheets = "".join(
        f'<sheet name="{escape(s.name)}" sheetId="{i + 1}" r:id="rId{i + 1}"'
        f'{" state=" + chr(34) + "hidden" + chr(34) if s.hidden else ""}/>'
        for i, s in enumerate(book.sheets)
    )
    workbook = f'<workbook xmlns="{MAIN}" xmlns:r="{REL}">{pr}<sheets>{sheets}</sheets></workbook>'
    rels = []
    for i, _s in enumerate(book.sheets):
        target = f"worksheets/sheet{i + 1}.xml"
        mode = ""
        if i == 0 and book.sheet_target is not None:
            target = book.sheet_target
        if i == 0 and book.sheet_target_mode is not None:
            mode = f' TargetMode="{book.sheet_target_mode}"'
        rels.append(f'<Relationship Id="rId{i + 1}" Type="{T_SHEET}" Target="{target}"{mode}/>')
    n = len(book.sheets)
    rels.append(f'<Relationship Id="rId{n + 1}" Type="{T_SHARED}" Target="sharedStrings.xml"/>')
    rels.append(f'<Relationship Id="rId{n + 2}" Type="{T_STYLES}" Target="styles.xml"/>')
    parts: dict[str, bytes] = {
        "[Content_Types].xml": b'<?xml version="1.0"?><Types/>',
        "xl/workbook.xml": workbook.encode(),
        "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{PKG}">{"".join(rels)}</Relationships>'.encode(),
        "xl/sharedStrings.xml": f'<sst xmlns="{MAIN}">{sst}</sst>'.encode(),
        "xl/styles.xml": styles.encode(),
    }
    for i, xml in enumerate(sheet_xml):
        parts[f"xl/worksheets/sheet{i + 1}.xml"] = xml.encode()
    parts.update(book.extra_parts)
    return zip_parts(parts)


def zip_parts(parts: dict[str, bytes], compression: int = zipfile.ZIP_DEFLATED) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression) as zf:
        for name, data in parts.items():
            zf.writestr(name, data)
    return buf.getvalue()


def replace_part(content: bytes, name: str, data: bytes) -> bytes:
    """The same workbook with one part's bytes replaced."""
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        parts = {i.filename: zf.read(i) for i in zf.infolist()}
    parts[name] = data
    return zip_parts(parts)


def one_sheet(rows: list[list[object]], **kw: object) -> bytes:
    return build_xlsx(Book([SheetSpec("Statement", rows)], **kw))  # type: ignore[arg-type]


def csv_bytes(lines: list[str], *, encoding: str = "utf-8", bom: bool = False) -> bytes:
    body = "\r\n".join(lines).encode(encoding)
    return (b"\xef\xbb\xbf" if bom else b"") + body


# ---- bank-shaped layouts (placeholders; no real account data) ----------------------------------

GTB_TITLE = [
    ["GUARANTY TRUST BANK"],
    ["Account: 0000000000 (placeholder)"],
    ["Period: 01-Nov-2026 to 30-Nov-2026"],
]
GTB_HEADER = ["Trans. Date", "Reference", "Narration", "Value Date", "Debit", "Credit", "Balance"]
