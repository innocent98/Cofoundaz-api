"""Header detection, mapping suggestion and row parsing (design 3, 4.1, 4.4, 14), on bank-shaped
fixtures built by the suite (no real statements)."""

from dataclasses import replace
from datetime import date

import pytest

from app.core.errors import AppError
from app.services.finance.sheet_import.cells import MAX_DATA_ROWS, Cell, Grid, Row
from app.services.finance.sheet_import.csv_read import read_csv
from app.services.finance.sheet_import.header import (
    detect_header,
    fingerprint,
    role_of,
    suggest_mapping,
)
from app.services.finance.sheet_import.rows import Mapping, parse_rows, validate_mapping
from app.services.finance.xlsx_read import read_xlsx
from tests.services.finance.sheet_helpers import (
    GTB_HEADER,
    GTB_TITLE,
    Book,
    Date,
    Formula,
    SheetSpec,
    build_xlsx,
    csv_bytes,
    one_sheet,
)

TODAY = date(2026, 12, 17)


def _grid(rows: list[list[str]]) -> Grid:
    return Grid(
        kind="csv",
        rows=[Row(i + 1, tuple(Cell(text=t) for t in r)) for i, r in enumerate(rows)],
        width=max(len(r) for r in rows),
    )


def _mapping(grid: Grid, **over) -> Mapping:
    header = detect_header(grid, today=TODAY)
    assert header is not None
    hdr = next(r for r in grid.rows if r.number == header).texts()
    fields = dict(suggest_mapping(hdr).as_mapping_fields())
    fields.update(over)
    return Mapping(header_row=header, **fields)  # type: ignore[arg-type]


def _ok(result):
    return [r for r in result.rows if r.status == "ok"]


# ---- header words ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "role"),
    [("Trans. Date", "date"), ("TXN DATE", "date"), ("Value Date", "date"),
     ("Narration", "description"), ("Transaction Details", "description"),
     ("Debit", "out"), ("Withdrawals", "out"), ("DR", "out"), ("Debit (NGN)", "out"),
     ("Credit", "in"), ("Lodgements", "in"), ("Credit - Naira", "in"),
     ("Amount (₦)", "amount"), ("Amount NGN", "amount"), ("DR/CR", "type"), ("D/C", "type"),
     ("Ref No.", "reference"), ("Session ID", "reference"), ("Account Head", "category"),
     ("Ledger Balance", "balance"), ("Running Balance", "balance"), ("Comments", None), ("", None)],
)  # fmt: skip
def test_header_roles(text, role):
    assert role_of(text) == role


def test_fingerprint_folds_case_punctuation_and_trailing_blanks():
    assert fingerprint(["Trans. Date", "Narration", ""]) == fingerprint(["TRANS DATE", "narration"])
    assert fingerprint(["Date", "Narration"]) != fingerprint(["Narration", "Date"])


# ---- GTBank-style XLSX: title rows, split debit/credit, repeated headers, value date ---------


def _gtb_rows() -> list[list[object]]:
    return [
        *GTB_TITLE,
        [],
        GTB_HEADER,
        ["01-Nov-2026", "S12345", "POS PURCHASE SHOPRITE", "01-Nov-2026", "12,500.00", "", "4,302,110.20"],
        ["02-Nov-2026", "T00001", "TRANSFER FROM ACME LTD", "03-Nov-2026", "", "1,500,000.00", "5,802,110.20"],
        ["", "", "INVOICE 0042 BALANCE", "", "", "", ""],  # wrapped narration
        GTB_HEADER,  # repeated per page by a PDF-to-Excel export
        ["05-Nov-2026", "", "SMS ALERT CHARGES", "05-Nov-2026", "0.00", "", "5,802,110.20"],
        ["06-Nov-2026", "", "Opening Balance", "", "", "", "1.00"],
        ["", "", "Total", "", "12,500.00", "1,500,000.00", ""],
        ["07-Nov-2026", "C1", "NIP/ADA/RENT", "07-Nov-2026", "500,000.00", "500,000.00", ""],
        ["08-Nov-2026", "", "", "08-Nov-2026", "100.00", "", ""],
        ["09-Nov-2026", "", "USD CARD", "", "$40.00", "", ""],
        ["10-Nov-2026", "", "SEED ROUND", "", "", "50,000,000.00", ""],
    ]  # fmt: skip


def test_gtbank_style_xlsx_end_to_end():
    grid = read_xlsx(one_sheet(_gtb_rows()))
    header = detect_header(grid, today=TODAY)
    assert header == 5  # rows 1-3 title, row 4 blank (absent), row 5 header
    s = suggest_mapping(GTB_HEADER)
    assert (s.date_column, s.description_column, s.reference_column) == (0, 2, 1)
    assert (s.amount_mode, s.in_column, s.out_column, s.balance_column) == ("split", 5, 4, 6)

    result = parse_rows(grid, _mapping(grid), today=TODAY)
    by_row = {r.row: r for r in result.rows}
    shoprite = by_row[6].parsed
    assert shoprite is not None
    assert (shoprite.date, shoprite.amount_minor, shoprite.direction) == (
        date(2026, 11, 1), 1_250_000, "out",
    )  # fmt: skip
    assert shoprite.description == "POS PURCHASE SHOPRITE (Ref: S12345)"
    assert shoprite.description_base == "POS PURCHASE SHOPRITE"
    acme = by_row[7].parsed
    assert acme is not None and acme.direction == "in" and acme.amount_minor == 150_000_000
    assert acme.description == "TRANSFER FROM ACME LTD INVOICE 0042 BALANCE (Ref: T00001)"
    assert 8 not in by_row  # folded into row 7
    assert by_row[9].reason.code == "repeated_header" and by_row[9].status == "skipped"
    assert by_row[10].reason.code == "zero" and by_row[10].status == "skipped"
    assert by_row[11].reason.code == "summary"
    assert by_row[12].reason.code == "summary"  # amount with no date
    assert by_row[13].reason.code == "both_sides" and by_row[13].status == "error"
    assert by_row[14].reason.code == "description"
    assert by_row[15].reason.code == "currency"
    raise_ = by_row[16].parsed
    assert raise_ is not None and raise_.amount_minor == 5_000_000_000  # above the old cap
    assert by_row[6].raw[2] == "POS PURCHASE SHOPRITE"
    assert result.header == GTB_HEADER


def test_value_date_can_be_chosen_instead():
    grid = read_xlsx(one_sheet(_gtb_rows()))
    result = parse_rows(grid, _mapping(grid, date_column=3), today=TODAY)
    acme = next(r for r in result.rows if r.row == 7).parsed
    assert acme is not None and acme.date == date(2026, 11, 3)


# ---- Access-style CSV: signed amount, dd-MMM-yy ---------------------------------------------


def test_access_style_signed_csv():
    content = csv_bytes(
        [
            "Txn Date,Description,Amount,Balance",
            "01-Nov-26,AIRTIME MTN,-1000.00,9000.00",
            "02-Nov-26,SALARY CREDIT,250000.00,259000.00",
            "03-Nov-26,REVERSAL,(500.00),258500.00",
            "04-Nov-26,CARD 5000-,5000-,253500.00",
        ]
    )
    grid = read_csv(content)
    mapping = _mapping(grid)
    assert mapping.amount_mode == "signed" and mapping.amount_column == 2
    rows = _ok(parse_rows(grid, mapping, today=TODAY))
    assert [(r.parsed.direction, r.parsed.amount_minor) for r in rows] == [
        ("out", 100_000), ("in", 25_000_000), ("out", 50_000), ("out", 500_000),
    ]  # fmt: skip

    flipped = _ok(parse_rows(grid, replace(mapping, positive_is="out"), today=TODAY))
    assert [r.parsed.direction for r in flipped] == ["in", "out", "in", "in"]


# ---- Zenith-style CSV: amount + DR/CR column, month-first dates -----------------------------


def test_zenith_style_typed_csv_and_month_first_vote():
    content = csv_bytes(
        [
            "Date Posted;Narration;Amount;DR/CR",
            "11/13/2026;POS;5,000.00;DR",
            "11/14/2026;TRANSFER IN;20,000.00;CR",
            "11/15/2026;ODD;20.00;X",
            "11/16/2026;SUFFIX WINS;3,000.00 CR;DR",
        ]
    )
    grid = read_csv(content)
    mapping = _mapping(grid)
    assert (mapping.amount_mode, mapping.type_column) == ("typed", 3)
    result = parse_rows(grid, mapping, today=TODAY)
    assert result.date_order.order == "mdy" and result.date_order.decided
    statuses = [(r.status, r.parsed and r.parsed.direction) for r in result.rows]
    assert statuses == [("ok", "out"), ("ok", "in"), ("error", None), ("ok", "in")]
    assert result.rows[0].parsed.date == date(2026, 11, 13)
    assert result.rows[2].reason.code == "type"


def test_undecided_column_reads_day_first_and_can_be_switched():
    grid = _grid(
        [["Date", "Narration", "Amount"], ["03/04/2026", "A", "5"], ["05/06/2026", "B", "6"]]
    )
    result = parse_rows(grid, _mapping(grid), today=TODAY)
    assert not result.date_order.decided and result.date_order.order == "dmy"
    assert _ok(result)[0].parsed.date == date(2026, 4, 3)
    switched = parse_rows(grid, _mapping(grid, date_order="mdy"), today=TODAY)
    assert _ok(switched)[0].parsed.date == date(2026, 3, 4)


def test_mixed_date_column_rows_are_errors():
    grid = _grid(
        [["Date", "Narration", "Amount"], ["17/04/2026", "A", "5"], ["04/18/2026", "B", "6"]]
    )
    result = parse_rows(grid, _mapping(grid), today=TODAY)
    assert result.date_order.mixed
    assert [r.reason.code for r in result.rows] == ["date_order", "date_order"]


# ---- Excel serial dates, 1904 workbooks, formulas -------------------------------------------


def test_excel_serial_xlsx():
    grid = read_xlsx(one_sheet([["Date", "Narration", "Amount"], [Date(46008), "X", -1234.5]]))
    row = _ok(parse_rows(grid, _mapping(grid), today=TODAY))[0].parsed
    assert (row.date, row.amount_minor, row.direction) == (date(2025, 12, 17), 123_450, "out")


def test_1904_xlsx():
    content = build_xlsx(
        Book(
            [SheetSpec("S", [["Date", "Narration", "Amount"], [Date(44546), "X", 5]])],
            date1904=True,
        )
    )
    grid = read_xlsx(content)
    assert _ok(parse_rows(grid, _mapping(grid), today=TODAY))[0].parsed.date == date(2025, 12, 17)


def test_formula_sheet_with_and_without_cached_values():
    grid = read_xlsx(
        one_sheet(
            [
                ["Date", "Narration", "Amount"],
                ["01/11/2026", "CACHED", Formula("B1*2", "-2500")],
                ["02/11/2026", "NEVER OPENED", Formula("B2*2")],
            ]
        )
    )
    result = parse_rows(grid, _mapping(grid), today=TODAY)
    cached, uncached = result.rows
    assert cached.status == "ok" and cached.parsed.amount_minor == 250_000
    assert uncached.status == "error" and uncached.reason.code == "amount_missing"
    assert [w.code for w in uncached.warnings] == ["formula_no_value"]
    assert "open and save the file in Excel" in uncached.warnings[0].text


# ---- skip rules, descriptions ---------------------------------------------------------------


def test_empty_rows_are_counted_not_shown():
    grid = _grid(
        [
            ["Date", "Narration", "Amount", "Note"],
            ["", "", "", "only a note"],
            ["01/11/2026", "A", "5", ""],
        ]
    )
    result = parse_rows(grid, _mapping(grid), today=TODAY)
    assert result.empty_rows == 1 and [r.row for r in result.rows] == [3]


def test_long_descriptions_are_cut_with_the_reference_inside_300():
    grid = _grid(
        [
            ["Date", "Narration", "Amount", "Reference"],
            ["01/11/2026", "  A   B " + "x" * 400, "5", "R-1"],
        ]
    )
    parsed = _ok(parse_rows(grid, _mapping(grid), today=TODAY))[0].parsed
    assert len(parsed.description) == 300 and parsed.description.endswith(" (Ref: R-1)")
    assert parsed.description.startswith("A B xxx")


def test_spreadsheet_text_stays_text():
    grid = _grid([["Date", "Narration", "Amount"], ["01/11/2026", '=HYPERLINK("http://x")', "5"]])
    assert (
        _ok(parse_rows(grid, _mapping(grid), today=TODAY))[0].parsed.description
        == '=HYPERLINK("http://x")'
    )


def test_category_and_account_label():
    grid = _grid(
        [["Date", "Narration", "Amount", "Category"], ["01/11/2026", "AWS", "-5", " Hosting "]]
    )
    parsed = _ok(
        parse_rows(grid, _mapping(grid, account_label="  GTBank   current "), today=TODAY)
    )[0].parsed
    assert parsed.category == "Hosting" and parsed.account_label == "GTBank current"


def test_no_date_row_without_amount_or_previous_row_is_an_error():
    grid = _grid(
        [
            ["Date", "Narration", "Amount"],
            ["01/11/2026", "A", "5"],
            ["01/11/2026", "Total", ""],  # a skipped row: what follows is not a continuation
            ["", "orphan text", ""],
        ]
    )
    result = parse_rows(grid, _mapping(grid), today=TODAY)
    assert result.rows[-1].reason.code == "date_missing" and result.rows[-1].row == 4


# ---- header detection fallbacks and mapping validation --------------------------------------


def test_no_header_found_returns_none_and_raw_head_is_available():
    grid = _grid([["foo", "bar"], ["1", "2"]] * 10)
    assert detect_header(grid, today=TODAY) is None
    assert grid.raw_head()[0] == ["foo", "bar"] and len(grid.raw_head()) == 15


def test_header_needs_a_date_on_the_next_row():
    grid = _grid(
        [
            ["Date", "Narration"],
            ["not a date", "x"],
            ["Date", "Narration", "Amount"],
            ["01/11/2026", "a", "5"],
        ]
    )
    assert detect_header(grid, today=TODAY) == 3


@pytest.mark.parametrize(
    ("over", "field"),
    [
        ({"header_row": 99}, "header_row"),
        ({"date_column": 9}, "date_column"),
        ({"description_column": 0}, "description_column"),
        (
            {"amount_mode": "split", "in_column": None, "out_column": 2, "amount_column": None},
            "in_column",
        ),
        ({"amount_mode": "typed", "type_column": None}, "type_column"),
        ({"amount_mode": "signed", "amount_column": None}, "amount_column"),
        ({"account_label": "x" * 81}, "account_label"),
    ],
)
def test_mapping_invalid(over, field):
    grid = _grid([["Date", "Narration", "Amount"], ["01/11/2026", "a", "5"]])
    mapping = replace(
        Mapping(
            header_row=1, date_column=0, description_column=1, amount_mode="signed", amount_column=2
        ),
        **over,
    )
    with pytest.raises(AppError) as exc:
        validate_mapping(mapping, grid)
    assert exc.value.code == "IMPORT_MAPPING_INVALID"
    assert exc.value.field_errors[0]["field"] == field


def test_data_row_cap():
    grid = _grid(
        [["Date", "Narration", "Amount"]] + [["01/11/2026", "a", "5"]] * (MAX_DATA_ROWS + 1)
    )
    with pytest.raises(AppError) as exc:
        parse_rows(grid, _mapping(grid), today=TODAY)
    assert exc.value.code == "IMPORT_TOO_MANY_ROWS" and exc.value.extra["rows"] == MAX_DATA_ROWS + 1
    ok = _grid([["Date", "Narration", "Amount"]] + [["01/11/2026", "a", "5"]] * MAX_DATA_ROWS)
    assert len(parse_rows(ok, _mapping(ok), today=TODAY).rows) == MAX_DATA_ROWS
