"""Tools directory: the seeded "Beyric Note Taker" is renamed "Note Taker"

Revision ID: 0120_tools_note_taker_name
Revises: 0119_tools
Create Date: 2026-12-18

Adebayo, 2026-12-18: "rename it to Note Taker". The maker line stays "by Beyric" (D-TOOL-4), so
the card reads "Note Taker, by Beyric". The slug `beyric-note-taker` is kept: it is an identifier,
not shown to founders, and changing it gains nothing.

Only the seeded row is touched, and only while it still carries the seeded name: a name staff have
already changed in Admin › Tools is left alone, and so is the row when another tool is already
called "Note Taker" (names are unique ignoring case). The downgrade reverses exactly that.
"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "0120_tools_note_taker_name"
down_revision = "0119_tools"
branch_labels = None
depends_on = None


def _rename(old: str, new: str) -> None:
    op.get_bind().execute(
        sa.text(
            "UPDATE tools SET name = :new, updated_at = now() "
            "WHERE slug = 'beyric-note-taker' AND name = :old "
            "AND NOT EXISTS (SELECT 1 FROM tools t WHERE lower(t.name) = lower(:new))"
        ),
        {"old": old, "new": new},
    )


def upgrade() -> None:
    _rename("Beyric Note Taker", "Note Taker")


def downgrade() -> None:
    _rename("Note Taker", "Beyric Note Taker")
