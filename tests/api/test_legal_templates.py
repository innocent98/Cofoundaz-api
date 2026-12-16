"""Legal slice 3, L3-A: the template catalogue (``/api/v1/legal/templates``)."""

from datetime import UTC, datetime

import pytest

from app.core.config import settings
from app.db.models.enums import LEGAL_ROLES, MembershipRole
from app.db.models.legal import LegalFormationProgress
from app.services.documents.template_defs import DISCLAIMER
from tests.documents_helpers import headers, team

BASE = "/api/v1/legal/templates"
READERS = sorted(LEGAL_ROLES, key=lambda r: r.value)
DENIED = sorted(set(MembershipRole) - LEGAL_ROLES, key=lambda r: r.value)
FUNDRAISING_NOTE = "Standard instruments only. Anything negotiated belongs with a lawyer."


@pytest.fixture
def ws(db):
    startup, users = team(db)
    db.flush()
    return startup, users, {r: headers(u, startup) for r, u in users.items()}


@pytest.fixture
def drafts_on(monkeypatch):
    monkeypatch.setattr(settings, "LEGAL_DRAFT_TEMPLATES_VISIBLE", True)


@pytest.fixture
def drafts_off(monkeypatch):
    monkeypatch.setattr(settings, "LEGAL_DRAFT_TEMPLATES_VISIBLE", False)


def _get(client, h, path=""):
    return client.get(f"{BASE}{path}", headers=h)


def _keys(data):
    return {g["key"]: [t["key"] for t in g["templates"]] for g in data["groups"]}


@pytest.mark.parametrize("role", READERS)
def test_readers_get_the_grouped_catalogue(client, ws, drafts_on, role):
    r = _get(client, ws[2][role])
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["disclaimer"] == DISCLAIMER
    assert _keys(data) == {
        "ndas": ["nda", "mutual_nda"],
        "employment": ["contractor_agreement", "employment_offer"],
        "fundraising": ["safe", "convertible_note"],
        "commercial": ["services_agreement"],
        "ip_assignment": ["founder_ip_assignment", "contractor_ip_assignment"],
    }
    assert [g["label"] for g in data["groups"]] == [
        "NDAs",
        "Employment & Contractors",
        "Fundraising",
        "Commercial",
        "IP Assignment",
    ]
    notes = {g["key"]: g["note"] for g in data["groups"]}
    assert notes.pop("fundraising") == FUNDRAISING_NOTE
    assert set(notes.values()) == {None}
    safe = data["groups"][2]["templates"][0]
    assert safe == {
        "key": "safe",
        "name": "SAFE (Simple Agreement for Future Equity)",
        "one_liner": "A plain-language SAFE-style agreement for an early investment.",
        "jurisdictions": ["GENERAL"],
        "review_status": "draft",
    }


def test_without_the_flag_only_the_live_templates_and_their_groups_are_listed(
    client, ws, drafts_off
):
    data = _get(client, ws[2][MembershipRole.founder]).json()["data"]
    assert _keys(data) == {
        "ndas": ["nda"],
        "employment": ["contractor_agreement"],
        "fundraising": ["safe"],
    }


@pytest.mark.parametrize("role", DENIED)
@pytest.mark.parametrize("path", ["", "/nda"])
def test_other_roles_are_403(client, ws, role, path):
    assert _get(client, ws[2][role], path).status_code == 403


@pytest.mark.parametrize("path", ["", "/nda"])
def test_no_token_is_401_and_a_foreign_workspace_is_403(client, db, ws, path):
    assert client.get(f"{BASE}{path}").status_code in (401, 422)
    other, others = team(db)
    stranger = headers(others[MembershipRole.founder], ws[0])
    assert _get(client, stranger, path).status_code == 403


@pytest.mark.parametrize("role", READERS)
def test_detail_returns_the_template_and_its_form(client, ws, drafts_off, role):
    r = _get(client, ws[2][role], "/nda")
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["key"] == "nda" and data["group"] == "ndas" and data["kind"] == "nda"
    assert data["jurisdictions"] == ["NG", "US-DE"] and data["review_status"] == "draft"
    assert data["disclaimer"] == DISCLAIMER
    assert data["sections"][0] == "Parties"
    fields = {f["key"]: f for f in data["form"]["fields"]}
    assert fields["disclosing_party"]["value"] == ws[0].name
    assert fields["disclosing_party"]["source"] == "profile"
    assert fields["governing_law"]["value"] == "" and fields["governing_law"]["required"]
    assert "governing_law" in data["form"]["unfilled_required"]


def test_governing_law_fills_from_the_last_used_formation_jurisdiction(client, db, ws):
    startup, users, heads = ws
    for jurisdiction, step, day in (("NG", "tax_id", 1), ("US-DE", "ein", 2)):
        db.add(
            LegalFormationProgress(
                startup_id=startup.id,
                jurisdiction=jurisdiction,
                step_key=step,
                completed_at=datetime(2026, 1, day, tzinfo=UTC),
                completed_by=users[MembershipRole.founder].id,
            )
        )
    db.flush()
    data = _get(client, heads[MembershipRole.founder], "/nda").json()["data"]
    law = next(f for f in data["form"]["fields"] if f["key"] == "governing_law")
    assert law["value"] == "the State of Delaware, USA"
    assert law["source"] == "formation"


@pytest.mark.parametrize(
    "key", ["nope", "business_plan", "founder_agreement", "mutual_nda", "services_agreement"]
)
def test_detail_404s(client, ws, drafts_off, key):
    r = _get(client, ws[2][MembershipRole.founder], f"/{key}")
    assert r.status_code == 404, r.text
    assert r.json()["error"]["code"] == "NOT_FOUND"


def test_detail_serves_a_new_draft_when_the_flag_is_on(client, ws, drafts_on):
    r = _get(client, ws[2][MembershipRole.founder], "/mutual_nda")
    assert r.status_code == 200, r.text


def test_documents_cannot_reach_a_hidden_draft(client, ws, drafts_off):
    h = ws[2][MembershipRole.founder]
    assert client.get("/api/v1/document-templates/mutual_nda", headers=h).status_code == 404
    r = client.post("/api/v1/documents/templates/mutual_nda/instantiate", json={}, headers=h)
    assert r.status_code == 404, r.text
    r = client.post("/api/v1/documents", json={"template_key": "mutual_nda"}, headers=h)
    assert r.status_code == 404, r.text


def test_documents_can_instantiate_a_draft_when_the_flag_is_on(client, ws, drafts_on):
    r = client.post(
        "/api/v1/documents/templates/convertible_note/instantiate",
        json={"values": {"principal": "NGN 5,000,000"}},
        headers=ws[2][MembershipRole.founder],
    )
    assert r.status_code == 201, r.text
    doc = r.json()["data"]["document"]
    assert doc["kind"] == "convertible_note" and doc["disclaimer"] == DISCLAIMER
