"""Idea Clarity slice C (D-IDEA-6): "Move to the Validation stage?".

The question is raised once, by `service._mark_first_all_clear`, the first time the brief is clear
(6/6, or 5/6 with the riskiest assumption clear) while the workspace's stage is `idea`. Only a
founder answers it. Yes moves the stage to `validation` and *offers* the roadmap change (the
validation-stage roadmap templates the founder may apply); nothing is applied for them. No hides
it for good.
"""

import datetime as dt
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFound
from app.db.models.enums import StartupStage
from app.db.models.idea_brief import IdeaBrief
from app.db.models.roadmap import Roadmap
from app.db.models.startup import Startup
from app.platform.audit import write_audit
from app.platform.events import event_bus
from app.services.idea_brief.service import lock_brief_for_write
from app.services.roadmap.gallery import GALLERY_TEMPLATES, template_counts

TO_STAGE = StartupStage.validation


def suggestion_out(brief: IdeaBrief, startup: Startup) -> dict[str, Any] | None:
    """The pending question, or null. A suggestion whose stage was changed elsewhere since (in
    Settings) is no longer shown: the founder already moved on."""
    if brief.stage_suggestion != "pending" or startup.stage != StartupStage.idea:
        return None
    return {
        "status": "pending",
        "from_stage": StartupStage.idea.value,
        "to_stage": TO_STAGE.value,
        "raised_at": brief.first_all_clear_at.isoformat() if brief.first_all_clear_at else None,
    }


def roadmap_offer(db: Session, startup: Startup) -> dict[str, Any]:
    """What the FE offers after a yes: the roadmap templates for the new stage, never applied
    here. Apply one with `POST /roadmap/templates/{id}/apply`."""
    roadmap = db.query(Roadmap).filter(Roadmap.startup_id == startup.id).first()
    applied = set(roadmap.applied_template_keys) if roadmap else set()
    templates = []
    for tid, tmpl in GALLERY_TEMPLATES.items():
        if tmpl["stage"] != TO_STAGE.value:
            continue
        milestones, tasks = template_counts(tmpl)
        templates.append(
            {
                "id": tid,
                "title": tmpl["title"],
                "milestone_count": milestones,
                "task_count": tasks,
                "applied": tid in applied,
            }
        )
    return {"stage": TO_STAGE.value, "has_roadmap": roadmap is not None, "templates": templates}


class StageAlreadyChanged(AppError):  # noqa: N818
    """Raised after the stale question was closed: the caller commits, then lets it propagate."""

    code, http_status = "STAGE_ALREADY_CHANGED", 409
    message = "Your stage was already changed, so there is nothing to move."


def resolve(db: Session, startup: Startup, *, accept: bool, user_id: uuid.UUID) -> dict[str, Any]:
    """Answer the pending question. 404 when none is pending.

    Locks the brief and then the startup row (review L4), so a concurrent Settings change of the
    stage is either seen here or waits for this to finish, never silently undone. A yes when the
    stage is no longer `idea` closes the question as `dismissed` (flushed) and raises
    `StageAlreadyChanged` (409); the endpoint commits before re-raising so it stays closed
    (review L5). A yes writes a `workspace.updated` audit row with the founder as actor, like the
    Settings route (review M3)."""
    brief = lock_brief_for_write(db, startup)
    if brief.stage_suggestion != "pending":
        raise NotFound()
    startup = (
        db.query(Startup)
        .filter(Startup.id == startup.id)
        .with_for_update()
        .populate_existing()
        .one()
    )
    brief.stage_suggestion_resolved_at = dt.datetime.now(dt.UTC)
    if accept and startup.stage != StartupStage.idea:
        brief.stage_suggestion = "dismissed"
        db.flush()
        raise StageAlreadyChanged()
    brief.stage_suggestion = "accepted" if accept else "dismissed"
    out: dict[str, Any] = {"stage_suggestion": brief.stage_suggestion, "stage": None}
    if accept:
        previous = startup.stage
        startup.stage = TO_STAGE
        details = {
            "field": "stage",
            "from": previous.value if previous else None,
            "to": TO_STAGE.value,
            "source": "idea_brief",
        }
        write_audit(
            db,
            "workspace.updated",
            actor_user_id=user_id,
            startup_id=startup.id,
            entity_type="startup",
            entity_id=startup.id,
            details=details,
        )
        event_bus.publish(
            db,
            "startup.stage.changed",
            {"startup_id": str(startup.id), **{k: v for k, v in details.items() if k != "field"}},
        )
        out["roadmap_offer"] = roadmap_offer(db, startup)
    db.flush()
    out["stage"] = startup.stage.value if startup.stage else None
    return out
