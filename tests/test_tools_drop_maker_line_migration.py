"""0121_tools_drop_maker_line: the two Featured tools lose "by Beyric"; a staff maker line is kept."""

import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

from app.core.config import settings

REVISION = "0121_tools_drop_maker_line"
PREVIOUS = "0120_tools_note_taker_name"
ROOT = Path(__file__).resolve().parents[1]


def _alembic(*args: str) -> subprocess.CompletedProcess:
    cmd = [sys.executable, "-m", "alembic", *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=False, cwd=ROOT)


def _makers() -> dict[str, str | None]:
    with create_engine(settings.DATABASE_URL).connect() as conn:
        rows = conn.execute(
            text("SELECT slug, maker FROM tools WHERE slug IN ('luran-ai', 'beyric-note-taker')")
        ).all()
    return {r.slug: r.maker for r in rows}


def _set_maker(slug: str, maker: str | None) -> None:
    with create_engine(settings.DATABASE_URL).begin() as conn:
        conn.execute(text("UPDATE tools SET maker = :m WHERE slug = :s"), {"m": maker, "s": slug})


def test_single_head_includes_the_revision():
    heads = _alembic("heads")
    assert heads.returncode == 0, heads.stderr
    assert heads.stdout.count("(head)") == 1
    assert REVISION in _alembic("history").stdout


def test_round_trip_and_staff_maker_is_kept():
    assert _alembic("upgrade", "head").returncode == 0
    try:
        assert _makers() == {"luran-ai": None, "beyric-note-taker": None}
        assert _alembic("downgrade", PREVIOUS).returncode == 0
        assert _makers() == {"luran-ai": "by Beyric", "beyric-note-taker": "by Beyric"}
        # A maker line staff typed in Admin › Tools survives the upgrade.
        _set_maker("luran-ai", "by Luran Labs")
        assert _alembic("upgrade", "head").returncode == 0
        assert _makers() == {"luran-ai": "by Luran Labs", "beyric-note-taker": None}
    finally:
        _set_maker("luran-ai", None)
        assert _alembic("upgrade", "head").returncode == 0
