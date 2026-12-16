"""Legal slice 3, API L3-B: contracts and the AI contract review job (design §4, §6, §8, §10).

The job is always run through `runner.run_once` (the #269 lesson: a test that calls the service
directly cannot see a commit inside the runner's SAVEPOINT)."""

from datetime import UTC, datetime

import pytest

from app.core.config import settings
from app.db.models.document import Document, DocumentFile
from app.db.models.enums import AdvisorRequestStatus, MembershipRole
from app.db.models.job import Job
from app.db.models.legal import AdvisorRequest, Contract, ContractReview
from app.db.models.notification import Notification
from app.platform import llm_budget
from app.services.legal import contract_review
from app.services.notifications.registry import register as register_notifications
from tests.api.test_legal import BASE, FORBIDDEN_ROLES, WRITER_ROLES, _member
from tests.contract_helpers import (
    DOCX,
    HIGH_EXCERPT,
    NDA_CLAUSES,
    CannedContractLLM,
    blank_pdf,
    contract_docx,
    contract_pdf,
    store_file,
)

C = f"{BASE}/contracts"
ZERO = "00000000-0000-0000-0000-000000000000"


@pytest.fixture(autouse=True)
def billed(db, monkeypatch):
    """The job bills on its own session (`independent_debit`). In tests that session cannot see
    the uncommitted test data, so record what would be billed instead."""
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


def _drain(db):
    from app.worker import runner
    from app.worker.handlers import legal as handlers

    register_notifications()
    # Other tests clear the registry; the import only registers once per process.
    runner.register_handler(contract_review.JOB_TYPE, handlers.handle_contract_review)
    for _ in range(20):
        if runner.run_once(db) == 0:
            break
    db.expire_all()


def _create(client, w, role=MembershipRole.founder, **body):
    body.setdefault("file_id", str(w["file"].id))
    return client.post(C, headers=w["h"][role], json=body)


def _contract_id(client, w):
    r = _create(client, w)
    assert r.status_code == 201, r.text
    return r.json()["data"]["contract"]["id"]


def _link_request(db, w, contract_id, *, advisor=None, status=AdvisorRequestStatus.requested):
    advisor = advisor or w["u"][MembershipRole.legal_advisor]
    row = AdvisorRequest(
        startup_id=w["s"].id,
        file_id=w["file"].id,
        advisor_user_id=advisor.id,
        subject="Review: Partner NDA",
        status=status,
        contract_id=contract_id,
        cancelled_at=datetime.now(UTC) if status == AdvisorRequestStatus.cancelled else None,
    )
    db.add(row)
    db.commit()
    return row


# ---- roles ------------------------------------------------------------------------------------


@pytest.mark.parametrize("role", list(MembershipRole))
def test_create_by_role(client, w, llm, role):
    r = _create(client, w, role)
    if role in WRITER_ROLES:
        assert r.status_code == 201, r.text
    else:
        assert r.status_code == 403, r.text


@pytest.mark.parametrize("role", list(MembershipRole))
def test_every_route_by_role(client, db, w, llm, role):
    cid = _contract_id(client, w)
    h = w["h"][role]
    reads = [
        client.get(C, headers=h),
        client.get(f"{C}/{cid}", headers=h),
        client.get(f"{C}/{cid}/reviews", headers=h),
    ]
    writes = [
        client.patch(f"{C}/{cid}", headers=h, json={"title": "Renamed"}),
        client.post(f"{C}/{cid}/reviews", headers=h),
        client.delete(f"{C}/{cid}", headers=h),
    ]
    if role in WRITER_ROLES:
        assert [r.status_code for r in reads] == [200, 200, 200]
        assert [r.status_code for r in writes] == [200, 200, 200], [r.text for r in writes]
    elif role == MembershipRole.legal_advisor:
        # Not linked to a request naming them: the list is empty and the contract is a 404.
        assert reads[0].status_code == 200 and reads[0].json()["data"]["contracts"] == []
        assert [r.status_code for r in reads[1:]] == [404, 404]
        assert [r.status_code for r in writes] == [403, 403, 403]
    else:
        assert role in FORBIDDEN_ROLES
        assert [r.status_code for r in reads + writes] == [403] * 6


def test_another_workspace_gets_404_never_403(client, db, w, llm):
    cid = _contract_id(client, w)
    _u, _other, oh = _member(db)
    db.commit()
    assert client.get(f"{C}/{cid}", headers=oh).status_code == 404
    assert client.patch(f"{C}/{cid}", headers=oh, json={"title": "x"}).status_code == 404
    assert client.delete(f"{C}/{cid}", headers=oh).status_code == 404
    assert client.post(f"{C}/{cid}/reviews", headers=oh).status_code == 404
    assert client.get(C, headers=oh).json()["data"]["contracts"] == []
    # And their own file id is a 404 in our workspace.
    assert _create(client, w, file_id=ZERO).status_code == 404


# ---- legal advisor scoping (D-LEG-25) ---------------------------------------------------------


def test_advisor_sees_only_contracts_on_a_live_request_naming_them(client, db, w, llm):
    la = w["h"][MembershipRole.legal_advisor]
    cid = _contract_id(client, w)
    other_doc = store_file(db, w["s"], w["u"][MembershipRole.founder], contract_docx(),
                           content_type=DOCX, name="other.docx")  # fmt: skip
    db.commit()
    other = _create(client, w, file_id=str(other_doc.id)).json()["data"]["contract"]["id"]
    _drain(db)
    req = _link_request(db, w, cid)

    listed = client.get(C, headers=la).json()["data"]["contracts"]
    assert [c["id"] for c in listed] == [cid]
    assert "created_by" not in listed[0] and "accepted_by" not in listed[0]
    detail = client.get(f"{C}/{cid}", headers=la)
    assert detail.status_code == 200
    body = detail.json()["data"]
    assert body["latest_review"]["status"] == "ready" and body["latest_review"]["findings"]
    assert "created_by" not in body
    assert client.get(f"{C}/{cid}/reviews", headers=la).status_code == 200
    assert client.get(f"{C}/{other}", headers=la).status_code == 404

    # A second advisor in the same workspace, not named on the request: nothing.
    _u2, _s, la2 = _member(db, role=MembershipRole.legal_advisor, startup=w["s"])
    db.commit()
    assert client.get(C, headers=la2).json()["data"]["contracts"] == []
    assert client.get(f"{C}/{cid}", headers=la2).status_code == 404

    # Cancelling the request ends the advisor's access.
    req.status = AdvisorRequestStatus.cancelled
    req.cancelled_at = datetime.now(UTC)
    db.commit()
    assert client.get(C, headers=la).json()["data"]["contracts"] == []
    assert client.get(f"{C}/{cid}", headers=la).status_code == 404


def test_cancel_stamp_alone_still_hides_the_contract(client, db, w, llm):
    cid = _contract_id(client, w)
    req = _link_request(db, w, cid)
    req.cancelled_at = datetime.now(UTC)  # status left as `requested`: defence in depth
    db.commit()
    la = w["h"][MembershipRole.legal_advisor]
    assert client.get(f"{C}/{cid}", headers=la).status_code == 404


# ---- create -----------------------------------------------------------------------------------


def test_create_queues_a_review_and_the_same_file_is_deduplicated(client, db, w, llm):
    r = _create(client, w, counterparty="  Example Partner Inc  ")
    assert r.status_code == 201, r.text
    d = r.json()["data"]
    assert d["deduplicated"] is False
    c, review = d["contract"], d["review"]
    assert c["title"] == "partner-nda" and c["source"] == "upload" and c["status"] == "open"
    assert c["counterparty"] == "Example Partner Inc"
    assert c["target"] == {"kind": "file", "id": str(w["file"].id), "name": "partner-nda.pdf"}
    assert review["status"] == "queued" and review["job_id"] and review["char_count"] > 200
    assert db.get(Job, review["job_id"]).type == "ai.legal.contract_review"

    again = _create(client, w)
    assert again.status_code == 200
    assert again.json()["data"]["deduplicated"] is True
    assert again.json()["data"]["contract"]["id"] == c["id"]
    assert again.json()["data"]["review"]["id"] == review["id"]
    assert db.query(Contract).count() == 1 and db.query(ContractReview).count() == 1


def test_create_from_a_rich_document_and_a_docx(client, db, w, llm):
    doc = Document(
        startup_id=w["s"].id,
        title="Pilot NDA",
        sections=[{"id": "a", "heading": "Terms", "body": "\n".join(NDA_CLAUSES)}],
    )
    db.add(doc)
    docx = store_file(db, w["s"], w["u"][MembershipRole.founder], contract_docx(),
                      content_type=DOCX, name="supplier.docx")  # fmt: skip
    db.commit()
    r = _create(client, w, file_id=None, document_id=str(doc.id), title="Pilot NDA v1")
    assert r.status_code == 201, r.text
    d = r.json()["data"]
    assert d["contract"]["source"] == "library" and d["contract"]["title"] == "Pilot NDA v1"
    assert d["contract"]["target"]["kind"] == "document"
    assert d["review"]["document_version"] == 1
    r2 = _create(client, w, file_id=str(docx.id), source="library")
    assert r2.status_code == 201 and r2.json()["data"]["contract"]["source"] == "library"


def test_create_refusals_write_nothing(client, db, w, llm, monkeypatch):
    founder = w["u"][MembershipRole.founder]
    cases = {
        "scan": (store_file(db, w["s"], founder, contract_pdf(), name="a.pdf", clean=False),
                 409, "FILE_NOT_CLEAN"),
        "type": (store_file(db, w["s"], founder, b"a,b\n", content_type="text/csv",
                            name="a.csv"), 422, "CONTRACT_UNSUPPORTED_TYPE"),
        "blank": (store_file(db, w["s"], founder, blank_pdf(), name="scan.pdf"),
                  422, "CONTRACT_NO_TEXT"),
        "long": (store_file(db, w["s"], founder, contract_pdf(["word " * 200] * 60),
                            name="long.pdf"), 422, "CONTRACT_TOO_LONG"),
        "bad": (store_file(db, w["s"], founder, b"%PDF-1.4 broken", name="bad.pdf"),
                422, "CONTRACT_UNREADABLE"),
    }  # fmt: skip
    trashed = store_file(db, w["s"], founder, contract_pdf(), name="t.pdf")
    trashed.trashed_at = datetime.now(UTC)
    db.commit()
    for name, (f, code, err) in cases.items():
        r = _create(client, w, file_id=str(f.id))
        assert r.status_code == code, (name, r.text)
        assert r.json()["error"]["code"] == err, name
    assert _create(client, w, file_id=str(trashed.id)).status_code == 404
    # Body validation: both targets, neither, an unknown key, a bad source.
    fid = str(w["file"].id)
    assert _create(client, w, document_id=fid).status_code == 422
    assert client.post(C, headers=w["h"][MembershipRole.founder], json={}).status_code == 422
    assert _create(client, w, x=1).status_code == 422
    assert _create(client, w, source="template").status_code == 422
    assert db.query(Contract).count() == 0

    # Over the daily budget: 429 before anything is written.
    monkeypatch.setattr(llm_budget, "over_budget", lambda _db, _sid: True)
    r = _create(client, w)
    assert r.status_code == 429 and r.json()["error"]["code"] == "AI_BUDGET_EXHAUSTED"
    assert db.query(Contract).count() == 0 and db.query(Job).count() == 0


# ---- the job, through the runner --------------------------------------------------------------


def test_job_runs_through_the_runner_and_flags_writers_only(client, db, w, llm):
    cid = _contract_id(client, w)
    _drain(db)
    assert len(llm.calls) == 1
    system, user = llm.calls[0][0].content, llm.calls[0][1].content
    assert "Acme" in system and "<contract>" in user and "indemnify the Partner" in user

    d = client.get(f"{C}/{cid}", headers=w["h"][MembershipRole.team_member]).json()["data"]
    rv = d["latest_review"]
    assert rv["status"] == "ready" and rv["error"] is None
    assert rv["counts"] == {"n": 4, "high": 1, "caution": 2, "fyi": 1}
    assert rv["findings"][0]["excerpt"] == HIGH_EXCERPT
    invented = [f for f in rv["findings"] if f["excerpt_unverified"]]
    assert len(invented) == 1 and invented[0]["excerpt"] is None
    assert "safe to sign" not in rv["overview"] and "—" not in rv["overview"]
    assert rv["governing_law"] == "England and Wales"
    assert rv["disclaimer"].startswith("This is AI-assisted guidance, not legal advice.")
    assert "indemnify the Partner" in rv["extracted_text"]
    # The model filled what the founder left empty.
    assert d["contract_type"] == "nda" and d["counterparty"] == "Example Partner Inc"
    job = db.get(Job, rv["job_id"])
    assert job.status.value == "succeeded" and job.result["tokens"] == 3900

    def got(role):
        return (
            db.query(Notification)
            .filter_by(user_id=w["u"][role].id, type="legal.contract.flagged")
            .all()
        )

    founder_rows = got(MembershipRole.founder)
    assert len(founder_rows) == 1
    n = founder_rows[0]
    assert n.title == "Contract review flagged 4 issues in partner-nda"
    assert n.body == "See findings"
    assert n.data["href"] == f"/legal/review/{cid}" and n.data["high"] == 1
    assert len(got(MembershipRole.team_member)) == 1
    for role in (MembershipRole.legal_advisor, MembershipRole.mentor):
        assert got(role) == []


def test_one_issue_is_singular_and_fyi_only_flags_nothing(client, db, w, monkeypatch):
    monkeypatch.setattr(settings, "LLM_DAILY_TOKEN_BUDGET", 100_000)
    one = CannedContractLLM(
        {
            "contract_type": "nda",
            "counterparty": None,
            "governing_law": None,
            "overview": "o",
            "findings": [
                {
                    "severity": "caution",
                    "category": "term",
                    "title": "t",
                    "clause_ref": None,
                    "excerpt": None,
                    "explanation": "e",
                    "suggested_action": "s",
                }
            ],
        }
    )
    monkeypatch.setattr(llm_budget, "get_llm_client", lambda: one)
    _contract_id(client, w)
    _drain(db)
    titles = [n.title for n in db.query(Notification).filter_by(type="legal.contract.flagged")]
    assert titles and set(titles) == {"Contract review flagged 1 issue in partner-nda"}

    zero = CannedContractLLM({"contract_type": "nda", "counterparty": None,
                              "governing_law": None, "overview": "o", "findings": []})  # fmt: skip
    monkeypatch.setattr(llm_budget, "get_llm_client", lambda: zero)
    other = store_file(db, w["s"], w["u"][MembershipRole.founder], contract_docx(),
                       content_type=DOCX, name="clean.docx")  # fmt: skip
    db.commit()
    cid = _create(client, w, file_id=str(other.id)).json()["data"]["contract"]["id"]
    _drain(db)
    d = client.get(f"{C}/{cid}", headers=w["h"][MembershipRole.founder]).json()["data"]
    assert d["latest_review"]["status"] == "ready"
    assert d["latest_review"]["counts"] == {"n": 0, "high": 0, "caution": 0, "fyi": 0}
    assert db.query(Notification).filter_by(type="legal.contract.flagged").count() == len(titles)


def test_provider_errors_retry_then_fail_and_rerun_reuses_the_row(client, db, w, monkeypatch):
    monkeypatch.setattr(settings, "LLM_DAILY_TOKEN_BUDGET", 100_000)
    boom = CannedContractLLM(boom=RuntimeError("provider down"))
    monkeypatch.setattr(llm_budget, "get_llm_client", lambda: boom)
    cid = _contract_id(client, w)
    from app.worker import runner

    for _ in range(settings.WORKER_MAX_ATTEMPTS + 2):
        _drain(db)
        # The runner backs off between attempts; make the job due again.
        for j in db.query(Job).filter_by(type=contract_review.JOB_TYPE):
            j.run_after = datetime.now(UTC)
        db.commit()
    assert runner.run_once(db) == 0
    db.expire_all()
    rv = client.get(f"{C}/{cid}", headers=w["h"][MembershipRole.founder]).json()["data"]
    assert rv["latest_review"]["status"] == "failed"
    assert rv["latest_review"]["error"] == "generation_failed"
    assert len(boom.calls) == settings.WORKER_MAX_ATTEMPTS
    failed_id = rv["latest_review"]["id"]

    good = CannedContractLLM()
    monkeypatch.setattr(llm_budget, "get_llm_client", lambda: good)
    rerun = client.post(f"{C}/{cid}/reviews", headers=w["h"][MembershipRole.team_member])
    assert rerun.status_code == 202, rerun.text
    assert rerun.json()["data"]["review"]["id"] == failed_id  # same text, same row
    assert rerun.json()["data"]["deduplicated"] is False
    _drain(db)
    hist = client.get(f"{C}/{cid}/reviews", headers=w["h"][MembershipRole.founder])
    assert [r["status"] for r in hist.json()["data"]["reviews"]] == ["ready"]


def test_over_budget_mid_flight_fails_the_review(client, db, w, llm, monkeypatch):
    cid = _contract_id(client, w)
    monkeypatch.setattr(llm_budget, "over_budget", lambda _db, _sid: True)
    _drain(db)
    rv = client.get(f"{C}/{cid}", headers=w["h"][MembershipRole.founder]).json()["data"]
    assert rv["latest_review"]["status"] == "failed"
    assert rv["latest_review"]["error"] == "over_budget"
    assert llm.calls == []


def _chars(w):
    return len(contract_review.extract_pdf(contract_pdf()))


def test_preflight_needs_room_for_the_whole_review_not_just_some(client, db, w, llm, monkeypatch):
    need = contract_review.tokens_needed(_chars(w))
    assert need > contract_review.LLM_MAX_TOKENS
    # One token short of a worst-case review: refused up front, nothing written.
    monkeypatch.setattr(settings, "LLM_DAILY_TOKEN_BUDGET", need - 1)
    r = _create(client, w)
    assert r.status_code == 429 and r.json()["error"]["code"] == "AI_BUDGET_EXHAUSTED"
    assert db.query(Contract).count() == 0 and db.query(Job).count() == 0
    # Exactly enough: accepted.
    monkeypatch.setattr(settings, "LLM_DAILY_TOKEN_BUDGET", need)
    cid = _contract_id(client, w)
    # Spent down before the job runs: the job checks again and fails without a call.
    llm_budget.debit(db, w["s"].id, 1)
    db.commit()
    _drain(db)
    rv = client.get(f"{C}/{cid}", headers=w["h"][MembershipRole.founder]).json()["data"]
    assert rv["latest_review"]["status"] == "failed"
    assert rv["latest_review"]["error"] == "over_budget"
    assert llm.calls == []


def test_reply_cut_off_at_the_limit_fails_once_without_retrying(client, db, w, monkeypatch, billed):
    from app.platform.llm import TruncatedCompletionError

    monkeypatch.setattr(settings, "LLM_DAILY_TOKEN_BUDGET", 100_000)
    cut = CannedContractLLM(boom=TruncatedCompletionError("cut off"))
    monkeypatch.setattr(llm_budget, "get_llm_client", lambda: cut)
    cid = _contract_id(client, w)
    for _ in range(3):
        _drain(db)
        for j in db.query(Job).filter_by(type=contract_review.JOB_TYPE):
            j.run_after = datetime.now(UTC)
        db.commit()
    rv = client.get(f"{C}/{cid}", headers=w["h"][MembershipRole.founder]).json()["data"]
    assert rv["latest_review"]["status"] == "failed"
    assert rv["latest_review"]["error"] == "output_truncated"
    assert len(cut.calls) == 1  # one paid call, never a retry loop
    assert billed == [3900]
    job = db.get(Job, rv["latest_review"]["job_id"])
    assert job.status.value == "succeeded" and job.result["reason"] == "output_truncated"
    assert contract_review.LLM_MAX_TOKENS >= 8000


def test_success_charge_survives_a_rollback_after_the_call(client, db, w, llm, monkeypatch, billed):
    cid = _contract_id(client, w)

    def broken(*_a, **_k):
        raise RuntimeError("flush failed after the call")

    monkeypatch.setattr(contract_review, "clean_result", broken)
    _drain(db)
    assert len(llm.calls) == 1
    assert billed == [3900]  # billed on its own session, not inside the rolled-back SAVEPOINT
    assert llm_budget.headroom(db, w["s"].id) == settings.LLM_DAILY_TOKEN_BUDGET  # db untouched
    rv = client.get(f"{C}/{cid}", headers=w["h"][MembershipRole.founder]).json()["data"]
    assert rv["latest_review"]["status"] == "queued"  # the runner retries the job later


def test_flagged_is_never_emailed_even_with_legal_email_on(client, db, w, llm):
    from app.services.notifications.preferences import email_route, set_preferences

    for role in (MembershipRole.founder, MembershipRole.team_member):
        set_preferences(db, user_id=w["u"][role].id, startup_id=w["s"].id,
                        master_email=True, categories={"legal": True})  # fmt: skip
    db.commit()
    founder = w["u"][MembershipRole.founder]
    assert email_route(db, user_id=founder.id, startup_id=w["s"].id,
                       event="legal.contract.flagged") == "skip"  # fmt: skip
    # The same switch does email a Legal type that is not in-app only.
    assert email_route(db, user_id=founder.id, startup_id=w["s"].id,
                       event="legal.compliance.due_soon") != "skip"  # fmt: skip
    _contract_id(client, w)
    _drain(db)
    assert db.query(Notification).filter_by(type="legal.contract.flagged").count() == 2
    assert db.query(Job).filter(Job.type == "email.notification").count() == 0


def test_rerun_deduplicates_same_text_and_reviews_a_new_version(client, db, w, llm):
    doc = Document(
        startup_id=w["s"].id,
        title="Pilot NDA",
        sections=[{"id": "a", "heading": "Terms", "body": "\n".join(NDA_CLAUSES)}],
    )
    db.add(doc)
    db.commit()
    created = _create(client, w, file_id=None, document_id=str(doc.id)).json()["data"]
    cid = created["contract"]["id"]
    _drain(db)
    fh = w["h"][MembershipRole.founder]
    same = client.post(f"{C}/{cid}/reviews", headers=fh)
    assert same.status_code == 200 and same.json()["data"]["deduplicated"] is True
    assert same.json()["data"]["review"]["id"] == created["review"]["id"]

    doc.sections = [{"id": "a", "heading": "Terms", "body": "\n".join(NDA_CLAUSES[:4])}]
    doc.version = 2
    db.commit()
    new = client.post(f"{C}/{cid}/reviews", headers=fh)
    assert new.status_code == 202, new.text
    assert new.json()["data"]["review"]["document_version"] == 2
    _drain(db)
    hist = client.get(f"{C}/{cid}/reviews", headers=fh).json()["data"]["reviews"]
    assert [r["document_version"] for r in hist] == [2, 1]
    latest = client.get(f"{C}/{cid}", headers=fh).json()["data"]["latest_review"]
    assert latest["document_version"] == 2 and len(llm.calls) == 2


def test_dead_job_is_reconciled_to_failed_on_read(client, db, w, llm):
    created = _create(client, w).json()["data"]
    job = db.get(Job, created["review"]["job_id"])
    db.delete(job)  # the worker lost it
    db.commit()
    fh = w["h"][MembershipRole.founder]
    listed = client.get(C, headers=fh).json()["data"]["contracts"][0]
    assert listed["latest_review"]["status"] == "failed"
    assert listed["latest_review"]["error"] == "job_failed"
    # A failed review never blocks a re-run of the same text.
    assert client.post(f"{C}/{listed['id']}/reviews", headers=fh).status_code == 202


def test_job_for_a_deleted_contract_is_a_no_op(client, db, w, llm):
    created = _create(client, w).json()["data"]
    fh = w["h"][MembershipRole.founder]
    assert client.delete(f"{C}/{created['contract']['id']}", headers=fh).status_code == 200
    _drain(db)
    job = db.get(Job, created["review"]["job_id"])
    assert job.result == {"status": "gone"} and llm.calls == []


# ---- patch, delete, trash ---------------------------------------------------------------------


def test_patch_rename_counterparty_archive_and_back(client, db, w, llm):
    cid = _contract_id(client, w)
    fh = w["h"][MembershipRole.founder]
    r = client.patch(f"{C}/{cid}", headers=fh, json={"title": " Partner NDA ", "counterparty": "X"})
    assert r.status_code == 200 and r.json()["data"]["title"] == "Partner NDA"
    r = client.patch(f"{C}/{cid}", headers=fh, json={"counterparty": ""})
    assert r.json()["data"]["counterparty"] is None
    assert client.patch(f"{C}/{cid}", headers=fh, json={"title": ""}).status_code == 422
    assert client.patch(f"{C}/{cid}", headers=fh, json={"status": "accepted"}).status_code == 422
    assert client.patch(f"{C}/{cid}", headers=fh, json={"nope": 1}).status_code == 422
    archived = client.patch(f"{C}/{cid}", headers=fh, json={"status": "archived"})
    assert archived.json()["data"]["status"] == "archived"
    assert client.get(C, headers=fh).json()["data"]["contracts"] == []
    listed = client.get(f"{C}?include_archived=true", headers=fh).json()["data"]["contracts"]
    assert [c["id"] for c in listed] == [cid]
    back = client.patch(f"{C}/{cid}", headers=fh, json={"status": "open"})
    assert back.json()["data"]["status"] == "open"


def test_delete_keeps_the_file_and_unlinks_the_request(client, db, w, llm):
    cid = _contract_id(client, w)
    req = _link_request(db, w, cid)
    fh = w["h"][MembershipRole.founder]
    r = client.delete(f"{C}/{cid}", headers=fh)
    assert r.status_code == 200 and r.json()["data"] == {"id": cid, "deleted": True}
    db.expire_all()
    assert db.query(Contract).count() == 0 and db.query(ContractReview).count() == 0
    assert db.get(DocumentFile, w["file"].id) is not None
    assert db.get(AdvisorRequest, req.id).contract_id is None
    assert client.get(f"{C}/{cid}", headers=fh).status_code == 404


def test_trashed_source_hides_the_contract_until_restored(client, db, w, llm):
    cid = _contract_id(client, w)
    fh = w["h"][MembershipRole.founder]
    w["file"].trashed_at = datetime.now(UTC)
    db.commit()
    assert client.get(C, headers=fh).json()["data"]["contracts"] == []
    assert client.get(f"{C}/{cid}", headers=fh).status_code == 404
    w["file"].trashed_at = None
    db.commit()
    assert client.get(f"{C}/{cid}", headers=fh).status_code == 200


def test_review_routes_share_a_per_workspace_limit(client, db, w, llm):
    from app.core import rate_limit
    from app.main import app

    cid = _contract_id(client, w)
    app.state.limiter.enabled = True
    rate_limit.limiter.reset()
    try:
        fh, th = w["h"][MembershipRole.founder], w["h"][MembershipRole.team_member]
        codes = [client.post(f"{C}/{cid}/reviews", headers=fh).status_code for _ in range(12)]
        # Another spelling of the same workspace id is the same counter.
        th = {**th, "X-Workspace-Id": th["X-Workspace-Id"].upper().replace("-", "")}
        codes += [client.post(f"{C}/{cid}/reviews", headers=th).status_code for _ in range(8)]
        codes.append(_create(client, w, MembershipRole.team_member).status_code)
        # A mentor is refused by role first and never moves the counter.
        mentor = client.post(f"{C}/{cid}/reviews", headers=w["h"][MembershipRole.mentor])
    finally:
        app.state.limiter.enabled = False
        rate_limit.limiter.reset()
    assert codes[:20] == [200] * 20  # deduplicated re-runs still count
    assert codes[20] == 429
    assert mentor.status_code == 403
