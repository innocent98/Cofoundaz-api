"""Idea Brief service (Idea Clarity slice A): seed, read, edit, version, restore, summarise.

Rules:
  * One brief per workspace, created lazily on first read and seeded from onboarding (the
    one-liner and the onboarding notes go into `problem`); no model call anywhere in this slice.
  * Each stored area keeps the *assessed* level (set by the coach / re-check in slice B, never by a
    client); what is shown is that level capped by the code floors (`areas.effective_level`).
  * Writes use optimistic concurrency (`version`); each write is a snapshot (cap 50, D-BB-1).
  * Summaries for the dashboard and Validation are pure reads: they never create the row.
"""

import datetime as dt
import uuid
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, BriefVersionConflict, NotFound
from app.db.models.enums import MembershipRole, RiskLevel, StartupStage
from app.db.models.idea_brief import IdeaBrief, IdeaBriefVersion
from app.db.models.startup import Startup
from app.db.models.user import User
from app.platform.events import event_bus
from app.services.business.service import person
from app.services.idea_brief.areas import (
    AREA_KEYS,
    AREAS,
    AREAS_BY_KEY,
    MAX_AREA_CHARS,
    effective_level,
)

MAX_BRIEF_VERSIONS = 50
MAX_ASSUMPTIONS = 5
MAX_STATEMENT_CHARS = 200
ACTOR_KINDS = ("onboarding", "founder", "team_member", "coach", "recheck", "restore")


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def _iso(value: dt.datetime | None) -> str | None:
    return value.isoformat() if value else None


def _blank() -> dict[str, Any]:
    return {
        "text": "",
        "assessed_level": None,  # slice B: the coach / re-check writes it; clients never do
        "hint": None,  # slice B: the coach's one-line "what's missing"
        "source": None,  # onboarding | founder | team_member | coach | restore
        "updated_by_id": None,
        "updated_at": None,
        "checked_at": None,  # when an assessment last looked at this area
        "coach_written_at": None,
        "suggested_text": None,  # slice B: coach wording held back because a person edited it
        "suggested_at": None,
        "suggested_level": None,  # the coach's grade of its suggested wording
        "suggested_hint": None,
    }


def seed_areas(startup: Startup) -> dict[str, dict[str, Any]]:
    """The six areas as onboarding left them: the one-liner (+ notes) is the problem statement."""
    areas = {key: _blank() for key in AREA_KEYS}
    notes = startup.profile.notes if startup.profile else None
    parts = [p.strip() for p in (startup.description, notes) if p and p.strip()]
    if parts:
        areas["problem"].update(
            text="\n\n".join(parts)[:MAX_AREA_CHARS].strip(),
            source="onboarding",
            updated_at=_now().isoformat(),
        )
    return areas


def _levels(areas: dict[str, dict[str, Any]]) -> dict[str, tuple[str, str | None]]:
    return {
        key: effective_level(
            key,
            (areas.get(key) or {}).get("text") or "",
            (areas.get(key) or {}).get("assessed_level"),
        )
        for key in AREA_KEYS
    }


def clarity(areas: dict[str, dict[str, Any]]) -> dict[str, Any]:
    levels = _levels(areas)
    return {
        "clear_count": sum(1 for lvl, _ in levels.values() if lvl == "clear"),
        "total": len(AREA_KEYS),
        "rough_keys": [k for k in AREA_KEYS if levels[k][0] == "rough"],
        "missing_keys": [k for k in AREA_KEYS if levels[k][0] == "missing"],
    }


def is_all_clear(areas: dict[str, dict[str, Any]]) -> bool:
    """D-IDEA-6: every area clear, or all but one with the riskiest assumption among the clear."""
    levels = _levels(areas)
    clear = sum(1 for lvl, _ in levels.values() if lvl == "clear")
    total = len(AREA_KEYS)
    return clear == total or (clear == total - 1 and levels["riskiest_assumption"][0] == "clear")


def _mark_first_all_clear(db: Session, brief: IdeaBrief) -> None:
    """The first time the brief is clear (slice C): stamp it, ask "Move to the Validation stage?"
    when the stage is still `idea`, and publish `idea_brief.all_clear` (the in-app notification).
    Never again after that, even if the brief later drops and clears once more."""
    if brief.first_all_clear_at is not None or not is_all_clear(brief.areas):
        return
    brief.first_all_clear_at = _now()
    stage = db.query(Startup.stage).filter(Startup.id == brief.startup_id).scalar()
    suggest = stage == StartupStage.idea
    if suggest and brief.stage_suggestion is None:
        brief.stage_suggestion = "pending"
    db.flush()
    event_bus.publish(
        db,
        "idea_brief.all_clear",
        {
            "startup_id": str(brief.startup_id),
            "clear_count": brief.clear_count,
            "stage_suggested": suggest,
        },
    )


def _snapshot(db: Session, brief: IdeaBrief, *, actor_kind: str, user_id: uuid.UUID | None) -> None:
    db.add(
        IdeaBriefVersion(
            brief_id=brief.id,
            version=brief.version,
            areas={k: dict(v) for k, v in brief.areas.items()},
            assumptions=list(brief.assumptions),
            actor_kind=actor_kind,
            actor_user_id=user_id,
        )
    )
    db.flush()
    stale = [
        v.id
        for v in db.query(IdeaBriefVersion.id)
        .filter_by(brief_id=brief.id)
        .order_by(IdeaBriefVersion.version.desc())
        .offset(MAX_BRIEF_VERSIONS)
        .all()
    ]
    if stale:
        db.query(IdeaBriefVersion).filter(IdeaBriefVersion.id.in_(stale)).delete(
            synchronize_session=False
        )


def find_brief(db: Session, startup_id: uuid.UUID) -> IdeaBrief | None:
    return db.query(IdeaBrief).filter_by(startup_id=startup_id).first()


def get_or_create_brief(db: Session, startup: Startup) -> IdeaBrief:
    """Lazily fetch or create (and seed) the workspace's brief, race-safe like the canvases: a
    losing concurrent insert rolls back only its savepoint and re-reads the winner's row."""
    row = find_brief(db, startup.id)
    if row is not None:
        return row
    try:
        with db.begin_nested():
            areas = seed_areas(startup)
            row = IdeaBrief(
                startup_id=startup.id,
                areas=areas,
                assumptions=[],
                version=1,
                clear_count=clarity(areas)["clear_count"],
            )
            db.add(row)
            db.flush()
            _snapshot(db, row, actor_kind="onboarding", user_id=None)
    except IntegrityError:
        row = db.query(IdeaBrief).filter_by(startup_id=startup.id).one()
    return row


def _invalid(field: str, message: str) -> AppError:
    return AppError(
        "VALIDATION_ERROR", message, 422, field_errors=[{"field": field, "message": message}]
    )


def _clean_areas(patch: dict[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    for key, body in patch.items():
        if key not in AREAS_BY_KEY:
            raise _invalid(f"areas.{key}", f"'{key}' is not an area of the idea brief.")
        text = str(body.get("text") or "").strip() if body else ""
        if len(text) > MAX_AREA_CHARS:
            raise _invalid(f"areas.{key}.text", f"Keep it under {MAX_AREA_CHARS} characters.")
        out[key] = text
    return out


def _clean_assumptions(items: list[dict[str, Any]]) -> list[dict[str, str]]:
    if len(items) > MAX_ASSUMPTIONS:
        raise _invalid("assumptions", f"Keep at most {MAX_ASSUMPTIONS} assumptions.")
    out: list[dict[str, str]] = []
    for i, item in enumerate(items):
        statement = " ".join(str(item.get("statement") or "").split())
        if not statement:
            raise _invalid(f"assumptions.{i}.statement", "An assumption needs a statement.")
        if len(statement) > MAX_STATEMENT_CHARS:
            raise _invalid(
                f"assumptions.{i}.statement", f"Keep it under {MAX_STATEMENT_CHARS} characters."
            )
        try:
            risk = RiskLevel(item.get("risk") or RiskLevel.medium)
        except ValueError:
            raise _invalid(f"assumptions.{i}.risk", "Risk is low, medium or high.") from None
        out.append({"statement": statement, "risk": risk.value})
    return out


def _actor_kind(role: MembershipRole) -> str:
    return "founder" if role == MembershipRole.founder else "team_member"


def lock_brief_for_write(db: Session, startup: Startup) -> IdeaBrief:
    """The brief, created if needed, re-read under a row lock (`SELECT ... FOR UPDATE`) with fresh
    column values. Two concurrent writes on the same `version` then run one after the other: the
    second sees the bumped version and gets 409 instead of racing to the same snapshot number."""
    row = get_or_create_brief(db, startup)
    return (
        db.query(IdeaBrief)
        .filter(IdeaBrief.id == row.id)
        .with_for_update()
        .populate_existing()
        .one()
    )


def _commit_write(
    db: Session,
    brief: IdeaBrief,
    *,
    areas: dict[str, dict[str, Any]],
    assumptions: list[dict[str, str]],
    actor_kind: str,
    user_id: uuid.UUID | None,
    changed: list[str],
    assumptions_changed: bool,
) -> IdeaBrief:
    try:
        with db.begin_nested():
            brief.areas = areas  # a new object, so the JSONB change is tracked
            brief.assumptions = assumptions
            brief.version += 1
            brief.clear_count = clarity(areas)["clear_count"]
            brief.updated_by_id = user_id
            db.flush()
            _snapshot(db, brief, actor_kind=actor_kind, user_id=user_id)
    except IntegrityError:
        # Safety net behind the row lock: a concurrent write already took this version number
        # (`uq_idea_brief_version`). Report it as the conflict it is, never as a 500.
        raise BriefVersionConflict() from None
    _mark_first_all_clear(db, brief)
    event_bus.publish(
        db,
        "idea_brief.updated",
        {
            "startup_id": str(brief.startup_id),
            "version": brief.version,
            "changed": changed,
            "assumptions_changed": assumptions_changed,
            "actor_kind": actor_kind,
            "clear_count": brief.clear_count,
        },
    )
    return brief


def update_brief(
    db: Session,
    brief: IdeaBrief,
    *,
    expected_version: int,
    areas_patch: dict[str, Any] | None,
    assumptions: list[dict[str, Any]] | None,
    user: User,
    role: MembershipRole,
) -> IdeaBrief:
    """A person's edit. Only the areas sent change; levels are never set by the client. A request
    that changes nothing is a no-op (no new version, no event)."""
    if expected_version != brief.version:
        raise BriefVersionConflict()
    texts = _clean_areas(areas_patch or {})
    new_assumptions = (
        _clean_assumptions(assumptions) if assumptions is not None else list(brief.assumptions)
    )
    areas = {k: dict(v) for k, v in brief.areas.items()}
    now = _now().isoformat()
    changed: list[str] = []
    for key, text in texts.items():
        area = areas.setdefault(key, _blank())
        if (area.get("text") or "") == text:
            continue
        area.update(
            text=text,
            source=_actor_kind(role),
            updated_by_id=str(user.id),
            updated_at=now,
            # a pending coach suggestion was about the old text: accepting it now would overwrite
            # the person's new words (review L1)
            suggested_text=None,
            suggested_at=None,
            suggested_level=None,
            suggested_hint=None,
        )
        if not text:  # cleared: nothing left to have been assessed
            area.update(assessed_level=None, hint=None, checked_at=None)
        changed.append(key)
    assumptions_changed = new_assumptions != list(brief.assumptions)
    if not changed and not assumptions_changed:
        return brief
    return _commit_write(
        db,
        brief,
        areas=areas,
        assumptions=new_assumptions,
        actor_kind=_actor_kind(role),
        user_id=user.id,
        changed=[k for k in AREA_KEYS if k in changed],
        assumptions_changed=assumptions_changed,
    )


def list_versions(db: Session, brief: IdeaBrief) -> list[IdeaBriefVersion]:
    return (
        db.query(IdeaBriefVersion)
        .filter_by(brief_id=brief.id)
        .order_by(IdeaBriefVersion.version.desc())
        .all()
    )


def get_version(db: Session, brief: IdeaBrief, version: int) -> IdeaBriefVersion:
    row = db.query(IdeaBriefVersion).filter_by(brief_id=brief.id, version=version).first()
    if row is None:
        raise NotFound()
    return row


def restore_version(
    db: Session, brief: IdeaBrief, version: int, *, expected_version: int, user: User
) -> IdeaBrief:
    """Write an old snapshot back as a NEW version (history is never rewritten)."""
    snap = get_version(db, brief, version)
    if expected_version != brief.version:
        raise BriefVersionConflict()
    areas = {key: dict(snap.areas.get(key) or _blank()) for key in AREA_KEYS}
    changed = [
        k
        for k in AREA_KEYS
        if (areas[k].get("text") or "") != (brief.areas.get(k) or {}).get("text")
    ]
    # Slice B (review L2): an area's grade travels in the snapshot with the text it graded, so it
    # is kept (floors still cap it). A restored text is a person's choice: the coach may only
    # suggest over it. Pending suggestions were about other text, so they are dropped.
    now = _now().isoformat()
    for key in AREA_KEYS:
        areas[key].update(
            suggested_text=None, suggested_at=None, suggested_level=None, suggested_hint=None
        )
        if key in changed and areas[key].get("text"):
            areas[key].update(source="restore", updated_by_id=str(user.id), updated_at=now)
    return _commit_write(
        db,
        brief,
        areas=areas,
        assumptions=list(snap.assumptions),
        actor_kind="restore",
        user_id=user.id,
        changed=changed,
        assumptions_changed=list(snap.assumptions) != list(brief.assumptions),
    )


# --- read models -------------------------------------------------------------------------------


def _people(db: Session, ids: set[str]) -> dict[str, dict | None]:
    uuids = []
    for raw in ids:
        try:
            uuids.append(uuid.UUID(raw))
        except (TypeError, ValueError):
            continue
    users = db.query(User).filter(User.id.in_(uuids)).all() if uuids else []
    return {str(u.id): person(u) for u in users}


def _edited_since_check(area: dict[str, Any]) -> bool:
    if not (area.get("text") or ""):
        return False
    checked, updated = area.get("checked_at"), area.get("updated_at")
    return checked is None or (updated is not None and updated > checked)


def serialize_area(key: str, area: dict[str, Any], people: dict[str, dict | None]) -> dict:
    d = AREAS_BY_KEY[key]
    text = area.get("text") or ""
    level, hint = effective_level(key, text, area.get("assessed_level"), area.get("hint"))
    suggestion = (
        {
            "text": area["suggested_text"],
            "level": effective_level(key, area["suggested_text"], area.get("suggested_level"))[0],
            "suggested_at": area.get("suggested_at"),
        }
        if area.get("suggested_text")
        else None
    )
    return {
        "key": key,
        "label": d.label,
        "question": d.question,
        "text": text,
        "level": level,
        # the floor's reason when it caps the level, else the assessment's own hint
        "hint": hint,
        "source": area.get("source"),
        "updated_by": people.get(area.get("updated_by_id") or ""),
        "updated_at": area.get("updated_at"),
        "edited_since_check": _edited_since_check(area),
        "suggestion": suggestion,
    }


def serialize_brief(db: Session, brief: IdeaBrief) -> dict:
    areas = brief.areas or {}
    ids = {a.get("updated_by_id") for a in areas.values() if a.get("updated_by_id")}
    people = _people(db, {i for i in ids if i})
    return {
        "id": str(brief.id),
        "version": brief.version,
        "clarity": clarity(areas),
        "areas": [serialize_area(a.key, areas.get(a.key) or _blank(), people) for a in AREAS],
        "assumptions": list(brief.assumptions),
        "updated_at": _iso(brief.updated_at),
        "updated_by": person(brief.updated_by),
    }


def serialize_version(v: IdeaBriefVersion, *, full: bool = False) -> dict:
    out: dict[str, Any] = {
        "version": v.version,
        "actor_kind": v.actor_kind,
        "actor": person(v.actor),
        "created_at": _iso(v.created_at),
        "clarity": clarity(v.areas or {}),
    }
    if full:
        out["areas"] = [
            {"key": a.key, "label": a.label, "text": (v.areas.get(a.key) or {}).get("text") or ""}
            for a in AREAS
        ]
        out["assumptions"] = list(v.assumptions)
    return out


def clarity_summary(db: Session, startup: Startup) -> dict[str, Any]:
    """`{has_brief, clear_count, total, rough_keys, missing_keys}` for the dashboard card and the
    Validation banner. A pure read: with no brief yet it reports what the seed would be."""
    brief = find_brief(db, startup.id)
    areas = brief.areas if brief is not None else seed_areas(startup)
    return {"has_brief": brief is not None, **clarity(areas)}
