"""Worker handler for the Marketplace timers (booking holds, 48-hour acceptance, refund retries).

`timers.tick` commits as it goes (each hold, booking and refund is its own transaction, and emails
go out only after the commit that made them true), so it is registered `manages_transactions=True`
and runs outside the runner's SAVEPOINT. Inside it, the first commit closed the SAVEPOINT and the
next statement raised "Can't operate on closed transaction", so every run failed and retried.

With Marketplace off there is nothing to find and the job is a quiet no-op. It is deliberately not
gated on MARKETPLACE_PAYMENTS_ENABLED: refunds, expiries and fulfilment owed on bookings taken while
payments were on must still run after the switch is turned off."""

import logging
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.db.models.job import Job
from app.services.marketplace import timers
from app.worker.runner import register_handler

SCHED_MARKETPLACE_TIMERS = "marketplace.timers"


def handle_marketplace_timers(db: Session, job: Job) -> None:  # noqa: ARG001
    result = timers.tick(db, datetime.now(UTC))
    logger = logging.getLogger(__name__)
    # Once a minute, every minute: only say so when the pass actually did something.
    level = logging.INFO if any(result.values()) else logging.DEBUG
    logger.log(level, "marketplace timers: %s", result)


register_handler(SCHED_MARKETPLACE_TIMERS, handle_marketplace_timers, manages_transactions=True)
