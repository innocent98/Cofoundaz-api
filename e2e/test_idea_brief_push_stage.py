"""Live: Idea Brief slice C (push to canvas / Validation, the stage question, the all-clear
notification, the Today's Mission nudge).

A founder onboards at stage `idea` with a placeholder one-liner and invites a team member and a
mentor, then: today's mission carries the "Clarify your …" nudge; candidate assumptions are saved
on the brief; the brief is sent to the Lean and Business Model canvases (dry run, write, 409 on a
repeat, 409 when the brief changed since the version the founder saw, 422 for another canvas) and to Validation (dry run, 201, partial repeat with `skipped`,
409, 422, 403 for the mentor); a founder's PATCH then makes the brief clear, which raises the
stage question and the in-app notification (founder + team member, never the mentor, no email);
the team member reads the question but is refused the answer (403); the founder accepts (stage
moves, the roadmap is offered, not changed) and a repeat is 404. A second workspace walks the
dismiss path.
FAKED: the area grades. The stub model (LLM_PROVIDER=stub) cannot grade an area `clear`, so the
journey writes the grades straight into the database (as the coach would) before the founder's
PATCH; the all-clear rule, the notification and every endpoint run live. Bodies go to
e2e/_captures/idea_brief_c/ (the source for Part 3 of docs/fe-integration-guide-idea-brief.md).
"""

import uuid

import httpx

B = "/api/v1/idea-brief"
G = "idea_brief_c"
ONE_LINER = "Placeholder: an app that helps market traders restock without wasted trips"
TEXT = {
    "problem": "Placeholder: market traders lose a day each week restocking because suppliers "
    "never confirm stock before the trip",
    "customer": "Placeholder: fabric traders in one city market with two to ten stalls who "
    "restock weekly and pay in cash",
    "solution": "Placeholder: a WhatsApp stock line that confirms supplier stock and price before "
    "the trader leaves the stall",
    "alternatives": "Placeholder: phoning each supplier, sending a helper to check, or travelling "
    "and hoping the stock is there",
    "why_now": "Placeholder: business chat apps are now on every supplier phone and transport "
    "costs doubled this year",
}
RISKIEST = (
    "Placeholder: suppliers will answer stock questions within an hour; we will test it with ten "
    "supplier interviews"
)
CANDIDATES = [
    {"statement": "Placeholder: traders will pay a small monthly fee", "risk": "low"},
    {"statement": "Placeholder: suppliers already use a business chat app"},
]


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


def _grade(workspace_id: str) -> None:
    """FAKED (see the module docstring): five areas written and graded `clear`, as the coach would;
    the riskiest assumption is graded `clear` with no text yet, so the founder's PATCH of it is the
    write that clears the brief."""
    from app.db.models.idea_brief import IdeaBrief
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        brief = db.query(IdeaBrief).filter_by(startup_id=uuid.UUID(workspace_id)).one()
        areas = {k: dict(v) for k, v in brief.areas.items()}
        for key, text in TEXT.items():
            areas[key].update(
                text=text, assessed_level="clear", source="coach", checked_at="2999-01-01T00:00Z"
            )
        areas["riskiest_assumption"].update(assessed_level="clear")
        brief.areas = areas
        db.commit()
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


def _onboard(c, auth, invites=None):
    c.get("/api/v1/onboarding/state", headers=auth)
    steps = [
        {"step": 1, "full_name": "Placeholder Founder"},
        {"step": 2, "name": "Placeholder Co", "description": ONE_LINER},
        {"step": 3, "industry": "Retail", "business_model": "b2b", "stage": "idea"},
        {"step": 4, "goals": ["Grow revenue"]},
    ]
    for body in steps:
        assert c.patch("/api/v1/onboarding/state", headers=auth, json=body).status_code == 200
    if invites:
        inv = c.post("/api/v1/onboarding/invites", headers=auth, json={"invites": invites})
        assert inv.status_code == 200, inv.text


def _clear_with_patch(c, fo):
    _grade(fo["X-Workspace-Id"])
    v = c.get(B, headers=fo).json()["data"]["version"]
    return c.patch(
        B, headers=fo, json={"version": v, "areas": {"riskiest_assumption": {"text": RISKIEST}}}
    )


def test_idea_brief_push_and_stage_journey(  # noqa: PLR0915 - one journey, read top to bottom
    base_url, make_verified_user, mailbox, unique_email, capture
):
    with httpx.Client(base_url=base_url, timeout=30.0) as c:
        u = make_verified_user(c)
        auth = _auth(c.post("/api/v1/auth/login", json=u).json()["data"]["access_token"])
        roles = {r: unique_email(r[:4]) for r in ("team_member", "mentor")}
        _onboard(c, auth, [{"email": e, "role": r} for r, e in roles.items()])
        who = {}
        for role, email in roles.items():
            token = mailbox.latest_token_for(email, subject_contains="invited")
            ra = _signup_verify_login(c, mailbox, email, f"Ib-{role}-{email[:6]}-9")
            assert (
                c.post("/api/v1/invitations/accept", json={"token": token}, headers=ra).status_code
                == 200
            )
            who[role] = ra
        assert c.post("/api/v1/onboarding/complete", headers=auth).status_code == 200
        _drain()
        fo = _wh(c, auth)
        tm, mentor = _wh(c, who["team_member"]), _wh(c, who["mentor"])

        # --- the mission nudge (the brief exists and is under 4/6 clear) -----------------------
        assert c.get(B, headers=fo).status_code == 200  # first read creates the brief
        r = c.get("/api/v1/missions/today", headers=fo)
        assert r.status_code == 200, r.text
        nudges = [t for t in r.json()["data"]["tasks"] if t["action"]]
        assert nudges and nudges[0]["action"]["type"] == "idea_coach", r.text
        capture(G, "mission_today_with_nudge", r)

        # --- candidate assumptions + graded areas ----------------------------------------------
        v = c.get(B, headers=fo).json()["data"]["version"]
        r = c.patch(B, headers=fo, json={"version": v, "assumptions": CANDIDATES})
        assert r.status_code == 200, r.text
        _grade(fo["X-Workspace-Id"])  # FAKED grades; nothing is all-clear until a write
        r = c.get(B, headers=fo)
        capture(G, "brief_before_push", r)
        bv = r.json()["data"]["version"]  # every push carries the brief version the founder saw

        # --- push to canvas ----------------------------------------------------------------------
        r = c.post(f"{B}/push/canvas", headers=fo, json={"version": bv, "canvas_type": "lean", "dry_run": True})
        assert r.status_code == 200, r.text
        capture(G, "push_canvas_lean_dry_run_200", r)
        r = c.post(f"{B}/push/canvas", headers=fo, json={"version": bv, "canvas_type": "lean"})
        assert r.status_code == 200, r.text
        assert r.json()["data"]["canvas"]["blocks"]["unfair_advantage"] == []
        capture(G, "push_canvas_lean_200", r)
        r = c.get("/api/v1/business-builder/canvases/lean/versions", headers=fo)
        assert r.status_code == 200, r.text
        capture(G, "lean_versions_after_push", r)
        r = c.post(f"{B}/push/canvas", headers=tm, json={"version": bv, "canvas_type": "lean"})
        assert r.status_code == 409, r.text
        capture(G, "push_canvas_repeat_409", r)
        r = c.post(f"{B}/push/canvas", headers=tm, json={"version": bv, "canvas_type": "business_model"})
        assert r.status_code == 200, r.text
        capture(G, "push_canvas_bmc_200_team_member", r)
        r = c.post(f"{B}/push/canvas", headers=fo, json={"version": bv, "canvas_type": "value_prop"})
        assert r.status_code == 422, r.text
        capture(G, "push_canvas_bad_type_422", r)
        r = c.post(f"{B}/push/canvas", headers=mentor, json={"version": bv, "canvas_type": "lean"})
        assert r.status_code == 403, r.text
        capture(G, "push_canvas_mentor_403", r)
        r = c.post(f"{B}/push/canvas", headers=fo, json={"version": bv - 1, "canvas_type": "lean"})
        assert r.status_code == 409, r.text
        capture(G, "push_stale_version_409", r)

        # --- push to Validation ------------------------------------------------------------------
        first = CANDIDATES[0]["statement"]
        body = {"version": bv, "statements": [first], "include_riskiest": True, "dry_run": True}
        # the riskiest area has no text yet (the founder writes it below): 422 first
        r = c.post(f"{B}/push/assumptions", headers=fo, json=body)
        assert r.status_code == 422, r.text
        capture(G, "push_assumptions_no_riskiest_422", r)
        r = c.post(f"{B}/push/assumptions", headers=fo, json={**body, "include_riskiest": False})
        assert r.status_code == 200, r.text
        capture(G, "push_assumptions_dry_run_200", r)
        r = c.post(f"{B}/push/assumptions", headers=fo, json={"version": bv, "statements": [first]})
        assert r.status_code == 201, r.text
        capture(G, "push_assumptions_201", r)
        both = [c_["statement"] for c_ in CANDIDATES]
        r = c.post(f"{B}/push/assumptions", headers=fo, json={"version": bv, "statements": both})
        assert r.status_code == 201 and r.json()["data"]["skipped"] == [first], r.text
        capture(G, "push_assumptions_partial_201", r)
        r = c.post(f"{B}/push/assumptions", headers=fo, json={"version": bv, "statements": both})
        assert r.status_code == 409, r.text
        capture(G, "push_assumptions_repeat_409", r)
        r = c.post(
            f"{B}/push/assumptions", headers=fo, json={"version": bv, "statements": ["Placeholder: not on brief"]}
        )
        assert r.status_code == 422, r.text
        capture(G, "push_assumptions_unknown_422", r)
        r = c.post(f"{B}/push/assumptions", headers=mentor, json={"version": bv, "statements": [first]})
        assert r.status_code == 403, r.text
        r = c.get("/api/v1/validation/assumptions", headers=fo)
        assert r.status_code == 200, r.text
        capture(G, "validation_assumptions_after_push", r)

        # --- the write that clears the brief -----------------------------------------------------
        r = c.post(f"{B}/stage-suggestion/accept", headers=fo)
        assert r.status_code == 404, r.text
        capture(G, "stage_accept_nothing_pending_404", r)
        r = _clear_with_patch(c, fo)
        assert r.status_code == 200, r.text
        assert r.json()["data"]["stage_suggestion"]["status"] == "pending"
        capture(G, "patch_that_clears_the_brief", r)
        bv = r.json()["data"]["version"]
        r = c.post(f"{B}/push/assumptions", headers=fo, json={"version": bv, "include_riskiest": True})
        assert r.status_code == 201, r.text
        assert r.json()["data"]["added"][0]["risk"] == "high"
        capture(G, "push_assumptions_riskiest_201", r)

        r = c.get("/api/v1/notifications", headers=tm)
        assert r.status_code == 200, r.text
        rows = [n for n in r.json()["data"]["notifications"] if n["type"] == "idea_brief.all_clear"]
        assert len(rows) == 1, r.text
        capture(G, "notifications_team_member", r)
        r = c.get("/api/v1/notifications", headers=mentor)
        assert not [
            n for n in r.json()["data"]["notifications"] if n["type"] == "idea_brief.all_clear"
        ]
        r = c.get(B, headers=tm)
        assert r.json()["data"]["stage_suggestion"]["can_answer"] is False
        capture(G, "brief_team_member_sees_question", r)
        r = c.post(f"{B}/stage-suggestion/accept", headers=tm)
        assert r.status_code == 403, r.text
        capture(G, "stage_accept_team_member_403", r)

        # --- accept --------------------------------------------------------------------------------
        r = c.post(f"{B}/stage-suggestion/accept", headers=fo)
        assert r.status_code == 200, r.text
        assert r.json()["data"]["stage"] == "validation"
        capture(G, "stage_accept_200", r)
        r = c.post(f"{B}/stage-suggestion/accept", headers=fo)
        assert r.status_code == 404, r.text
        r = c.get(B, headers=fo)
        assert r.json()["data"]["stage_suggestion"] is None
        capture(G, "brief_after_accept", r)

        # --- a second workspace: dismiss ---------------------------------------------------------
        u2 = make_verified_user(c)
        auth2 = _auth(c.post("/api/v1/auth/login", json=u2).json()["data"]["access_token"])
        _onboard(c, auth2)
        assert c.post("/api/v1/onboarding/complete", headers=auth2).status_code == 200
        _drain()
        fo2 = _wh(c, auth2)
        c.get(B, headers=fo2)
        assert _clear_with_patch(c, fo2).status_code == 200
        r = c.post(f"{B}/stage-suggestion/dismiss", headers=fo2)
        assert r.status_code == 200, r.text
        assert r.json()["data"] == {"stage_suggestion": "dismissed", "stage": "idea"}
        capture(G, "stage_dismiss_200", r)
        r = c.post(f"{B}/stage-suggestion/dismiss", headers=fo2)
        assert r.status_code == 404, r.text
