from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


from app.db.session import get_db
from app.api.v1.shared import public_place_filter, published_place_excursions
from app.models.place import Place
from app.schemas.place import PlaceExcursion, PlacePreview, PlaceRead


router = APIRouter(prefix="/places", tags=["Places"])

@router.get("", response_model=list[PlacePreview])
async def search_places(
    q: str = Query(min_length=1, max_length=200),
    db: AsyncSession = Depends(get_db),
):
    term = " ".join(q.split())
    if not term:
        return []
    return (await db.scalars(
        select(Place).where(
            Place.title.icontains(term, autoescape=True),
            Place.latitude.is_not(None),
            Place.longitude.is_not(None),
            public_place_filter(),
        ).order_by(Place.title, Place.id).limit(20)
    )).all()


@router.get("/{slug}", response_model=PlaceRead)
async def get_place(slug: str, db: AsyncSession = Depends(get_db)) -> PlaceRead:
    place = await db.scalar(
        select(Place)
        .where(
            Place.slug == slug, Place.latitude.is_not(None), Place.longitude.is_not(None),
            public_place_filter(),
        )
    )
    if place is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Место не найдено")


    related = published_place_excursions()
    excursion = (await db.execute(
        related.select_from(Place)
        .where(Place.id == place.id)
        .order_by((Place.excursion_id == related.selected_columns.id).desc().nulls_last(),
                  related.selected_columns.id)
        .limit(1)
    )).mappings().first()


    return PlaceRead(
        id=place.id,
        slug=place.slug,
        title=place.title,
        description=place.description,
        address=place.address,
        latitude=place.latitude,
        longitude=place.longitude,
        photo_url=place.photo_url,
        excursion_id=place.excursion_id,
        excursion=PlaceExcursion.model_validate(excursion) if excursion else None,
    )
