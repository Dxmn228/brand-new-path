from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.excursion import Excursion
from app.models.guide import Guide
from app.models.review import Review


async def _recalculate(db, model, column, target_id):
    # Serialize recalculations before reading the other committed reviews.
    await db.scalar(
        select(model.id).where(model.id == target_id).with_for_update(key_share=True)
    )
    average, count = (await db.execute(
        select(func.coalesce(func.round(func.avg(Review.rating), 2), 0), func.count())
        .where(column == target_id, Review.is_hidden.is_(False))
    )).one()
    await db.execute(
        update(model).where(model.id == target_id)
        .values(rating_avg=average, reviews_count=count)
    )


async def repair_hidden_ratings(db: AsyncSession) -> None:
    """Correct stale totals left by earlier versions of moderation."""
    for model, column in ((Excursion, Review.excursion_id), (Guide, Review.guide_id)):
        visible = Review.is_hidden.is_(False)
        count = func.count().filter(visible)
        average = func.coalesce(func.round(func.avg(Review.rating).filter(visible), 2), 0)
        stale = (
            select(model.id).join(Review, column == model.id)
            .group_by(model.id)
            .having(func.bool_or(Review.is_hidden))
            .having((model.reviews_count != count) | (model.rating_avg != average))
            .order_by(model.id)
        )
        for target_id in await db.scalars(stale):
            await _recalculate(db, model, column, target_id)


async def save_review(db: AsyncSession, review: Review) -> Review:
    """Save moderation or author changes and both public ratings atomically."""
    await db.flush()
    await _recalculate(db, Excursion, Review.excursion_id, review.excursion_id)
    await _recalculate(db, Guide, Review.guide_id, review.guide_id)
    await db.commit()
    await db.refresh(review)
    return review
