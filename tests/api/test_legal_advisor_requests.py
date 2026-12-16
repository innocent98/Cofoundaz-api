from datetime import UTC, datetime, timedelta

import pytest

from app.db.models.document import Document, DocumentFile
from app.db.models.enums import MembershipRole, MembershipStatus, ScanStatus
from app.db.models.membership import Membership
from app.db.models.notification import Notification
from app.services.notifications import registry
from tests.api.test_legal import BASE, FORBIDDEN_ROLES, WRITER_ROLES, _member

REQUESTS = f"{BASE}/advisor-requests"


def _doc(db, startup, title="Supplier Agreement"):
    row = Document(startup_id=startup.id, title=title)
    db.add(row)
    db.flush()
    return row


def _file(db, startup, *, scan=ScanStatus.clean, filename="supplier-agreement.pdf"):
    row = DocumentFile(
        startup_id=startup.id,
        filename=filename,
        content_type="application/pdf",
        size_bytes=2048,
        storage_key=f"documents/{startup.id}/{filename}",
        scan_status=scan,
    )
    db.add(row)
    db.flush()
    return row


def _workspace(db):
    """A founder, a legal advisor and a team member in one workspace."""
    founder, startup, fh = _member(db)
    advisor, _s, ah = _member(db, role=MembershipRole.legal_advisor, startup=startup)
    member, _s2, mh = _member(db, role=MembershipRole.team_member, startup=startup)
    return {
        "startup": startup,
        "founder": founder,
        "fh": fh,
        "advisor": advisor,
        "ah": ah,
        "member": member,
        "mh": mh,
    }


def _body(w, **kw):
    body = {"subject": "Please check clause 7", "advisor_user_id": str(w["advisor"].id)}
    body.update(kw)
    return body


# --- create ------------------------------------------------------------------------------------


def test_create_with_a_document(client, db):
    w = _workspace(db)
    doc = _doc(db, w["startup"])
    resp = client.post(REQUESTS, json=_body(w, document_id=str(doc.id)), headers=w["fh"])
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["status"] == "requested"
    assert data["attachment"] == {
        "kind": "document",
        "id": str(doc.id),
        "title": "Supplier Agreement",
    }
    assert data["advisor"]["id"] == str(w["advisor"].id)
    # Nothing has come back yet, and it is not cancelled.
    assert data["returned_file"] is None
    assert data["returned_at"] is None and data["cancelled_at"] is None


def test_create_with_an_uploaded_file(client, db):
    w = _workspace(db)
    file = _file(db, w["startup"])
    resp = client.post(
        REQUESTS, json=_body(w, file_id=str(file.id), note="Clause 7 worries me."), headers=w["fh"]
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    # The PDF case, which DocumentGrant and DocumentVersion cannot serve at all (D-LEG-16).
    assert data["attachment"]["kind"] == "file"
    assert data["attachment"]["title"] == "supplier-agreement.pdf"
    assert data["note"] == "Clause 7 worries me."


def test_both_targets_is_422(client, db):
    w = _workspace(db)
    body = _body(
        w, document_id=str(_doc(db, w["startup"]).id), file_id=str(_file(db, w["startup"]).id)
    )
    resp = client.post(REQUESTS, json=body, headers=w["fh"])
    # Refused by the schema, so the database CHECK never has to surface as a 500.
    assert resp.status_code == 422, resp.text


def test_neither_target_is_422(client, db):
    w = _workspace(db)
    resp = client.post(REQUESTS, json=_body(w), headers=w["fh"])
    assert resp.status_code == 422, resp.text


def test_another_workspaces_document_is_404(client, db):
    w = _workspace(db)
    _other_u, other_s, _oh = _member(db)
    theirs = _doc(db, other_s)
    resp = client.post(REQUESTS, json=_body(w, document_id=str(theirs.id)), headers=w["fh"])
    # 404, never 403: a 403 would confirm the id exists.
    assert resp.status_code == 404, resp.text


def test_a_trashed_document_is_404(client, db):
    w = _workspace(db)
    doc = _doc(db, w["startup"])
    doc.trashed_at = datetime.now(UTC)
    db.flush()
    resp = client.post(REQUESTS, json=_body(w, document_id=str(doc.id)), headers=w["fh"])
    assert resp.status_code == 404, resp.text


def test_a_file_that_has_not_passed_the_scan_is_422(client, db):
    w = _workspace(db)
    pending = _file(db, w["startup"], scan=ScanStatus.pending)
    resp = client.post(REQUESTS, json=_body(w, file_id=str(pending.id)), headers=w["fh"])
    # D-LEG-18 as decided (lead, 2026-11-27): a 422 on `file_id`, not the data room's 409. The
    # founder chose the file in a form, so it belongs with the other field errors.
    assert resp.status_code == 422, resp.text
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"
    assert resp.json()["error"]["field_errors"][0]["field"] == "file_id"


def test_naming_a_team_member_as_the_advisor_is_422(client, db):
    w = _workspace(db)
    doc = _doc(db, w["startup"])
    body = _body(w, document_id=str(doc.id))
    body["advisor_user_id"] = str(w["member"].id)
    resp = client.post(REQUESTS, json=body, headers=w["fh"])
    assert resp.status_code == 422, resp.text
    assert resp.json()["error"]["field_errors"][0]["field"] == "advisor_user_id"


def test_naming_an_advisor_from_another_workspace_is_422(client, db):
    w = _workspace(db)
    _ou, other_s, _oh = _member(db)
    outsider, _s, _h = _member(db, role=MembershipRole.legal_advisor, startup=other_s)
    body = _body(w, document_id=str(_doc(db, w["startup"]).id))
    body["advisor_user_id"] = str(outsider.id)
    resp = client.post(REQUESTS, json=body, headers=w["fh"])
    assert resp.status_code == 422, resp.text


def test_naming_a_removed_advisor_is_422(client, db):
    w = _workspace(db)
    row = db.query(Membership).filter_by(user_id=w["advisor"].id, startup_id=w["startup"].id).one()
    row.status = MembershipStatus.removed
    db.flush()
    resp = client.post(
        REQUESTS, json=_body(w, document_id=str(_doc(db, w["startup"]).id)), headers=w["fh"]
    )
    assert resp.status_code == 422, resp.text


def test_a_refused_request_leaves_no_row(client, db):
    from app.db.models.legal import AdvisorRequest

    w = _workspace(db)
    pending = _file(db, w["startup"], scan=ScanStatus.pending)
    resp = client.post(REQUESTS, json=_body(w, file_id=str(pending.id)), headers=w["fh"])
    assert resp.status_code == 422, resp.text
    # Everything is validated before the insert, so a refusal cannot leave a half-made request.
    assert db.query(AdvisorRequest).filter_by(startup_id=w["startup"].id).count() == 0


# --- list and read -----------------------------------------------------------------------------


def test_list_is_newest_first_and_filters_by_status(client, db):
    w = _workspace(db)
    first = client.post(
        REQUESTS,
        json=_body(w, document_id=str(_doc(db, w["startup"], title="One").id)),
        headers=w["fh"],
    )
    assert first.status_code == 200, first.text
    second = client.post(
        REQUESTS,
        json=_body(w, document_id=str(_doc(db, w["startup"], title="Two").id)),
        headers=w["fh"],
    )
    assert second.status_code == 200, second.text

    # Postgres' now() is the TRANSACTION timestamp, and this whole test runs in one transaction,
    # so both rows were stamped identically and `desc` had nothing to sort by. Each API call is
    # its own transaction in production, so instead of relying on insertion luck, age the SECOND
    # one: a correct ordering then puts "One" first, which insertion order would not.
    from app.db.models.legal import AdvisorRequest

    older = db.query(AdvisorRequest).filter_by(id=second.json()["data"]["id"]).one()
    older.created_at = datetime.now(UTC) - timedelta(days=1)
    db.flush()

    listed = client.get(REQUESTS, headers=w["fh"])
    assert listed.status_code == 200, listed.text
    rows = listed.json()["data"]["advisor_requests"]
    assert [r["attachment"]["title"] for r in rows] == ["One", "Two"]

    filtered = client.get(f"{REQUESTS}?status=returned", headers=w["fh"])
    assert filtered.status_code == 200, filtered.text
    assert filtered.json()["data"]["advisor_requests"] == []


def test_read_one_and_a_foreign_id_is_404(client, db):
    w = _workspace(db)
    made = client.post(
        REQUESTS, json=_body(w, document_id=str(_doc(db, w["startup"]).id)), headers=w["fh"]
    )
    assert made.status_code == 200, made.text
    rid = made.json()["data"]["id"]

    got = client.get(f"{REQUESTS}/{rid}", headers=w["fh"])
    assert got.status_code == 200, got.text
    assert got.json()["data"]["id"] == rid

    _ou, _os, other_h = _member(db)
    cross = client.get(f"{REQUESTS}/{rid}", headers=other_h)
    assert cross.status_code == 404, cross.text


# --- access ------------------------------------------------------------------------------------


@pytest.mark.parametrize("role", WRITER_ROLES)
def test_writers_can_create(client, db, role):
    w = _workspace(db)
    _u, _s, h = _member(db, role=role, startup=w["startup"])
    resp = client.post(
        REQUESTS, json=_body(w, document_id=str(_doc(db, w["startup"]).id)), headers=h
    )
    assert resp.status_code == 200, resp.text


def test_a_legal_advisor_cannot_create_a_request(client, db):
    w = _workspace(db)
    resp = client.post(
        REQUESTS, json=_body(w, document_id=str(_doc(db, w["startup"]).id)), headers=w["ah"]
    )
    # An advisor answers requests; they do not raise them (D-LEG-9).
    assert resp.status_code == 403, resp.text


def test_an_advisor_sees_their_own_requests_and_not_another_advisors(client, db):
    w = _workspace(db)
    second, _s, second_h = _member(db, role=MembershipRole.legal_advisor, startup=w["startup"])

    mine = client.post(
        REQUESTS,
        json=_body(w, document_id=str(_doc(db, w["startup"], title="For advisor one").id)),
        headers=w["fh"],
    )
    assert mine.status_code == 200, mine.text
    theirs_body = _body(w, document_id=str(_doc(db, w["startup"], title="For advisor two").id))
    theirs_body["advisor_user_id"] = str(second.id)
    theirs = client.post(REQUESTS, json=theirs_body, headers=w["fh"])
    assert theirs.status_code == 200, theirs.text

    # The founder sees both.
    all_of_them = client.get(REQUESTS, headers=w["fh"])
    assert all_of_them.status_code == 200, all_of_them.text
    assert len(all_of_them.json()["data"]["advisor_requests"]) == 2

    # Each advisor sees only the one naming them (gap row 45, D-LEG-11).
    first_view = client.get(REQUESTS, headers=w["ah"])
    assert first_view.status_code == 200, first_view.text
    titles = [r["attachment"]["title"] for r in first_view.json()["data"]["advisor_requests"]]
    assert titles == ["For advisor one"]

    second_view = client.get(REQUESTS, headers=second_h)
    assert second_view.status_code == 200, second_view.text
    titles2 = [r["attachment"]["title"] for r in second_view.json()["data"]["advisor_requests"]]
    assert titles2 == ["For advisor two"]


def test_an_advisor_gets_404_on_another_advisors_request(client, db):
    w = _workspace(db)
    second, _s, second_h = _member(db, role=MembershipRole.legal_advisor, startup=w["startup"])
    made = client.post(
        REQUESTS, json=_body(w, document_id=str(_doc(db, w["startup"]).id)), headers=w["fh"]
    )
    assert made.status_code == 200, made.text
    rid = made.json()["data"]["id"]

    # The named advisor can open it.
    ok = client.get(f"{REQUESTS}/{rid}", headers=w["ah"])
    assert ok.status_code == 200, ok.text

    # The other advisor gets the SAME 404 as a foreign id: a 403 would confirm it exists.
    nope = client.get(f"{REQUESTS}/{rid}", headers=second_h)
    assert nope.status_code == 404, nope.text


def test_the_advisors_shape_carries_no_user_ids(client, db):
    w = _workspace(db)
    made = client.post(
        REQUESTS, json=_body(w, document_id=str(_doc(db, w["startup"]).id)), headers=w["fh"]
    )
    assert made.status_code == 200, made.text

    advisor_view = client.get(REQUESTS, headers=w["ah"])
    assert advisor_view.status_code == 200, advisor_view.text
    row = advisor_view.json()["data"]["advisor_requests"][0]

    # No USER ids: `advisor` is dropped (it is always the viewer) and `created_by` becomes a
    # name-only `requested_by`, mirroring documents._external_comment.
    assert "advisor" not in row
    assert "created_by" not in row
    assert row["requested_by"] == {"name": row["requested_by"]["name"]}
    assert set(row["requested_by"]) == {"name"}
    # Neither the founder's nor the advisor's id appears anywhere in the body.
    assert str(w["founder"].id) not in advisor_view.text
    assert str(w["advisor"].id) not in advisor_view.text

    # Resource ids DO stay: the advisor needs them to fetch the document.
    assert row["attachment"]["id"]


def test_the_advisors_shape_is_exactly_this_key_set(client, db):
    """`serialize_for_advisor` subtracts from the founder's shape, so it fails open: any field
    added there arrives in the advisor's view unless it is explicitly stripped.

    The absence assertions above name only the keys that must be gone, so they cannot catch a
    NEW key. `comment_count` reached the advisor that way once. Pinning the whole set is what
    makes the narrower shape a decision rather than an accident.
    """
    w = _workspace(db)
    made = client.post(
        REQUESTS, json=_body(w, document_id=str(_doc(db, w["startup"]).id)), headers=w["fh"]
    )
    assert made.status_code == 200, made.text

    listed = client.get(REQUESTS, headers=w["ah"])
    assert listed.status_code == 200, listed.text
    row = listed.json()["data"]["advisor_requests"][0]

    expected = {
        "id",
        "subject",
        "note",
        "status",
        "attachment",
        "contract_id",
        "returned_file",
        "returned_at",
        "cancelled_at",
        "requested_by",
        "created_at",
        "updated_at",
    }
    assert set(row) == expected

    # The single-request route serves the same shape, so it cannot drift from the list.
    one = client.get(f"{REQUESTS}/{row['id']}", headers=w["ah"])
    assert one.status_code == 200, one.text
    assert set(one.json()["data"]) == expected

    # And the founder's own view still carries the fuller shape.
    founder_view = client.get(REQUESTS, headers=w["fh"])
    assert founder_view.status_code == 200, founder_view.text
    assert founder_view.json()["data"]["advisor_requests"][0]["advisor"]["id"] == str(
        w["advisor"].id
    )


@pytest.mark.parametrize("role", FORBIDDEN_ROLES)
def test_forbidden_roles_cannot_read_or_create(client, db, role):
    w = _workspace(db)
    _u, _s, h = _member(db, role=role, startup=w["startup"])
    read = client.get(REQUESTS, headers=h)
    assert read.status_code == 403, read.text
    write = client.post(
        REQUESTS, json=_body(w, document_id=str(_doc(db, w["startup"]).id)), headers=h
    )
    assert write.status_code == 403, write.text


def test_the_request_requires_authentication(client):
    resp = client.get(REQUESTS)
    assert resp.status_code in (401, 403)


# --- D-LEG-15: no addresses anywhere -----------------------------------------------------------


def test_no_response_carries_an_email_address(client, db):
    w = _workspace(db)
    made = client.post(
        REQUESTS, json=_body(w, document_id=str(_doc(db, w["startup"]).id)), headers=w["fh"]
    )
    assert made.status_code == 200, made.text
    listed = client.get(REQUESTS, headers=w["ah"])
    assert listed.status_code == 200, listed.text
    # People come from `owner_map`, whose contract is "never any part of their e-mail". Asserted
    # on the raw body so a future field cannot smuggle one in unnoticed.
    assert "@" not in made.text
    assert "@" not in listed.text


# --- the notification (row 47) -----------------------------------------------------------------


def test_creating_a_request_notifies_only_the_named_advisor(client, db):
    registry.register()
    w = _workspace(db)
    made = client.post(
        REQUESTS, json=_body(w, document_id=str(_doc(db, w["startup"]).id)), headers=w["fh"]
    )
    assert made.status_code == 200, made.text

    notes = db.query(Notification).filter_by(type="legal.advisor_request.created").all()
    assert {n.user_id for n in notes} == {w["advisor"].id}
    assert notes[0].title.endswith("requested your review of Supplier Agreement")
    assert "@" not in notes[0].title


# --- the attached-document read (task 4, D-LEG-16) ---------------------------------------------


@pytest.fixture()
def _local_storage(tmp_path, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "STORAGE_BACKEND", "local")
    monkeypatch.setattr(settings, "LOCAL_STORAGE_DIR", str(tmp_path))


def _stored_file(db, startup, *, body=b"%PDF-1.4 contract bytes"):
    from app.platform.storage import get_storage

    row = _file(db, startup)
    get_storage().save_private(row.storage_key, body, row.content_type)
    return row


def _make(client, w, **kw):
    resp = client.post(REQUESTS, json=_body(w, **kw), headers=w["fh"])
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["id"]


def test_the_named_advisor_can_read_an_attached_file(client, db, _local_storage):
    w = _workspace(db)
    file = _stored_file(db, w["startup"])
    rid = _make(client, w, file_id=str(file.id))

    resp = client.get(f"{REQUESTS}/{rid}/document", headers=w["ah"])
    assert resp.status_code == 200, resp.text
    assert resp.content == b"%PDF-1.4 contract bytes"
    assert resp.headers["content-type"].startswith("application/pdf")
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["cache-control"] == "private, no-store"
    assert "supplier-agreement.pdf" in resp.headers["content-disposition"]


def test_a_writer_can_read_it_too(client, db, _local_storage):
    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    for headers in (w["fh"], w["mh"]):
        resp = client.get(f"{REQUESTS}/{rid}/document", headers=headers)
        assert resp.status_code == 200, resp.text


def test_a_rich_document_comes_back_as_a_pdf(client, db, _local_storage):
    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    resp = client.get(f"{REQUESTS}/{rid}/document", headers=w["ah"])
    # A rich document has no bytes, so it is rendered exactly as the data room renders one.
    assert resp.status_code == 200, resp.text
    assert resp.content.startswith(b"%PDF")
    assert resp.headers["content-type"].startswith("application/pdf")


def test_another_advisor_cannot_read_the_document(client, db, _local_storage):
    w = _workspace(db)
    _second, _s, second_h = _member(db, role=MembershipRole.legal_advisor, startup=w["startup"])
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    resp = client.get(f"{REQUESTS}/{rid}/document", headers=second_h)
    assert resp.status_code == 404, resp.text


def test_another_workspace_cannot_read_the_document(client, db, _local_storage):
    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    _ou, _os, other_h = _member(db)
    resp = client.get(f"{REQUESTS}/{rid}/document", headers=other_h)
    assert resp.status_code == 404, resp.text


@pytest.mark.parametrize("role", FORBIDDEN_ROLES)
def test_forbidden_roles_cannot_read_the_document(client, db, role, _local_storage):
    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    _u, _s, h = _member(db, role=role, startup=w["startup"])
    resp = client.get(f"{REQUESTS}/{rid}/document", headers=h)
    assert resp.status_code == 404, resp.text


def test_a_cancelled_request_stops_serving_the_document(client, db, _local_storage):
    from app.db.models.enums import AdvisorRequestStatus
    from app.db.models.legal import AdvisorRequest

    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    before = client.get(f"{REQUESTS}/{rid}/document", headers=w["ah"])
    assert before.status_code == 200, before.text

    row = db.query(AdvisorRequest).filter_by(id=rid).one()
    row.status = AdvisorRequestStatus.cancelled
    db.flush()

    # The lead's condition: access ends with the request, and there is no grant row to revoke.
    after = client.get(f"{REQUESTS}/{rid}/document", headers=w["ah"])
    assert after.status_code == 404, after.text


def test_a_file_that_stops_being_clean_stops_serving(client, db, _local_storage):
    from app.db.models.document import DocumentFile

    w = _workspace(db)
    file = _stored_file(db, w["startup"])
    rid = _make(client, w, file_id=str(file.id))

    row = db.query(DocumentFile).filter_by(id=file.id).one()
    row.scan_status = ScanStatus.blocked
    db.flush()

    # Re-checked on every call (D-LEG-18), because a file can be blocked after the request went
    # out, exactly as signatures.py already handles.
    resp = client.get(f"{REQUESTS}/{rid}/document", headers=w["ah"])
    assert resp.status_code == 404, resp.text


def test_a_missing_stored_object_is_404_not_a_500(client, db, _local_storage):
    w = _workspace(db)
    file = _file(db, w["startup"])  # row exists, nothing written to storage
    rid = _make(client, w, file_id=str(file.id))
    resp = client.get(f"{REQUESTS}/{rid}/document", headers=w["ah"])
    assert resp.status_code == 404, resp.text


# --- the comment thread + the in_review transition (task 5, D-LEG-13 / D-LEG-17) ---------------


def _comments(client, rid, headers):
    return client.get(f"{REQUESTS}/{rid}/comments", headers=headers)


def _say(client, rid, headers, body="Clause 7 is unenforceable as drafted."):
    return client.post(f"{REQUESTS}/{rid}/comments", json={"body": body}, headers=headers)


def test_the_thread_is_one_per_request_and_oldest_first(client, db):
    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))

    first = _say(client, rid, w["fh"], "Please look at clause 7.")
    assert first.status_code == 200, first.text
    second = _say(client, rid, w["ah"], "Clause 7 is unenforceable as drafted.")
    assert second.status_code == 200, second.text

    # Same trap as the request list: now() is the TRANSACTION timestamp, so both comments were
    # stamped identically and the `id` tiebreaker is a random UUID. Each comment is its own
    # transaction in production, so give them real, distinct times instead of trusting insertion
    # order, which is what this test is supposed to be checking.
    from app.db.models.comment import Comment

    asked = db.query(Comment).filter_by(entity_id=rid, body="Please look at clause 7.").one()
    asked.created_at = datetime.now(UTC) - timedelta(hours=2)
    db.flush()

    listed = _comments(client, rid, w["fh"])
    assert listed.status_code == 200, listed.text
    bodies = [c["body"] for c in listed.json()["data"]["comments"]]
    assert bodies == ["Please look at clause 7.", "Clause 7 is unenforceable as drafted."]
    # On the shared comments table, keyed to this request (D-LEG-13): no new table.
    assert listed.json()["data"]["comments"][0]["entity_type"] == "advisor_request"
    assert listed.json()["data"]["comments"][0]["entity_id"] == rid


def test_the_advisors_first_comment_moves_it_to_in_review(client, db):
    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))

    before = client.get(f"{REQUESTS}/{rid}", headers=w["fh"])
    assert before.status_code == 200, before.text
    assert before.json()["data"]["status"] == "requested"

    said = _say(client, rid, w["ah"])
    assert said.status_code == 200, said.text

    after = client.get(f"{REQUESTS}/{rid}", headers=w["fh"])
    assert after.status_code == 200, after.text
    assert after.json()["data"]["status"] == "in_review"


def test_the_founders_own_comment_does_not_move_the_status(client, db):
    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    said = _say(client, rid, w["fh"], "Bumping this.")
    assert said.status_code == 200, said.text
    got = client.get(f"{REQUESTS}/{rid}", headers=w["fh"])
    assert got.status_code == 200, got.text
    # Only the advisor engaging means anything: a founder talking to themselves does not.
    assert got.json()["data"]["status"] == "requested"


def test_a_returned_request_is_not_dragged_back_to_in_review(client, db):
    from app.db.models.enums import AdvisorRequestStatus
    from app.db.models.legal import AdvisorRequest

    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    row = db.query(AdvisorRequest).filter_by(id=rid).one()
    row.status = AdvisorRequestStatus.returned
    db.flush()

    said = _say(client, rid, w["ah"], "One more thought.")
    assert said.status_code == 200, said.text
    got = client.get(f"{REQUESTS}/{rid}", headers=w["fh"])
    assert got.status_code == 200, got.text
    # The transition is `requested -> in_review` only; it never walks backwards.
    assert got.json()["data"]["status"] == "returned"


def test_the_advisors_copy_of_the_thread_has_no_user_ids(client, db):
    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    said = _say(client, rid, w["fh"], "Please look at clause 7.")
    assert said.status_code == 200, said.text

    advisor_view = _comments(client, rid, w["ah"])
    assert advisor_view.status_code == 200, advisor_view.text
    c = advisor_view.json()["data"]["comments"][0]
    # Copies documents._external_comment: the author's name, no id, no mention list.
    assert set(c["author"]) == {"name"}
    assert "mention_user_ids" not in c
    assert str(w["founder"].id) not in advisor_view.text

    founder_view = _comments(client, rid, w["fh"])
    assert founder_view.status_code == 200, founder_view.text
    assert founder_view.json()["data"]["comments"][0]["author"]["id"] == str(w["founder"].id)


def test_another_advisor_cannot_read_or_post_on_the_thread(client, db):
    w = _workspace(db)
    _second, _s, second_h = _member(db, role=MembershipRole.legal_advisor, startup=w["startup"])
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))

    read = _comments(client, rid, second_h)
    assert read.status_code == 404, read.text
    post = _say(client, rid, second_h)
    assert post.status_code == 404, post.text


@pytest.mark.parametrize("role", FORBIDDEN_ROLES)
def test_forbidden_roles_cannot_touch_the_thread(client, db, role):
    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    _u, _s, h = _member(db, role=role, startup=w["startup"])
    read = _comments(client, rid, h)
    assert read.status_code == 404, read.text
    post = _say(client, rid, h)
    assert post.status_code == 404, post.text


def test_a_cancelled_request_refuses_new_comments(client, db):
    from app.db.models.enums import AdvisorRequestStatus
    from app.db.models.legal import AdvisorRequest

    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    row = db.query(AdvisorRequest).filter_by(id=rid).one()
    row.status = AdvisorRequestStatus.cancelled
    db.flush()

    post = _say(client, rid, w["ah"])
    assert post.status_code == 409, post.text
    assert post.json()["error"]["code"] == "REQUEST_CANCELLED"
    # Reading the thread still works: the history of a cancelled request is not hidden.
    read = _comments(client, rid, w["fh"])
    assert read.status_code == 200, read.text


def test_a_whitespace_only_comment_is_refused(client, db):
    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    post = _say(client, rid, w["fh"], "   ")
    assert post.status_code == 422, post.text


# --- the reviewed draft (task 6, gap row 45) ---------------------------------------------------

PDF_BYTES = b"%PDF-1.4 marked up by counsel"


def _docx_bytes() -> bytes:
    """A real minimal .docx. The sniffer opens the upload as a ZIP and requires a readable
    central directory, `[Content_Types].xml` and a `word/` entry, so fake PK magic bytes are
    correctly refused and would not exercise the OOXML path at all."""
    import io
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("word/document.xml", "<document/>")
    return buf.getvalue()


def _send_draft(client, rid, headers, *, name="reviewed.pdf", ct="application/pdf", body=PDF_BYTES):
    import io

    return client.post(
        f"{REQUESTS}/{rid}/reviewed-draft",
        files={"file": (name, io.BytesIO(body), ct)},
        headers=headers,
    )


def test_the_advisor_returns_a_draft_and_the_request_is_returned(client, db, _local_storage):
    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))

    resp = _send_draft(client, rid, w["ah"])
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["status"] == "returned"
    assert data["returned_file"]["filename"] == "reviewed.pdf"
    assert data["returned_at"] is not None


def test_the_returned_draft_is_an_ordinary_private_library_file(client, db, _local_storage):
    from app.db.models.document import DocumentFile
    from app.db.models.enums import ScanStatus as S

    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    resp = _send_draft(client, rid, w["ah"])
    assert resp.status_code == 200, resp.text

    row = (
        db.query(DocumentFile).filter_by(startup_id=w["startup"].id, filename="reviewed.pdf").one()
    )
    # Through Documents' own upload: private from the first byte and scanned (condition 2).
    assert row.is_private is True
    assert row.url is None
    assert row.scan_status == S.clean
    assert row.uploaded_by_id == w["advisor"].id


def test_a_founder_cannot_return_a_draft(client, db, _local_storage):
    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    # A writer can see the request, but returning work is the advisor's action, not theirs.
    resp = _send_draft(client, rid, w["fh"])
    assert resp.status_code == 403, resp.text


def test_another_advisor_gets_404_not_403(client, db, _local_storage):
    w = _workspace(db)
    _second, _s, second_h = _member(db, role=MembershipRole.legal_advisor, startup=w["startup"])
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    resp = _send_draft(client, rid, second_h)
    assert resp.status_code == 404, resp.text


def test_a_docx_draft_is_accepted(client, db, _local_storage):
    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    resp = _send_draft(
        client,
        rid,
        w["ah"],
        name="reviewed.docx",
        ct="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        body=_docx_bytes(),
    )
    # The whole reason for using Documents' path: a lawyer marks up a Word file, and Slice 1's
    # proof sniff (PNG/JPEG/PDF only) would have refused it.
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["returned_file"]["filename"] == "reviewed.docx"


def test_a_draft_whose_bytes_contradict_its_type_is_422(client, db, _local_storage):
    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    resp = _send_draft(client, rid, w["ah"], name="reviewed.pdf", body=b"<html>nope</html>")
    assert resp.status_code == 422, resp.text


def test_an_oversized_draft_is_422(client, db, _local_storage, monkeypatch):
    from app.services.legal import advisor_requests as svc

    monkeypatch.setattr(svc, "MAX_DRAFT_BYTES", 8)
    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    resp = _send_draft(client, rid, w["ah"], body=PDF_BYTES)
    assert resp.status_code == 422, resp.text


def test_a_second_draft_moves_the_pointer_and_keeps_the_first(client, db, _local_storage):
    from app.db.models.document import DocumentFile

    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    first = _send_draft(client, rid, w["ah"], name="draft-one.pdf")
    assert first.status_code == 200, first.text
    second = _send_draft(client, rid, w["ah"], name="draft-two.pdf")
    assert second.status_code == 200, second.text

    assert second.json()["data"]["returned_file"]["filename"] == "draft-two.pdf"
    # Nothing the advisor sent is destroyed: the earlier draft stays an ordinary library file.
    kept = db.query(DocumentFile).filter_by(startup_id=w["startup"].id, filename="draft-one.pdf")
    assert kept.count() == 1


def test_a_cancelled_request_refuses_a_draft(client, db, _local_storage):
    from app.db.models.enums import AdvisorRequestStatus
    from app.db.models.legal import AdvisorRequest

    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    row = db.query(AdvisorRequest).filter_by(id=rid).one()
    row.status = AdvisorRequestStatus.cancelled
    db.flush()

    resp = _send_draft(client, rid, w["ah"])
    assert resp.status_code == 409, resp.text
    assert resp.json()["error"]["code"] == "REQUEST_CANCELLED"


@pytest.mark.parametrize("role", FORBIDDEN_ROLES)
def test_forbidden_roles_cannot_return_a_draft(client, db, role, _local_storage):
    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    _u, _s, h = _member(db, role=role, startup=w["startup"])
    resp = _send_draft(client, rid, h)
    assert resp.status_code == 404, resp.text


# --- cancel (task 7, D-LEG-14) -----------------------------------------------------------------


def _cancel(client, rid, headers):
    return client.post(f"{REQUESTS}/{rid}/cancel", headers=headers)


def test_a_founder_cancels_an_open_request(client, db):
    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    resp = _cancel(client, rid, w["fh"])
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["status"] == "cancelled"
    assert resp.json()["data"]["cancelled_at"] is not None


def test_an_in_review_request_can_still_be_cancelled(client, db):
    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    said = _say(client, rid, w["ah"])  # the advisor's first comment -> in_review
    assert said.status_code == 200, said.text
    resp = _cancel(client, rid, w["fh"])
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["status"] == "cancelled"


def test_cancelling_twice_is_409(client, db):
    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    first = _cancel(client, rid, w["fh"])
    assert first.status_code == 200, first.text
    again = _cancel(client, rid, w["fh"])
    # Not idempotent on purpose: the founder should know it was already closed, and there is no
    # reopen to undo it with (D-LEG-14).
    assert again.status_code == 409, again.text
    assert again.json()["error"]["code"] == "REQUEST_CANCELLED"


def test_a_completed_review_cannot_be_cancelled(client, db, _local_storage):
    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    returned = _send_draft(client, rid, w["ah"])
    assert returned.status_code == 200, returned.text
    resp = _cancel(client, rid, w["fh"])
    assert resp.status_code == 409, resp.text
    assert resp.json()["error"]["code"] == "REQUEST_COMPLETE"


def test_an_advisor_cannot_cancel(client, db):
    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    # An advisor answers requests; withdrawing one is the founder's decision.
    resp = _cancel(client, rid, w["ah"])
    assert resp.status_code == 403, resp.text


@pytest.mark.parametrize("role", FORBIDDEN_ROLES)
def test_forbidden_roles_cannot_cancel(client, db, role):
    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    _u, _s, h = _member(db, role=role, startup=w["startup"])
    resp = _cancel(client, rid, h)
    assert resp.status_code == 403, resp.text


def test_another_workspace_cannot_cancel(client, db):
    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    _ou, _os, other_h = _member(db)
    resp = _cancel(client, rid, other_h)
    assert resp.status_code == 404, resp.text


def test_cancelling_ends_the_advisors_access_end_to_end(client, db, _local_storage):
    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))

    before = client.get(f"{REQUESTS}/{rid}/document", headers=w["ah"])
    assert before.status_code == 200, before.text

    cancelled = _cancel(client, rid, w["fh"])
    assert cancelled.status_code == 200, cancelled.text

    # The request IS the access rule, so there is no grant row to revoke: the document stops
    # being served, a new comment is refused, and the thread stays readable as history.
    after = client.get(f"{REQUESTS}/{rid}/document", headers=w["ah"])
    assert after.status_code == 404, after.text
    said = _say(client, rid, w["ah"])
    assert said.status_code == 409, said.text
    thread = _comments(client, rid, w["ah"])
    assert thread.status_code == 200, thread.text
    draft = _send_draft(client, rid, w["ah"])
    assert draft.status_code == 409, draft.text


# --- Med-2: the open Team comment API must not reach advisor-request comments ------------------

TEAM_COMMENTS = "/api/v1/team/comments"


def test_the_team_comment_api_cannot_touch_an_advisor_request_comment(client, db):
    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    said = _say(client, rid, w["ah"], "Clause 7 is unenforceable as drafted.")
    assert said.status_code == 200, said.text
    cid = said.json()["data"]["id"]

    # `PATCH|DELETE /team/comments/{id}` and the resolve toggle are gated only by
    # `require_workspace`, so every role reaches them. Without the `_own_comment` exclusion an
    # advisor could rewrite or delete their legal advice after the founder cancelled the thread,
    # and a re-roled advisor could do it after losing the legal gate entirely.
    edited = client.patch(
        f"{TEAM_COMMENTS}/{cid}", json={"body": "Actually it is fine."}, headers=w["ah"]
    )
    assert edited.status_code == 404, edited.text

    resolved = client.post(
        f"{TEAM_COMMENTS}/{cid}/resolve", json={"resolved": True}, headers=w["fh"]
    )
    assert resolved.status_code == 404, resolved.text

    removed = client.delete(f"{TEAM_COMMENTS}/{cid}", headers=w["ah"])
    assert removed.status_code == 404, removed.text

    # Still readable through the legal route, which is the only surface that owns it.
    thread = _comments(client, rid, w["fh"])
    assert thread.status_code == 200, thread.text
    assert thread.json()["data"]["comments"][0]["body"] == "Clause 7 is unenforceable as drafted."


# --- Med-1: status transitions lock the row, and a cancellation stamp is final -----------------


def _locking_statements(db, fn):
    """Run `fn`, returning the SQL it issued that locks `advisor_requests`."""
    from sqlalchemy import event

    seen: list[str] = []

    def _record(conn, cursor, statement, params, context, executemany):
        seen.append(statement)

    bind = db.get_bind()
    event.listen(bind, "before_cursor_execute", _record)
    try:
        fn()
    finally:
        event.remove(bind, "before_cursor_execute", _record)
    return [s for s in seen if "advisor_requests" in s and "FOR UPDATE" in s.upper()]


def test_commenting_locks_the_request_row(client, db):
    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    locked = _locking_statements(db, lambda: _say(client, rid, w["ah"]))
    # Without SELECT ... FOR UPDATE, a comment that read `requested` before a concurrent cancel
    # committed would write `in_review` over `cancelled` and hand the advisor back their access.
    assert locked, "the comment route must take SELECT ... FOR UPDATE on advisor_requests"


def test_cancelling_locks_the_request_row(client, db):
    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    locked = _locking_statements(db, lambda: _cancel(client, rid, w["fh"]))
    assert locked, "the cancel route must take SELECT ... FOR UPDATE on advisor_requests"


def test_returning_a_draft_locks_the_request_row(client, db, _local_storage):
    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    locked = _locking_statements(db, lambda: _send_draft(client, rid, w["ah"]))
    assert locked, "the reviewed-draft route must take SELECT ... FOR UPDATE on advisor_requests"


def test_reading_a_request_does_not_lock_it(client, db):
    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    locked = _locking_statements(db, lambda: client.get(f"{REQUESTS}/{rid}", headers=w["fh"]))
    # Reads must NOT lock: a founder refreshing the page would otherwise block the advisor.
    assert locked == []


def test_a_cancellation_stamp_closes_the_request_whatever_the_status_says(
    client, db, _local_storage
):
    from app.db.models.enums import AdvisorRequestStatus
    from app.db.models.legal import AdvisorRequest

    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))

    # The exact end state Med-1's race would leave behind: a status that says open, and a
    # cancellation stamp that says closed. `cancelled_at` wins, because nothing ever clears it.
    row = db.query(AdvisorRequest).filter_by(id=rid).one()
    row.cancelled_at = datetime.now(UTC)
    row.status = AdvisorRequestStatus.requested
    db.flush()

    doc = client.get(f"{REQUESTS}/{rid}/document", headers=w["ah"])
    assert doc.status_code == 404, doc.text
    said = _say(client, rid, w["ah"])
    assert said.status_code == 409, said.text
    draft = _send_draft(client, rid, w["ah"])
    assert draft.status_code == 409, draft.text
    again = _cancel(client, rid, w["fh"])
    assert again.status_code == 409, again.text


# --- Med-3: comment_count, and the founder is told on return ----------------------------------


def test_comment_count_backs_row_46s_copy(client, db):
    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))

    fresh = client.get(f"{REQUESTS}/{rid}", headers=w["fh"])
    assert fresh.status_code == 200, fresh.text
    assert fresh.json()["data"]["comment_count"] == 0

    for body in ("Please look at clause 7.", "And clause 9.", "Thanks."):
        said = _say(client, rid, w["fh"], body)
        assert said.status_code == 200, said.text

    counted = client.get(f"{REQUESTS}/{rid}", headers=w["fh"])
    assert counted.status_code == 200, counted.text
    # Gap row 46's copy is "{Advisor} returned {doc} with {n} comments", which had no data
    # behind it before this.
    assert counted.json()["data"]["comment_count"] == 3


def test_returning_a_draft_tells_the_writers_and_not_the_advisor(client, db, _local_storage):
    registry.register()
    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    said = _say(client, rid, w["ah"], "Clause 7 is unenforceable as drafted.")
    assert said.status_code == 200, said.text

    returned = _send_draft(client, rid, w["ah"])
    assert returned.status_code == 200, returned.text

    notes = db.query(Notification).filter_by(type="legal.advisor_request.returned").all()
    # The workspace's writers, and NOT the advisor: they are the one who returned it.
    assert {n.user_id for n in notes} == {w["founder"].id, w["member"].id}
    assert w["advisor"].id not in {n.user_id for n in notes}
    # Names and a count, never an address. ONE comment reads "comment": this assertion said
    # "1 comments" until 2026-12-07, which is how the plural bug passed review. The advisor here
    # never set a name, so the title uses the spec's "Your legal advisor" and not owner_map's
    # "A team member", which would read as a factual error about an external lawyer.
    assert notes[0].title.startswith("Your legal advisor returned ")
    assert notes[0].title.endswith("with 1 comment")
    assert "@" not in notes[0].title


def test_a_mentor_cannot_see_the_returned_notification(db):
    from app.services.notifications.audience import audience_visible

    event = "legal.advisor_request.returned"
    assert audience_visible(MembershipRole.founder, event, {}) is True
    assert audience_visible(MembershipRole.team_member, event, {}) is True
    # Narrower than the rest of Legal on purpose: not even the advisor who sent it.
    assert audience_visible(MembershipRole.legal_advisor, event, {}) is False
    assert audience_visible(MembershipRole.mentor, event, {}) is False


# --- Med-3: the version path for a rich attachment (D-LEG-12, settled 2026-12-04) -------------


def test_returning_a_draft_writes_a_document_version_for_a_rich_attachment(
    client, db, _local_storage
):
    from app.db.models.document import DocumentVersion

    w = _workspace(db)
    doc = _doc(db, w["startup"])
    before = doc.version
    rid = _make(client, w, document_id=str(doc.id))

    returned = _send_draft(
        client,
        rid,
        w["ah"],
        name="reviewed.docx",
        ct="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        body=_docx_bytes(),
    )
    assert returned.status_code == 200, returned.text

    db.refresh(doc)
    assert doc.version == before + 1
    version = db.query(DocumentVersion).filter_by(document_id=doc.id, version=doc.version).one()
    # Same sections: nothing converts an uploaded file into `sections`, so the version records
    # that the review happened rather than carrying the advisor's content.
    assert version.sections == doc.sections
    assert version.note == "Reviewed draft returned by A team member"
    # Written on the FOUNDER's behalf: an advisor can author no version by any path.
    assert version.author_id == w["founder"].id
    # And the draft itself is still a file linked to the request, not the version's content.
    assert returned.json()["data"]["returned_file"]["filename"] == "reviewed.docx"


def test_the_version_note_never_carries_an_email_address(client, db, _local_storage):
    from app.db.models.document import DocumentVersion

    w = _workspace(db)
    doc = _doc(db, w["startup"])
    rid = _make(client, w, document_id=str(doc.id))
    sent = _send_draft(client, rid, w["ah"])
    assert sent.status_code == 200, sent.text

    db.refresh(doc)
    note = db.query(DocumentVersion).filter_by(document_id=doc.id, version=doc.version).one().note
    # D-LEG-15: display name only. `owner_map` substitutes "A team member" and never emits any
    # part of an address, which is why the note is built from it.
    assert "@" not in note


def test_a_file_attachment_writes_no_document_version(client, db, _local_storage):
    from app.db.models.document import DocumentVersion

    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    sent = _send_draft(client, rid, w["ah"])
    assert sent.status_code == 200, sent.text
    # There is no document to version: the attachment is an uploaded file.
    assert db.query(DocumentVersion).count() == 0


def test_the_draft_leaves_source_document_id_null(client, db, _local_storage):
    from app.db.models.document import DocumentFile

    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    sent = _send_draft(client, rid, w["ah"], name="reviewed.pdf")
    assert sent.status_code == 200, sent.text

    draft = db.query(DocumentFile).filter_by(filename="reviewed.pdf").one()
    # Its documented meaning is "an export of a rich document, at a version". The advisor's
    # draft is an upload, so filling it in would make the column lie (agreed 2026-12-04).
    assert draft.source_document_id is None
    assert draft.source_version is None


def test_a_nameless_comment_author_reads_the_same_as_everywhere_else(client, db):
    w = _workspace(db)
    rid = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    said = _say(client, rid, w["ah"], "Clause 7 is unenforceable as drafted.")
    assert said.status_code == 200, said.text

    thread = _comments(client, rid, w["fh"])
    assert thread.status_code == 200, thread.text
    # Low-7: the advisor has no profile name. They used to read "A team member" in the request
    # shape (owner_map) and `null` here (team_svc._names). One fallback now.
    assert thread.json()["data"]["comments"][0]["author"]["name"] == "A team member"
    detail = client.get(f"{REQUESTS}/{rid}", headers=w["fh"])
    assert detail.status_code == 200, detail.text
    assert detail.json()["data"]["advisor"]["name"] == "A team member"


# --- D-LEG-16: one request is a 404 for anyone it does not concern -------------------------------

PER_REQUEST_READS = ["", "/document", "/comments"]


@pytest.mark.parametrize("suffix", PER_REQUEST_READS)
@pytest.mark.parametrize("role", FORBIDDEN_ROLES)
def test_forbidden_roles_get_404_on_one_request(client, db, role, suffix, _local_storage):
    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    _u, _s, h = _member(db, role=role, startup=w["startup"])
    resp = client.get(f"{REQUESTS}/{rid}{suffix}", headers=h)
    assert resp.status_code == 404, resp.text


@pytest.mark.parametrize("suffix", PER_REQUEST_READS)
def test_a_non_member_naming_this_workspace_gets_404(client, db, suffix, _local_storage):
    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    _u, _s, other = _member(db)
    spoofed = {**other, "X-Workspace-Id": str(w["startup"].id)}
    resp = client.get(f"{REQUESTS}/{rid}{suffix}", headers=spoofed)
    assert resp.status_code == 404, resp.text


@pytest.mark.parametrize(
    "change",
    [{"status": MembershipStatus.removed}, {"role": MembershipRole.mentor}],
    ids=["removed", "re-roled"],
)
def test_an_advisor_who_loses_the_seat_cannot_read_the_document(client, db, change, _local_storage):
    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    assert client.get(f"{REQUESTS}/{rid}/document", headers=w["ah"]).status_code == 200

    db.query(Membership).filter_by(user_id=w["advisor"].id, startup_id=w["startup"].id).update(
        change
    )
    db.flush()

    resp = client.get(f"{REQUESTS}/{rid}/document", headers=w["ah"])
    assert resp.status_code == 404, resp.text


def test_a_file_pending_its_scan_is_404_on_read(client, db, _local_storage):
    w = _workspace(db)
    file = _stored_file(db, w["startup"])
    rid = _make(client, w, file_id=str(file.id))
    file.scan_status = ScanStatus.pending
    db.flush()
    resp = client.get(f"{REQUESTS}/{rid}/document", headers=w["ah"])
    assert resp.status_code == 404, resp.text


def test_the_ascii_download_name_drops_backslashes(client, db, _local_storage):
    w = _workspace(db)
    file = _stored_file(db, w["startup"])
    file.filename = "a\\b\\.pdf"
    db.flush()
    rid = _make(client, w, file_id=str(file.id))
    resp = client.get(f"{REQUESTS}/{rid}/document", headers=w["ah"])
    assert resp.status_code == 200, resp.text
    assert 'filename="ab.pdf";' in resp.headers["content-disposition"]


def test_a_cancel_landing_during_the_upload_wins_and_the_object_is_removed(
    client, db, tmp_path, monkeypatch, _local_storage
):
    """The upload is stored BEFORE the row is locked, so a cancel can commit in between. The
    locked re-read must see it, not the copy loaded before the upload."""
    from sqlalchemy import text

    from app.services.legal import advisor_requests as svc

    w = _workspace(db)
    rid = _make(client, w, file_id=str(_stored_file(db, w["startup"]).id))
    before = {p for p in tmp_path.rglob("*") if p.is_file()}
    real = svc.upload_file

    def _upload_then_cancel(*args, **kwargs):
        row = real(*args, **kwargs)
        # Raw SQL, so the session's loaded AdvisorRequest stays stale, as a second
        # connection's commit would leave it.
        db.execute(
            text(
                "UPDATE advisor_requests SET status = 'cancelled', cancelled_at = now() "
                "WHERE id = :id"
            ),
            {"id": rid},
        )
        return row

    monkeypatch.setattr(svc, "upload_file", _upload_then_cancel)
    resp = _send_draft(client, rid, w["ah"])

    assert resp.status_code == 409, resp.text
    assert resp.json()["error"]["code"] == "REQUEST_CANCELLED"
    assert {p for p in tmp_path.rglob("*") if p.is_file()} == before


# --- the thread goes with the request (comments point at it softly, no FK) -----------------------


def _orphans(db, rid):
    from app.db.models.comment import Comment

    return db.query(Comment).filter_by(entity_type="advisor_request", entity_id=rid).count()


def test_deleting_the_document_removes_the_thread(client, db):
    from app.services.documents.service import delete_document

    w = _workspace(db)
    doc = _doc(db, w["startup"])
    rid = _make(client, w, document_id=str(doc.id))
    assert _say(client, rid, w["ah"]).status_code == 200
    assert _orphans(db, rid) == 1

    delete_document(db, doc)

    assert _orphans(db, rid) == 0


def test_purging_a_trashed_document_removes_the_thread(client, db):
    from app.services.documents.service import purge_expired_documents

    w = _workspace(db)
    doc = _doc(db, w["startup"])
    rid = _make(client, w, document_id=str(doc.id))
    assert _say(client, rid, w["ah"]).status_code == 200
    doc.trashed_at = datetime.now(UTC) - timedelta(days=400)
    db.flush()

    purge_expired_documents(db, now=datetime.now(UTC))

    assert _orphans(db, rid) == 0


def test_deleting_the_file_removes_the_thread_and_leaves_other_threads(client, db):
    from app.services.documents.files import delete_file

    w = _workspace(db)
    file = _file(db, w["startup"])
    rid = _make(client, w, file_id=str(file.id))
    keep = _make(client, w, document_id=str(_doc(db, w["startup"]).id))
    assert _say(client, rid, w["ah"]).status_code == 200
    assert _say(client, keep, w["ah"]).status_code == 200

    delete_file(db, file)

    assert _orphans(db, rid) == 0
    assert _orphans(db, keep) == 1
