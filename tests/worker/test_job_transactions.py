"""Guard for the worker SAVEPOINT bug (API #269, sales outreach 72b65be9).

The runner runs every handler inside `db.begin_nested()` unless it is registered with
`manages_transactions=True`. A handler whose call path commits or rolls back the session it was
handed closes that SAVEPOINT, and the next statement raises "Can't operate on closed
transaction": the job then fails on every run. Two guards:

* static: no handler registered *without* manages_transactions can reach a `db.commit()` /
  `db.rollback()` / `db.begin()` through a uniquely named function in app/services, app/platform
  or app/worker; and the self-managed set is pinned, so adding one is a conscious choice.
* dynamic: every global scheduled sweep runs through `runner.run_once` (as production does) and
  must not fail with the closed-transaction error.
"""

import ast
import collections
import pathlib
import re
import sys

import pytest

from app.db.models.enums import JobStatus
from app.db.models.job import Job
from app.worker import runner

APP = pathlib.Path(__file__).resolve().parents[2] / "app"
TXN_CALLS = {"commit", "rollback", "begin"}
# Receivers that are the runner's session. Other names (own, s, ...) are sessions the code opened
# itself (SessionLocal), which is the sanctioned way to commit from inside a wrapped job.
SESSION_NAMES = {"db", "session"}

# Jobs that commit for themselves on purpose. Keep in step with docs/sop/*worker-job-savepoint-audit.md.
EXPECTED_SELF_MANAGED = {
    "ai.cofounder.reply",
    "marketplace.timers",
    "scheduled.documents.trash_purge",
    "scheduled.finance.import_housekeeping",
    "scheduled.sales.outreach_bounces",
    "scheduled.sales.outreach_send",
    "documents.signature_finalize",
}


@pytest.fixture(autouse=True)
def _restore_worker_registry():
    """_register_all re-imports the handler modules; put sys.modules and the registry back so
    other worker tests (which reload those modules) see exactly what they saw before."""
    modules = {m: v for m, v in sys.modules.items() if m.startswith("app.worker.handlers")}
    handlers = dict(runner.JOB_HANDLERS)
    managed = set(runner.SELF_MANAGED)
    yield
    for m in [m for m in sys.modules if m.startswith("app.worker.handlers")]:
        del sys.modules[m]
    sys.modules.update(modules)
    runner.JOB_HANDLERS.clear()
    runner.JOB_HANDLERS.update(handlers)
    runner.SELF_MANAGED.clear()
    runner.SELF_MANAGED.update(managed)


def _register_all() -> None:
    from app.worker.__main__ import register

    for name in [m for m in sys.modules if m.startswith("app.worker.handlers.")]:
        sys.modules.pop(name)
    runner.JOB_HANDLERS.clear()
    runner.SELF_MANAGED.clear()
    register()


def _index():
    funcs: dict[tuple[str, str], tuple[set[str], list[int]]] = {}
    imports: dict[str, set[str]] = {}
    by_name: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)
    for p in APP.rglob("*.py"):
        rel = str(p.relative_to(APP.parent))
        if rel.startswith("app/api/"):
            continue
        tree = ast.parse(p.read_text())
        imports[rel] = {
            a.name.split(".")[-1]
            for n in ast.walk(tree)
            if isinstance(n, ast.Import | ast.ImportFrom)
            for a in n.names
        } | {
            n.module.split(".")[-1]
            for n in ast.walk(tree)
            if isinstance(n, ast.ImportFrom) and n.module
        }
        for n in ast.walk(tree):
            if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef):
                calls: set[str] = set()
                txn: list[int] = []
                for c in ast.walk(n):
                    if not isinstance(c, ast.Call):
                        continue
                    f = c.func
                    if isinstance(f, ast.Attribute):
                        calls.add(f.attr)
                        if (
                            f.attr in TXN_CALLS
                            and isinstance(f.value, ast.Name)
                            and f.value.id in SESSION_NAMES
                        ):
                            txn.append(c.lineno)
                    elif isinstance(f, ast.Name):
                        calls.add(f.id)
                funcs[(rel, n.name)] = (calls, txn)
                by_name[n.name].append((rel, n.name))
    return funcs, by_name, imports


def _imported(caller: str, callee: str, imports) -> bool:
    mine = imports.get(caller, set())
    path = pathlib.Path(callee)
    if path.stem not in mine:
        return False
    # `service.py` exists in many packages: also require its package to be imported.
    return path.stem != "service" or path.parent.name in mine


def _reachable_txn(
    handler_file: str, handler: str, funcs, by_name, imports
) -> list[tuple[str, str]]:
    """Functions that touch the session transaction, reachable from the handler. Calls are
    followed only when the callee name is unique in the codebase, so shared method names
    (delete, flush, snapshot) cannot produce false paths."""
    seen: set[tuple[str, str]] = set()
    stack = [(handler_file, handler)]
    hits = []
    while stack:
        k = stack.pop()
        if k in seen or k not in funcs:
            continue
        seen.add(k)
        calls, txn = funcs[k]
        if txn:
            hits.append(k)
        for c in calls:
            cands = [
                x
                for x in by_name.get(c, [])
                if x[0].startswith(("app/services", "app/platform", "app/worker/handlers"))
            ]
            if len(cands) > 1:
                # Shared name: follow only the definitions in a module the caller imports
                # (or its own file), so `sync_connection` resolves to the right package.
                cands = [x for x in cands if x[0] == k[0] or _imported(k[0], x[0], imports)]
                cands = [x for x in cands if x[1] == c]
            stack.extend(cands)
    return hits


def _handlers_by_file() -> list[tuple[str, str, str, bool]]:
    out = []
    for p in sorted((APP / "worker" / "handlers").glob("*.py")):
        src = p.read_text()
        for m in re.finditer(r"register_handler\(\s*([^,]+?),\s*(\w+)([^)]*)\)", src):
            out.append(
                (
                    str(p.relative_to(APP.parent)),
                    m.group(2),
                    m.group(1),
                    "manages_transactions=True" in m.group(3),
                )
            )
    return out


def test_self_managed_set_is_pinned():
    _register_all()
    assert runner.SELF_MANAGED == EXPECTED_SELF_MANAGED


def test_wrapped_handlers_never_touch_the_session_transaction():
    funcs, by_name, imports = _index()
    bad = {}
    for file, handler, job, managed in _handlers_by_file():
        if managed:
            continue
        hits = _reachable_txn(file, handler, funcs, by_name, imports)
        if hits:
            bad[f"{job} ({handler})"] = hits
    assert not bad, (
        "these handlers commit/rollback inside the runner's SAVEPOINT; register them with "
        f"manages_transactions=True or drop the commit: {bad}"
    )


def test_static_guard_sees_the_known_self_managed_jobs():
    """Sensitivity check: the same walk must flag the jobs that are registered self-managed."""
    funcs, by_name, imports = _index()
    flagged = {
        handler
        for file, handler, _job, managed in _handlers_by_file()
        if managed and _reachable_txn(file, handler, funcs, by_name, imports)
    }
    assert {"handle_marketplace_timers", "handle_send_tick", "handle_bounce_poll"} <= flagged


# The scheduled jobs that scan the whole database take no payload (the per-workspace ones need a
# startup_id and are covered by the static guard above); the runner executes them in a SAVEPOINT. An empty database makes them no-ops, so the closed-transaction failure can
# only come from the handler touching the transaction itself.
SWEEPS = [
    "scheduled.readiness.qa_retention",
    "scheduled.analytics.purge",
    "scheduled.documents.trash_purge",
    "scheduled.finance.import_housekeeping",
    "marketplace.timers",
]


@pytest.mark.parametrize("job_type", SWEEPS)
def test_sweep_runs_through_the_runner_without_closing_the_savepoint(db, job_type):
    _register_all()
    assert job_type in runner.JOB_HANDLERS
    job = Job(type=job_type, payload={})
    db.add(job)
    db.flush()
    runner.run_once(db)
    db.refresh(job)
    assert "closed transaction" not in (job.error or ""), job.error
    assert "no handler" not in (job.error or ""), job.error
    # A sweep over an empty database must simply succeed.
    assert job.status == JobStatus.succeeded, job.error
