import uuid
from datetime import date

from sqlalchemy import BigInteger, Date, Enum, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDMixin
from app.db.models.enums import TransactionDirection, TransactionSource


class Transaction(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "transactions"

    startup_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("startups.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    date: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[str] = mapped_column(String(300), nullable=False)
    category: Mapped[str | None] = mapped_column(String(120), nullable=True)
    amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="NGN")
    direction: Mapped[TransactionDirection] = mapped_column(
        # values_callable so the DB stores the enum *value* ("in"/"out"), matching the migration
        # labels and the FE `direction` strings — the member names (inflow/outflow) differ.
        Enum(
            TransactionDirection,
            native_enum=False,
            length=8,
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    source: Mapped[TransactionSource] = mapped_column(
        Enum(
            TransactionSource,
            native_enum=False,
            length=12,
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
        default=TransactionSource.manual,
    )
    external_ref: Mapped[str | None] = mapped_column(String(200), nullable=True)
    connection_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("finance_connections.id", ondelete="SET NULL"),
        nullable=True,
    )
    # The upload a `spreadsheet` row came from; a batch undo removes exactly these rows.
    import_batch_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("finance_import_batches.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    __table_args__ = (
        Index("ix_transactions_startup_date", "startup_id", "date"),
        # Re-uploading the same statement adds nothing (design section 5.1).
        Index(
            "uq_transactions_startup_sheet_ref",
            "startup_id",
            "external_ref",
            unique=True,
            postgresql_where=text("source = 'spreadsheet'"),
        ),
        # Idempotent provider import: one row per (connection, provider reference).
        Index(
            "uq_transactions_connection_ref",
            "connection_id",
            "external_ref",
            unique=True,
            postgresql_where=text("connection_id IS NOT NULL"),
        ),
    )
