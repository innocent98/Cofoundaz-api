import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDMixin
from app.db.models.enums import (
    AdvisorRequestStatus,
    ComplianceStatus,
    IpAssetStatus,
    IpAssetType,
    Recurrence,
)


def _enum(enum_cls: type, length: int) -> Enum:
    """Store the enum VALUE, matching the migration labels and the lowercase strings the FE uses."""
    return Enum(
        enum_cls,
        native_enum=False,
        length=length,
        values_callable=lambda e: [m.value for m in e],
    )


class LegalFormationProgress(UUIDMixin, TimestampMixin, Base):
    """One row per completed formation step, per jurisdiction.

    The catalog of steps lives in code (`app/services/legal/catalog.py`); only progress is
    stored. A row's existence IS the tick (spec D7) — there is no nullable completed flag that
    could disagree with `completed_at`, and unticking deletes the row.

    Keying by jurisdiction is deliberate (D8): switching jurisdiction does not wipe ticks,
    because the other jurisdiction's rows are simply not read. The FE prototype's
    reset-on-switch is a mock shortcut.
    """

    __tablename__ = "legal_formation_progress"

    startup_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("startups.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    jurisdiction: Mapped[str] = mapped_column(String(10), nullable=False)
    step_key: Mapped[str] = mapped_column(String(60), nullable=False)
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    # SET NULL, not CASCADE: the tick belongs to the workspace, not to whoever clicked it.
    completed_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    __table_args__ = (
        UniqueConstraint(
            "startup_id",
            "jurisdiction",
            "step_key",
            name="uq_legal_formation_progress_step",
        ),
    )


class IpAsset(UUIDMixin, TimestampMixin, Base):
    """A trademark, patent, copyright or domain, with an optional renewal date.

    `status` holds three values only; `expired` is derived from `renewal_on` against today
    (spec D9), because the FE's add drawer cannot produce it.
    """

    __tablename__ = "ip_assets"

    startup_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("startups.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    type: Mapped[IpAssetType] = mapped_column(_enum(IpAssetType, 20), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    # A free string, not a closed set of codes: it has to hold "Global" and "EU" as well as a
    # country. Separate vocabulary from the formation jurisdictions (spec D10).
    jurisdiction: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[IpAssetStatus] = mapped_column(_enum(IpAssetStatus, 20), nullable=False)
    renewal_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )


class ComplianceItem(UUIDMixin, TimestampMixin, Base):
    """A filing with a due date, an optional proof of filing, and optional recurrence.

    Stored status is only `open | done`; `upcoming | due_soon | overdue` are derived from
    `due_on` against today (spec D12), so the badge, the overdue count and the reminders cannot
    disagree.
    """

    __tablename__ = "compliance_items"

    startup_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("startups.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # The FE calls this `filing`; stated in the integration guide.
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    # Nullable (spec D15): no create form exists yet to confirm it is always supplied, and
    # requiring a field the FE may omit is the wrong risk on a build-ahead shape.
    authority: Mapped[str | None] = mapped_column(String(120), nullable=True)
    due_on: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[ComplianceStatus] = mapped_column(
        _enum(ComplianceStatus, 10),
        nullable=False,
        default=ComplianceStatus.open,
        server_default=ComplianceStatus.open.value,
    )
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    proof_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    proof_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    recurrence: Mapped[Recurrence] = mapped_column(
        _enum(Recurrence, 12),
        nullable=False,
        default=Recurrence.none,
        server_default=Recurrence.none.value,
    )
    # The series' anchor day-of-month, so occurrences cannot drift (spec D16/D24). Set from
    # due_on.day on create, reset whenever a PATCH moves due_on, and never client-settable.
    anchor_day: Mapped[int] = mapped_column(Integer, nullable=False)
    # Unique, so a second spawn for the same predecessor is a no-op rather than a duplicate
    # occurrence (spec D16). SET NULL so a successor survives its predecessor's deletion.
    previous_item_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("compliance_items.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    # The member who answers for this filing (D-LEG-32). Distinct from `created_by`, which is an
    # audit stamp. SET NULL so a deleted account leaves an unowned item, not a dangling one. The
    # "live founder or team member" rule is checked on every write, not by the FK, because
    # membership changes without the user row changing.
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    __table_args__ = (Index("ix_compliance_items_startup_id_due_on", "startup_id", "due_on"),)


class ComplianceItemLink(UUIDMixin, TimestampMixin, Base):
    """A Documents record attached to a compliance item (D-LEG-32): a rich document OR an uploaded
    file, never both and never neither (the same CHECK as `advisor_requests` and `contracts`).

    CASCADE on all three FKs: a link to a hard-deleted document means nothing, and the item's own
    delete takes its links with it. A trashed document stays linked and reads as trashed, so
    restoring it restores the link.
    """

    __tablename__ = "compliance_item_links"

    item_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("compliance_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=True
    )
    file_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("document_files.id", ondelete="CASCADE"), nullable=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    __table_args__ = (
        CheckConstraint("(document_id IS NOT NULL) <> (file_id IS NOT NULL)", name="target"),
        # One link per item per document or file, so a double click is a no-op, not a duplicate.
        Index(
            "uq_compliance_item_links_item_document",
            "item_id",
            "document_id",
            unique=True,
            postgresql_where=text("document_id IS NOT NULL"),
        ),
        Index(
            "uq_compliance_item_links_item_file",
            "item_id",
            "file_id",
            unique=True,
            postgresql_where=text("file_id IS NOT NULL"),
        ),
    )


class LegalEntity(UUIDMixin, TimestampMixin, Base):
    """The company's legal entity, one row per workspace (D-LEG-31): what the Legal page's
    summary card shows, and what template auto-fill reads (`legal.entity_name`, `legal.reg_no`,
    `legal.jurisdiction`). Written by hand through `PUT /legal/entity`; nothing infers it."""

    __tablename__ = "legal_entities"

    startup_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("startups.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    jurisdiction: Mapped[str] = mapped_column(String(10), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    reg_no: Mapped[str | None] = mapped_column(String(60), nullable=True)
    formed_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class AdvisorRequest(UUIDMixin, TimestampMixin, Base):
    """A founder asking a legal advisor to review one document (PRD 13.6, gap rows 41 to 47).

    The attachment is a rich `Document` OR an uploaded `DocumentFile`, never both, which is how
    `document_shares` already solves the same problem (D-LEG-16). CASCADE on both: a request to
    review a deleted document means nothing, and SET NULL would leave the CHECK with two empty
    columns. Documents soft-deletes, so a hard delete is rare.

    Access to the content is NOT a grant and NOT a share. It is this row, read through
    `GET /legal/advisor-requests/{id}/document`, which answers the named advisor (while their
    `legal_advisor` membership is live) and the workspace's writers, and 404s for anyone else, a
    foreign workspace, or a cancelled request (D-LEG-16, lead conditions 2026-11-19).
    """

    __tablename__ = "advisor_requests"

    startup_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("startups.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    file_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("document_files.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    # SET NULL, like `support_tickets.assigned_to`: the request survives the account, and the
    # notification's recipient function already tells nobody when there is no advisor.
    advisor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    # The note to the advisor (row 43). Optional: the subject plus the document may be enough.
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[AdvisorRequestStatus] = mapped_column(
        _enum(AdvisorRequestStatus, 12),
        nullable=False,
        default=AdvisorRequestStatus.requested,
        server_default=AdvisorRequestStatus.requested.value,
    )
    # The reviewed draft (row 45). One column covers both attachment kinds: since an advisor can
    # author no `DocumentVersion` (ShareAccess has no edit level and every document write route
    # is founder + team member), a returned draft is always a new file. A second upload moves
    # this pointer; earlier drafts stay in the Documents library, so nothing is lost.
    returned_file_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("document_files.id", ondelete="SET NULL"),
        nullable=True,
    )
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    # Slice 3 (D-LEG-25): the contract this request is about, when it came from "Send to my legal
    # advisor". It is what lets the named advisor read that contract's AI review, and nothing
    # else does. SET NULL: deleting the contract leaves the request (correspondence) readable.
    # `use_alter` because `contracts.advisor_request_id` points back here (a cycle).
    contract_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "contracts.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_advisor_requests_contract_id_contracts",
        ),
        nullable=True,
        index=True,
    )

    __table_args__ = (
        # Named `target`, not `ck_advisor_requests_target`: the metadata naming convention is
        # `ck_%(table_name)s_%(constraint_name)s`, so this comes out as
        # `ck_advisor_requests_target`. `document_shares` declares its full name here and so
        # carries a doubled one in its metadata, which its migration had to work around.
        CheckConstraint(
            "(document_id IS NOT NULL) <> (file_id IS NOT NULL)",
            name="target",
        ),
    )


CONTRACT_SOURCES = ("template", "upload", "library")
CONTRACT_STATUSES = ("open", "accepted", "archived")
REVIEW_STATUSES = ("queued", "running", "ready", "failed", "skipped_budget")


class Contract(UUIDMixin, TimestampMixin, Base):
    """A contract the founder is looking at before signing (PRD 13.2/13.3, slice 3 design §6).

    The text lives in Documents: a rich `Document` OR an uploaded `DocumentFile`, never both,
    the same rule as `advisor_requests` (CHECK `target`). CASCADE on both, so a contract never
    outlives what it points at once Documents hard-deletes it (after the 30-day trash). Deleting
    a contract never touches the document or the file.

    PRD divergence: findings live in `contract_reviews` (a contract is reviewed more than once),
    and the signed state is read from `signature_requests`, never copied here.
    """

    __tablename__ = "contracts"

    startup_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("startups.id", ondelete="CASCADE"), nullable=False
    )
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    file_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("document_files.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    source: Mapped[str] = mapped_column(String(12), nullable=False)
    template_key: Mapped[str | None] = mapped_column(String(50), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    counterparty: Mapped[str | None] = mapped_column(String(200), nullable=True)
    contract_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    status: Mapped[str] = mapped_column(String(12), nullable=False, server_default="open")
    advisor_request_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("advisor_requests.id", ondelete="SET NULL"),
        nullable=True,
    )
    accepted_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    __table_args__ = (
        CheckConstraint("(document_id IS NOT NULL) <> (file_id IS NOT NULL)", name="target"),
        CheckConstraint("source IN ('template', 'upload', 'library')", name="source"),
        CheckConstraint("status IN ('open', 'accepted', 'archived')", name="status"),
        Index("ix_contracts_startup_created", "startup_id", "created_at"),
    )


class ContractReview(UUIDMixin, TimestampMixin, Base):
    """One AI review of one contract's text (PRD 13.3). Reviewed again on a new version or after
    a failure; the same text is never paid for twice (unique `(contract_id, content_sha256)`).

    `extracted_text` is what the model read, kept so the review screen can show it with the
    finding excerpts highlighted (D-LEG-26) and so the job never re-reads storage.
    """

    __tablename__ = "contract_reviews"

    startup_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("startups.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    contract_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False
    )
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    document_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="queued")
    error: Mapped[str | None] = mapped_column(String(60), nullable=True)
    overview: Mapped[str | None] = mapped_column(Text, nullable=True)
    governing_law: Mapped[str | None] = mapped_column(String(200), nullable=True)
    findings: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    counts: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    extracted_text: Mapped[str] = mapped_column(Text, nullable=False)
    char_count: Mapped[int] = mapped_column(Integer, nullable=False)
    job_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint("contract_id", "content_sha256", name="uq_contract_reviews_contract_sha"),
        CheckConstraint(
            "status IN ('queued', 'running', 'ready', 'failed', 'skipped_budget')", name="status"
        ),
        Index("ix_contract_reviews_contract_created", "contract_id", "created_at"),
    )
