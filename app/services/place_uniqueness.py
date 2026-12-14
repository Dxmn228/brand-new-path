from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession


async def commit_with_unique_places(db: AsyncSession, *, duplicate_message: str | None = None) -> None:
    try:
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        constraint = getattr(error.orig.__cause__, "constraint_name", None)
        if constraint == "uq_places_normalized_title_address":
            raise HTTPException(
                409, duplicate_message or "Место с таким названием и адресом уже существует. Проверьте список мест."
            ) from error
        if constraint == "places_slug_key":
            raise HTTPException(409, "Такой адрес страницы места уже используется.") from error
        raise
