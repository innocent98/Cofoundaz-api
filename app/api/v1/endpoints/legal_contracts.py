"""Legal slice 3, API L3-B and L3-C: contracts, their AI reviews, generate from a template, and
the two hand-offs (PRD 13.2, 13.3, design §3.3, §5, §10).

Mounted under `/legal` beside the slice 1 and 2 routes. Roles (design §8): founders and team
members read and write; a legal advisor reads ONLY contracts attached to a live request naming
them (D-LEG-25, scoped in `contracts._visible`) and writes nothing; every other role is 403, and
another workspace's id is a 404.
"""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.deps import get_verified_user
from app.core.envelope import success_response
from app.core.errors import NotFound
from app.core.rate_limit import _rate_limit_key, limiter
from app.db.models.enums import LEGAL_ROLES, MembershipRole
from app.db.models.membership import Membership
from app.db.models.startup import Startup
from app.db.models.user import User
from app.db.session import get_db
from app.db.tenancy import require_role
from app.schemas.legal_contracts import (
    ContractAccept,
    ContractCreate,
    ContractGenerate,
    ContractSendToAdvisor,
    ContractUpdate,
)
from app.services.documents.service import serialize_document
from app.services.legal import advisor_requests as advisor_svc
from app.services.legal import contracts as svc
from app.services.legal import handoffs

router = APIRouter()

_reader = require_role(*LEGAL_ROLES)
_writer = require_role(MembershipRole.founder, MembershipRole.team_member)

# Design §4.4: 20 per hour PER WORKSPACE on anything that queues a review (the token budget is
# per workspace too). The key is the workspace header, which is safe to trust here: slowapi
# counts inside the endpoint wrapper, after FastAPI has resolved `_writer`, so a caller who is
# not a writer of that workspace is refused before the counter moves.
REVIEW_LIMIT = "20/hour"
REVIEW_SCOPE = "legal-contract-review"
# Design §5.1: send-to-advisor shares slice 2's create limit AND its counter (same scope, same
# default per-caller key), so the two routes cannot be used to double the outside-mail budget.
ADVISOR_REQUEST_LIMIT = "30/hour"
ADVISOR_REQUEST_SCOPE = "legal-advisor-request-create"


def _workspace_key(request: Request) -> str:
    """The CANONICAL workspace id. FastAPI accepts any UUID spelling in the header (upper case,
    no hyphens, braces), so keying on the raw string would let one workspace use many counters.
    An unparseable header never reaches the endpoint (422), but falls back to the caller."""
    try:
        return f"ws:{uuid.UUID(request.headers.get('X-Workspace-Id', ''))}"
    except ValueError:
        return _rate_limit_key(request)


def _for_advisor(membership: Membership) -> bool:
    return membership.role == MembershipRole.legal_advisor


def _created_or_existing(payload: dict[str, Any], created: bool) -> Any:
    """201/202 when something new was made, 200 with `deduplicated: true` when the same text
    already had a review (no tokens spent)."""
    if created:
        return success_response(payload)
    return JSONResponse(status_code=200, content=success_response(payload))


@router.post("/contracts", status_code=status.HTTP_201_CREATED)
@limiter.shared_limit(REVIEW_LIMIT, scope=REVIEW_SCOPE, key_func=_workspace_key)
def create_contract(
    request: Request,
    payload: ContractCreate,
    membership: Membership = Depends(_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> Any:
    """Create a contract for a Documents PDF/DOCX file or a rich document, and queue its AI review.

    201 with the queued review; 200 with `deduplicated: true` when that file or document already
    has an open contract whose current text was already reviewed. Refusals, with nothing
    written: 404 foreign/trashed target, 409 `FILE_NOT_CLEAN`, 422 `CONTRACT_UNSUPPORTED_TYPE`,
    `CONTRACT_UNREADABLE`, `CONTRACT_NO_TEXT`, `CONTRACT_TOO_LONG`, 429 `AI_BUDGET_EXHAUSTED`.
    """
    contract, review, created = svc.create_contract(
        db, startup_id=membership.startup_id, user_id=user.id, data=payload
    )
    db.commit()
    body = {
        "contract": svc.contract_out(db, contract, review, for_advisor=False),
        "review": svc.review_summary(review),
        "deduplicated": not created,
    }
    return _created_or_existing(body, created)


@router.get("/contracts", response_model=dict[str, Any])
def list_contracts(
    include_archived: bool = False,
    membership: Membership = Depends(_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Newest first, archived hidden unless `include_archived=true`. Scoped to the caller: a legal
    advisor gets only the contracts attached to a live request naming them."""
    rows = svc.list_contracts(
        db,
        startup_id=membership.startup_id,
        viewer_id=user.id,
        viewer_role=membership.role,
        include_archived=include_archived,
    )
    latest = svc.latest_reviews(db, rows)
    signatures = svc.signatures_for(db, rows)
    db.commit()  # a dead job found by reconcile() is now `failed`
    advisor = _for_advisor(membership)
    return success_response(
        {
            "contracts": [
                svc.contract_out(
                    db, c, latest.get(c.id), for_advisor=advisor, signatures=signatures
                )
                for c in rows
            ]
        }
    )


@router.get("/contracts/{contract_id}", response_model=dict[str, Any])
def get_contract(
    contract_id: uuid.UUID,
    membership: Membership = Depends(_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """The contract and its latest review in full: overview, findings, counts, the extracted text
    the excerpts point into, and the disclaimer. Poll this (or `GET /jobs/{job_id}`) while the
    review is `queued` or `running`."""
    c = svc.get_contract(
        db,
        startup_id=membership.startup_id,
        contract_id=contract_id,
        viewer_id=user.id,
        viewer_role=membership.role,
    )
    latest = svc.latest_reviews(db, [c]).get(c.id)
    db.commit()
    return success_response(
        svc.contract_out(db, c, latest, for_advisor=_for_advisor(membership), detail=True)
    )


@router.patch("/contracts/{contract_id}", response_model=dict[str, Any])
def update_contract(
    contract_id: uuid.UUID,
    payload: ContractUpdate,
    membership: Membership = Depends(_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Rename, set or clear the counterparty, archive or un-archive."""
    c = svc.get_contract(
        db,
        startup_id=membership.startup_id,
        contract_id=contract_id,
        viewer_id=user.id,
        viewer_role=membership.role,
        lock=True,
    )
    svc.update_contract(db, c, payload)
    latest = svc.latest_reviews(db, [c]).get(c.id)
    db.commit()
    return success_response(svc.contract_out(db, c, latest, for_advisor=False))


@router.delete("/contracts/{contract_id}", response_model=dict[str, Any])
def delete_contract(
    contract_id: uuid.UUID,
    membership: Membership = Depends(_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Remove the contract and its reviews. The file or document stays in Documents."""
    c = svc.get_contract(
        db,
        startup_id=membership.startup_id,
        contract_id=contract_id,
        viewer_id=user.id,
        viewer_role=membership.role,
        lock=True,
    )
    svc.delete_contract(db, c)
    db.commit()
    return success_response({"id": str(contract_id), "deleted": True})


@router.post("/contracts/{contract_id}/reviews", status_code=status.HTTP_202_ACCEPTED)
@limiter.shared_limit(REVIEW_LIMIT, scope=REVIEW_SCOPE, key_func=_workspace_key)
def rerun_review(
    request: Request,
    contract_id: uuid.UUID,
    membership: Membership = Depends(_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> Any:
    """Review the contract's CURRENT text again: after the document changed, or after a failed
    or skipped review. 202 with the queued review; 200 with `deduplicated: true` when this exact
    text already has a review that is queued, running or ready (no tokens spent)."""
    c = svc.get_contract(
        db,
        startup_id=membership.startup_id,
        contract_id=contract_id,
        viewer_id=user.id,
        viewer_role=membership.role,
    )
    review, created = svc.queue_review(db, c, user.id)
    db.commit()
    return _created_or_existing(
        {"review": svc.review_summary(review), "deduplicated": not created}, created
    )


@router.get("/contracts/{contract_id}/reviews", response_model=dict[str, Any])
def list_reviews(
    contract_id: uuid.UUID,
    membership: Membership = Depends(_reader),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Review history, newest first, as summaries (status, counts, dates; no text)."""
    c = svc.get_contract(
        db,
        startup_id=membership.startup_id,
        contract_id=contract_id,
        viewer_id=user.id,
        viewer_role=membership.role,
    )
    rows = svc.list_reviews(db, c)
    db.commit()
    return success_response({"reviews": [svc.review_summary(r) for r in rows]})


# ---- L3-C: generate and the hand-offs -----------------------------------------------------------


@router.post("/templates/{key}/generate", status_code=status.HTTP_201_CREATED)
@limiter.shared_limit(REVIEW_LIMIT, scope=REVIEW_SCOPE, key_func=_workspace_key)
def generate_contract(
    request: Request,
    key: str,
    payload: ContractGenerate,
    membership: Membership = Depends(_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Generate a draft from a Legal template and queue its AI review (design §3.3, D-LEG-22).

    201 `{contract, document, review}`; the FE routes to `/legal/review/{contract.id}` and polls
    as for an uploaded contract. Over the daily AI allowance the draft is still created and
    `review.status` is `skipped_budget` (re-run later with `POST /legal/contracts/{id}/reviews`).
    404 for an unknown key, an unreviewed draft where drafts are hidden (production), and the
    founder agreement (Documents only); 422 for a bad value. Shares the 20/hour per-workspace
    review limit."""
    startup = db.get(Startup, membership.startup_id)
    if startup is None:
        raise NotFound()
    contract, doc, review = handoffs.generate(db, startup, user_id=user.id, key=key, data=payload)
    db.commit()
    return success_response(
        {
            "contract": svc.contract_out(db, contract, review, for_advisor=False),
            "document": serialize_document(doc, db=db),
            "review": svc.review_summary(review),
        }
    )


@router.post("/contracts/{contract_id}/send-to-advisor", status_code=status.HTTP_201_CREATED)
@limiter.shared_limit(ADVISOR_REQUEST_LIMIT, scope=ADVISOR_REQUEST_SCOPE)
def send_to_advisor(
    request: Request,
    contract_id: uuid.UUID,
    payload: ContractSendToAdvisor,
    membership: Membership = Depends(_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """ "Send to my legal advisor" (design §5.1, D-LEG-30): a slice 2 advisor request for this
    contract's document or file, subject "Review: {title}", linked to the contract so the advisor
    can read its AI review (D-LEG-25).

    201 `{advisor_request, contract}`. Every slice 2 rule applies: 422 on `advisor_user_id`
    unless they are a live legal advisor here, 422 on `file_id` for a file that has not passed
    the scan, 404 for a foreign or trashed target. 409 `CONTRACT_ARCHIVED`."""
    c = svc.get_contract(
        db,
        startup_id=membership.startup_id,
        contract_id=contract_id,
        viewer_id=user.id,
        viewer_role=membership.role,
        lock=True,
    )
    row = handoffs.send_to_advisor(db, c, user_id=user.id, data=payload)
    latest = svc.latest_reviews(db, [c]).get(c.id)
    db.commit()
    return success_response(
        {
            "advisor_request": advisor_svc.serialize_request(db, row),
            "contract": svc.contract_out(db, c, latest, for_advisor=False),
        }
    )


@router.post("/contracts/{contract_id}/accept", response_model=dict[str, Any])
def accept_contract(
    contract_id: uuid.UUID,
    payload: ContractAccept,
    membership: Membership = Depends(_writer),  # noqa: B008
    user: User = Depends(get_verified_user),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """ "Accept & continue to signature" (design §5.2, D-LEG-27).

    200 `{contract, file_id, file_scan_status, sign_path}`. A generated or library document is
    exported to PDF (the same file again if this version was already exported); an uploaded PDF
    is used as it is. Open `sign_path` once `file_scan_status` is `clean`; until then poll
    `GET /documents/files/{file_id}`. The confirmations are about the review of the CURRENT text
    (matched by content, never "the newest review"). Refusals, nothing written: 422
    `HIGH_RISK_NOT_ACKNOWLEDGED` (with `high`) when that review has high risk findings and
    `acknowledge_high_risk` is not true; 422 `CONTRACT_NOT_REVIEWED` (with `review_status`) when
    the current text has no finished review and `acknowledge_unreviewed` is not true; 422
    `CONTRACT_NOT_SIGNABLE` for a DOCX; 409 `CONTRACT_ARCHIVED`."""
    c = svc.get_contract(
        db,
        startup_id=membership.startup_id,
        contract_id=contract_id,
        viewer_id=user.id,
        viewer_role=membership.role,
        lock=True,
    )
    file = handoffs.accept(db, c, user_id=user.id, data=payload)
    latest = svc.latest_reviews(db, [c]).get(c.id)
    db.commit()
    return success_response(
        {
            "contract": svc.contract_out(db, c, latest, for_advisor=False),
            "file_id": str(file.id),
            "file_scan_status": file.scan_status.value,
            "sign_path": handoffs.sign_path(file),
        }
    )
