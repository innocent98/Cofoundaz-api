import signal
import time
from collections.abc import Callable
from datetime import UTC, datetime
from types import FrameType

from app.core.config import settings
from app.core.logger import log
from app.db.session import SessionLocal
from app.worker.runner import run_once
from app.worker.scheduler import scheduler_tick


def register() -> None:
    """Import handler modules for their register_handler(...) side effects."""
    import app.worker.handlers.ai  # noqa: F401
    import app.worker.handlers.analytics  # noqa: F401
    import app.worker.handlers.calendar  # noqa: F401
    import app.worker.handlers.documents_ai  # noqa: F401
    import app.worker.handlers.documents_sign  # noqa: F401
    import app.worker.handlers.email  # noqa: F401
    import app.worker.handlers.finance_model  # noqa: F401
    import app.worker.handlers.finance_payments  # noqa: F401
    import app.worker.handlers.funding  # noqa: F401
    import app.worker.handlers.invoice_email  # noqa: F401
    import app.worker.handlers.learning  # noqa: F401
    import app.worker.handlers.legal  # noqa: F401
    import app.worker.handlers.marketing_ai  # noqa: F401
    import app.worker.handlers.marketplace  # noqa: F401
    import app.worker.handlers.plan  # noqa: F401
    import app.worker.handlers.readiness  # noqa: F401
    import app.worker.handlers.sales_ai  # noqa: F401
    import app.worker.handlers.sales_outreach  # noqa: F401
    import app.worker.handlers.scheduled  # noqa: F401
    import app.worker.handlers.validation  # noqa: F401
    from app.services.health_score.triggers import register as register_health_triggers
    from app.services.notifications.registry import register as register_notifications
    from app.services.readiness.triggers import register as register_readiness_triggers

    # Events published inside jobs (business.plan.generated, dashboard.briefing.ready, and
    # the scheduler's mission.ready / milestone.overdue / quarterly.due) only become
    # notifications if this process's bus has the subscribers too, not just the API's.
    register_notifications()
    register_health_triggers()  # job-published events refresh the Health Score too
    register_readiness_triggers()  # ... and the Investor Readiness score (deck reviews)


def main_loop(stop: Callable[[], bool]) -> None:
    last_tick = 0.0
    while not stop():
        db = SessionLocal()
        try:
            run_once(db)
            now_ts = time.monotonic()
            if now_ts - last_tick >= settings.SCHEDULER_INTERVAL:
                scheduler_tick(db, now=datetime.now(UTC))
                last_tick = now_ts
        except Exception as exc:  # noqa: BLE001 - the loop must survive a bad batch
            log.warning(f"[worker] loop iteration errored: {exc}")
            db.rollback()
        finally:
            db.close()
        time.sleep(settings.WORKER_POLL_INTERVAL)


def main() -> None:
    register()
    stopping = {"v": False}

    def _handle_sigterm(_signum: int, _frame: FrameType | None) -> None:
        log.info("[worker] SIGTERM received; finishing and exiting")
        stopping["v"] = True

    signal.signal(signal.SIGTERM, _handle_sigterm)
    signal.signal(signal.SIGINT, _handle_sigterm)
    log.info("[worker] starting main loop")
    main_loop(stop=lambda: stopping["v"])


if __name__ == "__main__":
    main()
