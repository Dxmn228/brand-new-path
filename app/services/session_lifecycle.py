import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from sqlalchemy import func, select, update
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import AsyncSessionLocal
from app.models.excursion import ExcursionSession
from app.services.review_ratings import repair_hidden_ratings

logger = logging.getLogger(__name__)
STATUS_CHECK_INTERVAL_SECONDS = 60


async def close_started_sessions() -> int:
    started = (
        select(ExcursionSession.id)
        .where(ExcursionSession.status == "open", ExcursionSession.starts_at <= func.now())
        .with_for_update(of=ExcursionSession, skip_locked=True)
    )
    statement = (
        update(ExcursionSession)
        .where(ExcursionSession.id.in_(started), ExcursionSession.status == "open")
        .values(status="closed")
        .returning(ExcursionSession.id)
    )
    async with AsyncSessionLocal.begin() as db:
        closed = await db.scalars(statement)
        return len(closed.all())


async def _next_status_check_delay() -> float:
    next_start = select(func.extract("epoch", func.min(ExcursionSession.starts_at) - func.now())).where(
        ExcursionSession.status == "open",
        ExcursionSession.starts_at > func.now(),
    )
    async with AsyncSessionLocal() as db:
        seconds = await db.scalar(next_start)
    if seconds is None:
        return STATUS_CHECK_INTERVAL_SECONDS
    return min(STATUS_CHECK_INTERVAL_SECONDS, max(0.01, float(seconds)))


async def _run_session_status_checks() -> None:
    while True:
        delay = STATUS_CHECK_INTERVAL_SECONDS
        try:
            closed = await close_started_sessions()
            if closed:
                logger.info("Closed sales for %s excursion sessions that have started", closed)
            delay = await _next_status_check_delay()
        except SQLAlchemyError:
            logger.exception("Could not close sales for excursion sessions that have started")
        await asyncio.sleep(delay)


async def _repair_review_ratings() -> None:
    try:
        async with AsyncSessionLocal.begin() as db:
            await repair_hidden_ratings(db)
    except (SQLAlchemyError, OSError):
        logger.exception("Could not repair ratings for previously hidden reviews")


@asynccontextmanager
async def session_lifespan(_app):
    repair = asyncio.create_task(_repair_review_ratings())
    task = asyncio.create_task(_run_session_status_checks())
    try:
        yield
    finally:
        task.cancel()
        repair.cancel()
        with suppress(asyncio.CancelledError):
            await repair
        with suppress(asyncio.CancelledError):
            await task
