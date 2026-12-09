"""Idea Brief (Idea Clarity slices A + B). Every member reads (D-IDEA-2, the canvas rule); founders
and team members edit, re-check, resolve coach suggestions and talk to the Idea Coach. Design: FE
`docs/superpowers/specs/2026-12-02-idea-clarity-design.md`."""

from typing import Any, Literal

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.deps import get_verified_user
from app.core.envelope import success_response
from app.db.models.enums import IDEA_BRIEF_WRITE_ROLES, MembershipRole
from app.db.models.membership import Membership
from app.db.models.startup import Startup
from app.db.models.user import User
from app.db.session import get_db
from app.db.tenancy import require_role, require_workspace
from app.schemas.idea_brief import BriefPatch, BriefRestore
from app.services.ai_cofounder.service import serialize_thread
from app.services.idea_brief import coach
from app.services.idea_brief.recheck import start_recheck
from app.services.idea_brief.service import (
    get_or_create_brief,
    get_version,
    list_versions,
    lock_brief_for_write,
    restore_version,
    serialize_brief,
    serialize_version,
    update_brief,
)

router = APIRouter()
_reader = require_workspace  # IDEA_BRIEF_READ_ROLES = every member
_editor = require_role(*sorted(IDEA_BRIEF_WRITE_ROLES))
# The coach is an AI chat: the AI Co-Founder's chat roles (founder, team member).
_coach_access = require_role(MembershipRole.founder, MembershipRole.team_member)
_CHAT_ROLES = frozenset({MembershipRole.founder, MembershipRole.team_member})


def _startup(db: Session, membership: Membership) -> Startup:
    return db.query(Startup).filter(Startup.id == membership.startup_id).one()


def _brief_out(db: Session, brief: Any, membership: Membership, user: User) -> dict[str, Any]:
    """The brief plus the caller's own coach conversation (null when none, and always null for a
    role that can't open the coach) and the workspace's free coach allowance (D-IDEA-7)."""
    conv = (
        coach.coach_conversation(db, membership.startup_id, user.id)
        if membership.role in _CHAT_ROLES
        else None
    )
    return {
        **serialize_brief(db, brief),
        "coach_conversation_id": str(conv.id) if conv else None,
        "coach_allowance": coach.allowance(brief),
    }


@router.get("")
def get_brief(
    membership: Membership = Depends(_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    brief = get_or_create_brief(db, _startup(db, membership))
    db.commit()  # the lazy seed persists
    return success_response(_brief_out(db, brief, membership, user))


@router.patch("")
def patch_brief(
    body: BriefPatch,
    membership: Membership = Depends(_editor),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    brief = lock_brief_for_write(db, _startup(db, membership))
    saved = update_brief(
        db,
        brief,
        expected_version=body.version,
        areas_patch=(
            {k: v.model_dump() for k, v in body.areas.items()} if body.areas is not None else None
        ),
        assumptions=(
            [a.model_dump() for a in body.assumptions] if body.assumptions is not None else None
        ),
        user=user,
        role=membership.role,
    )
    db.commit()
    return success_response(_brief_out(db, saved, membership, user))


@router.get("/versions")
def get_versions(
    membership: Membership = Depends(_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    brief = get_or_create_brief(db, _startup(db, membership))
    db.commit()
    return success_response({"versions": [serialize_version(v) for v in list_versions(db, brief)]})


@router.get("/versions/{version}")
def get_one_version(
    version: int,
    membership: Membership = Depends(_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    brief = get_or_create_brief(db, _startup(db, membership))
    db.commit()
    return success_response(serialize_version(get_version(db, brief, version), full=True))


@router.post("/versions/{version}/restore")
def restore(
    version: int,
    body: BriefRestore,
    membership: Membership = Depends(_editor),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    brief = lock_brief_for_write(db, _startup(db, membership))
    saved = restore_version(db, brief, version, expected_version=body.version, user=user)
    db.commit()
    return success_response(_brief_out(db, saved, membership, user))


@router.post("/areas/{key}/suggestion/{op}")
def resolve_suggestion(
    key: str,
    op: Literal["accept", "dismiss"],
    membership: Membership = Depends(_editor),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Accept (the coach's wording replaces the area) or dismiss its pending suggestion. 404 when
    the area is unknown or nothing is pending."""
    saved = coach.resolve_suggestion(
        db, _startup(db, membership), key, accept=op == "accept", user=user, role=membership.role
    )
    db.commit()
    return success_response(_brief_out(db, saved, membership, user))


@router.post("/recheck", status_code=202)
def recheck(
    membership: Membership = Depends(_editor),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Re-check my brief: queue `idea.brief.assess`. Poll `GET /jobs/{job_id}`, then re-read the
    brief. 409 RECHECK_IN_PROGRESS while one runs; 429 AI_BUDGET_EXHAUSTED when today's budget is
    spent."""
    job = start_recheck(db, _startup(db, membership))
    db.commit()
    return success_response({"job_id": str(job.id), "status": job.status.value})


@router.post("/coach")
def start_coach(
    membership: Membership = Depends(_coach_access),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> JSONResponse:
    """Start (201, with the canned opener) or resume (200) the caller's Idea Coach conversation,
    in the AI chat shape. Answer it with `POST /ai/conversations/{id}/messages` (optional
    `focus`)."""
    conv, created = coach.start_coach(db, _startup(db, membership), user)
    db.commit()
    return JSONResponse(
        status_code=201 if created else 200,
        content=success_response(serialize_thread(db, conv)),
    )
