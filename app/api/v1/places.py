from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


from app.db.session import get_db
from app.models.excursion import Excursion
from app.models.place import Place
from app.schemas.place import PlaceExcursion, PlaceRead


router = APIRouter(prefix="/places", tags=["Places"])



@router.get("/{slug}", response_model=PlaceRead)
async def get_place(slug: str, db: AsyncSession = Depends(get_db)) -> PlaceRead:
    result = await db.execute(
        select(Place, Excursion.title)
        .outerjoin(Excursion, Excursion.id == Place.excursion_id)
        .where(Place.slug == slug)
    )
    row = result.one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Место не найдено")


    place, excursion_title = row
    excursion = None
    if place.excursion_id is not None and excursion_title is not None:
        excursion = PlaceExcursion(id=place.excursion_id, title=excursion_title)


    return PlaceRead(
        id=place.id,
        slug=place.slug,
        title=place.title,
        description=place.description,
        address=place.address,
        latitude=place.latitude,
        longitude=place.longitude,
        photo_url=place.photo_url,
        excursion=excursion,
    )