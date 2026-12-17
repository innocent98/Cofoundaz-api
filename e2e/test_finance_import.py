"""Live Finance spreadsheet-import journeys (design `2026-12-17-finance-spreadsheet-import-design.md`).

IMP-0 (`test_ledger_amounts_above_the_old_int32_cap_journey`): the ledger money columns are BIGINT
(D-FIN-IMP-10). A founder records a NGN 50m raise, a NGN 30m expense and a NGN 40m invoice that is
sent and marked paid; cash flow adds them exactly; one kobo above the new cap is a 422 on every
money write.

Every response body is captured, complete and untrimmed, to `e2e/_captures/finance_import/*.json`
(the verbatim source for docs/fe-integration-guide-finance-import.md).
"""

from datetime import UTC, datetime

import httpx

from app.core.money import LEDGER_MAX_MINOR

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
