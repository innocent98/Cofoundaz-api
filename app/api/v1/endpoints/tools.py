"""Tools directory, founder side (design 2026-12-18 §5, D-TOOL-5/6).

Any signed-in user in any role reads the list: it holds no company data, so no workspace header is
needed. A click is counted per tool; the FE opens the link itself, so a slow or failed count never
blocks the visit.
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.envelope import success_response
from app.core.errors import AppError
from app.core.rate_limit import limiter
from app.db.models.enums import ToolCategory
from app.db.models.user import User
from app.db.session import get_db
from app.db.tenancy import resolve_workspace
from app.schemas.tools import ToolClickRequest
from app.services import tools as svc

router = APIRouter()

_User = Annotated[User, Depends(get_current_user)]
_Db = Annotated[Session, Depends(get_db)]


@router.get("")
def list_tools(
    user: _User,
    db: _Db,
    category: ToolCategory | None = None,
    q: Annotated[str | None, Query(max_length=80)] = None,
) -> dict[str, Any]:
    """Active tools: featured first, then staff's order, then name. At most 200."""
    return success_response(
        {
            "tools": svc.list_active(db, category=category, q=q),
            "categories": svc.categories(),
        }
    )


@router.post("/{tool_id}/click", status_code=204)
@limiter.limit("60/minute")
def click_tool(
    request: Request,  # noqa: ARG001 - required by the rate limiter
    tool_id: uuid.UUID,
    payload: ToolClickRequest,
    user: _User,
    db: _Db,
    x_workspace_id: Annotated[uuid.UUID | None, Header(alias="X-Workspace-Id")] = None,
) -> None:
    """Counts one Visit or Connect click. The workspace header is optional; when it names a
    workspace the caller belongs to, the click is tied to it, otherwise it is counted without one.
    """
    startup_id = None
    if x_workspace_id is not None:
        try:
            startup_id = resolve_workspace(db, user, x_workspace_id).startup_id
        except AppError:
            startup_id = None
    svc.record_click(db, tool_id, kind=payload.kind, user_id=user.id, startup_id=startup_id)
    db.commit()
