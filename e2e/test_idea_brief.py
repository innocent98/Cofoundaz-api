"""Live: Idea Brief (Idea Clarity slice A).

A founder onboards with a placeholder one-liner and notes, invites one member of every other role,
then: the dashboard and Validation overview report `idea_clarity` before any brief exists (pure
reads); the first GET seeds the brief from onboarding; the founder and a team member edit areas and
assumptions; the error paths (409 stale version, 422 unknown area / client-set level / too long,
403 for read-only roles) are walked; versions are listed, read and restored; every read-only role
reads the brief; and a chat reply lists "Your idea brief" among its sources. FAKED: the model
(LLM_PROVIDER=stub), so the chat capture proves the context source, not answer quality. Bodies are
captured to e2e/_captures/idea_brief/ (the source for docs/fe-integration-guide-idea-brief.md).
"""

import httpx

B = "/api/v1/idea-brief"
G = "idea_brief"
ONE_LINER = "Placeholder: an app that helps market traders restock without wasted trips"
NOTES = "Placeholder notes: suppliers rarely confirm stock, so traders travel and come back empty."
CUSTOMER = (
    "Placeholder: fabric traders in a large city market who restock every week and pay "
    "suppliers in cash; the trader pays, not the supplier"
)


def _auth(t: str) -> dict:
    return {"Authorization": f"Bearer {t}"}


def _drain() -> None:
    from app.db.session import SessionLocal
    from app.worker import runner
    from app.worker.handlers import ai as _ai  # noqa: F401  (registers ai.cofounder.reply)

    db = SessionLocal()
    try:
        for _ in range(500):
            if runner.run_once(db) == 0:
                break
    finally:
        db.close()


def _signup_verify_login(c, mailbox, email, password):
    c.post(
        "/api/v1/auth/signup", json={"email": email, "password": password, "accepted_terms": True}
    )
    c.post(
        "/api/v1/auth/verify",
        json={"token": mailbox.latest_token_for(email, subject_contains="Verify")},
    )
    return _auth(
        c.post("/api/v1/auth/login", json={"email": email, "password": password}).json()["data"][
            "access_token"
        ]
    )


def _wh(c, auth):
    me = c.get("/api/v1/auth/me", headers=auth).json()["data"]
    return {**auth, "X-Workspace-Id": me["active_workspace_id"]}


def test_idea_brief_journey(  # noqa: PLR0915 - one journey, read top to bottom
    base_url, make_verified_user, mailbox, unique_email, capture, capture_json
):
    with httpx.Client(base_url=base_url, timeout=30.0) as c:
        u = make_verified_user(c)
        auth = _auth(c.post("/api/v1/auth/login", json=u).json()["data"]["access_token"])
        c.get("/api/v1/onboarding/state", headers=auth)
        c.patch(
            "/api/v1/onboarding/state",
            headers=auth,
            json={"step": 1, "full_name": "Placeholder Founder"},
        )
        c.patch(
            "/api/v1/onboarding/state",
            headers=auth,
            json={"step": 2, "name": "Placeholder Co", "description": ONE_LINER},
        )
        c.patch(
            "/api/v1/onboarding/state",
            headers=auth,
            json={"step": 3, "industry": "Retail", "business_model": "b2b", "stage": "idea"},
        )
        c.patch(
            "/api/v1/onboarding/state",
            headers=auth,
            json={"step": 4, "goals": ["Grow revenue"], "notes": NOTES},
        )
        roles = {
            r: unique_email(r[:4])
            for r in (
                "team_member",
                "mentor",
                "accountant",
                "legal_advisor",
                "business_consultant",
                "investor",
            )
        }
        inv = c.post(
            "/api/v1/onboarding/invites",
            headers=auth,
            json={"invites": [{"email": e, "role": r} for r, e in roles.items()]},
        )
        assert inv.status_code == 200, inv.text
        who = {}
        for role, email in roles.items():
            token = mailbox.latest_token_for(email, subject_contains="invited")
            ra = _signup_verify_login(c, mailbox, email, f"Ib-{role}-{email[:6]}-9")
            r = c.post("/api/v1/invitations/accept", json={"token": token}, headers=ra)
            assert r.status_code == 200, r.text
            who[role] = ra
        assert c.post("/api/v1/onboarding/complete", headers=auth).status_code == 200
        fo = _wh(c, auth)
        ws = {role: _wh(c, a) for role, a in who.items()}

        # --- summaries before any brief exists: pure reads, nothing seeded -------------------
        dash = c.get("/api/v1/dashboard/summary", headers=fo)
        assert dash.status_code == 200
        capture_json(G, "dashboard_idea_clarity_before", dash.json()["data"]["idea_clarity"])
        val = c.get("/api/v1/validation/overview", headers=fo)
        assert val.status_code == 200
        capture(G, "validation_overview_before", val)
        assert val.json()["data"]["idea_clarity"]["has_brief"] is False

        # --- first read seeds from onboarding -----------------------------------------------
        r = c.get(B, headers=fo)
        assert r.status_code == 200, r.text
        capture(G, "get_seeded", r)
        seeded = r.json()["data"]
        assert seeded["version"] == 1
        assert seeded["areas"][0]["text"] == f"{ONE_LINER}\n\n{NOTES}"

        # --- founder edits ------------------------------------------------------------------
        r = c.patch(
            B,
            headers=fo,
            json={
                "version": 1,
                "areas": {
                    "customer": {"text": CUSTOMER},
                    "alternatives": {"text": "Phone calls"},
                },
                "assumptions": [
                    {"statement": "Placeholder: traders will pay a monthly fee", "risk": "high"},
                    {"statement": "Placeholder: suppliers will update stock daily"},
                ],
            },
        )
        assert r.status_code == 200, r.text
        capture(G, "patch_founder", r)
        assert r.json()["data"]["version"] == 2

        # --- error paths --------------------------------------------------------------------
        r = c.patch(B, headers=fo, json={"version": 1, "areas": {"solution": {"text": "x"}}})
        assert r.status_code == 409
        capture(G, "patch_stale_409", r)
        r = c.patch(B, headers=fo, json={"version": 2, "areas": {"pricing": {"text": "x"}}})
        assert r.status_code == 422
        capture(G, "patch_unknown_area_422", r)
        r = c.patch(
            B,
            headers=fo,
            json={"version": 2, "areas": {"solution": {"text": "x", "level": "clear"}}},
        )
        assert r.status_code == 422
        capture(G, "patch_level_field_422", r)
        r = c.patch(B, headers=fo, json={"version": 2, "areas": {"solution": {"text": "x" * 1001}}})
        assert r.status_code == 422
        capture(G, "patch_too_long_422", r)

        # --- team member edits --------------------------------------------------------------
        r = c.patch(
            B,
            headers=ws["team_member"],
            json={"version": 2, "areas": {"solution": {"text": "Placeholder: a stock board"}}},
        )
        assert r.status_code == 200, r.text
        capture(G, "patch_team_member", r)

        # --- versions -----------------------------------------------------------------------
        r = c.get(f"{B}/versions", headers=fo)
        assert r.status_code == 200
        capture(G, "versions_list", r)
        r = c.get(f"{B}/versions/1", headers=fo)
        assert r.status_code == 200
        capture(G, "version_1", r)
        r = c.get(f"{B}/versions/99", headers=fo)
        assert r.status_code == 404
        capture(G, "version_missing_404", r)
        r = c.post(f"{B}/versions/1/restore", headers=fo, json={"version": 3})
        assert r.status_code == 200, r.text
        capture(G, "restore_v1", r)
        assert r.json()["data"]["version"] == 4

        # --- read-only roles ----------------------------------------------------------------
        for role in ("mentor", "accountant", "legal_advisor", "business_consultant", "investor"):
            got = c.get(B, headers=ws[role])
            assert got.status_code == 200, (role, got.text)
            assert "@" not in got.text  # names only, never addresses
            assert c.get(f"{B}/versions", headers=ws[role]).status_code == 200
            w = c.patch(
                B, headers=ws[role], json={"version": 4, "areas": {"why_now": {"text": "x"}}}
            )
            assert w.status_code == 403, (role, w.text)
            rs = c.post(f"{B}/versions/1/restore", headers=ws[role], json={"version": 4})
            assert rs.status_code == 403
            if role == "mentor":
                capture(G, "get_mentor", got)
                capture(G, "patch_mentor_403", w)

        # --- summaries after ----------------------------------------------------------------
        c.patch(B, headers=fo, json={"version": 4, "areas": {"customer": {"text": CUSTOMER}}})
        dash = c.get("/api/v1/dashboard/summary", headers=ws["investor"])
        capture_json(
            G, "dashboard_idea_clarity_after_investor", dash.json()["data"]["idea_clarity"]
        )

        # --- the chat reads the brief -------------------------------------------------------
        r = c.post(
            "/api/v1/ai/conversations",
            headers=fo,
            json={"message": "What should I focus on this week?"},
        )
        assert r.status_code in (201, 202), r.text
        conv_id = r.json()["data"]["id"]
        _drain()
        got = c.get(f"/api/v1/ai/conversations/{conv_id}", headers=fo)
        capture(G, "chat_reply_sources", got)
        reply = got.json()["data"]["messages"][1]
        assert {"key": "brief", "label": "Your idea brief"} in reply["sources"]
