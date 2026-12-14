from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.excursion import Excursion
from app.models.guide import Guide
from app.models.review import Review


async def delete_guide_record(db: AsyncSession, guide: Guide) -> None:
    if await db.scalar(select(select(Excursion.id).where(Excursion.guide_id == guide.id).exists())):
        raise HTTPException(409, "Сначала назначьте другого гида на все экскурсии этого гида.")
    if await db.scalar(select(select(Review.id).where(Review.guide_id == guide.id).exists())):
        raise HTTPException(409, "У гида есть отзывы, связанные с его профилем.")
    try:
        await db.delete(guide)
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        if getattr(error.orig, "sqlstate", None) in {"23001", "23503"}:
            raise HTTPException(409, "У гида есть связанные записи. Удаление невозможно.") from error
        raise
