import uuid
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models.llm_usage import LlmUsageDaily
from app.platform.llm import LLMMessage, get_llm_client


def today_utc() -> date:
    return datetime.now(UTC).date()


def _used_today(db: Session, startup_id: uuid.UUID) -> int:
    used = db.execute(
        select(LlmUsageDaily.tokens_used).where(
            LlmUsageDaily.startup_id == startup_id, LlmUsageDaily.usage_date == today_utc()
        )
    ).scalar_one_or_none()
    return used or 0


def over_budget(db: Session, startup_id: uuid.UUID) -> bool:
    budget = settings.LLM_DAILY_TOKEN_BUDGET
    if budget <= 0:
        return False  # unlimited
    return _used_today(db, startup_id) >= budget


def headroom(db: Session, startup_id: uuid.UUID) -> int | None:
    """Tokens left today; None when the budget is unlimited."""
    budget = settings.LLM_DAILY_TOKEN_BUDGET
    if budget <= 0:
        return None
    return max(0, budget - _used_today(db, startup_id))


def debit(db: Session, startup_id: uuid.UUID, tokens: int) -> None:
    if tokens <= 0:
        return
    stmt = (
        pg_insert(LlmUsageDaily)
        .values(startup_id=startup_id, usage_date=today_utc(), tokens_used=tokens)
        .on_conflict_do_update(
            index_elements=["startup_id", "usage_date"],
            set_={"tokens_used": LlmUsageDaily.tokens_used + tokens},
        )
    )
    db.execute(stmt)
    db.flush()


def exempt_from_credits(db: Session, startup_id: uuid.UUID, tokens: int) -> int:
    """Mark up to `tokens` of today's already-debited usage as free of plan credits (D-IDEA-7).

    Only the credit meter reads the exempt part; the daily budget keeps counting every token. The
    exempt total is clamped to the day's `tokens_used` in SQL, so billed credits can never go
    negative, whatever the caller passes. Returns how many tokens were actually exempted."""
    if tokens <= 0:
        return 0
    row = (
        db.query(LlmUsageDaily)
        .filter(LlmUsageDaily.startup_id == startup_id, LlmUsageDaily.usage_date == today_utc())
        .with_for_update()
        .first()
    )
    if row is None:  # nothing debited today (e.g. the day rolled over mid-call): nothing to exempt
        return 0
    before = row.credit_exempt_tokens or 0
    after = min(row.tokens_used or 0, before + tokens)
    row.credit_exempt_tokens = after
    db.flush()
    return max(0, after - before)


def _debit_independent(startup_id: uuid.UUID, tokens: int) -> None:
    from app.db.session import SessionLocal  # local: avoids an import cycle at module load

    if tokens <= 0:
        return
    with SessionLocal() as own:
        debit(own, startup_id, tokens)
        own.commit()


def metered_complete(
    db: Session,
    startup_id: uuid.UUID,
    messages: list[LLMMessage],
    *,
    max_tokens: int,
    usage: list[int] | None = None,
) -> str | None:
    """`usage`, when given, receives the tokens a successful call cost (for the coach allowance)."""
    if over_budget(db, startup_id):
        return None
    client = get_llm_client()
    if hasattr(client, "headroom"):
        client.headroom = headroom(db, startup_id)
    try:
        text = client.complete(messages, max_tokens=max_tokens)
    except Exception:
        # A failed call (e.g. an empty reasoning-budget completion, retried larger) still cost
        # tokens, and the job's savepoint rolls back this session's writes, so bill them on
        # their own session or retries would be free.
        _debit_independent(startup_id, getattr(client, "last_usage_tokens", 0))
        raise
    spent = getattr(client, "last_usage_tokens", 0)
    debit(db, startup_id, spent)
    if usage is not None:
        usage.append(spent)
    return text


def metered_complete_json(
    db: Session,
    startup_id: uuid.UUID,
    messages: list[LLMMessage],
    *,
    schema: dict,
    max_tokens: int,
    usage: list[int] | None = None,
    independent_debit: bool = False,
) -> dict | None:
    """`usage`, when given, receives the tokens this call cost (for callers that store it).

    `independent_debit=True` bills a successful call on its own session too, so the charge
    survives a later rollback of `db` (a wrapped worker job whose flush fails after the call).
    Only for callers that never write today's usage row on `db` themselves: the second session
    would wait on that row lock (see docs/sop/2026-12-15-worker-job-savepoint-audit.md)."""
    if over_budget(db, startup_id):
        return None
    client = get_llm_client()
    try:
        result = client.complete_json(messages, schema=schema, max_tokens=max_tokens)
    except Exception:
        # Same as `metered_complete`: a failed call can still have cost tokens, and the job's
        # savepoint rolls this session's writes back, so a retry would otherwise be free.
        _debit_independent(startup_id, getattr(client, "last_usage_tokens", 0))
        raise
    spent = getattr(client, "last_usage_tokens", 0)
    if independent_debit:
        _debit_independent(startup_id, spent)
    else:
        debit(db, startup_id, spent)
    if usage is not None:
        usage.append(spent)
    return result


def is_ai_enrichment_job(job_type: str) -> bool:
    return (
        job_type.startswith("ai.")
        or job_type.endswith(".ai_fill")
        or job_type == "business.plan.generate"
    )
