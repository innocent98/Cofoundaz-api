from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models.job import Job
from app.services.legal import contract_review
from app.worker.runner import register_handler


def handle_contract_review(db: Session, job: Job) -> None:
    """Review one contract's text. WRAPPED in the runner's SAVEPOINT: no commit, rollback or
    begin on `db` anywhere on this path (API #269/#271). See `contract_review.run_review`."""
    contract_review.run_review(
        db, job, last_attempt=(job.attempts or 0) >= settings.WORKER_MAX_ATTEMPTS
    )


register_handler(contract_review.JOB_TYPE, handle_contract_review)
