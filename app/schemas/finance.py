import datetime as dt
import uuid

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.money import LEDGER_MAX_MINOR
from app.db.models.enums import TransactionDirection
from app.schemas.finance_rules import ngn_only, tidy_category


# `dt.` alias: a bare `date` annotation would resolve to the field's own default
# under Python 3.14 deferred annotation evaluation.
class TransactionCreate(BaseModel):
    date: dt.date
    description: str = Field(min_length=1, max_length=300)
    category: str | None = Field(default=None, max_length=120)
    amount_minor: int = Field(gt=0, le=LEDGER_MAX_MINOR)
    currency: str = Field(default="NGN", min_length=1, max_length=3)
    direction: TransactionDirection

    @field_validator("currency")
    @classmethod
    def _currency(cls, v: str) -> str:
        return str(ngn_only(v))

    @field_validator("category")
    @classmethod
    def _category(cls, v: str | None) -> str | None:
        return tidy_category(v)


class TransactionUpdate(BaseModel):
    date: dt.date | None = None
    description: str | None = Field(default=None, min_length=1, max_length=300)
    category: str | None = Field(default=None, max_length=120)
    amount_minor: int | None = Field(default=None, gt=0, le=LEDGER_MAX_MINOR)
    currency: str | None = Field(default=None, min_length=1, max_length=3)
    direction: TransactionDirection | None = None

    @field_validator("currency")
    @classmethod
    def _currency(cls, v: str | None) -> str | None:
        return ngn_only(v)

    @field_validator("category")
    @classmethod
    def _category(cls, v: str | None) -> str | None:
        return tidy_category(v)

    @model_validator(mode="after")
    def _no_explicit_null_on_required(self) -> "TransactionUpdate":
        # Only `category` is nullable on the row; an explicit null for any other field would hit a
        # NOT NULL violation at flush (500). Reject it here as a 422 instead. Omitting a field is
        # still fine (partial update) — this only fires when the field was explicitly sent as null.
        for name in ("date", "description", "amount_minor", "currency", "direction"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} may not be null")
        return self


class TransactionResponse(BaseModel):
    id: uuid.UUID
    date: dt.date
    description: str
    category: str | None
    amount_minor: int
    currency: str
    direction: TransactionDirection
    source: str
    created_at: dt.datetime
    updated_at: dt.datetime


class MonthPoint(BaseModel):
    month: str  # "YYYY-MM"
    inflow: int
    outflow: int
    net: int


class CashFlowResponse(BaseModel):
    cash_on_hand: int
    monthly_burn: int
    monthly_revenue: int
    runway_months: float | None
    runway_low: bool
    currency: str
    by_month: list[MonthPoint]
