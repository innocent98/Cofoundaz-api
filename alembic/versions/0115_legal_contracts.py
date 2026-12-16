"""legal contracts and contract reviews

Revision ID: 0115_legal_contracts
Revises: 0113_legal_advisor_requests
Create Date: 2026-12-16

Module 13 (Legal & Compliance) slice 3, API L3-B (design `2026-12-16-legal-slice3-design.md` §6):
two new tables and one new nullable column.

  - contracts (+ ck_contracts_target, ck_contracts_source, ck_contracts_status,
    + ix_contracts_document_id, + ix_contracts_file_id, + ix_contracts_startup_created) - a
    contract the founder is reviewing before signing. Its text is a `documents` row OR a
    `document_files` row, never both (the same CHECK as `advisor_requests`), both ON DELETE
    CASCADE so a contract never outlives what it points at once Documents hard-deletes it.
  - contract_reviews (+ uq_contract_reviews_contract_sha, + ck_contract_reviews_status,
    + ix_contract_reviews_startup_id, + ix_contract_reviews_contract_created) - one AI review
    of one contract's text. The unique key stops the same text being paid for twice.
  - advisor_requests.contract_id (+ ix_advisor_requests_contract_id, FK SET NULL) - the contract
    a request is about (D-LEG-25), put here rather than in a later 0116 as the design recommends.

`contracts.advisor_request_id` and `advisor_requests.contract_id` point at each other, so the
second FK is added after both tables exist and dropped first on downgrade.

Numbered 0115 and chained after 0113, which is the head (0113 itself was re-chained after 0114).
Adding a nullable column with no default to `advisor_requests` is a metadata-only change.

A downgrade drops both tables and the column, and is lossy: every contract and its AI reviews go.
The documents and files they pointed at are Documents rows and are NOT removed by it.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "0115_legal_contracts"
down_revision = "0113_legal_advisor_requests"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "contracts",
        sa.Column("startup_id", sa.UUID(), nullable=False),
        sa.Column("document_id", sa.UUID(), nullable=True),
        sa.Column("file_id", sa.UUID(), nullable=True),
        sa.Column("source", sa.String(length=12), nullable=False),
        sa.Column("template_key", sa.String(length=50), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("counterparty", sa.String(length=200), nullable=True),
        sa.Column("contract_type", sa.String(length=20), nullable=True),
        sa.Column("status", sa.String(length=12), server_default="open", nullable=False),
        sa.Column("advisor_request_id", sa.UUID(), nullable=True),
        sa.Column("accepted_by", sa.UUID(), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.UUID(), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(document_id IS NOT NULL) <> (file_id IS NOT NULL)", name=op.f("ck_contracts_target")
        ),
        sa.CheckConstraint(
            "source IN ('template', 'upload', 'library')", name=op.f("ck_contracts_source")
        ),
        sa.CheckConstraint(
            "status IN ('open', 'accepted', 'archived')", name=op.f("ck_contracts_status")
        ),
        sa.ForeignKeyConstraint(
            ["accepted_by"],
            ["users.id"],
            name=op.f("fk_contracts_accepted_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["advisor_request_id"],
            ["advisor_requests.id"],
            name=op.f("fk_contracts_advisor_request_id_advisor_requests"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_contracts_created_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name=op.f("fk_contracts_document_id_documents"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["file_id"],
            ["document_files.id"],
            name=op.f("fk_contracts_file_id_document_files"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["startup_id"],
            ["startups.id"],
            name=op.f("fk_contracts_startup_id_startups"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_contracts")),
    )
    op.create_index(op.f("ix_contracts_document_id"), "contracts", ["document_id"], unique=False)
    op.create_index(op.f("ix_contracts_file_id"), "contracts", ["file_id"], unique=False)
    op.create_index(
        "ix_contracts_startup_created", "contracts", ["startup_id", "created_at"], unique=False
    )

    op.create_table(
        "contract_reviews",
        sa.Column("startup_id", sa.UUID(), nullable=False),
        sa.Column("contract_id", sa.UUID(), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("document_version", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="queued", nullable=False),
        sa.Column("error", sa.String(length=60), nullable=True),
        sa.Column("overview", sa.Text(), nullable=True),
        sa.Column("governing_law", sa.String(length=200), nullable=True),
        sa.Column("findings", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("counts", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("extracted_text", sa.Text(), nullable=False),
        sa.Column("char_count", sa.Integer(), nullable=False),
        sa.Column("job_id", sa.UUID(), nullable=True),
        sa.Column("created_by", sa.UUID(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'ready', 'failed', 'skipped_budget')",
            name=op.f("ck_contract_reviews_status"),
        ),
        sa.ForeignKeyConstraint(
            ["contract_id"],
            ["contracts.id"],
            name=op.f("fk_contract_reviews_contract_id_contracts"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_contract_reviews_created_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["startup_id"],
            ["startups.id"],
            name=op.f("fk_contract_reviews_startup_id_startups"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_contract_reviews")),
        sa.UniqueConstraint(
            "contract_id", "content_sha256", name="uq_contract_reviews_contract_sha"
        ),
    )
    op.create_index(
        op.f("ix_contract_reviews_startup_id"), "contract_reviews", ["startup_id"], unique=False
    )
    op.create_index(
        "ix_contract_reviews_contract_created",
        "contract_reviews",
        ["contract_id", "created_at"],
        unique=False,
    )

    op.add_column("advisor_requests", sa.Column("contract_id", sa.UUID(), nullable=True))
    op.create_index(
        op.f("ix_advisor_requests_contract_id"), "advisor_requests", ["contract_id"], unique=False
    )
    op.create_foreign_key(
        "fk_advisor_requests_contract_id_contracts",
        "advisor_requests",
        "contracts",
        ["contract_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_advisor_requests_contract_id_contracts", "advisor_requests", type_="foreignkey"
    )
    op.drop_index(op.f("ix_advisor_requests_contract_id"), table_name="advisor_requests")
    op.drop_column("advisor_requests", "contract_id")
    op.drop_index("ix_contract_reviews_contract_created", table_name="contract_reviews")
    op.drop_index(op.f("ix_contract_reviews_startup_id"), table_name="contract_reviews")
    op.drop_table("contract_reviews")
    op.drop_index("ix_contracts_startup_created", table_name="contracts")
    op.drop_index(op.f("ix_contracts_file_id"), table_name="contracts")
    op.drop_index(op.f("ix_contracts_document_id"), table_name="contracts")
    op.drop_table("contracts")
