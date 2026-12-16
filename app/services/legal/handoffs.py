"""Legal slice 3, API L3-C: generate a contract from a template, and its two hand-offs
(design §3.3, §5.1, §5.2; D-LEG-22, D-LEG-27, D-LEG-30).

Nothing here is a new engine. Generate is the Documents generator plus `contracts.queue_review`;
"Send to my legal advisor" is slice 2's `create_request`, called in-process so every slice 2 rule
(a live `legal_advisor`, a clean file, 404 for a foreign or trashed target) holds unchanged;
"Accept & continue to signature" is the Documents PDF export plus the e-sign page path. The
callers hold the contract row lock (`contracts.get_contract(lock=True)`) for both hand-offs.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFound
from app.db.models.document import Document, DocumentFile
from app.db.models.legal import AdvisorRequest, Contract, ContractReview
from app.db.models.startup import Startup
from app.platform.events import event_bus
from app.platform.storage import get_storage
from app.schemas.legal import AdvisorRequestCreate
from app.schemas.legal_contracts import ContractAccept, ContractGenerate, ContractSendToAdvisor
from app.services.documents.export import export_document
from app.services.documents.generator import (
    build_form,
    clean_values,
    create_from_template,
    load_context,
)
from app.services.documents.template_defs import DocumentTemplate
from app.services.legal import advisor_requests as advisor_svc
from app.services.legal import contract_review as review_svc
from app.services.legal.contracts import queue_review
from app.services.legal.templates import get_legal_template

SIGN_PATH = "/documents/signatures?file={file_id}"
SUBJECT_PREFIX = "Review: "
_SUBJECT_MAX = 200  # `schemas.legal.Name`


def contract_archived() -> AppError:
    return AppError(
        "CONTRACT_ARCHIVED",
        "This contract is archived. Restore it before you continue.",
        409,
    )


def not_signable() -> AppError:
    return AppError(
        "CONTRACT_NOT_SIGNABLE",
        "E-signature needs a PDF. Export it as PDF and upload that copy.",
        422,
    )


def high_risk_not_acknowledged(high: int) -> AppError:
    noun, them = ("finding", "it") if high == 1 else ("findings", "them")
    return AppError(
        "HIGH_RISK_NOT_ACKNOWLEDGED",
        f"This contract has {high} high risk {noun}. "
        f"Confirm you have read {them} before you continue to signature.",
        422,
        extra={"high": high},
    )


def not_reviewed(review_status: str | None) -> AppError:
    return AppError(
        "CONTRACT_NOT_REVIEWED",
        "The current text of this contract has not been reviewed. "
        "Confirm to continue to signature without a review.",
        422,
        extra={"review_status": review_status},
    )


# ---- Generate (§3.3) ----------------------------------------------------------------------------


def _require_fields(
    db: Session,
    startup: Startup,
    user_id: uuid.UUID,
    tmpl: DocumentTemplate,
    values: dict[str, Any],
) -> None:
    """422 naming every required field still empty after auto-fill. Documents' own instantiate
    leaves a missing value as a visible `[Label]` for the founder to edit; a Legal draft goes
    straight to review and on to signature, so "the laws of [Governing law]" must never get
    that far. Checked before anything is written."""
    form = build_form(load_context(db, startup, user_id), tmpl, clean_values(tmpl, values))
    missing = [f for f in form["fields"] if f["required"] and not f["value"]]
    if missing:
        errors = [
            {"field": f"values.{f['key']}", "message": f"Fill in {f['label']}."} for f in missing
        ]
        raise AppError("VALIDATION_ERROR", errors[0]["message"], 422, field_errors=errors)


def generate(
    db: Session, startup: Startup, *, user_id: uuid.UUID, key: str, data: ContractGenerate
) -> tuple[Contract, Document, ContractReview]:
    """Template plus values: the rich document (with the D-DOC-4 disclaimer, as Documents makes
    it), a `source=template` contract, and one review (D-LEG-22).

    Over the daily AI allowance the draft and the contract are still created and the review is
    stored as `skipped_budget` (the founder re-runs it later). Every other refusal (unknown or
    hidden template 404, a bad or missing required value 422, a draft too long to review 422) writes nothing: the
    caller commits only after this returns."""
    tmpl = get_legal_template(key)
    _require_fields(db, startup, user_id, tmpl, data.values)
    doc, _form, _ai = create_from_template(
        db,
        startup,
        user_id=user_id,
        template_key=tmpl.key,
        values=data.values,
        title=data.title,
        folder=None,
        want_ai=False,
        ai_sections=None,
    )
    contract = Contract(
        startup_id=startup.id,
        document_id=doc.id,
        source="template",
        template_key=tmpl.key,
        title=(doc.title or tmpl.name)[:200],
        counterparty=data.counterparty or None,
        status="open",
        created_by=user_id,
    )
    db.add(contract)
    db.flush()
    review, _ = queue_review(db, contract, user_id, skip_on_budget=True)
    return contract, doc, review


# ---- Send to my legal advisor (§5.1, D-LEG-30) --------------------------------------------------


def send_to_advisor(
    db: Session, contract: Contract, *, user_id: uuid.UUID, data: ContractSendToAdvisor
) -> AdvisorRequest:
    """A slice 2 advisor request for the contract's own document or file, linked both ways.

    `advisor_requests.contract_id` is the source of truth for the advisor's access to the
    contract and its reviews (D-LEG-25, `contracts._visible`); `contracts.advisor_request_id`
    points at the newest request, for the founder's view. The slice 2 notification (and e-mail,
    per D-LEG-15) is published here, before the caller's commit, as the slice 2 route does."""
    if contract.status == "archived":
        raise contract_archived()
    request = AdvisorRequestCreate(
        subject=(SUBJECT_PREFIX + contract.title)[:_SUBJECT_MAX],
        advisor_user_id=data.advisor_user_id,
        document_id=contract.document_id,
        file_id=contract.file_id,
        note=data.note,
    )
    row = advisor_svc.create_request(
        db, startup_id=contract.startup_id, actor_id=user_id, data=request
    )
    row.contract_id = contract.id
    contract.advisor_request_id = row.id
    db.flush()
    event_bus.publish(db, advisor_svc.EVENT_CREATED, advisor_svc.created_payload(db, row))
    return row


# ---- Accept & continue to signature (§5.2, D-LEG-27) --------------------------------------------


def _current_review(
    db: Session, contract: Contract, doc: Document | None, file: DocumentFile | None
) -> ContractReview | None:
    """The review of the text that will actually be signed, or None.

    Matched by content hash, exactly as `contracts.queue_review` keys reviews: a file by its
    bytes, a document by its current extracted text. Never "the newest ready review": re-review
    dedupes on the hash and hands back the OLD row, so after v1 (high risk) -> v2 (clean) ->
    back to v1, the newest ready review is v2's while v1's text is what gets exported. A
    document whose text cannot be reviewed at all (too long, no text) has no review."""
    if doc is not None:
        try:
            sha = review_svc.sha256(review_svc.extract_sections(doc.sections))
        except AppError:
            return None
    else:
        assert file is not None  # nosec B101 - exactly one target
        content = get_storage().read_private(file.storage_key)
        if content is None:
            raise NotFound()
        sha = review_svc.sha256(content)
    review = db.query(ContractReview).filter_by(contract_id=contract.id, content_sha256=sha).first()
    if review is not None:
        review_svc.reconcile(db, review)
    return review


def _target_for_signing(
    db: Session, contract: Contract
) -> tuple[Document | None, DocumentFile | None]:
    """The live document (row-locked, so the text checked is the text exported) or the uploaded
    PDF. 404 when gone or trashed; 422 for a DOCX, before any confirmation is asked for."""
    if contract.document_id is not None:
        doc = (
            db.query(Document)
            .filter(
                Document.id == contract.document_id,
                Document.startup_id == contract.startup_id,
                Document.trashed_at.is_(None),
            )
            .with_for_update()
            .first()
        )
        if doc is None:
            raise NotFound()
        return doc, None
    file = (
        db.query(DocumentFile)
        .filter(
            DocumentFile.id == contract.file_id,
            DocumentFile.startup_id == contract.startup_id,
            DocumentFile.trashed_at.is_(None),
        )
        .with_for_update()
        .first()
    )
    if file is None:
        raise NotFound()
    if file.content_type != review_svc.PDF:
        raise not_signable()
    return None, file


def accept(
    db: Session, contract: Contract, *, user_id: uuid.UUID, data: ContractAccept
) -> DocumentFile:
    """Mark the contract accepted and return the PDF to send for signature.

    The gate (D-LEG-27) reads the review of the CURRENT text only (`_current_review`):
    - ready with high risk findings: 422 `HIGH_RISK_NOT_ACKNOWLEDGED` unless
      `acknowledge_high_risk`;
    - no ready review of this text (never reviewed, queued, running, failed, skipped for
      budget, or too long to review): 422 `CONTRACT_NOT_REVIEWED` unless
      `acknowledge_unreviewed`. Accept stays possible, after an explicit confirmation;
    - ready with no high risk finding: no confirmation.
    Other refusals: archived 409, a DOCX 422. Nothing is written on any refusal. Accepting again
    refreshes who and when (the text may have changed since)."""
    if contract.status == "archived":
        raise contract_archived()
    doc, file = _target_for_signing(db, contract)
    review = _current_review(db, contract, doc, file)
    if review is None or review.status != "ready":
        if not data.acknowledge_unreviewed:
            raise not_reviewed(review.status if review is not None else None)
    else:
        high = int((review.counts or {}).get("high", 0))
        if high and not data.acknowledge_high_risk:
            raise high_risk_not_acknowledged(high)
    if doc is not None:
        file, _created = export_document(db, doc, "pdf", actor_id=user_id)
    assert file is not None  # nosec B101
    contract.status = "accepted"
    contract.accepted_by = user_id
    contract.accepted_at = datetime.now(UTC)
    db.flush()
    return file


def sign_path(file: DocumentFile) -> str:
    return SIGN_PATH.format(file_id=file.id)
