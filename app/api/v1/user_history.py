from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.review import Review
from app.models.user import User
from app.schemas.pagination import Page
from app.schemas.review import UserReviewRead

router = APIRouter(prefix="/users/me", tags=["User History"])


@router.get("/reviews", response_model=Page[UserReviewRead])
async def list_my_reviews(
    excursion_id: int | None = Query(
        default=None,
        description="Только отзывы на эту экскурсию",
    ),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """История отзывов текущего пользователя."""
    conditions = [Review.user_id == current_user.id]
    if excursion_id is not None:
        conditions.append(Review.excursion_id == excursion_id)

    total = await db.scalar(
        select(func.count()).select_from(Review).where(*conditions)
    ) or 0

    rows = (await db.execute(
        select(Review)
        .where(*conditions)
        .order_by(Review.created_at.desc(), Review.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )).scalars().all()

    return Page[UserReviewRead](
        items=rows,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total else 0,
    )


@router.get("/reviews/{review_id}", response_model=UserReviewRead)
async def get_my_review(
    review_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Детали одного отзыва текущего пользователя."""
    review = await db.scalar(
        select(Review).where(
            Review.id == review_id,
            Review.user_id == current_user.id,
        )
    )
    if review is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Отзыв не найден")
    return review