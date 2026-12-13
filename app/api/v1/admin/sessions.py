from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin
from app.db.session import get_db
from app.models.booking import Booking
from app.models.excursion import Excursion, ExcursionSession
from app.schemas.excursion import SessionInput, SessionPublic
from app.services.session_scheduling import (
    commit_session, ensure_future_start, ensure_session_capacity, normalize_session_start,
)

router = APIRouter(
    prefix="/admin/sessions",
    tags=["Admin: Sessions"],
    dependencies=[Depends(get_current_admin)],
)


class SessionCreate(SessionInput):
    excursion_id: int = Field(gt=0)


class SessionUpdate(BaseModel):
    starts_at: datetime | None = None
    seats_total: int | None = Field(default=None, gt=0, le=32767)

    @model_validator(mode="after")
    def reject_nulls(self) -> "SessionUpdate":
        if any(getattr(self, name) is None for name in self.model_fields_set):
            raise ValueError("Дата и количество мест не могут быть пустыми.")
        return self


class AdminSessionRead(SessionPublic):
    excursion_id: int
    ends_at: datetime


def _session_read(session: ExcursionSession, occupied: int, duration_minutes: int) -> AdminSessionRead:
    ends_at = session.starts_at + timedelta(minutes=duration_minutes)
    status = session.status
    if status == "open" and session.starts_at <= datetime.now(timezone.utc):
        status = "closed"
    return AdminSessionRead(
        id=session.id,
        excursion_id=session.excursion_id,
        starts_at=session.starts_at,
        ends_at=ends_at,
        seats_total=session.seats_total,
        seats_left=max(0, session.seats_total - occupied),
        status=status,
    )


def _occupied_seats():
    return func.coalesce(func.sum(Booking.seats).filter(
        Booking.status.in_(("pending", "confirmed"))
    ), 0)


@router.get("", response_model=list[AdminSessionRead])
async def list_sessions(
    excursion_id: int = Query(gt=0),
    include_past: bool = True,
    db: AsyncSession = Depends(get_db),
):
    query = (
        select(ExcursionSession, _occupied_seats(), Excursion.duration_minutes)
        .join(Excursion, Excursion.id == ExcursionSession.excursion_id)
        .outerjoin(Booking, Booking.session_id == ExcursionSession.id)
        .where(ExcursionSession.excursion_id == excursion_id)
        .group_by(ExcursionSession.id, Excursion.duration_minutes)
        .order_by(ExcursionSession.starts_at.desc())
    )
    if not include_past:
        query = query.where(ExcursionSession.starts_at > func.now())
    rows = (await db.execute(query)).all()
    return [_session_read(session, occupied, duration) for session, occupied, duration in rows]


@router.post("", response_model=AdminSessionRead, status_code=status.HTTP_201_CREATED)
async def create_session(data: SessionCreate, db: AsyncSession = Depends(get_db)):
    excursion = (await db.execute(
        select(Excursion.max_participants, Excursion.duration_minutes).where(Excursion.id == data.excursion_id)
    )).one_or_none()
    if excursion is None:
        raise HTTPException(404, "Экскурсия не найдена.")
    maximum, duration = excursion
    starts_at = normalize_session_start(data.starts_at)
    ensure_future_start(starts_at)
    ensure_session_capacity(data.seats_total, maximum)
    session = ExcursionSession(
        excursion_id=data.excursion_id, starts_at=starts_at, seats_total=data.seats_total, status="open",
    )
    db.add(session)
    await commit_session(db)
    return _session_read(session, 0, duration)


@router.patch("/{session_id}", response_model=AdminSessionRead)
async def update_session(session_id: int, data: SessionUpdate, db: AsyncSession = Depends(get_db)):
    row = (await db.execute(
        select(ExcursionSession, Excursion.max_participants, Excursion.duration_minutes)
        .join(Excursion, Excursion.id == ExcursionSession.excursion_id)
        .where(ExcursionSession.id == session_id)
        .with_for_update(of=ExcursionSession, key_share=True)
    )).one_or_none()
    if row is None:
        raise HTTPException(404, "Сеанс не найден.")
    session, maximum, duration = row
    if session.starts_at <= datetime.now(timezone.utc):
        raise HTTPException(409, "Сеанс уже начался. Редактирование недоступно.")
    occupied = await db.scalar(select(_occupied_seats()).where(Booking.session_id == session.id))
    if data.starts_at is not None:
        starts_at = normalize_session_start(data.starts_at)
        if starts_at != session.starts_at:
            ensure_future_start(starts_at)
            session.starts_at = starts_at
    if data.seats_total is not None and data.seats_total != session.seats_total:
        ensure_session_capacity(data.seats_total, maximum, occupied)
        if session.status == "open" and data.seats_total == occupied:
            session.status = "closed"
        elif (
            session.status == "closed" and session.seats_total == occupied < data.seats_total
            and session.starts_at > datetime.now(timezone.utc)
        ):
            session.status = "open"
        session.seats_total = data.seats_total
    if session.status == "open" and session.starts_at <= datetime.now(timezone.utc):
        session.status = "closed"
    await commit_session(db)
    return _session_read(session, occupied, duration)
