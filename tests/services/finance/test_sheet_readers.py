"""The CSV and XLSX readers (design section 7): normal files and hostile ones."""

import io
import zipfile

import pytest

from app.core.errors import AppError
from app.services.finance import xlsx_read
from app.services.finance.sheet_import.cells import (
    CELL_ERROR,
    FORMULA_NO_VALUE,
    MAX_COLUMNS,
    MAX_GRID_ROWS,
)
from app.services.finance.sheet_import.csv_read import read_csv
from app.services.finance.xlsx_read import is_date_format, read_xlsx
from tests.services.finance.sheet_helpers import (
    Book,
    Date,
    ErrorCell,
    Formula,
    Inline,
    Iso,
    SheetSpec,
    build_xlsx,
    csv_bytes,
    one_sheet,
    replace_part,
    zip_parts,
)


def _code(exc: pytest.ExceptionInfo[AppError]) -> str:
    return exc.value.code


# ---- CSV ------------------------------------------------------------------------------------


@pytest.mark.parametrize("delimiter", [",", ";", "\t", "|"])
def test_csv_delimiters_are_sniffed(delimiter):
    lines = [
        delimiter.join(["Date", "Narration", "Amount"]),
        delimiter.join(["01/11/2026", "POS SHOPRITE", "-12500.00"]),
        delimiter.join(["02/11/2026", "TRANSFER FROM ADA", "50000.00"]),
    ]
    grid = read_csv(csv_bytes(lines))
    assert grid.kind == "csv" and grid.width == 3
    assert [r.texts() for r in grid.rows][1] == ["01/11/2026", "POS SHOPRITE", "-12500.00"]


def test_csv_utf8_bom_and_quoted_commas():
    grid = read_csv(
        csv_bytes(["Date,Narration,Amount", '01/11/2026,"Rent, Nov","1,500,000.00"'], bom=True)
    )
    assert grid.rows[0].texts()[0] == "Date"  # the BOM is not part of the first cell
    assert grid.rows[1].texts() == ["01/11/2026", "Rent, Nov", "1,500,000.00"]


def test_csv_windows_1252_fallback():
    content = csv_bytes(
        ["Date,Narration,Amount", "01/11/2026,Caf\xe9 \u20ac-free,100"], encoding="cp1252"
    )
    assert read_csv(content).rows[1].texts()[1] == "Caf\xe9 \u20ac-free"


def test_csv_blank_lines_are_dropped_and_numbers_kept():
    grid = read_csv(csv_bytes(["Date,Amount", "", ",,", "01/11/2026,5"]))
    assert [r.number for r in grid.rows] == [1, 4]


def test_csv_nul_bytes_are_refused():
    with pytest.raises(AppError) as exc:
        read_csv(b"Date,Amount\x00\n01/11/2026,5")
    assert _code(exc) == "IMPORT_UNREADABLE"


def test_executable_renamed_csv_is_refused():
    with pytest.raises(AppError) as exc:
        read_csv(b"MZ\x90\x00\x03\x00\x00\x00" + b"\x00" * 64)
    assert _code(exc) == "IMPORT_UNREADABLE"


def test_csv_too_many_columns_and_long_cells():
    with pytest.raises(AppError) as exc:
        read_csv(csv_bytes([",".join(f"c{i}" for i in range(MAX_COLUMNS + 1))]))
    assert _code(exc) == "IMPORT_UNREADABLE"
    with pytest.raises(AppError) as exc:
        read_csv(csv_bytes(["Date,Narration", "01/11/2026," + "x" * 10_001]))
    assert _code(exc) == "IMPORT_UNREADABLE"


def test_csv_row_cap_reports_the_count():
    lines = ["Date,Narration,Amount"] + [f"01/11/2026,row {i},5" for i in range(MAX_GRID_ROWS + 10)]
    with pytest.raises(AppError) as exc:
        read_csv(csv_bytes(lines))
    assert _code(exc) == "IMPORT_TOO_MANY_ROWS"
    assert exc.value.extra["rows"] == MAX_GRID_ROWS + 11


# ---- XLSX: normal workbooks ----------------------------------------------------------------


def test_xlsx_cell_types():
    content = one_sheet(
        [
            ["Date", "Narration", "Amount", "Note", "Flag", "When", "Err", "Formula", "Bare"],
            [
                Date(46008),
                "POS SHOPRITE",
                -12500.5,
                Inline("inline text"),
                Formula("TRUE()", "1"),
                Iso("2026-11-01T00:00:00"),
                ErrorCell(),
                Formula("C2*2", "-25001"),
                Formula("C2*3"),
            ],
        ]
    )
    grid = read_xlsx(content)
    assert grid.sheet == "Statement" and grid.width == 9 and not grid.date1904
    cells = grid.rows[1].cells
    assert cells[0].number == "46008" and cells[0].date_style
    assert cells[1].text == "POS SHOPRITE"
    assert cells[2].number == "-12500.5" and not cells[2].date_style
    assert cells[3].text == "inline text"
    assert cells[5].iso_date == "2026-11-01T00:00:00"
    assert cells[6].flag == CELL_ERROR and cells[6].text == ""
    assert cells[7].number == "-25001"  # the cached value, never the formula
    assert cells[8].flag == FORMULA_NO_VALUE and cells[8].text == ""


def test_xlsx_formula_text_is_never_evaluated_or_returned():
    grid = read_xlsx(one_sheet([["Narration"], [Formula('HYPERLINK("http://x","y")', None)]]))
    assert all("HYPERLINK" not in c.text for r in grid.rows for c in r.cells)


def test_xlsx_custom_date_format_and_1904():
    content = build_xlsx(
        Book(
            [SheetSpec("S", [["Date"], [Date(44546)]])],
            date1904=True,
            custom_date_format="dd-mmm-yy",
        )
    )
    grid = read_xlsx(content)
    assert grid.date1904 and grid.rows[1].cells[0].date_style


@pytest.mark.parametrize(
    ("code", "is_date"),
    [("dd/mm/yyyy", True), ("d-mmm-yy", True), ('[$-409]mmmm d, yyyy;@', True),
     ("h:mm:ss", False), ("#,##0.00", False), ('"Day "0', False), ("mm:ss", False)],
)  # fmt: skip
def test_custom_date_format_detection(code, is_date):
    assert is_date_format(code) is is_date


def test_first_visible_non_empty_sheet_is_chosen_and_sheets_listed():
    content = build_xlsx(
        Book(
            [
                SheetSpec("Hidden", [["Date"], ["x"]], hidden=True),
                SheetSpec("Cover", []),
                SheetSpec("Statement", [["Date", "Amount"], ["01/11/2026", "5"]]),
            ]
        )
    )
    grid = read_xlsx(content)
    assert grid.sheet == "Statement"
    assert [(s.name, s.index, s.hidden) for s in grid.sheets] == [
        ("Hidden", 0, True),
        ("Cover", 1, False),
        ("Statement", 2, False),
    ]
    assert read_xlsx(content, sheet="Hidden").rows[1].texts() == ["x"]


def test_unknown_sheet_is_a_mapping_error():
    with pytest.raises(AppError) as exc:
        read_xlsx(one_sheet([["a"]]), sheet="Nope")
    assert _code(exc) == "IMPORT_MAPPING_INVALID"
    assert exc.value.field_errors[0]["field"] == "sheet"


def test_xlsx_keeps_excel_row_numbers_and_gaps():
    content = build_xlsx(Book([SheetSpec("S", [["Date"], [None], ["x"]], first_row=5)]))
    assert [r.number for r in read_xlsx(content).rows] == [5, 7]


def test_absolute_xl_target_is_accepted():
    content = build_xlsx(Book([SheetSpec("S", [["a"]])], sheet_target="/xl/worksheets/sheet1.xml"))
    assert read_xlsx(content).rows[0].texts() == ["a"]


def test_xlsx_wide_sheet_is_refused():
    with pytest.raises(AppError) as exc:
        read_xlsx(one_sheet([[f"c{i}" for i in range(MAX_COLUMNS + 1)]]))
    assert _code(exc) == "IMPORT_UNREADABLE"


def test_xlsx_row_cap_reports_the_count():
    rows = [["Date"]] + [["01/11/2026"] for _ in range(MAX_GRID_ROWS + 4)]
    with pytest.raises(AppError) as exc:
        read_xlsx(one_sheet(rows))
    assert _code(exc) == "IMPORT_TOO_MANY_ROWS" and exc.value.extra["rows"] == MAX_GRID_ROWS + 5


# ---- XLSX: hostile files -------------------------------------------------------------------


def _unreadable(content: bytes) -> AppError:
    with pytest.raises(AppError) as exc:
        read_xlsx(content)
    assert _code(exc) == "IMPORT_UNREADABLE", exc.value.message
    return exc.value


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"not a zip at all",
        b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 512,  # OLE: .xls or password-protected
        zip_parts({"word/document.xml": b"<w/>"}),  # a zip, not a workbook
    ],
    ids=["empty", "text", "ole-xls-or-encrypted", "docx-like"],
)
def test_not_a_workbook(content):
    _unreadable(content)


@pytest.mark.parametrize(
    "marker", [b"<!DOCTYPE x>", b'<!DOCTYPE x [<!ENTITY a "b">]>', b"<!ENTITY a 'b'>"]
)
@pytest.mark.parametrize(
    "part", ["xl/workbook.xml", "xl/_rels/workbook.xml.rels", "xl/sharedStrings.xml",
             "xl/styles.xml", "xl/worksheets/sheet1.xml"]
)  # fmt: skip
def test_dtd_or_entity_in_any_read_part_refuses_the_file(part, marker):
    content = one_sheet([["Date"], ["01/11/2026"]])
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        original = zf.read(part)
    _unreadable(replace_part(content, part, b'<?xml version="1.0"?>' + marker + original))


def test_billion_laughs_is_refused_before_parsing():
    lol = (
        b'<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol">'
        + b"".join(
            b'<!ENTITY lol%d "%s">' % (i, (b"&lol%d;" % (i - 1) if i > 1 else b"&lol;") * 10)
            for i in range(1, 10)
        )
        + b']><sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        + b"<si><t>&lol9;</t></si></sst>"
    )
    _unreadable(replace_part(one_sheet([["a"]]), "xl/sharedStrings.xml", lol))


def test_utf16_part_is_refused():
    content = one_sheet([["a"]])
    xml = '<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE x><sst/>'.encode("utf-16")
    _unreadable(replace_part(content, "xl/sharedStrings.xml", xml))


@pytest.mark.parametrize(
    ("target", "mode"),
    [
        ("../../etc/passwd", None),
        ("worksheets/../../secret.xml", None),
        ("/docProps/app.xml", None),
        ("C:\\sheet.xml", None),
        ("https://example.invalid/sheet.xml", "External"),
        ("worksheets/sheet1.xml", "External"),
        ("file:///etc/passwd", None),
        ("worksheets/./sheet1.xml", None),
    ],
)
def test_rels_targets_outside_xl_are_refused(target, mode):
    _unreadable(
        build_xlsx(Book([SheetSpec("S", [["a"]])], sheet_target=target, sheet_target_mode=mode))
    )


def test_shared_string_index_out_of_range():
    content = one_sheet([["a"]])
    sheet = (
        b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        b'<sheetData><row r="1"><c r="A1" t="s"><v>99</v></c></row></sheetData></worksheet>'
    )
    _unreadable(replace_part(content, "xl/worksheets/sheet1.xml", sheet))


def test_zip_bomb_by_ratio():
    # 2 MB of one byte deflates to a few KB: far beyond 100:1.
    content = one_sheet([["a"]])
    _unreadable(replace_part(content, "xl/media/image1.png", b"\x00" * (2 * 1024 * 1024)))


def test_zip_bomb_by_total_size(monkeypatch):
    monkeypatch.setattr(xlsx_read, "MAX_TOTAL_UNZIPPED", 1024)
    _unreadable(one_sheet([["a" * 600], ["b" * 600]]))


def test_too_many_entries():
    content = one_sheet([["a"]])
    parts = {f"xl/media/f{i}.bin": b"x" for i in range(xlsx_read.MAX_ENTRIES)}
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        parts.update({i.filename: zf.read(i) for i in zf.infolist()})
    _unreadable(zip_parts(parts))


def test_central_directory_that_lies_about_size_is_caught_while_reading():
    """The declared size says 100 bytes; the stream inflates to far more. Refused either by our
    running byte count or by zipfile's own CRC check on the truncated stream, never read whole."""
    content = one_sheet([["Date"], ["01/11/2026"]])
    big_sheet = (
        b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
        + b"".join(b'<row r="%d"><c r="A%d"><v>1</v></c></row>' % (i, i) for i in range(1, 2000))
        + b"</sheetData></worksheet>"
    )
    content = replace_part(content, "xl/worksheets/sheet1.xml", big_sheet)
    real = zipfile.ZipFile.infolist

    def lying(self):
        infos = real(self)
        for info in infos:
            if info.filename == "xl/worksheets/sheet1.xml":
                info.file_size = 100
        return infos

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(zipfile.ZipFile, "infolist", lying)
        _unreadable(content)


def test_duplicate_part_names_are_refused():
    content = one_sheet([["a"]])
    buf = io.BytesIO(content)
    with zipfile.ZipFile(buf, "a") as zf, pytest.warns(UserWarning):
        zf.writestr("xl/workbook.xml", b"<workbook/>")
    _unreadable(buf.getvalue())


def test_parts_outside_the_five_are_never_opened(monkeypatch):
    opened: list[str] = []
    real_open = zipfile.ZipFile.open

    def spy(self, name, *a, **kw):
        opened.append(name.filename if isinstance(name, zipfile.ZipInfo) else name)
        return real_open(self, name, *a, **kw)

    content = replace_part(one_sheet([["a"]]), "xl/vbaProject.bin", b"macro bytes")
    content = replace_part(content, "xl/externalLinks/externalLink1.xml", b"<!DOCTYPE x>")
    monkeypatch.setattr(zipfile.ZipFile, "open", spy)
    read_xlsx(content)
    assert set(opened) == {
        "xl/_rels/workbook.xml.rels",
        "xl/workbook.xml",
        "xl/sharedStrings.xml",
        "xl/styles.xml",
        "xl/worksheets/sheet1.xml",
    }


def test_shared_string_caps(monkeypatch):
    monkeypatch.setattr(xlsx_read, "MAX_SHARED_STRINGS", 3)
    _unreadable(one_sheet([["a", "b", "c", "d", "e"]]))


def test_running_byte_count_stops_a_part_past_the_file_budget():
    content = one_sheet([["Date"], ["01/11/2026"]])
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        info = zf.getinfo("xl/worksheets/sheet1.xml")
        with pytest.raises(AppError) as exc:
            xlsx_read._read_part(zf, info, xlsx_read._Budget(left=10))
    assert "more data than it declares" in exc.value.message


_NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'


def _sheet(body: str) -> bytes:
    return f"<worksheet {_NS}><sheetData>{body}</sheetData></worksheet>".encode()


@pytest.mark.parametrize(
    "body",
    [
        '<row r="1"><c r="1A"><v>1</v></c></row>',
        '<row r="x"><c r="A1"><v>1</v></c></row>',
        '<row r="0"><c r="A1"><v>1</v></c></row>',
        '<row r="1"><c r="A1" t="s"><v>x</v></c></row>',
        '<row r="1"><c r="A1"><v>1</v></c>',  # not well-formed
    ],
    ids=["bad-ref", "bad-row", "row-zero", "bad-shared-index", "broken-xml"],
)
def test_damaged_worksheet(body):
    _unreadable(replace_part(one_sheet([["a"]]), "xl/worksheets/sheet1.xml", _sheet(body)))


def test_cells_without_references_rich_text_and_odd_styles():
    content = one_sheet([["a"]])
    sst = (
        f"<sst {_NS}><si><r><t>Rich </t></r><r><t>text</t></r><rPh><t>skip</t></rPh></si></sst>"
    ).encode()
    styles = f'<styleSheet {_NS}><cellXfs><xf numFmtId="x"/><xf/></cellXfs></styleSheet>'.encode()
    body = '<row><c t="s"><v>0</v></c><c s="x"><v>5</v></c></row><row><c><v>6</v></c></row>'
    content = replace_part(content, "xl/sharedStrings.xml", sst)
    content = replace_part(content, "xl/styles.xml", styles)
    content = replace_part(content, "xl/worksheets/sheet1.xml", _sheet(body))
    grid = read_xlsx(content)
    assert [r.number for r in grid.rows] == [1, 2]
    assert grid.rows[0].texts() == ["Rich text", "5"] and not grid.rows[0].cells[1].date_style


def test_workbook_without_shared_strings_or_styles():
    content = one_sheet([[Inline("only inline"), 5]])
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        parts = {
            i.filename: zf.read(i)
            for i in zf.infolist()
            if i.filename not in ("xl/sharedStrings.xml", "xl/styles.xml")
        }
    assert read_xlsx(zip_parts(parts)).rows[0].texts() == ["only inline", "5"]


def test_workbook_with_no_sheets_or_a_missing_sheet_part():
    content = one_sheet([["a"]])
    no_sheets = f"<workbook {_NS}><sheets/></workbook>".encode()
    _unreadable(replace_part(content, "xl/workbook.xml", no_sheets))
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        parts = {i.filename: zf.read(i) for i in zf.infolist() if "worksheets" not in i.filename}
    _unreadable(zip_parts(parts))


def test_part_bigger_than_the_per_part_cap(monkeypatch):
    monkeypatch.setattr(xlsx_read, "MAX_PART_UNZIPPED", 50)
    _unreadable(one_sheet([["a" * 200]]))


def test_encrypted_zip_entry_is_refused():
    content = bytearray(one_sheet([["a"]]))
    # Set the "encrypted" general-purpose bit on every central directory entry.
    i = 0
    while (i := content.find(b"PK\x01\x02", i)) != -1:
        content[i + 8] |= 0x1
        i += 4
    _unreadable(bytes(content))


def test_delimiter_sniff_sees_a_small_bounded_sample():
    # One 9,000-character line of quotes and delimiters: the sniffer must not chew on all of it.
    hostile = '"' + ('a",;"' * 1800)
    lines = ["Date;Narration;Amount", "01/11/2026;x;5", hostile]
    with pytest.raises(AppError) as exc:  # refused for its width, promptly
        read_csv(csv_bytes(lines))
    assert _code(exc) == "IMPORT_UNREADABLE"
    assert read_csv(csv_bytes(lines[:2])).rows[1].texts() == ["01/11/2026", "x", "5"]


# ---- review fixes: memory amplification, sheet count, truncated numbers ----------------------


def test_millions_of_empty_cells_are_refused_at_column_51_not_walked():
    # Empty <c/> cells used to be skipped before the width check. Now column 51 refuses at once.
    # (Called on the part's bytes: inside a zip this repetitive part also trips the ratio check;
    # the review's case is a part just under 100:1.)
    body = '<row r="1">' + "<c/>" * 200_000 + "</row>"
    with pytest.raises(AppError) as exc:
        xlsx_read._sheet_rows(_sheet(body), [], set())
    assert "columns" in exc.value.message


def test_element_count_is_capped_in_every_part(monkeypatch):
    monkeypatch.setattr(xlsx_read, "MAX_XML_ELEMENTS", 50)
    junk = "<x/>" * 60
    for part, xml in [
        ("xl/workbook.xml", f"<workbook {_NS}>{junk}</workbook>"),
        ("xl/styles.xml", f"<styleSheet {_NS}>{junk}</styleSheet>"),
        ("xl/sharedStrings.xml", f"<sst {_NS}>{junk}</sst>"),
        ("xl/worksheets/sheet1.xml", f"<worksheet {_NS}>{junk}<sheetData/></worksheet>"),
    ]:
        error = _unreadable(replace_part(one_sheet([["a"]]), part, xml.encode()))
        assert "far more entries" in error.message


def test_memory_stays_flat_on_a_part_of_many_repeated_cells():
    """A 25 MB-class part of tiny elements used to be held whole (0.5-1 GB per request). Every
    finished element is now detached, so the peak is a small multiple of the part's bytes."""
    import tracemalloc

    body = '<row r="1">' + '<c r="A1"/>' * 300_000 + "</row>"  # about 3.3 MB of XML
    part = _sheet(body)
    tracemalloc.start()
    try:
        xlsx_read._sheet_rows(part, [], set())
        _current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert peak < len(part), peak  # about 0.8 MB here; a kept tree of 300k elements is about 114 MB


def test_more_than_50_sheets_are_refused():
    content = build_xlsx(
        Book([SheetSpec(f"S{i}", [["a"]]) for i in range(xlsx_read.MAX_SHEETS + 1)])
    )
    error = _unreadable(content)
    assert "more than 50 sheets" in error.message


def test_many_sheet_entries_pointing_at_one_part_read_it_once(monkeypatch):
    content = one_sheet([])  # an empty sheet: every candidate would be tried
    sheets = "".join(f'<sheet name="S{i}" sheetId="{i + 1}" r:id="rId1"/>' for i in range(40))
    workbook = (
        f'<workbook {_NS} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/'
        f'relationships"><sheets>{sheets}</sheets></workbook>'
    )
    content = replace_part(content, "xl/workbook.xml", workbook.encode())
    opened: list[str] = []
    real_open = zipfile.ZipFile.open

    def spy(self, name, *a, **kw):
        opened.append(name.filename if isinstance(name, zipfile.ZipInfo) else name)
        return real_open(self, name, *a, **kw)

    monkeypatch.setattr(zipfile.ZipFile, "open", spy)
    grid = read_xlsx(content)
    assert len(grid.sheets) == 40 and grid.rows == []
    assert opened.count("xl/worksheets/sheet1.xml") == 1


def test_long_numbers_are_kept_whole_not_truncated():
    number = "5." + "0" * 40 + "E+10"
    content = replace_part(
        one_sheet([["a"]]),
        "xl/worksheets/sheet1.xml",
        _sheet(f'<row r="1"><c r="A1"><v>{number}</v></c></row>'),
    )
    cell = read_xlsx(content).rows[0].cells[0]
    assert cell.number == number and cell.text == number


def test_a_kept_cell_or_string_cannot_hold_many_children():
    # <c> and <si> are held whole until they end, so their subtree is capped.
    cell = (
        '<row r="1"><c r="A1"><v>1</v>'
        + "<x/>" * (xlsx_read.MAX_KEPT_DESCENDANTS + 1)
        + "</c></row>"
    )
    with pytest.raises(AppError) as exc:
        xlsx_read._sheet_rows(_sheet(cell), [], set())
    assert "far larger" in exc.value.message
    runs = "".join(f"<r><t>w{i} </t></r>" for i in range(1000))  # 2,000 descendants: fine
    sst = f"<sst {_NS}><si>{runs}</si></sst>".encode()
    grid = read_xlsx(replace_part(one_sheet([["a"]]), "xl/sharedStrings.xml", sst))
    assert grid.rows[0].texts()[0].startswith("w0 w1 ")


def _notes_then_statements(n: int) -> bytes:
    sheets = [SheetSpec("Notes", [["Exported from online banking"]])]
    sheets += [SheetSpec(f"S{i}", [["Date", "Amount"], ["01/11/2026", "5"]]) for i in range(n)]
    return build_xlsx(Book(sheets))


def test_prefer_picks_a_later_sheet_in_one_parse(monkeypatch):
    content = _notes_then_statements(3)
    opened: list[str] = []
    real_open = zipfile.ZipFile.open

    def spy(self, name, *a, **kw):
        opened.append(name.filename if isinstance(name, zipfile.ZipInfo) else name)
        return real_open(self, name, *a, **kw)

    monkeypatch.setattr(zipfile.ZipFile, "open", spy)
    grid = read_xlsx(content, prefer=lambda g: g.sheet == "S1")
    assert grid.sheet == "S1"
    # Shared strings and the workbook are read once: no per-sheet re-parse (security review #289).
    assert opened.count("xl/workbook.xml") == 1
    assert opened.count("xl/sharedStrings.xml") <= 1
    assert "xl/worksheets/sheet4.xml" not in opened  # stops at the first accepted sheet


def test_prefer_falls_back_to_the_usual_sheet_and_ignores_a_named_sheet():
    content = _notes_then_statements(2)
    assert read_xlsx(content, prefer=lambda g: False).sheet == "Notes"
    assert read_xlsx(content, sheet="S1", prefer=lambda g: g.sheet == "S0").sheet == "S1"


def test_prefer_shares_one_decompression_budget(monkeypatch):
    content = _notes_then_statements(5)
    budgets: list[object] = []
    real = xlsx_read._Budget

    def counting():
        budgets.append(real())
        return budgets[-1]

    monkeypatch.setattr(xlsx_read, "_Budget", counting)
    seen: list[str] = []
    grid = read_xlsx(content, prefer=lambda g: seen.append(g.sheet) or False)
    assert grid.sheet == "Notes"
    assert seen == ["Notes", "S0", "S1", "S2", "S3", "S4"]  # every visible sheet tried...
    assert len(budgets) == 1  # ...under one budget, in one parse


def test_prefer_search_stops_at_a_damaged_later_sheet():
    content = _notes_then_statements(2)
    content = replace_part(content, "xl/worksheets/sheet2.xml", b"<not xml")
    grid = read_xlsx(content, prefer=lambda g: g.sheet == "S1")
    assert grid.sheet == "Notes"  # the search ends; the upload is not failed
