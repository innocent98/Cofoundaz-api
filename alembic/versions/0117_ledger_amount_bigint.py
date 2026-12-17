"""ledger money columns to BIGINT

Revision ID: 0117_ledger_amount_bigint
Revises: 0116_legal_foldins
Create Date: 2026-12-17

Finance spreadsheet import, slice API IMP-0 (design `2026-12-17-finance-spreadsheet-import-design.md`,
D-FIN-IMP-10). The ledger stored kobo in 32-bit INTEGER columns, so one row could hold at most
NGN 21,474,836.47, and a funded startup's statement (a NGN 50m raise) could not be recorded.

Widened to BIGINT:
  - transactions.amount_minor   (the ledger itself: manual, bank feed, providers, invoices, expenses)
  - expenses.amount_minor       (an expense posts its amount to the ledger)
  - invoices.subtotal_minor, invoices.tax_minor, invoices.total_minor (a paid invoice posts
    total_minor to the ledger)

The application cap is now `app.core.money.LEDGER_MAX_MINOR` (NGN 100,000,000,000.00), kept far
below BIGINT so amounts and their sums stay exact as JavaScript numbers in the FE.

INTEGER -> BIGINT rewrites each table under an ACCESS EXCLUSIVE lock. These tables are small
(thousands of rows per workspace at most), so the rewrite takes well under a second.

The downgrade narrows the columns back to INTEGER. It refuses, with a clear message, when any row
holds more than INTEGER can (it would otherwise fail half-way with "integer out of range"); in that
case those rows must be changed or removed first. No data is lost by a downgrade that succeeds.
"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "0117_ledger_amount_bigint"
down_revision = "0116_legal_foldins"
branch_labels = None
depends_on = None

_INT32_MAX = 2_147_483_647
_COLUMNS = (
    ("transactions", "amount_minor"),
    ("expenses", "amount_minor"),
    ("invoices", "subtotal_minor"),
    ("invoices", "tax_minor"),
    ("invoices", "total_minor"),
)


def upgrade() -> None:
    for table, column in _COLUMNS:
        op.alter_column(
            table,
            column,
            existing_type=sa.Integer(),
            type_=sa.BigInteger(),
            existing_nullable=False,
        )


def downgrade() -> None:
    bind = op.get_bind()
    for table, column in _COLUMNS:
        over = bind.execute(
            sa.text(f"SELECT count(*) FROM {table} WHERE {column} > :cap"),  # nosec B608
            {"cap": _INT32_MAX},
        ).scalar_one()
        if over:
            raise RuntimeError(
                f"Cannot narrow {table}.{column} to INTEGER: {over} row(s) exceed "
                f"{_INT32_MAX}. Change or remove them first."
            )
    for table, column in _COLUMNS:
        op.alter_column(
            table,
            column,
            existing_type=sa.BigInteger(),
            type_=sa.Integer(),
            existing_nullable=False,
        )
