"""Live Finance spreadsheet-import journeys (design `2026-12-17-finance-spreadsheet-import-design.md`).

IMP-B (`test_spreadsheet_import_journey`): upload a statement, map its columns, review the preview
(a hand-typed row matched and ticked back in, a row unticked), confirm, list, re-upload with the
remembered layout (every row already imported), refusals, another workspace's 404, and undo.

IMP-0 (`test_ledger_amounts_above_the_old_int32_cap_journey`): the ledger money columns are BIGINT
(D-FIN-IMP-10). A founder records a NGN 50m raise, a NGN 30m expense and a NGN 40m invoice that is
sent and marked paid; cash flow adds them exactly; one kobo above the new cap is a 422 on every
money write.

Every response body is captured, complete and untrimmed, to `e2e/_captures/finance_import/*.json`
(the verbatim source for docs/fe-integration-guide-finance-import.md).
"""

from datetime import UTC, datetime, timedelta

import httpx

from app.core.money import LEDGER_MAX_MINOR
from app.services.finance.xlsx import build_xlsx

G = "finance_import"
RAISE = 5_000_000_000  # NGN 50,000,000.00
EXPENSE = 3_000_000_000  # NGN 30,000,000.00
INVOICE_PRICE = 4_000_000_000  # NGN 40,000,000.00


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _onboard(c, auth: dict, *, founder: str, startup: str) -> str:
    c.get("/api/v1/onboarding/state", headers=auth)
    c.patch("/api/v1/onboarding/state", headers=auth, json={"step": 1, "full_name": founder})
    c.patch("/api/v1/onboarding/state", headers=auth, json={"step": 2, "name": startup})
    c.patch(
        "/api/v1/onboarding/state",
        headers=auth,
        json={"step": 3, "industry": "Fintech", "business_model": "b2b", "stage": "validation"},
    )
    c.patch("/api/v1/onboarding/state", headers=auth, json={"step": 4, "goals": ["Grow revenue"]})
    done = c.post("/api/v1/onboarding/complete", headers=auth)
    assert done.status_code == 200, done.text
    return c.get("/api/v1/auth/me", headers=auth).json()["data"]["active_workspace_id"]


def test_ledger_amounts_above_the_old_int32_cap_journey(base_url, make_verified_user, capture):
    today = str(datetime.now(UTC).date())
    with httpx.Client(base_url=base_url, timeout=20.0) as c:
        u = make_verified_user(c)
        auth = _auth(c.post("/api/v1/auth/login", json=u).json()["data"]["access_token"])
        ws = _onboard(c, auth, founder="Ada Founder", startup="Big Raise Co")
        f = {**auth, "X-Workspace-Id": ws}

        # 1. A NGN 50m raise: above the old NGN 21,474,836.47 row cap.
        raise_ = c.post(
            "/api/v1/finance/transactions",
            headers=f,
            json={
                "date": today,
                "description": "Seed round",
                "category": "Funding",
                "amount_minor": RAISE,
                "direction": "in",
            },
        )
        assert raise_.status_code == 200, raise_.text
        assert raise_.json()["data"]["amount_minor"] == RAISE
        capture(G, "imp0_transaction_create_50m", raise_)

        # 2. A NGN 30m expense posts a NGN 30m outflow.
        expense = c.post(
            "/api/v1/finance/expenses",
            headers=f,
            json={
                "vendor": "Office fit-out",
                "category": "Office",
                "expense_date": today,
                "amount_minor": EXPENSE,
            },
        )
        assert expense.status_code == 200, expense.text
        assert expense.json()["data"]["amount_minor"] == EXPENSE
        capture(G, "imp0_expense_create_30m", expense)

        # 3. A NGN 40m invoice (+ 7.5% VAT), sent and marked paid: the inflow is the total.
        inv = c.post(
            "/api/v1/finance/invoices",
            headers=f,
            json={
                "client_name": "Acme Ltd",
                "client_email": "billing@acme-client.example",
                "line_items": [
                    {
                        "description": "Platform build",
                        "quantity": 1,
                        "unit_price_minor": 4_000_000_000,
                    }
                ],
                "tax_percent": 7.5,
                "terms": "net_30",
            },
        )
        assert inv.status_code in (200, 201), inv.text
        total = inv.json()["data"]["total_minor"]
        assert total == 4_300_000_000
        capture(G, "imp0_invoice_create_40m", inv)
        inv_id = inv.json()["data"]["id"]
        sent = c.post(f"/api/v1/finance/invoices/{inv_id}/send", headers=f)
        assert sent.status_code == 200, sent.text
        paid = c.post(f"/api/v1/finance/invoices/{inv_id}/mark-paid", headers=f)
        assert paid.status_code == 200, paid.text
        capture(G, "imp0_invoice_mark_paid_43m", paid)

        # 4. The ledger and cash flow carry the exact kobo.
        ledger = c.get("/api/v1/finance/transactions", headers=f)
        assert ledger.status_code == 200, ledger.text
        amounts = sorted(t["amount_minor"] for t in ledger.json()["data"]["transactions"])
        assert amounts == [EXPENSE, total, RAISE]
        capture(G, "imp0_transactions_list", ledger)
        flow = c.get("/api/v1/finance/cash-flow", headers=f)
        assert flow.status_code == 200, flow.text
        assert flow.json()["data"]["cash_on_hand"] == RAISE + total - EXPENSE
        capture(G, "imp0_cash_flow", flow)

        # 5. One kobo above the new cap is refused on every money write (422, not a 500).
        over = LEDGER_MAX_MINOR + 1
        tx_over = c.post(
            "/api/v1/finance/transactions",
            headers=f,
            json={"date": today, "description": "Too big", "amount_minor": over, "direction": "in"},
        )
        assert tx_over.status_code == 422, tx_over.text
        capture(G, "imp0_error_transaction_over_cap", tx_over)
        exp_over = c.post(
            "/api/v1/finance/expenses",
            headers=f,
            json={"vendor": "X", "category": "Office", "expense_date": today, "amount_minor": over},
        )
        assert exp_over.status_code == 422, exp_over.text
        capture(G, "imp0_error_expense_over_cap", exp_over)
        inv_over = c.post(
            "/api/v1/finance/invoices",
            headers=f,
            json={
                "client_name": "Acme Ltd",
                "client_email": "billing@acme-client.example",
                "line_items": [{"description": "x", "quantity": 1, "unit_price_minor": over - 1}],
                "tax_percent": 7.5,
                "terms": "net_30",
            },
        )
        assert inv_over.status_code == 422, inv_over.text
        capture(G, "imp0_error_invoice_total_over_cap", inv_over)


# ---- IMP-B: upload, map, review, confirm, history, undo ---------------------------------------


def _day(days_ago: int) -> str:
    return (datetime.now(UTC).date() - timedelta(days=days_ago)).strftime("%d/%m/%Y")


def _csv(*lines: str) -> bytes:
    return "\r\n".join(lines).encode()


def _statement() -> bytes:
    """An Access-style signed-amount CSV. Placeholder narrations; no real account data."""
    return _csv(
        "ACCESS BANK STATEMENT",
        "Account,placeholder-0000000000",
        "",
        "Date,Narration,Reference,Amount,Balance",
        f"{_day(6)},Opening balance,,,1000000.00",
        f"{_day(5)},POS LUNCH SPOT,R-001,-5000.00,995000.00",
        f"{_day(5)},POS LUNCH SPOT,R-002,-5000.00,990000.00",
        f"{_day(4)},TRANSFER FROM CLIENT A,R-003,250000.00,1240000.00",
        f"{_day(3)},HOSTING INVOICE 42,R-004,-48500.00,1191500.00",
        f"{_day(2)},CASH DEPOSIT,R-005,90000.00,1281500.00",
        f"{_day(2)},Bad amount row,R-006,12.345,",
        f"{_day(1)},USD CARD,R-007,$100,",
        f"{_day(1)},Closing balance,,,1281500.00",
    )


def _upload(c, f: dict, name: str, content: bytes, ctype: str = "text/csv"):
    return c.post("/api/v1/finance/imports", headers=f, files={"file": (name, content, ctype)})


# Placeholder written in place of `preview_token` in captures. The real value is 64 lowercase hex
# characters (an unkeyed sha256 fingerprint of the preview, not a credential), but secret scanners
# (gitleaks, GitGuardian) flag any 64-hex string next to "token", and they scan the PR's whole
# history. The tests still use the real token; only the written capture is masked.
TOKEN_PLACEHOLDER = "PLACEHOLDER-sha256-preview-token-not-a-secret".ljust(64, "0")


def _masking(capture_json):
    def _capture(group: str, name: str, resp: httpx.Response) -> None:
        body = resp.json()
        data = body.get("data") if isinstance(body, dict) else None
        if isinstance(data, dict) and data.get("preview_token"):
            data["preview_token"] = TOKEN_PLACEHOLDER
        capture_json(group, name, body)

    return _capture


def test_spreadsheet_import_journey(base_url, make_verified_user, capture_json):
    capture = _masking(capture_json)  # every IMP-B capture masks preview_token
    with httpx.Client(base_url=base_url, timeout=30.0) as c:
        u = make_verified_user(c)
        auth = _auth(c.post("/api/v1/auth/login", json=u).json()["data"]["access_token"])
        ws = _onboard(c, auth, founder="Ada Founder", startup="Statement Co")
        f = {**auth, "X-Workspace-Id": ws}

        # A cash deposit already typed in by hand: the statement's copy will match it.
        manual = c.post(
            "/api/v1/finance/transactions",
            headers=f,
            json={
                "date": (datetime.now(UTC).date() - timedelta(days=2)).isoformat(),
                "description": "Cash from event",
                "amount_minor": 9_000_000,
                "direction": "in",
            },
        )
        assert manual.status_code == 200, manual.text

        # 1. Upload: header found under the title rows, columns suggested, nothing mapped yet.
        up = _upload(c, f, "access-statement.csv", _statement())
        assert up.status_code == 201, up.text
        capture(G, "impb_upload_201", up)
        data = up.json()["data"]
        bid = data["batch"]["id"]
        assert data["batch"]["header_row"] == 4 and data["mapping"] is None
        suggested = data["suggested_mapping"]
        assert suggested["amount_mode"] == "signed"

        # 2. Map the columns: the Review step's body.
        mapping = {
            k: suggested[k]
            for k in (
                "header_row",
                "date_column",
                "description_column",
                "amount_mode",
                "amount_column",
                "reference_column",
            )
        }
        mapped = c.put(
            f"/api/v1/finance/imports/{bid}/mapping",
            headers=f,
            json={**mapping, "account_label": "Access current"},
        )
        assert mapped.status_code == 200, mapped.text
        capture(G, "impb_mapping_put", mapped)
        review = mapped.json()["data"]
        by_status = review["totals"]["by_status"]
        assert by_status["matches_existing"] == 1 and by_status["error"] == 2

        # 3. One filtered page.
        page = c.get(f"/api/v1/finance/imports/{bid}/preview?status=matches_existing", headers=f)
        assert page.status_code == 200, page.text
        capture(G, "impb_preview_matches_existing", page)
        matched_row = page.json()["data"]["rows"][0]["row"]

        # 4. Untick the hosting row, tick the matched deposit back in.
        hosting = next(r["row"] for r in review["rows"] if "HOSTING" in r["raw"][1])
        rows = c.patch(
            f"/api/v1/finance/imports/{bid}/rows",
            headers=f,
            json={"include": [matched_row], "exclude": [hosting]},
        )
        assert rows.status_code == 200, rows.text
        capture(G, "impb_rows_patch", rows)
        token = rows.json()["data"]["preview_token"]

        # 5. The old token is refused; the new one imports.
        stale = c.post(
            f"/api/v1/finance/imports/{bid}/confirm",
            headers=f,
            json={"preview_token": review["preview_token"]},
        )
        assert stale.status_code == 409, stale.text
        capture(G, "impb_error_confirm_stale_409", stale)
        done = c.post(
            f"/api/v1/finance/imports/{bid}/confirm",
            headers=f,
            json={"preview_token": token, "remember_layout": True},
        )
        assert done.status_code == 200, done.text
        capture(G, "impb_confirm_200", done)
        assert done.json()["data"]["summary"]["added"] == 4
        again = c.post(
            f"/api/v1/finance/imports/{bid}/confirm", headers=f, json={"preview_token": token}
        )
        assert again.status_code == 409, again.text
        capture(G, "impb_error_confirm_again_409", again)

        ledger = c.get("/api/v1/finance/transactions", headers=f)
        capture(G, "impb_transactions_after_confirm", ledger)
        assert sum(t["source"] == "spreadsheet" for t in ledger.json()["data"]["transactions"]) == 4

        # Imported rows are read-only except the category.
        sheet_tx = next(
            t for t in ledger.json()["data"]["transactions"] if t["source"] == "spreadsheet"
        )
        locked = c.patch(
            f"/api/v1/finance/transactions/{sheet_tx['id']}",
            headers=f,
            json={"description": "edited"},
        )
        assert locked.status_code == 422, locked.text
        capture(G, "impb_error_imported_row_read_only_422", locked)
        recat = c.patch(
            f"/api/v1/finance/transactions/{sheet_tx['id']}",
            headers=f,
            json={"category": "Meals"},
        )
        assert recat.status_code == 200, recat.text
        closed = c.get(f"/api/v1/finance/imports/{bid}/preview", headers=f)
        assert closed.status_code == 409, closed.text
        capture(G, "impb_error_preview_after_confirm_409", closed)

        # 6. History and one batch.
        capture(G, "impb_imports_list", c.get("/api/v1/finance/imports", headers=f))
        one = c.get(f"/api/v1/finance/imports/{bid}", headers=f)
        capture(G, "impb_import_get", one)
        assert one.json()["data"]["undo"]["rows"] == 4

        # 7. The same file again: the remembered layout applies; every imported row is locked.
        dup = _upload(c, f, "access-statement.csv", _statement())
        assert dup.status_code == 201, dup.text
        capture(G, "impb_upload_again_remembered_layout", dup)
        dup_data = dup.json()["data"]
        assert dup_data["mapping"] is not None
        assert dup_data["totals"]["by_status"]["already_imported"] == 4
        dup_id = dup_data["batch"]["id"]
        dup_token = dup_data["preview_token"]
        c.patch(
            f"/api/v1/finance/imports/{dup_id}/rows",
            headers=f,
            json={"exclude": [r["row"] for r in dup_data["rows"] if r["include"]]},
        )
        fresh = c.get(f"/api/v1/finance/imports/{dup_id}/preview", headers=f).json()["data"]
        nothing = c.post(
            f"/api/v1/finance/imports/{dup_id}/confirm",
            headers=f,
            json={"preview_token": fresh["preview_token"]},
        )
        assert nothing.status_code == 422, nothing.text
        capture(G, "impb_error_nothing_to_import_422", nothing)
        assert dup_token
        discarded = c.delete(f"/api/v1/finance/imports/{dup_id}", headers=f)
        assert discarded.status_code == 200, discarded.text
        capture(G, "impb_discard_draft", discarded)

        # Another export of the same account: same day and amount, other narration.
        variant = _upload(
            c,
            f,
            "access-other-export.csv",
            _csv(
                "Date,Narration,Reference,Amount,Balance",
                f"{_day(4)},TRF CLIENT A LTD,X-9,250000.00,1240000.00",
            ),
        )
        vid = variant.json()["data"]["batch"]["id"]
        possible = c.put(
            f"/api/v1/finance/imports/{vid}/mapping",
            headers=f,
            json={
                "header_row": 1,
                "date_column": 0,
                "description_column": 1,
                "amount_mode": "signed",
                "amount_column": 3,
                "account_label": "Access current",
            },
        )
        assert possible.status_code == 200, possible.text
        assert possible.json()["data"]["rows"][0]["status"] == "possible_duplicate"
        capture(G, "impb_preview_possible_duplicate", possible)

        # An Excel statement with title rows and split debit / credit columns.
        gtb_rows = [
            ["GUARANTY TRUST BANK"],
            ["Account", "placeholder-0000000000"],
            [],
            [
                "Trans. Date",
                "Reference",
                "Narration",
                "Value Date",
                "Debit",
                "Credit",
                "Balance",
            ],
            [_day(3), "S1", "POS SUPERMART", _day(3), "12,500.00", "", "987,500.00"],
            [
                _day(2),
                "S2",
                "INFLOW FROM CLIENT B",
                _day(2),
                "",
                "75,000.00",
                "1,062,500.00",
            ],
        ]
        book = build_xlsx([("Statement", gtb_rows)])
        xlsx = _upload(c, f, "gtb-statement.xlsx", book, "application/octet-stream")
        assert xlsx.status_code == 201, xlsx.text
        capture(G, "impb_upload_xlsx_201", xlsx)

        # A workbook whose first sheet is a notes page: upload opens the first sheet that has a
        # header row. Any sheet can be shown without choosing its columns first (PUT /sheet).
        notes = ["Exported from online banking"], ["Keep this file private"]
        two = build_xlsx([("Notes", list(notes)), ("Statement", gtb_rows)])
        skip = _upload(c, f, "notes-first.xlsx", two, "application/octet-stream")
        assert skip.status_code == 201, skip.text
        assert skip.json()["data"]["batch"]["sheet"] == "Statement"
        capture(G, "impb_upload_notes_first_sheet_201", skip)
        two_id = skip.json()["data"]["batch"]["id"]
        to_notes = c.put(
            f"/api/v1/finance/imports/{two_id}/sheet", headers=f, json={"sheet": "Notes"}
        )
        assert to_notes.status_code == 200, to_notes.text
        assert to_notes.json()["data"]["mapping"] is None
        capture(G, "impb_sheet_put_notes", to_notes)
        back = c.put(
            f"/api/v1/finance/imports/{two_id}/sheet", headers=f, json={"sheet": "Statement"}
        )
        assert back.status_code == 200, back.text
        capture(G, "impb_sheet_put_statement", back)
        nope = c.put(f"/api/v1/finance/imports/{two_id}/sheet", headers=f, json={"sheet": "Nope"})
        assert nope.status_code == 422, nope.text
        capture(G, "impb_error_sheet_unknown_422", nope)
        assert c.delete(f"/api/v1/finance/imports/{two_id}", headers=f).status_code in (200, 204)

        # 8. Remembered layouts.
        profiles = c.get("/api/v1/finance/import-profiles", headers=f)
        capture(G, "impb_import_profiles", profiles)
        layout_id = profiles.json()["data"]["profiles"][0]["id"]

        # 9. Another workspace sees nothing.
        other = make_verified_user(c)
        oauth = _auth(c.post("/api/v1/auth/login", json=other).json()["data"]["access_token"])
        ows = _onboard(c, oauth, founder="Bo Other", startup="Other Co")
        of = {**oauth, "X-Workspace-Id": ows}
        idor = c.get(f"/api/v1/finance/imports/{bid}", headers=of)
        assert idor.status_code == 404, idor.text
        capture(G, "impb_error_other_workspace_404", idor)

        # 10. Wrong files.
        xls = _upload(c, f, "old.xls", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 512)
        assert xls.status_code == 422, xls.text
        capture(G, "impb_error_xls_422", xls)
        pdf = _upload(c, f, "statement.pdf", b"%PDF-1.7 placeholder", "application/pdf")
        capture(G, "impb_error_pdf_422", pdf)
        big = _upload(c, f, "big.csv", b"a,b\r\n" * (5 * 1024 * 1024 // 5 + 1))
        assert big.status_code == 422, big.text
        capture(G, "impb_error_too_large_422", big)
        many = _upload(
            c, f, "many.csv", _csv("Date,Narration,Amount", *[f"{_day(1)},Row,-1"] * 5_001)
        )
        many_id = many.json()["data"]["batch"]["id"]
        too_many = c.put(
            f"/api/v1/finance/imports/{many_id}/mapping",
            headers=f,
            json={
                "header_row": 1,
                "date_column": 0,
                "description_column": 1,
                "amount_mode": "signed",
                "amount_column": 2,
            },
        )
        assert too_many.status_code == 422, too_many.text
        capture(G, "impb_error_too_many_rows_422", too_many)
        bad_map = c.put(
            f"/api/v1/finance/imports/{many_id}/mapping",
            headers=f,
            json={
                "header_row": 1,
                "date_column": 0,
                "description_column": 0,
                "amount_mode": "signed",
                "amount_column": 2,
            },
        )
        assert bad_map.status_code == 422, bad_map.text
        capture(G, "impb_error_mapping_invalid_422", bad_map)

        # 11. Undo: every row of the batch leaves the ledger; the file is deleted.
        undone = c.post(f"/api/v1/finance/imports/{bid}/undo", headers=f)
        assert undone.status_code == 200, undone.text
        capture(G, "impb_undo_200", undone)
        twice = c.post(f"/api/v1/finance/imports/{bid}/undo", headers=f)
        assert twice.status_code == 409, twice.text
        capture(G, "impb_error_undo_again_409", twice)
        after = c.get("/api/v1/finance/transactions", headers=f).json()["data"]["transactions"]
        assert not any(t["source"] == "spreadsheet" for t in after)

        # 12. Forget the remembered layout.
        forgot = c.delete(f"/api/v1/finance/import-profiles/{layout_id}", headers=f)
        assert forgot.status_code == 200, forgot.text
        capture(G, "impb_import_profile_delete", forgot)
