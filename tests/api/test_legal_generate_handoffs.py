"""Legal slice 3, API L3-C: generate from a template, "Send to my legal advisor" and "Accept &
continue to signature" (design §3.3, §5.1, §5.2, §8; D-LEG-22, D-LEG-27, D-LEG-30).

Reviews are drained through `runner.run_once` (the #269 lesson), via the L3-B test's `_drain`."""

from datetime import UTC, datetime

import pytest

from app.core.config import settings
from app.db.models.document import Document, DocumentFile, SignatureRequest
from app.db.models.enums import MembershipRole, ScanStatus, SignatureRequestStatus
from app.db.models.legal import AdvisorRequest, Contract, ContractReview
from app.db.models.notification import Notification
from app.platform import llm_budget
from app.services.legal import contract_review
from tests.api.test_legal import BASE, FORBIDDEN_ROLES, WRITER_ROLES, _member
from tests.api.test_legal_contracts import _drain
from tests.contract_helpers import (
    DOCX,
    CannedContractLLM,
    canned_review,
    contract_docx,
    contract_pdf,
    store_file,
)

C = f"{BASE}/contracts"
T = f"{BASE}/templates"
REQUESTS = f"{BASE}/advisor-requests"
ZERO = "00000000-0000-0000-0000-000000000000"
BOTH = {"acknowledge_high_risk": True, "acknowledge_unreviewed": True}
NDA_VALUES = {
    "receiving_party": "Example Partner Inc",
    "purpose": "Evaluate a pilot.",
    "governing_law": "Nigeria",
}


@pytest.fixture(autouse=True)
def billed(monkeypatch):
    charges: list[int] = []
    monkeypatch.setattr(llm_budget, "_debit_independent", lambda _sid, n: charges.append(n))
    return charges


@pytest.fixture()
def llm(monkeypatch):
    canned = CannedContractLLM()
    monkeypatch.setattr(llm_budget, "get_llm_client", lambda: canned)
    monkeypatch.setattr(settings, "LLM_DAILY_TOKEN_BUDGET", 100_000)
    return canned


@pytest.fixture()
def w(db):
    """A workspace with one member of every role, and a clean NDA PDF in Documents."""
    founder, startup, fh = _member(db)
    heads = {MembershipRole.founder: fh}
    users = {MembershipRole.founder: founder}
    for role in MembershipRole:
        if role != MembershipRole.founder:
            u, _s, h = _member(db, role=role, startup=startup)
            heads[role], users[role] = h, u
    f = store_file(db, startup, founder, contract_pdf())
    db.commit()
    return {"s": startup, "h": heads, "u": users, "file": f}


def _generate(client, w, key="nda", role=MembershipRole.founder, **body):
    body.setdefault("values", dict(NDA_VALUES))
    return client.post(f"{T}/{key}/generate", headers=w["h"][role], json=body)


def _upload_contract(client, w, file=None):
    r = client.post(
        C, headers=w["h"][MembershipRole.founder], json={"file_id": str((file or w["file"]).id)}
    )
    assert r.status_code == 201, r.text
    return r.json()["data"]["contract"]["id"]


def _advisor(w):
    return str(w["u"][MembershipRole.legal_advisor].id)


def _counts(db):
    db.expire_all()
    return (
        db.query(Document).count(),
        db.query(Contract).count(),
        db.query(ContractReview).count(),
        db.query(AdvisorRequest).count(),
    )


# ---- generate (§3.3) --------------------------------------------------------------------------


@pytest.mark.parametrize("role", list(MembershipRole))
def test_generate_by_role(client, w, llm, role):
    r = _generate(client, w, role=role)
    if role in WRITER_ROLES:
        assert r.status_code == 201, r.text
    else:
        # The legal advisor reads the catalogue but cannot generate (design §8).
        assert role == MembershipRole.legal_advisor or role in FORBIDDEN_ROLES
        assert r.status_code == 403, r.text


def test_generate_makes_document_contract_and_a_queued_review(client, db, w, llm):
    r = _generate(client, w, title="Pilot NDA", counterparty="Example Partner Inc")
    assert r.status_code == 201, r.text
    data = r.json()["data"]
    c, doc, review = data["contract"], data["document"], data["review"]
    assert c["source"] == "template" and c["template_key"] == "nda"
    assert c["title"] == "Pilot NDA" and c["counterparty"] == "Example Partner Inc"
    assert c["status"] == "open" and c["signature"] is None
    assert c["target"] == {"kind": "document", "id": doc["id"], "name": "Pilot NDA"}
    assert doc["template_key"] == "nda" and doc["disclaimer"]
    body = " ".join(s["body"] for s in doc["sections"])
    assert "Example Partner Inc" in body and "Evaluate a pilot." in body
    assert review["status"] == "queued" and review["job_id"]

    _drain(db)
    got = client.get(f"{C}/{c['id']}", headers=w["h"][MembershipRole.founder]).json()["data"]
    assert got["latest_review"]["status"] == "ready"
    assert got["latest_review"]["counts"]["n"] == len(got["latest_review"]["findings"])
    assert len(llm.calls) == 1


def test_generate_over_budget_still_creates_the_draft(client, db, w, llm, monkeypatch):
    monkeypatch.setattr(settings, "LLM_DAILY_TOKEN_BUDGET", 1)
    r = _generate(client, w)
    assert r.status_code == 201, r.text
    data = r.json()["data"]
    assert data["review"]["status"] == "skipped_budget"
    assert data["review"]["error"] == "over_budget" and data["review"]["job_id"] is None
    assert db.get(Document, data["document"]["id"]) is not None
    _drain(db)
    assert llm.calls == []

    # Later, with allowance again, the re-run queues it on the same row.
    monkeypatch.setattr(settings, "LLM_DAILY_TOKEN_BUDGET", 100_000)
    cid = data["contract"]["id"]
    rr = client.post(f"{C}/{cid}/reviews", headers=w["h"][MembershipRole.founder])
    assert rr.status_code == 202, rr.text
    assert rr.json()["data"]["review"]["id"] == data["review"]["id"]


def test_hidden_draft_is_a_404_in_production_and_writes_nothing(client, db, w, llm, monkeypatch):
    monkeypatch.setattr(settings, "LEGAL_DRAFT_TEMPLATES_VISIBLE", False)
    before = _counts(db)
    values = {"party_b": "Example Partner Inc", "purpose": "A pilot.", "governing_law": "Nigeria"}
    r = _generate(client, w, key="mutual_nda", values=values)
    assert r.status_code == 404, r.text
    assert _counts(db) == before
    # The grandfathered one-way NDA stays generatable with the flag off.
    assert _generate(client, w, key="nda").status_code == 201

    monkeypatch.setattr(settings, "LEGAL_DRAFT_TEMPLATES_VISIBLE", True)
    assert _generate(client, w, key="mutual_nda", values=values).status_code == 201


def test_generate_refuses_outside_the_legal_catalogue(client, db, w, llm):
    before = _counts(db)
    # The founder agreement lives in the Documents gallery only (D-LEG-21).
    assert _generate(client, w, key="founder_agreement", values={}).status_code == 404
    assert _generate(client, w, key="business_plan", values={}).status_code == 404
    assert _generate(client, w, key="no_such_template", values={}).status_code == 404
    assert _counts(db) == before


def test_generate_bad_values_are_422_and_write_nothing(client, db, w, llm):
    before = _counts(db)
    r = _generate(client, w, values={"not_a_field": "x"})
    assert r.status_code == 422, r.text
    assert r.json()["error"]["field_errors"][0]["field"] == "values.not_a_field"
    assert _generate(client, w, values={"purpose": 7}).status_code == 422
    assert _generate(client, w, surprise=True).status_code == 422
    assert _counts(db) == before


def test_generate_refuses_missing_required_fields_and_writes_nothing(client, db, w, llm):
    """Auto-fill counts (the company name comes from the profile, the date from today); what is
    still empty after it is a 422 per field, so no "[Governing law]" draft reaches signature."""
    before = _counts(db)
    r = _generate(client, w, values={"purpose": "   "})
    assert r.status_code == 422, r.text
    fields = [e["field"] for e in r.json()["error"]["field_errors"]]
    assert fields == ["values.receiving_party", "values.purpose", "values.governing_law"]
    assert r.json()["error"]["field_errors"][0]["message"] == "Fill in Receiving party."
    assert _counts(db) == before


def test_generate_in_another_workspace_is_not_possible(client, db, w, llm):
    """The workspace is the caller's header: a non-member of it is refused (403, the tenancy
    rule for a workspace you do not belong to), and nothing lands in either workspace."""
    _u, _other, oh = _member(db)
    db.commit()
    before = _counts(db)
    h = {**oh, "X-Workspace-Id": str(w["s"].id)}
    r = client.post(f"{T}/nda/generate", headers=h, json={"values": NDA_VALUES})
    assert r.status_code == 403, r.text
    assert _counts(db) == before


# ---- send to my legal advisor (§5.1, D-LEG-30) ------------------------------------------------


@pytest.mark.parametrize("role", list(MembershipRole))
def test_send_to_advisor_by_role(client, db, w, llm, role):
    cid = _upload_contract(client, w)
    r = client.post(
        f"{C}/{cid}/send-to-advisor", headers=w["h"][role], json={"advisor_user_id": _advisor(w)}
    )
    assert r.status_code == (201 if role in WRITER_ROLES else 403), r.text


def test_send_to_advisor_links_both_ways_and_opens_the_review_to_them(client, db, w, llm):
    from app.services.notifications.registry import register as register_notifications

    register_notifications()
    fh, la = w["h"][MembershipRole.founder], w["h"][MembershipRole.legal_advisor]
    cid = _upload_contract(client, w)
    _drain(db)
    assert client.get(f"{C}/{cid}", headers=la).status_code == 404  # not sent yet

    r = client.post(
        f"{C}/{cid}/send-to-advisor",
        headers=fh,
        json={"advisor_user_id": _advisor(w), "note": "Is clause 3 normal?"},
    )
    assert r.status_code == 201, r.text
    data = r.json()["data"]
    req = data["advisor_request"]
    assert req["subject"] == "Review: partner-nda"
    assert req["note"] == "Is clause 3 normal?"
    assert req["contract_id"] == cid
    assert req["attachment"]["kind"] == "file" and req["attachment"]["id"] == str(w["file"].id)
    assert data["contract"]["advisor_request_id"] == req["id"]

    # The request detail reads the link back, for the founder and for the advisor.
    assert client.get(f"{REQUESTS}/{req['id']}", headers=fh).json()["data"]["contract_id"] == cid
    assert client.get(f"{REQUESTS}/{req['id']}", headers=la).json()["data"]["contract_id"] == cid
    # And the advisor can now read the contract's AI review (D-LEG-25).
    got = client.get(f"{C}/{cid}", headers=la)
    assert got.status_code == 200 and got.json()["data"]["latest_review"]["findings"]

    # Slice 2's notification reached the advisor.
    db.expire_all()
    note = (
        db.query(Notification)
        .filter_by(user_id=w["u"][MembershipRole.legal_advisor].id)
        .filter(Notification.type == "legal.advisor_request.created")
        .all()
    )
    assert len(note) == 1


def test_send_a_generated_draft_attaches_the_document(client, db, w, llm):
    data = _generate(client, w, title="Pilot NDA").json()["data"]
    r = client.post(
        f"{C}/{data['contract']['id']}/send-to-advisor",
        headers=w["h"][MembershipRole.founder],
        json={"advisor_user_id": _advisor(w)},
    )
    assert r.status_code == 201, r.text
    att = r.json()["data"]["advisor_request"]["attachment"]
    assert att == {"kind": "document", "id": data["document"]["id"], "title": "Pilot NDA"}


def test_send_to_advisor_keeps_every_slice2_rule(client, db, w, llm):
    fh = w["h"][MembershipRole.founder]
    cid = _upload_contract(client, w)
    before = _counts(db)

    # Not a legal advisor here (a mentor, then nobody at all): 422 on advisor_user_id.
    for who in (str(w["u"][MembershipRole.mentor].id), ZERO):
        r = client.post(f"{C}/{cid}/send-to-advisor", headers=fh, json={"advisor_user_id": who})
        assert r.status_code == 422, r.text
        assert r.json()["error"]["field_errors"][0]["field"] == "advisor_user_id"

    # A file that has not passed the scan: slice 2's 422 on file_id.
    w["file"].scan_status = ScanStatus.pending
    db.commit()
    r = client.post(f"{C}/{cid}/send-to-advisor", headers=fh, json={"advisor_user_id": _advisor(w)})
    assert r.status_code == 422, r.text
    assert r.json()["error"]["field_errors"][0]["field"] == "file_id"

    # Unknown keys and a note over 2,000 characters are refused by the body model.
    for body in ({"advisor_user_id": _advisor(w), "subject": "x"},
                 {"advisor_user_id": _advisor(w), "note": "x" * 2001}):  # fmt: skip
        assert client.post(f"{C}/{cid}/send-to-advisor", headers=fh, json=body).status_code == 422
    assert _counts(db) == before


def test_send_or_accept_an_archived_contract_is_409(client, db, w, llm):
    fh = w["h"][MembershipRole.founder]
    cid = _upload_contract(client, w)
    assert client.patch(f"{C}/{cid}", headers=fh, json={"status": "archived"}).status_code == 200
    r = client.post(f"{C}/{cid}/send-to-advisor", headers=fh, json={"advisor_user_id": _advisor(w)})
    assert r.status_code == 409 and r.json()["error"]["code"] == "CONTRACT_ARCHIVED"
    r = client.post(f"{C}/{cid}/accept", headers=fh, json={"acknowledge_high_risk": True})
    assert r.status_code == 409 and r.json()["error"]["code"] == "CONTRACT_ARCHIVED"
    db.expire_all()
    assert db.get(Contract, cid).status == "archived"


def test_another_workspace_gets_404_on_both_handoffs(client, db, w, llm):
    cid = _upload_contract(client, w)
    _u, _other, oh = _member(db)
    db.commit()
    r = client.post(f"{C}/{cid}/send-to-advisor", headers=oh, json={"advisor_user_id": _advisor(w)})
    assert r.status_code == 404, r.text
    r = client.post(f"{C}/{cid}/accept", headers=oh, json={"acknowledge_high_risk": True})
    assert r.status_code == 404, r.text
    fh = w["h"][MembershipRole.founder]
    assert client.post(f"{C}/{ZERO}/accept", headers=fh, json={}).status_code == 404


# ---- accept & continue to signature (§5.2, D-LEG-27) ------------------------------------------


@pytest.mark.parametrize("role", list(MembershipRole))
def test_accept_by_role(client, db, w, llm, role):
    cid = _upload_contract(client, w)
    r = client.post(f"{C}/{cid}/accept", headers=w["h"][role], json=BOTH)
    assert r.status_code == (200 if role in WRITER_ROLES else 403), r.text


def test_high_risk_needs_acknowledging_first(client, db, w, llm):
    fh = w["h"][MembershipRole.founder]
    cid = _upload_contract(client, w)
    _drain(db)
    for body in ({}, {"acknowledge_high_risk": False}):
        r = client.post(f"{C}/{cid}/accept", headers=fh, json=body)
        assert r.status_code == 422, r.text
        err = r.json()["error"]
        assert err["code"] == "HIGH_RISK_NOT_ACKNOWLEDGED" and err["high"] == 1
        assert "1 high risk finding." in err["message"]
    db.expire_all()
    c = db.get(Contract, cid)
    assert c.status == "open" and c.accepted_at is None

    r = client.post(f"{C}/{cid}/accept", headers=fh, json={"acknowledge_high_risk": True})
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["file_id"] == str(w["file"].id)  # an uploaded PDF is signed as it is
    assert data["file_scan_status"] == "clean"
    assert data["sign_path"] == f"/documents/signatures?file={w['file'].id}"
    assert data["contract"]["status"] == "accepted" and data["contract"]["accepted_at"]
    assert data["contract"]["accepted_by"] == str(w["u"][MembershipRole.founder].id)


def test_no_high_risk_needs_no_confirmation(client, db, w, monkeypatch):
    payload = canned_review()
    payload["findings"] = [f for f in payload["findings"] if f["severity"] != "high"]
    canned = CannedContractLLM(payload)
    monkeypatch.setattr(llm_budget, "get_llm_client", lambda: canned)
    monkeypatch.setattr(settings, "LLM_DAILY_TOKEN_BUDGET", 100_000)
    cid = _upload_contract(client, w)
    _drain(db)
    r = client.post(f"{C}/{cid}/accept", headers=w["h"][MembershipRole.founder], json={})
    assert r.status_code == 200, r.text


def test_accepting_a_generated_draft_exports_one_pdf(client, db, w, llm):
    fh = w["h"][MembershipRole.founder]
    data = _generate(client, w, title="Pilot NDA").json()["data"]
    cid, doc_id = data["contract"]["id"], data["document"]["id"]
    first = client.post(f"{C}/{cid}/accept", headers=fh, json=BOTH)
    assert first.status_code == 200, first.text
    fid = first.json()["data"]["file_id"]
    db.expire_all()
    f = db.get(DocumentFile, fid)
    assert f.content_type == "application/pdf" and str(f.source_document_id) == doc_id
    assert first.json()["data"]["sign_path"] == f"/documents/signatures?file={fid}"
    # Accepting again without an edit returns the same export, not a second file.
    again = client.post(f"{C}/{cid}/accept", headers=fh, json=BOTH)
    assert again.json()["data"]["file_id"] == fid
    assert db.query(DocumentFile).filter_by(source_document_id=doc_id).count() == 1


def test_a_docx_cannot_be_signed(client, db, w, llm):
    docx = store_file(
        db, w["s"], w["u"][MembershipRole.founder], contract_docx(),
        content_type=DOCX, name="contractor.docx",
    )  # fmt: skip
    db.commit()
    cid = _upload_contract(client, w, file=docx)
    r = client.post(
        f"{C}/{cid}/accept", headers=w["h"][MembershipRole.founder],
        json={"acknowledge_high_risk": True},
    )  # fmt: skip
    assert r.status_code == 422, r.text
    assert r.json()["error"]["code"] == "CONTRACT_NOT_SIGNABLE"
    assert r.json()["error"]["message"] == (
        "E-signature needs a PDF. Export it as PDF and upload that copy."
    )
    db.expire_all()
    assert db.get(Contract, cid).status == "open"


def test_signed_state_is_read_from_the_signature_request(client, db, w, llm):
    fh = w["h"][MembershipRole.founder]
    cid = _upload_contract(client, w)
    gen = _generate(client, w).json()["data"]
    gcid = gen["contract"]["id"]
    export_id = client.post(f"{C}/{gcid}/accept", headers=fh, json=BOTH).json()["data"]["file_id"]

    sig = SignatureRequest(startup_id=w["s"].id, file_id=w["file"].id, title="Partner NDA")
    gsig = SignatureRequest(startup_id=w["s"].id, file_id=export_id, title="NDA")
    db.add_all([sig, gsig])
    db.commit()
    got = client.get(f"{C}/{cid}", headers=fh).json()["data"]["signature"]
    assert got["status"] == "awaiting" and got["signed_at"] is None
    assert got["id"] == str(sig.id) and got["file_id"] == str(w["file"].id)
    # A generated contract's signature is on its exported PDF.
    assert client.get(f"{C}/{gcid}", headers=fh).json()["data"]["signature"]["id"] == str(gsig.id)

    sig.status = SignatureRequestStatus.complete
    sig.completed_at = datetime.now(UTC)
    db.commit()
    listed = {c["id"]: c for c in client.get(C, headers=fh).json()["data"]["contracts"]}
    assert listed[cid]["signature"]["status"] == "complete"
    assert listed[cid]["signature"]["signed_at"]
    assert listed[gcid]["signature"]["status"] == "awaiting"


def test_send_shares_slice2_create_limit(client, db, w, llm):
    """Same scope string as `POST /legal/advisor-requests`, so the two routes share one counter."""
    from app.api.v1.endpoints import legal_contracts

    assert legal_contracts.ADVISOR_REQUEST_SCOPE == "legal-advisor-request-create"
    assert legal_contracts.ADVISOR_REQUEST_LIMIT == "30/hour"
    assert contract_review.JOB_TYPE == "ai.legal.contract_review"


# ---- the gate reads the review of the CURRENT text (Opus review on #281) ----------------------


def _use(monkeypatch, payload):
    canned = CannedContractLLM(payload)
    monkeypatch.setattr(llm_budget, "get_llm_client", lambda: canned)
    return canned


def _clean_payload():
    payload = canned_review()
    payload["findings"] = [f for f in payload["findings"] if f["severity"] != "high"]
    return payload


def _set_text(db, doc_id, marker):
    """Edit the document's text in place (what the Documents editor does), keeping everything
    else. Returns the sections written, so a test can put the same text back later."""
    from sqlalchemy.orm.attributes import flag_modified

    db.expire_all()
    doc = db.get(Document, doc_id)
    sections = [dict(s) for s in doc.sections]
    sections[0]["body"] = f"{sections[0]['body']} {marker}"
    doc.sections = sections
    flag_modified(doc, "sections")
    db.commit()
    return sections


def _restore(db, doc_id, sections):
    from sqlalchemy.orm.attributes import flag_modified

    db.expire_all()
    doc = db.get(Document, doc_id)
    doc.sections = sections
    flag_modified(doc, "sections")
    db.commit()


def test_reverting_to_risky_text_still_needs_the_high_risk_confirm(client, db, w, monkeypatch):
    """v1 high risk, v2 clean and newer, back to v1: re-review dedupes to v1's OLD row, so the
    newest ready review is v2's. The gate must read v1's, because v1 is what gets exported."""
    monkeypatch.setattr(settings, "LLM_DAILY_TOKEN_BUDGET", 100_000)
    fh = w["h"][MembershipRole.founder]
    _use(monkeypatch, canned_review())
    data = _generate(client, w).json()["data"]
    cid, doc_id = data["contract"]["id"], data["document"]["id"]
    _drain(db)
    db.expire_all()
    v1 = [dict(s) for s in db.get(Document, doc_id).sections]

    _set_text(db, doc_id, "Edited to remove the indemnity.")
    _use(monkeypatch, _clean_payload())
    assert client.post(f"{C}/{cid}/reviews", headers=fh).status_code == 202
    _drain(db)
    latest = client.get(f"{C}/{cid}", headers=fh).json()["data"]["latest_review"]
    assert latest["status"] == "ready" and latest["counts"]["high"] == 0

    _restore(db, doc_id, v1)
    again = client.post(f"{C}/{cid}/reviews", headers=fh)
    assert again.status_code == 200 and again.json()["data"]["deduplicated"] is True
    r = client.post(f"{C}/{cid}/accept", headers=fh, json={})
    assert r.status_code == 422, r.text
    assert r.json()["error"]["code"] == "HIGH_RISK_NOT_ACKNOWLEDGED"
    assert r.json()["error"]["high"] == 1
    ok = client.post(f"{C}/{cid}/accept", headers=fh, json={"acknowledge_high_risk": True})
    assert ok.status_code == 200, ok.text


def test_edited_unreviewed_text_needs_its_own_confirm(client, db, w, monkeypatch):
    monkeypatch.setattr(settings, "LLM_DAILY_TOKEN_BUDGET", 100_000)
    fh = w["h"][MembershipRole.founder]
    _use(monkeypatch, _clean_payload())
    data = _generate(client, w).json()["data"]
    cid, doc_id = data["contract"]["id"], data["document"]["id"]
    _drain(db)
    _set_text(db, doc_id, "A clause added after the review.")

    for body in ({}, {"acknowledge_high_risk": True}):
        r = client.post(f"{C}/{cid}/accept", headers=fh, json=body)
        assert r.status_code == 422, r.text
        err = r.json()["error"]
        assert err["code"] == "CONTRACT_NOT_REVIEWED" and err["review_status"] is None
    db.expire_all()
    assert db.get(Contract, cid).status == "open"
    assert db.query(DocumentFile).filter_by(source_document_id=doc_id).count() == 0

    ok = client.post(f"{C}/{cid}/accept", headers=fh, json={"acknowledge_unreviewed": True})
    assert ok.status_code == 200, ok.text


def test_a_review_still_running_needs_the_unreviewed_confirm(client, db, w, llm):
    fh = w["h"][MembershipRole.founder]
    cid = _upload_contract(client, w)  # queued, not drained
    r = client.post(f"{C}/{cid}/accept", headers=fh, json={"acknowledge_high_risk": True})
    assert r.status_code == 422, r.text
    assert r.json()["error"]["review_status"] == "queued"


def test_a_clean_current_review_needs_no_confirm(client, db, w, monkeypatch):
    monkeypatch.setattr(settings, "LLM_DAILY_TOKEN_BUDGET", 100_000)
    fh = w["h"][MembershipRole.founder]
    _use(monkeypatch, _clean_payload())
    data = _generate(client, w).json()["data"]
    _drain(db)
    r = client.post(f"{C}/{data['contract']['id']}/accept", headers=fh, json={})
    assert r.status_code == 200, r.text
