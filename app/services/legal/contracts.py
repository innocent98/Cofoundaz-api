"""Contracts and their AI reviews (PRD 13.3, slice 3 design §4 to §8, API L3-B).

A contract points at text that lives in Documents: an uploaded PDF or DOCX (`file_id`) or a rich
document (`document_id`). This module never stores or deletes that text's source; it extracts the
text when a review is queued, keeps the extracted copy on the review, and lets the job read it.

Who sees what (design §8, D-LEG-25): founders and team members see every contract in the
workspace; a legal advisor sees ONLY contracts attached to a live advisor request naming them, and
gets the same 404 as a foreign id for every other one. The scoping lives in one query
(`_visible`), used by the list and by every single-contract read, so there is no second path that
could be left unscoped. Contracts whose document or file sits in the Documents trash are hidden
from everyone until restored (the trash purge then cascades them away).
"""

import uuid
from datetime import datetime
from pathlib import PurePath
from typing import Any

from sqlalchemy import exists, func, text
from sqlalchemy.orm import Query, Session

from app.core.errors import AiBudgetExhausted, AppError, NotFound
from app.db.models.document import Document, DocumentFile, SignatureRequest
from app.db.models.enums import AdvisorRequestStatus, MembershipRole, ScanStatus
from app.db.models.legal import AdvisorRequest, Contract, ContractReview
from app.platform.jobs import job_dispatcher
from app.platform.storage import get_storage
from app.schemas.legal_contracts import ContractCreate, ContractUpdate
from app.services.legal import contract_review as review_svc

LIST_LIMIT = 200
HISTORY_LIMIT = 50

# D-LEG-29 (§1.4 adapted, no dashes). Sent with every review so the FE renders the API's words.
DISCLAIMER = (
    "This is AI-assisted guidance, not legal advice. Cofoundaz is not a law firm, and this "
    "review can miss things. For anything non-standard, involve a licensed lawyer before you sign."
)


def file_not_clean() -> AppError:
    return AppError(
        "FILE_NOT_CLEAN",
        "This file hasn't passed the virus scan yet, so it can't be reviewed. "
        "Try again in a moment.",
        409,
    )


# ---- Targets and text ---------------------------------------------------------------------------


def _target(
    db: Session, startup_id: uuid.UUID, *, document_id: uuid.UUID | None, file_id: uuid.UUID | None
) -> tuple[Document | None, DocumentFile | None]:
    """The live document or file of THIS workspace, or 404 (a foreign or trashed id never says
    it exists). A file must be a PDF or DOCX (422) and have passed the scan (409)."""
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
    if file.content_type not in review_svc.REVIEWABLE_TYPES:
        raise review_svc.unsupported_type()
    if file.scan_status != ScanStatus.clean:
        raise file_not_clean()
    return None, file


def _text_of(doc: Document | None, file: DocumentFile | None) -> tuple[str, str, int | None]:
    """`(text, content_sha256, document_version)`. A file is hashed by its bytes, a document by
    its current version's text: the same bytes or the same version never pay twice."""
    if doc is not None:
        body = review_svc.extract_sections(doc.sections)
        return body, review_svc.sha256(body), doc.version
    assert file is not None  # nosec B101 - _target returns exactly one
    content = get_storage().read_private(file.storage_key)
    if content is None:
        raise NotFound()
    return review_svc.extract_file(content, file.content_type), review_svc.sha256(content), None


def _default_title(doc: Document | None, file: DocumentFile | None) -> str:
    if doc is not None:
        return (doc.title or "").strip()[:200] or "Untitled contract"
    assert file is not None  # nosec B101
    return PurePath(file.filename or "").stem.strip()[:200] or "Untitled contract"


def _lock(db: Session, key: str) -> None:
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": key})


# ---- Queue a review -----------------------------------------------------------------------------


def _reset(review: ContractReview, user_id: uuid.UUID, body: str) -> None:
    review.status = "queued"
    review.error = None
    review.overview = None
    review.governing_law = None
    review.findings = None
    review.counts = None
    review.extracted_text = body
    review.char_count = len(body)
    review.created_by = user_id
    review.reviewed_at = None
    # "Latest" is ordered by `created_at`, read as "when this run was queued", so a re-queued row
    # becomes the newest again. `clock_timestamp()`, not `now()`: `now()` is the transaction's
    # start, so two reviews queued in one transaction would tie and order at random.
    review.created_at = func.clock_timestamp()


def queue_review(
    db: Session,
    contract: Contract,
    user_id: uuid.UUID,
    *,
    skip_on_budget: bool = False,
    extracted: tuple[str, str, int | None] | None = None,
) -> tuple[ContractReview, bool]:
    """Queue a review of the contract's CURRENT text. Returns `(review, created)`.

    The same text already reviewed, or being reviewed, returns that review untouched and spends
    nothing (`created=False`). The same text whose earlier review failed or was skipped for
    budget is re-queued on that row (the unique key is per text). Over the daily allowance this
    raises 429 `AI_BUDGET_EXHAUSTED` before anything is queued; `skip_on_budget=True` (generate,
    L3-C) stores a `skipped_budget` review instead, so the draft still opens."""
    if extracted is None:
        doc, file = _target(
            db, contract.startup_id, document_id=contract.document_id, file_id=contract.file_id
        )
        extracted = _text_of(doc, file)
    body, sha, version = extracted
    _lock(db, f"contractreview:{contract.id}")
    review = db.query(ContractReview).filter_by(contract_id=contract.id, content_sha256=sha).first()
    if review is not None:
        review_svc.reconcile(db, review)
        if review.status in ("queued", "running", "ready"):
            return review, False
    if review_svc.cannot_afford(db, contract.startup_id, len(body)):
        if not skip_on_budget:
            raise AiBudgetExhausted()
        if review is None:
            review = ContractReview(
                startup_id=contract.startup_id,
                contract_id=contract.id,
                content_sha256=sha,
                document_version=version,
                extracted_text=body,
                char_count=len(body),
            )
            db.add(review)
        _reset(review, user_id, body)
        review.status = "skipped_budget"
        review.error = "over_budget"
        review.job_id = None
        db.flush()
        return review, True
    if review is None:
        review = ContractReview(
            startup_id=contract.startup_id,
            contract_id=contract.id,
            content_sha256=sha,
            document_version=version,
            extracted_text=body,
            char_count=len(body),
        )
        db.add(review)
    _reset(review, user_id, body)
    db.flush()
    job = job_dispatcher.enqueue(
        db, review_svc.JOB_TYPE, {"review_id": str(review.id)}, contract.startup_id
    )
    review.job_id = job.id
    db.flush()
    return review, True


def create_contract(
    db: Session, *, startup_id: uuid.UUID, user_id: uuid.UUID, data: ContractCreate
) -> tuple[Contract, ContractReview, bool]:
    """Create a contract for a Documents file or document and queue its review.

    Returns `(contract, review, created)`, where `created` is False when nothing new was made:
    the same file or document already has a contract that is not archived AND its current text
    already has a review. Then the founder gets that contract back and no tokens are spent.
    Everything is validated (target, type, scan, text length, budget) before any row is written,
    so a refused request leaves nothing behind."""
    doc, file = _target(db, startup_id, document_id=data.document_id, file_id=data.file_id)
    q = db.query(Contract).filter(Contract.startup_id == startup_id, Contract.status != "archived")
    if doc is not None:
        _lock(db, f"contract:{startup_id}:document:{doc.id}")
        q = q.filter(Contract.document_id == doc.id)
    else:
        assert file is not None  # nosec B101 - _target returns exactly one
        _lock(db, f"contract:{startup_id}:file:{file.id}")
        q = q.filter(Contract.file_id == file.id)
    existing = q.order_by(Contract.created_at.desc()).first()
    if existing is not None:
        review, review_created = queue_review(db, existing, user_id)
        return existing, review, review_created
    extracted = _text_of(doc, file)  # refuse no-text / too-long BEFORE the row exists
    if review_svc.cannot_afford(db, startup_id, len(extracted[0])):
        raise AiBudgetExhausted()
    contract = Contract(
        startup_id=startup_id,
        document_id=doc.id if doc is not None else None,
        file_id=file.id if file is not None else None,
        source=data.source or ("library" if doc is not None else "upload"),
        title=data.title or _default_title(doc, file),
        counterparty=data.counterparty or None,
        status="open",
        created_by=user_id,
    )
    db.add(contract)
    db.flush()
    review, _ = queue_review(db, contract, user_id, extracted=extracted)
    return contract, review, True


# ---- Reading (scoped) ---------------------------------------------------------------------------


def _visible(
    db: Session, startup_id: uuid.UUID, viewer_id: uuid.UUID, viewer_role: MembershipRole
) -> Query[Contract]:
    """Every contract this caller may see. THE scoping query (D-LEG-25): a legal advisor only
    sees contracts linked to a request naming them that is not cancelled (cancelling a request
    ends the advisor's access, as it does for the request's document in slice 2)."""
    q = (
        db.query(Contract)
        .outerjoin(Document, Document.id == Contract.document_id)
        .outerjoin(DocumentFile, DocumentFile.id == Contract.file_id)
        .filter(
            Contract.startup_id == startup_id,
            Document.trashed_at.is_(None),
            DocumentFile.trashed_at.is_(None),
        )
    )
    if viewer_role == MembershipRole.legal_advisor:
        q = q.filter(
            exists().where(
                AdvisorRequest.contract_id == Contract.id,
                AdvisorRequest.startup_id == startup_id,
                AdvisorRequest.advisor_user_id == viewer_id,
                AdvisorRequest.status != AdvisorRequestStatus.cancelled,
                AdvisorRequest.cancelled_at.is_(None),
            )
        )
    return q


def list_contracts(
    db: Session,
    *,
    startup_id: uuid.UUID,
    viewer_id: uuid.UUID,
    viewer_role: MembershipRole,
    include_archived: bool = False,
) -> list[Contract]:
    q = _visible(db, startup_id, viewer_id, viewer_role)
    if not include_archived:
        q = q.filter(Contract.status != "archived")
    return q.order_by(Contract.created_at.desc()).limit(LIST_LIMIT).all()


def get_contract(
    db: Session,
    *,
    startup_id: uuid.UUID,
    contract_id: uuid.UUID,
    viewer_id: uuid.UUID,
    viewer_role: MembershipRole,
    lock: bool = False,
) -> Contract:
    """One visible contract or 404. `lock=True` for every write (SELECT ... FOR UPDATE OF
    contracts), so a rename racing an archive cannot write over it."""
    q = _visible(db, startup_id, viewer_id, viewer_role).filter(Contract.id == contract_id)
    if lock:
        q = q.with_for_update(of=Contract).populate_existing()
    row = q.first()
    if row is None:
        raise NotFound()
    return row


def latest_reviews(db: Session, contracts: list[Contract]) -> dict[uuid.UUID, ContractReview]:
    """The newest review of each contract, in one query. Reconciles each one it returns (no
    commit here; the caller commits if anything changed)."""
    ids = [c.id for c in contracts]
    if not ids:
        return {}
    rows = (
        db.query(ContractReview)
        .filter(ContractReview.contract_id.in_(ids))
        .order_by(ContractReview.contract_id, ContractReview.created_at.desc())
        .distinct(ContractReview.contract_id)
        .all()
    )
    for r in rows:
        review_svc.reconcile(db, r)
    return {r.contract_id: r for r in rows}


def list_reviews(db: Session, contract: Contract) -> list[ContractReview]:
    rows = (
        db.query(ContractReview)
        .filter_by(contract_id=contract.id)
        .order_by(ContractReview.created_at.desc())
        .limit(HISTORY_LIMIT)
        .all()
    )
    for r in rows:
        review_svc.reconcile(db, r)
    return rows


# ---- Writes -------------------------------------------------------------------------------------


def update_contract(db: Session, contract: Contract, data: ContractUpdate) -> Contract:
    fields = data.model_fields_set
    if "title" in fields and data.title is not None:
        contract.title = data.title
    if "counterparty" in fields:
        contract.counterparty = data.counterparty or None
    if "status" in fields and data.status is not None:
        if data.status == "archived":
            contract.status = "archived"
        elif contract.status == "archived":
            contract.status = "accepted" if contract.accepted_at else "open"
    db.flush()
    return contract


def delete_contract(db: Session, contract: Contract) -> None:
    """The contract and (by FK CASCADE) its reviews. The document or file stays in Documents; an
    advisor request that named it keeps its history (`contract_id` SET NULL)."""
    db.delete(contract)
    db.flush()


# ---- Serialising --------------------------------------------------------------------------------


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def review_summary(r: ContractReview) -> dict[str, Any]:
    return {
        "id": str(r.id),
        "status": r.status,
        "error": r.error,
        "counts": r.counts,
        "document_version": r.document_version,
        "char_count": r.char_count,
        "job_id": str(r.job_id) if r.job_id else None,
        "created_at": r.created_at.isoformat(),
        "reviewed_at": _iso(r.reviewed_at),
    }


def review_detail(r: ContractReview) -> dict[str, Any]:
    return review_summary(r) | {
        "overview": r.overview,
        "governing_law": r.governing_law,
        "findings": r.findings or [],
        "extracted_text": r.extracted_text,
        "disclaimer": DISCLAIMER,
    }


def signatures_for(db: Session, contracts: list[Contract]) -> dict[uuid.UUID, SignatureRequest]:
    """The newest e-signature request of each contract, in one query (design §5.2: the signed
    state is READ from Documents, never copied). A file contract's request is on its file; a
    document contract's is on any PDF exported from that document (`source_document_id`)."""
    if not contracts:
        return {}
    file_ids = {c.file_id for c in contracts if c.file_id}
    doc_ids = {c.document_id for c in contracts if c.document_id}
    rows = (
        db.query(SignatureRequest, DocumentFile.source_document_id)
        .join(DocumentFile, DocumentFile.id == SignatureRequest.file_id)
        .filter(
            SignatureRequest.startup_id == contracts[0].startup_id,
            SignatureRequest.file_id.in_(file_ids) | DocumentFile.source_document_id.in_(doc_ids),
        )
        .order_by(SignatureRequest.created_at.desc())
        .all()
    )
    by_file: dict[uuid.UUID, SignatureRequest] = {}
    by_doc: dict[uuid.UUID, SignatureRequest] = {}
    for sig, source_doc in rows:
        by_file.setdefault(sig.file_id, sig)
        if source_doc is not None:
            by_doc.setdefault(source_doc, sig)
    out: dict[uuid.UUID, SignatureRequest] = {}
    for c in contracts:
        hit = None
        if c.document_id is not None:
            hit = by_doc.get(c.document_id)
        elif c.file_id is not None:
            hit = by_file.get(c.file_id)
        if hit is not None:
            out[c.id] = hit
    return out


def signature_out(sig: SignatureRequest | None) -> dict[str, Any] | None:
    if sig is None:
        return None
    return {
        "id": str(sig.id),
        "status": sig.status.value,
        "file_id": str(sig.file_id),
        "requested_at": sig.created_at.isoformat(),
        "signed_at": _iso(sig.completed_at),
    }


def _target_out(db: Session, c: Contract) -> dict[str, Any]:
    if c.document_id is not None:
        title = db.query(Document.title).filter(Document.id == c.document_id).scalar()
        return {"kind": "document", "id": str(c.document_id), "name": title}
    name = db.query(DocumentFile.filename).filter(DocumentFile.id == c.file_id).scalar()
    return {"kind": "file", "id": str(c.file_id), "name": name}


def contract_out(
    db: Session,
    c: Contract,
    latest: ContractReview | None,
    *,
    for_advisor: bool,
    detail: bool = False,
    signatures: dict[uuid.UUID, SignatureRequest] | None = None,
) -> dict[str, Any]:
    """One shape for everyone, minus the member ids for a legal advisor (D-LEG-15: an advisor's
    view carries no other member's user id). A list passes `signatures` from one
    `signatures_for` call; a single contract looks its own up."""
    if signatures is None:
        signatures = signatures_for(db, [c])
    out: dict[str, Any] = {
        "id": str(c.id),
        "title": c.title,
        "counterparty": c.counterparty,
        "contract_type": c.contract_type,
        "source": c.source,
        "template_key": c.template_key,
        "status": c.status,
        "target": _target_out(db, c),
        "advisor_request_id": str(c.advisor_request_id) if c.advisor_request_id else None,
        "accepted_at": _iso(c.accepted_at),
        "signature": signature_out(signatures.get(c.id)),
        "created_at": c.created_at.isoformat(),
        "updated_at": c.updated_at.isoformat(),
    }
    if not for_advisor:
        out["created_by"] = str(c.created_by) if c.created_by else None
        out["accepted_by"] = str(c.accepted_by) if c.accepted_by else None
    if detail:
        out["latest_review"] = review_detail(latest) if latest else None
    else:
        out["latest_review"] = review_summary(latest) if latest else None
    return out
