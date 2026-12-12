from datetime import datetime, timedelta, timezone, date, time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import Organization
from app.models.guide import Guide
from app.api.v1.shared import visible_excursion_filters

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.booking import Booking
from app.models.excursion import Excursion, ExcursionSession
from app.models.user import User
from app.schemas.booking import BookingCreate, BookingRead, DemoOrderCreate, DemoOrderRead
from app.schemas.pagination import Page

from sqlalchemy import literal, Interval

router = APIRouter(prefix="/bookings", tags=["Bookings"])

_NOT_FOUND = HTTPException(status.HTTP_404_NOT_FOUND, "Бронирование не найдено")

_ONE_MINUTE = literal(timedelta(minutes=1), type_=Interval)

def _dt_utc(d: date, *, end_of_day: bool = False) -> datetime:
    if end_of_day:
        return datetime.combine(d + timedelta(days=1), time.min, tzinfo=timezone.utc)
    return datetime.combine(d, time.min, tzinfo=timezone.utc)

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


async def _reserve_seats(db: AsyncSession, session_id: int, seats: int) -> Excursion:
    session = await db.scalar(
        select(ExcursionSession)
        .where(ExcursionSession.id == session_id)
        .with_for_update(key_share=True)
    )
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Сессия не найдена")
    if session.status != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "Сессия недоступна для бронирования")
    if session.starts_at <= datetime.now(timezone.utc):
        raise HTTPException(status.HTTP_409_CONFLICT, "Сессия уже началась")

    excursion = await db.scalar(
        select(Excursion)
        .join(Organization, Excursion.organization_id == Organization.id)
        .join(Guide, Excursion.guide_id == Guide.id)
        .where(
            Excursion.id == session.excursion_id,
            *visible_excursion_filters(),
        )
    )
    if excursion is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Экскурсия недоступна для бронирования")

    occupied = await db.scalar(
        select(func.coalesce(func.sum(Booking.seats), 0)).where(
            Booking.session_id == session.id,
            Booking.status.in_(("pending", "confirmed")),
        )
    )
    seats_left = session.seats_total - int(occupied)
    if seats > seats_left:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Недостаточно мест на экскурсию «{excursion.title}». Доступно: {seats_left}",
        )

    if seats == seats_left:
        session.status = "closed"
    return excursion


@router.post("", response_model=BookingRead, status_code=status.HTTP_201_CREATED)
async def create_booking(
    data: BookingCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    excursion = await _reserve_seats(db, data.session_id, data.seats)
    booking = Booking(
        user_id=current_user.id,
        session_id=data.session_id,
        seats=data.seats,
        total_price=excursion.price * data.seats,
        comment=data.comment,
    )
    db.add(booking)
    await db.commit()
    await db.refresh(booking)
    return booking


@router.post("/demo-checkout", response_model=DemoOrderRead, status_code=status.HTTP_201_CREATED)
async def create_demo_order(
    data: DemoOrderCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DemoOrderRead:
    # Concurrent requests for the same checkout must read the same receipts.
    lock_key = f"demo-checkout:{current_user.id}:{data.checkout_id}"
    await db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(lock_key, 0))))
    bookings = list((await db.scalars(
        select(Booking)
        .where(Booking.user_id == current_user.id, Booking.checkout_id == data.checkout_id)
        .order_by(Booking.session_id)
    )).all())
    items = sorted(data.items, key=lambda item: item.session_id)

    if bookings:
        expected = [(item.session_id, item.seats, data.order_type) for item in items]
        if [(booking.session_id, booking.seats, booking.order_type) for booking in bookings] != expected:
            raise HTTPException(status.HTTP_409_CONFLICT, "Этот заказ уже оформлен с другими данными.")
    else:
        for item in items:
            excursion = await _reserve_seats(db, item.session_id, item.seats)
            bookings.append(Booking(
                user_id=current_user.id,
                session_id=item.session_id,
                seats=item.seats,
                total_price=excursion.price * item.seats,
                order_type=data.order_type,
                checkout_id=data.checkout_id,
                status="confirmed",
                payment_status="paid",
            ))
        db.add_all(bookings)
        await db.flush()

    receipt = DemoOrderRead(
        booking_ids=[booking.id for booking in bookings],
        total_price=sum(booking.total_price for booking in bookings),
    )
    await db.commit()
    return receipt


@router.get("", response_model=Page[BookingRead])
async def list_my_bookings(
    status_filter: Literal["all", "active", "past", "cancelled"] = Query("all"),
    session_date_from: date | None = Query(
        default=None,
        description="Дата начала сессии — от (включительно)",
    ),
    session_date_to: date | None = Query(
        default=None,
        description="Дата начала сессии — до (включительно)",
    ),
    excursion_id: int | None = Query(
        default=None,
        description="Только брони на эту экскурсию",
    ),
    reviewable: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """История бронирований с фильтрами."""
    if session_date_from and session_date_to and session_date_from > session_date_to:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "session_date_from > session_date_to")

    now = datetime.now(timezone.utc)
    conditions = [Booking.user_id == current_user.id]

    if status_filter == "active":
        conditions.append(Booking.status.in_(("pending", "confirmed")))
        conditions.append(Booking.session.has(ExcursionSession.starts_at > now))
    elif status_filter == "past":
        conditions.append(Booking.status.in_(("confirmed", "completed")))
    elif status_filter == "cancelled":
        conditions.append(Booking.status == "cancelled")

    if status_filter == "past" or reviewable:
        conditions.append(Booking.session.has(ExcursionSession.excursion.has(
            ExcursionSession.starts_at + Excursion.duration_minutes * _ONE_MINUTE <= now
        )))
    if reviewable:
        conditions.extend((
            Booking.status.in_(("confirmed", "completed")),
            Booking.session.has(ExcursionSession.status != "cancelled"),
            ~Booking.review.has(),
        ))

    if excursion_id is not None:
        conditions.append(Booking.session.has(
            ExcursionSession.excursion_id == excursion_id
        ))

    if session_date_from is not None:
        conditions.append(Booking.session.has(
            ExcursionSession.starts_at >= _dt_utc(session_date_from)
        ))
    if session_date_to is not None:
        conditions.append(Booking.session.has(
            ExcursionSession.starts_at < _dt_utc(session_date_to, end_of_day=True)
        ))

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

    session = await db.scalar(
        select(ExcursionSession)
        .where(ExcursionSession.id == booking.session_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    booking.status = "cancelled"
    booking.cancelled_at = datetime.now(timezone.utc)
    if booking.payment_status == "paid":
        booking.payment_status = "refunded"

    # Если сессия была закрыта (мест не было), после отмены открываем
    if session is not None and session.status == "closed" and session.starts_at > booking.cancelled_at:
        session.status = "open"

    await db.commit()
    await db.refresh(booking)
    return booking
