from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

MOSCOW = ZoneInfo("Europe/Moscow")


def normalize_session_start(value: datetime) -> datetime:
    if value.tzinfo is None:
        local = value.replace(tzinfo=MOSCOW)
        if local.utcoffset() != local.replace(fold=1).utcoffset():
            raise HTTPException(422, "Укажите время с явным смещением часового пояса.")
        value = local
    return value.astimezone(timezone.utc)


def ensure_future_start(value: datetime) -> None:
    if value <= datetime.now(timezone.utc):
        raise HTTPException(422, "Укажите будущую дату начала сеанса.")


def ensure_session_capacity(seats: int, maximum: int, occupied: int = 0) -> None:
    if seats > maximum:
        raise HTTPException(422, f"Максимум мест для этой экскурсии: {maximum}.")
    if seats < occupied:
        raise HTTPException(409, f"Уже забронировано мест: {occupied}.")


async def commit_session(db: AsyncSession) -> None:
    try:
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        if getattr(error.orig, "sqlstate", None) == "23505":
            raise HTTPException(409, "У этой экскурсии уже есть сеанс на указанное время.") from error
        raise
