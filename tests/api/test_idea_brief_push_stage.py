"""Idea Brief API slice C: push to canvas / Validation (D-IDEA-5), the stage question (D-IDEA-6),
the `idea_brief.all_clear` notification (L7) and the Today's Mission nudge."""

from datetime import UTC, date, datetime, timedelta

import pytest

from app.core.security import create_access_token
from app.db.models.audit import AuditLog
from app.db.models.business import BusinessCanvas, BusinessCanvasVersion
from app.db.models.enums import (
    AssumptionStatus,
    CanvasType,
    MembershipRole,
    MissionTaskStatus,
    RiskLevel,
    StartupStage,
)
from app.db.models.idea_brief import IdeaBrief
from app.db.models.job import Job
from app.db.models.mission import MissionTask
from app.db.models.notification import Notification
from app.db.models.validation import Assumption
from app.platform.events import event_bus
from app.services.mission import service as mission_service
from app.services.mission.service import get_or_generate_today
from tests.factories import (
    create_membership,
    create_milestone,
    create_mission,
    create_phase,
    create_roadmap,
    create_startup,
    create_task,
    create_user,
)

URL = "/api/v1/idea-brief"
TEXT = {
    "problem": "Market traders in Lagos lose a day each week restocking because suppliers never "
    "confirm stock",
    "customer": "Fabric traders at Balogun market with two to ten stalls who restock weekly and "
    "pay suppliers in cash",
    "solution": "A WhatsApp stock line that confirms supplier stock and price before the trader "
    "leaves the stall",
    "alternatives": "Phoning each supplier, sending a boy to check, or just travelling and hoping "
    "the stock is there",
    "why_now": "WhatsApp Business is now on every supplier phone and fuel prices doubled this "
    "year so wasted trips hurt",
    "riskiest_assumption": "Suppliers will answer stock questions within an hour; we will test it "
    "with ten supplier interviews",
}
READ_ONLY = [
    MembershipRole.mentor,
    MembershipRole.accountant,
    MembershipRole.legal_advisor,
    MembershipRole.business_consultant,
    MembershipRole.investor,
]


@pytest.fixture
def weekday(monkeypatch):
    """Missions are empty on weekends: pin "today" forward to a weekday (see test_mission_generate)."""
    day = date.today()
    while day.weekday() in (5, 6):
        day += timedelta(days=1)
    monkeypatch.setattr(mission_service, "_today", lambda: day)
    return day


def _headers(user, startup):
    return {
        "Authorization": f"Bearer {create_access_token(str(user.id))}",
        "X-Workspace-Id": str(startup.id),
    }


def _workspace(db, *, stage=StartupStage.idea):
    u = create_user(db, email_verified_at=datetime.now(UTC))
    u.profile.full_name = "Placeholder Founder"
    s = create_startup(db, owner=u, stage=stage, description=None)
    create_membership(db, u, s, role=MembershipRole.founder)
    db.flush()
    return u, s, _headers(u, s)


def _join(db, startup, role):
    u = create_user(db, email_verified_at=datetime.now(UTC))
    create_membership(db, u, startup, role=role)
    db.flush()
    return u, _headers(u, startup)


def _set_areas(client, db, s, h, keys, *, assessed="clear"):
    """Write area texts straight into the brief (as the coach would), graded `assessed`."""
    client.get(URL, headers=h)
    brief = db.query(IdeaBrief).filter_by(startup_id=s.id).one()
    areas = {k: dict(v) for k, v in brief.areas.items()}
    for key in keys:
        areas[key].update(text=TEXT[key], assessed_level=assessed, checked_at="2999-01-01T00:00Z")
    brief.areas = areas
    db.flush()
    return brief


def _version(client, h):
    return client.get(URL, headers=h).json()["data"]["version"]


def _set_assumptions(client, h, items):
    r = client.patch(URL, headers=h, json={"version": _version(client, h), "assumptions": items})
    assert r.status_code == 200, r.text


# --- push to canvas ---------------------------------------------------------------------------


def test_push_to_lean_canvas_dry_run_then_append_then_409(client, db):
    u, s, h = _workspace(db)
    _set_areas(client, db, s, h, ["problem", "customer", "solution", "alternatives"])
    dry = client.post(
        f"{URL}/push/canvas",
        headers=h,
        json={"version": _version(client, h), "canvas_type": "lean", "dry_run": True},
    )
    assert dry.status_code == 200, dry.text
    assert dry.json()["data"]["dry_run"] is True
    assert dry.json()["data"]["added"] == {
        "problem": [TEXT["problem"]],
        "customer_segments": [TEXT["customer"]],
        "solution": [TEXT["solution"]],
        "unique_value_proposition": [TEXT["solution"]],
    }
    assert dry.json()["data"]["canvas"] is None  # never opened: nothing written, nothing created
    assert db.query(BusinessCanvasVersion).count() == 0

    r = client.post(
        f"{URL}/push/canvas",
        headers=h,
        json={"version": _version(client, h), "canvas_type": "lean"},
    )
    assert r.status_code == 200, r.text
    canvas = r.json()["data"]["canvas"]
    assert canvas["version"] == 2
    assert canvas["blocks"]["problem"] == [TEXT["problem"]]
    assert canvas["blocks"]["unfair_advantage"] == []  # alternatives never goes there
    row = db.query(BusinessCanvas).filter_by(startup_id=s.id, type=CanvasType.lean).one()
    snap = db.query(BusinessCanvasVersion).filter_by(canvas_id=row.id).one()
    assert (snap.version, snap.source, snap.edited_by_id) == (2, "idea_brief", u.id)

    again = client.post(
        f"{URL}/push/canvas",
        headers=h,
        json={"version": _version(client, h), "canvas_type": "lean"},
    )
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "NOTHING_NEW_TO_PUSH"


def test_push_appends_only_what_is_new_ignoring_case_and_spaces(client, db):
    _u, s, h = _workspace(db)
    _set_areas(client, db, s, h, ["problem", "customer"])
    client.get("/api/v1/business-builder/canvases/lean", headers=h)
    canvas = db.query(BusinessCanvas).filter_by(startup_id=s.id, type=CanvasType.lean).one()
    canvas.blocks = {
        **canvas.blocks,
        "problem": ["An item the founder wrote", "  " + TEXT["problem"].upper() + " "],
    }
    db.flush()
    r = client.post(
        f"{URL}/push/canvas",
        headers=h,
        json={"version": _version(client, h), "canvas_type": "lean"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["data"]["added"] == {"customer_segments": [TEXT["customer"]]}
    blocks = r.json()["data"]["canvas"]["blocks"]
    assert blocks["problem"][0] == "An item the founder wrote"  # never rewritten or reordered
    assert len(blocks["problem"]) == 2


def test_push_to_business_model_canvas_maps_customer_and_solution(client, db):
    _u, s, h = _workspace(db)
    _set_areas(client, db, s, h, ["problem", "customer", "solution"])
    r = client.post(
        f"{URL}/push/canvas",
        headers=h,
        json={"version": _version(client, h), "canvas_type": "business_model"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["data"]["added"] == {
        "customer_segments": [TEXT["customer"]],
        "value_propositions": [TEXT["solution"]],
    }


def test_push_an_empty_brief_is_409_and_a_bad_canvas_is_422(client, db):
    _u, _s, h = _workspace(db)
    r = client.post(
        f"{URL}/push/canvas",
        headers=h,
        json={"version": _version(client, h), "canvas_type": "lean"},
    )
    assert r.status_code == 409 and r.json()["error"]["code"] == "NOTHING_NEW_TO_PUSH"
    bad = client.post(
        f"{URL}/push/canvas",
        headers=h,
        json={"version": _version(client, h), "canvas_type": "value_prop"},
    )
    assert bad.status_code == 422


# --- push to Validation -----------------------------------------------------------------------


def test_push_skips_a_reworded_copy_of_an_existing_assumption(client, db):
    # L8: "pay 2,000 naira monthly" is the same assumption as "pay 2,000 naira a month".
    _u, s, h = _workspace(db)
    _set_assumptions(client, h, [{"statement": "Traders will pay 2,000 naira monthly"}])
    db.add(
        Assumption(
            startup_id=s.id,
            statement="Traders will pay 2,000 naira a month",
            risk=RiskLevel.medium,
            status=AssumptionStatus.untested,
        )
    )
    db.flush()
    r = client.post(
        f"{URL}/push/assumptions",
        headers=h,
        json={
            "version": _version(client, h),
            "statements": ["Traders will pay 2,000 naira monthly"],
        },
    )
    assert r.status_code == 409, r.text
    assert r.json()["error"]["code"] == "ASSUMPTIONS_ALREADY_ADDED"
    assert db.query(Assumption).filter_by(startup_id=s.id).count() == 1


def test_push_assumptions_creates_rows_with_risks_then_409(client, db):
    _u, s, h = _workspace(db)
    _set_areas(client, db, s, h, ["riskiest_assumption"])
    _set_assumptions(
        client,
        h,
        [
            {"statement": "Traders will pay 2,000 naira a month", "risk": "low"},
            {"statement": "Suppliers already use WhatsApp Business"},
        ],
    )
    dry = client.post(
        f"{URL}/push/assumptions",
        headers=h,
        json={
            "version": _version(client, h),
            "statements": ["traders will pay 2,000 naira a month"],
            "include_riskiest": True,
            "dry_run": True,
        },
    )
    assert dry.status_code == 200, dry.text
    assert dry.json()["data"]["added"] == [
        {"statement": TEXT["riskiest_assumption"], "risk": "high"},
        {"statement": "Traders will pay 2,000 naira a month", "risk": "low"},
    ]
    assert db.query(Assumption).filter_by(startup_id=s.id).count() == 0

    r = client.post(
        f"{URL}/push/assumptions",
        headers=h,
        json={
            "version": _version(client, h),
            "statements": ["Traders will pay 2,000 naira a month"],
            "include_riskiest": True,
        },
    )
    assert r.status_code == 201, r.text
    added = r.json()["data"]["added"]
    assert [(a["statement"], a["risk"], a["status"]) for a in added] == [
        (TEXT["riskiest_assumption"], "high", "untested"),
        ("Traders will pay 2,000 naira a month", "low", "untested"),
    ]
    assert r.json()["data"]["skipped"] == []

    partial = client.post(
        f"{URL}/push/assumptions",
        headers=h,
        json={
            "version": _version(client, h),
            "statements": [
                "Traders will pay 2,000 naira a month",
                "Suppliers already use WhatsApp Business",
            ],
        },
    )
    assert partial.status_code == 201
    assert [a["risk"] for a in partial.json()["data"]["added"]] == ["medium"]
    assert partial.json()["data"]["skipped"] == ["Traders will pay 2,000 naira a month"]

    again = client.post(
        f"{URL}/push/assumptions",
        headers=h,
        json={
            "version": _version(client, h),
            "statements": ["Suppliers already use WhatsApp Business"],
            "include_riskiest": True,
        },
    )
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "ASSUMPTIONS_ALREADY_ADDED"
    assert db.query(Assumption).filter_by(startup_id=s.id).count() == 3


@pytest.mark.parametrize(
    "body",
    [
        {"statements": ["Not one of the brief's assumptions"]},
        {"statements": []},
        {"statements": [], "include_riskiest": True},  # the area is empty
        {"statements": ["x"], "extra": 1},
    ],
)
def test_bad_assumption_pushes_are_422(client, db, body):
    _u, _s, h = _workspace(db)
    _set_assumptions(client, h, [{"statement": "Traders will pay 2,000 naira a month"}])
    r = client.post(
        f"{URL}/push/assumptions", headers=h, json={"version": _version(client, h), **body}
    )
    assert r.status_code == 422, r.text


# --- review fixes (Opus M1, M2, L6) ------------------------------------------------------------


def test_a_push_on_a_brief_changed_since_the_dry_run_is_409(client, db):
    """M2: the push adds exactly what the dry run showed, or nothing."""
    _u, s, h = _workspace(db)
    _set_areas(client, db, s, h, ["problem"])
    seen = _version(client, h)
    client.patch(URL, headers=h, json={"version": seen, "areas": {"customer": {"text": "New"}}})
    for path, extra in (
        ("canvas", {"canvas_type": "lean"}),
        ("assumptions", {"include_riskiest": True}),
    ):
        r = client.post(f"{URL}/push/{path}", headers=h, json={"version": seen, **extra})
        assert r.status_code == 409, r.text
        assert r.json()["error"]["code"] == "BRIEF_VERSION_CONFLICT"
    assert db.query(BusinessCanvasVersion).count() == 0
    assert db.query(Assumption).filter_by(startup_id=s.id).count() == 0


def test_a_push_without_version_is_422(client, db):
    _u, _s, h = _workspace(db)
    assert (
        client.post(f"{URL}/push/canvas", headers=h, json={"canvas_type": "lean"}).status_code
        == 422
    )
    assert client.post(f"{URL}/push/assumptions", headers=h, json={}).status_code == 422


def test_a_dry_run_writes_nothing(client, db):
    """L6: no brief, no canvas, no lock taken; a canvas never opened is reported as null."""
    _u, s, h = _workspace(db)
    r = client.post(
        f"{URL}/push/canvas", headers=h, json={"version": 1, "canvas_type": "lean", "dry_run": True}
    )
    assert r.status_code == 404  # no brief yet, and the dry run does not create one
    assert db.query(IdeaBrief).filter_by(startup_id=s.id).count() == 0
    _set_areas(client, db, s, h, ["problem"])  # creates the brief (a GET), grades one area
    r = client.post(
        f"{URL}/push/canvas",
        headers=h,
        json={"version": _version(client, h), "canvas_type": "lean", "dry_run": True},
    )
    assert r.status_code == 200, r.text
    assert r.json()["data"]["canvas"] is None
    assert r.json()["data"]["added"] == {"problem": [TEXT["problem"]]}
    assert db.query(BusinessCanvas).filter_by(startup_id=s.id).count() == 0


def test_a_canvas_save_racing_on_the_same_version_is_409_not_500(client, db):
    """M1: behind the row lock, a version number already taken is reported as a conflict."""
    _u, s, h = _workspace(db)
    canvas = client.get("/api/v1/business-builder/canvases/lean", headers=h).json()["data"]
    row = db.query(BusinessCanvas).filter_by(startup_id=s.id, type=CanvasType.lean).one()
    # another writer already took version 2 (as a push racing this save would)
    db.add(BusinessCanvasVersion(canvas_id=row.id, version=2, blocks={}, source="idea_brief"))
    db.flush()
    r = client.put(
        "/api/v1/business-builder/canvases/lean",
        headers=h,
        json={"version": canvas["version"], "blocks": {"problem": ["Placeholder item"]}},
    )
    assert r.status_code == 409, r.text
    assert r.json()["error"]["code"] == "CANVAS_VERSION_CONFLICT"


@pytest.mark.parametrize("route", ["put", "restore", "push"])
def test_canvas_writers_take_the_row_lock(client, db, monkeypatch, route):
    """M1: PUT, restore and the push all read the canvas through `lock_canvas_for_write`, which
    re-reads it FOR UPDATE with fresh values."""
    from app.api.v1.endpoints import business as business_ep
    from app.services.business import service as business_service
    from app.services.idea_brief import push as push_service

    _u, s, h = _workspace(db)
    _set_areas(client, db, s, h, ["problem"])
    client.get("/api/v1/business-builder/canvases/lean", headers=h)
    row = db.query(BusinessCanvas).filter_by(startup_id=s.id, type=CanvasType.lean).one()
    db.query(BusinessCanvas).filter_by(id=row.id).update({"version": 7})  # changed underneath
    assert business_service.lock_canvas_for_write(db, s, CanvasType.lean).version == 7
    calls = []
    real = business_service.lock_canvas_for_write

    def spy(*args, **kwargs):
        calls.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(business_ep, "lock_canvas_for_write", spy)
    monkeypatch.setattr(push_service, "lock_canvas_for_write", spy)
    if route == "put":
        body = {"version": 7, "blocks": {"problem": ["Placeholder item"]}}
        r = client.put("/api/v1/business-builder/canvases/lean", headers=h, json=body)
    elif route == "restore":
        r = client.post(
            "/api/v1/business-builder/canvases/lean/versions/1/restore",
            headers=h,
            json={"version": 7},
        )
    else:
        body = {"version": _version(client, h), "canvas_type": "lean"}
        r = client.post(f"{URL}/push/canvas", headers=h, json=body)
    assert calls == [1], r.text


# --- roles ------------------------------------------------------------------------------------


@pytest.mark.parametrize("role", [MembershipRole.founder, MembershipRole.team_member, *READ_ONLY])
def test_role_matrix(client, db, role):
    _owner, s, owner_h = _workspace(db)
    _set_areas(client, db, s, owner_h, ["problem", "riskiest_assumption"])
    h = owner_h if role == MembershipRole.founder else _join(db, s, role)[1]
    canvas = client.post(
        f"{URL}/push/canvas",
        headers=h,
        json={"version": _version(client, h), "canvas_type": "lean"},
    )
    assumptions = client.post(
        f"{URL}/push/assumptions",
        headers=h,
        json={"version": _version(client, h), "include_riskiest": True},
    )
    stage = client.post(f"{URL}/stage-suggestion/dismiss", headers=h)
    if role in (MembershipRole.founder, MembershipRole.team_member):
        assert (canvas.status_code, assumptions.status_code) == (200, 201)
    else:
        assert (canvas.status_code, assumptions.status_code) == (403, 403)
    # only a founder answers the stage question (404 here: nothing is pending)
    assert stage.status_code == (404 if role == MembershipRole.founder else 403)


# --- all clear + stage suggestion -------------------------------------------------------------


def _clear_the_brief(client, db, s, h, *, five_of_six=False):
    """Grade five areas clear, then a person's PATCH writes the last one: the write that clears."""
    keys = [k for k in TEXT if k != "riskiest_assumption"]
    if five_of_six:
        keys = keys[:-1]  # why_now stays empty
    brief = _set_areas(client, db, s, h, keys)
    areas = {k: dict(v) for k, v in brief.areas.items()}
    areas["riskiest_assumption"].update(assessed_level="clear")
    brief.areas = areas
    db.flush()
    return client.patch(
        URL,
        headers=h,
        json={
            "version": brief.version,
            "areas": {"riskiest_assumption": {"text": TEXT["riskiest_assumption"]}},
        },
    )


def test_first_all_clear_asks_once_and_notifies_founders_and_team_members_in_app(client, db):
    founder, s, h = _workspace(db)
    tm, tm_h = _join(db, s, MembershipRole.team_member)
    _mentor, mentor_h = _join(db, s, MembershipRole.mentor)
    event_bus.published.clear()
    r = _clear_the_brief(client, db, s, h)
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["clarity"]["clear_count"] == 6
    assert data["first_all_clear_at"] is not None
    assert data["stage_suggestion"] == {
        "status": "pending",
        "from_stage": "idea",
        "to_stage": "validation",
        "raised_at": data["first_all_clear_at"],
        "can_answer": True,
    }
    events = [p for e, p in event_bus.published if e == "idea_brief.all_clear"]
    assert events == [{"startup_id": str(s.id), "clear_count": 6, "stage_suggested": True}]
    notes = db.query(Notification).filter_by(startup_id=s.id, type="idea_brief.all_clear").all()
    assert {n.user_id for n in notes} == {founder.id, tm.id}
    assert notes[0].title == "Your idea brief is clear. Ready to test it?"
    emails = db.query(Job).filter(Job.type == "email.notification").all()
    assert not [j for j in emails if j.payload["notification_id"] in {str(n.id) for n in notes}]
    # every reader sees the question; only a founder may answer it
    assert client.get(URL, headers=tm_h).json()["data"]["stage_suggestion"]["can_answer"] is False
    assert (
        client.get(URL, headers=mentor_h).json()["data"]["stage_suggestion"]["can_answer"] is False
    )

    # dropping below and clearing again does not ask or notify again
    v = _version(client, h)
    client.patch(URL, headers=h, json={"version": v, "areas": {"why_now": {"text": ""}}})
    client.patch(
        URL, headers=h, json={"version": v + 1, "areas": {"why_now": {"text": TEXT["why_now"]}}}
    )
    assert [e for e, _ in event_bus.published].count("idea_brief.all_clear") == 1


def test_five_of_six_counts_only_with_the_riskiest_assumption_clear(client, db):
    _u, s, h = _workspace(db)
    event_bus.published.clear()
    r = _clear_the_brief(client, db, s, h, five_of_six=True)
    assert r.json()["data"]["clarity"]["clear_count"] == 5
    assert r.json()["data"]["stage_suggestion"]["status"] == "pending"

    _u2, s2, h2 = _workspace(db)
    keys = [k for k in TEXT if k != "riskiest_assumption"]
    brief = _set_areas(client, db, s2, h2, keys[:-1])
    r2 = client.patch(
        URL,
        headers=h2,
        json={"version": brief.version, "areas": {"why_now": {"text": TEXT["why_now"]}}},
    )
    # why_now has no grade: rough, so 4/6 and the riskiest assumption missing
    assert r2.json()["data"]["first_all_clear_at"] is None
    assert r2.json()["data"]["stage_suggestion"] is None


def test_a_brief_clearing_past_the_idea_stage_notifies_but_does_not_ask(client, db):
    _u, s, h = _workspace(db, stage=StartupStage.build)
    event_bus.published.clear()
    data = _clear_the_brief(client, db, s, h).json()["data"]
    assert data["first_all_clear_at"] is not None and data["stage_suggestion"] is None
    assert [p for e, p in event_bus.published if e == "idea_brief.all_clear"][0][
        "stage_suggested"
    ] is False
    assert client.post(f"{URL}/stage-suggestion/accept", headers=h).status_code == 404


def test_accept_moves_the_stage_and_offers_the_roadmap_without_applying_it(client, db):
    u, s, h = _workspace(db)
    roadmap = create_roadmap(db, s, stage=StartupStage.idea, template_key="stage.idea")
    _clear_the_brief(client, db, s, h)
    event_bus.published.clear()
    r = client.post(f"{URL}/stage-suggestion/accept", headers=h)
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["stage_suggestion"] == "accepted" and data["stage"] == "validation"
    assert data["roadmap_offer"] == {
        "stage": "validation",
        "has_roadmap": True,
        "templates": [
            {
                "id": "validation-sprint",
                "title": "Validation sprint",
                "milestone_count": data["roadmap_offer"]["templates"][0]["milestone_count"],
                "task_count": data["roadmap_offer"]["templates"][0]["task_count"],
                "applied": False,
            }
        ],
    }
    db.refresh(s)
    db.refresh(roadmap)
    assert s.stage == StartupStage.validation
    assert roadmap.applied_template_keys in (None, [])  # offered, never applied
    assert (
        "startup.stage.changed",
        {"startup_id": str(s.id), "from": "idea", "to": "validation", "source": "idea_brief"},
    ) in event_bus.published
    assert client.get(URL, headers=h).json()["data"]["stage_suggestion"] is None
    assert client.post(f"{URL}/stage-suggestion/accept", headers=h).status_code == 404
    audit = db.query(AuditLog).filter_by(startup_id=s.id, action="workspace.updated").one()
    assert audit.actor_user_id == u.id and audit.entity_type == "startup"
    assert audit.details == {
        "field": "stage",
        "from": "idea",
        "to": "validation",
        "source": "idea_brief",
    }


def test_dismiss_hides_the_question_for_good(client, db):
    _u, s, h = _workspace(db)
    _clear_the_brief(client, db, s, h)
    r = client.post(f"{URL}/stage-suggestion/dismiss", headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["data"] == {"stage_suggestion": "dismissed", "stage": "idea"}
    db.refresh(s)
    assert s.stage == StartupStage.idea
    assert client.get(URL, headers=h).json()["data"]["stage_suggestion"] is None
    assert client.post(f"{URL}/stage-suggestion/dismiss", headers=h).status_code == 404


def test_accept_after_the_stage_moved_elsewhere_is_409(client, db):
    _u, s, h = _workspace(db)
    _clear_the_brief(client, db, s, h)
    s.stage = StartupStage.build
    db.flush()
    assert client.get(URL, headers=h).json()["data"]["stage_suggestion"] is None
    r = client.post(f"{URL}/stage-suggestion/accept", headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "STAGE_ALREADY_CHANGED"
    db.refresh(s)
    assert s.stage == StartupStage.build
    # L5: the stale question is closed, not left pending behind the 409
    brief = db.query(IdeaBrief).filter_by(startup_id=s.id).one()
    db.refresh(brief)
    assert brief.stage_suggestion == "dismissed"
    assert client.post(f"{URL}/stage-suggestion/dismiss", headers=h).status_code == 404
    assert db.query(AuditLog).filter_by(startup_id=s.id, action="workspace.updated").count() == 0


# --- Today's Mission nudge --------------------------------------------------------------------


def _roadmap_with_tasks(db, startup, n=3):
    roadmap = create_roadmap(db, startup)
    milestone = create_milestone(db, create_phase(db, roadmap), title="Talk to customers")
    for i in range(n):
        create_task(db, milestone, title=f"Roadmap task {i}", order=i)
    return roadmap


def test_mission_nudges_the_weakest_area_while_under_four_clear(client, db, weekday):
    _u, s, h = _workspace(db)
    _set_areas(client, db, s, h, ["problem"])  # 1/6 clear; customer is the first missing
    _roadmap_with_tasks(db, s)
    r = client.get("/api/v1/missions/today", headers=h)
    assert r.status_code == 200, r.text
    tasks = r.json()["data"]["tasks"]
    assert len(tasks) == 3  # the nudge takes one of the three slots
    nudge = tasks[0]
    assert nudge["title"] == "Clarify your customer (10 min)"
    assert nudge["action"] == {"type": "idea_coach", "focus": "customer"}
    assert nudge["roadmap_task_id"] is None and nudge["effort"] == "small"
    assert nudge["reason"].startswith("Your idea brief has 1 of 6 areas clear.")
    assert [t["action"] for t in tasks[1:]] == [None, None]


@pytest.mark.parametrize("case", ["no_brief", "four_clear", "past_validation"])
def test_mission_does_not_nudge(client, db, weekday, case):
    _u, s, h = _workspace(
        db, stage=StartupStage.build if case == "past_validation" else StartupStage.idea
    )
    if case == "four_clear":
        _set_areas(client, db, s, h, ["problem", "customer", "solution", "alternatives"])
    elif case == "past_validation":
        _set_areas(client, db, s, h, ["problem"])
    _roadmap_with_tasks(db, s)
    mission = get_or_generate_today(db, s)
    tasks = db.query(MissionTask).filter_by(mission_id=mission.id).all()
    assert len(tasks) == 3 and all(t.action is None for t in tasks)


def test_a_snoozed_nudge_carries_forward_without_a_duplicate(client, db, weekday):
    _u, s, h = _workspace(db)
    _set_areas(client, db, s, h, ["problem"])
    _roadmap_with_tasks(db, s)
    prior = create_mission(db, s, mission_date=weekday - timedelta(days=3))
    db.add(
        MissionTask(
            mission_id=prior.id,
            title="Clarify your customer (10 min)",
            order=0,
            status=MissionTaskStatus.snoozed,
            action={"type": "idea_coach", "focus": "customer"},
        )
    )
    db.flush()
    mission = get_or_generate_today(db, s)
    tasks = db.query(MissionTask).filter_by(mission_id=mission.id).order_by(MissionTask.order).all()
    coach = [t for t in tasks if (t.action or {}).get("type") == "idea_coach"]
    assert len(coach) == 1 and coach[0].order == 0
    assert len(tasks) == 3
