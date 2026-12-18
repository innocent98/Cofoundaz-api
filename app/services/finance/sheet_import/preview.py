"""The preview: every parsed row given its final status against the ledger as it is now (design
sections 5 and 6). Pure over its inputs apart from the read-only queries in `_Ledger`; nothing is
written. Confirm calls the same function, so what is imported is exactly what was previewed.

Statuses on top of the parser's `ok` / `skipped` / `error`:

- `already_imported` (5.1): a `spreadsheet` row with the same dedupe key exists. Excluded, locked.
- `matches_existing` (5.3): a bank-feed, manual, invoice or expense row looks like the same money.
  Excluded by default; the founder may tick it back in. Count-aware: one ledger row absorbs one
  sheet row.
- `possible_duplicate` (5.2): an earlier import of the same account has the same day, direction
  and amount with another description. Included by default, with a warning.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.enums import TransactionDirection, TransactionSource
from app.db.models.expense import Expense
from app.db.models.finance import Transaction
from app.db.models.finance_import import FinanceImportBatch
from app.db.models.invoice import Invoice
from app.services.finance import categories
from app.services.finance.payments import payouts
from app.services.finance.sheet_import.header import fold
from app.services.finance.sheet_import.rows import Parsed, ParsedRow, ParseResult

PreviewStatus = Literal[
    "ok", "already_imported", "possible_duplicate", "matches_existing", "skipped", "error"
]
STATUSES: tuple[PreviewStatus, ...] = (
    "ok",
    "already_imported",
    "possible_duplicate",
    "matches_existing",
    "skipped",
    "error",
)
_DIRECTION = {"in": TransactionDirection.inflow, "out": TransactionDirection.outflow}
# Section 5.3: how far apart (days) a ledger row of each source may be and still match.
_WINDOW = {
    TransactionSource.bank: 1,
    TransactionSource.manual: 1,
    TransactionSource.invoice: 3,
    TransactionSource.expense: 3,
}
_MAX_WINDOW = max(_WINDOW.values())
_KEY_CHUNK = 1_000


def description_key(text: str) -> str:
    return fold(text)


def _without_reference(description: str) -> str:
    """A stored description minus the ` (Ref: ...)` suffix the import appends (rows.py)."""
    cut = description.rfind(" (Ref: ")
    return description[:cut] if cut >= 0 and description.endswith(")") else description


def stored_description_key(description: str) -> str:
    """5.2 compares a new row with earlier imported rows on the description AS STORED, suffix
    removed, on both sides, so a mapped reference never makes a row differ from itself."""
    return fold(_without_reference(description))


def account_key(label: str | None) -> str:
    return fold(label or "")


def dedupe_key(parsed: Parsed, occurrence: int) -> str:
    """Section 5.1. The reference is left out on purpose (two exports of one month may differ)."""
    parts = (
        account_key(parsed.account_label),
        parsed.date.isoformat(),
        parsed.direction,
        str(parsed.amount_minor),
        description_key(parsed.description_base),
        str(occurrence),
    )
    return "sheet:" + hashlib.sha256("|".join(parts).encode()).hexdigest()[:40]


@dataclass
class PreviewRow:
    source: ParsedRow
    status: PreviewStatus
    include: bool
    can_toggle: bool
    reason: dict[str, Any] | None = None
    external_ref: str | None = None
    category: str | None = None
    payout: bool = False
    warnings: list[dict[str, str]] = field(default_factory=list)

    @property
    def row(self) -> int:
        return self.source.row

    def as_json(self) -> dict[str, Any]:
        p = self.source.parsed
        return {
            "row": self.row,
            "status": self.status,
            "include": self.include,
            "can_toggle": self.can_toggle,
            "reason": self.reason,
            "warnings": self.warnings,
            "parsed": (
                None
                if p is None
                else {
                    "date": p.date.isoformat(),
                    "description": p.description,
                    "reference": p.reference,
                    "amount_minor": p.amount_minor,
                    "direction": p.direction,
                    "category": self.category,
                    "paystack_payout": self.payout,
                }
            ),
            "raw": self.source.raw,
        }


@dataclass
class Preview:
    rows: list[PreviewRow]
    empty_rows: int

    def included(self) -> list[PreviewRow]:
        return [r for r in self.rows if r.include]

    def outcome(self) -> list[list[Any]]:
        """What confirm would write, row by row: the token is built from it."""
        return [[r.row, r.external_ref, r.category, r.payout] for r in self.included()]

    def totals(self) -> dict[str, Any]:
        chosen = self.included()
        dates = [r.source.parsed.date for r in chosen if r.source.parsed]
        by_status = dict.fromkeys(STATUSES, 0)
        for r in self.rows:
            by_status[r.status] += 1

        def money(direction: str) -> int:
            return sum(
                r.source.parsed.amount_minor
                for r in chosen
                if r.source.parsed and r.source.parsed.direction == direction
            )

        return {
            "rows": len(self.rows),
            "empty_rows": self.empty_rows,
            "to_import": len(chosen),
            "money_in_minor": money("in"),
            "money_out_minor": money("out"),
            "paystack_payouts": sum(1 for r in chosen if r.payout),
            "date_from": min(dates).isoformat() if dates else None,
            "date_to": max(dates).isoformat() if dates else None,
            "by_status": by_status,
        }


def preview_token(
    *,
    file_sha256: str,
    mapping: dict[str, Any],
    overrides: dict[str, Any],
    outcome: list[list[Any]],
) -> str:
    """Section 7: confirm must present the token of the preview the founder saw."""
    blob = json.dumps(
        {"file": file_sha256, "mapping": mapping, "overrides": overrides, "outcome": outcome},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(blob.encode()).hexdigest()


@dataclass(frozen=True)
class _Existing:
    id: uuid.UUID
    source: TransactionSource
    date: date
    direction: TransactionDirection
    amount_minor: int


class _Ledger:
    """The read-only queries one preview needs: two for the date range, one for the keys."""

    def __init__(self, db: Session, startup_id: uuid.UUID, rows: list[Parsed]) -> None:
        self.db = db
        self.startup_id = startup_id
        dates = [p.date for p in rows]
        self.low = min(dates) - timedelta(days=_MAX_WINDOW) if dates else None
        self.high = max(dates) + timedelta(days=_MAX_WINDOW) if dates else None

    def imported_refs(self, keys: list[str]) -> set[str]:
        found: set[str] = set()
        for start in range(0, len(keys), _KEY_CHUNK):
            chunk = keys[start : start + _KEY_CHUNK]
            found.update(
                self.db.scalars(
                    select(Transaction.external_ref).where(
                        Transaction.startup_id == self.startup_id,
                        Transaction.source == TransactionSource.spreadsheet,
                        Transaction.external_ref.in_(chunk),
                    )
                )
            )
        return found

    def earlier_imports(self) -> dict[tuple[str, date, str, int], set[str]]:
        """(account, date, direction, amount) -> description keys of earlier imported rows."""
        out: dict[tuple[str, date, str, int], set[str]] = defaultdict(set)
        if self.low is None:
            return out
        q = (
            select(
                FinanceImportBatch.account_label,
                Transaction.date,
                Transaction.direction,
                Transaction.amount_minor,
                Transaction.description,
            )
            .join(FinanceImportBatch, FinanceImportBatch.id == Transaction.import_batch_id)
            .where(
                Transaction.startup_id == self.startup_id,
                Transaction.source == TransactionSource.spreadsheet,
                Transaction.date.between(self.low, self.high),
            )
        )
        for label, day, direction, amount, description in self.db.execute(q):
            key = (account_key(label), day, TransactionDirection(direction).value, int(amount))
            out[key].add(stored_description_key(description))
        return out

    def other_sources(self) -> list[_Existing]:
        if self.low is None:
            return []
        q = (
            select(
                Transaction.id,
                Transaction.source,
                Transaction.date,
                Transaction.direction,
                Transaction.amount_minor,
            )
            .where(
                Transaction.startup_id == self.startup_id,
                Transaction.source.in_(tuple(_WINDOW)),
                Transaction.date.between(self.low, self.high),
            )
            .order_by(Transaction.date, Transaction.created_at, Transaction.id)
        )
        return [
            _Existing(
                id=i,
                source=TransactionSource(s),
                date=d,
                direction=TransactionDirection(dr),
                amount_minor=int(a),
            )
            for i, s, d, dr, a in self.db.execute(q)
        ]

    def reasons(self, matched: list[_Existing]) -> dict[uuid.UUID, dict[str, Any]]:
        """Plain-words reason per matched ledger row (section 5.3)."""
        ids = [m.id for m in matched]
        invoices = {
            tid: (number, paid)
            for tid, number, paid in self.db.execute(
                select(Invoice.transaction_id, Invoice.number, Invoice.paid_at).where(
                    Invoice.startup_id == self.startup_id, Invoice.transaction_id.in_(ids)
                )
            )
        }
        expenses = dict(
            self.db.execute(
                select(Expense.transaction_id, Expense.vendor).where(
                    Expense.startup_id == self.startup_id, Expense.transaction_id.in_(ids)
                )
            )
            .tuples()
            .all()
        )
        out: dict[uuid.UUID, dict[str, Any]] = {}
        for m in matched:
            if m.source == TransactionSource.bank:
                code, text = "bank_feed", "Already from your bank feed"
            elif m.source == TransactionSource.invoice:
                number, paid = invoices.get(m.id, (None, None))
                on = (paid.date() if paid else m.date).isoformat()
                code = "invoice"
                text = (
                    f"Matches invoice {number} paid on {on}"
                    if number
                    else f"Matches an invoice paid on {on}"
                )
            elif m.source == TransactionSource.expense:
                vendor = expenses.get(m.id) or "an expense"
                code, text = "expense", f"Matches expense {vendor} on {m.date.isoformat()}"
            else:
                code, text = "manual", "Matches a transaction you added by hand"
            out[m.id] = {"code": code, "text": text, "transaction_id": str(m.id)}
        return out


def _match_other_sources(
    candidates: list[PreviewRow], existing: list[_Existing]
) -> dict[int, _Existing]:
    """Count-aware: each ledger row absorbs at most one sheet row, nearest date first."""
    pool: dict[tuple[TransactionDirection, int], list[_Existing]] = defaultdict(list)
    for e in existing:
        if e.source == TransactionSource.invoice and e.direction != TransactionDirection.inflow:
            continue
        if e.source == TransactionSource.expense and e.direction != TransactionDirection.outflow:
            continue
        pool[(e.direction, e.amount_minor)].append(e)
    used: set[uuid.UUID] = set()
    matched: dict[int, _Existing] = {}
    for r in candidates:
        p = r.source.parsed
        if p is None:
            continue
        options = [
            e
            for e in pool.get((_DIRECTION[p.direction], p.amount_minor), [])
            if e.id not in used and abs((e.date - p.date).days) <= _WINDOW[e.source]
        ]
        if not options:
            continue
        best = min(options, key=lambda e: abs((e.date - p.date).days))
        used.add(best.id)
        matched[r.row] = best
    return matched


def _categories(db: Session, startup_id: uuid.UUID) -> dict[str, str]:
    known = categories.used_categories(db, startup_id=startup_id)
    for default in categories.DEFAULT_CATEGORIES:
        known[categories.fold(default)] = default
    return known


def _assign_keys(rows: list[PreviewRow]) -> None:
    occurrences: dict[tuple[str, ...], int] = defaultdict(int)
    for r in rows:
        p = r.source.parsed
        if p is None:
            continue
        base = (
            account_key(p.account_label),
            p.date.isoformat(),
            p.direction,
            str(p.amount_minor),
            description_key(p.description_base),
        )
        occurrences[base] += 1
        r.external_ref = dedupe_key(p, occurrences[base])


def apply_overrides(rows: list[PreviewRow], overrides: dict[str, Any]) -> None:
    include = set(overrides.get("include") or [])
    exclude = set(overrides.get("exclude") or [])
    for r in rows:
        if not r.can_toggle:
            continue
        if r.row in exclude:
            r.include = False
        elif r.row in include:
            r.include = True


def build_preview(
    db: Session,
    *,
    startup_id: uuid.UUID,
    result: ParseResult,
    overrides: dict[str, Any],
) -> Preview:
    rows: list[PreviewRow] = []
    for pr in result.rows:
        warnings = [{"code": w.code, "text": w.text} for w in pr.warnings]
        reason = {"code": pr.reason.code, "text": pr.reason.text} if pr.reason else None
        ok = pr.status == "ok"
        rows.append(
            PreviewRow(
                source=pr,
                status=pr.status,
                include=ok,
                can_toggle=ok,
                reason=reason,
                warnings=warnings,
            )
        )
    good = [r for r in rows if r.status == "ok"]
    _assign_keys(good)
    ledger = _Ledger(db, startup_id, [r.source.parsed for r in good if r.source.parsed])

    # 5.1 exact: locked out.
    taken = ledger.imported_refs([r.external_ref for r in good if r.external_ref])
    for r in good:
        if r.external_ref in taken:
            r.status, r.include, r.can_toggle = "already_imported", False, False
            r.reason = {"code": "already_imported", "text": "Already imported"}
    fresh = [r for r in good if r.status == "ok"]

    # 5.3 other sources: left out by default (D-FIN-IMP-8), can be ticked back in.
    matched = _match_other_sources(fresh, ledger.other_sources())
    reasons = ledger.reasons(list(matched.values()))
    for r in fresh:
        if r.row in matched:
            r.status, r.include = "matches_existing", False
            r.reason = reasons[matched[r.row].id]

    # 5.2 fuzzy inside earlier imports: included, with a warning.
    earlier = ledger.earlier_imports()
    for r in fresh:
        p = r.source.parsed
        if r.status != "ok" or p is None:
            continue
        key = (account_key(p.account_label), p.date, p.direction, p.amount_minor)
        others = earlier.get(key, set()) - {stored_description_key(p.description)}
        if others:
            r.status = "possible_duplicate"
            r.reason = {
                "code": "possible_duplicate",
                "text": "An earlier import has the same amount on this day",
            }

    _categorise(db, startup_id, good)
    apply_overrides(rows, overrides)
    return Preview(rows=rows, empty_rows=result.empty_rows)


def _categorise(db: Session, startup_id: uuid.UUID, rows: list[PreviewRow]) -> None:
    """Section 6: a mapped category through the workspace's spellings; Paystack payouts tagged
    exactly as the bank feed tags them; everything else stays uncategorised."""
    mapped = any(r.source.parsed and r.source.parsed.category for r in rows)
    known = _categories(db, startup_id) if mapped else {}
    tag_payouts = payouts.has_paystack(db, startup_id=startup_id)
    for r in rows:
        p = r.source.parsed
        if p is None:
            continue
        if p.category:
            r.category = known.get(categories.fold(p.category), p.category)
        if (
            tag_payouts
            and p.direction == "in"
            and payouts.narration_names_paystack(p.description_base)
            and payouts.charges_cover(
                db, startup_id=startup_id, on=p.date, amount_minor=p.amount_minor
            )
        ):
            r.payout = True
            r.category = categories.PAYSTACK_PAYOUT_CATEGORY


def count_rows_edited_since(db: Session, *, batch_id: uuid.UUID) -> tuple[int, int]:
    """(rows still in the ledger, rows given a category since the import). Imported rows are
    read-only except the category, so an update after the insert is a category change."""
    total, edited = db.execute(
        select(
            func.count(Transaction.id),
            func.count(Transaction.id).filter(Transaction.updated_at > Transaction.created_at),
        ).where(Transaction.import_batch_id == batch_id)
    ).one()
    return int(total), int(edited)
