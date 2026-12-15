import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import AppError, OnboardingAlreadyComplete
from app.db.models.enums import InvitationStatus, MembershipRole, MembershipStatus
from app.db.models.invitation import Invitation
from app.db.models.membership import Membership
from app.db.models.startup import Startup, StartupProfile
from app.db.models.user import User
from app.platform.events import event_bus
from app.services.staff.roster import staff_role


def joined_workspace(db: Session, user: User, preferred_id: uuid.UUID | None) -> Startup | None:
    """An onboarded workspace `user` joined by invitation (they did not create it): the one
    named by `preferred_id` (the X-Workspace-Id the app sends) when they belong to it, else
    the earliest joined if they own no workspace. None means "use the owner rules"."""
    rows = (
        db.query(Startup)
        .join(Membership, Membership.startup_id == Startup.id)
        .join(StartupProfile, StartupProfile.startup_id == Startup.id)
        .filter(
            Membership.user_id == user.id,
            Membership.status == MembershipStatus.active,
            Startup.created_by != user.id,
            Startup.deleted_at.is_(None),
            StartupProfile.onboarding_completed_at.is_not(None),
        )
        .order_by(Membership.created_at, Membership.id)
        .all()
    )
    for startup in rows:
        if startup.id == preferred_id:
            return startup
    if not rows:
        return None
    # No usable header: answer as a member only when they own no workspace of their own.
    return None if _own_workspace(db, user) is not None else rows[0]


def _own_workspace(db: Session, user: User) -> Startup | None:
    """The newest workspace `user` created, ignoring a staff member's ghost draft (SO4)."""
    own = (
        db.query(Startup)
        .filter(Startup.created_by == user.id, Startup.deleted_at.is_(None))
        .order_by(Startup.created_at.desc())
        .first()
    )
    if own is not None and is_staff_ghost_draft(own, user.id) and staff_role(db, user.id):
        return None
    return own


def is_untouched_draft(startup: Startup) -> bool:
    """A workspace created for onboarding that nobody started filling in."""
    profile = startup.profile
    return (
        startup.name is None
        and profile is not None
        and profile.onboarding_completed_at is None
        and profile.onboarding_step <= 1
    )


def is_staff_ghost_draft(startup: Startup, user_id: uuid.UUID) -> bool:
    """`user_id`'s own founder workspace that was never finished. For platform staff this is a
    ghost workspace (SO4): typically left by a sign-in while their access was revoked (even one
    where they saved onboarding step 1), it must not send them back to the wizard once they are
    staff again. Staff never onboard, so a draft is a ghost whatever step it reached; only a
    completed workspace (a dual-role founder) is real. The caller checks that `user_id` is
    staff; the row is kept (KPIs already skip it), only hidden."""
    profile = startup.profile
    return (
        startup.created_by == user_id
        and profile is not None
        and profile.onboarding_completed_at is None
    )


def serialize_member_state(startup: Startup) -> dict[str, Any]:
    """Onboarding state of a workspace the caller joined: it is complete, and the founder's
    own onboarding answers and invite list stay private."""
    return {
        "step": startup.profile.onboarding_step,
        "completed": True,
        "assessment_pending": False,
        "pending_invite": False,
        "founder_profile": None,
        "startup": {"id": str(startup.id), "name": startup.name},
        "goals": [],
        "ai_panel": None,
        "notes": None,
        "invites": [],
    }


def has_pending_invite(db: Session, user: User) -> bool:
    return (
        db.query(Invitation.id)
        .filter(
            Invitation.email == user.email,
            Invitation.status == InvitationStatus.pending,
            Invitation.expires_at > datetime.now(UTC),
        )
        .first()
        is not None
    )


def joined_any_workspace(db: Session, user: User) -> Startup | None:
    """The earliest workspace `user` is an active member of without having created it."""
    return (
        db.query(Startup)
        .join(Membership, Membership.startup_id == Startup.id)
        .filter(
            Membership.user_id == user.id,
            Membership.status == MembershipStatus.active,
            Startup.created_by != user.id,
            Startup.deleted_at.is_(None),
        )
        .order_by(Membership.created_at, Membership.id)
        .first()
    )


def not_a_founder_state(db: Session, user: User) -> dict[str, Any] | None:
    """What `GET /onboarding/state` answers for someone the wizard is not for: a person who
    joined a workspace, or who holds a pending invitation and has no workspace of their own.
    None for everyone else.

    Reading never creates a founder draft for these people (an invited mentor used to leave a
    stray "Founder & CEO" startup behind on first load). A pending invitation only changes what
    is DISPLAYED: it does not block writing, so a stranger who invites an address cannot stop
    its owner from starting their own startup; `POST /invitations/decline` clears it."""
    if _own_workspace(db, user) is not None:
        return None
    joined = joined_any_workspace(db, user)
    if joined is not None:
        return serialize_member_state(joined)
    if has_pending_invite(db, user):
        return {
            "step": 1,
            "completed": False,
            "assessment_pending": False,
            "pending_invite": True,
            "founder_profile": None,
            "startup": None,
            "goals": [],
            "ai_panel": None,
            "notes": None,
            "invites": [],
        }
    return None


def resolve_or_create_workspace(db: Session, user: User) -> Startup:
    existing = (
        db.query(Startup)
        .filter(Startup.created_by == user.id, Startup.deleted_at.is_(None))
        .order_by(Startup.created_at.desc())
        .first()
    )
    role = staff_role(db, user.id)
    if existing is not None and not (role is not None and is_staff_ghost_draft(existing, user.id)):
        return existing
    if joined_any_workspace(db, user) is not None:
        # A member (they accepted an invitation) is not a founder: no draft of their own.
        raise AppError(
            code="ONBOARDING_NOT_FOR_INVITED",
            message="You joined a workspace as a team member, so there is no startup to set up.",
            http_status=409,
        )
    if role is not None:
        # Staff run the console; a founder draft of their own would be a ghost workspace that
        # inflates the KPIs (SO4). A workspace they already own is left as it is, unless it is
        # an untouched draft (e.g. made by a sign-in while revoked): then it is refused too.
        raise AppError(
            code="ONBOARDING_NOT_FOR_STAFF",
            message="Staff accounts don't set up a startup. Use the admin console instead.",
            http_status=409,
        )

    startup = Startup(name=None, created_by=user.id)
    startup.profile = StartupProfile()
    db.add(startup)
    db.flush()
    db.add(
        Membership(
            user_id=user.id,
            startup_id=startup.id,
            role=MembershipRole.founder,
            status=MembershipStatus.active,
            joined_at=datetime.now(UTC),
        )
    )
    if user.profile is not None and not user.profile.role_title:
        user.profile.role_title = "Founder & CEO"  # the default title is for founders only
    db.flush()
    event_bus.publish(
        db, "workspace.created", {"startup_id": str(startup.id), "created_by": str(user.id)}
    )
    return startup


def ensure_draft(startup: Startup) -> None:
    if startup.profile.onboarding_completed_at is not None:
        raise OnboardingAlreadyComplete()


def serialize_state(db: Session, startup: Startup, user: User) -> dict[str, Any]:
    profile = startup.profile
    founder_profile = user.profile
    invites = db.query(Invitation).filter_by(startup_id=startup.id).all()
    return {
        "step": profile.onboarding_step,
        "completed": profile.onboarding_completed_at is not None,
        "assessment_pending": profile.assessment_pending,
        "pending_invite": False,
        "founder_profile": {
            "full_name": founder_profile.full_name if founder_profile else None,
            "role_title": founder_profile.role_title if founder_profile else None,
            "country": founder_profile.country if founder_profile else None,
            "phone": founder_profile.phone if founder_profile else None,
            "how_heard": founder_profile.how_heard if founder_profile else None,
        },
        "startup": {
            "id": str(startup.id),
            "name": startup.name,
            "description": startup.description,
            "website": startup.website,
            "logo_url": startup.logo_url,
            "industry": startup.industry,
            "business_model": startup.business_model.value if startup.business_model else None,
            "stage": startup.stage.value if startup.stage else None,
        },
        "goals": profile.goals or [],
        "ai_panel": profile.ai_panel,
        "notes": profile.notes,
        "invites": [
            {"email": i.email, "role": i.role.value, "status": i.status.value} for i in invites
        ],
    }
