"""Finance spreadsheet import: upload batches and remembered layouts (design
`2026-12-17-finance-spreadsheet-import-design.md`, section 10)."""

import enum
import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDMixin


class ImportBatchStatus(enum.StrEnum):
    draft = "draft"
    imported = "imported"
    undone = "undone"
    expired = "expired"


class FinanceImportBatch(UUIDMixin, TimestampMixin, Base):
    """One uploaded file and what became of it. The row outlives the file and the ledger rows."""

    __tablename__ = "finance_import_batches"

    startup_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("startups.id", ondelete="CASCADE"), nullable=False
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="draft")
    filename: Mapped[str] = mapped_column(String(200), nullable=False)
    file_kind: Mapped[str] = mapped_column(String(4), nullable=False)
    file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    # Null once the stored file is deleted (discard, expiry, undo, or the undo window ending).
    storage_key: Mapped[str | None] = mapped_column(String(300), nullable=True)
    scan_status: Mapped[str] = mapped_column(String(12), nullable=False)
    sheets: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    sheet_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    header_row: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mapping: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    overrides: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    account_label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    profile_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("finance_import_profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    date_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    date_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    imported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    undo_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    undone_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    undone_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    __table_args__ = (
        Index("ix_finance_import_batches_startup_created", "startup_id", "created_at", "id"),
    )


class FinanceImportProfile(UUIDMixin, TimestampMixin, Base):
    """A remembered column layout (D-FIN-IMP-2), keyed by the header row's fingerprint."""

    __tablename__ = "finance_import_profiles"

    startup_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("startups.id", ondelete="CASCADE"), nullable=False
    )
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    mapping: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    account_label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    last_used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("startup_id", "fingerprint", name="uq_finance_import_profiles_layout"),
    )
