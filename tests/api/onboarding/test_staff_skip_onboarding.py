"""SO4: platform staff never go through founder onboarding and never get a founder workspace."""

from datetime import UTC, datetime, timedelta

import pytest
from cryptography.fernet import Fernet

from app.core.config import settings
from app.core.security import create_access_token
from app.db.models.enums import StaffRole, UserStatus
from app.db.models.platform_staff import PlatformStaff
from app.db.models.startup import Startup
from tests.api.test_staff_users import hdr, mk_staff, mk_user, mk_ws
from tests.factories import create_user

ONB = "/api/v1/onboarding"


@pytest.fixture(autouse=True)
def _mfa_key(monkeypatch):
    # The console's own staff (mk_staff) need TOTP, which needs a key to encrypt the secret.
    monkeypatch.setattr(settings, "MFA_ENCRYPTION_KEY", Fernet.generate_key().decode())


def _staff(db, role=StaffRole.admin):
    u = create_user(db, status=UserStatus.active, email_verified_at=datetime.now(UTC))
    scopes = ["support"] if role == StaffRole.admin else []
    db.add(PlatformStaff(user_id=u.id, role=role, scopes=scopes))
    db.flush()
    return u, {"Authorization": f"Bearer {create_access_token(str(u.id))}"}


def _owned(db, u):
    return db.query(Startup).filter(Startup.created_by == u.id).count()


@pytest.mark.parametrize("role", [StaffRole.admin, StaffRole.super_admin])
def test_me_reports_the_staff_role(client, db, role):
    u, h = _staff(db, role)
    me = client.get("/api/v1/auth/me", headers=h).json()["data"]
    assert me["staff_role"] == role.value


def test_me_staff_role_is_null_for_a_founder_and_after_a_revoke(client, db):
    founder = mk_user(db)
    assert client.get("/api/v1/auth/me", headers=hdr(founder)).json()["data"]["staff_role"] is None
    u, h = _staff(db)
    db.query(PlatformStaff).filter_by(user_id=u.id).one().revoked_at = datetime.now(UTC)
    db.flush()
    assert client.get("/api/v1/auth/me", headers=h).json()["data"]["staff_role"] is None


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("get", "/state", None),
        ("patch", "/state", {"step": 1, "full_name": "Staff Person"}),
        ("post", "/complete", None),
        ("post", "/invites", {"invites": []}),
    ],
)
def test_staff_never_get_a_founder_workspace(client, db, method, path, body):
    # Even before turning 2FA on: a staff row alone is enough to skip the wizard.
    u, h = _staff(db)
    kw = {"json": body} if body is not None else {}
    r = getattr(client, method)(f"{ONB}{path}", headers=h, **kw)
    assert r.status_code == 409, r.text
    assert r.json()["error"]["code"] == "ONBOARDING_NOT_FOR_STAFF"
    assert _owned(db, u) == 0


def test_a_founder_still_gets_a_draft(client, db):
    founder = mk_user(db)
    r = client.get(f"{ONB}/state", headers=hdr(founder))
    assert r.status_code == 200, r.text
    assert r.json()["data"]["startup"]["id"]
    assert _owned(db, founder) == 1


def test_staff_who_already_own_a_workspace_get_it_back(client, db):
    # A workspace from before the fix (or a dual-role founder's own) is returned, never a 409.
    u, h = _staff(db)
    ws = mk_ws(db, u, name="Mine")
    ws.profile.onboarding_completed_at = datetime.now(UTC)  # finished: a real dual-role workspace
    db.flush()
    r = client.get(f"{ONB}/state", headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["data"]["startup"]["id"] == str(ws.id)
    assert _owned(db, u) == 1


def test_revoked_staff_can_start_a_startup(client, db):
    u, h = _staff(db)
    db.query(PlatformStaff).filter_by(user_id=u.id).one().revoked_at = datetime.now(UTC)
    db.flush()
    r = client.get(f"{ONB}/state", headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["data"]["startup"]["id"]
    assert _owned(db, u) == 1


def test_only_staff_ghost_drafts_and_staff_signups_are_left_out_of_the_kpis(client, db):
    viewer = mk_staff(db)
    base = client.get("/api/v1/admin/dashboard/kpis", headers=hdr(viewer)).json()["data"]
    now = datetime.now(UTC)
    # A ghost draft left by a staff sign-in before this fix: never onboarded, never counts.
    ghost_owner = mk_staff(db)
    mk_ws(db, ghost_owner, name="Ghost")
    # A dual-role staff member's real, onboarded, paid workspace: counts like any customer.
    dual = mk_staff(db)
    real_staff = mk_ws(db, dual, name="StaffCo", plan="growth", status="active")
    # An ordinary founder's onboarded workspace.
    real = mk_ws(db, mk_user(db), name="Real")
    for ws in (real_staff, real):
        ws.created_at = now - timedelta(days=1)
        ws.profile.onboarding_completed_at = now - timedelta(hours=1)
    db.flush()
    k = client.get("/api/v1/admin/dashboard/kpis", headers=hdr(viewer)).json()["data"]
    assert k["total_workspaces"]["value"] == base["total_workspaces"]["value"] + 2
    assert k["total_workspaces"]["new_in_window"] == base["total_workspaces"]["new_in_window"] + 2
    assert k["activation_rate"]["activated"] == base["activation_rate"]["activated"] + 2
    assert (
        k["paid_conversion"]["paying_workspaces"]
        == base["paid_conversion"]["paying_workspaces"] + 1
    )
    signups = sum(d["signups"] for d in k["signups_series"])
    # Two staff (ghost owner, dual) and one founder signed up since `base`: only the founder counts.
    assert signups == sum(d["signups"] for d in base["signups_series"]) + 1


# ---------------------------------------------------- revoke -> sign in -> reinstate -> sign in

SA = "/api/v1/super-admin"


def _sa_post(client, sa, path, body):
    import pyotp

    from app.core.redis import get_redis

    for k in get_redis().scan_iter("staff_stepup_used:*"):  # one fresh code per call
        get_redis().delete(k)
    body = {"reason": "Re-walk revoke and reinstate check", **body}
    body["totp_code"] = pyotp.TOTP(sa.test_secret).now()
    return client.post(f"{SA}{path}", json=body, headers=hdr(sa))


def _sign_in(client, h):
    """What the FE does after sign-in: read /auth/me, then (if it decides to) the wizard state."""
    me = client.get("/api/v1/auth/me", headers=h).json()["data"]
    state = client.get(f"{ONB}/state", headers=h)
    return me, state


def test_reinstated_staff_go_back_to_the_console_not_onboarding(client, db):
    sa = mk_staff(db, StaffRole.super_admin)
    target = mk_staff(db)
    h = hdr(target)
    row = db.query(PlatformStaff).filter_by(user_id=target.id).one()

    assert _sa_post(client, sa, f"/staff/{row.id}/revoke", {}).status_code == 200
    # Revoked: an ordinary user, so the FE sends them to /onboarding, which makes a draft.
    me, state = _sign_in(client, h)
    assert me["staff_role"] is None
    assert state.status_code == 200, state.text
    assert _owned(db, target) == 1

    r = _sa_post(
        client, sa, "/staff", {"email": target.email, "role": "admin", "scopes": ["support"]}
    )
    assert r.status_code == 201, r.text
    # Reinstated: staff again. The untouched draft is hidden from /auth/me (so the FE's
    # staff-with-no-workspace rule lands them on the console) and onboarding refuses them.
    me, state = _sign_in(client, h)
    assert me["staff_role"] == "admin"
    assert me["memberships"] == [] and me["active_workspace_id"] is None
    assert state.status_code == 409, state.text
    assert state.json()["error"]["code"] == "ONBOARDING_NOT_FOR_STAFF"
    # The stray draft is kept (nothing is deleted) and stays out of the KPIs (SO4).
    assert _owned(db, target) == 1


def test_staff_who_saved_step_one_while_revoked_still_go_to_the_console(client, db):
    # Staff never onboard: a draft they got as far as saving step 1 on (name set, step 2) while
    # revoked is hidden once they are staff again, but kept, not deleted.
    u, h = _staff(db)
    ws = mk_ws(db, u, name="Half Done")
    ws.profile.onboarding_step = 2
    db.flush()
    me = client.get("/api/v1/auth/me", headers=h).json()["data"]
    assert me["memberships"] == [] and me["active_workspace_id"] is None
    r = client.get(f"{ONB}/state", headers=h)
    assert r.status_code == 409, r.text
    assert r.json()["error"]["code"] == "ONBOARDING_NOT_FOR_STAFF"
    assert _owned(db, u) == 1 and ws.name == "Half Done"


def test_a_staff_member_who_finished_their_own_onboarding_keeps_the_workspace(client, db):
    u, h = _staff(db)
    ws = mk_ws(db, u, name="Done Co")
    ws.profile.onboarding_step = 6
    ws.profile.onboarding_completed_at = datetime.now(UTC)
    db.flush()
    me = client.get("/api/v1/auth/me", headers=h).json()["data"]
    assert me["active_workspace_id"] == str(ws.id)
    assert client.get(f"{ONB}/state", headers=h).status_code == 200


def test_a_staff_member_who_joined_a_workspace_keeps_it(client, db):
    # Hiding applies only to their own untouched draft, never to a workspace they joined.
    from tests.api.test_staff_users import member

    u, h = _staff(db)
    ws = mk_ws(db, mk_user(db), name="TheirCo")
    member(db, ws, u)
    me = client.get("/api/v1/auth/me", headers=h).json()["data"]
    assert [m["startup_id"] for m in me["memberships"]] == [str(ws.id)]


def _staff_with_ghost(db):
    u, h = _staff(db)
    ghost = mk_ws(db, u, name=None)  # untouched: no name, step 1, never completed
    db.flush()
    return u, h, ghost


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("get", "/state", None),
        ("patch", "/state", {"step": 1, "full_name": "Staff Person"}),
        ("post", "/complete", None),
        ("post", "/invites", {"invites": []}),
    ],
)
def test_staff_with_a_ghost_draft_are_refused_on_every_route(client, db, method, path, body):
    u, h, ghost = _staff_with_ghost(db)
    kw = {"json": body} if body is not None else {}
    r = getattr(client, method)(f"{ONB}{path}", headers=h, **kw)
    assert r.status_code == 409, r.text
    assert r.json()["error"]["code"] == "ONBOARDING_NOT_FOR_STAFF"
    assert _owned(db, u) == 1 and ghost.name is None  # untouched, not replaced


def test_staff_with_a_ghost_who_joined_a_workspace_get_the_member_state(client, db):
    from tests.api.test_staff_users import member

    u, h, _ghost = _staff_with_ghost(db)
    ws = mk_ws(db, mk_user(db), name="TheirCo")
    ws.profile.onboarding_completed_at = datetime.now(UTC)
    member(db, ws, u)
    me = client.get("/api/v1/auth/me", headers=h).json()["data"]
    assert me["active_workspace_id"] == str(ws.id)
    for headers in (h, {**h, "X-Workspace-Id": str(ws.id)}):
        r = client.get(f"{ONB}/state", headers=headers)
        assert r.status_code == 200, r.text
        data = r.json()["data"]
        assert data["completed"] is True and data["startup"]["id"] == str(ws.id)
