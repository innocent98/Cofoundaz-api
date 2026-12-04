"""Idea Clarity slice B: the coach's free-token allowance (D-IDEA-7)

Revision ID: 0112_idea_coach_allowance
Revises: 0111_idea_briefs
Create Date: 2026-12-04

`idea_briefs.coach_free_tokens_used`: how much of the workspace's one-off coach allowance
(60,000 tokens) is spent. `llm_usage_daily.credit_exempt_tokens`: the part of a day's
`tokens_used` that is free of plan credits. The daily budget still counts `tokens_used` in full
(the abuse guard); only the credit meter (`billing/usage.py`) subtracts the exempt part.
Downgrade drops both columns (exempt tokens would then count as billed credits again).

CHAIN NOTE: 0110 is taken by the open Legal slice 2 PR (#254). Whichever merges second
re-chains so there is one head; re-check `alembic heads` before merging.
"""

import sqlalchemy as sa

from alembic import op

revision = "0112_idea_coach_allowance"
down_revision = "0111_idea_briefs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "idea_briefs",
        sa.Column("coach_free_tokens_used", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "llm_usage_daily",
        sa.Column("credit_exempt_tokens", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_column("llm_usage_daily", "credit_exempt_tokens")
    op.drop_column("idea_briefs", "coach_free_tokens_used")
