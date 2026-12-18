"""Live: Tools directory, slice API A (design 2026-12-18). The seeded list as every role sees it,
search and filter, Visit / Connect click counting, and Admin › Tools: create, validation, edit,
hide/show, reorder, logo upload and click counts, plus who is turned away.

One real server on a database every other journey shares: this journey's tool gets a unique name,
and the order it changes is put back at the end. Responses go to e2e/_captures/tools/ and are the
verbatim source of docs/fe-integration-guide-tools.md.
"""

import os
import subprocess
import sys
import time
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pyotp

T = "/api/v1/tools"
A = "/api/v1/admin/tools"
S = "/api/v1/super-admin"
REASON = "Founders asked for an issue tracker"
SEEDED = ["Luran AI", "Note Taker", "GitHub", "Paystack", "Flutterwave"]
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def _auth(t: str) -> dict:
    return {"Authorization": f"Bearer {t}"}


class Authenticator:
    """A phone's authenticator app: a code not yet spent on a step-up."""

    def __init__(self, secret: str) -> None:
        self.totp = pyotp.TOTP(secret)
        self.used: set[str] = set()

    def fresh(self) -> str:
        for _ in range(80):
            now = datetime.now(UTC)
            for k in (0, -1, 1):
                c = self.totp.at(now + timedelta(seconds=30 * k))
                if c not in self.used:
                    self.used.add(c)
                    return c
            time.sleep(1)
        raise AssertionError("no unused authenticator code became available")


def _enroll(http: httpx.Client, u: dict) -> Authenticator:
    login = http.post("/api/v1/auth/login", json=u).json()["data"]
    auth = _auth(login["access_token"])
    secret = http.post("/api/v1/auth/mfa/totp/setup", headers=auth).json()["data"]["secret"]
    r = http.post(
        "/api/v1/auth/mfa/totp/verify", json={"code": pyotp.TOTP(secret).now()}, headers=auth
    )
    assert r.status_code == 200, r.text
    return Authenticator(secret)


def _sign_in(http: httpx.Client, u: dict, app: Authenticator) -> dict:
    gate = http.post("/api/v1/auth/login", json=u).json()["data"]
    r = http.post(
        "/api/v1/auth/mfa/challenge",
        json={"mfa_ticket": gate["mfa_ticket"], "code": app.totp.now()},
    )
    assert r.status_code == 200, r.text
    return _auth(r.json()["data"]["access_token"])


def _login(http: httpx.Client, u: dict) -> dict:
    return _auth(http.post("/api/v1/auth/login", json=u).json()["data"]["access_token"])


def _onboard(c: httpx.Client, auth: dict, name: str, investor_email: str) -> str:
    """Onboard a founder. Investors are invited during onboarding only (team invites refuse them)."""
    c.get("/api/v1/onboarding/state", headers=auth)
    c.patch("/api/v1/onboarding/state", headers=auth, json={"step": 1, "full_name": "Ada Obi"})
    c.patch("/api/v1/onboarding/state", headers=auth, json={"step": 2, "name": name})
    c.patch(
        "/api/v1/onboarding/state",
        headers=auth,
        json={"step": 3, "industry": "Fintech", "business_model": "b2b", "stage": "idea"},
    )
    c.patch(
        "/api/v1/onboarding/state", headers=auth, json={"step": 4, "goals": ["Get first customers"]}
    )
    inv = c.post(
        "/api/v1/onboarding/invites",
        headers=auth,
        json={"invites": [{"email": investor_email, "role": "investor"}]},
    )
    assert inv.status_code == 200, inv.text
    assert c.post("/api/v1/onboarding/complete", headers=auth).status_code == 200
    return c.get("/api/v1/auth/me", headers=auth).json()["data"]["active_workspace_id"]


def _join(c: httpx.Client, wh: dict, role: str, unique_email, mailbox, email=None) -> dict:
    """Invite `role` to the founder's workspace (unless `email` was already invited) and accept
    as a freshly verified user."""
    if email is None:
        email = unique_email(role)
        r = c.post(
            "/api/v1/team/invitations",
            headers=wh,
            json={"invites": [{"email": email, "role": role}]},
        )
        assert r.status_code == 200, r.text
    token = mailbox.latest_token_for(email, subject_contains="invited")
    pw = f"Ev-{uuid.uuid4().hex[:12]}-9"
    c.post("/api/v1/auth/signup", json={"email": email, "password": pw, "accepted_terms": True})
    c.post(
        "/api/v1/auth/verify",
        json={"token": mailbox.latest_token_for(email, subject_contains="Verify")},
    )
    auth = _login(c, {"email": email, "password": pw})
    acc = c.post("/api/v1/invitations/accept", headers=auth, json={"token": token})
    assert acc.status_code == 200, acc.text
    return auth


def _names(resp: httpx.Response) -> list[str]:
    return [t["name"] for t in resp.json()["data"]["tools"]]


def test_tools_journey(
    http: httpx.Client, make_verified_user, unique_email, mailbox, capture, capture_json
):
    # ---- people: a founder with a team member, mentor and investor; a Super Admin; an Admin
    # with `moderation`; an Admin with `support` only ---------------------------------------
    founder_u = make_verified_user(http)
    founder = _login(http, founder_u)
    investor_email = unique_email("investor")
    ws = _onboard(http, founder, "Tools Co", investor_email)
    fw = {**founder, "X-Workspace-Id": ws}
    members = {
        role: _join(http, fw, role, unique_email, mailbox) for role in ("team_member", "mentor")
    }
    members["investor"] = _join(http, fw, "investor", unique_email, mailbox, investor_email)

    owner = make_verified_user(http)
    owner_app = _enroll(http, owner)
    run = subprocess.run(
        [sys.executable, "-m", "app.scripts.create_super_admin", owner["email"]],
        capture_output=True,
        text=True,
        env=os.environ,
    )
    assert run.returncode == 0, run.stderr
    sa = _sign_in(http, owner, owner_app)

    def make_admin(scopes: list[str]) -> dict:
        u = make_verified_user(http)
        app = _enroll(http, u)
        r = http.post(
            f"{S}/staff",
            json={
                "email": u["email"],
                "role": "admin",
                "scopes": scopes,
                "reason": "Staffing the Tools directory",
                "totp_code": owner_app.fresh(),
            },
            headers=sa,
        )
        assert r.status_code in (200, 201), r.text
        return _sign_in(http, u, app)

    mod = make_admin(["moderation"])
    support_only = make_admin(["support"])

    # ---- founder side: every role reads the seeded list, no workspace header ----------------
    r = http.get(T, headers=founder)
    assert r.status_code == 200, r.text
    assert _names(r)[:5] == SEEDED
    luran = r.json()["data"]["tools"][0]
    assert luran["featured"] is True and luran["maker"] is None
    # 0122: seeded tools point at the FE's static logos; Paystack has none yet.
    logos = {t["slug"]: t["logo_url"] for t in r.json()["data"]["tools"]}
    assert logos["luran-ai"] == "/tools/logos/luran-ai.png" and logos["paystack"] is None
    assert "cofoundaz" not in r.text.lower()  # D-TOOL-4: nothing claims Cofoundaz built a tool
    capture("tools", "list_founder", r)
    for role, auth in members.items():
        rr = http.get(T, headers=auth)
        assert rr.status_code == 200 and _names(rr) == _names(r), (role, rr.text)
    capture("tools", "list_investor", http.get(T, headers=members["investor"]))

    r = http.get(T, headers=founder, params={"category": "payments"})
    assert _names(r) == ["Paystack", "Flutterwave"]
    assert {t["connect_route"] for t in r.json()["data"]["tools"]} == {"/finance/integrations"}
    capture("tools", "list_category_payments", r)
    r = http.get(T, headers=founder, params={"q": "zoom"})
    assert _names(r) == ["Note Taker"]
    capture("tools", "list_search_zoom", r)
    r = http.get(T, headers=founder, params={"q": "no-such-tool-anywhere"})
    assert r.json()["data"]["tools"] == []
    capture("tools", "list_search_empty", r)
    r = http.get(T, headers=founder, params={"category": "crypto"})
    assert r.status_code == 422
    capture("tools", "list_bad_category_422", r)
    r = http.get(T)
    assert r.status_code == 401
    capture("tools", "list_signed_out_401", r)

    # ---- clicks ------------------------------------------------------------------------------
    by_name = {t["name"]: t for t in http.get(T, headers=founder).json()["data"]["tools"]}
    paystack, github = by_name["Paystack"], by_name["GitHub"]
    r = http.post(f"{T}/{paystack['id']}/click", json={"kind": "visit"}, headers=founder)
    assert r.status_code == 204 and r.content == b""
    capture_json("tools", "click_visit_204", {"status": r.status_code, "body": r.text})
    r = http.post(f"{T}/{paystack['id']}/click", json={"kind": "connect"}, headers=fw)
    assert r.status_code == 204
    r = http.post(f"{T}/{github['id']}/click", json={"kind": "visit"}, headers=members["mentor"])
    assert r.status_code == 204
    r = http.post(f"{T}/{github['id']}/click", json={"kind": "connect"}, headers=founder)
    assert r.status_code == 422
    capture("tools", "click_connect_without_route_422", r)
    r = http.post(f"{T}/{uuid.uuid4()}/click", json={"kind": "visit"}, headers=founder)
    assert r.status_code == 404
    capture("tools", "click_unknown_tool_404", r)
    r = http.post(f"{T}/{github['id']}/click", json={"kind": "share"}, headers=founder)
    assert r.status_code == 422
    capture("tools", "click_bad_kind_422", r)

    # ---- who is turned away from Admin › Tools -----------------------------------------------
    r = http.get(A, headers=founder)
    assert r.status_code == 404 and r.json() == {"detail": "Not Found"}
    capture("tools", "admin_list_non_staff_404", r)
    r = http.get(A, headers=support_only)
    assert r.status_code == 403
    capture("tools", "admin_list_without_moderation_403", r)

    # ---- admin list with click counts --------------------------------------------------------
    r = http.get(A, headers=mod)
    assert r.status_code == 200, r.text
    admin_by_name = {t["name"]: t for t in r.json()["data"]["tools"]}
    assert admin_by_name["Paystack"]["clicks"]["last_7_days"] >= 2
    assert admin_by_name["GitHub"]["clicks"]["all_time"] >= 1
    capture("tools", "admin_list", r)
    original_order = [t["id"] for t in r.json()["data"]["tools"]]

    # ---- create, with validation -------------------------------------------------------------
    name = f"Linear {uuid.uuid4().hex[:6]}"
    draft = {
        "name": name,
        "one_liner": "Track issues and plan sprints with your team.",
        "description": "Issue tracking built for small product teams.",
        "category": "productivity",
        "price": "free_plan",
        "url": "https://linear.app",
        "earns_commission": True,
        "reason": REASON,
    }
    for label, bad in (
        ("url_not_https", {"url": "http://linear.app"}),
        ("url_private_host", {"url": "https://10.0.0.5/admin"}),
        ("connect_not_allowed", {"connect_route": "/settings"}),
        ("maker_names_cofoundaz", {"maker": "Built by Cofoundaz"}),
        ("reason_too_short", {"reason": "too short"}),
    ):
        r = http.post(A, json={**draft, **bad}, headers=mod)
        assert r.status_code == 422, (label, r.text)
        capture("tools", f"admin_create_{label}_422", r)

    r = http.post(A, json=draft, headers=mod)
    assert r.status_code == 201, r.text
    created = r.json()["data"]
    assert created["active"] is True and created["earns_commission"] is True
    capture("tools", "admin_create_201", r)
    tool_id = created["id"]

    r = http.post(A, json={**draft, "name": name.upper()}, headers=mod)
    assert r.status_code == 409
    capture("tools", "admin_create_duplicate_name_409", r)

    # ---- edit --------------------------------------------------------------------------------
    r = http.patch(
        f"{A}/{tool_id}",
        json={
            "price": "paid",
            "maker": "by Linear Orbit",
            "reason": "Linear dropped its free plan",
        },
        headers=mod,
    )
    assert r.status_code == 200 and r.json()["data"]["price"] == "paid", r.text
    capture("tools", "admin_patch_200", r)
    r = http.patch(f"{A}/{tool_id}", json={"reason": REASON}, headers=mod)
    assert r.status_code == 422
    capture("tools", "admin_patch_nothing_422", r)

    # ---- logo --------------------------------------------------------------------------------
    r = http.post(
        f"{A}/{tool_id}/logo",
        files={"file": ("logo.png", PNG, "image/png")},
        data={"reason": "Adding the official logo"},
        headers=mod,
    )
    assert r.status_code == 200 and r.json()["data"]["logo_url"], r.text
    capture("tools", "admin_logo_200", r)
    r = http.post(
        f"{A}/{tool_id}/logo",
        files={"file": ("logo.svg", b"<svg><script>alert(1)</script></svg>", "image/svg+xml")},
        data={"reason": "Adding the official logo"},
        headers=mod,
    )
    assert r.status_code == 422
    capture("tools", "admin_logo_svg_422", r)
    r = http.post(
        f"{A}/{tool_id}/logo",
        files={"file": ("big.png", PNG + b"\x00" * (1024 * 1024), "image/png")},
        data={"reason": "Adding the official logo"},
        headers=mod,
    )
    assert r.status_code == 422
    capture("tools", "admin_logo_too_big_422", r)

    # ---- the founder sees the new tool; hide and show ----------------------------------------
    assert name in _names(http.get(T, headers=founder))
    r = http.post(f"{A}/{tool_id}/hide", json={"reason": "Link is broken this week"}, headers=mod)
    assert r.status_code == 200 and r.json()["data"]["active"] is False
    capture("tools", "admin_hide_200", r)
    assert name not in _names(http.get(T, headers=founder))
    r = http.post(f"{T}/{tool_id}/click", json={"kind": "visit"}, headers=founder)
    assert r.status_code == 404
    r = http.post(f"{A}/{tool_id}/show", json={"reason": "Link works again now"}, headers=mod)
    assert r.status_code == 200 and r.json()["data"]["active"] is True
    capture("tools", "admin_show_200", r)

    # ---- reorder: move the new tool to the top of the non-featured tools ----------------------
    ids = list(original_order)
    ids.append(tool_id)
    moved = [ids[0], ids[1], tool_id] + [i for i in ids[2:] if i != tool_id]
    r = http.put(f"{A}/order", json={"ids": moved, "reason": "Linear first for now"}, headers=mod)
    assert r.status_code == 200, r.text
    capture("tools", "admin_order_200", r)
    assert _names(http.get(T, headers=founder))[2] == name
    r = http.put(
        f"{A}/order", json={"ids": moved[:-1], "reason": "Linear first for now"}, headers=mod
    )
    assert r.status_code == 422
    capture("tools", "admin_order_mismatch_422", r)

    # ---- put things back: original order, new tool last and hidden ----------------------------
    r = http.put(
        f"{A}/order", json={"ids": ids, "reason": "Restoring the launch order"}, headers=mod
    )
    assert r.status_code == 200, r.text
    r = http.post(f"{A}/{tool_id}/hide", json={"reason": "End of the e2e journey"}, headers=mod)
    assert r.status_code == 200
