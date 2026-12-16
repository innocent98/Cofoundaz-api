"""Live Legal slice 3 journey, API L3-B: contracts and the AI contract review (PRD 13.3).

`test_contract_review_journey`: a founder onboards, brings in a team member, a legal advisor and a
mentor, uploads a one-sided NDA PDF through Documents' own file route and asks for a review. Then:

  * the review is queued (201), the same file again is deduplicated (200), the job is polled;
  * the worker runs it (drained HERE, through `runner.run_once`, as the worker process would) and
    the contract shows findings, counts, the extracted text and the disclaimer; one invented quote
    is dropped by the excerpt guard; the founder and team member get `legal.contract.flagged`;
  * a DOCX with a table and a rich document (from the Documents `nda` template) are reviewed too;
    the document is edited and re-reviewed (202), then deduplicated (200);
  * every refusal the FE must handle: no text, too long, unsupported type, unclean file, bad body,
    foreign file, over the AI budget, the per-workspace rate limit;
  * roles: the mentor is 403, the legal advisor sees nothing until a request naming them links the
    contract, then reads it and still cannot write; another workspace gets 404;
  * rename, archive, a dead job reconciled to `failed`, a re-run, and delete.

THE MODEL IS CANNED here (`tests/contract_helpers.CannedContractLLM`): findings and token counts
are the fake's. The live parts are the API, the queue, the runner, PDF/DOCX extraction, the
excerpt guard and the notification. A few states are SET DIRECTLY IN THE DATABASE from this
process because no L3-B route produces them; each is marked `# DB:` below and labelled in the
FE guide. `test_contract_review_real_model` repeats the core with the REAL model; it only runs
when `E2E_REAL_LLM=1` (never in CI) and writes to `legal_contracts_real/`.

Every response body goes to `e2e/_captures/legal_contracts/*.json`, the verbatim source of
`docs/fe-integration-guide-legal-contracts.md`. File names carry the HTTP status.
"""

import io
import os
import uuid

import httpx
import pytest

if os.environ.get("E2E_REMOTE", "").strip().lower() in {"1", "true", "yes"}:
    pytest.skip(
        "needs an in-process worker drain and database access; not runnable remotely",
        allow_module_level=True,
    )

from tests.contract_helpers import (  # noqa: E402
    DOCX,
    NDA_CLAUSES,
    CannedContractLLM,
    blank_pdf,
    contract_docx,
    contract_pdf,
)

L = "/api/v1/legal/contracts"
G = "legal_contracts"


def _onboard(c: httpx.Client, auth: dict, name: str) -> None:
    c.get("/api/v1/onboarding/state", headers=auth)
    c.patch("/api/v1/onboarding/state", headers=auth, json={"step": 1, "full_name": "Ada Obi"})
    c.patch("/api/v1/onboarding/state", headers=auth, json={"step": 2, "name": name})
    c.patch(
        "/api/v1/onboarding/state",
        headers=auth,
        json={"step": 3, "industry": "Fintech", "business_model": "b2b", "stage": "launch"},
    )
    c.patch("/api/v1/onboarding/state", headers=auth, json={"step": 4, "goals": ["Raise funding"]})
    c.post("/api/v1/onboarding/complete", headers=auth)


def _workspace(c: httpx.Client, make_verified_user, name: str) -> dict:
    u = make_verified_user(c)
    token = c.post("/api/v1/auth/login", json=u).json()["data"]["access_token"]
    auth = {"Authorization": f"Bearer {token}"}
    _onboard(c, auth, name)
    me = c.get("/api/v1/auth/me", headers=auth).json()["data"]
    return {**auth, "X-Workspace-Id": me["active_workspace_id"]}


def _join(c: httpx.Client, wh: dict, role: str, unique_email, mailbox) -> tuple[dict, str]:
    email = unique_email(role)
    r = c.post(
        "/api/v1/team/invitations", headers=wh, json={"invites": [{"email": email, "role": role}]}
    )
    assert r.status_code == 200, r.text
    token = mailbox.latest_token_for(email, subject_contains="invited")
    pw = "Member-" + email.split("@")[0][-8:] + "-9"
    c.post("/api/v1/auth/signup", json={"email": email, "password": pw, "accepted_terms": True})
    c.post(
        "/api/v1/auth/verify",
        json={"token": mailbox.latest_token_for(email, subject_contains="Verify")},
    )
    access = c.post("/api/v1/auth/login", json={"email": email, "password": pw}).json()["data"][
        "access_token"
    ]
    auth = {"Authorization": f"Bearer {access}"}
    acc = c.post("/api/v1/invitations/accept", headers=auth, json={"token": token})
    assert acc.status_code == 200, acc.text
    me = c.get("/api/v1/auth/me", headers=auth).json()["data"]
    return {**auth, "X-Workspace-Id": wh["X-Workspace-Id"]}, me["user"]["id"]


def _upload(c: httpx.Client, wh: dict, name: str, body: bytes, ctype="application/pdf") -> str:
    r = c.post(
        "/api/v1/documents/files",
        headers=wh,
        files={"file": (name, io.BytesIO(body), ctype)},
        data={"folder": "Legal"},
    )
    assert r.status_code == 201, r.text
    return r.json()["data"]["id"]


def _drain(llm) -> None:
    """Run the queued jobs here, as the worker would. `llm=None` keeps the configured client."""
    from app.db.session import SessionLocal
    from app.platform import llm_budget
    from app.services.notifications.registry import register as register_notifications
    from app.worker import runner
    from app.worker.handlers import legal as _h  # noqa: F401  (registers the handler)

    register_notifications()
    if llm is not None:
        llm_budget.get_llm_client = lambda: llm  # type: ignore[assignment]
    db = SessionLocal()
    try:
        for _ in range(100):
            if runner.run_once(db) == 0:
                break
    finally:
        db.close()


def _db_exec(fn) -> None:
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        fn(db)
        db.commit()
    finally:
        db.close()


@pytest.fixture()
def canned_llm():
    from app.platform import llm_budget

    real = llm_budget.get_llm_client
    yield CannedContractLLM()
    llm_budget.get_llm_client = real


def _ok(resp: httpx.Response, status: int) -> dict:
    assert resp.status_code == status, resp.text
    return resp.json()


def test_contract_review_journey(  # noqa: C901 - one journey, read top to bottom
    base_url, make_verified_user, capture, unique_email, mailbox, canned_llm
):
    with httpx.Client(base_url=base_url, timeout=60.0) as c:
        fh = _workspace(c, make_verified_user, "Placeholder Startup Ltd")
        th, _tm_id = _join(c, fh, "team_member", unique_email, mailbox)
        lh, la_id = _join(c, fh, "legal_advisor", unique_email, mailbox)
        mh, _m_id = _join(c, fh, "mentor", unique_email, mailbox)

        # 1. Empty history.
        r = c.get(L, headers=fh)
        capture(G, "list_empty_200", r)
        assert _ok(r, 200)["data"]["contracts"] == []

        # 2. Upload the NDA through Documents, then create the contract (queues the review).
        nda = _upload(c, fh, "partner-nda.pdf", contract_pdf())
        r = c.post(L, headers=fh, json={"file_id": nda, "counterparty": "Example Partner Inc"})
        capture(G, "create_201", r)
        created = _ok(r, 201)["data"]
        cid, rid = created["contract"]["id"], created["review"]["id"]
        job_id = created["review"]["job_id"]

        r = c.post(L, headers=th, json={"file_id": nda})
        capture(G, "create_deduplicated_200", r)
        assert _ok(r, 200)["data"]["deduplicated"] is True
        assert r.json()["data"]["review"]["id"] == rid

        r = c.get(f"/api/v1/jobs/{job_id}", headers=fh)
        capture(G, "job_queued_200", r)
        r = c.get(f"{L}/{cid}", headers=fh)
        capture(G, "detail_queued_200", r)
        assert _ok(r, 200)["data"]["latest_review"]["status"] == "queued"

        # 3. The worker runs the review.
        _drain(canned_llm)
        r = c.get(f"/api/v1/jobs/{job_id}", headers=fh)
        capture(G, "job_succeeded_200", r)
        assert _ok(r, 200)["data"]["status"] == "succeeded"
        r = c.get(f"{L}/{cid}", headers=th)
        capture(G, "detail_ready_200", r)
        review = _ok(r, 200)["data"]["latest_review"]
        assert review["status"] == "ready" and review["counts"]["high"] == 1
        assert any(f["excerpt_unverified"] for f in review["findings"])
        r = c.get(L, headers=fh)
        capture(G, "list_one_200", r)
        r = c.get(f"{L}/{cid}/reviews", headers=fh)
        capture(G, "reviews_history_200", r)

        # 4. The flagged notification: founder and team member, never the advisor or mentor.
        def flagged(h: dict) -> list[dict]:
            rows = c.get("/api/v1/notifications", headers=h).json()["data"]
            items = rows["notifications"]
            return [n for n in items if n["type"] == "legal.contract.flagged"]

        r = c.get("/api/v1/notifications", headers=fh)
        capture(G, "notifications_founder_200", r)
        assert len(flagged(fh)) == 1 and len(flagged(th)) == 1
        assert flagged(lh) == [] and flagged(mh) == []

        # 5. A DOCX with a fee table.
        docx = _upload(
            c,
            fh,
            "supplier-agreement.docx",
            contract_docx(table=[["Fee", "NGN 500,000 per month"], ["Payment", "Net 60"]]),
            ctype=DOCX,
        )
        r = c.post(L, headers=th, json={"file_id": docx, "title": "Supplier agreement"})
        capture(G, "create_docx_201", r)
        docx_cid = _ok(r, 201)["data"]["contract"]["id"]
        _drain(canned_llm)
        r = c.get(f"{L}/{docx_cid}", headers=fh)
        capture(G, "detail_docx_ready_200", r)
        assert (
            "Fee | NGN 500,000 per month" in _ok(r, 200)["data"]["latest_review"]["extracted_text"]
        )

        # 6. A rich document from the Documents NDA template, edited and re-reviewed.
        r = c.post(
            "/api/v1/documents/templates/nda/instantiate",
            headers=fh,
            json={
                "title": "Pilot NDA",
                "values": {
                    "disclosing_party": "Placeholder Startup Ltd",
                    "receiving_party": "Example Partner Inc",
                    "effective_date": "2026-12-16",
                    "purpose": "evaluating a payments pilot",
                    "term_years": "2",
                },
            },
        )
        doc = _ok(r, 201)["data"]["document"]
        r = c.post(L, headers=fh, json={"document_id": doc["id"]})
        capture(G, "create_document_201", r)
        doc_cid = _ok(r, 201)["data"]["contract"]["id"]
        _drain(canned_llm)
        r = c.get(f"{L}/{doc_cid}", headers=fh)
        capture(G, "detail_document_ready_200", r)

        r = c.post(f"{L}/{doc_cid}/reviews", headers=fh)
        capture(G, "rerun_same_text_200", r)
        assert _ok(r, 200)["data"]["deduplicated"] is True
        full = c.get(f"/api/v1/documents/{doc['id']}", headers=fh).json()["data"]
        sections = full["sections"] + [
            {"id": "extra", "heading": "Non-solicitation", "body": NDA_CLAUSES[5]}
        ]
        put = c.put(
            f"/api/v1/documents/{doc['id']}",
            headers=fh,
            json={"title": full["title"], "sections": sections, "version": full["version"]},
        )
        assert put.status_code == 200, put.text
        r = c.post(f"{L}/{doc_cid}/reviews", headers=fh)
        capture(G, "rerun_new_version_202", r)
        assert _ok(r, 202)["data"]["review"]["document_version"] == full["version"] + 1
        _drain(canned_llm)
        r = c.get(f"{L}/{doc_cid}/reviews", headers=fh)
        capture(G, "reviews_history_two_versions_200", r)

        # 7. Refusals.
        blank = _upload(c, fh, "scanned.pdf", blank_pdf())
        r = c.post(L, headers=fh, json={"file_id": blank})
        capture(G, "create_no_text_422", r)
        assert _ok(r, 422)["error"]["code"] == "CONTRACT_NO_TEXT"
        long_pdf = _upload(c, fh, "master.pdf", contract_pdf(["word " * 200] * 60))
        r = c.post(L, headers=fh, json={"file_id": long_pdf})
        capture(G, "create_too_long_422", r)
        assert _ok(r, 422)["error"]["code"] == "CONTRACT_TOO_LONG"
        csv = _upload(c, fh, "fees.csv", b"item,amount\nfee,500000\n", ctype="text/csv")
        r = c.post(L, headers=fh, json={"file_id": csv})
        capture(G, "create_unsupported_type_422", r)
        r = c.post(L, headers=fh, json={"file_id": nda, "document_id": doc["id"]})
        capture(G, "create_both_targets_422", r)
        assert r.status_code == 422
        r = c.post(L, headers=fh, json={"file_id": str(uuid.uuid4())})
        capture(G, "create_unknown_file_404", r)
        assert r.status_code == 404

        # DB: no local route leaves a file unscanned (the scanner is stubbed clean here).
        pending = _upload(c, fh, "pending.pdf", contract_pdf(NDA_CLAUSES[:4]))

        def _pending(db):
            from app.db.models.document import DocumentFile
            from app.db.models.enums import ScanStatus

            db.get(DocumentFile, uuid.UUID(pending)).scan_status = ScanStatus.pending

        _db_exec(_pending)
        r = c.post(L, headers=fh, json={"file_id": pending})
        capture(G, "create_file_not_clean_409", r)
        assert _ok(r, 409)["error"]["code"] == "FILE_NOT_CLEAN"

        # 8. Roles.
        r = c.get(L, headers=mh)
        capture(G, "mentor_list_403", r)
        assert r.status_code == 403
        r = c.get(L, headers=lh)
        capture(G, "advisor_list_unlinked_200", r)
        assert _ok(r, 200)["data"]["contracts"] == []
        r = c.get(f"{L}/{cid}", headers=lh)
        capture(G, "advisor_detail_unlinked_404", r)
        assert r.status_code == 404

        # A slice 2 request to the advisor, then (DB:) linked to the contract, which L3-C's
        # `send-to-advisor` will do in one call.
        req = c.post(
            "/api/v1/legal/advisor-requests",
            headers=fh,
            json={"file_id": nda, "advisor_user_id": la_id, "subject": "Review: partner-nda"},
        )
        req_id = _ok(req, 200)["data"]["id"]

        def _link(db):
            from app.db.models.legal import AdvisorRequest

            db.get(AdvisorRequest, uuid.UUID(req_id)).contract_id = uuid.UUID(cid)

        _db_exec(_link)
        r = c.get(L, headers=lh)
        capture(G, "advisor_list_linked_200", r)
        assert [x["id"] for x in _ok(r, 200)["data"]["contracts"]] == [cid]
        r = c.get(f"{L}/{cid}", headers=lh)
        capture(G, "advisor_detail_linked_200", r)
        assert "created_by" not in _ok(r, 200)["data"]
        r = c.patch(f"{L}/{cid}", headers=lh, json={"title": "x"})
        capture(G, "advisor_patch_403", r)
        assert r.status_code == 403

        # 9. Rename, archive.
        r = c.patch(f"{L}/{cid}", headers=th, json={"title": "Partner NDA (pilot)"})
        capture(G, "patch_rename_200", r)
        r = c.patch(f"{L}/{docx_cid}", headers=fh, json={"status": "archived"})
        capture(G, "patch_archive_200", r)
        assert _ok(r, 200)["data"]["status"] == "archived"
        r = c.get(f"{L}?include_archived=true", headers=fh)
        capture(G, "list_include_archived_200", r)
        r = c.patch(f"{L}/{cid}", headers=fh, json={"status": "accepted"})
        capture(G, "patch_bad_status_422", r)
        assert r.status_code == 422

        # 10. A review whose job vanished is reconciled to failed on read; a re-run reuses it.
        def _lose_job(db):
            from app.db.models.job import Job
            from app.db.models.legal import ContractReview

            review_row = (
                db.query(ContractReview)
                .filter_by(contract_id=uuid.UUID(docx_cid))
                .order_by(ContractReview.created_at.desc())
                .first()
            )
            # DB: as if the worker died mid-run (a queued review has no results yet)
            review_row.status = "queued"
            review_row.overview = review_row.findings = review_row.counts = None
            review_row.governing_law = review_row.reviewed_at = None
            db.delete(db.get(Job, review_row.job_id))

        _db_exec(_lose_job)
        r = c.get(f"{L}/{docx_cid}", headers=fh)
        capture(G, "detail_reconciled_failed_200", r)
        assert _ok(r, 200)["data"]["latest_review"]["error"] == "job_failed"
        r = c.post(f"{L}/{docx_cid}/reviews", headers=fh)
        capture(G, "rerun_after_failure_202", r)
        assert _ok(r, 202)["data"]["deduplicated"] is False
        _drain(canned_llm)

        # 11. Another workspace: 404 on our ids; over its AI budget: 429.
        oh = _workspace(c, make_verified_user, "Other Placeholder Co")
        r = c.get(f"{L}/{cid}", headers=oh)
        capture(G, "other_workspace_detail_404", r)
        assert r.status_code == 404
        other_file = _upload(c, oh, "other-nda.pdf", contract_pdf())

        def _spend(db):
            from app.core.config import settings
            from app.platform.llm_budget import debit

            debit(db, uuid.UUID(oh["X-Workspace-Id"]), settings.LLM_DAILY_TOKEN_BUDGET + 1)

        _db_exec(_spend)  # DB: a day's allowance already used
        r = c.post(L, headers=oh, json={"file_id": other_file})
        capture(G, "create_over_budget_429", r)
        assert _ok(r, 429)["error"]["code"] == "AI_BUDGET_EXHAUSTED"
        assert c.get(L, headers=oh).json()["data"]["contracts"] == []

        # 12. Delete keeps the Documents file.
        r = c.delete(f"{L}/{doc_cid}", headers=fh)
        capture(G, "delete_200", r)
        assert _ok(r, 200)["data"]["deleted"] is True
        r = c.get(f"{L}/{doc_cid}", headers=fh)
        capture(G, "detail_after_delete_404", r)
        assert c.get(f"/api/v1/documents/{doc['id']}", headers=fh).status_code == 200

        # 13. The per-workspace limit on review queuing (20/hour), shared by both routes.
        codes = [c.post(f"{L}/{cid}/reviews", headers=fh).status_code for _ in range(25)]
        assert 429 in codes, codes
        last = c.post(f"{L}/{cid}/reviews", headers=th)
        capture(G, "rerun_rate_limited_429", last)
        assert last.status_code == 429


@pytest.mark.skipif(
    os.environ.get("E2E_REAL_LLM", "") != "1",
    reason="spends real tokens; run by hand with E2E_REAL_LLM=1 and a configured model",
)
def test_contract_review_real_model(base_url, make_verified_user, capture):
    """The same review path with the REAL model: a one-sided NDA PDF, a DOCX and a Documents
    template draft. Captures go to `legal_contracts_real/`; tokens come from each job's result."""
    real = "legal_contracts_real"
    with httpx.Client(base_url=base_url, timeout=60.0) as c:
        fh = _workspace(c, make_verified_user, "Placeholder Startup Ltd")
        nda = _upload(c, fh, "partner-nda.pdf", contract_pdf())
        docx = _upload(
            c,
            fh,
            "supplier-agreement.docx",
            contract_docx(table=[["Fee", "NGN 500,000 per month"], ["Payment", "Net 60"]]),
            ctype=DOCX,
        )
        doc = c.post(
            "/api/v1/documents/templates/nda/instantiate",
            headers=fh,
            json={
                "title": "Pilot NDA",
                "values": {
                    "disclosing_party": "Placeholder Startup Ltd",
                    "receiving_party": "Example Partner Inc",
                    "effective_date": "2026-12-16",
                    "purpose": "evaluating a payments pilot",
                    "term_years": "2",
                },
            },
        ).json()["data"]["document"]
        ids = {}
        for name, body in (
            ("pdf", {"file_id": nda}),
            ("docx", {"file_id": docx}),
            ("document", {"document_id": doc["id"]}),
        ):
            ids[name] = _ok(c.post(L, headers=fh, json=body), 201)["data"]
        _drain(None)
        for name, created in ids.items():
            job = c.get(f"/api/v1/jobs/{created['review']['job_id']}", headers=fh)
            capture(real, f"job_{name}_200", job)
            r = c.get(f"{L}/{created['contract']['id']}", headers=fh)
            capture(real, f"detail_{name}_200", r)
            assert _ok(r, 200)["data"]["latest_review"]["status"] == "ready", r.text
