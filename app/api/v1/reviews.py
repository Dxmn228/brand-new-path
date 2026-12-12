from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.booking import Booking
from app.models.excursion import Excursion, ExcursionSession
from app.models.guide import Guide
from app.models.review import Review
from app.models.user import User
from app.schemas.pagination import Page
from app.schemas.review import ReviewCreate, ReviewRead, ReviewUpdate

router = APIRouter(tags=["Reviews"])


async def _recalc_ratings(
    db: AsyncSession, excursion_id: int, guide_id: int
) -> None:
    for model, target_id in ((Excursion, excursion_id), (Guide, guide_id)):
        col = "excursion_id" if model is Excursion else "guide_id"
        avg = await db.scalar(
            select(func.avg(Review.rating)).where(
                getattr(Review, col) == target_id,
                Review.is_hidden.is_(False)
            )
        )
        cnt = await db.scalar(
            select(func.count()).select_from(Review).where(
                getattr(Review, col) == target_id,
                Review.is_hidden.is_(False)
            )
        ) or 0
        
        obj = await db.get(model, target_id)
        if obj is None:
            continue
        obj.rating_avg = (
            Decimal(str(round(float(avg), 2))) if avg is not None else Decimal("0")
        )
        obj.reviews_count = cnt


async def _get_own_review(review_id: int, user: User, db: AsyncSession) -> Review:
    review = await db.scalar(
        select(Review).where(Review.id == review_id, Review.user_id == user.id)
    )
    if review is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Отзыв не найден")
    return review


@router.post("/reviews", response_model=ReviewRead, status_code=status.HTTP_201_CREATED)
async def create_review(
    data: ReviewCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # 1. Бронь принадлежит пользователю
    booking = await db.scalar(
        select(Booking).where(
            Booking.id == data.booking_id,
            Booking.user_id == current_user.id,
        ).with_for_update(of=Booking)
    )
    if booking is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Бронирование не найдено")

    if booking.status not in ("confirmed", "completed"):
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "Отзыв можно оставить только по оплаченной брони")

    # 2. Одна бронь — один отзыв
    if await db.scalar(select(Review.id).where(Review.booking_id == booking.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Отзыв по этой брони уже оставлен")

    # 3. Сессия прошла
    session = await db.scalar(
        select(ExcursionSession).where(ExcursionSession.id == booking.session_id)
    )
    if session is None or session.status == "cancelled":
        raise HTTPException(status.HTTP_409_CONFLICT, "Сессия отменена")
    excursion = await db.scalar(
        select(Excursion).where(Excursion.id == session.excursion_id)
    )
    if excursion is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Экскурсия не найдена")
    ended_at = session.starts_at + timedelta(minutes=excursion.duration_minutes)
    if ended_at > datetime.now(timezone.utc):
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "Экскурсия ещё не завершилась")

    review = Review(
        booking_id=booking.id,
        user_id=current_user.id,
        excursion_id=excursion.id,
        guide_id=excursion.guide_id,
        rating=data.rating,
        comment=data.comment,
    )
    db.add(review)
    await db.flush()
    await _recalc_ratings(db, excursion.id, excursion.guide_id)
    await db.commit()
    await db.refresh(review)
    return review


@router.patch("/reviews/{review_id}", response_model=ReviewRead)
async def update_review(
    review_id: int,
    data: ReviewUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    review = await _get_own_review(review_id, current_user, db)
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(review, k, v)
    await db.flush()
    await _recalc_ratings(db, review.excursion_id, review.guide_id)
    await db.commit()
    await db.refresh(review)
    return review


@router.delete("/reviews/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_review(
    review_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    review = await _get_own_review(review_id, current_user, db)
    excursion_id, guide_id = review.excursion_id, review.guide_id
    await db.delete(review)
    await db.flush()
    await _recalc_ratings(db, excursion_id, guide_id)
    await db.commit()


@router.get("/excursions/{excursion_id}/reviews", response_model=Page[ReviewRead])
async def list_excursion_reviews(
    excursion_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    exists = await db.scalar(select(Excursion.id).where(Excursion.id == excursion_id))
    if exists is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Экскурсия не найдена")

    total = await db.scalar(
        select(func.count()).select_from(Review).where(
            Review.excursion_id == excursion_id,
            Review.is_hidden.is_(False)  # <--- ДОБАВЛЕНО
        )
    ) or 0

    rows = (await db.execute(
        select(Review)
        .where(
            Review.excursion_id == excursion_id,
            Review.is_hidden.is_(False),
        )
        .order_by(Review.created_at.desc(), Review.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )).scalars().all()

    return Page[ReviewRead](
        items=rows,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total else 0,
    )
