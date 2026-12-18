"""Admin › Tools (`/admin/tools/*`, design 2026-12-18 §5, D-TOOL-2). Scope `moderation`; a Super
Admin passes. Every write takes a written reason and writes an audit row, like the rest of Admin.
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.api.staff_deps import StaffContext, require_staff
from app.core.envelope import success_response
from app.core.errors import AppError
from app.db.session import get_db
from app.platform.storage import get_storage
from app.schemas.tools import ToolCreate, ToolOrderRequest, ToolReasonRequest, ToolUpdate
from app.services import tools as svc

router = APIRouter()

_Moderation = Annotated[StaffContext, Depends(require_staff("moderation"))]
_Db = Annotated[Session, Depends(get_db)]

# PNG, JPEG or WebP only. No SVG: it can carry script. Same magic-byte check as POST /workspace/logo.
_LOGO_TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}
_LOGO_MAX = 1024 * 1024  # 1 MB: under nginx's body limit, so no proxy change


def _client(request: Request) -> tuple[str | None, str | None]:
    return (request.client.host if request.client else None), request.headers.get("user-agent")


def _is_image(content: bytes, content_type: str) -> bool:
    if content_type == "image/png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type == "image/jpeg":
        return content.startswith(b"\xff\xd8\xff")
    return content[:4] == b"RIFF" and content[8:12] == b"WEBP"


@router.get("")
def list_tools(ctx: _Moderation, db: _Db) -> dict[str, Any]:
    """Every tool, hidden ones included, with click counts (7 days, 30 days, all time)."""
    return success_response({"tools": svc.list_all(db), "categories": svc.categories()})


@router.post("", status_code=201)
def create_tool(payload: ToolCreate, request: Request, ctx: _Moderation, db: _Db) -> dict[str, Any]:
    ip, ua = _client(request)
    data = payload.model_dump(exclude={"reason"})
    tool = svc.create(db, ctx, data, reason=payload.reason, ip=ip, ua=ua)
    db.commit()
    return success_response(svc.detail(db, tool.id))


# Declared before /{tool_id} routes so "order" is never read as an id.
@router.put("/order")
def reorder_tools(
    payload: ToolOrderRequest, request: Request, ctx: _Moderation, db: _Db
) -> dict[str, Any]:
    ip, ua = _client(request)
    svc.reorder(db, ctx, payload.ids, reason=payload.reason, ip=ip, ua=ua)
    db.commit()
    return success_response({"tools": svc.list_all(db)})


@router.patch("/{tool_id}")
def update_tool(
    tool_id: uuid.UUID, payload: ToolUpdate, request: Request, ctx: _Moderation, db: _Db
) -> dict[str, Any]:
    ip, ua = _client(request)
    changes = payload.model_dump(exclude_unset=True, exclude={"reason"})
    svc.update(db, ctx, tool_id, changes, reason=payload.reason, ip=ip, ua=ua)
    db.commit()
    return success_response(svc.detail(db, tool_id))


@router.post("/{tool_id}/hide")
def hide_tool(
    tool_id: uuid.UUID, payload: ToolReasonRequest, request: Request, ctx: _Moderation, db: _Db
) -> dict[str, Any]:
    ip, ua = _client(request)
    svc.set_active(db, ctx, tool_id, False, reason=payload.reason, ip=ip, ua=ua)
    db.commit()
    return success_response(svc.detail(db, tool_id))


@router.post("/{tool_id}/show")
def show_tool(
    tool_id: uuid.UUID, payload: ToolReasonRequest, request: Request, ctx: _Moderation, db: _Db
) -> dict[str, Any]:
    ip, ua = _client(request)
    svc.set_active(db, ctx, tool_id, True, reason=payload.reason, ip=ip, ua=ua)
    db.commit()
    return success_response(svc.detail(db, tool_id))


@router.post("/{tool_id}/logo")
async def upload_tool_logo(
    tool_id: uuid.UUID,
    request: Request,
    ctx: _Moderation,
    db: _Db,
    reason: Annotated[str, Form()],
    file: UploadFile = File(...),  # noqa: B008
) -> dict[str, Any]:
    try:
        checked = ToolReasonRequest(reason=reason)
    except ValidationError as exc:
        raise AppError("VALIDATION_ERROR", "Give a reason of 10 to 500 characters.", 422) from exc
    tool = svc.get_or_404(db, tool_id)
    if file.content_type not in _LOGO_TYPES:
        raise AppError("VALIDATION_ERROR", "Logo must be a PNG, JPG or WebP image.", 422)
    content = b""
    while chunk := await file.read(64 * 1024):
        content += chunk
        if len(content) > _LOGO_MAX:
            raise AppError("VALIDATION_ERROR", "Logo must be 1 MB or smaller.", 422)
    if not _is_image(content, file.content_type):
        raise AppError("VALIDATION_ERROR", "That file isn't a valid image.", 422)
    # The key is built from the stored row's id, never from the URL's path parameter.
    key = f"tools/{tool.id}/{uuid.uuid4().hex}.{_LOGO_TYPES[file.content_type]}"
    url = get_storage().save(key, content, file.content_type)
    ip, ua = _client(request)
    svc.set_logo(db, ctx, tool.id, url, reason=checked.reason, ip=ip, ua=ua)
    db.commit()
    return success_response(svc.detail(db, tool.id))
