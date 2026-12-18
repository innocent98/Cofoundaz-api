"""The import batch lifecycle (design sections 3, 7, 8, 9 and 11): upload, map, review, confirm,
undo, discard, history, remembered layouts and housekeeping.

Every function here is synchronous and is called from `def` endpoints, which FastAPI runs in its
threadpool: parsing a 5 MB file never blocks the event loop.

Concurrency (section 7). Every write takes the batch row `FOR UPDATE`, so a mapping change, a
row toggle, a confirm and an undo of one batch run one at a time and each sees the state the last
one committed. Confirm and undo also take a transaction-scoped advisory lock per workspace
(`pg_try_advisory_xact_lock`), so two batches with overlapping rows cannot be confirmed at once;
the second caller gets 409 IMPORT_BUSY instead of waiting. The partial unique index on
(startup_id, external_ref) for `spreadsheet` rows is the backstop: inserts use ON CONFLICT DO
NOTHING and count what they skip.
"""

from __future__ import annotations

import hashlib
import os
import re
import unicodedata
import uuid
from dataclasses import asdict, fields
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import select, text, tuple_
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFound
from app.core.logger import log
from app.core.pagination import decode_keyset, encode_keyset
from app.db.models.enums import ScanStatus, TransactionDirection, TransactionSource
from app.db.models.finance import Transaction
from app.db.models.finance_import import (
    FinanceImportBatch,
    FinanceImportProfile,
    ImportBatchStatus,
)
from app.db.models.user import UserProfile
from app.platform.audit import write_audit
from app.platform.storage import get_storage
from app.services.documents.scanner import get_scanner
from app.services.documents.sniff import XLSX, sniff_content_type
from app.services.finance import runway as runway_svc
from app.services.finance.sheet_import.cells import (
    MAX_FILE_BYTES,
    RAW_HEAD_ROWS,
    Grid,
    mapping_invalid,
)
from app.services.finance.sheet_import.csv_read import read_csv
from app.services.finance.sheet_import.header import detect_header, fingerprint, suggest_mapping
from app.services.finance.sheet_import.preview import (
    Preview,
    PreviewRow,
    apply_overrides,
    build_preview,
    count_rows_edited_since,
    preview_token,
)
from app.services.finance.sheet_import.rows import Mapping, ParseResult, parse_rows
from app.services.finance.xlsx_read import read_xlsx

DRAFT_TTL = timedelta(hours=24)  # D-FIN-IMP-12
UNDO_WINDOW = timedelta(days=30)  # D-FIN-IMP-3
PAGE_SIZE = 100
_INSERT_CHUNK = 1_000  # 12 parameters a row keeps one statement under the 65,535 limit
_OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_MAPPING_KEYS = tuple(f.name for f in fields(Mapping))
_LAYOUT_KEYS = tuple(k for k in _MAPPING_KEYS if k not in ("header_row", "sheet"))


# ---- errors ---------------------------------------------------------------------------------


def _error(code: str, message: str, status: int = 409) -> AppError:
    return AppError(code, message, status)


def file_type_error(message: str | None = None) -> AppError:
    return _error(
        "IMPORT_FILE_TYPE",
        message or "Upload your statement as an Excel file (.xlsx) or a CSV file.",
        422,
    )


def file_too_large() -> AppError:
    return _error(
        "IMPORT_FILE_TOO_LARGE",
        f"The file must be {MAX_FILE_BYTES // (1024 * 1024)} MB or smaller. "
        "Split it into smaller files (for example one per quarter) and upload each.",
        422,
    )


# ---- reading the file -------------------------------------------------------------------------


def clean_filename(raw: str | None) -> str:
    name = os.path.basename((raw or "").replace("\\", "/"))
    name = _CONTROL.sub("", unicodedata.normalize("NFC", name)).strip()
    return name[:200] or "statement"


def detect_kind(content: bytes, filename: str) -> str:
    """The bytes decide (section 7); the extension only picks the message for a refusal."""
    if not content:
        raise file_type_error("The file is empty.")
    if content.startswith(_OLE_MAGIC):
        raise file_type_error(
            "This is an old Excel file (.xls) or a password-protected workbook. Open it in "
            "Excel, remove any password, save it as .xlsx or CSV, and upload it again."
        )
    if content.startswith(b"PK\x03\x04"):
        if sniff_content_type(content, XLSX) == XLSX:
            return "xlsx"
        raise file_type_error()
    if content.startswith(b"%PDF-"):
        raise file_type_error(
            "PDF statements can't be imported yet. Download the statement from your bank as "
            "Excel or CSV instead."
        )
    if b"\x00" in content[:8192]:
        raise file_type_error()
    if filename.lower().endswith((".xlsx", ".xls", ".pdf", ".doc", ".docx")):
        raise file_type_error()
    return "csv"


def read_grid(kind: str, content: bytes, sheet: str | None = None) -> Grid:
    return read_xlsx(content, sheet) if kind == "xlsx" else read_csv(content)


def _load(batch: FinanceImportBatch) -> bytes:
    content = get_storage().read_private(batch.storage_key) if batch.storage_key else None
    if content is None or hashlib.sha256(content).hexdigest() != batch.file_sha256:
        raise NotFound()
    return content


# ---- mapping --------------------------------------------------------------------------------


def mapping_from_json(data: dict[str, Any]) -> Mapping:
    return Mapping(**{k: data[k] for k in _MAPPING_KEYS if k in data})


def mapping_to_json(m: Mapping) -> dict[str, Any]:
    return asdict(m)


def _apply_layout(layout: dict[str, Any], *, header_row: int, sheet: str | None) -> Mapping:
    return mapping_from_json({**layout, "header_row": header_row, "sheet": sheet})


def _suggested(grid: Grid, header_row: int | None) -> dict[str, Any] | None:
    if header_row is None:
        return None
    header = next(r for r in grid.rows if r.number == header_row).texts()
    s = suggest_mapping(header)
    return {
        "sheet": grid.sheet,
        "header_row": header_row,
        **s.as_mapping_fields(),
        "positive_is": "in",
        "date_order": None,
        "balance_column": s.balance_column,
    }


def _header_fingerprint(grid: Grid, header_row: int) -> str:
    return fingerprint(next(r for r in grid.rows if r.number == header_row).texts())


# ---- lookups ----------------------------------------------------------------------------------


def _now() -> datetime:
    return datetime.now(UTC)


def _expired_draft(batch: FinanceImportBatch, now: datetime) -> bool:
    return batch.status == ImportBatchStatus.draft and batch.created_at + DRAFT_TTL <= now


def get_batch(
    db: Session, *, startup_id: uuid.UUID, batch_id: uuid.UUID, lock: bool = False
) -> FinanceImportBatch:
    """Scoped to the workspace: another workspace's batch is a plain 404 (no existence leak)."""
    q = select(FinanceImportBatch).where(
        FinanceImportBatch.id == batch_id, FinanceImportBatch.startup_id == startup_id
    )
    if lock:
        q = q.with_for_update()
    batch = db.scalars(q).one_or_none()
    if batch is None:
        raise NotFound()
    return batch


def _draft(db: Session, *, startup_id: uuid.UUID, batch_id: uuid.UUID) -> FinanceImportBatch:
    batch = get_batch(db, startup_id=startup_id, batch_id=batch_id, lock=True)
    if batch.status == ImportBatchStatus.expired or _expired_draft(batch, _now()):
        raise NotFound()
    if batch.status != ImportBatchStatus.draft:
        raise _not_a_draft(batch)
    return batch


def _not_a_draft(batch: FinanceImportBatch) -> AppError:
    if batch.status == ImportBatchStatus.undone:
        return _error(
            "IMPORT_ALREADY_CONFIRMED",
            "This import was confirmed and then undone. Upload the file again to re-import it.",
        )
    return _error("IMPORT_ALREADY_CONFIRMED", "This import has already been confirmed.")


def _content_then_lock(
    db: Session, *, startup_id: uuid.UUID, batch_id: uuid.UUID
) -> tuple[bytes, FinanceImportBatch]:
    """Fetch the stored file BEFORE taking the row lock (storage may be a slow network read),
    then lock and re-check the batch. The file is immutable and checked against the batch's
    sha256, so bytes read before the lock are the bytes the locked batch describes."""
    unlocked = get_batch(db, startup_id=startup_id, batch_id=batch_id)
    if unlocked.status != ImportBatchStatus.draft or _expired_draft(unlocked, _now()):
        _draft(db, startup_id=startup_id, batch_id=batch_id)  # raises the right error
    content = _load(unlocked)
    return content, _draft(db, startup_id=startup_id, batch_id=batch_id)


def workspace_lock_key(startup_id: uuid.UUID) -> int:
    digest = hashlib.sha256(f"finance-import:{startup_id}".encode()).digest()
    return int.from_bytes(digest[:8], "big", signed=True)


def _try_workspace_lock(db: Session, startup_id: uuid.UUID) -> None:
    key = workspace_lock_key(startup_id)
    got = db.execute(text("SELECT pg_try_advisory_xact_lock(:k)"), {"k": key}).scalar()
    if not got:
        raise _error(
            "IMPORT_BUSY", "Another import is being confirmed or undone. Try again in a moment."
        )


# ---- serialisation ----------------------------------------------------------------------------


def _names(db: Session, ids: set[uuid.UUID | None]) -> dict[uuid.UUID, str | None]:
    wanted = {i for i in ids if i is not None}
    if not wanted:
        return {}
    rows = db.execute(
        select(UserProfile.user_id, UserProfile.full_name).where(UserProfile.user_id.in_(wanted))
    ).tuples()
    return dict(rows.all())


def _iso(value: datetime | date | None) -> str | None:
    return value.isoformat() if value is not None else None


def serialize_batch(
    batch: FinanceImportBatch,
    names: dict[uuid.UUID, str | None],
    profile: FinanceImportProfile | None = None,
) -> dict[str, Any]:
    def person(user_id: uuid.UUID | None) -> dict[str, Any] | None:
        return None if user_id is None else {"id": str(user_id), "name": names.get(user_id)}

    return {
        "id": str(batch.id),
        "status": batch.status,
        "filename": batch.filename,
        "file_kind": batch.file_kind,
        "size_bytes": batch.size_bytes,
        "file_retained": batch.storage_key is not None,
        "sheets": batch.sheets or [],
        "sheet": batch.sheet_name,
        "header_row": batch.header_row,
        "account_label": batch.account_label,
        "profile": None if profile is None else {"id": str(profile.id), "label": profile.label},
        "summary": batch.summary,
        "date_from": _iso(batch.date_from),
        "date_to": _iso(batch.date_to),
        "created_by": person(batch.created_by_user_id),
        "created_at": _iso(batch.created_at),
        "draft_expires_at": (
            _iso(batch.created_at + DRAFT_TTL) if batch.status == ImportBatchStatus.draft else None
        ),
        "imported_at": _iso(batch.imported_at),
        "undo_until": _iso(batch.undo_until),
        "undone_at": _iso(batch.undone_at),
        "undone_by": person(batch.undone_by_user_id),
    }


def _profile(db: Session, batch: FinanceImportBatch) -> FinanceImportProfile | None:
    return db.get(FinanceImportProfile, batch.profile_id) if batch.profile_id else None


def batch_json(db: Session, batch: FinanceImportBatch) -> dict[str, Any]:
    names = _names(db, {batch.created_by_user_id, batch.undone_by_user_id})
    body = serialize_batch(batch, names, _profile(db, batch))
    if _expired_draft(batch, _now()):
        body["status"] = ImportBatchStatus.expired.value
    if batch.status == ImportBatchStatus.imported:
        rows, edited = count_rows_edited_since(db, batch_id=batch.id)
        body["undo"] = {
            "allowed": batch.undo_until is not None and _now() < batch.undo_until,
            "rows": rows,
            "recategorised_rows": edited,
        }
    return body


# ---- the preview view -------------------------------------------------------------------------


def _parse(grid: Grid, mapping: Mapping) -> ParseResult:
    return parse_rows(grid, mapping, today=_now().date())


def _compute(
    db: Session, batch: FinanceImportBatch, grid: Grid
) -> tuple[ParseResult, Preview] | None:
    if not batch.mapping:
        return None
    result = _parse(grid, mapping_from_json(batch.mapping))
    preview = build_preview(
        db, startup_id=batch.startup_id, result=result, overrides=batch.overrides or {}
    )
    return result, preview


def _token(batch: FinanceImportBatch, preview: Preview) -> str:
    """Covers the file, the mapping, the ticks AND what would be written (each included row's
    key, category and payout tag): a ledger change between preview and confirm that changes the
    outcome (a bank row added or deleted, a Paystack charge synced) makes the token stale."""
    return preview_token(
        file_sha256=batch.file_sha256,
        mapping=batch.mapping or {},
        overrides=batch.overrides or {},
        outcome=preview.outcome(),
    )


def _page(
    rows: list[PreviewRow], status: str | None, cursor: str | None
) -> tuple[list[dict[str, Any]], str | None]:
    after = int(cursor) if cursor and cursor.isdigit() else 0
    chosen = [r for r in rows if r.row > after and (status is None or r.status == status)]
    page = chosen[:PAGE_SIZE]
    more = len(chosen) > PAGE_SIZE
    return [r.as_json() for r in page], (str(page[-1].row) if more and page else None)


def view(
    db: Session,
    batch: FinanceImportBatch,
    grid: Grid,
    *,
    status: str | None = None,
    cursor: str | None = None,
) -> dict[str, Any]:
    """Everything the Columns and Review steps need, in one shape."""
    header = (
        next(r for r in grid.rows if r.number == batch.header_row).texts()
        if batch.header_row is not None
        else None
    )
    body: dict[str, Any] = {
        "batch": batch_json(db, batch),
        # Row numbers are the file's own (a blank line or a gap in Excel keeps its number), so
        # the FE must use `row`, not the list position, when the founder clicks the header row.
        "raw_head": [{"row": r.number, "cells": r.texts()} for r in grid.rows[:RAW_HEAD_ROWS]],
        "header": header,
        "suggested_mapping": _suggested(grid, batch.header_row),
        "mapping": batch.mapping,
        "same_file_imported": _same_file_imported(db, batch),
        "date_order": None,
        "totals": None,
        "rows": [],
        "next_cursor": None,
    }
    computed = _compute(db, batch, grid)
    body["preview_token"] = _token(batch, computed[1]) if computed else None
    if computed is None:
        return body
    result, preview = computed
    rows, next_cursor = _page(preview.rows, status, cursor)
    body.update(
        date_order=asdict(result.date_order),
        totals=preview.totals(),
        rows=rows,
        next_cursor=next_cursor,
    )
    return body


def totals_only(db: Session, batch: FinanceImportBatch, preview: Preview) -> dict[str, Any]:
    return {
        "batch": batch_json(db, batch),
        "totals": preview.totals(),
        "preview_token": _token(batch, preview),
    }


def _same_file_imported(db: Session, batch: FinanceImportBatch) -> dict[str, Any] | None:
    """The same bytes already imported in this workspace (and not undone). A different account
    label would otherwise import every row again (the label is part of the duplicate key)."""
    earlier = db.scalars(
        select(FinanceImportBatch)
        .where(
            FinanceImportBatch.startup_id == batch.startup_id,
            FinanceImportBatch.file_sha256 == batch.file_sha256,
            FinanceImportBatch.status == ImportBatchStatus.imported,
            FinanceImportBatch.id != batch.id,
        )
        .order_by(FinanceImportBatch.imported_at.desc())
        .limit(1)
    ).one_or_none()
    if earlier is None:
        return None
    return {
        "id": str(earlier.id),
        "filename": earlier.filename,
        "account_label": earlier.account_label,
        "imported_at": _iso(earlier.imported_at),
    }


# ---- upload -----------------------------------------------------------------------------------


def _initial_mapping(
    db: Session, startup_id: uuid.UUID, grid: Grid, header_row: int | None
) -> tuple[dict[str, Any] | None, FinanceImportProfile | None]:
    """A remembered layout whose fingerprint matches is applied (D-FIN-IMP-2) if it still fits
    this grid; otherwise the founder maps the columns from the suggestion."""
    if header_row is None:
        return None, None
    profile = db.scalars(
        select(FinanceImportProfile).where(
            FinanceImportProfile.startup_id == startup_id,
            FinanceImportProfile.fingerprint == _header_fingerprint(grid, header_row),
        )
    ).one_or_none()
    if profile is None:
        return None, None
    mapping = _apply_layout(profile.mapping, header_row=header_row, sheet=grid.sheet)
    try:
        _parse(grid, mapping)
    except AppError:
        return None, None
    return mapping_to_json(mapping), profile


def _grid_with_header(kind: str, content: bytes) -> tuple[Grid, int | None]:
    """The first sheet, unless it has no header row (a cover or notes sheet) and a later visible
    sheet does: then that sheet. A workbook with no header anywhere stays on its first sheet,
    where the founder picks the header row by hand (FE #318 walk, finding 1)."""
    today = _now().date()
    grid = read_grid(kind, content)
    header_row = detect_header(grid, today=today)
    if header_row is not None or kind != "xlsx":
        return grid, header_row
    for info in grid.sheets:
        if info.hidden or info.name == grid.sheet:
            continue
        try:
            other = read_grid(kind, content, info.name)
        except AppError:  # pragma: no cover - a broken later sheet must not fail the upload
            continue
        other_header = detect_header(other, today=today)
        if other_header is not None:
            return other, other_header
    return grid, header_row


def create_batch(
    db: Session,
    *,
    startup_id: uuid.UUID,
    user_id: uuid.UUID,
    filename: str | None,
    content: bytes,
) -> tuple[FinanceImportBatch, Grid]:
    name = clean_filename(filename)
    kind = detect_kind(content, name)
    verdict = get_scanner().scan(content, name)
    if verdict != ScanStatus.clean:
        # A scanner that answers later (`pending`) is not wired for imports: nothing is stored
        # and the founder can retry, rather than parsing an unchecked file.
        raise _error(
            "IMPORT_FILE_BLOCKED",
            "This file didn't pass our safety check, so it wasn't imported.",
            422,
        )
    grid, header_row = _grid_with_header(kind, content)
    mapping, profile = _initial_mapping(db, startup_id, grid, header_row)
    batch = FinanceImportBatch(
        id=uuid.uuid4(),
        startup_id=startup_id,
        created_by_user_id=user_id,
        status=ImportBatchStatus.draft,
        filename=name,
        file_kind=kind,
        file_sha256=hashlib.sha256(content).hexdigest(),
        size_bytes=len(content),
        scan_status=verdict,
        sheets=[asdict(s) for s in grid.sheets],
        sheet_name=grid.sheet,
        header_row=header_row,
        mapping=mapping,
        overrides={},
        account_label=(mapping or {}).get("account_label"),
        profile_id=profile.id if profile else None,
    )
    batch.storage_key = f"finance-imports/{startup_id}/{batch.id}.{kind}"
    get_storage().save_private(batch.storage_key, content, XLSX if kind == "xlsx" else "text/csv")
    db.add(batch)
    if profile is not None:
        profile.last_used_at = _now()
    db.flush()
    db.refresh(batch)
    return batch, grid


def open_draft(
    db: Session, *, startup_id: uuid.UUID, batch_id: uuid.UUID
) -> tuple[FinanceImportBatch, Grid]:
    batch = get_batch(db, startup_id=startup_id, batch_id=batch_id)
    if batch.status == ImportBatchStatus.expired or _expired_draft(batch, _now()):
        raise NotFound()
    if batch.status != ImportBatchStatus.draft:
        raise _not_a_draft(batch)
    return batch, read_grid(batch.file_kind, _load(batch), batch.sheet_name)


# ---- mapping and row choices --------------------------------------------------------------------


def set_mapping(
    db: Session, *, startup_id: uuid.UUID, batch_id: uuid.UUID, data: dict[str, Any]
) -> tuple[FinanceImportBatch, Grid]:
    content, batch = _content_then_lock(db, startup_id=startup_id, batch_id=batch_id)
    sheet = data.get("sheet")
    if sheet is not None and sheet not in {s["name"] for s in batch.sheets or []}:
        raise mapping_invalid("sheet", "That sheet is not in this workbook.")
    grid = read_grid(batch.file_kind, content, sheet if batch.file_kind == "xlsx" else None)
    label = (data.get("account_label") or "").strip() or None
    mapping = mapping_from_json({**data, "sheet": grid.sheet, "account_label": label})
    _parse(grid, mapping)  # 422 IMPORT_MAPPING_INVALID / IMPORT_TOO_MANY_ROWS before saving
    batch.sheet_name = grid.sheet
    batch.header_row = mapping.header_row
    batch.mapping = mapping_to_json(mapping)
    batch.account_label = label
    # Row numbers mean other things under another mapping: the founder's ticks start again.
    batch.overrides = {}
    db.flush()
    return batch, grid


def set_sheet(
    db: Session, *, startup_id: uuid.UUID, batch_id: uuid.UUID, sheet: str
) -> tuple[FinanceImportBatch, Grid]:
    """Read another sheet of the workbook without a mapping for it. The header row is detected
    again and a remembered layout applied as on upload; the old mapping and ticks belong to the
    other sheet, so they are cleared."""
    content, batch = _content_then_lock(db, startup_id=startup_id, batch_id=batch_id)
    if batch.file_kind != "xlsx":
        raise mapping_invalid("sheet", "Only Excel workbooks have sheets to choose from.")
    if sheet not in {s["name"] for s in batch.sheets or []}:
        raise mapping_invalid("sheet", "That sheet is not in this workbook.")
    grid = read_grid(batch.file_kind, content, sheet)
    header_row = detect_header(grid, today=_now().date())
    mapping, profile = _initial_mapping(db, startup_id, grid, header_row)
    batch.sheet_name = grid.sheet
    batch.header_row = header_row
    batch.mapping = mapping
    batch.account_label = (mapping or {}).get("account_label")
    batch.profile_id = profile.id if profile else None
    batch.overrides = {}
    if profile is not None:
        profile.last_used_at = _now()
    db.flush()
    return batch, grid


def set_rows(
    db: Session,
    *,
    startup_id: uuid.UUID,
    batch_id: uuid.UUID,
    include: list[int],
    exclude: list[int],
) -> tuple[FinanceImportBatch, Preview]:
    content, batch = _content_then_lock(db, startup_id=startup_id, batch_id=batch_id)
    if not batch.mapping:
        raise mapping_invalid("mapping", "Choose the columns first.")
    current = batch.overrides or {}
    inc = set(current.get("include") or [])
    exc = set(current.get("exclude") or [])
    for row in include:
        inc.add(row)
        exc.discard(row)
    for row in exclude:
        exc.add(row)
        inc.discard(row)
    # Only rows that exist and can be toggled are kept, so the stored set stays bounded.
    grid = read_grid(batch.file_kind, content, batch.sheet_name)
    preview = build_preview(
        db,
        startup_id=startup_id,
        result=_parse(grid, mapping_from_json(batch.mapping)),
        overrides={},
    )
    togglable = {r.row for r in preview.rows if r.can_toggle}
    batch.overrides = {"include": sorted(inc & togglable), "exclude": sorted(exc & togglable)}
    apply_overrides(preview.rows, batch.overrides)  # the same preview, now with the ticks
    db.flush()
    return batch, preview


# ---- confirm ----------------------------------------------------------------------------------


def _ledger_values(batch: FinanceImportBatch, rows: list[PreviewRow]) -> list[dict[str, Any]]:
    values = []
    for r in rows:
        p = r.source.parsed
        if p is None:  # pragma: no cover - included rows always carry a parse
            continue
        values.append(
            {
                "id": uuid.uuid4(),
                "startup_id": batch.startup_id,
                "date": p.date,
                "description": p.description,
                "category": r.category,
                "amount_minor": p.amount_minor,
                "currency": "NGN",
                "direction": (
                    TransactionDirection.inflow
                    if p.direction == "in"
                    else TransactionDirection.outflow
                ),
                "source": TransactionSource.spreadsheet,
                "external_ref": r.external_ref,
                "import_batch_id": batch.id,
            }
        )
    return values


def _insert(db: Session, values: list[dict[str, Any]]) -> list[uuid.UUID]:
    inserted: list[uuid.UUID] = []
    for start in range(0, len(values), _INSERT_CHUNK):
        stmt = (
            pg_insert(Transaction)
            .values(values[start : start + _INSERT_CHUNK])
            .on_conflict_do_nothing(
                index_elements=["startup_id", "external_ref"],
                index_where=text("source = 'spreadsheet'"),
            )
            .returning(Transaction.id)
        )
        inserted.extend(db.scalars(stmt))
    return inserted


def _remember_layout(
    db: Session, batch: FinanceImportBatch, grid: Grid, mapping: Mapping
) -> FinanceImportProfile:
    layout = {k: v for k, v in mapping_to_json(mapping).items() if k in _LAYOUT_KEYS}
    fp = _header_fingerprint(grid, mapping.header_row)
    profile = db.scalars(
        select(FinanceImportProfile)
        .where(
            FinanceImportProfile.startup_id == batch.startup_id,
            FinanceImportProfile.fingerprint == fp,
        )
        .with_for_update()
    ).one_or_none()
    now = _now()
    label = (mapping.account_label or batch.filename)[:80]
    if profile is None:
        profile = FinanceImportProfile(
            startup_id=batch.startup_id,
            fingerprint=fp,
            label=label,
            mapping=layout,
            account_label=mapping.account_label,
            last_used_at=now,
        )
        db.add(profile)
    else:
        profile.mapping = layout
        profile.account_label = mapping.account_label
        profile.last_used_at = now
    db.flush()
    return profile


def confirm(
    db: Session,
    *,
    startup_id: uuid.UUID,
    batch_id: uuid.UUID,
    user_id: uuid.UUID,
    token: str,
    remember_layout: bool,
) -> FinanceImportBatch:
    content = _load(get_batch(db, startup_id=startup_id, batch_id=batch_id))
    _try_workspace_lock(db, startup_id)
    batch = _draft(db, startup_id=startup_id, batch_id=batch_id)
    if not batch.mapping:
        raise mapping_invalid("mapping", "Choose the columns first.")
    grid = read_grid(batch.file_kind, content, batch.sheet_name)
    mapping = mapping_from_json(batch.mapping)
    result = _parse(grid, mapping)
    # Re-checked against the ledger as it is now (section 3, step 5). If anything that decides
    # what is written changed since the founder's preview, the token no longer matches.
    preview = build_preview(
        db, startup_id=startup_id, result=result, overrides=batch.overrides or {}
    )
    if token != _token(batch, preview):
        raise _error(
            "IMPORT_PREVIEW_STALE",
            "The preview changed since you last saw it. Review it again, then confirm.",
        )
    chosen = preview.included()
    if not chosen:
        raise _error("IMPORT_NOTHING_TO_IMPORT", "No rows are ticked to import.", 422)
    values = _ledger_values(batch, chosen)
    inserted = set(_insert(db, values))
    added = [v for v in values if v["id"] in inserted]
    added_refs = {v["external_ref"] for v in added}
    totals = preview.totals()
    now = _now()
    batch.summary = {
        "rows": totals["rows"],
        "empty_rows": totals["empty_rows"],
        "added": len(added),
        "duplicates_at_confirm": len(values) - len(added),
        "money_in_minor": sum(
            v["amount_minor"] for v in added if v["direction"] == TransactionDirection.inflow
        ),
        "money_out_minor": sum(
            v["amount_minor"] for v in added if v["direction"] == TransactionDirection.outflow
        ),
        "paystack_payouts": sum(1 for r in chosen if r.payout and r.external_ref in added_refs),
        "by_status": totals["by_status"],
        "date_order": asdict(result.date_order),
    }
    batch.date_from = min((v["date"] for v in added), default=None)
    batch.date_to = max((v["date"] for v in added), default=None)
    batch.status = ImportBatchStatus.imported
    batch.imported_at = now
    batch.undo_until = now + UNDO_WINDOW
    if remember_layout:
        batch.profile_id = _remember_layout(db, batch, grid, mapping).id
    write_audit(
        db,
        "finance.import.confirmed",
        actor_user_id=user_id,
        startup_id=startup_id,
        entity_type="finance_import_batch",
        entity_id=batch.id,
        details={"added": len(added), "file_sha256": batch.file_sha256},
    )
    runway_svc.evaluate_runway_alert(db, startup_id=startup_id)
    runway_svc.upsert_runway_signal(db, startup_id=startup_id)
    db.flush()
    return batch


# ---- undo, discard ----------------------------------------------------------------------------


def undo(
    db: Session, *, startup_id: uuid.UUID, batch_id: uuid.UUID, user_id: uuid.UUID
) -> tuple[FinanceImportBatch, str | None]:
    """Removes every ledger row of the batch. Returns the stored file's key, which the caller
    deletes only after the commit (an orphaned object is the lesser harm)."""
    _try_workspace_lock(db, startup_id)
    batch = get_batch(db, startup_id=startup_id, batch_id=batch_id, lock=True)
    if batch.status != ImportBatchStatus.imported:
        raise _error("IMPORT_NOT_UNDOABLE", "Only an imported batch can be undone.")
    now = _now()
    if batch.undo_until is None or now >= batch.undo_until:
        raise _error(
            "IMPORT_UNDO_EXPIRED", "The 30 days to undo this import are over; it is permanent."
        )
    removed = (
        db.query(Transaction)
        .filter(Transaction.import_batch_id == batch.id, Transaction.startup_id == startup_id)
        .delete(synchronize_session=False)
    )
    key = batch.storage_key
    batch.status = ImportBatchStatus.undone
    batch.undone_at = now
    batch.undone_by_user_id = user_id
    batch.storage_key = None
    batch.summary = {**(batch.summary or {}), "removed_on_undo": removed}
    write_audit(
        db,
        "finance.import.undone",
        actor_user_id=user_id,
        startup_id=startup_id,
        entity_type="finance_import_batch",
        entity_id=batch.id,
        details={"removed": removed},
    )
    runway_svc.evaluate_runway_alert(db, startup_id=startup_id)
    runway_svc.upsert_runway_signal(db, startup_id=startup_id)
    db.flush()
    return batch, key


def discard(db: Session, *, startup_id: uuid.UUID, batch_id: uuid.UUID) -> str | None:
    """Delete a draft and (after the commit, by the caller) its file."""
    batch = _draft(db, startup_id=startup_id, batch_id=batch_id)
    key = batch.storage_key
    db.delete(batch)
    db.flush()
    return key


def delete_stored(key: str | None) -> None:
    """Delete a stored statement after its row change has committed. Never raises: a failure
    leaves an orphaned object (logged), never a request that 500s after its work is done or a
    sweep that stops half-way."""
    if not key:
        return
    try:
        get_storage().delete_private(key)
    except Exception:  # noqa: BLE001 - the row change is committed; an orphan is the lesser harm
        log.exception("finance import file {} was not removed", key)


# ---- history and layouts ----------------------------------------------------------------------


def list_batches(
    db: Session, *, startup_id: uuid.UUID, limit: int, cursor: str | None
) -> tuple[list[dict[str, Any]], str | None]:
    q = select(FinanceImportBatch).where(FinanceImportBatch.startup_id == startup_id)
    if cursor:
        after = decode_keyset(cursor, datetime.fromisoformat, uuid.UUID)
        q = q.where(tuple_(FinanceImportBatch.created_at, FinanceImportBatch.id) < tuple_(*after))
    rows = list(
        db.scalars(
            q.order_by(FinanceImportBatch.created_at.desc(), FinanceImportBatch.id.desc()).limit(
                limit + 1
            )
        )
    )
    next_cursor = None
    if len(rows) > limit:
        rows = rows[:limit]
        next_cursor = encode_keyset(rows[-1].created_at.isoformat(), str(rows[-1].id))
    names = _names(db, {r.created_by_user_id for r in rows} | {r.undone_by_user_id for r in rows})
    profiles = {
        p.id: p
        for p in db.scalars(
            select(FinanceImportProfile).where(
                FinanceImportProfile.id.in_({r.profile_id for r in rows if r.profile_id})
            )
        )
    }
    now = _now()
    out = []
    for r in rows:
        body = serialize_batch(r, names, profiles.get(r.profile_id) if r.profile_id else None)
        if _expired_draft(r, now):
            body["status"] = ImportBatchStatus.expired.value
        out.append(body)
    return out, next_cursor


def serialize_profile(p: FinanceImportProfile) -> dict[str, Any]:
    return {
        "id": str(p.id),
        "label": p.label,
        "account_label": p.account_label,
        "mapping": p.mapping,
        "last_used_at": _iso(p.last_used_at),
        "created_at": _iso(p.created_at),
    }


def list_profiles(db: Session, *, startup_id: uuid.UUID) -> list[FinanceImportProfile]:
    return list(
        db.scalars(
            select(FinanceImportProfile)
            .where(FinanceImportProfile.startup_id == startup_id)
            .order_by(FinanceImportProfile.last_used_at.desc(), FinanceImportProfile.id)
        )
    )


def delete_profile(db: Session, *, startup_id: uuid.UUID, profile_id: uuid.UUID) -> None:
    profile = db.scalars(
        select(FinanceImportProfile).where(
            FinanceImportProfile.id == profile_id, FinanceImportProfile.startup_id == startup_id
        )
    ).one_or_none()
    if profile is None:
        raise NotFound()
    db.delete(profile)
    db.flush()


# ---- housekeeping (D-FIN-IMP-12) --------------------------------------------------------------

HOUSEKEEPING_BATCH = 500


def run_housekeeping(db: Session, *, now: datetime) -> dict[str, int]:
    """Expire drafts older than 24 hours and drop the stored file of batches whose undo window is
    over. Commits the rows first, then deletes the objects: an orphaned object is the lesser harm.
    Self-managed (the worker handler does not wrap it in a transaction)."""
    drafts = list(
        db.scalars(
            select(FinanceImportBatch)
            .where(
                FinanceImportBatch.status == ImportBatchStatus.draft,
                FinanceImportBatch.created_at <= now - DRAFT_TTL,
            )
            .limit(HOUSEKEEPING_BATCH)
            .with_for_update(skip_locked=True)
        )
    )
    keys: list[str] = []
    for b in drafts:
        if b.storage_key:
            keys.append(b.storage_key)
        b.status = ImportBatchStatus.expired
        b.storage_key = None
    closed = list(
        db.scalars(
            select(FinanceImportBatch)
            .where(
                FinanceImportBatch.status == ImportBatchStatus.imported,
                FinanceImportBatch.undo_until <= now,
                FinanceImportBatch.storage_key.is_not(None),
            )
            .limit(HOUSEKEEPING_BATCH)
            .with_for_update(skip_locked=True)
        )
    )
    for b in closed:
        keys.append(b.storage_key or "")
        b.storage_key = None
    db.commit()
    for key in keys:
        delete_stored(key)
    return {"drafts_expired": len(drafts), "files_purged": len(closed)}
