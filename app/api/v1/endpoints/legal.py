import uuid
from datetime import UTC, date, datetime
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Header, Request, Response, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_verified_user
from app.core.envelope import success_response
from app.core.errors import AppError, Forbidden, NotFound
from app.core.rate_limit import limiter
from app.db.models.enums import (
    LEGAL_ROLES,
    AdvisorRequestStatus,
    ComplianceStatus,
    IpAssetStatus,
    IpAssetType,
    MembershipRole,
)
from app.db.models.membership import Membership
from app.db.models.startup import Startup
from app.db.models.user import User
from app.db.session import get_db
from app.db.tenancy import require_role, resolve_workspace
from app.platform.events import event_bus
from app.schemas.legal import (
    AdvisorRequestCommentCreate,
    AdvisorRequestCreate,
    ComplianceCreate,
    ComplianceLinkCreate,
    ComplianceUpdate,
    FormationStepPatch,
    IpAssetCreate,
    IpAssetUpdate,
    LegalEntityPut,
)
from app.services.documents.sniff import declared_type, sniff_content_type
from app.services.legal import advisor_requests as advisor_svc
from app.services.legal import compliance as compliance_svc
from app.services.legal import entity as entity_svc
from app.services.legal import formation as formation_svc
from app.services.legal import ip as ip_svc
from app.services.legal import templates as templates_svc
from app.services.legal.catalog import JURISDICTIONS

router = APIRouter()

# Two dependencies, not one (spec D1). A legal advisor reads all three Slice 1 surfaces and
# writes none of them; commenting is Slice 2. LEGAL_ROLES is shared with the notification
# AUDIENCE map, so a reminder naming a filing can never reach a role this would 403.
_legal_reader = require_role(*LEGAL_ROLES)
_legal_writer = require_role(MembershipRole.founder, MembershipRole.team_member)


def _legal_request_reader(
    x_workspace_id: uuid.UUID = Header(..., alias="X-Workspace-Id"),  # noqa: B008
    user: User = Depends(get_current_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> Membership:
    """`_legal_reader` for routes naming ONE advisor request: a non-member or a role outside
    Legal gets the same 404 as an unknown id (D-LEG-16), never a 403."""
    try:
        membership = resolve_workspace(db, user, x_workspace_id)
    except Forbidden:
        raise NotFound() from None
    if membership.role not in LEGAL_ROLES:
        raise NotFound()
    return membership


# --- contract templates (slice 3) --------------------------------------------------------------


@router.get("/templates", response_model=dict[str, Any])
def list_contract_templates(
    membership: Membership = Depends(_legal_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
) -> dict[str, Any]:
    """The grouped catalogue. Unreviewed drafts are listed only where the flag is on (D-LEG-20)."""
    return success_response(templates_svc.catalogue())


@router.get("/templates/{key}", response_model=dict[str, Any])
def get_contract_template(
    key: str,
    membership: Membership = Depends(_legal_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """One template with this workspace's auto-filled fields. Nothing is created."""
    startup = db.get(Startup, membership.startup_id)
    if startup is None:
        raise NotFound()
    return success_response(templates_svc.detail(db, startup, membership.user_id, key))


# --- formation ---------------------------------------------------------------------------------


@router.get("/formation/jurisdictions", response_model=dict[str, Any])
def list_jurisdictions(
    membership: Membership = Depends(_legal_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
) -> dict[str, Any]:
    """The jurisdictions Slice 1 supports, as codes plus a display name.

    Codes, not the prototype's display strings: the FE sends `NG`, and renders `name`.
    """
    return success_response(
        {"jurisdictions": [{"code": code, "name": name} for code, name in JURISDICTIONS.items()]}
    )


@router.get("/formation/checklist", response_model=dict[str, Any])
def get_checklist(
    jurisdiction: str,
    membership: Membership = Depends(_legal_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    return success_response(
        formation_svc.checklist(db, startup_id=membership.startup_id, jurisdiction=jurisdiction)
    )


@router.patch("/formation/steps/{step_key}", response_model=dict[str, Any])
def set_formation_step(
    step_key: str,
    payload: FormationStepPatch,
    membership: Membership = Depends(_legal_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Tick or untick one step, returning the whole checklist so the FE needs no second call."""
    formation_svc.set_step(
        db,
        startup_id=membership.startup_id,
        jurisdiction=payload.jurisdiction,
        step_key=step_key,
        completed=payload.completed,
        actor_id=user.id,
    )
    db.commit()
    return success_response(
        formation_svc.checklist(
            db, startup_id=membership.startup_id, jurisdiction=payload.jurisdiction
        )
    )


# --- ip assets ---------------------------------------------------------------------------------


def _today() -> date:
    """The derived statuses and the reminders share one clock (spec D4)."""
    return datetime.now(UTC).date()


@router.post("/ip-assets", response_model=dict[str, Any])
def create_ip_asset(
    payload: IpAssetCreate,
    membership: Membership = Depends(_legal_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = ip_svc.create_asset(
        db, startup_id=membership.startup_id, created_by=user.id, data=payload
    )
    db.commit()
    return success_response(ip_svc.serialize_asset(row, today=_today()))


@router.get("/ip-assets", response_model=dict[str, Any])
def list_ip_assets(
    type: IpAssetType | None = None,
    status: IpAssetStatus | None = None,
    membership: Membership = Depends(_legal_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    rows = ip_svc.list_assets(db, startup_id=membership.startup_id, type=type, status=status)
    today = _today()
    return success_response({"ip_assets": [ip_svc.serialize_asset(r, today=today) for r in rows]})


@router.get("/ip-assets/{asset_id}", response_model=dict[str, Any])
def get_ip_asset(
    asset_id: uuid.UUID,
    membership: Membership = Depends(_legal_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = ip_svc.get_asset(db, startup_id=membership.startup_id, asset_id=asset_id)
    return success_response(ip_svc.serialize_asset(row, today=_today()))


@router.patch("/ip-assets/{asset_id}", response_model=dict[str, Any])
def update_ip_asset(
    asset_id: uuid.UUID,
    payload: IpAssetUpdate,
    membership: Membership = Depends(_legal_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = ip_svc.update_asset(db, startup_id=membership.startup_id, asset_id=asset_id, data=payload)
    db.commit()
    return success_response(ip_svc.serialize_asset(row, today=_today()))


@router.delete("/ip-assets/{asset_id}", response_model=dict[str, Any])
def delete_ip_asset(
    asset_id: uuid.UUID,
    membership: Membership = Depends(_legal_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    ip_svc.delete_asset(db, startup_id=membership.startup_id, asset_id=asset_id)
    db.commit()
    return success_response({"deleted": True})


# --- legal entity (D-LEG-31) ---------------------------------------------------------------------


@router.get("/entity", response_model=dict[str, Any])
def get_legal_entity(
    membership: Membership = Depends(_legal_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """The entity card, or `entity: null` when none has been saved. `options` carries the
    dropdown values so the FE hard-codes neither list."""
    row = entity_svc.get_entity(db, membership.startup_id)
    return success_response({"entity": entity_svc.serialize(row), "options": entity_svc.options()})


@router.put("/entity", response_model=dict[str, Any])
def put_legal_entity(
    payload: LegalEntityPut,
    membership: Membership = Depends(_legal_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = entity_svc.put_entity(db, startup_id=membership.startup_id, user_id=user.id, data=payload)
    db.commit()
    return success_response({"entity": entity_svc.serialize(row), "options": entity_svc.options()})


# --- compliance items --------------------------------------------------------------------------


def _shows_documents(membership: Membership) -> bool:
    """A legal advisor reads the calendar, not the founder's Documents (D-LEG-32)."""
    return membership.role != MembershipRole.legal_advisor


def _one(db: Session, row: Any, membership: Membership) -> dict[str, Any]:
    return compliance_svc.serialize_items(
        db, [row], today=_today(), show_documents=_shows_documents(membership)
    )[0]


@router.post("/compliance-items", response_model=dict[str, Any])
def create_compliance_item(
    payload: ComplianceCreate,
    membership: Membership = Depends(_legal_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = compliance_svc.create_item(
        db, startup_id=membership.startup_id, created_by=user.id, data=payload
    )
    db.commit()
    return success_response(_one(db, row, membership))


@router.get("/compliance-items", response_model=dict[str, Any])
def list_compliance_items(
    date_from: date | None = None,
    date_to: date | None = None,
    status: ComplianceStatus | None = None,
    owner_id: uuid.UUID | None = None,
    membership: Membership = Depends(_legal_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """The compliance calendar. `status` filters the STORED value (open/done) only.

    The derived badge is returned per row, so the FE counts the overdue ones itself - which is
    what its banner already does, so no summary endpoint is needed (spec D13).
    """
    rows = compliance_svc.list_items(
        db,
        startup_id=membership.startup_id,
        date_from=date_from,
        date_to=date_to,
        status=status,
        owner_id=owner_id,
    )
    items = compliance_svc.serialize_items(
        db, rows, today=_today(), show_documents=_shows_documents(membership)
    )
    return success_response({"compliance_items": items})


@router.get("/compliance-items/{item_id}", response_model=dict[str, Any])
def get_compliance_item(
    item_id: uuid.UUID,
    membership: Membership = Depends(_legal_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = compliance_svc.get_item(db, startup_id=membership.startup_id, item_id=item_id)
    return success_response(_one(db, row, membership))


@router.patch("/compliance-items/{item_id}", response_model=dict[str, Any])
def update_compliance_item(
    item_id: uuid.UUID,
    payload: ComplianceUpdate,
    membership: Membership = Depends(_legal_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = compliance_svc.update_item(
        db, startup_id=membership.startup_id, item_id=item_id, data=payload, actor_id=user.id
    )
    db.commit()
    return success_response(_one(db, row, membership))


@router.delete("/compliance-items/{item_id}", response_model=dict[str, Any])
def delete_compliance_item(
    item_id: uuid.UUID,
    membership: Membership = Depends(_legal_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    compliance_svc.delete_item(db, startup_id=membership.startup_id, item_id=item_id)
    db.commit()
    return success_response({"deleted": True})


@router.post("/compliance-items/{item_id}/links", response_model=dict[str, Any])
def add_compliance_link(
    item_id: uuid.UUID,
    payload: ComplianceLinkCreate,
    membership: Membership = Depends(_legal_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Attach a document or file of this workspace. Returns the whole item, so the FE redraws
    the row from one response. Linking the same thing again changes nothing."""
    compliance_svc.add_link(
        db,
        startup_id=membership.startup_id,
        item_id=item_id,
        created_by=user.id,
        data=payload,
    )
    db.commit()
    row = compliance_svc.get_item(db, startup_id=membership.startup_id, item_id=item_id)
    return success_response(_one(db, row, membership))


@router.delete("/compliance-items/{item_id}/links/{link_id}", response_model=dict[str, Any])
def remove_compliance_link(
    item_id: uuid.UUID,
    link_id: uuid.UUID,
    membership: Membership = Depends(_legal_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    compliance_svc.remove_link(
        db, startup_id=membership.startup_id, item_id=item_id, link_id=link_id
    )
    db.commit()
    row = compliance_svc.get_item(db, startup_id=membership.startup_id, item_id=item_id)
    return success_response(_one(db, row, membership))


@router.post("/compliance-items/{item_id}/proof", response_model=dict[str, Any])
async def upload_compliance_proof(
    item_id: uuid.UUID,
    file: UploadFile = File(...),  # noqa: B008
    membership: Membership = Depends(_legal_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Attach or replace the proof of filing (multipart).

    Reads one byte past the cap so an oversized file is refused without buffering all of it.
    """
    content = await file.read(compliance_svc.MAX_PROOF_BYTES + 1)
    row = compliance_svc.attach_proof(
        db,
        startup_id=membership.startup_id,
        item_id=item_id,
        content_type=file.content_type,
        size_bytes=len(content),
        content=content,
    )
    db.commit()
    return success_response(_one(db, row, membership))


@router.get("/compliance-items/{item_id}/proof")
def download_compliance_proof(
    item_id: uuid.UUID,
    membership: Membership = Depends(_legal_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> Response:
    """Stream the private proof file (D-LEG-5): authenticated, never a signed or public link.

    The FE fetches it with the bearer token. No proof, a cross-workspace id and a missing file
    are all the same 404; the forbidden roles never get past the reader gate (403).
    """
    key, content = compliance_svc.read_proof(db, startup_id=membership.startup_id, item_id=item_id)
    return Response(
        content=content,
        media_type=compliance_svc.proof_content_type(key),
        headers={
            "Content-Disposition": f'attachment; filename="proof-of-filing{_ext(key)}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
            "Content-Security-Policy": "sandbox; default-src 'none'",
        },
    )


def _ext(key: str) -> str:
    return "." + key.rsplit(".", 1)[-1] if "." in key else ""


# --- advisor requests (slice 2) ----------------------------------------------------------------


@router.post("/advisor-requests", response_model=dict[str, Any])
# D-LEG-9's accepted limit, the same one Documents puts on granting an outsider access to a
# document. Each request inserts a notification to an external person, and an e-mail if they
# have legal e-mail on, so an unbounded create is a spam vector aimed off-platform.
@limiter.shared_limit("30/hour", scope="legal-advisor-request-create")
def create_advisor_request(
    request: Request,
    payload: AdvisorRequestCreate,
    membership: Membership = Depends(_legal_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Ask a legal advisor to review one document (gap rows 41 to 43).

    Founder + team member, the same set that may grant an outsider access to a document
    (`DOCUMENT_ROLES`), because a request is a share plus a note (D-LEG-9). A foreign or trashed
    attachment is a 404; a file that has not passed the scan is a 422 on `file_id` (D-LEG-18);
    an advisor who is not a live `legal_advisor` here is a 422 on `advisor_user_id`.
    """
    row = advisor_svc.create_request(
        db, startup_id=membership.startup_id, actor_id=user.id, data=payload
    )
    # Published before the commit, like every other event in this codebase: the notification and
    # the row land in the same transaction, so a rolled-back request never announces itself.
    event_bus.publish(db, advisor_svc.EVENT_CREATED, advisor_svc.created_payload(db, row))
    db.commit()
    return success_response(advisor_svc.serialize_request(db, row))


@router.get("/advisor-requests", response_model=dict[str, Any])
def list_advisor_requests(
    status: AdvisorRequestStatus | None = None,
    membership: Membership = Depends(_legal_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Requests, newest first, SCOPED TO THE CALLER. `status` filters the stored value.

    A founder or team member sees the workspace's requests in full. A legal advisor sees only
    the ones naming them, through the narrower shape that carries no user ids (gap row 45,
    D-LEG-11/D-LEG-15). One route, two shapes: a separate advisor route would leave this one
    able to expose everything to an advisor if anyone forgot to scope it.
    """
    rows = advisor_svc.list_requests(
        db,
        startup_id=membership.startup_id,
        viewer_id=user.id,
        viewer_role=membership.role,
        status=status,
    )
    serialize = (
        advisor_svc.serialize_for_advisor
        if advisor_svc.is_advisor(membership.role)
        else advisor_svc.serialize_requests
    )
    return success_response({"advisor_requests": serialize(db, rows)})


@router.get("/advisor-requests/{request_id}", response_model=dict[str, Any])
def get_advisor_request(
    request_id: uuid.UUID,
    membership: Membership = Depends(_legal_request_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    row = advisor_svc.get_request(
        db,
        startup_id=membership.startup_id,
        request_id=request_id,
        viewer_id=user.id,
        viewer_role=membership.role,
    )
    if advisor_svc.is_advisor(membership.role):
        return success_response(advisor_svc.serialize_one_for_advisor(db, row))
    return success_response(advisor_svc.serialize_request(db, row))


@router.get("/advisor-requests/{request_id}/document")
# Matches `doc-export`: a rich attachment renders a ReportLab PDF on every call.
@limiter.shared_limit("20/minute", scope="legal-advisor-request-document")
def download_advisor_request_document(
    request: Request,
    request_id: uuid.UUID,
    membership: Membership = Depends(_legal_request_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> Response:
    """Stream the attached document or file to the people this request concerns (D-LEG-16).

    No signed link and no share token: the request itself is the grant, so cancelling it ends
    access with nothing to revoke. The named advisor and the workspace's writers may read; every
    other case, including a cancelled request, is a 404 rather than a 403, because a 403 would
    confirm that someone else's request exists.
    """
    content, content_type, filename = advisor_svc.read_attachment(
        db,
        startup_id=membership.startup_id,
        request_id=request_id,
        viewer_id=user.id,
        viewer_role=membership.role,
    )
    # Mirrors documents._file_response: quotes and newlines stripped so a crafted filename
    # cannot inject a header, an ASCII fallback, and the UTF-8 form for everyone else.
    safe = filename.replace('"', "").replace("\r", "").replace("\n", "")
    # A backslash would escape the closing quote of the quoted ASCII form.
    ascii_name = safe.replace("\\", "").encode("ascii", "ignore").decode().strip() or "document"
    return Response(
        content=content,
        media_type=content_type,
        headers={
            "Content-Disposition": (
                f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(safe)}"
            ),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
            "Content-Security-Policy": "sandbox; default-src 'none'",
        },
    )


@router.get("/advisor-requests/{request_id}/comments", response_model=dict[str, Any])
def list_advisor_request_comments(
    request_id: uuid.UUID,
    membership: Membership = Depends(_legal_request_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """The request's thread, oldest first (gap row 45).

    Scoped by the same role rule as the request itself, so an advisor reading someone else's
    thread gets a 404. The advisor's copy carries names without user ids.
    """
    row = advisor_svc.get_request(
        db,
        startup_id=membership.startup_id,
        request_id=request_id,
        viewer_id=user.id,
        viewer_role=membership.role,
    )
    comments = advisor_svc.list_comments(
        db, row=row, viewer_id=user.id, viewer_role=membership.role
    )
    return success_response({"comments": comments})


@router.post("/advisor-requests/{request_id}/comments", response_model=dict[str, Any])
# Matches the Team comment POST, which is capped at the same rate.
@limiter.shared_limit("30/minute", scope="legal-advisor-request-comment")
def create_advisor_request_comment(
    request: Request,
    request_id: uuid.UUID,
    payload: AdvisorRequestCommentCreate,
    membership: Membership = Depends(_legal_request_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Add to the thread. The advisor's FIRST comment also moves the request to `in_review`
    (D-LEG-17): it needs no new control, and it records that they engaged rather than looked.

    Readers post here, not just writers, because the advisor commenting IS the feature. A
    cancelled request refuses new comments with a 409.
    """
    row = advisor_svc.get_request(
        db,
        startup_id=membership.startup_id,
        request_id=request_id,
        viewer_id=user.id,
        viewer_role=membership.role,
        # Med-1: this route CHANGES the status, so the row is locked for the transaction.
        lock=True,
    )
    out = advisor_svc.add_comment(
        db,
        row=row,
        author_id=user.id,
        viewer_role=membership.role,
        body=payload.body,
    )
    db.commit()
    return success_response(out)


@router.post("/advisor-requests/{request_id}/reviewed-draft", response_model=dict[str, Any])
# Each return writes up to 15 MB to private storage.
@limiter.shared_limit("20/hour", scope="legal-advisor-request-draft")
async def upload_reviewed_draft(
    request: Request,
    request_id: uuid.UUID,
    file: UploadFile = File(...),  # noqa: B008
    membership: Membership = Depends(_legal_request_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """The advisor returns their marked-up draft, which moves the request to `returned`.

    Only the named advisor: a writer can see the request but returning work is not their action,
    so they get a 403 while another advisor gets the usual 404. The upload goes through
    Documents' own path (its 15 MB cap, its type allowlist, a magic-byte sniff and the virus
    scan), per the lead's condition 2, which is why a lawyer can return a `.docx` even though
    Slice 1's proof upload only ever took PNG, JPEG and PDF.

    Reads one byte past the cap, so an oversized file is refused without buffering all of it.
    """
    # Authorise before reading the body. No lock yet: the service locks after storing the upload.
    advisor_svc.get_request(
        db,
        startup_id=membership.startup_id,
        request_id=request_id,
        viewer_id=user.id,
        viewer_role=membership.role,
    )
    if not advisor_svc.is_advisor(membership.role):
        raise Forbidden()
    filename = file.filename or "reviewed-draft"
    declared = declared_type(file.content_type, filename)
    if declared is None:
        raise _draft_type_error()
    content = await file.read(advisor_svc.MAX_DRAFT_BYTES + 1)
    if len(content) > advisor_svc.MAX_DRAFT_BYTES:
        raise AppError("VALIDATION_ERROR", "File must be 15 MB or smaller.", 422)
    # The header is a claim; the bytes decide, exactly as Documents refuses a mismatch.
    content_type = sniff_content_type(content, declared)
    if content_type is None:
        raise AppError(
            "VALIDATION_ERROR",
            "That file's contents don't match its type, or the file is empty.",
            422,
        )
    updated = advisor_svc.return_reviewed_draft(
        db,
        startup_id=membership.startup_id,
        request_id=request_id,
        actor_id=user.id,
        viewer_role=membership.role,
        filename=filename,
        content_type=content_type,
        content=content,
    )
    # The founder is told (D-LEG-12), before the commit like every other event here, so a
    # rolled-back return never announces itself.
    event_bus.publish(db, advisor_svc.EVENT_RETURNED, advisor_svc.returned_payload(db, updated))
    db.commit()
    return success_response(advisor_svc.serialize_one_for_advisor(db, updated))


def _draft_type_error() -> AppError:
    return AppError(
        "VALIDATION_ERROR",
        "That file type isn't allowed. Upload a PDF, Office doc, image, text, Markdown, or CSV.",
        422,
    )


@router.post("/advisor-requests/{request_id}/cancel", response_model=dict[str, Any])
def cancel_advisor_request(
    request_id: uuid.UUID,
    membership: Membership = Depends(_legal_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Cancel a request that is still open (D-LEG-14). There is no reopen: raise a new one.

    Writers only. An advisor answers requests and does not withdraw them, so they get a 403 here
    even though they can read the request itself. Cancelling ends their access to the attachment
    with no grant row to revoke, because the request is the access rule.
    """
    row = advisor_svc.get_request(
        db,
        startup_id=membership.startup_id,
        request_id=request_id,
        viewer_id=user.id,
        viewer_role=membership.role,
        # Med-1: this route CHANGES the status, so the row is locked for the transaction.
        lock=True,
    )
    updated = advisor_svc.cancel_request(db, row=row)
    db.commit()
    return success_response(advisor_svc.serialize_request(db, updated))
