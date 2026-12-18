"""0119_tools: one head, the seed rows, and a downgrade that removes everything."""

import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect, text

from app.core.config import settings

REVISION = "0119_tools"
PREVIOUS = "0118_finance_imports"
ROOT = Path(__file__).resolve().parents[1]


def _alembic(*args: str) -> subprocess.CompletedProcess:
    cmd = [sys.executable, "-m", "alembic", *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=False, cwd=ROOT)


def _tables() -> set[str]:
    return set(inspect(create_engine(settings.DATABASE_URL)).get_table_names())


def test_single_head_includes_the_revision():
    heads = _alembic("heads")
    assert heads.returncode == 0, heads.stderr
    assert heads.stdout.count("(head)") == 1
    assert REVISION in _alembic("history").stdout


def test_upgrade_seeds_and_downgrade_removes_everything():
    up = _alembic("upgrade", "head")
    assert up.returncode == 0, up.stderr
    engine = create_engine(settings.DATABASE_URL)
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT slug, featured, maker, connect_route FROM tools ORDER BY sort_order")
        ).all()
    seeded = {r.slug: r for r in rows}
    assert {"luran-ai", "beyric-note-taker", "github", "paystack", "flutterwave"} <= set(seeded)
    # Both stay Featured; 0121 dropped their "by Beyric" maker line (Adebayo, 2026-12-18).
    assert seeded["luran-ai"].featured and seeded["beyric-note-taker"].featured
    assert seeded["luran-ai"].maker is None and seeded["beyric-note-taker"].maker is None
    assert seeded["paystack"].connect_route == "/finance/integrations"
    assert seeded["flutterwave"].connect_route == "/finance/integrations"
    assert seeded["github"].connect_route is None and not seeded["github"].featured
    # D-TOOL-4: nothing seeded claims Cofoundaz built it.
    assert all("cofoundaz" not in (r.maker or "").lower() for r in rows)
    try:
        down = _alembic("downgrade", PREVIOUS)
        assert down.returncode == 0, down.stderr
        assert not {"tools", "tool_clicks"} & _tables()
    finally:
        again = _alembic("upgrade", "head")
        assert again.returncode == 0, again.stderr
    assert {"tools", "tool_clicks"} <= _tables()
