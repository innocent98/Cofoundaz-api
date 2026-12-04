"""Idea Clarity slice A: idea briefs + versions

Revision ID: 0111_idea_briefs
Revises: 0109_analytics_exports
Create Date: 2026-12-03

`idea_briefs`: one per workspace (unique `startup_id`), the six idea areas as JSONB keyed by the
code registry, candidate assumptions, an optimistic-concurrency `version`, a derived
`clear_count`. `idea_brief_versions`: one snapshot per write, capped at 50 by the service.
Downgrade drops both tables (briefs are lost; they are re-seeded from onboarding on next read).

CHAIN NOTE: 0110 is taken by the open Legal slice 2 PR (#254, `0110_legal_advisor_requests`),
also on 0109. Whichever merges second re-chains onto the other so there is one head; re-check
`alembic heads` before merging.
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0111_idea_briefs"
down_revision = "0109_analytics_exports"
branch_labels = None
depends_on = None


def _ts(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def upgrade() -> None:
    op.create_table(
        "idea_briefs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "startup_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("startups.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("areas", postgresql.JSONB(), nullable=False),
        sa.Column("assumptions", postgresql.JSONB(), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("clear_count", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("first_all_clear_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_by_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        _ts("created_at"),
        _ts("updated_at"),
    )
    op.create_table(
        "idea_brief_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "brief_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("idea_briefs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("areas", postgresql.JSONB(), nullable=False),
        sa.Column("assumptions", postgresql.JSONB(), nullable=False),
        sa.Column("actor_kind", sa.String(20), nullable=False),
        sa.Column(
            "actor_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        _ts("created_at"),
        sa.UniqueConstraint("brief_id", "version", name="uq_idea_brief_version"),
    )
    op.create_index("ix_idea_brief_versions_brief_id", "idea_brief_versions", ["brief_id"])


def downgrade() -> None:
    op.drop_index("ix_idea_brief_versions_brief_id", table_name="idea_brief_versions")
    op.drop_table("idea_brief_versions")
    op.drop_table("idea_briefs")
