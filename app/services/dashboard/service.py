import base64
import binascii
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.db.models.activity import ActivityLog
from app.db.models.dashboard import DailyBriefing
from app.db.models.enums import (
    ASSESSMENT_ROLES,
    BRIEFING_ROLES,
    MISSION_ROLES,
    BriefingStatus,
    MembershipRole,
    MissionTaskStatus,
    RoadmapStatus,
)
from app.db.models.health_score import HealthScore
from app.db.models.mission import Mission, MissionTask
from app.db.models.roadmap import Roadmap, RoadmapMilestone, RoadmapPhase
from app.db.models.startup import Startup
from app.db.models.user import User, UserProfile
from app.platform.activity import activity_visibility_filter, serialize_activity
from app.platform.jobs import job_dispatcher
from app.services.ai_preferences import get_prefs
from app.services.dashboard.briefing import serialize_blocks
from app.services.dashboard.kpi_history import trend
from app.services.dashboard.kpis import kpi_metrics
from app.services.health_score.service import get_overview, latest_completed_result
from app.services.idea_brief.service import clarity_summary
from app.services.mission.service import (
    get_or_generate_today,
    mission_empty_reason,
    serialize_mission,
    streak,
)

UPCOMING_WINDOW_DAYS = 7

_BRIEFING_EMPTY = (
    "I'll have your first briefing ready tomorrow morning once I've seen a full day "
    "of your workspace."
)
_RISKS_EMPTY = "No open risks. I'm watching runway, deadlines, and pipeline for you."
_OPPS_EMPTY = "Opportunities I spot (grants, quick wins, market signals) will show up here."
_BRIEFING_GENERATING = "Putting together your briefing…"


def _salutation(now: datetime) -> str:
    h = now.hour
    if h < 12:
        return "Good morning"
    if h < 18:
        return "Good afternoon"
    return "Good evening"


def _first_name(user: User) -> str:
    name = (user.profile.full_name if user.profile else None) or ""
    return name.split(" ")[0] if name else ""


def _section(fn: Any) -> Any:
    """Run fn(), collapsing any exception to {"error": True}.

    Used ONLY for `health`: `get_overview` commits internally
    (app/services/health_score/service.py:190), and an internal `commit()` issued from
    inside a SAVEPOINT block (see `_section_isolated` below) breaks the SAVEPOINT --
    so `health` can't use the savepoint-wrapped variant every other section uses.
    """
    try:
        return fn()
    except Exception:  # noqa: BLE001 - per-card isolation: one failure must not 500 the page
        return {"error": True}


def _section_isolated(db: Session, fn: Any) -> Any:
    """Like `_section`, but also isolates DB statement errors, not just Python-level ones.

    A failed flush/statement (e.g. a unique-constraint violation) marks the *whole*
    shared `Session` rollback-only. Without isolation, every later section would then
    raise `PendingRollbackError`, and so would the endpoint's final `db.commit()`
    (app/api/v1/endpoints/dashboard.py:37) -- one card's DB error would 500 the entire
    page instead of just that card. Running fn() inside its own SAVEPOINT means a
    failure only rolls back that SAVEPOINT, leaving the outer session -- and every
    other section -- usable.

    NOT used for `health` (see `_section`'s docstring).
    """
    try:
        with db.begin_nested():
            return fn()
    except Exception:  # noqa: BLE001 - per-card isolation: one failure must not 500 the page
        return {"error": True}


def _upcoming(db: Session, startup: Startup) -> list[dict[str, Any]]:
    today = date.today()
    rows = (
        db.query(RoadmapMilestone)
        .join(RoadmapPhase, RoadmapMilestone.phase_id == RoadmapPhase.id)
        .join(Roadmap, RoadmapPhase.roadmap_id == Roadmap.id)
        .filter(Roadmap.startup_id == startup.id)
        .filter(RoadmapMilestone.due_on >= today)
        .filter(RoadmapMilestone.due_on <= today + timedelta(days=UPCOMING_WINDOW_DAYS))
        .filter(RoadmapMilestone.status != RoadmapStatus.done)
        .order_by(RoadmapMilestone.due_on.asc())
        .all()
    )
    result = []
    for m in rows:
        # Narrows Optional[date] for mypy. The `due_on >= today` filter above makes
        # None unreachable, so this documents an invariant rather than guarding a
        # real case. Kept as an assert rather than a silent `continue` so a violated
        # invariant stays loud; the service is not run with -O.
        assert m.due_on is not None  # nosec B101
        result.append(
            {
                "id": str(m.id),
                "title": m.title,
                "due_on": m.due_on.isoformat(),
                "milestone_id": str(m.id),
            }
        )
    return result


def tasks_done_this_week(db: Session, startup: Startup) -> int:
    # Keyed on `MissionTask.completed_at`, not the owning Mission's `mission_date`:
    # `complete_task` (app/services/mission/service.py) is the only production path that
    # sets `status=done`, and it always sets `completed_at` atomically in the same call —
    # so a task can be dated to a mission from over a week ago yet genuinely completed
    # today, and that must count. `completed_at` is tz-aware (DateTime(timezone=True)), so
    # `since` must be tz-aware too or the comparison raises/misbehaves against Postgres.
    since = datetime.now(UTC) - timedelta(days=7)
    return (
        db.query(MissionTask)
        .join(Mission, MissionTask.mission_id == Mission.id)
        .filter(Mission.startup_id == startup.id)
        .filter(MissionTask.status == MissionTaskStatus.done)
        .filter(MissionTask.completed_at >= since)
        .count()
    )


def _get_or_generate_today_race_safe(db: Session, startup: Startup) -> Mission | None:
    """Race-safe wrapper around `get_or_generate_today`.

    `get_or_generate_today` (app/services/mission/service.py:84-106) does an unguarded
    check-then-INSERT against the `uq_mission_startup_date` unique constraint. Two
    concurrent first-loads-of-the-day for the same startup (two summary polls, or a
    summary racing `GET /missions/today`) can both pass its `existing is None` check and
    both INSERT -- the loser's flush raises `IntegrityError`. Run the call inside a
    SAVEPOINT so a losing racer rolls back only its own attempt, then re-select today's
    mission: under READ COMMITTED the winner's now-committed row is visible.
    """
    try:
        with db.begin_nested():
            return get_or_generate_today(db, startup)
    except IntegrityError:
        return db.query(Mission).filter_by(startup_id=startup.id, mission_date=date.today()).first()


def _mission_section(db: Session, startup: Startup) -> Any:
    m = _get_or_generate_today_race_safe(db, startup)
    if m is None:
        return None
    return {
        **serialize_mission(db, m, streak(db, startup)),
        # Why the task list is empty (weekend_off / all_caught_up), or None (PRD 04.5).
        "empty_reason": mission_empty_reason(db, startup, m),
    }


def gather_briefing_context(db: Session, startup: Startup) -> dict[str, Any]:
    """Read-only context for the AI briefing prompt (Task 4's worker handler). Keys match
    `build_dashboard_briefing_messages`'s kwargs exactly (app/services/dashboard/ai_briefing.py)."""
    hs = db.query(HealthScore).filter_by(startup_id=startup.id).first()
    today_mission = (
        db.query(Mission).filter_by(startup_id=startup.id, mission_date=date.today()).first()
    )
    if today_mission is not None:
        tasks = db.query(MissionTask).filter_by(mission_id=today_mission.id).all()
        mission_total = len(tasks)
        mission_done = sum(1 for t in tasks if t.status == MissionTaskStatus.done)
    else:
        mission_total = mission_done = 0
    return {
        "name": startup.name,
        "industry": startup.industry,
        "stage": startup.stage.value if startup.stage else None,
        "health_band": hs.band if hs else None,
        "mission_total": mission_total,
        "mission_done": mission_done,
        "upcoming_count": len(_upcoming(db, startup)),
        "tasks_done_week": tasks_done_this_week(db, startup),
        **_finance_context(db, startup),
    }


def _finance_context(db: Session, startup: Startup) -> dict[str, Any]:
    """Real runway/revenue for the briefing prompt, so "watching runway" is grounded.

    Read with founder visibility: the briefing is one shared row per workspace, generated by
    the worker (not on behalf of a viewer). It carries no figures back to the dashboard; the
    KPI tiles do their own role gating.
    """
    m = kpi_metrics(db, startup, MembershipRole.founder)
    runway, revenue = m["runway"], m["revenue"]
    rev = None
    if revenue.get("status") == "ok":
        rev = f"{revenue['value_minor'] / 100:,.0f} {revenue['currency']}"
    return {
        "runway_months": runway.get("months") if runway.get("status") == "ok" else None,
        "runway_status": runway.get("status"),
        "monthly_revenue": rev,
    }


def get_or_generate_briefing(db: Session, startup: Startup) -> DailyBriefing | None:
    """Return today's briefing, generating a `generating` row + enqueuing the AI job on the
    first load of the day. Returns None when no kickoff assessment exists (caller renders the
    static empty block). Idempotent per (startup, day): the AI job is enqueued only on the
    create path, never for an existing (cached or race-losing) row.
    """
    if latest_completed_result(db, startup.id) is None:
        return None
    today = date.today()
    existing = db.query(DailyBriefing).filter_by(startup_id=startup.id, briefing_date=today).first()
    if existing is not None:
        return existing
    try:
        with db.begin_nested():
            row = DailyBriefing(
                startup_id=startup.id,
                briefing_date=today,
                status=BriefingStatus.generating,
                briefing=_BRIEFING_GENERATING,
                risks=_BRIEFING_GENERATING,
                opportunities=_BRIEFING_GENERATING,
            )
            db.add(row)
            db.flush()
    except IntegrityError:  # concurrent first-load won the unique constraint
        return db.query(DailyBriefing).filter_by(startup_id=startup.id, briefing_date=today).first()
    job_dispatcher.enqueue(
        db,
        "ai.dashboard.briefing",
        {"startup_id": str(startup.id), "briefing_date": today.isoformat()},
        startup.id,
    )
    return row


def _briefing_blocks(db: Session, startup: Startup, user: User) -> dict[str, Any]:
    prefs = get_prefs(db, user_id=user.id, startup_id=startup.id)
    if not prefs.daily_briefing:  # their choice: nothing is generated or shown for them
        return {
            "briefing": {"status": "off", "message": None, "id": None, "actions": []},
            "risks": {"status": "off", "message": None, "items": []},
            "opportunities": {"status": "off", "message": None, "items": []},
        }
    blocks = _briefing_blocks_on(db, startup)
    if not prefs.proactive_suggestions:  # AI-suggested next steps and quick wins stay hidden
        blocks["briefing"] = {**blocks["briefing"], "actions": []}
        blocks["opportunities"] = {"status": "off", "message": None, "items": []}
    return blocks


def _briefing_blocks_on(db: Session, startup: Startup) -> dict[str, Any]:
    row = _section_isolated(db, lambda: get_or_generate_briefing(db, startup))
    if not isinstance(row, DailyBriefing):  # None (no assessment) or {"error": True}
        return {
            "briefing": {"status": "empty", "message": _BRIEFING_EMPTY, "id": None, "actions": []},
            "risks": {"status": "empty", "message": _RISKS_EMPTY, "items": []},
            "opportunities": {"status": "empty", "message": _OPPS_EMPTY, "items": []},
        }
    return serialize_blocks(row)


# BRIEFING_ROLES (imported above): the AI briefing reads real finance figures (see
# _finance_context), so its prose must not reach roles that can't open Finance/Marketing
# (investor, mentor, advisors, accountant).


def _restricted_briefing_blocks() -> dict[str, Any]:
    return {
        "briefing": {"status": "restricted", "message": None, "id": None, "actions": []},
        "risks": {"status": "restricted", "message": None, "items": []},
        "opportunities": {"status": "restricted", "message": None, "items": []},
    }


def get_summary(
    db: Session, startup: Startup, user: User, *, role: MembershipRole
) -> dict[str, Any]:
    return {
        "greeting": {
            "salutation": _salutation(datetime.now()),
            "first_name": _first_name(user),
            "startup_name": startup.name,
        },
        "health": _section(lambda: get_overview(db, startup)),
        # D-MIS-8: only roles that can open Today's Mission get it. Everyone else gets
        # `mission: null` + `mission_status: "restricted"`, and nothing is lazily generated for them.
        "mission": (
            _section_isolated(db, lambda: _mission_section(db, startup))
            if role in MISSION_ROLES
            else None
        ),
        "mission_status": "ok" if role in MISSION_ROLES else "restricted",
        "upcoming": _section_isolated(db, lambda: _upcoming(db, startup)),
        "kpis": _section_isolated(
            db,
            lambda: {
                # Mission-task counts follow the mission read gate (D-MIS-8); other roles get
                # nulls, which the FE renders as the same placeholder as the legacy scalars.
                "tasks_done_this_week": (
                    tasks_done_this_week(db, startup) if role in MISSION_ROLES else None
                ),
                "tasks_trend": (
                    trend(db, startup.id, "tasks_done_week", tasks_done_this_week(db, startup))
                    if role in MISSION_ROLES
                    else None
                ),
                "metrics": kpi_metrics(db, startup, role),
                # Legacy scalars, kept null: the pre-`metrics` FE renders these as an honest
                # placeholder, so it keeps working until it moves onto `metrics`.
                "revenue": None,
                "runway": None,
                "pipeline_value": None,
                "campaign_performance": None,
            },
        ),
        # Idea Clarity (D-IDEA-2): every member may read the brief, so every role gets this.
        "idea_clarity": _section_isolated(db, lambda: clarity_summary(db, startup)),
        "calibration": _section_isolated(
            db,
            lambda: {
                # D-ASM-1: whether an assessment exists is assessment data; null when not readable.
                "assessment_complete": (
                    latest_completed_result(db, startup.id) is not None
                    if role in ASSESSMENT_ROLES
                    else None
                )
            },
        ),
        **(
            _briefing_blocks(db, startup, user)
            if role in BRIEFING_ROLES
            else _restricted_briefing_blocks()
        ),
    }


def _encode_cursor(created_at: datetime, row_id: uuid.UUID) -> str:
    return base64.urlsafe_b64encode(f"{created_at.isoformat()}|{row_id}".encode()).decode()


def _decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        raw = base64.urlsafe_b64decode(cursor.encode()).decode()
        ts, row_id = raw.split("|", 1)
        return datetime.fromisoformat(ts), uuid.UUID(row_id)
    except (ValueError, binascii.Error, UnicodeDecodeError) as exc:
        raise AppError(
            "VALIDATION_ERROR",
            "Invalid pagination cursor.",
            422,
            field_errors=[{"field": "cursor", "message": "This page link is no longer valid."}],
        ) from exc


def get_activity(
    db: Session,
    startup: Startup,
    role: MembershipRole,
    cursor: str | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    limit = max(1, min(limit, 50))
    q = (
        db.query(ActivityLog, UserProfile.full_name)
        .outerjoin(UserProfile, UserProfile.user_id == ActivityLog.actor_user_id)
        .filter(ActivityLog.startup_id == startup.id, activity_visibility_filter(role))
        .order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc())
    )
    if cursor:
        c_ts, c_id = _decode_cursor(cursor)
        q = q.filter(
            (ActivityLog.created_at < c_ts)
            | ((ActivityLog.created_at == c_ts) & (ActivityLog.id < c_id))
        )
    rows = q.limit(limit + 1).all()
    has_more = len(rows) > limit
    rows = rows[:limit]

    items = [serialize_activity(row, full_name) for row, full_name in rows]
    next_cursor = None
    if has_more and rows:
        last, _ = rows[-1]
        next_cursor = _encode_cursor(last.created_at, last.id)
    return {"items": items, "next_cursor": next_cursor}
