from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.api.v1.shared import visible_excursion_filters
from app.db.session import get_db
from app.models.booking import Booking
from app.models.excursion import Excursion, ExcursionSession
from app.models.guide import Guide
from app.models.organization import Organization
from app.models.review import Review
from app.models.user import User
from app.schemas.pagination import Page
from app.schemas.review import PublicReviewRead, ReviewCreate, ReviewRead, ReviewUpdate
from app.services.review_ratings import save_review

router = APIRouter(tags=["Reviews"])


@router.get("/reviews", response_model=Page[PublicReviewRead])
async def list_public_reviews(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    author = case((User.deleted_at.is_(None), User.full_name), else_="Пользователь")
    visible = (
        select(
            Review.id,
            Review.excursion_id,
            Excursion.title.label("excursion_title"),
            author.label("author_name"),
            Review.rating,
            Review.comment,
        )
        .join(Excursion, Excursion.id == Review.excursion_id)
        .join(Organization, Organization.id == Excursion.organization_id)
        .join(Guide, Guide.id == Excursion.guide_id)
        .join(User, User.id == Review.user_id)
        .where(Review.is_hidden.is_(False), *visible_excursion_filters())
    )
    total = await db.scalar(select(func.count()).select_from(visible.subquery())) or 0
    rows = (await db.execute(
        visible.order_by(Review.created_at.desc(), Review.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )).mappings().all()
    return Page[PublicReviewRead](
        items=rows, total=total, page=page, page_size=page_size,
        pages=(total + page_size - 1) // page_size,
    )


async def _get_own_review(review_id: int, user: User, db: AsyncSession) -> Review:
    review = await db.scalar(
        select(Review)
        .where(Review.id == review_id, Review.user_id == user.id)
        .with_for_update(of=Review)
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
    return await save_review(db, review)


@router.patch("/reviews/{review_id}", response_model=ReviewRead)
async def update_review(
    review_id: int,
    data: ReviewUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    review = await _get_own_review(review_id, current_user, db)
    if review.is_hidden:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Администратор скрыл отзыв. Редактирование недоступно.",
        )
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(review, k, v)
    return await save_review(db, review)


@router.get("/excursions/{excursion_id}/reviews", response_model=Page[ReviewRead])
async def list_excursion_reviews(
    excursion_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    exists = await db.scalar(
        select(Excursion.id)
        .join(Organization, Excursion.organization_id == Organization.id)
        .join(Guide, Excursion.guide_id == Guide.id)
        .where(Excursion.id == excursion_id, *visible_excursion_filters())
    )
    if exists is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Экскурсия не найдена")

    total = await db.scalar(
        select(func.count()).select_from(Review).where(
            Review.excursion_id == excursion_id,
            Review.is_hidden.is_(False)  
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
