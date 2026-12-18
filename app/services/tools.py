"""The Tools directory (design 2026-12-18, D-TOOL-1..7).

Founders read the active list and count their Visit / Connect clicks. Staff (scope `moderation`)
add, edit, hide, show, reorder and give a logo; every staff write carries a reason and writes an
audit row. Staff see click counts, never who clicked.
"""

import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import case, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.staff_deps import StaffContext
from app.core.errors import AppError
from app.db.models.enums import ToolCategory, ToolClickKind
from app.db.models.tool import Tool, ToolClick
from app.platform.audit import write_audit
from app.services.staff.like import contains_pattern

LIST_CAP = 200

CATEGORY_LABELS: dict[ToolCategory, str] = {
    ToolCategory.accounting_finance: "Accounting & finance",
    ToolCategory.payments: "Payments",
    ToolCategory.banking: "Banking",
    ToolCategory.code_development: "Code & development",
    ToolCategory.design: "Design",
    ToolCategory.marketing: "Marketing",
    ToolCategory.sales_crm: "Sales & CRM",
    ToolCategory.customer_support: "Customer support",
    ToolCategory.meetings_notes: "Meetings & notes",
    ToolCategory.productivity: "Productivity",
    ToolCategory.legal_compliance: "Legal & compliance",
    ToolCategory.hr_payroll: "HR & payroll",
    ToolCategory.hosting_cloud: "Hosting & cloud",
    ToolCategory.ai: "AI",
}

# Fields an update may set to null; the rest must keep a value.
_NULLABLE = {"description", "maker", "connect_route"}
_EDITABLE = (
    "name",
    "slug",
    "one_liner",
    "description",
    "category",
    "price",
    "url",
    "featured",
    "maker",
    "connect_route",
    "earns_commission",
)


def _err(code: str, message: str, status: int) -> AppError:
    return AppError(code=code, message=message, http_status=status)


def _not_found() -> AppError:
    return _err("TOOL_NOT_FOUND", "No such tool.", 404)


def categories() -> list[dict[str, str]]:
    return [{"key": c.value, "label": label} for c, label in CATEGORY_LABELS.items()]


def _listing_order() -> tuple[Any, ...]:
    # Featured first, then staff's order, then name (D-TOOL-4, design §5).
    return (Tool.featured.desc(), Tool.sort_order.asc(), func.lower(Tool.name).asc())


def public(t: Tool) -> dict[str, Any]:
    return {
        "id": str(t.id),
        "slug": t.slug,
        "name": t.name,
        "one_liner": t.one_liner,
        "description": t.description,
        "category": t.category.value,
        "category_label": CATEGORY_LABELS[t.category],
        "price": t.price.value,
        "url": t.url,
        "logo_url": t.logo_url,
        "featured": t.featured,
        "maker": t.maker,
        "connect_route": t.connect_route,
        "earns_commission": t.earns_commission,
    }


# ---------------------------------------------------------------- founder side


def list_active(db: Session, *, category: ToolCategory | None, q: str | None) -> list[dict]:
    query = db.query(Tool).filter(Tool.active.is_(True))
    if category is not None:
        query = query.filter(Tool.category == category)
    term = (q or "").strip()
    if term:
        pattern = contains_pattern(term)
        query = query.filter(
            or_(
                Tool.name.ilike(pattern, escape="\\"),
                Tool.one_liner.ilike(pattern, escape="\\"),
                Tool.description.ilike(pattern, escape="\\"),
            )
        )
    rows = query.order_by(*_listing_order()).limit(LIST_CAP).all()
    return [public(t) for t in rows]


def record_click(
    db: Session,
    tool_id: uuid.UUID,
    *,
    kind: ToolClickKind,
    user_id: uuid.UUID,
    startup_id: uuid.UUID | None,
) -> None:
    tool = db.query(Tool).filter(Tool.id == tool_id, Tool.active.is_(True)).first()
    if tool is None:
        raise _not_found()
    if kind == ToolClickKind.connect and tool.connect_route is None:
        raise _err("TOOL_HAS_NO_CONNECT", "This tool has no Connect button.", 422)
    db.add(ToolClick(tool_id=tool.id, user_id=user_id, startup_id=startup_id, kind=kind))
    db.flush()


# ---------------------------------------------------------------- staff side


def _audit(
    db: Session,
    ctx: StaffContext,
    action: str,
    tool: Tool,
    *,
    reason: str,
    ip: str | None,
    ua: str | None,
    details: dict[str, Any] | None = None,
) -> None:
    write_audit(
        db,
        action,
        actor_user_id=ctx.user.id,
        entity_type="tool",
        entity_id=tool.id,
        reason=reason,
        ip=ip,
        user_agent=ua,
        details=details,
    )


def _click_counts(db: Session) -> dict[uuid.UUID, dict[str, int]]:
    now = datetime.now(UTC)
    d7, d30 = now - timedelta(days=7), now - timedelta(days=30)
    rows = (
        db.query(
            ToolClick.tool_id,
            func.count(case((ToolClick.at >= d7, 1))),
            func.count(case((ToolClick.at >= d30, 1))),
            func.count(ToolClick.id),
        )
        .group_by(ToolClick.tool_id)
        .all()
    )
    return {
        tool_id: {"last_7_days": a, "last_30_days": b, "all_time": c} for tool_id, a, b, c in rows
    }


_NO_CLICKS = {"last_7_days": 0, "last_30_days": 0, "all_time": 0}


def staff_view(t: Tool, clicks: dict[str, int] | None = None) -> dict[str, Any]:
    return {
        **public(t),
        "sort_order": t.sort_order,
        "active": t.active,
        "created_at": t.created_at.isoformat(),
        "updated_at": t.updated_at.isoformat(),
        "clicks": clicks or dict(_NO_CLICKS),
    }


def list_all(db: Session) -> list[dict[str, Any]]:
    counts = _click_counts(db)
    rows = db.query(Tool).order_by(*_listing_order()).all()
    return [staff_view(t, counts.get(t.id)) for t in rows]


def detail(db: Session, tool_id: uuid.UUID) -> dict[str, Any]:
    tool = _get(db, tool_id)
    return staff_view(tool, _click_counts(db).get(tool.id))


def _get(db: Session, tool_id: uuid.UUID, *, lock: bool = False) -> Tool:
    q = db.query(Tool).filter(Tool.id == tool_id)
    if lock:
        q = q.with_for_update()
    tool = q.first()
    if tool is None:
        raise _not_found()
    return tool


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:80].strip("-") or "tool"


def _check_unique(
    db: Session, *, name: str | None, slug: str | None, exclude: uuid.UUID | None
) -> None:
    if name is not None:
        q = db.query(Tool.id).filter(func.lower(Tool.name) == name.lower())
        if exclude is not None:
            q = q.filter(Tool.id != exclude)
        if q.first() is not None:
            raise _err("TOOL_NAME_TAKEN", "A tool with that name is already listed.", 409)
    if slug is not None:
        q = db.query(Tool.id).filter(Tool.slug == slug)
        if exclude is not None:
            q = q.filter(Tool.id != exclude)
        if q.first() is not None:
            raise _err("TOOL_SLUG_TAKEN", "That slug is already used by another tool.", 409)


def _free_slug(db: Session, base: str) -> str:
    slug, n = base, 2
    while db.query(Tool.id).filter(Tool.slug == slug).first() is not None:
        suffix = f"-{n}"
        slug = f"{base[: 80 - len(suffix)]}{suffix}"
        n += 1
    return slug


def _save(db: Session, tool: Tool, *, add: bool) -> None:
    """Flush inside a savepoint so a race on the unique name or slug becomes a 409, not a 500
    that leaves the session unusable."""
    try:
        with db.begin_nested():
            if add:
                db.add(tool)
            db.flush()
    except IntegrityError as exc:
        raise _err(
            "TOOL_NAME_TAKEN", "A tool with that name or slug is already listed.", 409
        ) from exc


def create(
    db: Session,
    ctx: StaffContext,
    data: dict[str, Any],
    *,
    reason: str,
    ip: str | None,
    ua: str | None,
) -> Tool:
    explicit_slug = data.pop("slug", None)
    _check_unique(db, name=data["name"], slug=explicit_slug, exclude=None)
    slug = explicit_slug or _free_slug(db, _slugify(data["name"]))
    last = db.query(func.max(Tool.sort_order)).scalar()
    tool = Tool(
        **data,
        slug=slug,
        sort_order=(last + 1) if last is not None else 0,
        active=True,
        created_by=ctx.user.id,
    )
    _save(db, tool, add=True)
    _audit(db, ctx, "tools.tool.created", tool, reason=reason, ip=ip, ua=ua)
    return tool


def update(
    db: Session,
    ctx: StaffContext,
    tool_id: uuid.UUID,
    changes: dict[str, Any],
    *,
    reason: str,
    ip: str | None,
    ua: str | None,
) -> Tool:
    if not changes:
        raise _err("VALIDATION_ERROR", "Nothing to update.", 422)
    for field, value in changes.items():
        if value is None and field not in _NULLABLE:
            raise _err("VALIDATION_ERROR", f"{field} can't be empty.", 422)
    tool = _get(db, tool_id, lock=True)
    _check_unique(db, name=changes.get("name"), slug=changes.get("slug"), exclude=tool.id)
    changed = sorted(f for f in changes if f in _EDITABLE and getattr(tool, f) != changes[f])
    for field in changed:
        setattr(tool, field, changes[field])
    _save(db, tool, add=False)
    _audit(
        db,
        ctx,
        "tools.tool.updated",
        tool,
        reason=reason,
        ip=ip,
        ua=ua,
        details={"fields": changed},
    )
    return tool


def set_active(
    db: Session,
    ctx: StaffContext,
    tool_id: uuid.UUID,
    active: bool,
    *,
    reason: str,
    ip: str | None,
    ua: str | None,
) -> Tool:
    tool = _get(db, tool_id, lock=True)
    tool.active = active
    db.flush()
    action = "tools.tool.shown" if active else "tools.tool.hidden"
    _audit(db, ctx, action, tool, reason=reason, ip=ip, ua=ua)
    return tool


def reorder(
    db: Session,
    ctx: StaffContext,
    ids: list[uuid.UUID],
    *,
    reason: str,
    ip: str | None,
    ua: str | None,
) -> None:
    tools = {t.id: t for t in db.query(Tool).with_for_update().all()}
    if len(set(ids)) != len(ids) or set(ids) != set(tools):
        raise _err(
            "TOOL_ORDER_MISMATCH",
            "Send every tool's id exactly once, hidden tools included. Refresh and try again.",
            422,
        )
    for position, tool_id in enumerate(ids):
        tools[tool_id].sort_order = position
    db.flush()
    write_audit(
        db,
        "tools.order.updated",
        actor_user_id=ctx.user.id,
        entity_type="tool",
        reason=reason,
        ip=ip,
        user_agent=ua,
        details={"ids": [str(i) for i in ids]},
    )


def set_logo(
    db: Session,
    ctx: StaffContext,
    tool_id: uuid.UUID,
    logo_url: str,
    *,
    reason: str,
    ip: str | None,
    ua: str | None,
) -> Tool:
    tool = _get(db, tool_id, lock=True)
    tool.logo_url = logo_url
    db.flush()
    _audit(db, ctx, "tools.tool.logo_updated", tool, reason=reason, ip=ip, ua=ua)
    return tool


def get_or_404(db: Session, tool_id: uuid.UUID) -> Tool:
    return _get(db, tool_id)
