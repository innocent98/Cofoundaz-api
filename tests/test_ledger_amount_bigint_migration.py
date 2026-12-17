"""0117_ledger_amount_bigint: the ledger money columns are BIGINT, and the downgrade refuses to
narrow them while a row holds more than INTEGER can (instead of failing half-way)."""

import subprocess
import sys
import uuid
from pathlib import Path

from sqlalchemy import create_engine, inspect, text

from app.core.config import settings

REVISION = "0117_ledger_amount_bigint"
PREVIOUS = "0116_legal_foldins"
ROOT = Path(__file__).resolve().parents[1]
COLUMNS = {
    "transactions": {"amount_minor"},
    "expenses": {"amount_minor"},
    "invoices": {"subtotal_minor", "tax_minor", "total_minor"},
}


def _alembic(*args: str) -> subprocess.CompletedProcess:
    # This checkout's alembic/ and this interpreter, wherever pytest was started from.
    cmd = [sys.executable, "-m", "alembic", *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=False, cwd=ROOT)


def _types() -> dict[tuple[str, str], str]:
    insp = inspect(create_engine(settings.DATABASE_URL))
    return {
        (table, c["name"]): str(c["type"])
        for table, names in COLUMNS.items()
        for c in insp.get_columns(table)
        if c["name"] in names
    }


def test_single_head_includes_the_revision():
    heads = _alembic("heads")
    assert heads.returncode == 0, heads.stderr
    assert heads.stdout.count("(head)") == 1
    history = _alembic("history")
    assert REVISION in history.stdout


def test_upgrade_widens_and_downgrade_narrows():
    assert _alembic("upgrade", "head").returncode == 0
    assert set(_types().values()) == {"BIGINT"}
    try:
        down = _alembic("downgrade", PREVIOUS)
        assert down.returncode == 0, down.stderr
        assert set(_types().values()) == {"INTEGER"}
    finally:
        assert _alembic("upgrade", "head").returncode == 0
    assert set(_types().values()) == {"BIGINT"}


def test_downgrade_refuses_while_a_row_exceeds_integer():
    assert _alembic("upgrade", "head").returncode == 0
    engine = create_engine(settings.DATABASE_URL)
    row_id = uuid.uuid4()
    with engine.begin() as conn:
        # FK checks off for this one row: the guard reads amounts only, so no workspace is needed.
        conn.execute(text("SET LOCAL session_replication_role = replica"))
        conn.execute(
            text(
                "INSERT INTO transactions (id, startup_id, date, description, amount_minor, "
                "direction) VALUES (:id, :sid, '2026-12-01', 'NGN 50m raise', 5000000000, 'in')"
            ),
            {"id": row_id, "sid": uuid.uuid4()},
        )
    try:
        down = _alembic("downgrade", PREVIOUS)
        assert down.returncode != 0
        assert "Cannot narrow transactions.amount_minor" in down.stderr
        assert set(_types().values()) == {"BIGINT"}  # nothing narrowed, the rows are intact
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM transactions WHERE id = :id"), {"id": row_id})
        assert _alembic("upgrade", "head").returncode == 0
