import re
from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal
from urllib.parse import parse_qs, urlsplit

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field, PositiveInt, ValidationError, field_validator, model_validator
from sqlalchemy import delete, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import undefer

from app.api.deps import get_current_admin
from app.api.v1.site_media import image_response
from app.api.v1.shared import public_place_filter
from app.db.session import get_db
from app.models.place import Place
from app.models.excursion import Excursion, ExcursionPhoto, RoutePoint
from app.models.guide import Guide
from app.models.organization import Organization
from app.models.theme import Theme
from app.models.user import User
from app.schemas.excursion import ExcursionPhotoRead, ThemeRead
from app.schemas.place import PlaceCoordinates, PlaceCreate, PlaceUpdate, PlaceRead
from app.schemas.guide import GuideRead
from app.services.excursion_deletion import delete_excursion_record
from app.services.guide_deletion import delete_guide_record
from app.services.photo_uploads import read_photo
from app.services.place_uniqueness import commit_with_unique_places

router = APIRouter(prefix="/admin/content", tags=["Admin: Content"])


class ThemeName(BaseModel):
    name: str = Field(min_length=1, max_length=80)


async def _theme_values(data: ThemeName, db: AsyncSession, exclude_id: int | None = None):
    name = " ".join(data.name.split())
    slug = re.sub(r"[\W_]+", "-", name.lower()).strip("-")
    if not slug or len(slug) > 80:
        raise HTTPException(422, "Введите название с буквами или цифрами длиной до 80 символов.")

    query = select(Theme.name)
    if exclude_id is not None:
        query = query.where(Theme.id != exclude_id)
    existing = await db.scalars(query)
    if any(item.casefold() == name.casefold() for item in existing):
        raise HTTPException(409, "Такая тематика уже есть. Выберите её в списке.")
    return name, slug


@router.post("/themes", response_model=ThemeRead, status_code=status.HTTP_201_CREATED)
async def create_theme(
    data: ThemeName, _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    name, slug = await _theme_values(data, db)
    theme = await db.scalar(
        insert(Theme).values(name=name, slug=slug).on_conflict_do_nothing().returning(Theme)
    )
    if theme is None:
        raise HTTPException(409, "Похожая тематика уже есть. Уточните название.")
    await db.commit()
    return theme


@router.patch("/themes/{theme_id}", response_model=ThemeRead)
async def rename_theme(
    theme_id: PositiveInt, data: ThemeName,
    _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db),
):
    theme = await db.get(Theme, theme_id)
    if theme is None:
        raise HTTPException(404, "Тематика не найдена. Обновите список.")
    # Keep existing catalog filter URLs valid when the display name changes.
    theme.name, _ = await _theme_values(data, db, exclude_id=theme.id)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        if getattr(exc.orig, "sqlstate", None) != "23505":
            raise
        raise HTTPException(409, "Такая тематика уже есть.") from exc
    return theme


@router.get("/places", response_model=list[PlaceRead])
async def list_places(
    route_candidates: bool = False,
    _admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    query = select(Place)
    if route_candidates:
        query = route_candidates_query()
    else:
        query = query.order_by(Place.id)
    return (await db.scalars(query)).all()


def route_candidates_query():
    return select(Place).where(
        Place.latitude.is_not(None), Place.longitude.is_not(None), public_place_filter(),
    ).order_by(Place.title, Place.id)

@router.post("/places", response_model=PlaceRead, status_code=status.HTTP_201_CREATED)
async def create_place(
    data: PlaceCreate, _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    place = Place(**data.model_dump())
    db.add(place)
    await commit_with_unique_places(db)
    await db.refresh(place)
    return place

@router.patch("/places/{place_id}", response_model=PlaceRead)
async def update_place(
    place_id: int, data: PlaceUpdate, 
    _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    place = await db.get(Place, place_id)
    if not place: raise HTTPException(404, "Место не найдено")
    if "excursion_id" in data.model_fields_set and data.excursion_id != place.excursion_id:
        place.submission_position = None
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(place, k, v)
    await commit_with_unique_places(db)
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


ExcursionStatus = Literal["draft", "published", "unpublished", "rejected"]


class AdminExcursionUpdate(BaseModel):
    is_blocked: bool | None = None
    route_url: str | None = Field(default=None, max_length=2048)
    add_place_ids: list[PositiveInt] = Field(default_factory=list, max_length=30)
    remove_place_ids: list[PositiveInt] = Field(default_factory=list, max_length=32767)
    place_coordinates: list[PlaceCoordinates] | None = None
    rejection_reason: str | None = Field(default=None, max_length=1000)
    theme_ids: set[PositiveInt] | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    program: str | None = Field(default=None, max_length=10000)
    duration_minutes: int | None = Field(default=None, gt=0, le=2147483647)
    meeting_point_address: str | None = Field(default=None, min_length=1, max_length=500)
    meeting_point_note: str | None = Field(default=None, max_length=2000)
    price: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    guide_id: int | None = Field(default=None, gt=0)
    status: ExcursionStatus | None = None
    cover_photo_id: int | None = Field(default=None, gt=0)
    cover_url: str | None = Field(default=None, min_length=1, max_length=2000)

    @field_validator("route_url")
    @classmethod
    def validate_route(cls, value: str | None):
        if not value:
            return None
        url = urlsplit(value)
        if (url.scheme != "https" or url.netloc not in {"www.openstreetmap.org", "openstreetmap.org"}
                or url.path.rstrip("/") != "/directions"):
            raise ValueError("Вставьте ссылку на маршрут с сайта OpenStreetMap.")
        routes = parse_qs(url.query).get("route", [])
        if len(routes) != 1 or len(routes[0].split(";")) < 2:
            raise ValueError("Скопируйте адрес после построения маршрута между точками.")
        for pair in routes[0].split(";"):
            try:
                lat, lng = map(float, pair.split(","))
            except ValueError as exc:
                raise ValueError("Проверьте координаты в ссылке маршрута.") from exc
            if not (-90 <= lat <= 90 and -180 <= lng <= 180):
                raise ValueError("Координаты маршрута вне допустимого диапазона.")
        return value

    @model_validator(mode="after")
    def validate_changes(self) -> "AdminExcursionUpdate":
        if set(self.add_place_ids).intersection(self.remove_place_ids):
            raise ValueError("Одно место нельзя одновременно добавить в маршрут и убрать из него.")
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
    is_blocked: bool
    organization_is_active: bool


class AdminExcursionDetails(BaseModel):
    route_url: str | None
    travel_mode: str
    meeting_lat: Decimal
    meeting_lng: Decimal
    rejection_reason: str | None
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
    is_blocked: bool
    photos: list[ExcursionPhotoRead]
    themes: list[ThemeRead]
    model_config = {"from_attributes": True}


class AdminExcursionGuide(BaseModel):
    id: int
    full_name: str
    is_published: bool


class AdminExcursionEditor(BaseModel):
    organization_is_active: bool
    places: list[PlaceRead]
    available_places: list[PlaceRead]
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
            Excursion.is_blocked, Organization.name.label("organization_name"),
            (Organization.is_active & Organization.deleted_at.is_(None)).label("organization_is_active"),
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
    excursion = await db.get(
        Excursion, excursion_id, options=[undefer(Excursion.rejection_reason), undefer(Excursion.travel_mode)]
    )
    if excursion is None:
        raise HTTPException(404, "Экскурсия не найдена")
    organization_is_active = await db.scalar(
        select(Organization.is_active & Organization.deleted_at.is_(None))
        .where(Organization.id == excursion.organization_id)
    )
    guides = await db.execute(
        select(Guide.id, Guide.full_name, Guide.is_published)
        .where(Guide.organization_id == excursion.organization_id)
        .order_by(Guide.full_name, Guide.id)
    )
    themes = await db.scalars(select(Theme).order_by(Theme.name))
    places = await db.scalars(
        select(Place)
        .outerjoin(RoutePoint, (RoutePoint.place_id == Place.id) & (RoutePoint.excursion_id == excursion_id))
        .where(or_(Place.excursion_id == excursion_id, RoutePoint.id.is_not(None)))
        .order_by(RoutePoint.position, Place.submission_position, Place.id)
    )
    assigned = places.unique().all()
    available = await db.scalars(route_candidates_query().where(
        Place.id.not_in([place.id for place in assigned]),
    ))
    return {
        "organization_is_active": bool(organization_is_active),
        "excursion": excursion, "guides": guides.mappings().all(), "themes": themes.all(),
        "places": assigned, "available_places": available.all(),
    }


async def _append_route_places(db: AsyncSession, excursion_id: int, owned_places, place_ids):
    points = (await db.scalars(
        select(RoutePoint).where(RoutePoint.excursion_id == excursion_id)
        .order_by(RoutePoint.position, RoutePoint.id)
    )).all()
    linked_ids = {point.place_id for point in points}
    remaining = list(dict.fromkeys(place_ids))
    owned_ids = {place.id for place in owned_places}
    candidates = [place_id for place_id in remaining if place_id not in linked_ids | owned_ids]
    if not candidates:
        return False
    available = (await db.scalars(route_candidates_query().where(Place.id.in_(candidates)))).all()
    by_id = {place.id: place for place in available}
    if len(by_id) != len(candidates):
        raise HTTPException(422, "Выберите существующие места с координатами из списка.")
    position = max((point.position for point in points), default=0)
    route_places = [place for place in owned_places if place.id not in linked_ids and place.latitude is not None]
    route_places.extend(by_id[place_id] for place_id in candidates)
    if position + len(route_places) > 32767:
        raise HTTPException(422, "В маршруте слишком много точек.")
    for offset, place in enumerate(route_places, start=1):
        db.add(RoutePoint(
            excursion_id=excursion_id, place_id=place.id, position=position + offset,
            title=place.title, description=place.description,
            lat=place.latitude, lng=place.longitude,
        ))
    return True


@router.patch("/excursions/{excursion_id}")
async def admin_update_excursion(
    excursion_id: int, data: AdminExcursionUpdate,
    _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    excursion = await db.get(
        Excursion, excursion_id, options=[undefer(Excursion.rejection_reason)],
        with_for_update={"key_share": True},
    )
    if excursion is None:
        raise HTTPException(404, "Экскурсия не найдена")

    if data.theme_ids is not None:
        themes = (await db.scalars(select(Theme).where(Theme.id.in_(data.theme_ids)))).all()
        if len(themes) != len(data.theme_ids):
            raise HTTPException(422, "Одна из тематик не найдена. Обновите список.")
        excursion.themes = list(themes)

    route_changed = False
    places = []
    if data.place_coordinates is not None or data.status == "published" or data.add_place_ids or data.remove_place_ids:
        places = (await db.scalars(
            select(Place).where(Place.excursion_id == excursion_id)
            .order_by(Place.submission_position, Place.id).with_for_update()
        )).all()
        if data.remove_place_ids:
            removed = set(data.remove_place_ids)
            for place in places:
                if place.id in removed:
                    place.excursion_id = None
                    route_changed = True
            places = [place for place in places if place.id not in removed]
            deleted = await db.execute(
                delete(RoutePoint).where(
                    RoutePoint.excursion_id == excursion_id, RoutePoint.place_id.in_(removed),
                ).returning(RoutePoint.id)
            )
            route_changed = bool(deleted.first()) or route_changed

        by_id = {place.id: place for place in places}
        for coordinates in data.place_coordinates or []:
            place = by_id.get(coordinates.id)
            if place is None:
                raise HTTPException(422, "Место не относится к этой экскурсии. Обновите заявку.")
            place.latitude = coordinates.latitude
            place.longitude = coordinates.longitude
        if (data.status or excursion.status) == "published":
            pending_shared_stop = await db.scalar(
                select(RoutePoint.id).join(Place, Place.id == RoutePoint.place_id)
                .where(
                    RoutePoint.excursion_id == excursion_id,
                    Place.excursion_id.is_distinct_from(excursion_id),
                    RoutePoint.lat.is_(None),
                    Place.latitude.is_(None),
                ).limit(1)
            )
            if pending_shared_stop is not None or any(p.latitude is None for p in places):
                raise HTTPException(422, "Перед публикацией укажите координаты каждого места в разделе «Места».")
        if data.add_place_ids:
            added = await _append_route_places(db, excursion_id, places, data.add_place_ids)
            route_changed = route_changed or added

    changes = data.model_dump(
        exclude_unset=True,
        exclude={"cover_url", "cover_photo_id", "theme_ids", "place_coordinates", "add_place_ids", "remove_place_ids"},
    )
    if route_changed:
        changes.setdefault("route_url", None)
    for field in ("price", "guide_id", "status", "duration_minutes", "is_blocked"):
        if changes.get(field) is None:
            changes.pop(field, None)

    if data.guide_id is not None and data.guide_id != excursion.guide_id:
        guide_id = await db.scalar(select(Guide.id).where(
            Guide.id == data.guide_id, Guide.organization_id == excursion.organization_id,
        ))
        if guide_id is None:
            raise HTTPException(422, "Выберите гида из организации этой экскурсии.")

    decision = changes.get("status", excursion.status)
    if decision == "unpublished" and "status" in changes and excursion.published_at is None:
        raise HTTPException(422, "Для отказа в первой публикации выберите «Отклонена» и укажите причину.")
    if decision == "rejected":
        reason = (changes.get("rejection_reason", excursion.rejection_reason) or "").strip()
        if not reason:
            raise HTTPException(422, "Объясните организации причину отклонения заявки.")
        changes["rejection_reason"] = reason
    elif decision == "unpublished":
        if excursion.status != decision or "rejection_reason" in changes:
            reason = (changes.get("rejection_reason") or "").strip()
            if not reason and (excursion.status != decision or excursion.rejection_reason):
                raise HTTPException(422, "Объясните организации причину снятия экскурсии с публикации.")
            changes["rejection_reason"] = reason or None
    elif "status" in changes or "rejection_reason" in changes:
        changes["rejection_reason"] = None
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
    elif "cover_photo_id" in data.model_fields_set and cover is not None:
        cover.is_cover = False

    if data.status == "published":
        for place in places:
            place.is_proposed = False
    await commit_with_unique_places(
        db,
        duplicate_message=(
            "Место с таким названием и адресом уже существует. "
            "Уберите предложенный дубль и выберите место из каталога в разделе «Место с координатами»."
        ),
    )
    return {"status": "ok"}


@router.delete("/excursions/{excursion_id}", status_code=status.HTTP_204_NO_CONTENT)
async def admin_delete_excursion(
    excursion_id: int, _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db),
):
    excursion = await db.get(Excursion, excursion_id, with_for_update={"key_share": True})
    if excursion is None:
        raise HTTPException(404, "Экскурсия не найдена.")
    await delete_excursion_record(db, excursion)


class AdminGuideUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120, pattern=r"\S")
    bio: str | None = Field(default=None, max_length=5000)
    experience_years: int | None = Field(default=None, ge=0, le=32767, strict=True)
    is_published: bool | None = None

    @model_validator(mode="after")
    def validate_required_fields(self):
        for field in ("full_name", "is_published"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError("Укажите имя и статус публикации гида.")
        return self


class AdminGuideProfile(GuideRead):
    organization_name: str
    organization_is_active: bool


@router.get("/guides", response_model=list[AdminGuideProfile])
async def list_admin_guides(
    _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    rows = await db.execute(
        select(Guide, Organization.name, Organization.is_active & Organization.deleted_at.is_(None))
        .join(Organization, Organization.id == Guide.organization_id)
        .order_by(Guide.full_name, Guide.id)
    )
    return [
        AdminGuideProfile(
            **GuideRead.model_validate(guide).model_dump(),
            organization_name=name,
            organization_is_active=is_active,
        )
        for guide, name, is_active in rows
    ]


@router.get("/guides/{guide_id}/photo")
async def preview_guide_photo(
    guide_id: int, _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    row = (await db.execute(
        select(Guide.image_data, Guide.image_content_type).where(Guide.id == guide_id)
    )).one_or_none()
    if row is None:
        raise HTTPException(404, "Гид не найден.")
    response = image_response(*row)
    response.headers["Cache-Control"] = "private, no-store"
    return response


@router.patch("/guides/{guide_id}/with-photo", response_model=GuideRead)
async def update_guide_with_photo(
    guide_id: int, photo: UploadFile, data: str = Form(),
    _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    try:
        changes = AdminGuideUpdate.model_validate_json(data)
    except ValidationError as exc:
        raise HTTPException(422, "Проверьте данные гида.") from exc
    return await _save_guide_changes(guide_id, changes, db, await read_photo(photo))

@router.patch("/guides/{guide_id}", response_model=GuideRead)
async def admin_update_guide(
    guide_id: int, data: AdminGuideUpdate,
    _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    return await _save_guide_changes(guide_id, data, db)


@router.delete("/guides/{guide_id}", status_code=status.HTTP_204_NO_CONTENT)
async def admin_delete_guide(
    guide_id: int, _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db),
):
    guide = await db.get(Guide, guide_id, with_for_update=True)
    if guide is None:
        raise HTTPException(404, "Гид не найден.")
    await delete_guide_record(db, guide)


async def _save_guide_changes(
    guide_id: int, data: AdminGuideUpdate, db: AsyncSession, photo: bytes | None = None
):
    guide = await db.get(Guide, guide_id)
    if guide is None:
        raise HTTPException(404, "Гид не найден")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(guide, key, value.strip() if isinstance(value, str) else value)
    if photo is not None:
        guide.image_data = photo
        guide.image_content_type = "image/jpeg"
        guide.photo_url = f"/site-media/guides/{guide.id}"
    await db.commit()
    return guide
