from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.excursion import Excursion


async def delete_excursion_record(db: AsyncSession, excursion: Excursion) -> None:
    try:
        await db.delete(excursion)
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        if getattr(error.orig, "sqlstate", None) in {"23001", "23503"}:
            raise HTTPException(
                409,
                "У экскурсии есть связанные записи, например бронирования. "
                "Чтобы убрать её из каталога, снимите её с публикации.",
            ) from error
        raise
