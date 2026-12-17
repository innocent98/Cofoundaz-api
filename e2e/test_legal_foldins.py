"""Live Legal slice 3 journey, API L3-D: the entity card and compliance owners and linked docs.

`test_legal_foldins_journey`: a founder onboards, brings in a team member, a legal advisor and a
mentor, uploads a PDF and creates a document through Documents' own routes. Then:

  * entity card (D-LEG-31): empty read with the option lists, save, replace (omitted fields clear),
    every refusal (unsupported jurisdiction, unknown type, future date, blank name), roles;
  * owners (D-LEG-32): create an item with an owner, change it, clear it, filter the calendar by
    owner, every refusal (advisor as owner, stranger, unknown id), the owner's notification in
    `GET /notifications`, and a removed owner reading `active: false`;
  * linked docs: attach a document and a file, read them on the item and the list, a repeat is a
    no-op, every refusal, the legal advisor's reduced view, remove.

Nothing here is canned or set from the database: every state comes from a real route.

Every response body goes to `e2e/_captures/legal_foldins/*.json`, the verbatim source of
`docs/fe-integration-guide-legal-entity-compliance-owners.md`. File names carry the HTTP status.
"""

import io
import uuid
from datetime import UTC, datetime, timedelta

import httpx

L = "/api/v1/legal"
G = "legal_foldins"
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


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


def _ok(r: httpx.Response, status: int) -> dict:
    assert r.status_code == status, f"{r.status_code}: {r.text}"
    return r.json()


def test_legal_foldins_journey(base_url, make_verified_user, unique_email, mailbox, capture):
    with httpx.Client(base_url=base_url, timeout=20.0) as c:
        fh = _workspace(c, make_verified_user, "Placeholder Startup")
        tmh, tm_id = _join(c, fh, "team_member", unique_email, mailbox)
        lah, la_id = _join(c, fh, "legal_advisor", unique_email, mailbox)
        mh, mentor_id = _join(c, fh, "mentor", unique_email, mailbox)
        me = c.get("/api/v1/auth/me", headers=fh).json()["data"]
        founder_id = me["user"]["id"]
        other = _workspace(c, make_verified_user, "Another Startup")

        # ---------------------------------------------------------------- entity card
        r = c.get(f"{L}/entity", headers=fh)
        capture(G, "entity_get_empty_200", r)
        assert _ok(r, 200)["data"]["entity"] is None

        body = {
            "jurisdiction": "NG",
            "entity_type": "private_limited",
            "name": "Placeholder Startup Ltd",
            "reg_no": "RC 0000000",
            "formed_on": "2025-03-14",
        }
        r = c.put(f"{L}/entity", headers=fh, json=body)
        capture(G, "entity_put_200", r)
        assert _ok(r, 200)["data"]["entity"]["name"] == "Placeholder Startup Ltd"

        r = c.get(f"{L}/entity", headers=fh)
        capture(G, "entity_get_200", r)

        r = c.put(
            f"{L}/entity",
            headers=fh,
            json={"jurisdiction": "US-DE", "entity_type": "c_corp", "name": "Placeholder Inc"},
        )
        capture(G, "entity_put_replace_clears_optional_200", r)
        assert _ok(r, 200)["data"]["entity"]["reg_no"] is None
        c.put(f"{L}/entity", headers=fh, json=body)

        future = (datetime.now(UTC).date() + timedelta(days=30)).isoformat()
        for name, patch in (
            ("entity_put_bad_jurisdiction_422", {"jurisdiction": "FR"}),
            ("entity_put_bad_type_422", {"entity_type": "cooperative"}),
            ("entity_put_future_date_422", {"formed_on": future}),
            ("entity_put_blank_name_422", {"name": "   "}),
            ("entity_put_bad_date_shape_422", {"formed_on": "last year"}),
        ):
            r = c.put(f"{L}/entity", headers=fh, json={**body, **patch})
            capture(G, name, r)
            assert r.status_code == 422, r.text
        r = c.put(f"{L}/entity", headers=fh, json={})
        capture(G, "entity_put_empty_body_422", r)
        assert r.status_code == 422

        r = c.put(f"{L}/entity", headers=tmh, json={**body, "name": "Edited By Team Ltd"})
        assert _ok(r, 200)["data"]["entity"]["name"] == "Edited By Team Ltd"
        c.put(f"{L}/entity", headers=fh, json=body)
        r = c.get(f"{L}/entity", headers=lah)
        capture(G, "entity_get_legal_advisor_200", r)
        assert _ok(r, 200)["data"]["entity"]["name"] == "Placeholder Startup Ltd"
        r = c.put(f"{L}/entity", headers=lah, json=body)
        capture(G, "entity_put_legal_advisor_403", r)
        assert r.status_code == 403
        r = c.get(f"{L}/entity", headers=mh)
        capture(G, "entity_get_mentor_403", r)
        assert r.status_code == 403
        r = c.get(f"{L}/entity", headers=other)
        assert _ok(r, 200)["data"]["entity"] is None  # another workspace sees its own, empty card

        # ---------------------------------------------------------------- owners
        due = (datetime.now(UTC).date() + timedelta(days=20)).isoformat()
        item = {"title": "CAC annual return", "authority": "CAC", "due_on": due}
        r = c.post(f"{L}/compliance-items", headers=fh, json=item)
        capture(G, "item_create_unowned_200", r)
        unowned = _ok(r, 200)["data"]
        assert unowned["owner"] is None and unowned["links"] == []

        r = c.post(f"{L}/compliance-items", headers=fh, json={**item, "owner_id": tm_id})
        capture(G, "item_create_with_owner_200", r)
        owned = _ok(r, 200)["data"]
        assert owned["owner"]["id"] == tm_id and owned["owner"]["active"] is True

        # The new owner is told, the assigner is not.
        notes = c.get("/api/v1/notifications", headers=tmh).json()
        capture_body = httpx.Response(200, json=notes)
        capture(G, "notifications_owner_200", capture_body)
        assigned = [
            n for n in notes["data"]["notifications"] if n["type"] == "legal.compliance.assigned"
        ]
        assert len(assigned) == 1, notes
        mine = c.get("/api/v1/notifications", headers=fh).json()["data"]["notifications"]
        assert not [n for n in mine if n["type"] == "legal.compliance.assigned"]

        r = c.patch(f"{L}/compliance-items/{unowned['id']}", headers=fh, json={"owner_id": tm_id})
        capture(G, "item_assign_owner_200", r)
        assert _ok(r, 200)["data"]["owner_id"] == tm_id
        r = c.patch(
            f"{L}/compliance-items/{unowned['id']}", headers=fh, json={"owner_id": founder_id}
        )
        capture(G, "item_reassign_to_founder_200", r)
        r = c.patch(
            f"{L}/compliance-items/{unowned['id']}", headers=fh, json={"title": "Annual return"}
        )
        assert _ok(r, 200)["data"]["owner_id"] == founder_id  # omitted = unchanged
        r = c.patch(f"{L}/compliance-items/{unowned['id']}", headers=fh, json={"owner_id": None})
        capture(G, "item_clear_owner_200", r)
        assert _ok(r, 200)["data"]["owner"] is None

        for name, who in (
            ("item_owner_legal_advisor_422", la_id),
            ("item_owner_mentor_422", mentor_id),
            ("item_owner_unknown_422", str(uuid.uuid4())),
        ):
            r = c.post(f"{L}/compliance-items", headers=fh, json={**item, "owner_id": who})
            capture(G, name, r)
            assert r.status_code == 422, r.text
        r = c.post(f"{L}/compliance-items", headers=fh, json={**item, "owner_id": "not-a-uuid"})
        capture(G, "item_owner_bad_shape_422", r)
        assert r.status_code == 422

        r = c.get(f"{L}/compliance-items?owner_id={tm_id}", headers=fh)
        capture(G, "list_filter_by_owner_200", r)
        ids = [i["id"] for i in _ok(r, 200)["data"]["compliance_items"]]
        assert ids == [owned["id"]]

        # ---------------------------------------------------------------- linked documents
        r = c.post(
            "/api/v1/documents/files",
            headers=fh,
            files={"file": ("cac-form-7.pdf", io.BytesIO(PDF), "application/pdf")},
            data={"folder": "Legal"},
        )
        file_id = _ok(r, 201)["data"]["id"]
        r = c.post(
            "/api/v1/documents/templates/nda/instantiate",
            headers=fh,
            json={
                "title": "Board resolution",
                "values": {
                    "disclosing_party": "Placeholder Startup Ltd",
                    "receiving_party": "Example Partner Inc",
                    "effective_date": "2026-12-17",
                    "purpose": "an example",
                    "term_years": "2",
                },
            },
        )
        doc_id = _ok(r, 201)["data"]["document"]["id"]

        link_url = f"{L}/compliance-items/{owned['id']}/links"
        r = c.post(link_url, headers=fh, json={"document_id": doc_id})
        capture(G, "link_add_document_200", r)
        assert len(_ok(r, 200)["data"]["links"]) == 1
        r = c.post(link_url, headers=fh, json={"document_id": doc_id})
        capture(G, "link_add_same_document_again_200", r)
        assert len(_ok(r, 200)["data"]["links"]) == 1
        r = c.post(link_url, headers=tmh, json={"file_id": file_id})
        capture(G, "link_add_file_200", r)
        links = _ok(r, 200)["data"]["links"]
        assert {lk["kind"] for lk in links} == {"document", "file"}

        r = c.get(f"{L}/compliance-items/{owned['id']}", headers=fh)
        capture(G, "item_get_with_links_200", r)
        r = c.get(f"{L}/compliance-items", headers=fh)
        capture(G, "list_with_links_200", r)

        for name, body_ in (
            ("link_add_both_ids_422", {"document_id": doc_id, "file_id": file_id}),
            ("link_add_no_id_422", {}),
            ("link_add_unknown_document_404", {"document_id": str(uuid.uuid4())}),
        ):
            r = c.post(link_url, headers=fh, json=body_)
            capture(G, name, r)
            assert r.status_code in (404, 422), r.text
        r = c.post(link_url, headers=other, json={"document_id": doc_id})
        capture(G, "link_add_other_workspace_404", r)
        assert r.status_code == 404
        r = c.post(link_url, headers=lah, json={"document_id": doc_id})
        capture(G, "link_add_legal_advisor_403", r)
        assert r.status_code == 403

        r = c.get(f"{L}/compliance-items/{owned['id']}", headers=lah)
        capture(G, "item_get_legal_advisor_200", r)
        assert _ok(r, 200)["data"]["links"][0]["name"] is None

        first = links[0]["id"]
        r = c.delete(f"{link_url}/{first}", headers=fh)
        capture(G, "link_remove_200", r)
        assert len(_ok(r, 200)["data"]["links"]) == 1
        r = c.delete(f"{link_url}/{first}", headers=fh)
        capture(G, "link_remove_again_404", r)
        assert r.status_code == 404

        # ---------------------------------------------------------------- a removed owner
        r = c.delete(f"/api/v1/team/members/{tm_id}", headers=fh)
        assert r.status_code in (200, 204), r.text
        r = c.get(f"{L}/compliance-items/{owned['id']}", headers=fh)
        capture(G, "item_get_owner_removed_200", r)
        assert _ok(r, 200)["data"]["owner"]["active"] is False
        r = c.post(f"{L}/compliance-items", headers=fh, json={**item, "owner_id": tm_id})
        capture(G, "item_owner_removed_member_422", r)
        assert r.status_code == 422
