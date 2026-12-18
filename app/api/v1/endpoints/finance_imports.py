"""Finance spreadsheet import endpoints (design section 11), under /api/v1/finance.

Every route is a plain `def`: FastAPI runs it in its threadpool, so reading and parsing an upload
(up to 5 MB, 5,000 rows) never runs on the event loop. Every route is workspace-scoped and open to
the Finance roles (founder, team member, accountant: D-FIN-IMP-7); a batch or layout of another
workspace is a 404.
"""

import uuid
from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_verified_user
from app.core.envelope import success_response
from app.core.pagination import DEFAULT_LIMIT, MAX_LIMIT
from app.core.rate_limit import limiter
from app.db.models.enums import FINANCE_ROLES
from app.db.models.membership import Membership
from app.db.models.user import User
from app.db.session import get_db
from app.db.tenancy import require_role
from app.schemas.finance_import import ImportConfirmIn, ImportMappingIn, ImportRowsIn, ImportSheetIn
from app.services.finance.sheet_import import batches as svc
from app.services.finance.sheet_import.cells import MAX_FILE_BYTES

router = APIRouter()
_finance = require_role(*FINANCE_ROLES)
_CHUNK = 64 * 1024

PreviewFilter = Literal[
    "ok", "already_imported", "possible_duplicate", "matches_existing", "skipped", "error"
]


def _read_upload(file: UploadFile) -> bytes:
    """Read at most MAX_FILE_BYTES, refusing as soon as the stream goes past it."""
    parts: list[bytes] = []
    size = 0
    while chunk := file.file.read(_CHUNK):
        size += len(chunk)
        if size > MAX_FILE_BYTES:
            raise svc.file_too_large()
        parts.append(chunk)
    return b"".join(parts)


@router.post("/imports", status_code=status.HTTP_201_CREATED)
@limiter.shared_limit("10/minute", scope="finance-import-upload")
def upload_import(
    request: Request,
    file: UploadFile = File(...),  # noqa: B008
    membership: Membership = Depends(_finance),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    content = _read_upload(file)
    batch, grid = svc.create_batch(
        db,
        startup_id=membership.startup_id,
        user_id=user.id,
        filename=file.filename,
        content=content,
    )
    try:
        body = svc.view(db, batch, grid)
        db.commit()
    except Exception:
        db.rollback()
        svc.delete_stored(batch.storage_key)  # no row will point at it
        raise
    return success_response(body)


@router.get("/imports")
def list_imports(
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),  # noqa: B008
    cursor: str | None = Query(None, max_length=200),  # noqa: B008
    membership: Membership = Depends(_finance),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    rows, next_cursor = svc.list_batches(
        db, startup_id=membership.startup_id, limit=limit, cursor=cursor
    )
    return success_response({"imports": rows, "next_cursor": next_cursor})


@router.get("/imports/{batch_id}")
def get_import(
    batch_id: uuid.UUID,
    membership: Membership = Depends(_finance),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    batch = svc.get_batch(db, startup_id=membership.startup_id, batch_id=batch_id)
    return success_response(svc.batch_json(db, batch))


@router.get("/imports/{batch_id}/preview")
@limiter.shared_limit("60/minute", scope="finance-import-preview")
def preview_import(
    request: Request,
    batch_id: uuid.UUID,
    status_filter: PreviewFilter | None = Query(None, alias="status"),  # noqa: B008
    cursor: str | None = Query(None, max_length=10, pattern=r"^\d+$"),  # noqa: B008
    membership: Membership = Depends(_finance),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    batch, grid = svc.open_draft(db, startup_id=membership.startup_id, batch_id=batch_id)
    return success_response(svc.view(db, batch, grid, status=status_filter, cursor=cursor))


@router.put("/imports/{batch_id}/mapping")
@limiter.shared_limit("60/minute", scope="finance-import-mapping")
def set_import_mapping(
    request: Request,
    batch_id: uuid.UUID,
    payload: ImportMappingIn,
    membership: Membership = Depends(_finance),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    batch, grid = svc.set_mapping(
        db,
        startup_id=membership.startup_id,
        batch_id=batch_id,
        data=payload.model_dump(),
    )
    body = svc.view(db, batch, grid)
    db.commit()
    return success_response(body)


@router.put("/imports/{batch_id}/sheet")
@limiter.shared_limit("60/minute", scope="finance-import-sheet")
def set_import_sheet(
    request: Request,
    batch_id: uuid.UUID,
    payload: ImportSheetIn,
    membership: Membership = Depends(_finance),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Show another sheet of the workbook (no mapping needed): its first rows, detected header
    row and suggested columns, or a remembered layout. Clears the mapping and row ticks."""
    batch, grid = svc.set_sheet(
        db, startup_id=membership.startup_id, batch_id=batch_id, sheet=payload.sheet
    )
    body = svc.view(db, batch, grid)
    db.commit()
    return success_response(body)


@router.patch("/imports/{batch_id}/rows")
@limiter.shared_limit("60/minute", scope="finance-import-rows")
def set_import_rows(
    request: Request,
    batch_id: uuid.UUID,
    payload: ImportRowsIn,
    membership: Membership = Depends(_finance),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    batch, preview = svc.set_rows(
        db,
        startup_id=membership.startup_id,
        batch_id=batch_id,
        include=payload.include,
        exclude=payload.exclude,
    )
    body = svc.totals_only(db, batch, preview)
    db.commit()
    return success_response(body)


@router.post("/imports/{batch_id}/confirm")
def confirm_import(
    batch_id: uuid.UUID,
    payload: ImportConfirmIn,
    membership: Membership = Depends(_finance),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    batch = svc.confirm(
        db,
        startup_id=membership.startup_id,
        batch_id=batch_id,
        user_id=user.id,
        token=payload.preview_token,
        remember_layout=payload.remember_layout,
    )
    db.commit()
    return success_response(svc.batch_json(db, batch))


@router.post("/imports/{batch_id}/undo")
def undo_import(
    batch_id: uuid.UUID,
    membership: Membership = Depends(_finance),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    batch, key = svc.undo(db, startup_id=membership.startup_id, batch_id=batch_id, user_id=user.id)
    db.commit()
    svc.delete_stored(key)
    return success_response(svc.batch_json(db, batch))


@router.delete("/imports/{batch_id}")
def discard_import(
    batch_id: uuid.UUID,
    membership: Membership = Depends(_finance),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    key = svc.discard(db, startup_id=membership.startup_id, batch_id=batch_id)
    db.commit()
    svc.delete_stored(key)
    return success_response({"deleted": True})


@router.get("/import-profiles")
def list_import_profiles(
    membership: Membership = Depends(_finance),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    rows = svc.list_profiles(db, startup_id=membership.startup_id)
    return success_response({"profiles": [svc.serialize_profile(p) for p in rows]})


@router.delete("/import-profiles/{profile_id}")
def delete_import_profile(
    profile_id: uuid.UUID,
    membership: Membership = Depends(_finance),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    svc.delete_profile(db, startup_id=membership.startup_id, profile_id=profile_id)
    db.commit()
    return success_response({"deleted": True})
