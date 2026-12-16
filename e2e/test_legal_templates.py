"""Live Legal slice 3, L3-A journey: the contract template catalogue (PRD 13.2).

A founder onboards, reads the grouped catalogue, opens a template before and after ticking a
Formation step (which is where `governing_law` comes from), and hits the 404s. A legal advisor
reads the catalogue; a mentor is 403; a second workspace and a missing token are refused.

The D-LEG-20 gate is the server's `LEGAL_DRAFT_TEMPLATES_VISIBLE`. This process must see the same
value as the server, so the journey asserts whichever side it is on: `scripts/e2e_run.sh` turns it
on, and a run with it off proves the drafts are hidden. Captures carry `flag_on` / `flag_off` in
their names where the answer depends on it.

Every response is captured, with its status, to `e2e/_captures/legal-templates/*.json`: the
verbatim source for `docs/fe-integration-guide-legal-templates.md`.
"""

import os

import httpx
import pytest

BASE = "/api/v1/legal/templates"
GROUP = "legal-templates"
DRAFTS_ON = os.environ.get("LEGAL_DRAFT_TEMPLATES_VISIBLE", "").lower() == "true"
SUFFIX = "flag_on" if DRAFTS_ON else "flag_off"


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _workspace(c: httpx.Client, make_verified_user, *, name: str) -> dict:
    u = make_verified_user(c)
    access = c.post("/api/v1/auth/login", json=u).json()["data"]["access_token"]
    auth = _auth(access)
    c.get("/api/v1/onboarding/state", headers=auth)
    for body in (
        {"step": 1, "full_name": "Ada Founder"},
        {"step": 2, "name": name},
        {"step": 3, "industry": "Fintech", "business_model": "b2b", "stage": "validation"},
        {"step": 4, "goals": ["Get first customers"]},
    ):
        c.patch("/api/v1/onboarding/state", headers=auth, json=body)
    done = c.post("/api/v1/onboarding/complete", headers=auth)
    assert done.status_code == 200, done.text
    me = c.get("/api/v1/auth/me", headers=auth).json()["data"]
    return {**auth, "X-Workspace-Id": me["active_workspace_id"]}


def _join(c, wh, role, unique_email, mailbox) -> dict:
    email = unique_email(role)
    r = c.post(
        "/api/v1/team/invitations", headers=wh, json={"invites": [{"email": email, "role": role}]}
    )
    assert r.status_code == 200, r.text
    token = mailbox.latest_token_for(email, subject_contains="invited")
    pw = "Member-" + email.split("@")[0][-8:] + "-9"
    c.post("/api/v1/auth/signup", json={"email": email, "password": pw})
    c.post(
        "/api/v1/auth/verify",
        json={"token": mailbox.latest_token_for(email, subject_contains="Verify")},
    )
    access = c.post("/api/v1/auth/login", json={"email": email, "password": pw}).json()["data"][
        "access_token"
    ]
    auth = _auth(access)
    acc = c.post("/api/v1/invitations/accept", headers=auth, json={"token": token})
    assert acc.status_code == 200, acc.text
    return {**auth, "X-Workspace-Id": wh["X-Workspace-Id"]}


@pytest.mark.critical
def test_legal_templates_journey(base_url, make_verified_user, unique_email, mailbox, capture_json):
    def get(path: str, headers: dict, name: str, status: int) -> dict:
        r = c.get(path, headers=headers)
        assert r.status_code == status, r.text
        capture_json(GROUP, name, {"status": r.status_code, "body": r.json()})
        return r.json()

    with httpx.Client(base_url=base_url, timeout=20.0) as c:
        wh = _workspace(c, make_verified_user, name="Cofoundaz Legal Slice 3")
        advisor = _join(c, wh, "legal_advisor", unique_email, mailbox)
        mentor = _join(c, wh, "mentor", unique_email, mailbox)

        data = get(BASE, wh, f"list_{SUFFIX}", 200)["data"]
        keys = {t["key"] for g in data["groups"] for t in g["templates"]}
        assert {"nda", "contractor_agreement", "safe"} <= keys
        assert "founder_agreement" not in keys
        assert ("mutual_nda" in keys) is DRAFTS_ON
        get(BASE, advisor, f"list_legal_advisor_{SUFFIX}", 200)

        before = get(f"{BASE}/nda", wh, "detail_nda_no_formation", 200)["data"]
        law = next(f for f in before["form"]["fields"] if f["key"] == "governing_law")
        assert law["state"] == "empty"
        tick = c.patch(
            "/api/v1/legal/formation/steps/reserve_name",
            headers=wh,
            json={"jurisdiction": "NG", "completed": True},
        )
        assert tick.status_code == 200, tick.text
        after = get(f"{BASE}/nda", wh, "detail_nda_after_formation", 200)["data"]
        law = next(f for f in after["form"]["fields"] if f["key"] == "governing_law")
        assert law["value"] == "Nigeria" and law["source"] == "formation"
        get(f"{BASE}/safe", advisor, "detail_safe_legal_advisor", 200)
        get(f"{BASE}/mutual_nda", wh, f"detail_mutual_nda_{SUFFIX}", 200 if DRAFTS_ON else 404)

        get(f"{BASE}/nope", wh, "detail_unknown_404", 404)
        get(f"{BASE}/founder_agreement", wh, "detail_founder_agreement_404", 404)
        get(f"{BASE}/business_plan", wh, "detail_business_template_404", 404)
        get(BASE, mentor, "list_mentor_403", 403)
        get(f"{BASE}/nda", mentor, "detail_mentor_403", 403)
        get(BASE, {"X-Workspace-Id": wh["X-Workspace-Id"]}, "list_no_token_401", 401)
        other = _workspace(c, make_verified_user, name="Another Company")
        get(
            BASE,
            {**other, "X-Workspace-Id": wh["X-Workspace-Id"]},
            "list_foreign_workspace_403",
            403,
        )

        # The same registry, seen from Documents (D-LEG-21).
        docs = get("/api/v1/document-templates", wh, f"documents_catalog_{SUFFIX}", 200)["data"]
        legal = {t["key"] for t in docs["templates"] if t["category"] == "Legal"}
        assert "founder_agreement" in legal and ("mutual_nda" in legal) is DRAFTS_ON
        made = c.post(
            "/api/v1/documents/templates/mutual_nda/instantiate",
            headers=wh,
            json={"values": {"party_b": "Acme Ltd", "purpose": "a pilot"}},
        )
        assert made.status_code == (201 if DRAFTS_ON else 404), made.text
        capture_json(
            GROUP,
            f"documents_instantiate_mutual_nda_{SUFFIX}",
            {"status": made.status_code, "body": made.json()},
        )
