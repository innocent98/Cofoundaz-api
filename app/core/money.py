"""Shared money formatting for user-facing copy (notifications, emails)."""


def format_money(minor: int, currency: str) -> str:
    """Minor units to display copy, e.g. 150000 NGN -> `NGN 1,500.00`."""
    return f"{currency} {minor / 100:,.2f}"


# The most one ledger row (a transaction, an expense, an invoice total) may hold, in kobo:
# NGN 100,000,000,000.00. The columns are BIGINT (0117_ledger_amount_bigint), so the database
# would take far more; this cap keeps every amount, and a sum of hundreds of them, well under
# JavaScript's Number.MAX_SAFE_INTEGER (2**53 - 1), so the FE never rounds a kobo away.
LEDGER_MAX_MINOR = 10_000_000_000_000
LEDGER_MAX_LABEL = "₦100,000,000,000.00"
