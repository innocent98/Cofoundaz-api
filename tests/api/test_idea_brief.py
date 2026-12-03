"""Idea Brief API (Idea Clarity slice A): seed, edit, floors, versions, roles, summaries."""

from datetime import UTC, datetime

import pytest

from app.core.security import create_access_token
from app.db.models.enums import MembershipRole, StartupStage
from app.db.models.idea_brief import IdeaBrief, IdeaBriefVersion
from app.platform.events import event_bus
from app.services.idea_brief import service as brief_service
from tests.factories import create_membership, create_startup, create_user

URL = "/api/v1/idea-brief"
LONG = (
    "Market traders in Lagos lose a day each week restocking because suppliers never confirm stock"
)


def _headers(user, startup):
    return {
        "Authorization": f"Bearer {create_access_token(str(user.id))}",
        "X-Workspace-Id": str(startup.id),
    }


def _workspace(db, *, description="Placeholder one-liner for a test startup", notes=None):
    u = create_user(db, email_verified_at=datetime.now(UTC))
    u.profile.full_name = "Placeholder Founder"
    s = create_startup(db, owner=u, stage=StartupStage.idea, description=description)
    s.profile.notes = notes
    create_membership(db, u, s, role=MembershipRole.founder)
    db.flush()
    return u, s, _headers(u, s)


def _join(db, startup, role):
    u = create_user(db, email_verified_at=datetime.now(UTC))
    create_membership(db, u, startup, role=role)
    db.flush()
    return u, _headers(u, startup)


def _area(data, key):
    return next(a for a in data["areas"] if a["key"] == key)


# --- seed -------------------------------------------------------------------------------------


def test_first_read_seeds_from_onboarding_once(client, db):
    _u, s, h = _workspace(db, notes="Placeholder notes from onboarding.")
    r = client.get(URL, headers=h)
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["version"] == 1
    assert [a["key"] for a in data["areas"]] == [
        "problem",
        "customer",
        "solution",
        "alternatives",
        "why_now",
        "riskiest_assumption",
    ]
    problem = _area(data, "problem")
    assert problem["text"] == (
        "Placeholder one-liner for a test startup\n\nPlaceholder notes from onboarding."
    )
    assert problem["source"] == "onboarding" and problem["updated_by"] is None
    assert problem["updated_at"] is not None and problem["edited_since_check"] is True
    assert problem["level"] == "rough"  # never `clear` without an assessment
    assert _area(data, "customer")["level"] == "missing"
    assert _area(data, "customer")["hint"] == "Who exactly has this problem, and who pays?"
    assert data["clarity"] == {
        "clear_count": 0,
        "total": 6,
        "rough_keys": ["problem"],
        "missing_keys": ["customer", "solution", "alternatives", "why_now", "riskiest_assumption"],
    }
    # a second read does not re-seed or add versions
    assert client.get(URL, headers=h).json()["data"]["version"] == 1
    assert db.query(IdeaBrief).filter_by(startup_id=s.id).count() == 1
    versions = client.get(f"{URL}/versions", headers=h).json()["data"]["versions"]
    assert [(v["version"], v["actor_kind"]) for v in versions] == [(1, "onboarding")]


def test_empty_onboarding_seeds_an_all_missing_brief(client, db):
    _u, _s, h = _workspace(db, description=None)
    data = client.get(URL, headers=h).json()["data"]
    assert all(a["level"] == "missing" and a["text"] == "" for a in data["areas"])


# --- edit -------------------------------------------------------------------------------------


def test_patch_saves_bumps_version_snapshots_and_publishes(client, db):
    u, s, h = _workspace(db)
    client.get(URL, headers=h)
    before = len(event_bus.published)  # type: ignore[attr-defined]
    r = client.patch(URL, headers=h, json={"version": 1, "areas": {"customer": {"text": LONG}}})
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["version"] == 2
    customer = _area(data, "customer")
    assert customer["text"] == LONG and customer["source"] == "founder"
    assert customer["updated_by"] == {"id": str(u.id), "name": "Placeholder Founder"}
    assert customer["edited_since_check"] is True
    assert customer["level"] == "rough"  # floor allows clear; no assessment yet
    assert customer["hint"] == "Not checked yet."
    assert data["updated_by"]["name"] == "Placeholder Founder"
    events = event_bus.published[before:]  # type: ignore[attr-defined]
    assert events == [
        (
            "idea_brief.updated",
            {
                "startup_id": str(s.id),
                "version": 2,
                "changed": ["customer"],
                "assumptions_changed": False,
                "actor_kind": "founder",
                "clear_count": 0,
            },
        )
    ]
    versions = client.get(f"{URL}/versions", headers=h).json()["data"]["versions"]
    assert [(v["version"], v["actor_kind"]) for v in versions] == [
        (2, "founder"),
        (1, "onboarding"),
    ]


def test_patch_with_no_change_is_a_noop(client, db):
    _u, _s, h = _workspace(db)
    seeded = _area(client.get(URL, headers=h).json()["data"], "problem")["text"]
    r = client.patch(URL, headers=h, json={"version": 1, "areas": {"problem": {"text": seeded}}})
    assert r.status_code == 200 and r.json()["data"]["version"] == 1


def test_stale_version_is_409(client, db):
    _u, _s, h = _workspace(db)
    client.get(URL, headers=h)
    client.patch(URL, headers=h, json={"version": 1, "areas": {"customer": {"text": "Traders"}}})
    r = client.patch(URL, headers=h, json={"version": 1, "areas": {"solution": {"text": "An app"}}})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "BRIEF_VERSION_CONFLICT"


@pytest.mark.parametrize(
    "body",
    [
        {"version": 1, "areas": {"pricing": {"text": "x"}}},  # not an area
        {"version": 1, "areas": {"customer": {"text": "x" * 1001}}},  # too long
        {"version": 1, "areas": {"customer": {"text": "x", "level": "clear"}}},  # level is not ours
        {"version": 1, "assumptions": [{"statement": "x", "risk": "extreme"}]},
        {"version": 1, "assumptions": [{"statement": "   "}]},
        {"version": 1, "assumptions": [{"statement": "s"}] * 6},
        {"version": 1, "clear_count": 6},
    ],
)
def test_bad_patches_are_422(client, db, body):
    _u, _s, h = _workspace(db)
    client.get(URL, headers=h)
    r = client.patch(URL, headers=h, json=body)
    assert r.status_code == 422, r.text


def test_whitespace_clears_an_area_back_to_missing(client, db):
    _u, _s, h = _workspace(db)
    client.get(URL, headers=h)
    r = client.patch(URL, headers=h, json={"version": 1, "areas": {"problem": {"text": "   "}}})
    assert _area(r.json()["data"], "problem")["level"] == "missing"


def test_assumptions_are_saved_and_normalised(client, db):
    _u, _s, h = _workspace(db)
    client.get(URL, headers=h)
    r = client.patch(
        URL,
        headers=h,
        json={
            "version": 1,
            "assumptions": [
                {"statement": "  Traders   will pay monthly ", "risk": "high"},
                {"statement": "Suppliers will share stock levels"},
            ],
        },
    )
    assert r.json()["data"]["assumptions"] == [
        {"statement": "Traders will pay monthly", "risk": "high"},
        {"statement": "Suppliers will share stock levels", "risk": "medium"},
    ]


# --- floors (pure) ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("key", "text", "assessed", "level"),
    [
        ("problem", "", "clear", "missing"),
        ("problem", "Too short to be clear", "clear", "rough"),
        ("problem", LONG, "clear", "clear"),
        ("problem", LONG, None, "rough"),
        ("problem", LONG, "missing", "missing"),
        (
            "alternatives",
            "People just call suppliers on WhatsApp every single morning to ask",
            "clear",
            "rough",
        ),
        (
            "alternatives",
            "WhatsApp groups with suppliers, paper ledgers, or simply doing nothing at all",
            "clear",
            "clear",
        ),
        (
            "riskiest_assumption",
            "Traders will trust a new app with their supplier relationships forever",
            "clear",
            "rough",
        ),
        (
            "riskiest_assumption",
            "Traders will pay monthly; we will test it with ten interviews and a pre-order page",
            "clear",
            "clear",
        ),
    ],
)
def test_floors_cap_the_assessed_level(key, text, assessed, level):
    from app.services.idea_brief.areas import effective_level

    assert effective_level(key, text, assessed)[0] == level


def test_an_assessed_clear_area_counts_as_clear(client, db):
    _u, s, h = _workspace(db)
    client.get(URL, headers=h)
    brief = db.query(IdeaBrief).filter_by(startup_id=s.id).one()
    areas = {k: dict(v) for k, v in brief.areas.items()}
    areas["problem"].update(
        text=LONG, assessed_level="clear", checked_at="2999-01-01T00:00:00+00:00"
    )
    brief.areas = areas
    db.flush()
    data = client.get(URL, headers=h).json()["data"]
    assert _area(data, "problem")["level"] == "clear"
    assert _area(data, "problem")["edited_since_check"] is False
    assert data["clarity"]["clear_count"] == 1


# --- versions ---------------------------------------------------------------------------------


def test_restore_writes_a_new_version(client, db):
    _u, _s, h = _workspace(db)
    seeded = _area(client.get(URL, headers=h).json()["data"], "problem")["text"]
    client.patch(URL, headers=h, json={"version": 1, "areas": {"problem": {"text": "Rewritten"}}})
    one = client.get(f"{URL}/versions/1", headers=h).json()["data"]
    assert _area(one, "problem")["text"] == seeded and one["actor_kind"] == "onboarding"
    r = client.post(f"{URL}/versions/1/restore", headers=h, json={"version": 2})
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["version"] == 3 and _area(data, "problem")["text"] == seeded
    versions = client.get(f"{URL}/versions", headers=h).json()["data"]["versions"]
    assert versions[0]["actor_kind"] == "restore"


def test_restore_unknown_version_404_and_stale_409(client, db):
    _u, _s, h = _workspace(db)
    client.get(URL, headers=h)
    assert (
        client.post(f"{URL}/versions/9/restore", headers=h, json={"version": 1}).status_code == 404
    )
    assert client.get(f"{URL}/versions/9", headers=h).status_code == 404
    r = client.post(f"{URL}/versions/1/restore", headers=h, json={"version": 7})
    assert r.status_code == 409


def test_versions_are_capped(client, db, monkeypatch):
    monkeypatch.setattr(brief_service, "MAX_BRIEF_VERSIONS", 3)
    _u, s, h = _workspace(db)
    client.get(URL, headers=h)
    for v in range(1, 6):
        client.patch(URL, headers=h, json={"version": v, "areas": {"solution": {"text": f"v{v}"}}})
    brief = db.query(IdeaBrief).filter_by(startup_id=s.id).one()
    kept = [r.version for r in db.query(IdeaBriefVersion).filter_by(brief_id=brief.id).all()]
    assert sorted(kept) == [4, 5, 6]


# --- roles (D-IDEA-2) -------------------------------------------------------------------------

READ_ONLY = [
    MembershipRole.mentor,
    MembershipRole.accountant,
    MembershipRole.legal_advisor,
    MembershipRole.business_consultant,
    MembershipRole.investor,
]


@pytest.mark.parametrize("role", [MembershipRole.founder, MembershipRole.team_member, *READ_ONLY])
def test_role_matrix(client, db, role):
    owner, s, owner_h = _workspace(db)
    client.patch(URL, headers=owner_h, json={"version": 1})  # creates the brief (no-op write)
    client.patch(URL, headers=owner_h, json={"version": 1, "areas": {"customer": {"text": "T"}}})
    if role == MembershipRole.founder:
        h = owner_h
    else:
        _m, h = _join(db, s, role)
    # every member reads the brief and its history
    got = client.get(URL, headers=h)
    assert got.status_code == 200
    assert client.get(f"{URL}/versions", headers=h).status_code == 200
    assert client.get(f"{URL}/versions/1", headers=h).status_code == 200
    # names only, never an e-mail address, whoever reads
    assert "@" not in got.text
    writes = [
        client.patch(URL, headers=h, json={"version": 2, "areas": {"solution": {"text": "S"}}}),
        client.post(f"{URL}/versions/1/restore", headers=h, json={"version": 3}),
    ]
    if role in (MembershipRole.founder, MembershipRole.team_member):
        assert [w.status_code for w in writes] == [200, 200]
        actor = "founder" if role == MembershipRole.founder else "team_member"
        assert _area(writes[0].json()["data"], "solution")["source"] == actor
    else:
        assert [w.status_code for w in writes] == [403, 403]


def test_outsider_and_other_workspace_cannot_read(client, db):
    _u, s, _h = _workspace(db)
    other_u, other_s, other_h = _workspace(db)
    stranger = create_user(db, email_verified_at=datetime.now(UTC))
    db.flush()
    assert client.get(URL, headers=_headers(stranger, s)).status_code == 403
    # another workspace's member asking with this workspace's id
    assert client.get(URL, headers=_headers(other_u, s)).status_code == 403
    # each workspace only ever sees its own brief
    client.patch(
        URL, headers=other_h, json={"version": 1, "areas": {"customer": {"text": "Other"}}}
    )
    assert db.query(IdeaBrief).filter_by(startup_id=s.id).count() == 0
    assert db.query(IdeaBrief).filter_by(startup_id=other_s.id).count() == 1


# --- summaries --------------------------------------------------------------------------------


def test_dashboard_and_validation_carry_idea_clarity_without_seeding(client, db):
    _u, s, h = _workspace(db)
    db.commit()
    dash = client.get("/api/v1/dashboard/summary", headers=h).json()["data"]["idea_clarity"]
    val = client.get("/api/v1/validation/overview", headers=h).json()["data"]["idea_clarity"]
    expected = {
        "has_brief": False,
        "clear_count": 0,
        "total": 6,
        "rough_keys": ["problem"],
        "missing_keys": ["customer", "solution", "alternatives", "why_now", "riskiest_assumption"],
    }
    assert dash == expected and val == expected
    assert db.query(IdeaBrief).filter_by(startup_id=s.id).count() == 0  # pure reads
    client.patch(URL, headers=h, json={"version": 1, "areas": {"customer": {"text": LONG}}})
    dash = client.get("/api/v1/dashboard/summary", headers=h).json()["data"]["idea_clarity"]
    assert dash["has_brief"] is True and "customer" in dash["rough_keys"]


@pytest.mark.parametrize("role", READ_ONLY)
def test_dashboard_idea_clarity_for_every_role(client, db, role):
    _u, s, _h = _workspace(db)
    _m, h = _join(db, s, role)
    db.commit()
    r = client.get("/api/v1/dashboard/summary", headers=h)
    assert r.status_code == 200
    assert r.json()["data"]["idea_clarity"]["total"] == 6


# --- concurrency (lead review M1) -------------------------------------------------------------


def test_two_patches_on_the_same_version_second_is_409(client, db):
    _u, _s, h = _workspace(db)
    client.get(URL, headers=h)
    first = client.patch(URL, headers=h, json={"version": 1, "areas": {"customer": {"text": "A"}}})
    second = client.patch(URL, headers=h, json={"version": 1, "areas": {"solution": {"text": "B"}}})
    assert first.status_code == 200 and first.json()["data"]["version"] == 2
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "BRIEF_VERSION_CONFLICT"
    data = client.get(URL, headers=h).json()["data"]
    assert data["version"] == 2 and _area(data, "solution")["text"] == ""  # B wrote nothing


def test_stale_restore_is_409_and_writes_nothing(client, db):
    _u, s, h = _workspace(db)
    client.get(URL, headers=h)
    client.patch(URL, headers=h, json={"version": 1, "areas": {"customer": {"text": "A"}}})
    r = client.post(f"{URL}/versions/1/restore", headers=h, json={"version": 1})
    assert r.status_code == 409 and r.json()["error"]["code"] == "BRIEF_VERSION_CONFLICT"
    brief = db.query(IdeaBrief).filter_by(startup_id=s.id).one()
    assert db.query(IdeaBriefVersion).filter_by(brief_id=brief.id).count() == 2


@pytest.mark.parametrize("path", ["patch", "restore"])
def test_a_lost_race_on_the_snapshot_number_is_409_not_500(client, db, path):
    """Simulates the race the row lock prevents: another writer already took snapshot number 2
    (`uq_idea_brief_version`) while this request still sees version 1. The IntegrityError must come
    back as 409 BRIEF_VERSION_CONFLICT, and the brief must be left as it was."""
    _u, s, h = _workspace(db)
    client.get(URL, headers=h)
    brief = db.query(IdeaBrief).filter_by(startup_id=s.id).one()
    db.add(
        IdeaBriefVersion(
            brief_id=brief.id, version=2, areas={}, assumptions=[], actor_kind="founder"
        )
    )
    db.flush()
    if path == "patch":
        r = client.patch(URL, headers=h, json={"version": 1, "areas": {"customer": {"text": "A"}}})
    else:
        r = client.post(f"{URL}/versions/1/restore", headers=h, json={"version": 1})
    assert r.status_code == 409, r.text
    assert r.json()["error"]["code"] == "BRIEF_VERSION_CONFLICT"
    db.expire_all()
    assert db.query(IdeaBrief).filter_by(startup_id=s.id).one().version == 1


def test_writes_read_the_brief_under_a_row_lock(db):
    from app.services.idea_brief.service import lock_brief_for_write

    _u, s, _h = _workspace(db)
    stale = brief_service.get_or_create_brief(db, s)
    db.query(IdeaBrief).filter_by(id=stale.id).update({"version": 7})  # changed underneath
    locked = lock_brief_for_write(db, s)
    assert locked.version == 7  # populate_existing: fresh values, not the stale identity map
