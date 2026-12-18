"""Tools directory, slice API A (design 2026-12-18 §4-5): the founder list and click count, Admin ›
Tools CRUD, reorder and logo, and who may call what."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func

from app.db.models.audit import AuditLog
from app.db.models.enums import (
    MembershipRole,
    StaffRole,
    ToolCategory,
    ToolClickKind,
    ToolPrice,
)
from app.db.models.tool import Tool, ToolClick
from app.main import app
from app.schemas.tools import check_public_https_url
from tests.api.test_staff_access import (  # noqa: F401  (autouse fixtures come with the import)
    _clean_redis_keys,
    _mfa_key,
    hdr,
    mk_staff,
    mk_user,
)
from tests.factories import create_membership, create_startup

T = "/api/v1/tools"
A = "/api/v1/admin/tools"
REASON = "Adding a tool founders asked for"

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 64


def mk_tool(db, name="GitHub", **kw) -> Tool:
    t = Tool(
        slug=kw.pop("slug", name.lower().replace(" ", "-")),
        name=name,
        one_liner=kw.pop("one_liner", f"{name} does a thing."),
        category=kw.pop("category", ToolCategory.code_development),
        price=kw.pop("price", ToolPrice.free_plan),
        url=kw.pop("url", "https://example.com"),
        **kw,
    )
    db.add(t)
    db.flush()
    return t


def moderator(db):
    u, _ = mk_staff(db, role=StaffRole.admin, scopes=["moderation"])
    return hdr(u)


def new_tool(**kw):
    return {
        "name": "Linear",
        "one_liner": "Track issues and plan sprints.",
        "category": "productivity",
        "price": "free_plan",
        "url": "https://linear.app",
        "reason": REASON,
        **kw,
    }


# ---------------- who may read and write ----------------


@pytest.mark.parametrize("role", list(MembershipRole))
def test_every_workspace_role_can_read_without_a_workspace_header(client, db, role):
    owner = mk_user(db)
    s = create_startup(db, owner=owner)
    member = mk_user(db)
    create_membership(db, member, s, role=role)
    mk_tool(db)
    db.flush()
    r = client.get(T, headers=hdr(member))
    assert r.status_code == 200, r.text
    assert [t["name"] for t in r.json()["data"]["tools"]] == ["GitHub"]


def test_a_user_with_no_workspace_can_read(client, db):
    mk_tool(db)
    r = client.get(T, headers=hdr(mk_user(db)))
    assert r.status_code == 200
    assert len(r.json()["data"]["categories"]) == len(ToolCategory)


def test_signed_out_gets_401(client, db):
    assert client.get(T).status_code == 401
    t = mk_tool(db)
    assert client.post(f"{T}/{t.id}/click", json={"kind": "visit"}).status_code == 401


def test_non_staff_get_the_hidden_404_on_admin(client, db):
    t = mk_tool(db)
    founder = mk_user(db)
    create_membership(db, founder, create_startup(db, owner=founder))
    for who in (None, founder):
        h = hdr(who) if who else {}
        for method, url in (
            ("get", A),
            ("post", A),
            ("patch", f"{A}/{t.id}"),
            ("post", f"{A}/{t.id}/hide"),
            ("put", f"{A}/order"),
        ):
            r = getattr(client, method)(url, headers=h)
            assert r.status_code == 404 and r.json() == {"detail": "Not Found"}, (who, url)


def test_an_admin_without_moderation_gets_403(client, db):
    u, _ = mk_staff(db, role=StaffRole.admin, scopes=["support", "billing"])
    t = mk_tool(db)
    for method, url, body in (
        ("get", A, None),
        ("post", A, new_tool()),
        ("patch", f"{A}/{t.id}", {"reason": REASON, "name": "X"}),
        ("post", f"{A}/{t.id}/hide", {"reason": REASON}),
        ("put", f"{A}/order", {"ids": [str(t.id)], "reason": REASON}),
    ):
        kw = {"json": body} if body is not None else {}
        r = client.request(method.upper(), url, headers=hdr(u), **kw)
        assert r.status_code == 403, (url, r.text)
        assert r.json()["error"]["code"] == "FORBIDDEN"


def test_moderation_admin_and_super_admin_can_list(client, db):
    mk_tool(db)
    sa, _ = mk_staff(db, role=StaffRole.super_admin)
    for h in (moderator(db), hdr(sa)):
        r = client.get(A, headers=h)
        assert r.status_code == 200
        assert r.json()["data"]["tools"][0]["clicks"] == {
            "last_7_days": 0,
            "last_30_days": 0,
            "all_time": 0,
        }


# ---------------- founder list ----------------


def test_featured_first_then_sort_order_then_name_and_hidden_left_out(client, db):
    mk_tool(db, "Zed", sort_order=1)
    mk_tool(db, "alpha", sort_order=1)
    mk_tool(db, "Beta", sort_order=0)
    mk_tool(db, "Luran AI", featured=True, sort_order=9, maker="by Beyric")
    mk_tool(db, "Hidden", active=False, sort_order=0)
    r = client.get(T, headers=hdr(mk_user(db)))
    tools = r.json()["data"]["tools"]
    assert [t["name"] for t in tools] == ["Luran AI", "Beta", "alpha", "Zed"]
    assert tools[0]["maker"] == "by Beyric" and tools[0]["featured"] is True
    assert "active" not in tools[0] and "sort_order" not in tools[0]


def test_filter_by_category_and_search_name_or_description(client, db):
    mk_tool(db, "Paystack", category=ToolCategory.payments, one_liner="Take card payments.")
    mk_tool(db, "Figma", category=ToolCategory.design, description="Design with your team.")
    mk_tool(db, "100%_tool", category=ToolCategory.ai)
    h = hdr(mk_user(db))

    def names(**params):
        return [t["name"] for t in client.get(T, headers=h, params=params).json()["data"]["tools"]]

    assert names(category="payments") == ["Paystack"]
    assert names(q="card") == ["Paystack"]
    assert names(q="TEAM") == ["Figma"]
    assert names(q="%") == ["100%_tool"]  # taken literally, not as a wildcard
    assert names(q="card", category="design") == []
    assert client.get(T, headers=h, params={"category": "crypto"}).status_code == 422


def test_list_is_capped_at_200(client, db):
    for i in range(205):
        mk_tool(db, f"Tool {i:03d}", slug=f"tool-{i:03d}")
    r = client.get(T, headers=hdr(mk_user(db)))
    assert len(r.json()["data"]["tools"]) == 200


# ---------------- clicks ----------------


def test_click_is_counted_and_tied_to_the_callers_workspace(client, db):
    u = mk_user(db)
    s = create_startup(db, owner=u)
    create_membership(db, u, s)
    t = mk_tool(db, connect_route="/finance/integrations")
    r = client.post(f"{T}/{t.id}/click", json={"kind": "visit"}, headers=hdr(u))
    assert r.status_code == 204 and r.content == b""
    r = client.post(
        f"{T}/{t.id}/click",
        json={"kind": "connect"},
        headers={**hdr(u), "X-Workspace-Id": str(s.id)},
    )
    assert r.status_code == 204
    # Someone else's workspace id is ignored, not trusted.
    other = create_startup(db, owner=mk_user(db))
    r = client.post(
        f"{T}/{t.id}/click",
        json={"kind": "visit"},
        headers={**hdr(u), "X-Workspace-Id": str(other.id)},
    )
    assert r.status_code == 204
    rows = db.query(ToolClick).filter(ToolClick.tool_id == t.id).order_by(ToolClick.at).all()
    assert sorted((c.kind, c.startup_id) for c in rows) == sorted(
        [(ToolClickKind.visit, None), (ToolClickKind.connect, s.id), (ToolClickKind.visit, None)]
    )
    assert {c.user_id for c in rows} == {u.id}


def test_click_refusals(client, db):
    h = hdr(mk_user(db))
    plain = mk_tool(db)
    hidden = mk_tool(db, "Gone", active=False)
    r = client.post(f"{T}/{plain.id}/click", json={"kind": "connect"}, headers=h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "TOOL_HAS_NO_CONNECT"
    r = client.post(f"{T}/{hidden.id}/click", json={"kind": "visit"}, headers=h)
    assert r.status_code == 404 and r.json()["error"]["code"] == "TOOL_NOT_FOUND"
    r = client.post(f"{T}/{uuid.uuid4()}/click", json={"kind": "visit"}, headers=h)
    assert r.status_code == 404
    r = client.post(f"{T}/{plain.id}/click", json={"kind": "share"}, headers=h)
    assert r.status_code == 422


def test_click_is_rate_limited_per_user(client, db):
    t = mk_tool(db)
    a, b = hdr(mk_user(db)), hdr(mk_user(db))
    db.commit()
    app.state.limiter.enabled = True
    app.state.limiter.reset()
    try:
        codes = [
            client.post(f"{T}/{t.id}/click", json={"kind": "visit"}, headers=a).status_code
            for _ in range(61)
        ]
        other = client.post(f"{T}/{t.id}/click", json={"kind": "visit"}, headers=b).status_code
    finally:
        app.state.limiter.enabled = False
        app.state.limiter.reset()
    assert codes[:60] == [204] * 60
    assert codes[60] == 429
    assert other == 204  # the limit is per user, not per address


def test_admin_list_counts_clicks_by_window(client, db):
    t = mk_tool(db)
    quiet = mk_tool(db, "Quiet")
    now = datetime.now(UTC)
    for days in (1, 2, 10, 40):
        db.add(ToolClick(tool_id=t.id, kind=ToolClickKind.visit, at=now - timedelta(days=days)))
    db.flush()
    tools = {x["name"]: x for x in client.get(A, headers=moderator(db)).json()["data"]["tools"]}
    assert tools["GitHub"]["clicks"] == {"last_7_days": 2, "last_30_days": 3, "all_time": 4}
    assert tools[quiet.name]["clicks"]["all_time"] == 0


# ---------------- create and edit ----------------


def test_create_writes_an_audit_row_with_the_reason_and_lands_last(client, db):
    mk_tool(db, sort_order=4)
    h = moderator(db)
    r = client.post(A, json=new_tool(maker="by Beyric", featured=True), headers=h)
    assert r.status_code == 201, r.text
    data = r.json()["data"]
    assert data["slug"] == "linear" and data["sort_order"] == 5 and data["active"] is True
    assert data["category_label"] == "Productivity" and data["maker"] == "by Beyric"
    audit = db.query(AuditLog).filter(AuditLog.action == "tools.tool.created").one()
    assert audit.reason == REASON and str(audit.entity_id) == data["id"]


def test_create_derives_a_free_slug(client, db):
    mk_tool(db, "Other", slug="linear")
    r = client.post(A, json=new_tool(), headers=moderator(db))
    assert r.status_code == 201 and r.json()["data"]["slug"] == "linear-2"


def test_names_unique_ignoring_case_and_slugs_unique(client, db):
    mk_tool(db, "Linear", slug="linear")
    h = moderator(db)
    r = client.post(A, json=new_tool(name="LINEAR"), headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "TOOL_NAME_TAKEN"
    r = client.post(A, json=new_tool(name="Linear Two", slug="linear"), headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "TOOL_SLUG_TAKEN"
    other = mk_tool(db, "Notion")
    r = client.patch(f"{A}/{other.id}", json={"name": "linear", "reason": REASON}, headers=h)
    assert r.status_code == 409
    # Renaming a tool to its own name in another case is fine.
    r = client.patch(f"{A}/{other.id}", json={"name": "NOTION", "reason": REASON}, headers=h)
    assert r.status_code == 200 and r.json()["data"]["name"] == "NOTION"
    # The session is still usable after the refusals.
    assert client.get(A, headers=h).status_code == 200


@pytest.mark.parametrize(
    "override",
    [
        {"url": "http://linear.app"},
        {"url": "javascript:alert(1)"},
        {"url": "https://localhost/x"},
        {"url": "https://127.0.0.1"},
        {"url": "https://10.0.0.5/admin"},
        {"url": "https://192.168.1.1"},
        {"url": "https://intranet"},
        {"url": "https://box.internal"},
        {"url": "https://user:pw@linear.app"},
        {"url": "https://" + "a" * 500 + ".com"},
        {"connect_route": "/settings"},
        {"connect_route": "https://evil.example.com"},
        {"maker": "Built by Cofoundaz"},
        {"maker": "x" * 61},
        {"slug": "Has Spaces"},
        {"category": "crypto"},
        {"price": "freemium"},
        {"name": ""},
        {"name": "n" * 81},
        {"one_liner": "o" * 161},
        {"description": "d" * 1001},
        {"reason": "too short"},
        {"surprise": True},
    ],
)
def test_create_validation(client, db, override):
    r = client.post(A, json=new_tool(**override), headers=moderator(db))
    assert r.status_code == 422, r.text
    assert db.query(func.count(Tool.id)).scalar() == 0


@pytest.mark.parametrize(
    "url",
    ["https://linear.app", "https://www.luranai.com", "https://8.8.8.8/x", "https://a.b.c/d?q=1"],
)
def test_public_https_urls_pass(url):
    assert check_public_https_url(url) == url


def test_patch_changes_only_what_is_sent_and_audits_the_fields(client, db):
    t = mk_tool(db, maker="by Beyric", connect_route="/finance/integrations")
    h = moderator(db)
    r = client.patch(
        f"{A}/{t.id}",
        json={"price": "paid", "maker": None, "connect_route": None, "reason": REASON},
        headers=h,
    )
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["price"] == "paid" and data["maker"] is None and data["connect_route"] is None
    assert data["name"] == "GitHub"
    audit = db.query(AuditLog).filter(AuditLog.action == "tools.tool.updated").one()
    assert audit.details == {"fields": ["connect_route", "maker", "price"]}
    assert audit.reason == REASON


def test_patch_refusals(client, db):
    t = mk_tool(db)
    h = moderator(db)
    r = client.patch(f"{A}/{t.id}", json={"reason": REASON}, headers=h)
    assert r.status_code == 422
    r = client.patch(f"{A}/{t.id}", json={"name": None, "reason": REASON}, headers=h)
    assert r.status_code == 422
    r = client.patch(f"{A}/{t.id}", json={"url": "http://x.com", "reason": REASON}, headers=h)
    assert r.status_code == 422
    r = client.patch(f"{A}/{t.id}", json={"name": "X"}, headers=h)
    assert r.status_code == 422  # no reason
    r = client.patch(f"{A}/{uuid.uuid4()}", json={"name": "X", "reason": REASON}, headers=h)
    assert r.status_code == 404 and r.json()["error"]["code"] == "TOOL_NOT_FOUND"


def test_hide_and_show(client, db):
    t = mk_tool(db)
    h = moderator(db)
    founder = hdr(mk_user(db))
    r = client.post(f"{A}/{t.id}/hide", json={"reason": REASON}, headers=h)
    assert r.status_code == 200 and r.json()["data"]["active"] is False
    assert client.get(T, headers=founder).json()["data"]["tools"] == []
    # Still in the Admin list.
    assert [x["name"] for x in client.get(A, headers=h).json()["data"]["tools"]] == ["GitHub"]
    r = client.post(f"{A}/{t.id}/show", json={"reason": REASON}, headers=h)
    assert r.status_code == 200 and r.json()["data"]["active"] is True
    assert len(client.get(T, headers=founder).json()["data"]["tools"]) == 1
    actions = [a.action for a in db.query(AuditLog).order_by(AuditLog.created_at)]
    assert actions[-2:] == ["tools.tool.hidden", "tools.tool.shown"]
    r = client.post(f"{A}/{t.id}/hide", json={}, headers=h)
    assert r.status_code == 422


def test_reorder_needs_every_id_once(client, db):
    a, b = mk_tool(db, "A", sort_order=0), mk_tool(db, "B", sort_order=1)
    c = mk_tool(db, "C", sort_order=2, active=False)
    h = moderator(db)
    r = client.put(
        f"{A}/order", json={"ids": [str(c.id), str(b.id), str(a.id)], "reason": REASON}, headers=h
    )
    assert r.status_code == 200, r.text
    assert [x["name"] for x in r.json()["data"]["tools"]] == ["C", "B", "A"]
    assert [x["name"] for x in client.get(T, headers=hdr(mk_user(db))).json()["data"]["tools"]] == [
        "B",
        "A",
    ]
    audit = db.query(AuditLog).filter(AuditLog.action == "tools.order.updated").one()
    assert audit.reason == REASON and len(audit.details["ids"]) == 3
    for ids in ([a.id, b.id], [a.id, b.id, c.id, a.id], [a.id, b.id, uuid.uuid4()]):
        r = client.put(
            f"{A}/order", json={"ids": [str(i) for i in ids], "reason": REASON}, headers=h
        )
        assert r.status_code == 422 and r.json()["error"]["code"] == "TOOL_ORDER_MISMATCH"


# ---------------- logo ----------------


@pytest.mark.parametrize(
    ("content", "ctype", "ext"),
    [(PNG, "image/png", "png"), (JPEG, "image/jpeg", "jpg"), (WEBP, "image/webp", "webp")],
)
def test_logo_upload(client, db, content, ctype, ext):
    t = mk_tool(db)
    r = client.post(
        f"{A}/{t.id}/logo",
        files={"file": (f"logo.{ext}", content, ctype)},
        data={"reason": REASON},
        headers=moderator(db),
    )
    assert r.status_code == 200, r.text
    url = r.json()["data"]["logo_url"]
    assert f"tools/{t.id}/" in url and url.endswith(f".{ext}")
    audit = db.query(AuditLog).filter(AuditLog.action == "tools.tool.logo_updated").one()
    assert audit.reason == REASON


@pytest.mark.parametrize(
    ("content", "ctype"),
    [
        (
            b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
            "image/svg+xml",
        ),
        (b"<html>not an image</html>", "image/png"),
        (b"RIFF\x00\x00\x00\x00WAVEfmt ", "image/webp"),
        (PNG + b"\x00" * (1024 * 1024), "image/png"),
        (b"GIF89a", "image/gif"),
    ],
)
def test_logo_refusals(client, db, content, ctype):
    t = mk_tool(db)
    r = client.post(
        f"{A}/{t.id}/logo",
        files={"file": ("logo", content, ctype)},
        data={"reason": REASON},
        headers=moderator(db),
    )
    assert r.status_code == 422, r.text
    db.refresh(t)
    assert t.logo_url is None


def test_logo_needs_a_reason_and_a_real_tool(client, db):
    t = mk_tool(db)
    h = moderator(db)
    files = {"file": ("logo.png", PNG, "image/png")}
    r = client.post(f"{A}/{t.id}/logo", files=files, data={"reason": "short"}, headers=h)
    assert r.status_code == 422
    r = client.post(f"{A}/{uuid.uuid4()}/logo", files=files, data={"reason": REASON}, headers=h)
    assert r.status_code == 404


def test_field_messages_read_as_written(client, db):
    r = client.post(A, json=new_tool(url="http://linear.app"), headers=moderator(db))
    assert r.json()["error"]["field_errors"] == [
        {"field": "url", "message": "The link must start with https://."}
    ]
