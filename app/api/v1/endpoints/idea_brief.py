"""Idea Brief (Idea Clarity slice A). Every member reads (D-IDEA-2, the canvas rule); founders and
team members edit. Design: FE `docs/superpowers/specs/2026-12-02-idea-clarity-design.md`."""

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_verified_user
from app.core.envelope import success_response
from app.db.models.enums import IDEA_BRIEF_WRITE_ROLES
from app.db.models.membership import Membership
from app.db.models.startup import Startup
from app.db.models.user import User
from app.db.session import get_db
from app.db.tenancy import require_role, require_workspace
from app.schemas.idea_brief import BriefPatch, BriefRestore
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


def _startup(db: Session, membership: Membership) -> Startup:
    return db.query(Startup).filter(Startup.id == membership.startup_id).one()


@router.get("")
def get_brief(
    membership: Membership = Depends(_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    brief = get_or_create_brief(db, _startup(db, membership))
    db.commit()  # the lazy seed persists
    return success_response(serialize_brief(db, brief))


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
    return success_response(serialize_brief(db, saved))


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
    return success_response(serialize_brief(db, saved))
