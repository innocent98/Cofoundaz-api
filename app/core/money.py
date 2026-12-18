"""Shared money formatting for user-facing copy (notifications, emails)."""


def format_money(minor: int, currency: str) -> str:
    """Minor units to display copy, e.g. 150000 NGN -> `NGN 1,500.00`."""
    return f"{currency} {minor / 100:,.2f}"


# The most one ledger row (a transaction, an expense, an invoice total) may hold, in kobo:
# NGN 10,000,000,000.00. The columns are BIGINT (0117_ledger_amount_bigint), so the database would
# take far more; this cap is for the FE, whose numbers are exact only up to 2**53 - 1
# (Number.MAX_SAFE_INTEGER, about 9.007e15 kobo). A spreadsheet import of the most rows allowed
# (5,000) all at the cap sums to 5e15, so the import's totals stay exact. A workspace's
# all-time ledger totals are not bounded by this; they would need about 9,000 maximal rows.
LEDGER_MAX_MINOR = 1_000_000_000_000
LEDGER_MAX_LABEL = "₦10,000,000,000.00"
