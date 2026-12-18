"""Tools directory: Luran AI and Note Taker drop the "by Beyric" maker line

Revision ID: 0121_tools_drop_maker_line
Revises: 0120_tools_note_taker_name
Create Date: 2026-12-18

Adebayo, 2026-12-18: remove "by Beyric" from Luran AI and Note Taker, "just like every other tool".
Both stay Featured (pinned first); only the maker line goes. The maker field itself stays, so staff
can still set one in Admin › Tools.

Only the two seeded rows are touched, and only while they still carry the seeded "by Beyric": a
maker line staff have since changed is left alone. The downgrade puts "by Beyric" back on the two
rows only where the maker line is still empty.
"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "0121_tools_drop_maker_line"
down_revision = "0120_tools_note_taker_name"
branch_labels = None
depends_on = None

_SLUGS = ("luran-ai", "beyric-note-taker")


def upgrade() -> None:
    op.get_bind().execute(
        sa.text(
            "UPDATE tools SET maker = NULL, updated_at = now() "
            "WHERE slug IN :slugs AND maker = 'by Beyric'"
        ).bindparams(sa.bindparam("slugs", expanding=True)),
        {"slugs": list(_SLUGS)},
    )


def downgrade() -> None:
    op.get_bind().execute(
        sa.text(
            "UPDATE tools SET maker = 'by Beyric', updated_at = now() "
            "WHERE slug IN :slugs AND maker IS NULL"
        ).bindparams(sa.bindparam("slugs", expanding=True)),
        {"slugs": list(_SLUGS)},
    )
