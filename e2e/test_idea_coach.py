"""Live: Idea Coach (Idea Clarity slice B).

A founder onboards with a placeholder one-liner and invites a team member and a mentor, then:
starts the coach (201, canned opener) and resumes it (200); answers it with a `focus` chip and the
coach writes the brief live (the `<brief>` block hidden from the reply); the credit meter shows the
coach's tokens as free (D-IDEA-7); a founder edit turns the next coach write into a suggestion,
which is accepted, then another dismissed; the 422s for `focus` and "Ask Idea Coach" and the 404 for
no pending suggestion are walked; "Re-check my brief" runs (202, 409 while queued, then the job);
the mentor is refused (403) and the team member gets a private coach conversation of their own.
FAKED: the model (LLM_PROVIDER=stub returns one fixed coach turn with a `<brief>` block and a fixed
1,500-token cost; the re-check grade is the stub's first enum value, `missing`), so the captures
prove shapes and rules, not coaching quality. Bodies go to e2e/_captures/idea_coach/ (the source
for the slice B section of docs/fe-integration-guide-idea-brief.md).
"""

import httpx

B = "/api/v1/idea-brief"
AI = "/api/v1/ai"
G = "idea_coach"
ONE_LINER = "Placeholder: an app that helps market traders restock without wasted trips"
FOUNDER_CUSTOMER = "Placeholder: fabric traders in one city market, written by the founder"


def _auth(t: str) -> dict:
    return {"Authorization": f"Bearer {t}"}


def _drain() -> None:
    from app.db.session import SessionLocal
    from app.worker import runner
    from app.worker.handlers import ai as _ai  # noqa: F401  (registers the AI handlers)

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


def _area(data, key):
    return next(a for a in data["areas"] if a["key"] == key)


def test_idea_coach_journey(  # noqa: PLR0915 - one journey, read top to bottom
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
            "/api/v1/onboarding/state", headers=auth, json={"step": 4, "goals": ["Grow revenue"]}
        )
        roles = {r: unique_email(r[:4]) for r in ("team_member", "mentor")}
        inv = c.post(
            "/api/v1/onboarding/invites",
            headers=auth,
            json={"invites": [{"email": e, "role": r} for r, e in roles.items()]},
        )
        assert inv.status_code == 200, inv.text
        who = {}
        for role, email in roles.items():
            token = mailbox.latest_token_for(email, subject_contains="invited")
            ra = _signup_verify_login(c, mailbox, email, f"Ic-{role}-{email[:6]}-9")
            assert (
                c.post("/api/v1/invitations/accept", json={"token": token}, headers=ra).status_code
                == 200
            )
            who[role] = ra
        assert c.post("/api/v1/onboarding/complete", headers=auth).status_code == 200
        _drain()  # onboarding jobs (roadmap etc.), so later drains only run what we queue
        fo = _wh(c, auth)
        tm, mentor = _wh(c, who["team_member"]), _wh(c, who["mentor"])

        # --- start + resume -------------------------------------------------------------------
        r = c.post(f"{B}/coach", headers=fo)
        assert r.status_code == 201, r.text
        capture(G, "coach_start_201", r)
        conv_id = r.json()["data"]["id"]
        r = c.post(f"{B}/coach", headers=fo)
        assert r.status_code == 200 and r.json()["data"]["id"] == conv_id
        capture(G, "coach_resume_200", r)
        r = c.get(B, headers=fo)
        assert r.json()["data"]["coach_conversation_id"] == conv_id
        capture(G, "get_brief_with_coach", r)

        # --- a coach turn with a focus chip ----------------------------------------------------
        r = c.post(
            f"{AI}/conversations/{conv_id}/messages",
            headers=fo,
            json={"content": "Placeholder answer: traders in one market", "focus": "customer"},
        )
        assert r.status_code == 202, r.text
        capture(G, "coach_message_202", r)
        _drain()
        r = c.get(f"{AI}/conversations/{conv_id}", headers=fo)
        reply = r.json()["data"]["messages"][-1]
        assert reply["status"] == "ready" and "<brief>" not in reply["content"]
        capture(G, "coach_thread_after_turn", r)
        r = c.get(B, headers=fo)
        data = r.json()["data"]
        assert _area(data, "customer")["source"] == "coach"
        assert data["coach_allowance"]["used"] == 1500
        capture(G, "brief_after_coach_turn", r)
        r = c.get("/api/v1/billing/usage", headers=fo)
        assert r.status_code == 200, r.text
        capture_json(G, "billing_usage_ai_credits_after_coach", r.json()["data"]["ai_credits"])
        r = c.get(f"{AI}/status", headers=fo)
        capture_json(G, "ai_status_budget_after_coach", r.json()["data"])

        # --- a person's text: the coach suggests, then accept ----------------------------------
        v = data["version"]
        r = c.patch(
            B, headers=fo, json={"version": v, "areas": {"customer": {"text": FOUNDER_CUSTOMER}}}
        )
        assert r.status_code == 200, r.text
        c.post(
            f"{AI}/conversations/{conv_id}/messages",
            headers=fo,
            json={"content": "Placeholder: more"},
        )
        _drain()
        r = c.get(B, headers=fo)
        cust = _area(r.json()["data"], "customer")
        assert cust["text"] == FOUNDER_CUSTOMER and cust["suggestion"] is not None
        capture(G, "brief_with_suggestion", r)
        r = c.post(f"{B}/areas/customer/suggestion/accept", headers=fo)
        assert r.status_code == 200, r.text
        capture(G, "suggestion_accept", r)
        r = c.post(f"{B}/areas/customer/suggestion/accept", headers=fo)
        assert r.status_code == 404
        capture(G, "suggestion_none_404", r)

        # --- and dismiss ----------------------------------------------------------------------
        v = c.get(B, headers=fo).json()["data"]["version"]
        c.patch(
            B, headers=fo, json={"version": v, "areas": {"customer": {"text": FOUNDER_CUSTOMER}}}
        )
        c.post(
            f"{AI}/conversations/{conv_id}/messages",
            headers=fo,
            json={"content": "Placeholder: again"},
        )
        _drain()
        r = c.post(f"{B}/areas/customer/suggestion/dismiss", headers=fo)
        assert (
            r.status_code == 200 and _area(r.json()["data"], "customer")["text"] == FOUNDER_CUSTOMER
        )
        capture(G, "suggestion_dismiss", r)

        # --- restore after the coach wrote: grades kept, restored text is a person's -----------
        cur = c.get(B, headers=fo).json()["data"]["version"]
        r = c.post(f"{B}/versions/2/restore", headers=fo, json={"version": cur})
        assert r.status_code == 200, r.text
        assert _area(r.json()["data"], "customer")["source"] == "restore"
        capture(G, "restore_after_coach", r)

        # --- 422s ---------------------------------------------------------------------------------
        r = c.post(
            f"{AI}/conversations/{conv_id}/messages",
            headers=fo,
            json={"content": "x", "focus": "pricing"},
        )
        assert r.status_code == 422
        capture(G, "focus_unknown_422", r)
        r = c.post(
            f"{AI}/conversations", headers=fo, json={"message": "Hello", "agent_key": "idea_coach"}
        )
        assert r.status_code == 422
        capture(G, "ask_idea_coach_422", r)
        other = c.post(
            f"{AI}/conversations", headers=fo, json={"message": "What should I focus on?"}
        )
        _drain()
        r = c.post(
            f"{AI}/conversations/{other.json()['data']['id']}/messages",
            headers=fo,
            json={"content": "x", "focus": "customer"},
        )
        assert r.status_code == 422
        capture(G, "focus_not_coach_422", r)

        # --- re-check -------------------------------------------------------------------------
        r = c.post(f"{B}/recheck", headers=fo)
        assert r.status_code == 202, r.text
        capture(G, "recheck_202", r)
        job_id = r.json()["data"]["job_id"]
        r = c.post(f"{B}/recheck", headers=fo)
        assert r.status_code == 409
        capture(G, "recheck_in_progress_409", r)
        _drain()
        r = c.get(f"/api/v1/jobs/{job_id}", headers=fo)
        assert r.json()["data"]["status"] == "succeeded", r.text
        capture(G, "recheck_job_done", r)
        r = c.get(B, headers=fo)
        capture(G, "brief_after_recheck", r)

        # --- roles ----------------------------------------------------------------------------
        r = c.post(f"{B}/coach", headers=mentor)
        assert r.status_code == 403
        capture(G, "coach_mentor_403", r)
        assert c.post(f"{B}/recheck", headers=mentor).status_code == 403
        assert c.post(f"{B}/areas/customer/suggestion/accept", headers=mentor).status_code == 403
        r = c.get(B, headers=mentor)
        assert r.status_code == 200 and r.json()["data"]["coach_conversation_id"] is None
        capture_json(
            G,
            "mentor_brief_coach_fields",
            {k: r.json()["data"][k] for k in ("coach_conversation_id", "coach_allowance")},
        )
        r = c.post(f"{B}/coach", headers=tm)
        assert r.status_code == 201 and r.json()["data"]["id"] != conv_id
        r = c.get(f"{AI}/conversations/{conv_id}", headers=tm)
        assert r.status_code == 404
        capture(G, "tm_reads_founder_coach_404", r)

        # --- history + bench ------------------------------------------------------------------
        r = c.get(f"{AI}/conversations", headers=fo, params={"topic": "idea"})
        assert [x["id"] for x in r.json()["data"]] == [conv_id]
        capture(G, "history_topic_idea", r)
        keys = [a["key"] for a in c.get(f"{AI}/agents", headers=fo).json()["data"]]
        assert "idea_coach" not in keys
