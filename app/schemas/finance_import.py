"""Request bodies for the finance spreadsheet import (design section 11)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.services.finance.sheet_import.cells import MAX_COLUMNS, MAX_DATA_ROWS

_Column = Field(default=None, ge=0, lt=MAX_COLUMNS)


class ImportMappingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sheet: str | None = Field(default=None, max_length=100)
    header_row: int = Field(ge=1, le=1_048_576)
    date_column: int = Field(ge=0, lt=MAX_COLUMNS)
    date_order: Literal["dmy", "mdy"] | None = None
    description_column: int = Field(ge=0, lt=MAX_COLUMNS)
    amount_mode: Literal["signed", "split", "typed"]
    amount_column: int | None = _Column
    positive_is: Literal["in", "out"] = "in"
    in_column: int | None = _Column
    out_column: int | None = _Column
    type_column: int | None = _Column
    reference_column: int | None = _Column
    category_column: int | None = _Column
    account_label: str | None = Field(default=None, max_length=80)


class ImportSheetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sheet: str = Field(min_length=1, max_length=100)


class ImportRowsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    include: list[int] = Field(default_factory=list, max_length=MAX_DATA_ROWS)
    exclude: list[int] = Field(default_factory=list, max_length=MAX_DATA_ROWS)


class ImportConfirmIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preview_token: str = Field(min_length=64, max_length=64)
    remember_layout: bool = True
