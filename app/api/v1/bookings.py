from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.booking import Booking
from app.models.excursion import Excursion, ExcursionSession
from app.models.user import User
from app.schemas.booking import BookingCreate, BookingRead
from app.schemas.pagination import Page

router = APIRouter(prefix="/bookings", tags=["Bookings"])

_NOT_FOUND = HTTPException(status.HTTP_404_NOT_FOUND, "Бронирование не найдено")


async def _get_own_booking(
    booking_id: int, user: User, db: AsyncSession
) -> Booking:
    booking = await db.scalar(
        select(Booking).where(
            Booking.id == booking_id,
            Booking.user_id == user.id,
        )
    )
    if booking is None:
        raise _NOT_FOUND
    return booking


@router.post("", response_model=BookingRead, status_code=status.HTTP_201_CREATED)
async def create_booking(
    data: BookingCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    now = datetime.now(timezone.utc)

    # Блокируем сессию — сериализует параллельные брони одной сессии
    session = await db.scalar(
        select(ExcursionSession)
        .where(ExcursionSession.id == data.session_id)
        .with_for_update()
    )
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Сессия не найдена")
    if session.status != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "Сессия недоступна для бронирования")
    if session.starts_at <= now:
        raise HTTPException(status.HTTP_409_CONFLICT, "Сессия уже началась")

    excursion = await db.scalar(
        select(Excursion).where(Excursion.id == session.excursion_id)
    )
    if excursion is None or excursion.status != "published":
        raise HTTPException(status.HTTP_409_CONFLICT, "Экскурсия недоступна")

    occupied = await db.scalar(
        select(func.coalesce(func.sum(Booking.seats), 0)).where(
            Booking.session_id == session.id,
            Booking.status.in_(("pending", "confirmed")),
        )
    )
    seats_left = session.seats_total - int(occupied)
    if data.seats > seats_left:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Недостаточно мест. Доступно: {seats_left}",
        )

    booking = Booking(
        user_id=current_user.id,
        session_id=session.id,
        seats=data.seats,
        total_price=excursion.price * data.seats,
        comment=data.comment,
    )
    db.add(booking)

    if data.seats == seats_left:
        session.status = "closed"

    await db.commit()
    await db.refresh(booking)
    return booking


@router.get("", response_model=Page[BookingRead])
async def list_my_bookings(
    status_filter: Literal["all", "active", "past", "cancelled"] = Query("all"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """История бронирований. active — предстоящие; past — прошедшие (можно оставить отзыв)."""
    now = datetime.now(timezone.utc)
    conditions = [Booking.user_id == current_user.id]

    # Для фильтра «past» нужно сравнение «конец сессии < now». Оно требует
    # duration_minutes экскурсии, поэтому подзапрос.
    if status_filter == "active":
        conditions.append(Booking.status.in_(("pending", "confirmed")))
        conditions.append(Booking.session.has(ExcursionSession.starts_at > now))
    elif status_filter == "past":
        conditions.append(Booking.status.in_(("confirmed", "completed")))
        conditions.append(Booking.session.has(
            ExcursionSession.starts_at
            + func.cast(
                func.concat(
                    Excursion.duration_minutes, " minutes"
                ), __import__("sqlalchemy").Interval,
            ) <= now
        ))
    elif status_filter == "cancelled":
        conditions.append(Booking.status == "cancelled")

    total = await db.scalar(
        select(func.count()).select_from(Booking).where(*conditions)
    ) or 0

    rows = (await db.execute(
        select(Booking)
        .where(*conditions)
        .order_by(Booking.created_at.desc(), Booking.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )).scalars().all()

    return Page[BookingRead](
        items=rows,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total else 0,
    )


@router.get("/{booking_id}", response_model=BookingRead)
async def get_my_booking(
    booking_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await _get_own_booking(booking_id, current_user, db)


@router.post("/{booking_id}/pay", response_model=BookingRead)
async def pay_booking(
    booking_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Заглушка оплаты: pending/unpaid → confirmed/paid."""
    booking = await _get_own_booking(booking_id, current_user, db)

    if booking.status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "Оплатить можно только бронирование в статусе pending")
    if booking.payment_status == "paid":
        raise HTTPException(status.HTTP_409_CONFLICT, "Уже оплачено")

    booking.status = "confirmed"
    booking.payment_status = "paid"
    await db.commit()
    await db.refresh(booking)
    return booking


@router.post("/{booking_id}/cancel", response_model=BookingRead)
async def cancel_booking(
    booking_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    booking = await _get_own_booking(booking_id, current_user, db)

    if booking.status in ("cancelled", "completed"):
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"Нельзя отменить бронирование в статусе {booking.status}")

    # Блокируем сессию — нужно для возможного «открытия» обратно
    session = await db.scalar(
        select(ExcursionSession)
        .where(ExcursionSession.id == booking.session_id)
        .with_for_update()
    )

    booking.status = "cancelled"
    booking.cancelled_at = datetime.now(timezone.utc)
    if booking.payment_status == "paid":
        booking.payment_status = "refunded"

    # Если сессия была закрыта (мест не было), после отмены открываем
    if session is not None and session.status == "closed":
        session.status = "open"

    await db.commit()
    await db.refresh(booking)
    return booking