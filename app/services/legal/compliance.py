import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import NotFound
from app.db.models.document import Document, DocumentFile
from app.db.models.enums import ComplianceStatus, MembershipRole, MembershipStatus
from app.db.models.legal import ComplianceItem, ComplianceItemLink
from app.db.models.membership import Membership
from app.db.models.user import UserProfile
from app.platform.events import event_bus
from app.platform.storage import get_storage
from app.schemas.legal import ComplianceCreate, ComplianceLinkCreate, ComplianceUpdate
from app.services.legal.errors import _validation
from app.services.legal.recurrence import next_due_on

# Not arbitrary: 14 is also the first reminder threshold, so the badge the user sees and the
# first notification they receive agree (spec D12). The FE prototype likewise badges "in 9 days"
# as Due soon, which rules out a 7-day window.
DUE_SOON_DAYS = 14

# Same allowance as the Finance expense receipt (app/services/finance/expenses.py), which this
# copies: a proof of filing is a scan or a PDF, nothing else.
#
# Classified by its leading bytes, never by the client's Content-Type or filename: an HTML file
# labelled image/png must not be stored, or later served, as an image. Each module owns its own
# table - Finance, Documents, Marketing and Marketplace each have one - so legal's lists exactly
# what legal accepts.
_PROOF_TYPES: tuple[tuple[bytes, str, str], ...] = (
    (b"\x89PNG\r\n\x1a\n", "image/png", ".png"),
    (b"\xff\xd8\xff", "image/jpeg", ".jpg"),
    (b"%PDF-", "application/pdf", ".pdf"),
)
_EXT_TO_TYPE = {ext: ctype for _magic, ctype, ext in _PROOF_TYPES}
MAX_PROOF_BYTES = 10 * 1024 * 1024

# The row carries a ROUTE, not a storage address. The file is private and is only ever served
# through an authenticated endpoint, mirroring Finance's RECEIPT_ROUTE.
PROOF_ROUTE = "/api/v1/legal/compliance-items/{item_id}/proof"

DONE = "done"
OVERDUE = "overdue"
DUE_SOON = "due_soon"
UPCOMING = "upcoming"


def derived_compliance_status(status: ComplianceStatus, due_on: date, today: date) -> str:
    """The four badges the FE shows, from the two stored values plus the date (spec D12).

    Order matters: a done filing is never overdue, however old. A filing due *today* has not
    passed, so it is `due_soon`, not `overdue`.
    """
    if status == ComplianceStatus.done:
        return DONE
    if due_on < today:
        return OVERDUE
    if (due_on - today).days <= DUE_SOON_DAYS:
        return DUE_SOON
    return UPCOMING


# Who may own a filing: the two roles that can write the Legal surfaces (D-LEG-32).
OWNER_ROLES = (MembershipRole.founder, MembershipRole.team_member)
EVENT_ASSIGNED = "legal.compliance.assigned"
NAMELESS_MEMBER = "A team member"


class ItemContext:
    """Owners and links for a batch of items, loaded in two queries so a calendar of fifty rows
    is not fifty-one round trips. `show_documents` is False for a legal advisor: they read the
    calendar but not the founder's Documents, so a link shows that it exists and nothing else."""

    def __init__(
        self,
        db: Session,
        rows: list[ComplianceItem],
        *,
        show_documents: bool,
    ) -> None:
        self.show_documents = show_documents
        owner_ids = {r.owner_id for r in rows if r.owner_id}
        self.owners: dict[uuid.UUID, dict[str, Any]] = {}
        if owner_ids:
            live = {
                m.user_id
                for m in db.query(Membership.user_id, Membership.startup_id)
                .filter(
                    Membership.user_id.in_(owner_ids),
                    Membership.startup_id.in_({r.startup_id for r in rows}),
                    Membership.status == MembershipStatus.active,
                    Membership.role.in_(OWNER_ROLES),
                )
                .all()
            }
            names: dict[uuid.UUID, str | None] = {}
            for uid, name in db.query(UserProfile.user_id, UserProfile.full_name).filter(
                UserProfile.user_id.in_(owner_ids)
            ):
                names[uid] = name
            self.owners = {
                uid: {
                    "id": str(uid),
                    "name": names.get(uid) or NAMELESS_MEMBER,
                    "active": uid in live,
                }
                for uid in owner_ids
            }
        self.links: dict[uuid.UUID, list[dict[str, Any]]] = {}
        item_ids = [r.id for r in rows]
        if item_ids:
            self.links = _load_links(db, item_ids, show_documents=show_documents)


def _load_links(
    db: Session, item_ids: list[uuid.UUID], *, show_documents: bool
) -> dict[uuid.UUID, list[dict[str, Any]]]:
    links = (
        db.query(ComplianceItemLink)
        .filter(ComplianceItemLink.item_id.in_(item_ids))
        .order_by(ComplianceItemLink.created_at.asc(), ComplianceItemLink.id.asc())
        .all()
    )
    docs = {
        d.id: d
        for d in db.query(Document.id, Document.title, Document.trashed_at)
        .filter(Document.id.in_([lk.document_id for lk in links if lk.document_id]))
        .all()
    }
    files = {
        f.id: f
        for f in db.query(DocumentFile.id, DocumentFile.filename, DocumentFile.trashed_at)
        .filter(DocumentFile.id.in_([lk.file_id for lk in links if lk.file_id]))
        .all()
    }
    out: dict[uuid.UUID, list[dict[str, Any]]] = {}
    for lk in links:
        kind = "document" if lk.document_id else "file"
        target = docs.get(lk.document_id) if lk.document_id else files.get(lk.file_id)
        entry: dict[str, Any] = {"id": str(lk.id), "kind": kind}
        if show_documents and target is not None:
            entry.update(
                {
                    "document_id": str(lk.document_id) if lk.document_id else None,
                    "file_id": str(lk.file_id) if lk.file_id else None,
                    "name": target.title if kind == "document" else target.filename,
                    "trashed": target.trashed_at is not None,
                }
            )
        else:
            entry.update({"document_id": None, "file_id": None, "name": None, "trashed": None})
        entry["created_at"] = lk.created_at.isoformat()
        out.setdefault(lk.item_id, []).append(entry)
    return out


def serialize_item(
    row: ComplianceItem, *, today: date, ctx: ItemContext | None = None
) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "title": row.title,
        "authority": row.authority,
        # ISO, never the mock's "Was due Jul 10" / "in 9 days".
        "due_on": row.due_on.isoformat(),
        "status": row.status.value,
        "derived_status": derived_compliance_status(row.status, row.due_on, today),
        "done_at": row.done_at.isoformat() if row.done_at else None,
        # Computed, never stored: a private file is reachable only through the authenticated
        # route, so the stored column stays NULL (mirrors Finance's receipt_url).
        "proof_url": PROOF_ROUTE.format(item_id=row.id) if row.proof_key else None,
        "recurrence": row.recurrence.value,
        "previous_item_id": str(row.previous_item_id) if row.previous_item_id else None,
        "created_by": str(row.created_by) if row.created_by else None,
        # Always present. `owner` is null when unowned; `owner.active` is false when the member
        # has since left or changed role, so the FE can show "Former member" and offer a new one.
        "owner_id": str(row.owner_id) if row.owner_id else None,
        "owner": ctx.owners.get(row.owner_id) if ctx and row.owner_id else None,
        "links": ctx.links.get(row.id, []) if ctx else [],
        "created_at": row.created_at.isoformat(),
        "updated_at": row.updated_at.isoformat(),
    }


def serialize_items(
    db: Session, rows: list[ComplianceItem], *, today: date, show_documents: bool
) -> list[dict[str, Any]]:
    ctx = ItemContext(db, rows, show_documents=show_documents)
    return [serialize_item(r, today=today, ctx=ctx) for r in rows]


def check_owner(db: Session, *, startup_id: uuid.UUID, owner_id: uuid.UUID) -> None:
    """422 unless `owner_id` is an ACTIVE founder or team member of this workspace. A foreign or
    unknown id gets the same answer, so the message never confirms who exists elsewhere."""
    ok = (
        db.query(Membership.id)
        .filter(
            Membership.startup_id == startup_id,
            Membership.user_id == owner_id,
            Membership.status == MembershipStatus.active,
            Membership.role.in_(OWNER_ROLES),
        )
        .first()
    )
    if ok is None:
        raise _validation(
            "owner_id", "The owner must be a founder or team member of this workspace."
        )


def _announce_owner(db: Session, row: ComplianceItem, *, actor_id: uuid.UUID | None) -> None:
    """Tell a new owner the filing is theirs. Not when they assigned it to themselves."""
    if row.owner_id is None or row.owner_id == actor_id:
        return
    event_bus.publish(
        db,
        EVENT_ASSIGNED,
        {
            "startup_id": str(row.startup_id),
            "item_id": str(row.id),
            "owner_id": str(row.owner_id),
            "title": row.title,
            "due_on": row.due_on.isoformat(),
            "href": "/legal",
        },
    )


def create_item(
    db: Session, *, startup_id: uuid.UUID, created_by: uuid.UUID | None, data: ComplianceCreate
) -> ComplianceItem:
    fields = data.model_dump()
    if data.owner_id is not None:
        check_owner(db, startup_id=startup_id, owner_id=data.owner_id)
    row = ComplianceItem(
        startup_id=startup_id,
        created_by=created_by,
        # Derived here, never accepted from the caller (spec D24).
        anchor_day=fields["due_on"].day,
        **fields,
    )
    db.add(row)
    db.flush()
    _announce_owner(db, row, actor_id=created_by)
    return row


def get_item(db: Session, *, startup_id: uuid.UUID, item_id: uuid.UUID) -> ComplianceItem:
    row = db.query(ComplianceItem).filter_by(id=item_id, startup_id=startup_id).one_or_none()
    if row is None:
        # Uniform 404, never 403: a workspace must not be able to detect another's row ids.
        raise NotFound()
    return row


def list_items(
    db: Session,
    *,
    startup_id: uuid.UUID,
    date_from: date | None = None,
    date_to: date | None = None,
    status: ComplianceStatus | None = None,
    owner_id: uuid.UUID | None = None,
) -> list[ComplianceItem]:
    """The compliance calendar, soonest first.

    `status` filters the **stored** value (open/done) only. Filtering on a derived value would
    need the same date arithmetic in SQL and in Python, and the two would drift.
    """
    q = db.query(ComplianceItem).filter_by(startup_id=startup_id)
    if date_from is not None:
        q = q.filter(ComplianceItem.due_on >= date_from)
    if date_to is not None:
        q = q.filter(ComplianceItem.due_on <= date_to)
    if status is not None:
        q = q.filter(ComplianceItem.status == status)
    if owner_id is not None:
        q = q.filter(ComplianceItem.owner_id == owner_id)
    return q.order_by(ComplianceItem.due_on.asc(), ComplianceItem.created_at.asc()).all()


def _spawn_next_occurrence(db: Session, row: ComplianceItem) -> None:
    """Create the one next occurrence of a recurring series. Idempotent.

    `previous_item_id` is UNIQUE, so a second attempt for the same predecessor raises
    `IntegrityError`. The insert therefore sits in a SAVEPOINT and the collision is swallowed as
    a no-op, leaving the caller's transaction usable (spec D16).

    Nothing is pre-generated: each occurrence spawns the next only when it is completed, so every
    row gets its own id and therefore its own fresh reminder claims.

    `created_by` is copied from the predecessor — the series' originator — rather than attributed
    to whoever happened to tick this occurrence off.
    """
    nxt = next_due_on(row.due_on, row.recurrence, row.anchor_day)
    if nxt is None:
        return
    try:
        with db.begin_nested():
            db.add(
                ComplianceItem(
                    startup_id=row.startup_id,
                    title=row.title,
                    authority=row.authority,
                    due_on=nxt,
                    recurrence=row.recurrence,
                    anchor_day=row.anchor_day,
                    previous_item_id=row.id,
                    created_by=row.created_by,
                    # The series keeps its owner: the next filing is the same obligation.
                    owner_id=row.owner_id,
                )
            )
            db.flush()
    except IntegrityError:
        # Already spawned from this predecessor. Marking done twice, or done -> reopen -> done,
        # therefore yields exactly one successor.
        return


def update_item(
    db: Session,
    *,
    startup_id: uuid.UUID,
    item_id: uuid.UUID,
    data: ComplianceUpdate,
    actor_id: uuid.UUID | None = None,
) -> ComplianceItem:
    row = get_item(db, startup_id=startup_id, item_id=item_id)
    changes = data.model_dump(exclude_unset=True)
    was = row.status
    was_owner = row.owner_id
    new_owner = changes.get("owner_id")
    # Only a CHANGE to a new person is validated: re-sending the current owner after they left
    # must not block an unrelated edit.
    if new_owner is not None and new_owner != was_owner:
        check_owner(db, startup_id=startup_id, owner_id=new_owner)

    for field, value in changes.items():
        setattr(row, field, value)

    # Moving the series date moves the series (spec D24).
    if "due_on" in changes:
        row.anchor_day = row.due_on.day

    if "status" in changes and row.status != was:
        row.done_at = datetime.now(UTC) if row.status == ComplianceStatus.done else None
        db.flush()
        # Only on an open -> done transition. Reopening keeps whatever was already spawned.
        if row.status == ComplianceStatus.done:
            _spawn_next_occurrence(db, row)

    db.flush()
    if row.owner_id is not None and row.owner_id != was_owner:
        _announce_owner(db, row, actor_id=actor_id)
    return row


def delete_item(db: Session, *, startup_id: uuid.UUID, item_id: uuid.UUID) -> None:
    row = get_item(db, startup_id=startup_id, item_id=item_id)
    # The stored asset goes with its row rather than being orphaned in storage, mirroring
    # `delete_expense`. Note a migration downgrade does NOT do this - see the SOP.
    if row.proof_key:
        get_storage().delete_private(row.proof_key)
    db.delete(row)
    db.flush()


def sniff_proof(content: bytes) -> tuple[str, str] | None:
    """(content_type, extension) for a PNG, JPEG or PDF by magic bytes, else None."""
    for magic, ctype, ext in _PROOF_TYPES:
        if content.startswith(magic):
            return ctype, ext
    return None


def proof_content_type(key: str) -> str:
    """Content type for a stored proof key (the extension was chosen from the sniffed bytes)."""
    return _EXT_TO_TYPE.get("." + key.rsplit(".", 1)[-1], "application/octet-stream")


def read_proof(db: Session, *, startup_id: uuid.UUID, item_id: uuid.UUID) -> tuple[str, bytes]:
    """(storage key, bytes) of the item's proof. 404 when the item is not this workspace's, has no
    proof, or the stored file is gone."""
    row = get_item(db, startup_id=startup_id, item_id=item_id)
    if not row.proof_key:
        raise NotFound()
    content = get_storage().read_private(row.proof_key)
    if content is None:
        raise NotFound()
    return row.proof_key, content


def attach_proof(
    db: Session,
    *,
    startup_id: uuid.UUID,
    item_id: uuid.UUID,
    content_type: str | None,
    size_bytes: int,
    content: bytes,
) -> ComplianceItem:
    """Attach or replace the proof of filing. Copies `attach_receipt` from Finance.

    `content_type` is client-supplied and deliberately ignored: the type comes from the file's
    own leading bytes. Proof is OPTIONAL per the PRD: marking an item done never requires one.
    """
    row = get_item(db, startup_id=startup_id, item_id=item_id)
    if size_bytes > MAX_PROOF_BYTES:
        raise _validation("proof", "Proof exceeds the 10 MB limit.")
    sniffed = sniff_proof(content)
    if sniffed is None:
        raise _validation("proof", "Proof must be a PNG, JPEG, or PDF.")
    ctype, ext = sniffed
    old_key = row.proof_key
    key = f"legal-proofs/{startup_id}/{uuid.uuid4().hex}{ext}"
    # Save the new asset before dropping the old one, so a failed upload never orphans the row.
    get_storage().save_private(key, content, ctype)
    row.proof_key = key
    row.proof_url = None
    if old_key:
        get_storage().delete_private(old_key)
    db.flush()
    return row


# --- linked documents (D-LEG-32) ------------------------------------------------------------------


def add_link(
    db: Session,
    *,
    startup_id: uuid.UUID,
    item_id: uuid.UUID,
    created_by: uuid.UUID | None,
    data: ComplianceLinkCreate,
) -> ComplianceItemLink:
    """Attach a live document or file of THIS workspace. A foreign or trashed id is a 404, so the
    id is never confirmed to exist. Linking the same thing twice returns the existing link."""
    item = get_item(db, startup_id=startup_id, item_id=item_id)
    if data.document_id is not None:
        found = (
            db.query(Document.id)
            .filter(
                Document.id == data.document_id,
                Document.startup_id == startup_id,
                Document.trashed_at.is_(None),
            )
            .first()
        )
        match = ComplianceItemLink.document_id == data.document_id
    else:
        found = (
            db.query(DocumentFile.id)
            .filter(
                DocumentFile.id == data.file_id,
                DocumentFile.startup_id == startup_id,
                DocumentFile.trashed_at.is_(None),
            )
            .first()
        )
        match = ComplianceItemLink.file_id == data.file_id
    if found is None:
        raise NotFound()
    existing = (
        db.query(ComplianceItemLink).filter(ComplianceItemLink.item_id == item.id, match).first()
    )
    if existing is not None:
        return existing
    link = ComplianceItemLink(
        item_id=item.id,
        document_id=data.document_id,
        file_id=data.file_id,
        created_by=created_by,
    )
    try:
        # SAVEPOINT: a concurrent identical link hits the partial unique index. That is the
        # "linking again changes nothing" case, not an error, and the caller's transaction survives.
        with db.begin_nested():
            db.add(link)
            db.flush()
    except IntegrityError:
        won = (
            db.query(ComplianceItemLink)
            .filter(ComplianceItemLink.item_id == item.id, match)
            .first()
        )
        if won is None:
            raise
        return won
    db.refresh(link)
    return link


def remove_link(
    db: Session, *, startup_id: uuid.UUID, item_id: uuid.UUID, link_id: uuid.UUID
) -> None:
    item = get_item(db, startup_id=startup_id, item_id=item_id)
    link = (
        db.query(ComplianceItemLink)
        .filter(ComplianceItemLink.id == link_id, ComplianceItemLink.item_id == item.id)
        .one_or_none()
    )
    if link is None:
        raise NotFound()
    db.delete(link)
    db.flush()
