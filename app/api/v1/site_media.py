from collections import defaultdict


from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


from app.api.v1.shared import visible_excursion_filters
from app.db.session import get_db
from app.models.excursion import Excursion, ExcursionPhoto
from app.models.guide import Guide
from app.models.organization import Organization
from app.models.place import Place


router = APIRouter(tags=["Public site media"])
IMAGE_CONTENT_TYPES = {"image/jpeg", "image/svg+xml"}



class ExcursionImages(BaseModel):
    cover_url: str | None = None
    photos: list[str] = Field(default_factory=list)



class SiteMedia(BaseModel):
    excursions: dict[str, ExcursionImages]
    guides: dict[str, str]



def image_response(data: bytes | None, content_type: str | None) -> Response:
    if not data or content_type not in IMAGE_CONTENT_TYPES:
        raise HTTPException(status_code=404, detail="Изображение не найдено")
    return Response(
        content=data,
        media_type=content_type,
        headers={
            "Cache-Control": "no-cache",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox; default-src 'none'; img-src data:; style-src 'unsafe-inline'",
        },
    )



async def excursion_images(db: AsyncSession, titles: list[str]) -> dict[str, ExcursionImages]:
    if not titles:
        return {}


    rows = await db.execute(
        select(Excursion.title, Excursion.id, ExcursionPhoto.url, ExcursionPhoto.is_cover)
        .select_from(Excursion)
        .join(Organization, Organization.id == Excursion.organization_id)
        .join(Guide, Guide.id == Excursion.guide_id)
        .outerjoin(ExcursionPhoto, ExcursionPhoto.excursion_id == Excursion.id)
        .where(Excursion.title.in_(titles), *visible_excursion_filters())
        .order_by(Excursion.id, ExcursionPhoto.position, ExcursionPhoto.id)
    )
    by_title: dict[str, dict[int, ExcursionImages]] = defaultdict(dict)
    for title, excursion_id, url, is_cover in rows:
        matches = by_title[title]
        if excursion_id not in matches:
            matches[excursion_id] = ExcursionImages()
        if url:
            images = matches[excursion_id]
            images.photos.append(url)
            if is_cover:
                images.cover_url = url


    return {
        title: next(iter(matches.values()))
        for title, matches in by_title.items()
        if len(matches) == 1
    }



async def guide_images(db: AsyncSession, names: list[str]) -> dict[str, str]:
    if not names:
        return {}


    rows = await db.execute(
         select(Guide.full_name, Guide.photo_url)
         .join(Organization, Organization.id == Guide.organization_id)
        .where(
            Guide.full_name.in_(names),
            Guide.is_published.is_(True),
            Organization.is_active.is_(True),
            Organization.deleted_at.is_(None),
        )
     )
    by_name: dict[str, list[str | None]] = defaultdict(list)
    for name, url in rows:
        by_name[name].append(url)


    return {name: urls[0] for name, urls in by_name.items() if len(urls) == 1 and urls[0]}



@router.get("/site-media", response_model=SiteMedia)
async def get_site_media(
    title: list[str] = Query(default=[], max_length=20),
    guide: list[str] = Query(default=[], max_length=20),
    db: AsyncSession = Depends(get_db),
) -> SiteMedia:
    return SiteMedia(
        excursions=await excursion_images(db, title),
        guides=await guide_images(db, guide),
    )
@router.get("/site-media/excursion-photos/{photo_id}", response_class=Response)
async def excursion_photo(photo_id: int, db: AsyncSession = Depends(get_db)) -> Response:
    row = (await db.execute(
        select(ExcursionPhoto.image_data, ExcursionPhoto.image_content_type)
        .join(Excursion, Excursion.id == ExcursionPhoto.excursion_id)
        .join(Organization, Organization.id == Excursion.organization_id)
        .join(Guide, Guide.id == Excursion.guide_id)
        .where(
            ExcursionPhoto.id == photo_id,
            ExcursionPhoto.url == f"/site-media/excursion-photos/{photo_id}",
            *visible_excursion_filters(),
        )
    )).one_or_none()
    return image_response(*row) if row is not None else image_response(None, None)



@router.get("/site-media/places/{slug}", response_class=Response)
async def place_photo(slug: str, db: AsyncSession = Depends(get_db)) -> Response:
    image = await db.scalar(
        select(Place.image_data)
        .join(Excursion, Excursion.id == Place.excursion_id)
        .join(Organization, Organization.id == Excursion.organization_id)
        .join(Guide, Guide.id == Excursion.guide_id)
        .where(
            Place.slug == slug,
            Place.photo_url == f"/site-media/places/{slug}",
            *visible_excursion_filters(),
        )
    )
    return image_response(image, "image/jpeg")


@router.get("/site-media/guides/{guide_id}", response_class=Response)
async def guide_photo(guide_id: int, db: AsyncSession = Depends(get_db)) -> Response:
    row = (await db.execute(
        select(Guide.image_data, Guide.image_content_type)
        .join(Organization, Organization.id == Guide.organization_id)
        .where(
            Guide.id == guide_id,
            Guide.photo_url == f"/site-media/guides/{guide_id}",
            Guide.is_published.is_(True),
            Organization.is_active.is_(True),
            Organization.deleted_at.is_(None),
         )
    )).one_or_none()
    return image_response(*row) if row is not None else image_response(None, None)
