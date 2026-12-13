from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timezone

from app.api.deps import get_current_admin
from app.db.session import get_db
from app.models.review import Review
from app.models.user import User
from app.schemas.admin import AdminReviewRead, HideReviewRequest
from app.schemas.pagination import Page
from app.services.review_ratings import save_review

router = APIRouter(prefix="/admin/reviews", tags=["Admin: Reviews"])

@router.get("", response_model=Page[AdminReviewRead])
async def list_reviews(
    excursion_id: int | None = Query(None, ge=1, le=9007199254740991),
    rating: int | None = Query(None, ge=1, le=5),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    conditions = []
    if excursion_id is not None:
        conditions.append(Review.excursion_id == excursion_id)
    if rating is not None:
        conditions.append(Review.rating == rating)

    total = await db.scalar(select(func.count()).select_from(Review).where(*conditions)) or 0
    rows = (await db.execute(
        select(Review)
        .where(*conditions)
        .order_by(Review.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )).scalars().all()

    return Page[AdminReviewRead](
        items=rows, total=total, page=page, page_size=page_size,
        pages=(total + page_size - 1) // page_size if total else 0
    )

@router.patch("/{review_id}/hide", response_model=AdminReviewRead)
async def hide_review(
    review_id: int, 
    data: HideReviewRequest,
    _admin: User = Depends(get_current_admin), 
    db: AsyncSession = Depends(get_db)
):
    review = await db.get(Review, review_id, with_for_update=True)
    if not review:
        raise HTTPException(404, "Отзыв не найден")
    
    review.is_hidden = True
    review.hidden_reason = data.reason
    review.hidden_at = datetime.now(timezone.utc)
    return await save_review(db, review)

@router.patch("/{review_id}/restore", response_model=AdminReviewRead)
async def restore_review(
    review_id: int,
    _admin: User = Depends(get_current_admin), 
    db: AsyncSession = Depends(get_db)
):
    review = await db.get(Review, review_id, with_for_update=True)
    if not review:
        raise HTTPException(404, "Отзыв не найден")
    
    review.is_hidden = False
    review.hidden_reason = None
    review.hidden_at = None
    return await save_review(db, review)
