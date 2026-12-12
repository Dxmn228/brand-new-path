import re
from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, PositiveInt, model_validator
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin
from app.api.v1.site_media import image_response
from app.db.session import get_db
from app.models.place import Place
from app.models.excursion import Excursion, ExcursionPhoto
from app.models.guide import Guide
from app.models.organization import Organization
from app.models.theme import Theme
from app.models.user import User
from app.schemas.excursion import ExcursionPhotoRead, ThemeRead
from app.schemas.place import PlaceCreate, PlaceUpdate, PlaceRead

router = APIRouter(prefix="/admin/content", tags=["Admin: Content"])


class ThemeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)


@router.post("/themes", response_model=ThemeRead, status_code=status.HTTP_201_CREATED)
async def create_theme(
    data: ThemeCreate, _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    name = " ".join(data.name.split())
    slug = re.sub(r"[\W_]+", "-", name.lower()).strip("-")
    if not slug or len(slug) > 80:
        raise HTTPException(422, "Введите название с буквами или цифрами длиной до 80 символов.")

    existing = await db.scalars(select(Theme.name))
    if any(item.casefold() == name.casefold() for item in existing):
        raise HTTPException(409, "Такая тематика уже есть. Выберите её в списке.")
    theme = await db.scalar(
        insert(Theme).values(name=name, slug=slug).on_conflict_do_nothing().returning(Theme)
    )
    if theme is None:
        raise HTTPException(409, "Похожая тематика уже есть. Уточните название.")
    await db.commit()
    return theme


@router.get("/places", response_model=list[PlaceRead])
async def list_places(_admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    return (await db.execute(select(Place).order_by(Place.id))).scalars().all()

@router.post("/places", response_model=PlaceRead, status_code=status.HTTP_201_CREATED)
async def create_place(
    data: PlaceCreate, _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    place = Place(**data.model_dump())
    db.add(place)
    await db.commit()
    await db.refresh(place)
    return place

@router.patch("/places/{place_id}", response_model=PlaceRead)
async def update_place(
    place_id: int, data: PlaceUpdate, 
    _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    place = await db.get(Place, place_id)
    if not place: raise HTTPException(404, "Место не найдено")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(place, k, v)
    await db.commit()
    await db.refresh(place)
    return place

@router.delete("/places/{place_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_place(
    place_id: int, _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    place = await db.get(Place, place_id)
    if not place: raise HTTPException(404, "Место не найдено")
    await db.delete(place)
    await db.commit()


ExcursionStatus = Literal["draft", "published", "unpublished"]


class AdminExcursionUpdate(BaseModel):
    theme_ids: set[PositiveInt] | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    program: str | None = Field(default=None, max_length=10000)
    duration_minutes: int | None = Field(default=None, gt=0, le=2147483647)
    meeting_point_address: str | None = Field(default=None, min_length=1)
    meeting_point_note: str | None = None
    price: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    guide_id: int | None = Field(default=None, gt=0)
    status: ExcursionStatus | None = None
    cover_photo_id: int | None = Field(default=None, gt=0)
    cover_url: str | None = Field(default=None, min_length=1, max_length=2000)

    @model_validator(mode="after")
    def validate_changes(self) -> "AdminExcursionUpdate":
        for field in ("title", "meeting_point_address"):
            if field in self.model_fields_set and not (getattr(self, field) or "").strip():
                raise ValueError("Название и адрес встречи должны содержать текст.")
        if self.cover_photo_id is not None and self.cover_url is not None:
            raise ValueError("Укажите обложку одним способом.")
        return self


class AdminExcursionOption(BaseModel):
    id: int
    title: str
    organization_name: str
    max_participants: int
    status: ExcursionStatus


class AdminExcursionDetails(BaseModel):
    id: int
    title: str
    description: str | None
    program: str | None
    duration_minutes: int
    meeting_point_address: str
    meeting_point_note: str | None
    price: Decimal
    guide_id: int
    status: ExcursionStatus
    photos: list[ExcursionPhotoRead]
    themes: list[ThemeRead]
    model_config = {"from_attributes": True}


class AdminExcursionGuide(BaseModel):
    id: int
    full_name: str
    is_published: bool


class AdminExcursionEditor(BaseModel):
    excursion: AdminExcursionDetails
    guides: list[AdminExcursionGuide]
    themes: list[ThemeRead]


@router.get("/excursions", response_model=list[AdminExcursionOption])
async def list_excursion_options(
    _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    rows = await db.execute(
        select(
            Excursion.id, Excursion.title, Excursion.max_participants, Excursion.status,
            Organization.name.label("organization_name"),
        )
        .join(Organization, Organization.id == Excursion.organization_id)
        .order_by((Excursion.status == "draft").desc(), Excursion.title, Excursion.id)
    )
    return rows.mappings().all()


@router.get("/excursion-photos/{photo_id}")
async def preview_excursion_photo(
    photo_id: int, _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    row = (await db.execute(
        select(ExcursionPhoto.image_data, ExcursionPhoto.image_content_type)
        .where(ExcursionPhoto.id == photo_id)
    )).one_or_none()
    if row is None:
        raise HTTPException(404, "Фото не найдено.")
    response = image_response(*row)
    response.headers["Cache-Control"] = "private, no-store"
    return response


@router.get("/excursions/{excursion_id}", response_model=AdminExcursionEditor)
async def read_excursion_editor(
    excursion_id: int,
    _admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    excursion = await db.get(Excursion, excursion_id)
    if excursion is None:
        raise HTTPException(404, "Экскурсия не найдена")
    guides = await db.execute(
        select(Guide.id, Guide.full_name, Guide.is_published)
        .where(Guide.organization_id == excursion.organization_id)
        .order_by(Guide.full_name, Guide.id)
    )
    themes = await db.scalars(select(Theme).order_by(Theme.name))
    return {"excursion": excursion, "guides": guides.mappings().all(), "themes": themes.all()}


@router.patch("/excursions/{excursion_id}")
async def admin_update_excursion(
    excursion_id: int, data: AdminExcursionUpdate,
    _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    excursion = await db.get(Excursion, excursion_id, with_for_update={"key_share": True})
    if excursion is None:
        raise HTTPException(404, "Экскурсия не найдена")

    if data.theme_ids is not None:
        themes = (await db.scalars(select(Theme).where(Theme.id.in_(data.theme_ids)))).all()
        if len(themes) != len(data.theme_ids):
            raise HTTPException(422, "Одна из тематик не найдена. Обновите список.")
        excursion.themes = list(themes)

    changes = data.model_dump(exclude_unset=True, exclude={"cover_url", "cover_photo_id", "theme_ids"})
    for field in ("price", "guide_id", "status", "duration_minutes"):
        if changes.get(field) is None:
            changes.pop(field, None)

    if data.guide_id is not None and data.guide_id != excursion.guide_id:
        guide_id = await db.scalar(select(Guide.id).where(
            Guide.id == data.guide_id, Guide.organization_id == excursion.organization_id,
        ))
        if guide_id is None:
            raise HTTPException(422, "Выберите гида из организации этой экскурсии.")

    if changes.get("status") == "published" and excursion.published_at is None:
        excursion.published_at = datetime.now(timezone.utc)
    for field, value in changes.items():
        setattr(excursion, field, value.strip() if field in {"title", "meeting_point_address"} else value)

    cover = next((photo for photo in excursion.photos if photo.is_cover), None)
    if data.cover_photo_id is not None:
        photo = next((photo for photo in excursion.photos if photo.id == data.cover_photo_id), None)
        if photo is None:
            raise HTTPException(422, "Выберите фотографию этой экскурсии.")
        if cover is not photo:
            if cover is not None:
                cover.is_cover = False
                await db.flush()
            photo.is_cover = True
    elif data.cover_url is not None:
        if cover is None:
            db.add(ExcursionPhoto(excursion_id=excursion.id, url=data.cover_url, is_cover=True))
        else:
            cover.url = data.cover_url

    await db.commit()
    return {"status": "ok"}

class AdminGuideUpdate(BaseModel):
    full_name: str | None = None
    bio: str | None = None
    is_published: bool | None = None

@router.patch("/guides/{guide_id}")
async def admin_update_guide(
    guide_id: int, data: AdminGuideUpdate,
    _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    guide = await db.get(Guide, guide_id)
    if not guide: raise HTTPException(404, "Гид не найден")
    
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(guide, k, v)
        
    await db.commit()
    return {"status": "ok"}
