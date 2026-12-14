"""Idea Clarity slice C: the Today's Mission nudge. While the brief has fewer than 4 of its 6 areas
clear, the mission generator may add "Clarify your {area} (10 min)", which opens the Idea Coach on
that area. Pure reads, no model call.

Who is nudged: workspaces whose brief exists (it is created the first time anyone opens the Idea
Brief or the coach) and whose stage is idea, validation or unset. A workspace that never opened
the brief is reached by the dashboard card instead, so missions don't change under every existing
workspace at once; a workspace past validation is never nudged (a daily "clarify your idea" would
be noise there). The upcoming-days projection does not show the nudge: it depends on the brief on
the day itself.
"""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.db.models.enums import StartupStage
from app.db.models.startup import Startup
from app.services.idea_brief.areas import AREAS_BY_KEY
from app.services.idea_brief.service import clarity, find_brief

NUDGE_BELOW_CLEAR = 4
NUDGE_STAGES = (None, StartupStage.idea, StartupStage.validation)
ACTION_TYPE = "idea_coach"


@dataclass(frozen=True)
class Nudge:
    area_key: str
    title: str
    reason: str
    action: dict[str, str]


def mission_nudge(db: Session, startup: Startup) -> Nudge | None:
    """The nudge for today, or None. The weakest area is the first missing one in brief order,
    else the first rough one."""
    if startup.stage not in NUDGE_STAGES:
        return None
    brief = find_brief(db, startup.id)
    if brief is None:
        return None
    summary = clarity(brief.areas or {})
    if summary["clear_count"] >= NUDGE_BELOW_CLEAR:
        return None
    weakest = (summary["missing_keys"] or summary["rough_keys"] or [None])[0]
    if weakest is None:
        return None
    label = AREAS_BY_KEY[weakest].label
    return Nudge(
        area_key=weakest,
        title=f"Clarify your {label.lower()} (10 min)",
        reason=(
            f"Your idea brief has {summary['clear_count']} of {summary['total']} areas clear. "
            "The Idea Coach will ask you a few questions."
        ),
        action={"type": ACTION_TYPE, "focus": weakest},
    )
