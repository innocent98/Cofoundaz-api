"""GET /billing/plans for platform staff: the catalogue is global, so no workspace is needed."""

from datetime import UTC, datetime

from app.core.security import create_access_token
from app.db.models.enums import StaffRole, UserStatus
from app.db.models.platform_staff import PlatformStaff
from tests.api.test_staff_users import hdr, mk_user, mk_ws
from tests.factories import create_user

URL = "/api/v1/billing/plans"


def _staff(db, revoked=False):
    u = create_user(db, status=UserStatus.active, email_verified_at=datetime.now(UTC))
    db.add(
        PlatformStaff(
            user_id=u.id,
            role=StaffRole.admin,
            scopes=["support"],
            revoked_at=datetime.now(UTC) if revoked else None,
        )
    )
    db.flush()
    return u, {"Authorization": f"Bearer {create_access_token(str(u.id))}"}


def test_staff_get_the_catalogue_without_a_workspace(client, db):
    _u, h = _staff(db)
    r = client.get(URL, headers=h)
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert {"plans", "addons"} <= set(data)
    assert all("startup_id" not in p for p in data["plans"])


def test_staff_catalogue_equals_a_founders(client, db):
    founder = mk_user(db)
    ws = mk_ws(db, founder, name="Acme")
    _u, h = _staff(db)
    mine = client.get(URL, headers={**hdr(founder), "X-Workspace-Id": str(ws.id)})
    assert mine.status_code == 200, mine.text
    assert client.get(URL, headers=h).json()["data"] == mine.json()["data"]


def test_staff_ignore_a_workspace_header(client, db):
    founder = mk_user(db)
    ws = mk_ws(db, founder, name="Acme")
    _u, h = _staff(db)
    r = client.get(URL, headers={**h, "X-Workspace-Id": str(ws.id)})
    assert r.status_code == 200, r.text


def test_non_staff_without_a_workspace_header_still_get_422(client, db):
    r = client.get(URL, headers=hdr(mk_user(db)))
    assert r.status_code == 422, r.text


def test_non_staff_outside_the_workspace_still_get_403(client, db):
    ws = mk_ws(db, mk_user(db), name="Acme")
    r = client.get(URL, headers={**hdr(mk_user(db)), "X-Workspace-Id": str(ws.id)})
    assert r.status_code == 403, r.text


def test_revoked_staff_are_ordinary_users(client, db):
    _u, h = _staff(db, revoked=True)
    assert client.get(URL, headers=h).status_code == 422


def test_anonymous_is_401(client, db):
    assert client.get(URL).status_code == 401
