"""Finance spreadsheet import, slice API IMP-B: batches, preview, dedupe, confirm, undo, purge."""

import inspect
import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import text, update

from app.api.v1.endpoints import finance_imports
from app.core.security import create_access_token
from app.db.models.enums import (
    MembershipRole,
    StartupStage,
    TransactionDirection,
    TransactionSource,
)
from app.db.models.finance import Transaction
from app.db.models.finance_import import FinanceImportBatch
from app.platform.storage import get_storage
from app.services.finance.sheet_import import batches as svc
from app.services.finance.sheet_import import preview as preview_mod
from tests.api.test_invoices import _payload as invoice_payload
from tests.factories import create_membership, create_startup, create_user
from tests.services.finance.sheet_helpers import (
    GTB_HEADER,
    GTB_TITLE,
    Book,
    SheetSpec,
    build_xlsx,
    csv_bytes,
    one_sheet,
)

BASE = "/api/v1/finance"
TODAY = date.today()


def _d(days_ago: int) -> str:
    return (TODAY - timedelta(days=days_ago)).strftime("%d/%m/%Y")


def _iso(days_ago: int) -> str:
    return (TODAY - timedelta(days=days_ago)).isoformat()


def _headers(user, startup):
    return {
        "Authorization": f"Bearer {create_access_token(str(user.id))}",
        "X-Workspace-Id": str(startup.id),
    }


def _member(db, *, role=MembershipRole.founder, startup=None):
    u = create_user(db, email_verified_at=datetime.now(UTC))
    if startup is None:
        startup = create_startup(db, owner=u, stage=StartupStage.validation)
    create_membership(db, u, startup, role=role)
    db.flush()
    return u, startup, _headers(u, startup)


def _statement(*lines: str) -> bytes:
    return csv_bytes(["Date,Narration,Amount", *lines])


SIGNED = {
    "header_row": 1,
    "date_column": 0,
    "description_column": 1,
    "amount_mode": "signed",
    "amount_column": 2,
}


def _upload(client, h, content: bytes, name: str = "statement.csv"):
    return client.post(f"{BASE}/imports", files={"file": (name, content, "text/csv")}, headers=h)


def _ready(client, h, content: bytes, mapping: dict | None = None, **extra) -> dict:
    """Upload and map: the Review step's body."""
    up = _upload(client, h, content)
    assert up.status_code == 201, up.text
    data = up.json()["data"]
    if data["mapping"] is None or mapping is not None or extra:
        put = client.put(
            f"{BASE}/imports/{data['batch']['id']}/mapping",
            json={**(mapping or SIGNED), **extra},
            headers=h,
        )
        assert put.status_code == 200, put.text
        data = put.json()["data"]
    return data


def _confirm(client, h, data: dict, **body):
    return client.post(
        f"{BASE}/imports/{data['batch']['id']}/confirm",
        json={"preview_token": data["preview_token"], **body},
        headers=h,
    )


def _sheet_rows(db, startup):
    return (
        db.query(Transaction)
        .filter_by(startup_id=startup.id, source=TransactionSource.spreadsheet)
        .order_by(Transaction.date, Transaction.description)
        .all()
    )


def _by_row(data: dict) -> dict[int, dict]:
    return {r["row"]: r for r in data["rows"]}


# ---- the whole journey ------------------------------------------------------------------------


def test_upload_map_preview_confirm_list_undo(client, db):
    _u, startup, h = _member(db)
    up = _upload(client, h, _statement(f"{_d(3)},Hosting,-5000.00", f"{_d(2)},Client pay,120000"))
    assert up.status_code == 201, up.text
    first = up.json()["data"]
    assert first["batch"]["status"] == "draft"
    assert first["batch"]["file_kind"] == "csv"
    assert first["header"] == ["Date", "Narration", "Amount"]
    assert first["raw_head"][0] == {"row": 1, "cells": ["Date", "Narration", "Amount"]}
    assert first["suggested_mapping"]["amount_mode"] == "signed"
    assert first["mapping"] is None and first["preview_token"] is None
    assert _sheet_rows(db, startup) == []  # nothing is written before confirm

    put = client.put(f"{BASE}/imports/{first['batch']['id']}/mapping", json=SIGNED, headers=h)
    assert put.status_code == 200, put.text
    data = put.json()["data"]
    assert data["totals"]["to_import"] == 2
    assert data["totals"]["money_in_minor"] == 12_000_000
    assert data["totals"]["money_out_minor"] == 500_000
    assert data["date_order"]["order"] == "dmy" and data["date_order"]["mixed"] is False

    done = _confirm(client, h, data, remember_layout=True)
    assert done.status_code == 200, done.text
    batch = done.json()["data"]
    assert batch["status"] == "imported"
    assert batch["summary"]["added"] == 2
    assert batch["undo"] == {"allowed": True, "rows": 2, "recategorised_rows": 0}
    rows = _sheet_rows(db, startup)
    assert [r.description for r in rows] == ["Hosting", "Client pay"]
    assert all(str(r.import_batch_id) == batch["id"] and r.category is None for r in rows)

    listed = client.get(f"{BASE}/imports", headers=h).json()["data"]
    assert [b["id"] for b in listed["imports"]] == [batch["id"]]
    assert listed["imports"][0]["profile"]["label"] == "statement.csv"

    undone = client.post(f"{BASE}/imports/{batch['id']}/undo", headers=h)
    assert undone.status_code == 200, undone.text
    assert undone.json()["data"]["status"] == "undone"
    assert undone.json()["data"]["file_retained"] is False
    assert _sheet_rows(db, startup) == []


def test_parsing_runs_in_the_threadpool_not_on_the_event_loop():
    """Sync endpoints are run by FastAPI in its threadpool; an `async def` would parse on the
    event loop."""
    for route in finance_imports.router.routes:
        assert not inspect.iscoroutinefunction(route.endpoint), route.path  # type: ignore[attr-defined]


def test_xlsx_with_title_rows_and_remembered_layout(client, db):
    _u, startup, h = _member(db)
    body = [*GTB_TITLE, GTB_HEADER, [_d(4), "R1", "POS SHOP", _d(4), "1,250.00", "", "10.00"]]
    content = one_sheet(body)
    up = client.post(
        f"{BASE}/imports",
        files={"file": ("gtb.xlsx", content, "application/octet-stream")},
        headers=h,
    )
    assert up.status_code == 201, up.text
    data = up.json()["data"]
    assert data["batch"]["file_kind"] == "xlsx"
    assert data["batch"]["sheets"] == [{"name": "Statement", "index": 0, "hidden": False}]
    suggested = data["suggested_mapping"]
    assert suggested["amount_mode"] == "split"
    mapping = {k: suggested[k] for k in svc._MAPPING_KEYS if k in suggested}
    put = client.put(
        f"{BASE}/imports/{data['batch']['id']}/mapping",
        json={**mapping, "account_label": "GTBank current"},
        headers=h,
    )
    assert put.status_code == 200, put.text
    assert _confirm(client, h, put.json()["data"]).status_code == 200

    # Same layout again: the remembered mapping is applied, straight to Review.
    again = client.post(
        f"{BASE}/imports",
        files={"file": ("gtb-2.xlsx", content, "application/octet-stream")},
        headers=h,
    )
    second = again.json()["data"]
    assert second["mapping"]["account_label"] == "GTBank current"
    assert second["batch"]["profile"]["label"] == "GTBank current"
    assert second["totals"]["by_status"]["already_imported"] == 1
    profiles = client.get(f"{BASE}/import-profiles", headers=h).json()["data"]["profiles"]
    assert [p["label"] for p in profiles] == ["GTBank current"]


# ---- dedupe (design section 5) ----------------------------------------------------------------


def test_same_file_twice_adds_nothing(client, db):
    _u, startup, h = _member(db)
    content = _statement(f"{_d(5)},Rent,-100000", f"{_d(4)},Sale,25000")
    assert _confirm(client, h, _ready(client, h, content)).status_code == 200
    again = _ready(client, h, content)
    assert again["totals"]["by_status"]["already_imported"] == 2
    assert again["totals"]["to_import"] == 0
    assert all(not r["can_toggle"] for r in again["rows"])
    refused = _confirm(client, h, again)
    assert refused.status_code == 422
    assert refused.json()["error"]["code"] == "IMPORT_NOTHING_TO_IMPORT"
    assert len(_sheet_rows(db, startup)) == 2


def test_overlapping_statements_add_only_the_new_days(client, db):
    _u, startup, h = _member(db)
    first = _statement(f"{_d(9)},A,-1000", f"{_d(8)},B,-2000", f"{_d(7)},C,-3000")
    second = _statement(f"{_d(8)},B,-2000", f"{_d(7)},C,-3000", f"{_d(6)},D,-4000")
    assert _confirm(client, h, _ready(client, h, first)).status_code == 200
    data = _ready(client, h, second)
    assert data["totals"]["by_status"] == {
        "ok": 1,
        "already_imported": 2,
        "possible_duplicate": 0,
        "matches_existing": 0,
        "skipped": 0,
        "error": 0,
    }
    assert _confirm(client, h, data).status_code == 200
    assert [r.description for r in _sheet_rows(db, startup)] == ["A", "B", "C", "D"]


def test_two_identical_debits_both_land_and_a_reupload_adds_neither(client, db):
    _u, startup, h = _member(db)
    content = _statement(f"{_d(2)},POS LUNCH,-5000", f"{_d(2)},POS LUNCH,-5000")
    assert _confirm(client, h, _ready(client, h, content)).status_code == 200
    assert len(_sheet_rows(db, startup)) == 2
    assert _ready(client, h, content)["totals"]["by_status"]["already_imported"] == 2
    # A later file with three of them on that day adds exactly the third.
    three = _statement(*[f"{_d(2)},POS LUNCH,-5000"] * 3)
    data = _ready(client, h, three)
    assert data["totals"]["by_status"]["ok"] == 1
    assert _confirm(client, h, data).status_code == 200
    assert len(_sheet_rows(db, startup)) == 3


def test_account_label_is_part_of_the_key(client, db):
    _u, startup, h = _member(db)
    content = _statement(f"{_d(2)},Transfer,-7000")
    assert _confirm(client, h, _ready(client, h, content, account_label="GTB")).status_code == 200
    other = _ready(client, h, content, account_label="Access")
    assert other["totals"]["by_status"]["ok"] == 1


def test_one_bank_feed_row_absorbs_exactly_one_sheet_row(client, db):
    _u, startup, h = _member(db)
    db.add(
        Transaction(
            startup_id=startup.id,
            date=TODAY - timedelta(days=3),  # a day off: UTC feed vs Lagos statement
            description="POS 0001 LAGOS",
            amount_minor=500_000,
            direction=TransactionDirection.outflow,
            source=TransactionSource.bank,
            external_ref="mono-1",
        )
    )
    db.flush()
    data = _ready(client, h, _statement(f"{_d(2)},POS LUNCH,-5000", f"{_d(2)},POS LUNCH,-5000"))
    statuses = sorted(r["status"] for r in data["rows"])
    assert statuses == ["matches_existing", "ok"]
    matched = next(r for r in data["rows"] if r["status"] == "matches_existing")
    assert matched["include"] is False and matched["can_toggle"] is True
    assert matched["reason"]["code"] == "bank_feed"
    assert matched["reason"]["text"] == "Already from your bank feed"


def test_matches_expense_invoice_and_manual_and_can_be_ticked_back_in(client, db):
    _u, startup, h = _member(db)
    exp = client.post(
        f"{BASE}/expenses",
        json={
            "vendor": "AWS",
            "category": "Infrastructure",
            "expense_date": _iso(4),
            "amount_minor": 250_000,
        },
        headers=h,
    )
    assert exp.status_code == 200, exp.text
    man = client.post(
        f"{BASE}/transactions",
        json={"date": _iso(1), "description": "Cash", "amount_minor": 90_000, "direction": "in"},
        headers=h,
    )
    assert man.status_code == 200, man.text
    inv = client.post(f"{BASE}/invoices", json=invoice_payload(), headers=h).json()["data"]
    assert client.post(f"{BASE}/invoices/{inv['id']}/send", headers=h).status_code == 200
    paid = client.post(f"{BASE}/invoices/{inv['id']}/mark-paid", headers=h).json()["data"]
    total = paid["total_minor"]

    data = _ready(
        client,
        h,
        _statement(
            f"{_d(2)},AWS EMEA,-2500.00",  # expense 2 days off: within 3
            f"{_d(0)},CLIENT,{total / 100:.2f}",  # the invoice payment
            f"{_d(0)},CASH DEP,900.00",  # manual, a day off
            f"{_d(0)},OTHER,-1.00",
        ),
    )
    rows = _by_row(data)
    assert rows[2]["reason"]["code"] == "expense"
    assert rows[2]["reason"]["text"] == f"Matches expense AWS on {_iso(4)}"
    assert rows[3]["reason"]["code"] == "invoice"
    assert rows[3]["reason"]["text"].startswith(f"Matches invoice {paid['number']} paid on ")
    assert rows[4]["reason"]["code"] == "manual"
    assert rows[5]["status"] == "ok"
    assert data["totals"]["to_import"] == 1

    patched = client.patch(
        f"{BASE}/imports/{data['batch']['id']}/rows", json={"include": [2]}, headers=h
    )
    assert patched.status_code == 200, patched.text
    body = patched.json()["data"]
    assert body["totals"]["to_import"] == 2
    assert body["preview_token"] != data["preview_token"]
    done = client.post(
        f"{BASE}/imports/{data['batch']['id']}/confirm",
        json={"preview_token": body["preview_token"]},
        headers=h,
    )
    assert done.status_code == 200, done.text
    assert {r.description for r in _sheet_rows(db, startup)} == {"AWS EMEA", "OTHER"}


def test_possible_duplicate_from_another_layout_stays_included(client, db):
    _u, _startup, h = _member(db)
    first = _statement(f"{_d(3)},POS 1234 SHOPRITE IKEJA,-12500")
    assert _confirm(client, h, _ready(client, h, first)).status_code == 200
    other = _ready(client, h, _statement(f"{_d(3)},SHOPRITE,-12500"))
    row = other["rows"][0]
    assert row["status"] == "possible_duplicate"
    assert row["include"] is True
    assert other["totals"]["to_import"] == 1


def test_locked_rows_cannot_be_ticked_in_and_untick_works(client, db):
    _u, _startup, h = _member(db)
    content = _statement(f"{_d(3)},A,-1000", "x,Bad date,-1")
    data = _ready(client, h, content)
    rows = _by_row(data)
    assert rows[3]["status"] == "error" and rows[3]["can_toggle"] is False
    patched = client.patch(
        f"{BASE}/imports/{data['batch']['id']}/rows",
        json={"include": [3, 999], "exclude": [2]},
        headers=h,
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["data"]["totals"]["to_import"] == 0
    batch = db.get(FinanceImportBatch, uuid.UUID(data["batch"]["id"]))
    assert batch.overrides == {"include": [], "exclude": [2]}


def test_preview_pages_and_filters(client, db):
    _u, _startup, h = _member(db)
    lines = [f"{_d(i % 300 + 1)},Row {i},-{i + 1}" for i in range(150)] + ["x,bad,-1"]
    data = _ready(client, h, _statement(*lines))
    assert len(data["rows"]) == 100 and data["next_cursor"] == "101"
    bid = data["batch"]["id"]
    page2 = client.get(f"{BASE}/imports/{bid}/preview?cursor=101", headers=h).json()["data"]
    assert [r["row"] for r in page2["rows"]][0] == 102 and page2["next_cursor"] is None
    errors = client.get(f"{BASE}/imports/{bid}/preview?status=error", headers=h).json()["data"]
    assert [r["row"] for r in errors["rows"]] == [152]


# ---- categorisation (section 6) ---------------------------------------------------------------


def test_category_column_uses_the_workspace_spelling(client, db):
    _u, startup, h = _member(db)
    content = csv_bytes(["Date,Narration,Amount,Category", f"{_d(2)},AWS,-100,infrastructure"])
    data = _ready(client, h, content, {**SIGNED, "category_column": 3})
    assert data["rows"][0]["parsed"]["category"] == "Infrastructure"
    assert _confirm(client, h, data).status_code == 200
    assert _sheet_rows(db, startup)[0].category == "Infrastructure"


def test_paystack_payout_is_tagged_like_the_bank_feed(client, db, monkeypatch):
    _u, startup, h = _member(db)
    monkeypatch.setattr(preview_mod.payouts, "has_paystack", lambda db, startup_id: True)
    monkeypatch.setattr(preview_mod.payouts, "charges_cover", lambda db, **kw: True)
    data = _ready(client, h, _statement(f"{_d(2)},PAYSTACK SETTLEMENT,48500"))
    parsed = data["rows"][0]["parsed"]
    assert parsed["paystack_payout"] is True and parsed["category"] == "Paystack payout"
    assert data["totals"]["paystack_payouts"] == 1


# ---- confirm safety (section 7) ---------------------------------------------------------------


def test_stale_token_and_double_confirm(client, db):
    _u, startup, h = _member(db)
    data = _ready(client, h, _statement(f"{_d(2)},A,-1000", f"{_d(1)},B,-2000"))
    bid = data["batch"]["id"]
    client.patch(f"{BASE}/imports/{bid}/rows", json={"exclude": [2]}, headers=h)
    stale = _confirm(client, h, data)
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "IMPORT_PREVIEW_STALE"
    fresh = client.get(f"{BASE}/imports/{bid}/preview", headers=h).json()["data"]
    assert _confirm(client, h, fresh).status_code == 200
    again = _confirm(client, h, fresh)
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "IMPORT_ALREADY_CONFIRMED"
    for method, path in (
        ("put", "mapping"),
        ("patch", "rows"),
    ):
        resp = getattr(client, method)(
            f"{BASE}/imports/{bid}/{path}", json=SIGNED if path == "mapping" else {}, headers=h
        )
        assert resp.json()["error"]["code"] == "IMPORT_ALREADY_CONFIRMED"
    assert len(_sheet_rows(db, startup)) == 1


def test_busy_when_another_confirm_or_undo_holds_the_workspace(client, db, engine):
    _u, startup, h = _member(db)
    data = _ready(client, h, _statement(f"{_d(2)},A,-1000"))
    key = svc.workspace_lock_key(startup.id)
    with engine.connect() as other:
        other.execute(text("SELECT pg_advisory_lock(:k)"), {"k": key})
        try:
            busy = _confirm(client, h, data)
            assert busy.status_code == 409
            assert busy.json()["error"]["code"] == "IMPORT_BUSY"
        finally:
            other.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": key})
    assert _sheet_rows(db, startup) == []


def test_unique_index_is_the_backstop_for_a_racing_insert(client, db):
    """A row inserted between preview and the INSERT is skipped by ON CONFLICT, not doubled."""
    _u, startup, h = _member(db)
    data = _ready(client, h, _statement(f"{_d(2)},A,-1000", f"{_d(1)},B,-2000"))
    batch = db.get(FinanceImportBatch, uuid.UUID(data["batch"]["id"]))
    preview = svc.build_preview(
        db,
        startup_id=startup.id,
        result=svc._parse(
            svc.read_grid("csv", svc._load(batch)), svc.mapping_from_json(batch.mapping)
        ),
        overrides={},
    )
    values = svc._ledger_values(batch, preview.included())
    first = svc._insert(db, values[:1])
    again = svc._insert(db, [{**v, "id": uuid.uuid4()} for v in values])
    assert len(first) == 1 and len(again) == 1
    assert len(_sheet_rows(db, startup)) == 2


# ---- undo and the read-only rule (section 9) --------------------------------------------------


def test_undo_reports_recategorised_rows_and_expires(client, db):
    _u, startup, h = _member(db)
    data = _ready(client, h, _statement(f"{_d(2)},A,-1000", f"{_d(1)},B,-2000"))
    batch = _confirm(client, h, data).json()["data"]
    row = _sheet_rows(db, startup)[0]

    edit = client.patch(f"{BASE}/transactions/{row.id}", json={"description": "x"}, headers=h)
    assert edit.status_code == 422  # read-only except the category
    assert client.delete(f"{BASE}/transactions/{row.id}", headers=h).status_code == 422
    db.execute(
        update(Transaction)
        .where(Transaction.id == row.id)
        .values(category="Infra", updated_at=row.created_at + timedelta(seconds=5))
    )
    got = client.get(f"{BASE}/imports/{batch['id']}", headers=h).json()["data"]
    assert got["undo"] == {"allowed": True, "rows": 2, "recategorised_rows": 1}

    db.execute(
        update(FinanceImportBatch)
        .where(FinanceImportBatch.id == uuid.UUID(batch["id"]))
        .values(undo_until=datetime.now(UTC) - timedelta(seconds=1))
    )
    late = client.post(f"{BASE}/imports/{batch['id']}/undo", headers=h)
    assert late.status_code == 409
    assert late.json()["error"]["code"] == "IMPORT_UNDO_EXPIRED"
    assert len(_sheet_rows(db, startup)) == 2


def test_undo_of_a_draft_or_twice_is_refused(client, db):
    _u, _startup, h = _member(db)
    data = _ready(client, h, _statement(f"{_d(2)},A,-1000"))
    bid = data["batch"]["id"]
    assert client.post(f"{BASE}/imports/{bid}/undo", headers=h).json()["error"]["code"] == (
        "IMPORT_NOT_UNDOABLE"
    )
    _confirm(client, h, data)
    assert client.post(f"{BASE}/imports/{bid}/undo", headers=h).status_code == 200
    again = client.post(f"{BASE}/imports/{bid}/undo", headers=h)
    assert again.json()["error"]["code"] == "IMPORT_NOT_UNDOABLE"


def test_after_undo_the_same_file_can_be_imported_again(client, db):
    _u, startup, h = _member(db)
    content = _statement(f"{_d(2)},A,-1000")
    batch = _confirm(client, h, _ready(client, h, content)).json()["data"]
    client.post(f"{BASE}/imports/{batch['id']}/undo", headers=h)
    data = _ready(client, h, content)
    assert data["totals"]["by_status"]["ok"] == 1
    assert _confirm(client, h, data).status_code == 200
    assert len(_sheet_rows(db, startup)) == 1


def test_imported_narration_exports_as_text_not_a_formula(client, db):
    _u, _startup, h = _member(db)
    data = _ready(client, h, _statement(f'{_d(2)},"=HYPERLINK(""http://x"")",-1000'))
    assert _confirm(client, h, data).status_code == 200
    export = client.get(f"{BASE}/transactions/export.xlsx", headers=h)
    assert export.status_code == 200
    import io
    import zipfile

    sheet = zipfile.ZipFile(io.BytesIO(export.content)).read("xl/worksheets/sheet1.xml")
    assert b"<f>" not in sheet and b"=HYPERLINK" in sheet


# ---- discard, expiry, housekeeping (D-FIN-IMP-12) ---------------------------------------------


def test_discard_deletes_the_draft_and_its_file(client, db):
    _u, _startup, h = _member(db)
    data = _ready(client, h, _statement(f"{_d(2)},A,-1000"))
    bid = data["batch"]["id"]
    key = db.get(FinanceImportBatch, uuid.UUID(bid)).storage_key
    assert get_storage().read_private(key) is not None
    assert client.delete(f"{BASE}/imports/{bid}", headers=h).status_code == 200
    assert get_storage().read_private(key) is None
    assert client.get(f"{BASE}/imports/{bid}", headers=h).status_code == 404


def test_an_old_draft_reads_as_expired(client, db):
    _u, _startup, h = _member(db)
    data = _ready(client, h, _statement(f"{_d(2)},A,-1000"))
    bid = uuid.UUID(data["batch"]["id"])
    db.execute(
        update(FinanceImportBatch)
        .where(FinanceImportBatch.id == bid)
        .values(created_at=datetime.now(UTC) - timedelta(hours=25))
    )
    assert client.get(f"{BASE}/imports/{bid}/preview", headers=h).status_code == 404
    assert _confirm(client, h, data).status_code == 404
    listed = client.get(f"{BASE}/imports", headers=h).json()["data"]["imports"]
    assert listed[0]["status"] == "expired"


def test_housekeeping_expires_drafts_and_purges_closed_batches(client, db, monkeypatch):
    _u, _startup, h = _member(db)
    monkeypatch.setattr(db, "commit", db.flush)  # the test session never commits for real
    draft = _ready(client, h, _statement(f"{_d(2)},A,-1000"))
    done = _ready(client, h, _statement(f"{_d(3)},B,-1000"))
    _confirm(client, h, done)
    draft_row = db.get(FinanceImportBatch, uuid.UUID(draft["batch"]["id"]))
    done_row = db.get(FinanceImportBatch, uuid.UUID(done["batch"]["id"]))
    keys = (draft_row.storage_key, done_row.storage_key)
    now = datetime.now(UTC)
    assert svc.run_housekeeping(db, now=now) == {"drafts_expired": 0, "files_purged": 0}
    draft_row.created_at = now - timedelta(hours=25)
    done_row.undo_until = now - timedelta(minutes=1)
    db.flush()
    assert svc.run_housekeeping(db, now=now) == {"drafts_expired": 1, "files_purged": 1}
    assert draft_row.status == "expired" and draft_row.storage_key is None
    assert done_row.status == "imported" and done_row.storage_key is None
    assert all(get_storage().read_private(k) is None for k in keys)


# ---- refusals ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "content", "code", "needle"),
    [
        ("old.xls", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 64, "IMPORT_FILE_TYPE", ".xls"),
        ("s.pdf", b"%PDF-1.7 statement", "IMPORT_FILE_TYPE", "PDF"),
        ("virus.csv", b"MZ\x90\x00\x03\x00\x00\x00", "IMPORT_FILE_TYPE", "Excel file"),
        ("empty.csv", b"", "IMPORT_FILE_TYPE", "empty"),
        ("word.xlsx", b"PK\x03\x04not really a workbook", "IMPORT_FILE_TYPE", "Excel file"),
    ],
)
def test_wrong_files_are_refused(client, db, name, content, code, needle):
    _u, _startup, h = _member(db)
    resp = _upload(client, h, content, name)
    assert resp.status_code == 422, resp.text
    assert resp.json()["error"]["code"] == code
    assert needle in resp.json()["error"]["message"]
    assert db.query(FinanceImportBatch).count() == 0


def test_too_large_is_refused_while_streaming(client, db):
    _u, _startup, h = _member(db)
    resp = _upload(client, h, b"a,b\n" * (5 * 1024 * 1024 // 4 + 1))
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "IMPORT_FILE_TOO_LARGE"


def test_too_many_rows_is_refused_with_the_count(client, db):
    _u, _startup, h = _member(db)
    data = _ready(client, h, _statement(f"{_d(2)},A,-1"))
    lines = [f"{_d(2)},Row,-1"] * 5_001
    up = _upload(client, h, _statement(*lines))
    bid = up.json()["data"]["batch"]["id"]
    resp = client.put(f"{BASE}/imports/{bid}/mapping", json=SIGNED, headers=h)
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "IMPORT_TOO_MANY_ROWS"
    assert resp.json()["error"]["rows"] == 5_001
    assert data  # the small file still works alongside


def test_blocked_by_the_scanner(client, db, monkeypatch):
    _u, _startup, h = _member(db)

    class Blocker:
        def scan(self, content, filename):
            return "blocked"

    monkeypatch.setattr(svc, "get_scanner", lambda: Blocker())
    resp = _upload(client, h, _statement(f"{_d(2)},A,-1"))
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "IMPORT_FILE_BLOCKED"


def test_mapping_is_validated(client, db):
    _u, _startup, h = _member(db)
    up = _upload(client, h, _statement(f"{_d(2)},A,-1")).json()["data"]
    bid = up["batch"]["id"]
    same = client.put(
        f"{BASE}/imports/{bid}/mapping", json={**SIGNED, "description_column": 0}, headers=h
    )
    assert same.status_code == 422
    assert same.json()["error"]["code"] == "IMPORT_MAPPING_INVALID"
    extra = client.put(f"{BASE}/imports/{bid}/mapping", json={**SIGNED, "evil": 1}, headers=h)
    assert extra.status_code == 422
    sheet = client.put(f"{BASE}/imports/{bid}/mapping", json={**SIGNED, "sheet": "x"}, headers=h)
    assert sheet.json()["error"]["code"] == "IMPORT_MAPPING_INVALID"


# ---- roles and workspace scoping (D-FIN-IMP-7) ------------------------------------------------


@pytest.mark.parametrize("role", [MembershipRole.team_member, MembershipRole.accountant])
def test_team_member_and_accountant_can_import(client, db, role):
    _f, startup, _hf = _member(db)
    _u, _s, h = _member(db, role=role, startup=startup)
    data = _ready(client, h, _statement(f"{_d(2)},A,-1000"))
    assert _confirm(client, h, data).status_code == 200


@pytest.mark.parametrize("role", [MembershipRole.mentor, MembershipRole.investor])
def test_other_roles_are_forbidden(client, db, role):
    _f, startup, hf = _member(db)
    data = _ready(client, hf, _statement(f"{_d(2)},A,-1000"))
    _u, _s, h = _member(db, role=role, startup=startup)
    bid = data["batch"]["id"]
    assert _upload(client, h, _statement(f"{_d(2)},A,-1")).status_code == 403
    assert client.get(f"{BASE}/imports", headers=h).status_code == 403
    assert client.get(f"{BASE}/imports/{bid}", headers=h).status_code == 403
    assert client.post(f"{BASE}/imports/{bid}/undo", headers=h).status_code == 403
    assert client.get(f"{BASE}/import-profiles", headers=h).status_code == 403
    assert (
        client.put(f"{BASE}/imports/{bid}/sheet", json={"sheet": "x"}, headers=h).status_code == 403
    )


def test_another_workspaces_batch_and_layout_are_404(client, db):
    _a, startup_a, ha = _member(db)
    data = _ready(client, ha, _statement(f"{_d(2)},A,-1000"))
    bid = data["batch"]["id"]
    _b, _sb, hb = _member(db)
    for method, path, body in (
        ("get", f"/imports/{bid}", None),
        ("get", f"/imports/{bid}/preview", None),
        ("put", f"/imports/{bid}/mapping", SIGNED),
        ("patch", f"/imports/{bid}/rows", {"include": [2]}),
        ("post", f"/imports/{bid}/confirm", {"preview_token": data["preview_token"]}),
        ("post", f"/imports/{bid}/undo", None),
        ("delete", f"/imports/{bid}", None),
    ):
        kwargs = {"headers": hb} | ({"json": body} if body is not None else {})
        resp = getattr(client, method)(f"{BASE}{path}", **kwargs)
        assert resp.status_code == 404, (method, path, resp.text)
    assert client.get(f"{BASE}/imports", headers=hb).json()["data"]["imports"] == []
    assert _confirm(client, ha, data, remember_layout=True).status_code == 200
    profile = client.get(f"{BASE}/import-profiles", headers=ha).json()["data"]["profiles"][0]
    gone = client.delete(f"{BASE}/import-profiles/{profile['id']}", headers=hb)
    assert gone.status_code == 404
    assert client.delete(f"{BASE}/import-profiles/{profile['id']}", headers=ha).status_code == 200
    assert _sheet_rows(db, startup_a)


def test_housekeeping_is_scheduled_hourly():
    from app.worker import scheduler

    now = datetime(2026, 12, 18, 10, 41, tzinfo=UTC)
    [item] = scheduler._due_finance_import_housekeeping(None, now)
    assert item.job_type == scheduler.SCHED_FINANCE_IMPORT_HOUSEKEEPING
    assert item.scope_key == "all" and item.startup_id is None
    later = scheduler._due_finance_import_housekeeping(None, now + timedelta(minutes=10))[0]
    assert later.period_key == item.period_key  # one sweep per hour


# ---- Opus review fixes ------------------------------------------------------------------------


def _bank_row(
    db, startup, *, days_ago: int, amount_minor: int, direction=TransactionDirection.outflow
):
    row = Transaction(
        startup_id=startup.id,
        date=TODAY - timedelta(days=days_ago),
        description="FEED LINE",
        amount_minor=amount_minor,
        direction=direction,
        source=TransactionSource.bank,
        external_ref=f"mono-{uuid.uuid4()}",
    )
    db.add(row)
    db.flush()
    return row


def test_m1_a_ledger_change_after_the_preview_makes_the_token_stale(client, db):
    """The token covers what would be written: a bank row synced (or deleted) between preview
    and confirm changes the outcome, so confirm refuses instead of writing something unseen."""
    _u, startup, h = _member(db)
    data = _ready(client, h, _statement(f"{_d(2)},POS LUNCH,-5000"))
    assert data["rows"][0]["status"] == "ok"
    feed = _bank_row(db, startup, days_ago=2, amount_minor=500_000)
    stale = _confirm(client, h, data)
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "IMPORT_PREVIEW_STALE"
    fresh = client.get(f"{BASE}/imports/{data['batch']['id']}/preview", headers=h).json()["data"]
    assert fresh["rows"][0]["status"] == "matches_existing"
    db.delete(feed)  # and the other way: the matched row disappears
    db.flush()
    assert _confirm(client, h, fresh).json()["error"]["code"] == "IMPORT_PREVIEW_STALE"
    assert _sheet_rows(db, startup) == []


def test_m3_a_mapped_reference_does_not_make_a_row_look_like_a_possible_duplicate(client, db):
    _u, _startup, h = _member(db)
    with_ref = {**SIGNED, "reference_column": 3}
    one = csv_bytes(["Date,Narration,Amount,Ref", f"{_d(2)},POS LUNCH,-5000,R1"])
    assert _confirm(client, h, _ready(client, h, one, with_ref)).status_code == 200
    # The boundary day again, now complete: |1 is already imported, |2 is new and is NOT a
    # possible duplicate of itself.
    two = csv_bytes(
        ["Date,Narration,Amount,Ref", f"{_d(2)},POS LUNCH,-5000,R1", f"{_d(2)},POS LUNCH,-5000,R2"]
    )
    data = _ready(client, h, two, with_ref)
    assert [r["status"] for r in data["rows"]] == ["already_imported", "ok"]


def test_m2_a_failing_file_delete_never_fails_the_request_or_the_sweep(client, db, monkeypatch):
    _u, startup, h = _member(db)
    data = _ready(client, h, _statement(f"{_d(2)},A,-1000"))
    batch = _confirm(client, h, data).json()["data"]

    def broken(key):
        raise RuntimeError("storage down")

    monkeypatch.setattr(get_storage().__class__, "delete_private", lambda self, key: broken(key))
    undone = client.post(f"{BASE}/imports/{batch['id']}/undo", headers=h)
    assert undone.status_code == 200, undone.text
    assert _sheet_rows(db, startup) == []
    monkeypatch.setattr(db, "commit", db.flush)
    a = _ready(client, h, _statement(f"{_d(3)},B,-1000"))
    b = _ready(client, h, _statement(f"{_d(4)},C,-1000"))
    for bid in (a["batch"]["id"], b["batch"]["id"]):
        db.get(FinanceImportBatch, uuid.UUID(bid)).created_at = datetime.now(UTC) - timedelta(
            hours=25
        )
    db.flush()
    assert svc.run_housekeeping(db, now=datetime.now(UTC))["drafts_expired"] == 2


def test_l4_the_same_file_imported_before_is_flagged(client, db):
    _u, _startup, h = _member(db)
    content = _statement(f"{_d(2)},A,-1000")
    first = _confirm(client, h, _ready(client, h, content, account_label="GTB")).json()["data"]
    again = _ready(client, h, content, account_label="Other")
    assert again["totals"]["by_status"]["ok"] == 1  # another account: the key differs
    assert again["same_file_imported"]["id"] == first["id"]
    assert again["same_file_imported"]["account_label"] == "GTB"
    fresh = _ready(client, h, _statement(f"{_d(3)},B,-1000"))
    assert fresh["same_file_imported"] is None


def test_l7_a_failed_upload_leaves_no_stored_file(client, db, monkeypatch):
    _u, startup, h = _member(db)
    saved: list[str] = []
    real = get_storage().__class__.save_private

    def spy(self, key, content, content_type):
        saved.append(key)
        return real(self, key, content, content_type)

    monkeypatch.setattr(get_storage().__class__, "save_private", spy)
    monkeypatch.setattr(svc, "view", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    with pytest.raises(RuntimeError):
        _upload(client, h, _statement(f"{_d(2)},A,-1000"))
    assert saved and get_storage().read_private(saved[0]) is None


def test_l6_set_rows_reuses_its_preview_and_ticks_match_the_view(client, db):
    _u, _startup, h = _member(db)
    data = _ready(client, h, _statement(f"{_d(2)},A,-1000", f"{_d(1)},B,-2000"))
    bid = data["batch"]["id"]
    patched = client.patch(f"{BASE}/imports/{bid}/rows", json={"exclude": [2]}, headers=h)
    body = patched.json()["data"]
    view = client.get(f"{BASE}/imports/{bid}/preview", headers=h).json()["data"]
    assert body["preview_token"] == view["preview_token"]
    assert body["totals"] == view["totals"]


def test_an_undone_batch_says_so(client, db):
    _u, _startup, h = _member(db)
    data = _ready(client, h, _statement(f"{_d(2)},A,-1000"))
    _confirm(client, h, data)
    client.post(f"{BASE}/imports/{data['batch']['id']}/undo", headers=h)
    resp = client.get(f"{BASE}/imports/{data['batch']['id']}/preview", headers=h)
    assert resp.status_code == 409
    assert "undone" in resp.json()["error"]["message"]


# ---- sheets: a cover or notes sheet first (FE #318 walk finding 1) ----------------------------

NOTES = SheetSpec("Notes", [["Exported from online banking"], ["Keep this file private"]])


def _gtb_rows() -> list[list[object]]:
    return [*GTB_TITLE, GTB_HEADER, [_d(4), "R1", "POS SHOP", _d(4), "1,250.00", "", "10.00"]]


def _upload_xlsx(client, h, content: bytes):
    return client.post(
        f"{BASE}/imports",
        files={"file": ("book.xlsx", content, "application/octet-stream")},
        headers=h,
    )


def test_upload_skips_a_first_sheet_with_no_header_row(client, db):
    _u, _s, h = _member(db)
    content = build_xlsx(Book([NOTES, SheetSpec("Statement", _gtb_rows())]))
    up = _upload_xlsx(client, h, content)
    assert up.status_code == 201, up.text
    data = up.json()["data"]
    assert data["batch"]["sheet"] == "Statement"
    assert data["suggested_mapping"]["sheet"] == "Statement"
    assert data["suggested_mapping"]["amount_mode"] == "split"


def test_upload_keeps_the_first_sheet_when_it_has_a_header_row(client, db):
    _u, _s, h = _member(db)
    content = build_xlsx(Book([SheetSpec("Statement", _gtb_rows()), NOTES]))
    data = _upload_xlsx(client, h, content).json()["data"]
    assert data["batch"]["sheet"] == "Statement"


def test_switch_sheet_without_a_mapping_and_back(client, db):
    _u, _s, h = _member(db)
    content = build_xlsx(Book([NOTES, SheetSpec("Statement", _gtb_rows())]))
    data = _upload_xlsx(client, h, content).json()["data"]
    bid = data["batch"]["id"]

    to_notes = client.put(f"{BASE}/imports/{bid}/sheet", json={"sheet": "Notes"}, headers=h)
    assert to_notes.status_code == 200, to_notes.text
    notes = to_notes.json()["data"]
    assert notes["batch"]["sheet"] == "Notes"
    assert notes["mapping"] is None
    assert notes["suggested_mapping"] is None
    assert notes["preview_token"] is None
    assert [r["cells"][0] for r in notes["raw_head"]] == [
        "Exported from online banking",
        "Keep this file private",
    ]

    back = client.put(f"{BASE}/imports/{bid}/sheet", json={"sheet": "Statement"}, headers=h)
    assert back.status_code == 200, back.text
    statement = back.json()["data"]
    assert statement["batch"]["sheet"] == "Statement"
    assert statement["suggested_mapping"]["sheet"] == "Statement"
    suggested = statement["suggested_mapping"]
    mapping = {k: suggested[k] for k in svc._MAPPING_KEYS if k in suggested}
    put = client.put(f"{BASE}/imports/{bid}/mapping", json=mapping, headers=h)
    assert put.status_code == 200, put.text
    assert _confirm(client, h, put.json()["data"]).status_code == 200


def test_switch_sheet_clears_the_mapping_and_ticks(client, db):
    _u, _s, h = _member(db)
    content = build_xlsx(Book([SheetSpec("Statement", _gtb_rows()), NOTES]))
    data = _upload_xlsx(client, h, content).json()["data"]
    bid = data["batch"]["id"]
    suggested = data["suggested_mapping"]
    mapping = {k: suggested[k] for k in svc._MAPPING_KEYS if k in suggested}
    assert client.put(f"{BASE}/imports/{bid}/mapping", json=mapping, headers=h).status_code == 200
    out = client.put(f"{BASE}/imports/{bid}/sheet", json={"sheet": "Notes"}, headers=h)
    batch = db.get(FinanceImportBatch, uuid.UUID(bid))
    db.refresh(batch)
    assert out.status_code == 200
    assert batch.mapping is None
    assert batch.overrides == {}
    assert batch.header_row is None


def test_switch_sheet_refuses_an_unknown_sheet_and_a_csv(client, db):
    _u, _s, h = _member(db)
    content = build_xlsx(Book([NOTES, SheetSpec("Statement", _gtb_rows())]))
    bid = _upload_xlsx(client, h, content).json()["data"]["batch"]["id"]
    bad = client.put(f"{BASE}/imports/{bid}/sheet", json={"sheet": "Nope"}, headers=h)
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "IMPORT_MAPPING_INVALID"

    csv_bid = _upload(client, h, _statement(f"{_d(2)},A,-1000")).json()["data"]["batch"]["id"]
    on_csv = client.put(f"{BASE}/imports/{csv_bid}/sheet", json={"sheet": "Sheet1"}, headers=h)
    assert on_csv.status_code == 422
    assert on_csv.json()["error"]["code"] == "IMPORT_MAPPING_INVALID"
