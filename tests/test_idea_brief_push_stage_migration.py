import subprocess

REVISION = "0114_idea_brief_push_stage"
PREVIOUS = "0112_idea_coach_allowance"


def _alembic(*args: str) -> subprocess.CompletedProcess:
    cmd = ["poetry", "run", "alembic", *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


def test_migration_chain_single_head_includes_idea_brief_push_stage():
    # One head, and this revision somewhere in the chain (survives others merging ahead). The id
    # is matched in full; if the migration is renumbered (see its CHAIN NOTE), update REVISION.
    heads = _alembic("heads")
    assert heads.returncode == 0, heads.stderr
    assert heads.stdout.count("(head)") == 1
    history = _alembic("history")
    assert history.returncode == 0, history.stderr
    assert REVISION in history.stdout


def test_upgrade_then_downgrade_round_trips():
    up = _alembic("upgrade", "head")
    assert up.returncode == 0, up.stderr
    down = _alembic("downgrade", PREVIOUS)
    assert down.returncode == 0, down.stderr
    reup = _alembic("upgrade", "head")
    assert reup.returncode == 0, reup.stderr


def test_downgrade_removes_only_the_slice_c_columns():
    from sqlalchemy import create_engine, inspect

    from app.core.config import settings

    def columns(insp, table):
        return {c["name"] for c in insp.get_columns(table)}

    assert _alembic("upgrade", "head").returncode == 0
    assert _alembic("downgrade", PREVIOUS).returncode == 0
    try:
        insp = inspect(create_engine(settings.DATABASE_URL))
        briefs = columns(insp, "idea_briefs")
        assert not {"stage_suggestion", "stage_suggestion_resolved_at"} & briefs
        assert "first_all_clear_at" in briefs  # slice A's column stays
        assert "action" not in columns(insp, "mission_tasks")
    finally:
        assert _alembic("upgrade", "head").returncode == 0
    insp = inspect(create_engine(settings.DATABASE_URL))
    assert {"stage_suggestion", "stage_suggestion_resolved_at"} <= columns(insp, "idea_briefs")
    assert "action" in columns(insp, "mission_tasks")
    checks = {c["name"] for c in insp.get_check_constraints("idea_briefs")}
    assert "ck_idea_briefs_stage_suggestion" in checks
