"""0120_tools_note_taker_name: the seeded note-taker reads "Note Taker"; a staff rename is kept."""

import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

from app.core.config import settings

REVISION = "0120_tools_note_taker_name"
PREVIOUS = "0119_tools"
ROOT = Path(__file__).resolve().parents[1]


def _alembic(*args: str) -> subprocess.CompletedProcess:
    cmd = [sys.executable, "-m", "alembic", *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=False, cwd=ROOT)


def _name() -> str:
    with create_engine(settings.DATABASE_URL).connect() as conn:
        return conn.execute(
            text("SELECT name FROM tools WHERE slug = 'beyric-note-taker'")
        ).scalar_one()


def _set_name(name: str) -> None:
    with create_engine(settings.DATABASE_URL).begin() as conn:
        conn.execute(
            text("UPDATE tools SET name = :n WHERE slug = 'beyric-note-taker'"), {"n": name}
        )


def test_single_head_includes_the_revision():
    heads = _alembic("heads")
    assert heads.returncode == 0, heads.stderr
    assert heads.stdout.count("(head)") == 1
    assert REVISION in _alembic("history").stdout


def test_rename_round_trip_and_staff_names_are_kept():
    assert _alembic("upgrade", "head").returncode == 0
    try:
        assert _name() == "Note Taker"
        assert _alembic("downgrade", PREVIOUS).returncode == 0
        assert _name() == "Beyric Note Taker"
        # A name staff chose in Admin › Tools survives the upgrade.
        _set_name("Meeting Notes")
        assert _alembic("upgrade", "head").returncode == 0
        assert _name() == "Meeting Notes"
    finally:
        _set_name("Note Taker")
        assert _alembic("upgrade", "head").returncode == 0
