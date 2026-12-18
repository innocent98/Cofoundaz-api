"""Tools directory: the seeded tools get their real logos

Revision ID: 0122_tools_seed_logos
Revises: 0121_tools_drop_maker_line
Create Date: 2026-12-18

Adebayo, 2026-12-18: use the tools' real logos. The FE ships them as static files in
`public/tools/logos/<slug>.png` (FE PR "real logos for the seeded tools"), so `logo_url` is the
same-origin path `/tools/logos/<slug>.png`: it works on www, stage and local with no storage
service. Paystack is left out: its site refuses automated downloads, so it keeps initials until
staff upload one in Admin › Tools.

Only rows with no logo yet are touched, so a logo staff already uploaded is kept. The downgrade
clears only the paths this migration set.
"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "0122_tools_seed_logos"
down_revision = "0121_tools_drop_maker_line"
branch_labels = None
depends_on = None

_SLUGS = ("luran-ai", "beyric-note-taker", "github", "flutterwave")


def _path(slug: str) -> str:
    return f"/tools/logos/{slug}.png"


def upgrade() -> None:
    bind = op.get_bind()
    for slug in _SLUGS:
        bind.execute(
            sa.text(
                "UPDATE tools SET logo_url = :url, updated_at = now() "
                "WHERE slug = :slug AND logo_url IS NULL"
            ),
            {"url": _path(slug), "slug": slug},
        )


def downgrade() -> None:
    bind = op.get_bind()
    for slug in _SLUGS:
        bind.execute(
            sa.text(
                "UPDATE tools SET logo_url = NULL, updated_at = now() "
                "WHERE slug = :slug AND logo_url = :url"
            ),
            {"url": _path(slug), "slug": slug},
        )
