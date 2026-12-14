"""Idea Clarity slice C: the stage suggestion (D-IDEA-6) and the mission nudge's action

Revision ID: 0114_idea_brief_push_stage
Revises: 0112_idea_coach_allowance
Create Date: 2026-12-04

`idea_briefs.stage_suggestion` (pending | accepted | dismissed, null until the brief first clears)
and `idea_briefs.stage_suggestion_resolved_at`: "Move to the Validation stage?" is asked once, the
first time the brief is clear while the stage is `idea`; the founder's answer is kept so it is
never asked again. `mission_tasks.action` (JSONB, null for every existing task): what a task opens
beyond its roadmap link, e.g. `{"type": "idea_coach", "focus": "customer"}` for the Idea Coach
nudge. Downgrade drops the three columns (a pending suggestion and the nudge's deep link are lost;
the tasks themselves stay).

CHAIN NOTE: 0113 is being taken by Victoria's open PR #254 (Legal), so this skips to 0114 and
revises 0112. Whichever of the two merges second re-chains its down_revision onto the other so
there is one head; re-check `alembic heads` before merging.
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0114_idea_brief_push_stage"
down_revision = "0112_idea_coach_allowance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("idea_briefs", sa.Column("stage_suggestion", sa.String(12), nullable=True))
    op.add_column(
        "idea_briefs",
        sa.Column("stage_suggestion_resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    # the naming convention turns "stage_suggestion" into ck_idea_briefs_stage_suggestion
    op.create_check_constraint(
        "stage_suggestion",
        "idea_briefs",
        "stage_suggestion IS NULL OR stage_suggestion IN ('pending', 'accepted', 'dismissed')",
    )
    op.add_column(
        "mission_tasks",
        sa.Column("action", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("mission_tasks", "action")
    op.drop_constraint(
        op.f("ck_idea_briefs_stage_suggestion"), "idea_briefs", type_="check"
    )
    op.drop_column("idea_briefs", "stage_suggestion_resolved_at")
    op.drop_column("idea_briefs", "stage_suggestion")
