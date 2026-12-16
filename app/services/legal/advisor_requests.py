"""Legal advisor requests (PRD 13.6, gap rows 41 to 47).

A founder or team member asks a named legal advisor to review one document. The attachment is a
rich `Document` OR an uploaded `DocumentFile`, never both (D-LEG-16).

Access to the attached content is **not** a grant and **not** a share: it is the request row
itself, read through `GET /legal/advisor-requests/{id}/document`. Cancelling a request therefore
ends access with nothing to revoke.

Names, never addresses: every person on a response comes from `owner_map`, whose own contract is
"never any part of their e-mail (these names reach grantees and share recipients of every role)".
That is D-LEG-15's condition satisfied by construction rather than by review.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.errors import AppError, FileNotClean, NotFound
from app.core.names import NAMELESS_MEMBER
from app.db.models.comment import Comment
from app.db.models.document import Document, DocumentFile
from app.db.models.enums import (
    AdvisorRequestStatus,
    MembershipRole,
    MembershipStatus,
    ScanStatus,
)
from app.db.models.legal import AdvisorRequest
from app.db.models.membership import Membership
from app.db.models.startup import Startup
from app.platform.storage import get_storage
from app.schemas.legal import AdvisorRequestCreate
from app.services.documents.common import owner_map
from app.services.documents.export import render_pdf
from app.services.documents.files import upload_file
from app.services.documents.template_defs import disclaimer_for
from app.services.documents.versions import snapshot
from app.services.legal.advisor_cleanup import ENTITY_TYPE
from app.services.legal.errors import _validation
from app.services.team import service as team_svc

EVENT_CREATED = "legal.advisor_request.created"
EVENT_RETURNED = "legal.advisor_request.returned"


def _target_of(
    db: Session, startup_id: uuid.UUID, *, document_id: uuid.UUID | None, file_id: uuid.UUID | None
) -> tuple[Document | None, DocumentFile | None]:
    """The attached document or file, or 404. Shaped after `funding.data_room._target_of`.

    A foreign or trashed row is a 404, never a 403: a 403 would confirm the id exists. A file
    that has not passed the virus scan is a **422** on `file_id` (D-LEG-18, lead's call
    2026-11-27), which is where the data room returns 409 instead: the founder chose this file
    in a form, so it reads as a field error rather than a conflict.
    """
    if document_id is not None:
        doc = (
            db.query(Document)
            .filter(
                Document.id == document_id,
                Document.startup_id == startup_id,
                Document.trashed_at.is_(None),
            )
            .first()
        )
        if doc is None:
            raise NotFound()
        return doc, None
    file = (
        db.query(DocumentFile)
        .filter(
            DocumentFile.id == file_id,
            DocumentFile.startup_id == startup_id,
            DocumentFile.trashed_at.is_(None),
        )
        .first()
    )
    if file is None:
        raise NotFound()
    if file.scan_status != ScanStatus.clean:
        # 422 with a field error, not the data room's 409 (D-LEG-18, lead's call 2026-11-27):
        # the founder picked this file in a form, so it belongs with the other field errors.
        # `FILE_NOT_CLEAN` is left to the return path alone, so each code has one message.
        raise _validation(
            "file_id", "That file hasn't passed the virus scan, so it can't be sent for review."
        )
    return None, file


def _check_advisor(db: Session, startup_id: uuid.UUID, advisor_user_id: uuid.UUID) -> None:
    """422 unless that user holds a LIVE `legal_advisor` membership in this workspace (D-LEG-10).

    A 422 rather than a 404: the founder chose from their own member list, so a bad value is a
    mistake in the form, not a hidden resource. The role is re-checked on delivery too, because
    a membership can end between the request and the notification.
    """
    live = (
        db.query(Membership.id)
        .filter(
            Membership.startup_id == startup_id,
            Membership.user_id == advisor_user_id,
            Membership.role == MembershipRole.legal_advisor,
            Membership.status == MembershipStatus.active,
        )
        .first()
    )
    if live is None:
        raise _validation("advisor_user_id", "Choose a legal advisor from this workspace.")


def _is_cancelled(row: AdvisorRequest) -> bool:
    """True when the request is closed, by EITHER signal.

    `cancelled_at` is checked as well as `status` as defence in depth (Med-1): if a concurrent
    transition ever wrote a status over `cancelled`, the stamp survives, because nothing clears
    it. A row carrying a cancellation stamp is closed whatever its status column says.
    """
    return row.status == AdvisorRequestStatus.cancelled or row.cancelled_at is not None


def _titles(db: Session, rows: list[AdvisorRequest]) -> dict[tuple[str, uuid.UUID], str]:
    """`{("document"|"file", id): title}` for every attachment and reviewed draft, in two
    queries rather than one per row."""
    doc_ids = {r.document_id for r in rows if r.document_id}
    file_ids = {r.file_id for r in rows if r.file_id}
    file_ids |= {r.returned_file_id for r in rows if r.returned_file_id}
    out: dict[tuple[str, uuid.UUID], str] = {}
    if doc_ids:
        for i, title in db.query(Document.id, Document.title).filter(Document.id.in_(doc_ids)):
            out[("document", i)] = title
    if file_ids:
        for i, name in db.query(DocumentFile.id, DocumentFile.filename).filter(
            DocumentFile.id.in_(file_ids)
        ):
            out[("file", i)] = name
    return out


def _comment_counts(db: Session, rows: list[AdvisorRequest]) -> dict[uuid.UUID, int]:
    """`{request_id: comments}` in one grouped query, for gap row 46's copy
    ("{Advisor} returned {doc} with {n} comments"), which otherwise has no data behind it.

    Counts every row in the thread, including one hidden by moderation, because the thread
    itself still shows it as a removed placeholder.
    """
    ids = [r.id for r in rows]
    if not ids:
        return {}
    return dict(
        db.query(Comment.entity_id, func.count(Comment.id))
        .filter(Comment.entity_type == ENTITY_TYPE, Comment.entity_id.in_(ids))
        .group_by(Comment.entity_id)
        .tuples()
    )


def serialize_requests(db: Session, rows: list[AdvisorRequest]) -> list[dict[str, Any]]:
    """The founder's view. `serialize_for_advisor` is the deliberately narrower twin."""
    titles = _titles(db, rows)
    counts = _comment_counts(db, rows)
    people = owner_map(
        db,
        {r.advisor_user_id for r in rows if r.advisor_user_id}
        | {r.created_by for r in rows if r.created_by},
    )
    return [
        {
            "id": str(r.id),
            "subject": r.subject,
            "note": r.note,
            "status": r.status.value,
            "comment_count": counts.get(r.id, 0),
            "attachment": _attachment(r, titles),
            # Slice 3 (D-LEG-25, D-LEG-30): the contract this request was sent from, so the
            # request detail can show its AI review read-only. Null for a plain slice 2 request
            # and after the contract is deleted (FK SET NULL).
            "contract_id": str(r.contract_id) if r.contract_id else None,
            "advisor": people.get(r.advisor_user_id) if r.advisor_user_id else None,
            "returned_file": (
                {
                    "id": str(r.returned_file_id),
                    "filename": titles.get(("file", r.returned_file_id)),
                }
                if r.returned_file_id
                else None
            ),
            "returned_at": r.returned_at.isoformat() if r.returned_at else None,
            "cancelled_at": r.cancelled_at.isoformat() if r.cancelled_at else None,
            "created_by": people.get(r.created_by) if r.created_by else None,
            "created_at": r.created_at.isoformat(),
            "updated_at": r.updated_at.isoformat(),
        }
        for r in rows
    ]


def _attachment(
    row: AdvisorRequest, titles: dict[tuple[str, uuid.UUID], str]
) -> dict[str, Any] | None:
    """The one attachment, named by `kind` so the FE needs no null-checking to tell them apart.
    None only when the attachment was hard-deleted under a cascade we do not expect to see."""
    if row.document_id:
        return {
            "kind": "document",
            "id": str(row.document_id),
            "title": titles.get(("document", row.document_id)),
        }
    if row.file_id:
        return {
            "kind": "file",
            "id": str(row.file_id),
            "title": titles.get(("file", row.file_id)),
        }
    return None


def serialize_request(db: Session, row: AdvisorRequest) -> dict[str, Any]:
    return serialize_requests(db, [row])[0]


def serialize_for_advisor(db: Session, rows: list[AdvisorRequest]) -> list[dict[str, Any]]:
    """What the advisor sees: the same request, deliberately narrower.

    No USER ids, mirroring `documents._external_comment` ("the author's name, but no internal
    user ids"). Resource ids stay: the advisor needs the attachment's and the reviewed draft's
    ids to fetch them. `advisor` is dropped entirely, because it is always the viewer and would
    only hand them their own id back. `created_by` becomes `requested_by` with the founder's
    NAME, since the advisor must know who asked, and `owner_map`'s own contract guarantees that
    is never any part of an address (D-LEG-15). `comment_count` is dropped because it exists for
    gap row 46's founder copy ("returned with n comments"); the advisor has no copy needing it and
    reads the thread itself.

    This serializer SUBTRACTS from the founder's, so it fails open: a field added there arrives
    here unless it is named below. `test_the_advisors_shape_is_exactly_this_key_set` pins the set
    so that cannot happen silently again.
    """
    full = serialize_requests(db, rows)
    return [
        {
            **{k: v for k, v in r.items() if k not in ("advisor", "created_by", "comment_count")},
            "requested_by": {"name": r["created_by"]["name"]} if r["created_by"] else None,
        }
        for r in full
    ]


def serialize_one_for_advisor(db: Session, row: AdvisorRequest) -> dict[str, Any]:
    return serialize_for_advisor(db, [row])[0]


def is_advisor(role: MembershipRole) -> bool:
    """One place decides which shape a caller gets, so the route cannot drift from the query."""
    return role == MembershipRole.legal_advisor


def create_request(
    db: Session, *, startup_id: uuid.UUID, actor_id: uuid.UUID, data: AdvisorRequestCreate
) -> AdvisorRequest:
    """Validate everything BEFORE inserting, so a refused request leaves no row behind."""
    doc, file = _target_of(db, startup_id, document_id=data.document_id, file_id=data.file_id)
    _check_advisor(db, startup_id, data.advisor_user_id)
    row = AdvisorRequest(
        startup_id=startup_id,
        document_id=doc.id if doc else None,
        file_id=file.id if file else None,
        advisor_user_id=data.advisor_user_id,
        subject=data.subject,
        note=data.note,
        created_by=actor_id,
    )
    db.add(row)
    db.flush()
    return row


def list_requests(
    db: Session,
    *,
    startup_id: uuid.UUID,
    viewer_id: uuid.UUID,
    viewer_role: MembershipRole,
    status: AdvisorRequestStatus | None = None,
) -> list[AdvisorRequest]:
    """Newest first: a review request is correspondence, not a dated obligation.

    SCOPED BY ROLE, which is the whole point. A founder or team member sees the workspace's
    requests; a legal advisor sees only the ones naming them (D-LEG-11, gap row 45). The scoping
    lives here rather than in a separate advisor route, so there is no second path that could be
    left unscoped by mistake.
    """
    q = db.query(AdvisorRequest).filter_by(startup_id=startup_id)
    if viewer_role == MembershipRole.legal_advisor:
        q = q.filter(AdvisorRequest.advisor_user_id == viewer_id)
    if status is not None:
        q = q.filter(AdvisorRequest.status == status)
    return q.order_by(AdvisorRequest.created_at.desc()).all()


def get_request(
    db: Session,
    *,
    startup_id: uuid.UUID,
    request_id: uuid.UUID,
    viewer_id: uuid.UUID,
    viewer_role: MembershipRole,
    lock: bool = False,
) -> AdvisorRequest:
    """One request, or 404. An advisor who is not the named one gets the SAME 404 as a foreign
    id: a 403 would confirm that someone else's request exists.

    `lock=True` takes `SELECT ... FOR UPDATE`, the same pattern as
    `documents.files.get_file(lock=True)`. **Every route that CHANGES the status must pass it.**
    Postgres runs READ COMMITTED and the ORM only writes the columns it sees change, so without
    the lock two transitions interleave and the later write silently undoes the earlier one: a
    comment that read `requested` before a cancel committed would write `in_review` over
    `cancelled`, re-opening a closed request and handing the advisor back their access.
    """
    q = db.query(AdvisorRequest).filter_by(id=request_id, startup_id=startup_id)
    # `populate_existing`: a caller may already hold this row from an unlocked read, and without it
    # the locked SELECT would hand back that stale copy instead of the values just locked.
    row = (q.with_for_update().populate_existing() if lock else q).first()
    if row is None:
        raise NotFound()
    if viewer_role == MembershipRole.legal_advisor and row.advisor_user_id != viewer_id:
        raise NotFound()
    return row


def created_payload(db: Session, row: AdvisorRequest) -> dict[str, Any]:
    """The notification payload for row 47. Carries the founder's NAME and the document's title,
    never an address and never an id the renderer would have to resolve: the advisor may be
    e-mailed this (D-LEG-15), and nothing they receive may show another member's address."""
    titles = _titles(db, [row])
    people = owner_map(db, {row.created_by} if row.created_by else set())
    founder = people.get(row.created_by) if row.created_by else None
    attachment = _attachment(row, titles)
    return {
        "startup_id": str(row.startup_id),
        "request_id": str(row.id),
        "advisor_user_id": str(row.advisor_user_id) if row.advisor_user_id else None,
        "founder_name": founder["name"] if founder else None,
        "document_title": attachment["title"] if attachment else None,
    }


def read_attachment(
    db: Session,
    *,
    startup_id: uuid.UUID,
    request_id: uuid.UUID,
    viewer_id: uuid.UUID,
    viewer_role: MembershipRole,
) -> tuple[bytes, str, str]:
    """`(content, content_type, filename)` of the request's attachment, or 404 (D-LEG-16).

    The request IS the access rule, which is why there is no grant and no share to check. The
    lead's conditions: the named advisor and the workspace's writers may read; anyone else, a
    foreign workspace and a **cancelled** request are all 404. A live `legal_advisor` membership
    is already guaranteed upstream, because `require_workspace` resolves only active memberships.

    An uploaded file is streamed as itself. A rich document has no bytes, so it is rendered to
    PDF exactly as the data room renders one, which also carries the not-legal-advice footer
    through `disclaimer_for`.

    A file that has stopped being `clean` is a 404 here rather than the 409 used on create
    (D-LEG-18): on create the founder picked the wrong file and can fix it, while on read the
    honest answer is simply that it is not available.
    """
    row = get_request(
        db,
        startup_id=startup_id,
        request_id=request_id,
        viewer_id=viewer_id,
        viewer_role=viewer_role,
    )
    if _is_cancelled(row):
        raise NotFound()
    if row.file_id is not None:
        file = (
            db.query(DocumentFile)
            .filter(
                DocumentFile.id == row.file_id,
                DocumentFile.startup_id == startup_id,
                DocumentFile.trashed_at.is_(None),
            )
            .first()
        )
        if file is None or file.scan_status != ScanStatus.clean:
            raise NotFound()
        raw = get_storage().read_private(file.storage_key)
        if raw is None:
            raise NotFound()
        return raw, file.content_type, file.filename
    doc = (
        db.query(Document)
        .filter(
            Document.id == row.document_id,
            Document.startup_id == startup_id,
            Document.trashed_at.is_(None),
        )
        .first()
    )
    if doc is None:
        raise NotFound()
    pdf = render_pdf(doc, disclaimer_for(doc.template_key, doc.kind))
    return pdf, "application/pdf", f"{doc.title or 'document'}.pdf"


# --- the comment thread (gap row 45) ------------------------------------------------------------


def _external_comment(c: dict[str, Any]) -> dict[str, Any]:
    """A comment as the advisor sees it, copying `documents._external_comment`: the author's
    name, but no internal user ids and no mention list."""
    author = c.get("author")
    return {
        **{k: v for k, v in c.items() if k not in ("mention_user_ids", "author")},
        "author": {"name": author.get("name")} if author else None,
    }


def _author_names(db: Session, rows: list[Comment]) -> dict[uuid.UUID, str | None]:
    """`{author_id: display name}` with ONE fallback for a nameless member (Low-7).

    `team_svc._names` returns the raw `full_name`, so a member who never set one came back as
    `null` here while the same person read "A team member" in the request shape, which comes
    from `owner_map`. Both now use `owner_map`'s fallback, which the lead confirmed on
    2026-12-04 is the right text for a nameless advisor too.

    No value is ever `None`; the annotation matches `team_svc._names` because `serialize_comment`
    takes that exact dict type and `dict` is invariant in its value.
    """
    ids = {c.author_id for c in rows if c.author_id}
    raw = team_svc._names(db, ids)
    return {i: (raw.get(i) or NAMELESS_MEMBER) for i in ids}


def list_comments(
    db: Session, *, row: AdvisorRequest, viewer_id: uuid.UUID, viewer_role: MembershipRole
) -> list[dict[str, Any]]:
    """The thread, oldest first. One thread per request (D-LEG-13), on the shared `comments`
    table: no new table, and its spare `anchor` column leaves room for per-version threads later
    without a migration."""
    rows = (
        db.query(Comment)
        .filter_by(startup_id=row.startup_id, entity_type=ENTITY_TYPE, entity_id=row.id)
        .order_by(Comment.created_at.asc(), Comment.id.asc())
        .all()
    )
    out = [team_svc.serialize_comment(c, _author_names(db, rows), viewer_id) for c in rows]
    return [_external_comment(c) for c in out] if is_advisor(viewer_role) else out


def add_comment(
    db: Session,
    *,
    row: AdvisorRequest,
    author_id: uuid.UUID,
    viewer_role: MembershipRole,
    body: str,
) -> dict[str, Any]:
    """Add to the thread, and move a `requested` request to `in_review` on the ADVISOR's first
    comment (D-LEG-17).

    Not on their first read: a stray click must not tell the founder their lawyer is working on
    it, and the status cannot be moved back. A founder's own comment never changes the status,
    and a request that is already in review, returned or cancelled is left alone.
    """
    if _is_cancelled(row):
        raise AppError(
            "REQUEST_CANCELLED",
            "This request was cancelled, so it can't take new comments.",
            409,
        )
    c = Comment(
        startup_id=row.startup_id,
        entity_type=ENTITY_TYPE,
        entity_id=row.id,
        author_id=author_id,
        body=body.strip(),
        mention_user_ids=[],
    )
    db.add(c)
    if is_advisor(viewer_role) and row.status == AdvisorRequestStatus.requested:
        row.status = AdvisorRequestStatus.in_review
    db.flush()
    out = team_svc.serialize_comment(c, _author_names(db, [c]), author_id)
    return _external_comment(out) if is_advisor(viewer_role) else out


# --- the reviewed draft (gap row 45) ------------------------------------------------------------

# Matches the cap Documents puts on its own uploads (`_MAX_FILE_BYTES` in its endpoints module).
# Duplicated rather than imported, because that constant is private to another endpoint module,
# exactly as `_CHUNK_BYTES` is duplicated across four of them today.
MAX_DRAFT_BYTES = 15 * 1024 * 1024


def return_reviewed_draft(
    db: Session,
    *,
    startup_id: uuid.UUID,
    request_id: uuid.UUID,
    actor_id: uuid.UUID,
    viewer_role: MembershipRole,
    filename: str,
    content_type: str,
    content: bytes,
) -> AdvisorRequest:
    """Store the advisor's marked-up draft and mark the request `returned` (gap row 45).

    Shaped by D-LEG-12 as settled with the lead on 2026-12-04:

    * The draft is a **new `DocumentFile`** through Documents' own upload: private from the first
      byte, sniffed and scanned, and an ordinary library file afterwards. It is never the content
      of a `DocumentVersion`, because nothing in the repo turns an uploaded file into `sections`,
      and an advisor could not author one anyway (`ShareAccess` has no edit level and every
      document write route is founder + team member).
    * When the attachment is a **rich document**, the server also writes a `DocumentVersion` of
      it on the founder's behalf, carrying the same sections and a note naming the advisor, so
      the review shows up in the document's own history. `source_document_id` on the draft stays
      NULL: its documented meaning is an export of a document, and this is an upload.

    `announce=False` on that snapshot: the founder already gets `legal.advisor_request.returned`,
    and Documents' own `document.version.created` would tell them the same thing twice. The lead
    raised double-notifying as a concern on IP renewals in slice 1.

    Scan states (D-LEG-18, Low-3). A `blocked` draft refuses the return, and its stored object
    is deleted first, because the error rolls the `DocumentFile` row back and would otherwise
    leave bytes nothing points at. A `pending` draft is ACCEPTED: `NoopScanner` returns `clean`
    today, but the scanner interface allows `pending`, and refusing it would mean every draft
    return breaks the day a real async scanner lands. Documents' own download route already
    refuses a file that is not `clean`, so the gate is there rather than here.

    The upload is stored and scanned BEFORE the request row is locked, so a slow upload never
    blocks the thread or a cancel. The status is then re-read under the lock; if the request has
    closed meanwhile, the stored object is removed and nothing else is written.

    A second upload moves the pointer; earlier drafts remain ordinary library files, so nothing
    the advisor sent is ever destroyed.
    """

    def _open_request(*, lock: bool) -> AdvisorRequest:
        row = get_request(
            db,
            startup_id=startup_id,
            request_id=request_id,
            viewer_id=actor_id,
            viewer_role=viewer_role,
            lock=lock,
        )
        if _is_cancelled(row):
            raise AppError(
                "REQUEST_CANCELLED",
                "This request was cancelled, so a reviewed draft can't be returned to it.",
                409,
            )
        return row

    _open_request(lock=False)
    startup = db.query(Startup).filter_by(id=startup_id).first()
    if startup is None:
        raise NotFound()
    file = upload_file(
        db,
        startup,
        uploaded_by_id=actor_id,
        filename=filename,
        content_type=content_type,
        size_bytes=len(content),
        content=content,
        folder=None,
    )
    if file.scan_status == ScanStatus.blocked:
        # Low-3: the row and the stored blob would be rolled back with this error, so drop the
        # object first rather than orphaning bytes nothing points at.
        get_storage().delete_private(file.storage_key)
        raise FileNotClean()
    try:
        row = _open_request(lock=True)
        row.returned_file_id = file.id
        row.status = AdvisorRequestStatus.returned
        row.returned_at = datetime.now(UTC)
        _record_review_version(db, row, actor_id=actor_id)
        db.flush()
    except Exception:
        # Anything after the upload (a closed request, a lock timeout, a failed snapshot) rolls
        # the row back, so remove the object nothing will point at.
        get_storage().delete_private(file.storage_key)
        raise
    return row


def _record_review_version(db: Session, row: AdvisorRequest, *, actor_id: uuid.UUID) -> None:
    """Write a `DocumentVersion` of a rich attachment on the founder's behalf (D-LEG-12).

    Follows `update_document`'s order exactly: take the row lock, bump `version`, flush, then
    `snapshot`, whose own contract is that the caller has already done both.

    The note names the advisor by DISPLAY NAME only, from `owner_map`, which substitutes
    "A team member" when they have none and never emits any part of an address (D-LEG-15).
    Attributed to the founder who raised the request, because the advisor cannot author a
    version and this is written for them.
    """
    if row.document_id is None:
        return
    doc = (
        db.query(Document)
        .filter(
            Document.id == row.document_id,
            Document.startup_id == row.startup_id,
            Document.trashed_at.is_(None),
        )
        .with_for_update()
        .first()
    )
    if doc is None:
        return
    who = owner_map(db, {actor_id}).get(actor_id)
    note = f"Reviewed draft returned by {who['name'] if who else 'A team member'}"
    doc.version += 1
    db.flush()
    snapshot(db, doc, author_id=row.created_by, note=note[:200], announce=False)


# --- cancel (gap row 44 area, D-LEG-14) ---------------------------------------------------------


def cancel_request(db: Session, *, row: AdvisorRequest) -> AdvisorRequest:
    """Close a request that is still open. There is deliberately no reopen (D-LEG-14).

    409 on a terminal state, following `documents.signatures.cancel_request`, which refuses
    anything that is not still awaiting. Two different messages, because the two cases need
    different things from the reader: one is already done, the other was already cancelled.

    Cancelling ends the advisor's access to the attachment with nothing to revoke, because the
    request IS the access rule: `read_attachment` 404s on a cancelled request, and the thread
    stops taking new comments while staying readable.
    """
    if _is_cancelled(row):
        raise AppError("REQUEST_CANCELLED", "This request was already cancelled.", 409)
    if row.status == AdvisorRequestStatus.returned:
        raise AppError(
            "REQUEST_COMPLETE",
            "This review is already complete, so it can't be cancelled.",
            409,
        )
    row.status = AdvisorRequestStatus.cancelled
    row.cancelled_at = datetime.now(UTC)
    db.flush()
    return row


def returned_payload(db: Session, row: AdvisorRequest) -> dict[str, Any]:
    """The notification payload for a returned review (D-LEG-12, lead's call 2026-11-27).

    Names and titles only, like `created_payload`: the founder is told who returned what and how
    many comments came with it, which is exactly gap row 46's copy, and no address appears.
    """
    titles = _titles(db, [row])
    attachment = _attachment(row, titles)
    people = owner_map(db, {row.advisor_user_id} if row.advisor_user_id else set())
    advisor = people.get(row.advisor_user_id) if row.advisor_user_id else None
    # `owner_map` substitutes NAMELESS_MEMBER for a member who never set a name, which is right
    # in a list of comment authors but wrong in this sentence: the title would read "A team
    # member returned your contract" about an EXTERNAL lawyer. Passing None instead lets the
    # spec's own fallback ("Your legal advisor") run, which it otherwise never can.
    advisor_name = advisor["name"] if advisor else None
    return {
        "startup_id": str(row.startup_id),
        "request_id": str(row.id),
        "advisor_name": None if advisor_name == NAMELESS_MEMBER else advisor_name,
        "document_title": attachment["title"] if attachment else None,
        "comment_count": _comment_counts(db, [row]).get(row.id, 0),
    }
