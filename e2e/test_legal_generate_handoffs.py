"""Live Legal slice 3 journey, API L3-C: generate from a template and the two hand-offs.

`test_generate_and_handoffs_journey`: a founder onboards, brings in a team member, a legal advisor
and a mentor. Then:

  * generate a One-way NDA and a Mutual NDA from the Legal catalogue (201), poll the review, the
    worker runs it, the contract shows findings; every generate refusal the FE must handle;
  * over the AI allowance, generate still makes the draft and the review is `skipped_budget`;
  * "Send to my legal advisor": the slice 2 request is made and linked, the request detail reads
    `contract_id` back for the founder and the advisor, and the advisor can now read the review;
    every refusal (not an advisor, unscanned file, archived, mentor, another workspace);
  * "Accept & continue to signature": high risk unconfirmed (422), confirmed (200 with
    `sign_path`), current text not reviewed (422, then confirmed 200), a generated draft exported to PDF, the file polled, a DOCX refused (422);
  * the signed state: a real signature request on the accepted PDF, signed through the public
    `/sign/{token}` route, read back on the contract (`awaiting`, then `complete`).

THE MODEL IS CANNED (`tests/contract_helpers.CannedContractLLM`); its quotes are written for the
uploaded NDA, so on a generated draft the excerpt guard drops them (`excerpt_unverified`). States
no route produces are SET IN THE DATABASE from this process, marked `# DB:` and labelled in the
FE guide. Every body goes to `e2e/_captures/legal_handoffs/*.json`, the verbatim source of
`docs/fe-integration-guide-legal-generate-handoffs.md`. File names carry the HTTP status.
"""

import os
import uuid

import httpx
import pytest

if os.environ.get("E2E_REMOTE", "").strip().lower() in {"1", "true", "yes"}:
    pytest.skip(
        "needs an in-process worker drain and database access; not runnable remotely",
        allow_module_level=True,
    )

from e2e.test_legal_contracts import (  # noqa: E402
    _db_exec,
    _drain,
    _join,
    _ok,
    _upload,
    _workspace,
)
from tests.contract_helpers import (  # noqa: E402
    DOCX,
    CannedContractLLM,
    contract_docx,
    contract_pdf,
)

L = "/api/v1/legal"
C = f"{L}/contracts"
G = "legal_handoffs"
NDA_VALUES = {
    "receiving_party": "Example Partner Inc",
    "purpose": "Evaluate a paid pilot of the payments product",
    "governing_law": "Nigeria",
}


@pytest.fixture()
def canned_llm():
    from app.platform import llm_budget

    real = llm_budget.get_llm_client
    yield CannedContractLLM()
    llm_budget.get_llm_client = real


def test_generate_and_handoffs_journey(  # noqa: C901 - one journey, read top to bottom
    base_url, make_verified_user, capture, unique_email, mailbox, canned_llm
):
    with httpx.Client(base_url=base_url, timeout=60.0) as c:
        fh = _workspace(c, make_verified_user, "Placeholder Startup Ltd")
        th, _tm_id = _join(c, fh, "team_member", unique_email, mailbox)
        lh, la_id = _join(c, fh, "legal_advisor", unique_email, mailbox)
        mh, m_id = _join(c, fh, "mentor", unique_email, mailbox)

        # 1. Generate a One-way NDA (grandfathered, visible everywhere).
        r = c.post(
            f"{L}/templates/nda/generate",
            headers=fh,
            json={
                "values": NDA_VALUES,
                "title": "Pilot NDA",
                "counterparty": "Example Partner Inc",
            },
        )
        capture(G, "generate_201", r)
        gen = _ok(r, 201)["data"]
        gcid, gdoc = gen["contract"]["id"], gen["document"]["id"]
        assert gen["contract"]["source"] == "template"
        assert gen["review"]["status"] == "queued"

        r = c.get(f"{C}/{gcid}", headers=fh)
        capture(G, "generated_detail_queued_200", r)
        _drain(canned_llm)
        r = c.get(f"/api/v1/jobs/{gen['review']['job_id']}", headers=fh)
        capture(G, "generated_job_succeeded_200", r)
        r = c.get(f"{C}/{gcid}", headers=th)
        capture(G, "generated_detail_ready_200", r)
        assert _ok(r, 200)["data"]["latest_review"]["status"] == "ready"

        # 2. A new draft template (served here: LEGAL_DRAFT_TEMPLATES_VISIBLE=true, as staging).
        r = c.post(
            f"{L}/templates/mutual_nda/generate",
            headers=th,
            json={
                "values": {
                    "party_b": "Example Partner Inc",
                    "purpose": "A joint pilot",
                    "governing_law": "Nigeria",
                }
            },
        )
        capture(G, "generate_mutual_nda_201", r)
        assert _ok(r, 201)["data"]["contract"]["template_key"] == "mutual_nda"

        # 3. Generate refusals.
        r = c.post(f"{L}/templates/founder_agreement/generate", headers=fh, json={"values": {}})
        capture(G, "generate_founder_agreement_404", r)
        assert r.status_code == 404
        r = c.post(f"{L}/templates/no_such_template/generate", headers=fh, json={"values": {}})
        capture(G, "generate_unknown_key_404", r)
        assert r.status_code == 404
        r = c.post(f"{L}/templates/nda/generate", headers=fh, json={"values": {"nope": "x"}})
        capture(G, "generate_unknown_field_422", r)
        assert r.status_code == 422
        r = c.post(f"{L}/templates/nda/generate", headers=fh, json={"values": {}})
        capture(G, "generate_missing_required_422", r)
        assert len(_ok(r, 422)["error"]["field_errors"]) == 3
        r = c.post(f"{L}/templates/nda/generate", headers=fh, json={"values": {"purpose": 7}})
        capture(G, "generate_value_not_text_422", r)
        assert r.status_code == 422
        r = c.post(f"{L}/templates/nda/generate", headers=fh, json={"folder": "Legal"})
        capture(G, "generate_unknown_key_in_body_422", r)
        assert r.status_code == 422
        r = c.post(f"{L}/templates/nda/generate", headers=lh, json={"values": NDA_VALUES})
        capture(G, "generate_legal_advisor_403", r)
        assert r.status_code == 403
        r = c.post(f"{L}/templates/nda/generate", headers=mh, json={"values": NDA_VALUES})
        capture(G, "generate_mentor_403", r)
        assert r.status_code == 403

        # 4. Over the AI allowance: the draft is still created, the review is skipped.
        oh = _workspace(c, make_verified_user, "Other Placeholder Ltd")

        def _spend(db):
            from app.core.config import settings
            from app.platform.llm_budget import debit

            debit(db, uuid.UUID(oh["X-Workspace-Id"]), settings.LLM_DAILY_TOKEN_BUDGET + 1)

        _db_exec(_spend)  # DB: a day's allowance already used
        r = c.post(f"{L}/templates/nda/generate", headers=oh, json={"values": NDA_VALUES})
        capture(G, "generate_over_budget_201", r)
        assert _ok(r, 201)["data"]["review"]["status"] == "skipped_budget"
        skipped_cid = r.json()["data"]["contract"]["id"]
        r = c.post(f"{C}/{skipped_cid}/reviews", headers=oh)
        capture(G, "rerun_after_skipped_still_over_budget_429", r)
        assert r.status_code == 429

        # 4b. Its current text has no finished review: accept needs its own confirmation.
        r = c.post(f"{C}/{skipped_cid}/accept", headers=oh, json={"acknowledge_high_risk": True})
        capture(G, "accept_not_reviewed_422", r)
        assert _ok(r, 422)["error"]["code"] == "CONTRACT_NOT_REVIEWED"
        r = c.post(f"{C}/{skipped_cid}/accept", headers=oh, json={"acknowledge_unreviewed": True})
        capture(G, "accept_unreviewed_confirmed_200", r)
        assert _ok(r, 200)["data"]["contract"]["status"] == "accepted"

        # 5. An uploaded NDA with a high risk finding, reviewed.
        nda = _upload(c, fh, "partner-nda.pdf", contract_pdf())
        r = c.post(C, headers=fh, json={"file_id": nda, "counterparty": "Example Partner Inc"})
        cid = _ok(r, 201)["data"]["contract"]["id"]
        _drain(canned_llm)

        # 6. Send to my legal advisor.
        r = c.get(f"{C}/{cid}", headers=lh)
        capture(G, "advisor_detail_before_send_404", r)
        assert r.status_code == 404
        r = c.post(
            f"{C}/{cid}/send-to-advisor",
            headers=fh,
            json={"advisor_user_id": la_id, "note": "Is clause 3 normal for a pilot NDA?"},
        )
        capture(G, "send_to_advisor_201", r)
        sent = _ok(r, 201)["data"]
        req_id = sent["advisor_request"]["id"]
        assert sent["advisor_request"]["contract_id"] == cid
        assert sent["contract"]["advisor_request_id"] == req_id

        r = c.get(f"{L}/advisor-requests/{req_id}", headers=fh)
        capture(G, "request_detail_founder_200", r)
        assert _ok(r, 200)["data"]["contract_id"] == cid
        r = c.get(f"{L}/advisor-requests/{req_id}", headers=lh)
        capture(G, "request_detail_advisor_200", r)
        assert _ok(r, 200)["data"]["contract_id"] == cid
        r = c.get(f"{C}/{cid}", headers=lh)
        capture(G, "advisor_detail_after_send_200", r)
        assert _ok(r, 200)["data"]["latest_review"]["findings"]
        r = c.get("/api/v1/notifications", headers=lh)
        capture(G, "advisor_notifications_200", r)

        r = c.post(f"{C}/{gcid}/send-to-advisor", headers=th, json={"advisor_user_id": la_id})
        capture(G, "send_generated_draft_201", r)
        assert _ok(r, 201)["data"]["advisor_request"]["attachment"]["kind"] == "document"

        r = c.post(f"{C}/{cid}/send-to-advisor", headers=fh, json={"advisor_user_id": m_id})
        capture(G, "send_not_an_advisor_422", r)
        assert r.status_code == 422
        r = c.post(f"{C}/{cid}/send-to-advisor", headers=lh, json={"advisor_user_id": la_id})
        capture(G, "send_legal_advisor_403", r)
        assert r.status_code == 403
        r = c.post(f"{C}/{cid}/send-to-advisor", headers=mh, json={"advisor_user_id": la_id})
        capture(G, "send_mentor_403", r)
        assert r.status_code == 403
        r = c.post(f"{C}/{cid}/send-to-advisor", headers=oh, json={"advisor_user_id": la_id})
        capture(G, "send_other_workspace_404", r)
        assert r.status_code == 404

        unscanned = _upload(c, fh, "supplier-msa.pdf", contract_pdf())
        ucid = _ok(c.post(C, headers=fh, json={"file_id": unscanned}), 201)["data"]["contract"][
            "id"
        ]

        def _pending(db):
            from app.db.models.document import DocumentFile
            from app.db.models.enums import ScanStatus

            db.get(DocumentFile, uuid.UUID(unscanned)).scan_status = ScanStatus.pending

        _db_exec(_pending)  # DB: the scanner has not finished (the local scanner is a no-op)
        r = c.post(f"{C}/{ucid}/send-to-advisor", headers=fh, json={"advisor_user_id": la_id})
        capture(G, "send_file_not_clean_422", r)
        assert r.status_code == 422

        r = c.patch(f"{C}/{ucid}", headers=fh, json={"status": "archived"})
        assert r.status_code == 200
        r = c.post(f"{C}/{ucid}/send-to-advisor", headers=fh, json={"advisor_user_id": la_id})
        capture(G, "send_archived_409", r)
        assert r.status_code == 409
        r = c.post(f"{C}/{ucid}/accept", headers=fh, json={"acknowledge_high_risk": True})
        capture(G, "accept_archived_409", r)
        assert r.status_code == 409

        # 7. Accept & continue to signature: an uploaded PDF with one high risk finding.
        r = c.post(f"{C}/{cid}/accept", headers=fh, json={})
        capture(G, "accept_high_risk_not_acknowledged_422", r)
        assert _ok(r, 422)["error"]["code"] == "HIGH_RISK_NOT_ACKNOWLEDGED"
        r = c.post(f"{C}/{cid}/accept", headers=fh, json={"acknowledge_high_risk": True})
        capture(G, "accept_uploaded_pdf_200", r)
        accepted = _ok(r, 200)["data"]
        assert accepted["file_id"] == nda
        r = c.post(f"{C}/{cid}/accept", headers=lh, json={"acknowledge_high_risk": True})
        capture(G, "accept_legal_advisor_403", r)
        assert r.status_code == 403
        r = c.post(f"{C}/{cid}/accept", headers=oh, json={"acknowledge_high_risk": True})
        capture(G, "accept_other_workspace_404", r)
        assert r.status_code == 404

        # 8. A generated draft is exported to PDF; the FE waits for the scan, then opens sign_path.
        r = c.post(f"{C}/{gcid}/accept", headers=th, json={"acknowledge_high_risk": True})
        capture(G, "accept_generated_draft_200", r)
        exported = _ok(r, 200)["data"]
        export_id = exported["file_id"]
        assert export_id != nda
        r = c.get(f"/api/v1/documents/files/{export_id}", headers=fh)
        capture(G, "exported_file_200", r)
        assert _ok(r, 200)["data"]["source_document_id"] == gdoc
        r = c.post(f"{C}/{gcid}/accept", headers=fh, json={"acknowledge_high_risk": True})
        capture(G, "accept_generated_again_same_file_200", r)
        assert _ok(r, 200)["data"]["file_id"] == export_id

        # 9. A DOCX cannot be signed.
        docx = _upload(c, fh, "contractor.docx", contract_docx(), DOCX)
        dcid = _ok(c.post(C, headers=fh, json={"file_id": docx}), 201)["data"]["contract"]["id"]
        _drain(canned_llm)
        r = c.post(f"{C}/{dcid}/accept", headers=fh, json={"acknowledge_high_risk": True})
        capture(G, "accept_docx_not_signable_422", r)
        assert _ok(r, 422)["error"]["code"] == "CONTRACT_NOT_SIGNABLE"

        # 10. The signed state is read from Documents' own signature request.
        signer = unique_email("signer")
        r = c.post(
            f"/api/v1/documents/files/{export_id}/signature-requests",
            headers=fh,
            json={"signers": [{"email": signer, "name": "Example Signer"}], "title": "Pilot NDA"},
        )
        assert r.status_code == 201, r.text
        link = r.json()["data"]["signer_links"][0]
        r = c.get(f"{C}/{gcid}", headers=fh)
        capture(G, "detail_signature_awaiting_200", r)
        assert _ok(r, 200)["data"]["signature"]["status"] == "awaiting"
        token = link.rsplit("/sign/", 1)[1]
        r = c.post(f"/api/v1/sign/{token}", json={"typed_name": "Example Signer"})
        assert r.status_code == 200, r.text
        r = c.get(C, headers=fh)
        capture(G, "list_signature_complete_200", r)
        rows = {row["id"]: row for row in _ok(r, 200)["data"]["contracts"]}
        assert rows[gcid]["signature"]["status"] == "complete"
        assert rows[gcid]["signature"]["signed_at"]
