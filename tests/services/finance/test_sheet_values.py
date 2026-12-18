"""Dates and amounts (design 4.2, 4.3): every row of the design's tables."""

from datetime import date
from decimal import Decimal

import pytest

from app.core.money import LEDGER_MAX_MINOR
from app.services.finance.sheet_import.cells import Cell
from app.services.finance.sheet_import.values import (
    AMOUNT_NOT_UNDERSTOOD,
    DATE_LOOKS_WRONG,
    DATE_NOT_UNDERSTOOD,
    DATE_ORDER_MIXED,
    NOT_NAIRA,
    TOO_LARGE,
    TYPE_NOT_UNDERSTOOD,
    Amount,
    DateOrderVote,
    excel_serial,
    parse_amount,
    parse_date,
    parse_text_date,
    parse_type,
    vote_date_order,
)

TODAY = date(2026, 12, 17)
DMY = DateOrderVote("dmy", decided=False, mixed=False)


def _date(cell: Cell, order: DateOrderVote = DMY, date1904: bool = False):
    return parse_date(cell, order=order, date1904=date1904, today=TODAY)


@pytest.mark.parametrize(
    "text",
    ["17/12/2026", "17-12-2026", "17.12.2026", "17/12/26", "17-Dec-26", "17-DEC-2026",
     "17 Dec 2026", "17 December 2026", "Dec 17, 2026", "December 17, 2026", "2026-12-17",
     "2026-12-17T14:32:05", "2026/12/17", "17/12/2026 14:32", "17/12/2026 14:32:05",
     "17/12/2026 02:31 PM", "17-Dec-26 02:31 pm", "17Dec2026"],
)  # fmt: skip
def test_date_shapes_all_read_as_17_december(text):
    assert _date(Cell(text=text)) == date(2026, 12, 17)


def test_day_first_default_and_month_first_switch():
    assert parse_text_date("03/04/2026", "dmy") == date(2026, 4, 3)
    assert parse_text_date("03/04/2026", "mdy") == date(2026, 3, 4)


@pytest.mark.parametrize(
    ("texts", "expected"),
    [
        (["03/04/2026", "05/06/2026"], DateOrderVote("dmy", decided=False, mixed=False)),
        (["03/04/2026", "17/04/2026"], DateOrderVote("dmy", decided=True, mixed=False)),
        (["04/03/2026", "04/17/2026"], DateOrderVote("mdy", decided=True, mixed=False)),
        (["17/04/2026", "04/17/2026"], DateOrderVote("dmy", decided=True, mixed=True)),
        (["2026-04-17", "17-Dec-26"], DateOrderVote("dmy", decided=False, mixed=False)),
    ],
)
def test_column_vote(texts, expected):
    assert vote_date_order(texts) == expected


def test_mixed_column_makes_numeric_dates_errors_but_month_names_still_read():
    mixed = DateOrderVote("dmy", decided=True, mixed=True)
    assert _date(Cell(text="17/04/2026"), mixed) == DATE_ORDER_MIXED
    assert _date(Cell(text="17-Apr-2026"), mixed) == date(2026, 4, 17)


def test_two_digit_years_are_2000s():
    assert parse_text_date("01/02/09", "dmy") == date(2009, 2, 1)


@pytest.mark.parametrize("text", ["1999-12-31", "19/12/2026", "31/02/2026", "13/13/2026", "soon"])
def test_bad_or_out_of_range_dates(text):
    assert _date(Cell(text=text)) in (DATE_LOOKS_WRONG, DATE_NOT_UNDERSTOOD)


def test_sanity_window_is_2000_to_tomorrow():
    assert _date(Cell(text="18/12/2026")) == date(2026, 12, 18)  # today + 1 day
    assert _date(Cell(text="19/12/2026")) == DATE_LOOKS_WRONG
    assert _date(Cell(text="31/12/1999")) == DATE_LOOKS_WRONG


def test_excel_serials_1900_and_1904_drop_the_time():
    assert excel_serial(Decimal("46008"), date1904=False) == date(2025, 12, 17)
    assert excel_serial(Decimal("46008.75"), date1904=False) == date(2025, 12, 17)
    assert excel_serial(Decimal("44546"), date1904=True) == date(2025, 12, 17)
    assert excel_serial(Decimal("0"), date1904=False) is None
    assert _date(Cell(text="46008", number="46008")) == date(2025, 12, 17)
    assert _date(Cell(text="44546", number="44546"), date1904=True) == date(2025, 12, 17)


def test_xlsx_iso_date_cell():
    assert _date(Cell(text="2026-11-01T00:00:00", iso_date="2026-11-01T00:00:00")) == date(
        2026, 11, 1
    )


def test_empty_date_is_none():
    assert _date(Cell(text="  ")) is None


# ---- amounts --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "minor", "negative", "direction"),
    [
        ("5,000.00", 500000, False, None),
        ("₦5,000", 500000, False, None),
        ("NGN 5000", 500000, False, None),
        ("N5,000.50", 500050, False, None),
        ("(5,000.00)", 500000, True, None),
        ("-5000", 500000, True, None),
        ("5000-", 500000, True, None),
        ("5,000.00 CR", 500000, False, "in"),
        ("DR 5,000.00", 500000, False, "out"),
        ("5,000.00 Cr.", 500000, False, "in"),
        ("1\u00a0234\u00a0567.80", 123456780, False, None),
        ("+250", 25000, False, None),
        ("₦-5,000", 500000, True, None),
        ("0", 0, False, None),
        ("0.00", 0, False, None),
    ],
)
def test_amount_text(text, minor, negative, direction):
    assert parse_amount(Cell(text=text)) == Amount(minor, negative, direction)


@pytest.mark.parametrize("text", ["", "  ", "-", "—"])
def test_empty_amount_is_none(text):
    assert parse_amount(Cell(text=text)) is None


@pytest.mark.parametrize("text", ["$100", "USD 100", "€50", "£20", "100 GBP"])
def test_foreign_currency_is_not_in_naira(text):
    assert parse_amount(Cell(text=text)) == NOT_NAIRA


@pytest.mark.parametrize("text", ["12.345", "abc", "1,00,0", "5,0000", "1.2.3", "5 000 x", "NaN"])
def test_amount_not_understood(text):
    assert parse_amount(Cell(text=text)) == AMOUNT_NOT_UNDERSTOOD


def test_xlsx_numbers_round_half_up_to_the_kobo():
    assert parse_amount(Cell(text="1234.5", number="1234.5")) == Amount(123450, False, None)
    assert parse_amount(Cell(text="1.2345E3", number="1.2345E3")) == Amount(123450, False, None)
    assert parse_amount(Cell(text="0.005", number="0.005")) == Amount(1, False, None)
    assert parse_amount(Cell(text="-12.344999", number="-12.344999")) == Amount(1234, True, None)


def test_the_ledger_cap():
    cap_naira = Decimal(LEDGER_MAX_MINOR) / 100
    assert parse_amount(Cell(text=f"{cap_naira}")) == Amount(LEDGER_MAX_MINOR, False, None)
    assert parse_amount(Cell(text=f"{cap_naira + Decimal('0.01')}")) == TOO_LARGE
    assert parse_amount(Cell(text="1E400", number="1E400")) == TOO_LARGE
    # The old 32-bit cap is gone: a NGN 50m row reads.
    assert parse_amount(Cell(text="50,000,000.00")) == Amount(5_000_000_000, False, None)


@pytest.mark.parametrize(
    ("text", "expected"),
    [("D", "out"), ("dr", "out"), ("Debit", "out"), ("W", "out"), ("WITHDRAWAL", "out"),
     ("C", "in"), ("Cr.", "in"), ("CREDIT", "in"), ("L", "in"), ("Lodgement", "in"),
     ("deposit", "in"), ("transfer", TYPE_NOT_UNDERSTOOD), ("", TYPE_NOT_UNDERSTOOD)],
)  # fmt: skip
def test_type_column(text, expected):
    assert parse_type(text) == expected


@pytest.mark.parametrize(
    "number", ["1E999999999", "9" * 31, "1E1000", "-1E999999999", "Infinity", "NaN", "sNaN"]
)
def test_huge_or_non_finite_numbers_are_refused_without_building_them(number):
    assert parse_amount(Cell(text=number, number=number)) in (TOO_LARGE, AMOUNT_NOT_UNDERSTOOD)


def test_huge_text_amount_is_refused_cheaply():
    assert parse_amount(Cell(text="9" * 5000)) == AMOUNT_NOT_UNDERSTOOD
    assert parse_amount(Cell(text="1" + "0" * 29)) == TOO_LARGE  # past Decimal's 28 digits
    assert parse_amount(Cell(text="1" + "0" * 29 + ".50")) == TOO_LARGE
    assert parse_amount(Cell(text="5.000")) == Amount(500, False, None)


def test_a_long_number_is_refused_not_read_as_a_shorter_one():
    number = "5." + "0" * 40 + "E+10"
    assert parse_amount(Cell(text=number, number=number)) == AMOUNT_NOT_UNDERSTOOD


def test_an_import_at_the_cap_stays_exact_in_javascript():
    from app.services.finance.sheet_import.cells import MAX_DATA_ROWS

    assert MAX_DATA_ROWS * LEDGER_MAX_MINOR <= 2**53 - 1
