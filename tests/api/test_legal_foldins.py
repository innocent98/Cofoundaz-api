"""Legal slice 3, API L3-D: the entity card (D-LEG-31) and compliance owners and linked documents
(D-LEG-32)."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Query

from app.db.models.document import Document
from app.db.models.enums import MembershipRole, MembershipStatus
from app.db.models.legal import ComplianceItem, ComplianceItemLink, LegalEntity
from app.db.models.membership import Membership
from app.db.models.notification import Notification
from app.services.notifications import registry
from tests.api.test_legal import (
    BASE,
    FORBIDDEN_ROLES,
    WRITER_ROLES,
    _comp_body,
    _in_days,
    _member,
)
from tests.api.test_legal_advisor_requests import _doc, _file

ENTITY = f"{BASE}/entity"
ITEMS = f"{BASE}/compliance-items"


def _entity(**kw):
    body = {
        "jurisdiction": "NG",
        "entity_type": "private_limited",
        "name": "Kolo Technologies Ltd",
        "reg_no": "RC 1234567",
        "formed_on": "2025-03-14",
    }
    body.update(kw)
    return body


# --- entity -----------------------------------------------------------------------------------


def test_entity_is_null_until_saved_and_carries_the_option_lists(client, db):
    _u, _s, h = _member(db)
    r = client.get(ENTITY, headers=h)
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["entity"] is None
    assert {"code": "NG", "name": "Nigeria"} in data["options"]["jurisdictions"]
    assert any(t["code"] == "private_limited" for t in data["options"]["entity_types"])


def test_put_entity_creates_then_replaces(client, db):
    _u, _s, h = _member(db)
    first = client.put(ENTITY, json=_entity(), headers=h)
    assert first.status_code == 200, first.text
    e = first.json()["data"]["entity"]
    assert e["name"] == "Kolo Technologies Ltd"
    assert e["jurisdiction_name"] == "Nigeria"
    assert e["entity_type_label"] == "Private limited company"
    assert e["formed_on"] == "2025-03-14"

    # PUT is the whole card: the omitted optional fields are cleared.
    second = client.put(
        ENTITY,
        json={"jurisdiction": "US-DE", "entity_type": "c_corp", "name": "Kolo Inc"},
        headers=h,
    )
    e = second.json()["data"]["entity"]
    assert e["jurisdiction"] == "US-DE" and e["reg_no"] is None and e["formed_on"] is None
    assert client.get(ENTITY, headers=h).json()["data"]["entity"]["name"] == "Kolo Inc"


@pytest.mark.parametrize(
    "body,field",
    [
        (_entity(jurisdiction="FR"), "jurisdiction"),
        (_entity(entity_type="cooperative"), "entity_type"),
        (
            _entity(formed_on=(datetime.now(UTC).date() + timedelta(days=2)).isoformat()),
            "formed_on",
        ),
    ],
)
def test_put_entity_refuses_bad_values_as_422(client, db, body, field):
    _u, _s, h = _member(db)
    r = client.put(ENTITY, json=body, headers=h)
    assert r.status_code == 422, r.text
    assert r.json()["error"]["field_errors"][0]["field"] == field


@pytest.mark.parametrize(
    "body", [{}, _entity(name="   "), _entity(name=None), _entity(formed_on="x")]
)
def test_put_entity_shape_errors_are_422(client, db, body):
    _u, _s, h = _member(db)
    assert client.put(ENTITY, json=body, headers=h).status_code == 422


def test_entity_is_per_workspace(client, db):
    _u1, _s1, h1 = _member(db)
    _u2, _s2, h2 = _member(db)
    client.put(ENTITY, json=_entity(), headers=h1)
    assert client.get(ENTITY, headers=h2).json()["data"]["entity"] is None


def test_entity_roles(client, db):
    _u, s, h = _member(db)
    client.put(ENTITY, json=_entity(), headers=h)
    advisor, _s, ha = _member(db, role=MembershipRole.legal_advisor, startup=s)
    assert (
        client.get(ENTITY, headers=ha).json()["data"]["entity"]["name"] == "Kolo Technologies Ltd"
    )
    assert client.put(ENTITY, json=_entity(), headers=ha).status_code == 403
    for role in FORBIDDEN_ROLES:
        _x, _s, hx = _member(db, role=role, startup=s)
        assert client.get(ENTITY, headers=hx).status_code == 403
        assert client.put(ENTITY, json=_entity(), headers=hx).status_code == 403
    for role in WRITER_ROLES:
        _x, _s, hx = _member(db, role=role, startup=s)
        assert client.put(ENTITY, json=_entity(name="Edited Ltd"), headers=hx).status_code == 200
    assert advisor is not None


def test_entity_feeds_template_auto_fill(client, db):
    from app.db.models.startup import Startup
    from app.services.documents import generator

    u, s, h = _member(db)
    ctx = generator.load_context(db, db.get(Startup, s.id), u.id)
    assert ctx.entity_name is None
    assert generator.resolve_spec("legal.entity_name", ctx) is None
    client.put(ENTITY, json=_entity(), headers=h)
    db.expire_all()
    ctx = generator.load_context(db, db.get(Startup, s.id), u.id)
    assert generator.resolve_spec("legal.entity_name", ctx) == (
        "Kolo Technologies Ltd",
        "legal_entity",
    )
    assert generator.resolve_spec("legal.reg_no", ctx) == ("RC 1234567", "legal_entity")
    assert generator.resolve_spec("legal.jurisdiction", ctx) == ("Nigeria", "legal_entity")


# --- owners -----------------------------------------------------------------------------------


def test_owner_is_set_shown_changed_and_cleared(client, db):
    founder, s, h = _member(db)
    tm, _s, htm = _member(db, role=MembershipRole.team_member, startup=s)
    created = client.post(ITEMS, json=_comp_body(owner_id=str(tm.id)), headers=h)
    assert created.status_code == 200, created.text
    d = created.json()["data"]
    assert d["owner_id"] == str(tm.id)
    assert d["owner"]["id"] == str(tm.id) and d["owner"]["active"] is True
    assert d["links"] == []

    swapped = client.patch(f"{ITEMS}/{d['id']}", json={"owner_id": str(founder.id)}, headers=h)
    assert swapped.json()["data"]["owner_id"] == str(founder.id)

    # An edit that does not mention the owner leaves it alone.
    kept = client.patch(f"{ITEMS}/{d['id']}", json={"title": "VAT return"}, headers=h)
    assert kept.json()["data"]["owner_id"] == str(founder.id)

    cleared = client.patch(f"{ITEMS}/{d['id']}", json={"owner_id": None}, headers=htm)
    assert cleared.json()["data"]["owner_id"] is None and cleared.json()["data"]["owner"] is None


def test_unowned_item_reads_null(client, db):
    _u, _s, h = _member(db)
    d = client.post(ITEMS, json=_comp_body(), headers=h).json()["data"]
    assert d["owner_id"] is None and d["owner"] is None and d["links"] == []


@pytest.mark.parametrize(
    "role",
    [MembershipRole.legal_advisor, MembershipRole.mentor, MembershipRole.investor],
)
def test_owner_must_be_a_founder_or_team_member(client, db, role):
    _u, s, h = _member(db)
    other, _s, _h = _member(db, role=role, startup=s)
    r = client.post(ITEMS, json=_comp_body(owner_id=str(other.id)), headers=h)
    assert r.status_code == 422, r.text
    assert r.json()["error"]["field_errors"][0]["field"] == "owner_id"


def test_owner_foreign_unknown_or_removed_is_422(client, db):
    _u, s, h = _member(db)
    stranger, _s2, _h2 = _member(db)
    assert (
        client.post(ITEMS, json=_comp_body(owner_id=str(stranger.id)), headers=h).status_code == 422
    )
    assert (
        client.post(ITEMS, json=_comp_body(owner_id=str(uuid.uuid4())), headers=h).status_code
        == 422
    )
    tm, _s, _h = _member(db, role=MembershipRole.team_member, startup=s)
    db.query(Membership).filter_by(user_id=tm.id, startup_id=s.id).update(
        {"status": MembershipStatus.suspended}
    )
    db.flush()
    assert client.post(ITEMS, json=_comp_body(owner_id=str(tm.id)), headers=h).status_code == 422


def test_an_owner_who_left_reads_inactive_and_does_not_block_other_edits(client, db):
    _u, s, h = _member(db)
    tm, _s, _h = _member(db, role=MembershipRole.team_member, startup=s)
    d = client.post(ITEMS, json=_comp_body(owner_id=str(tm.id)), headers=h).json()["data"]
    db.query(Membership).filter_by(user_id=tm.id, startup_id=s.id).update(
        {"status": MembershipStatus.suspended}
    )
    db.flush()
    got = client.get(f"{ITEMS}/{d['id']}", headers=h).json()["data"]
    assert got["owner"]["active"] is False
    # Re-sending the same (now invalid) owner with an unrelated edit is not refused.
    r = client.patch(f"{ITEMS}/{d['id']}", json={"owner_id": str(tm.id), "title": "X"}, headers=h)
    assert r.status_code == 200, r.text


def test_list_filters_by_owner(client, db):
    founder, s, h = _member(db)
    tm, _s, _h = _member(db, role=MembershipRole.team_member, startup=s)
    a = client.post(ITEMS, json=_comp_body(title="A", owner_id=str(tm.id)), headers=h).json()[
        "data"
    ]
    client.post(ITEMS, json=_comp_body(title="B", owner_id=str(founder.id)), headers=h)
    client.post(ITEMS, json=_comp_body(title="C"), headers=h)
    r = client.get(ITEMS, params={"owner_id": str(tm.id)}, headers=h)
    assert [i["id"] for i in r.json()["data"]["compliance_items"]] == [a["id"]]
    assert client.get(ITEMS, params={"owner_id": "nope"}, headers=h).status_code == 422


def test_a_recurring_series_keeps_its_owner(client, db):
    _u, s, h = _member(db)
    tm, _s, _h = _member(db, role=MembershipRole.team_member, startup=s)
    d = client.post(
        ITEMS,
        json=_comp_body(due_on=_in_days(10), recurrence="monthly", owner_id=str(tm.id)),
        headers=h,
    ).json()["data"]
    client.patch(f"{ITEMS}/{d['id']}", json={"status": "done"}, headers=h)
    nxt = db.query(ComplianceItem).filter_by(previous_item_id=uuid.UUID(d["id"])).one()
    assert nxt.owner_id == tm.id


def test_owner_can_be_set_on_a_item_in_another_workspace_never(client, db):
    _u1, _s1, h1 = _member(db)
    _u2, _s2, h2 = _member(db)
    d = client.post(ITEMS, json=_comp_body(), headers=h1).json()["data"]
    assert (
        client.patch(f"{ITEMS}/{d['id']}", json={"owner_id": None}, headers=h2).status_code == 404
    )


# --- owner notifications ----------------------------------------------------------------------


def _assigned(db):
    return db.query(Notification).filter_by(type="legal.compliance.assigned").all()


def test_assigning_notifies_only_the_new_owner(client, db):
    registry.register()
    founder, s, h = _member(db)
    tm, _s, _h = _member(db, role=MembershipRole.team_member, startup=s)
    d = client.post(ITEMS, json=_comp_body(title="CAC annual return"), headers=h).json()["data"]
    assert _assigned(db) == []
    client.patch(f"{ITEMS}/{d['id']}", json={"owner_id": str(tm.id)}, headers=h)
    notes = _assigned(db)
    assert [n.user_id for n in notes] == [tm.id]
    assert "CAC annual return" in notes[0].title

    # The same owner again is not news; assigning yourself is not news either.
    client.patch(f"{ITEMS}/{d['id']}", json={"owner_id": str(tm.id)}, headers=h)
    client.patch(f"{ITEMS}/{d['id']}", json={"owner_id": str(founder.id)}, headers=h)
    assert len(_assigned(db)) == 1


def test_creating_with_an_owner_notifies_them(client, db):
    registry.register()
    _f, s, h = _member(db)
    tm, _s, _h = _member(db, role=MembershipRole.team_member, startup=s)
    client.post(ITEMS, json=_comp_body(owner_id=str(tm.id)), headers=h)
    assert [n.user_id for n in _assigned(db)] == [tm.id]


def test_reminders_reach_the_owner_and_carry_owner_id(client, db):
    from app.platform.events import event_bus

    registry.register()
    founder, s, h = _member(db)
    tm, _s, _h = _member(db, role=MembershipRole.team_member, startup=s)
    event_bus.publish(
        db,
        "legal.compliance.overdue",
        {
            "startup_id": str(s.id),
            "title": "VAT",
            "due_on": _in_days(-3),
            "days_out": -3,
            "owner_id": str(tm.id),
        },
    )
    db.flush()
    got = {n.user_id: n for n in db.query(Notification).filter_by(type="legal.compliance.overdue")}
    assert tm.id in got and founder.id in got
    assert got[tm.id].data["owner_id"] == str(tm.id)


# --- links ------------------------------------------------------------------------------------


def test_link_a_document_and_a_file_then_remove(client, db):
    _u, s, h = _member(db)
    item = client.post(ITEMS, json=_comp_body(), headers=h).json()["data"]
    doc, file = _doc(db, s, "CAC receipt"), _file(db, s, filename="form-cac-7.pdf")

    r = client.post(f"{ITEMS}/{item['id']}/links", json={"document_id": str(doc.id)}, headers=h)
    assert r.status_code == 200, r.text
    r = client.post(f"{ITEMS}/{item['id']}/links", json={"file_id": str(file.id)}, headers=h)
    # The test shares one transaction, so both rows have one created_at: compare as a set.
    links = sorted(r.json()["data"]["links"], key=lambda lk: lk["kind"])
    assert [(lk["kind"], lk["name"]) for lk in links] == [
        ("document", "CAC receipt"),
        ("file", "form-cac-7.pdf"),
    ]
    assert links[0]["trashed"] is False

    # It is on the list and on the single read too.
    listed = client.get(ITEMS, headers=h).json()["data"]["compliance_items"][0]
    assert len(listed["links"]) == 2

    gone = client.delete(f"{ITEMS}/{item['id']}/links/{links[0]['id']}", headers=h)
    assert gone.status_code == 200
    assert [lk["kind"] for lk in gone.json()["data"]["links"]] == ["file"]
    assert (
        client.delete(f"{ITEMS}/{item['id']}/links/{links[0]['id']}", headers=h).status_code == 404
    )


def test_linking_the_same_document_twice_is_a_no_op(client, db):
    _u, s, h = _member(db)
    item = client.post(ITEMS, json=_comp_body(), headers=h).json()["data"]
    doc = _doc(db, s)
    for _ in range(2):
        r = client.post(f"{ITEMS}/{item['id']}/links", json={"document_id": str(doc.id)}, headers=h)
        assert r.status_code == 200
    assert db.query(ComplianceItemLink).count() == 1


@pytest.mark.parametrize(
    "body",
    [{}, {"document_id": str(uuid.uuid4()), "file_id": str(uuid.uuid4())}, {"document_id": "x"}],
)
def test_link_body_needs_exactly_one_id(client, db, body):
    _u, _s, h = _member(db)
    item = client.post(ITEMS, json=_comp_body(), headers=h).json()["data"]
    assert client.post(f"{ITEMS}/{item['id']}/links", json=body, headers=h).status_code == 422


def test_link_to_a_foreign_trashed_or_unknown_target_is_404(client, db):
    _u, s, h = _member(db)
    _u2, s2, _h2 = _member(db)
    item = client.post(ITEMS, json=_comp_body(), headers=h).json()["data"]
    foreign, trashed = _doc(db, s2), _doc(db, s)
    trashed.trashed_at = datetime.now(UTC)
    db.flush()
    for body in (
        {"document_id": str(foreign.id)},
        {"document_id": str(trashed.id)},
        {"document_id": str(uuid.uuid4())},
        {"file_id": str(_file(db, s2).id)},
    ):
        assert client.post(f"{ITEMS}/{item['id']}/links", json=body, headers=h).status_code == 404


def test_a_trashed_document_stays_linked_and_reads_trashed(client, db):
    _u, s, h = _member(db)
    item = client.post(ITEMS, json=_comp_body(), headers=h).json()["data"]
    doc = _doc(db, s)
    client.post(f"{ITEMS}/{item['id']}/links", json={"document_id": str(doc.id)}, headers=h)
    doc.trashed_at = datetime.now(UTC)
    db.flush()
    link = client.get(f"{ITEMS}/{item['id']}", headers=h).json()["data"]["links"][0]
    assert link["trashed"] is True


def test_hard_deleting_a_document_or_the_item_drops_the_link(client, db):
    _u, s, h = _member(db)
    item = client.post(ITEMS, json=_comp_body(), headers=h).json()["data"]
    doc = _doc(db, s)
    client.post(f"{ITEMS}/{item['id']}/links", json={"document_id": str(doc.id)}, headers=h)
    db.delete(db.get(Document, doc.id))
    db.flush()
    assert db.query(ComplianceItemLink).count() == 0
    doc2 = _doc(db, s)
    client.post(f"{ITEMS}/{item['id']}/links", json={"document_id": str(doc2.id)}, headers=h)
    client.delete(f"{ITEMS}/{item['id']}", headers=h)
    assert db.query(ComplianceItemLink).count() == 0


def test_link_routes_are_workspace_scoped_and_role_gated(client, db):
    _u, s, h = _member(db)
    item = client.post(ITEMS, json=_comp_body(), headers=h).json()["data"]
    doc = _doc(db, s)
    link = client.post(
        f"{ITEMS}/{item['id']}/links", json={"document_id": str(doc.id)}, headers=h
    ).json()["data"]["links"][0]

    _u2, _s2, h2 = _member(db)
    assert (
        client.post(
            f"{ITEMS}/{item['id']}/links", json={"document_id": str(doc.id)}, headers=h2
        ).status_code
        == 404
    )
    assert client.delete(f"{ITEMS}/{item['id']}/links/{link['id']}", headers=h2).status_code == 404

    _a, _s, ha = _member(db, role=MembershipRole.legal_advisor, startup=s)
    assert (
        client.post(
            f"{ITEMS}/{item['id']}/links", json={"document_id": str(doc.id)}, headers=ha
        ).status_code
        == 403
    )
    assert client.delete(f"{ITEMS}/{item['id']}/links/{link['id']}", headers=ha).status_code == 403
    for role in FORBIDDEN_ROLES:
        _x, _s, hx = _member(db, role=role, startup=s)
        assert (
            client.post(
                f"{ITEMS}/{item['id']}/links", json={"document_id": str(doc.id)}, headers=hx
            ).status_code
            == 403
        )


def test_a_legal_advisor_sees_that_a_link_exists_but_not_what_it_is(client, db):
    _u, s, h = _member(db)
    item = client.post(ITEMS, json=_comp_body(), headers=h).json()["data"]
    doc = _doc(db, s, "Shareholder agreement")
    client.post(f"{ITEMS}/{item['id']}/links", json={"document_id": str(doc.id)}, headers=h)
    _a, _s, ha = _member(db, role=MembershipRole.legal_advisor, startup=s)
    for r in (
        client.get(f"{ITEMS}/{item['id']}", headers=ha).json()["data"],
        client.get(ITEMS, headers=ha).json()["data"]["compliance_items"][0],
    ):
        lk = r["links"][0]
        assert lk["kind"] == "document"
        assert lk["name"] is None and lk["document_id"] is None and lk["file_id"] is None


def test_the_contract_review_prompt_uses_the_entity_jurisdiction(client, db):
    from app.services.legal import contract_review

    _u, s, h = _member(db)
    assert contract_review._jurisdiction(db, s.id) == "an unknown jurisdiction"
    client.put(ENTITY, json=_entity(jurisdiction="US-DE", entity_type="c_corp"), headers=h)
    db.expire_all()
    assert contract_review._jurisdiction(db, s.id) == "Delaware, USA"


def test_a_concurrent_first_entity_save_is_a_replace_not_a_500(client, db, monkeypatch):
    from app.services.legal import entity as entity_svc

    _u, _s, h = _member(db)
    client.put(ENTITY, json=_entity(name="Winner Ltd"), headers=h)
    # The loser looked, saw nothing, and only then did the winner's row appear.
    real = entity_svc.get_entity
    calls = {"n": 0}

    def blind_once(db_, startup_id):
        calls["n"] += 1
        return None if calls["n"] == 1 else real(db_, startup_id)

    monkeypatch.setattr(entity_svc, "get_entity", blind_once)
    r = client.put(ENTITY, json=_entity(name="Loser Ltd"), headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["data"]["entity"]["name"] == "Loser Ltd"
    assert db.query(LegalEntity).count() == 1


def test_a_concurrent_identical_link_returns_the_existing_one(client, db, monkeypatch):
    _u, s, h = _member(db)
    item = client.post(ITEMS, json=_comp_body(), headers=h).json()["data"]
    doc = _doc(db, s)
    client.post(f"{ITEMS}/{item['id']}/links", json={"document_id": str(doc.id)}, headers=h)
    # Make the pre-insert existence check miss, as it would when the twin commits in between.
    real_first = Query.first
    seen = {"n": 0}

    def miss_the_existence_check(self):
        if "compliance_item_links" in str(self) and seen["n"] == 0:
            seen["n"] += 1
            return None
        return real_first(self)

    monkeypatch.setattr(Query, "first", miss_the_existence_check)
    r = client.post(f"{ITEMS}/{item['id']}/links", json={"document_id": str(doc.id)}, headers=h)
    assert r.status_code == 200, r.text
    assert len(r.json()["data"]["links"]) == 1
    assert db.query(ComplianceItemLink).count() == 1
