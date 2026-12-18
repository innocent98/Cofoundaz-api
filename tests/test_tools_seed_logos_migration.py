"""0122_tools_seed_logos: seeded tools point at the FE's static logos; an uploaded logo is kept."""

import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

from app.core.config import settings

REVISION = "0122_tools_seed_logos"
PREVIOUS = "0121_tools_drop_maker_line"
ROOT = Path(__file__).resolve().parents[1]


def _alembic(*args: str) -> subprocess.CompletedProcess:
    cmd = [sys.executable, "-m", "alembic", *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=False, cwd=ROOT)


def _logos() -> dict[str, str | None]:
    with create_engine(settings.DATABASE_URL).connect() as conn:
        rows = conn.execute(text("SELECT slug, logo_url FROM tools")).all()
    return {r.slug: r.logo_url for r in rows}


def _set_logo(slug: str, url: str | None) -> None:
    with create_engine(settings.DATABASE_URL).begin() as conn:
        conn.execute(text("UPDATE tools SET logo_url = :u WHERE slug = :s"), {"u": url, "s": slug})


def test_single_head_includes_the_revision():
    heads = _alembic("heads")
    assert heads.returncode == 0, heads.stderr
    assert heads.stdout.count("(head)") == 1
    assert REVISION in _alembic("history").stdout


def test_round_trip_and_an_uploaded_logo_is_kept():
    assert _alembic("upgrade", "head").returncode == 0
    try:
        logos = _logos()
        for slug in ("luran-ai", "beyric-note-taker", "github", "flutterwave"):
            assert logos[slug] == f"/tools/logos/{slug}.png"
        assert logos["paystack"] is None  # its site blocks automated downloads
        assert _alembic("downgrade", PREVIOUS).returncode == 0
        assert all(v is None for v in _logos().values())
        # A logo staff uploaded in Admin › Tools survives the upgrade.
        _set_logo("github", "https://res.cloudinary.com/example/tools/github.png")
        assert _alembic("upgrade", "head").returncode == 0
        assert _logos()["github"] == "https://res.cloudinary.com/example/tools/github.png"
        assert _logos()["flutterwave"] == "/tools/logos/flutterwave.png"
    finally:
        _set_logo("github", "/tools/logos/github.png")
        assert _alembic("upgrade", "head").returncode == 0
