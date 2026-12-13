from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_admin
from app.db.session import get_db
from app.models.booking import Booking
from app.models.user import User
from app.schemas.admin import AdminBookingRead
from app.schemas.pagination import Page

router = APIRouter(prefix="/admin/bookings", tags=["Admin: Bookings"])

@router.get("", response_model=Page[AdminBookingRead])
async def list_bookings(
    status_filter: Literal["pending", "confirmed", "cancelled", "completed"] | None = Query(None),
    order_type: Literal["quick", "cart"] | None = Query(None, description="quick или cart"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Booking)
    if status_filter:
        stmt = stmt.where(Booking.status == status_filter)
    if order_type:
        stmt = stmt.where(Booking.order_type == order_type)

    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = (await db.execute(
        stmt.options(selectinload(Booking.user))
        .order_by(Booking.created_at.desc(), Booking.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )).scalars().all()

    return Page[AdminBookingRead](
        items=rows, total=total, page=page, page_size=page_size,
        pages=(total + page_size - 1) // page_size if total else 0
    )
