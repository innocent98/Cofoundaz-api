"""finance spreadsheet import: batches, remembered layouts, ledger link

Revision ID: 0118_finance_imports
Revises: 0117_ledger_amount_bigint
Create Date: 2026-12-18

Finance spreadsheet import, slice API IMP-B (design `2026-12-17-finance-spreadsheet-import-design.md`,
section 10):

  - finance_import_profiles: remembered column layouts, one per (workspace, header fingerprint)
  - finance_import_batches: one row per uploaded file, kept after the file and rows are gone
  - transactions.import_batch_id: the batch a `spreadsheet` row came from (undo removes these)
  - uq_transactions_startup_sheet_ref: (startup_id, external_ref) unique for `spreadsheet` rows,
    so re-uploading a statement adds nothing

The new `spreadsheet` source needs no DDL: transactions.source is a VARCHAR(12) with no CHECK.
The downgrade drops everything above. Imported ledger rows stay (as rows of an unknown source)
unless they are removed first; the downgrade does not delete ledger data.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "0118_finance_imports"
down_revision = "0117_ledger_amount_bigint"
branch_labels = None
depends_on = None


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    ]


def upgrade() -> None:
    op.create_table(
        "finance_import_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "startup_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("startups.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("label", sa.String(80), nullable=False),
        sa.Column("mapping", postgresql.JSONB(), nullable=False),
        sa.Column("account_label", sa.String(80), nullable=True),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=False),
        *_timestamps(),
        sa.UniqueConstraint("startup_id", "fingerprint", name="uq_finance_import_profiles_layout"),
    )
    op.create_table(
        "finance_import_batches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "startup_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("startups.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("filename", sa.String(200), nullable=False),
        sa.Column("file_kind", sa.String(4), nullable=False),
        sa.Column("file_sha256", sa.String(64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("storage_key", sa.String(300), nullable=True),
        sa.Column("scan_status", sa.String(12), nullable=False),
        sa.Column("sheets", postgresql.JSONB(), nullable=True),
        sa.Column("sheet_name", sa.String(100), nullable=True),
        sa.Column("header_row", sa.Integer(), nullable=True),
        sa.Column("mapping", postgresql.JSONB(), nullable=True),
        sa.Column("overrides", postgresql.JSONB(), nullable=False),
        sa.Column("account_label", sa.String(80), nullable=True),
        sa.Column(
            "profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("finance_import_profiles.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("summary", postgresql.JSONB(), nullable=True),
        sa.Column("date_from", sa.Date(), nullable=True),
        sa.Column("date_to", sa.Date(), nullable=True),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("undo_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("undone_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "undone_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        *_timestamps(),
    )
    op.create_index(
        "ix_finance_import_batches_startup_created",
        "finance_import_batches",
        ["startup_id", "created_at", "id"],
    )
    op.add_column(
        "transactions",
        sa.Column(
            "import_batch_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("finance_import_batches.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_transactions_import_batch_id", "transactions", ["import_batch_id"])
    op.create_index(
        "uq_transactions_startup_sheet_ref",
        "transactions",
        ["startup_id", "external_ref"],
        unique=True,
        postgresql_where=sa.text("source = 'spreadsheet'"),
    )


def downgrade() -> None:
    op.drop_index("uq_transactions_startup_sheet_ref", table_name="transactions")
    op.drop_index("ix_transactions_import_batch_id", table_name="transactions")
    op.drop_column("transactions", "import_batch_id")
    op.drop_index(
        "ix_finance_import_batches_startup_created", table_name="finance_import_batches"
    )
    op.drop_table("finance_import_batches")
    op.drop_table("finance_import_profiles")
