import datetime as dt
import uuid

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.money import LEDGER_MAX_MINOR
from app.schemas.finance_rules import ngn_only, tidy_category


# `dt.` alias: see app/schemas/finance.py (Py3.14 deferred-annotation shadowing).
class ExpenseCreate(BaseModel):
    vendor: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=120)
    expense_date: dt.date
    amount_minor: int = Field(gt=0, le=LEDGER_MAX_MINOR)
    currency: str = Field(default="NGN", min_length=1, max_length=3)
    recurring: bool = False
    notes: str | None = None

    @field_validator("currency")
    @classmethod
    def _currency(cls, v: str) -> str:
        return str(ngn_only(v))

    @field_validator("category")
    @classmethod
    def _category(cls, v: str) -> str:
        cleaned = tidy_category(v)
        if cleaned is None:
            raise ValueError("category may not be blank")
        return cleaned


class ExpenseUpdate(BaseModel):
    vendor: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, min_length=1, max_length=120)
    expense_date: dt.date | None = None
    amount_minor: int | None = Field(default=None, gt=0, le=LEDGER_MAX_MINOR)
    currency: str | None = Field(default=None, min_length=1, max_length=3)
    recurring: bool | None = None
    notes: str | None = None

    @field_validator("currency")
    @classmethod
    def _currency(cls, v: str | None) -> str | None:
        return ngn_only(v)

    @field_validator("category")
    @classmethod
    def _category(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = tidy_category(v)
        if cleaned is None:
            raise ValueError("category may not be blank")
        return cleaned

    @model_validator(mode="after")
    def _no_explicit_null_on_required(self) -> "ExpenseUpdate":
        # Only `notes` is nullable on the row; an explicit null for any other field would hit a
        # NOT NULL violation at flush (500). Reject it here as a 422 instead. Omitting a field is
        # still fine (partial update) — this only fires when the field was explicitly sent as null.
        for name in ("vendor", "category", "expense_date", "amount_minor", "currency", "recurring"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} may not be null")
        return self


class ExpenseResponse(BaseModel):
    id: uuid.UUID
    vendor: str
    category: str
    expense_date: dt.date
    amount_minor: int
    currency: str
    recurring: bool
    notes: str | None
    has_receipt: bool
    # The API route that returns a short-lived signed link, never a storage URL or path.
    receipt_url: str | None
    transaction_id: uuid.UUID | None
    created_by: uuid.UUID | None
    created_at: dt.datetime
    updated_at: dt.datetime


class CategorySummaryRow(BaseModel):
    category: str
    total_minor: int
    percent: float


class CategorySummary(BaseModel):
    month: str
    currency: str
    total_minor: int
    rows: list[CategorySummaryRow]
