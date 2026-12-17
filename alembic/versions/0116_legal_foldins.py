"""legal entity card, compliance item owner and linked documents

Revision ID: 0116_legal_foldins
Revises: 0115_legal_contracts
Create Date: 2026-12-17

Module 13 (Legal & Compliance) slice 3, API L3-D, the slice-1 fold-ins (design
`2026-12-16-legal-slice3-design.md` section 9, D-LEG-31 and D-LEG-32):

  - legal_entities (+ uq_legal_entities_startup_id) - the company's legal entity, one per
    workspace, for the summary card and for template auto-fill.
  - compliance_items.owner_id (+ ix_compliance_items_owner_id, FK users SET NULL) - the member who
    answers for a filing.
  - compliance_item_links (+ ck_compliance_item_links_target,
    + uq_compliance_item_links_item_document, + uq_compliance_item_links_item_file,
    + ix_compliance_item_links_item_id) - a Documents record attached to an item: a document OR
    a file, never both.

Numbered 0116 and chained after 0115 (L3-B), which is the head on develop.
Adding a nullable column with no default to `compliance_items` is a metadata-only change.

A downgrade drops both tables and the column, and is lossy: every entity row, owner and link goes.
The documents and files the links pointed at are Documents rows and are NOT removed by it.
"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "0116_legal_foldins"
down_revision = "0115_legal_contracts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "legal_entities",
        sa.Column("startup_id", sa.UUID(), nullable=False),
        sa.Column("jurisdiction", sa.String(length=10), nullable=False),
        sa.Column("entity_type", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("reg_no", sa.String(length=60), nullable=True),
        sa.Column("formed_on", sa.Date(), nullable=True),
        sa.Column("updated_by", sa.UUID(), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["startup_id"],
            ["startups.id"],
            name=op.f("fk_legal_entities_startup_id_startups"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["users.id"],
            name=op.f("fk_legal_entities_updated_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_legal_entities")),
        sa.UniqueConstraint("startup_id", name=op.f("uq_legal_entities_startup_id")),
    )

    op.add_column("compliance_items", sa.Column("owner_id", sa.UUID(), nullable=True))
    op.create_index(
        op.f("ix_compliance_items_owner_id"), "compliance_items", ["owner_id"], unique=False
    )
    op.create_foreign_key(
        op.f("fk_compliance_items_owner_id_users"),
        "compliance_items",
        "users",
        ["owner_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_table(
        "compliance_item_links",
        sa.Column("item_id", sa.UUID(), nullable=False),
        sa.Column("document_id", sa.UUID(), nullable=True),
        sa.Column("file_id", sa.UUID(), nullable=True),
        sa.Column("created_by", sa.UUID(), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "(document_id IS NOT NULL) <> (file_id IS NOT NULL)",
            name=op.f("ck_compliance_item_links_target"),
        ),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["compliance_items.id"],
            name=op.f("fk_compliance_item_links_item_id_compliance_items"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name=op.f("fk_compliance_item_links_document_id_documents"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["file_id"],
            ["document_files.id"],
            name=op.f("fk_compliance_item_links_file_id_document_files"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_compliance_item_links_created_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_compliance_item_links")),
    )
    op.create_index(
        op.f("ix_compliance_item_links_item_id"), "compliance_item_links", ["item_id"], unique=False
    )
    op.create_index(
        "uq_compliance_item_links_item_document",
        "compliance_item_links",
        ["item_id", "document_id"],
        unique=True,
        postgresql_where=sa.text("document_id IS NOT NULL"),
    )
    op.create_index(
        "uq_compliance_item_links_item_file",
        "compliance_item_links",
        ["item_id", "file_id"],
        unique=True,
        postgresql_where=sa.text("file_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_table("compliance_item_links")
    op.drop_constraint(
        op.f("fk_compliance_items_owner_id_users"), "compliance_items", type_="foreignkey"
    )
    op.drop_index(op.f("ix_compliance_items_owner_id"), table_name="compliance_items")
    op.drop_column("compliance_items", "owner_id")
    op.drop_table("legal_entities")
