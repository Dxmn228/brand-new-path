from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import ValidationError
from sqlalchemy import select, update, delete, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import undefer

from app.api.deps import get_current_organization
from app.db.session import get_db
from app.models.excursion import Excursion, ExcursionPhoto, ExcursionSession, ExcursionTheme
from app.models.guide import Guide
from app.models.organization import Organization
from app.models.place import Place
from app.models.theme import Theme
from app.services.photo_uploads import MAX_PHOTOS, read_photo
from app.services.session_scheduling import (
    commit_session, ensure_future_start, ensure_session_capacity, normalize_session_start,
)
from app.schemas.excursion import (
    ExcursionCreate, ExcursionUpdate, ExcursionRead, ExcursionShort,
    ExcursionPhotoIn, ExcursionPhotoRead, SessionInput,
)

router = APIRouter(prefix="/organizations/excursions", tags=["Organization: Excursions"])

_NOT_FOUND = HTTPException(status.HTTP_404_NOT_FOUND, "Экскурсия не найдена")


async def _get_own_excursion(
    excursion_id: int,
    org: Organization,
    db: AsyncSession,
    *,
    lock: bool = False,
) -> Excursion:
    query = select(Excursion).where(
        Excursion.id == excursion_id,
        Excursion.organization_id == org.id,
    )
    if lock:
        query = query.with_for_update(of=Excursion, key_share=True)
    excursion = await db.scalar(query)
    if excursion is None:
        raise _NOT_FOUND
    return excursion


async def _validate_guide(guide_id: int, org_id: int, db: AsyncSession) -> None:
    guide = await db.scalar(
        select(Guide).where(
            Guide.id == guide_id,
            Guide.organization_id == org_id,
        )
    )
    if guide is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Гид не найден или принадлежит другой организации",
        )
    if not guide.is_published:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Гид снят с публикации — его нельзя назначить на экскурсию",
        )


async def _validate_themes(theme_ids: list[int], db: AsyncSession) -> None:
    if not theme_ids:
        return
    found = (await db.execute(
        select(Theme.id).where(Theme.id.in_(theme_ids))
    )).scalars().all()
    missing = set(theme_ids) - set(found)
    if missing:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            f"Неизвестные theme_id: {sorted(missing)}")


class OrganizationApplication(ExcursionShort):
    rejection_reason: str | None
    is_blocked: bool


class OrganizationSessionRead(SessionInput):
    id: int
    status: str
    model_config = {"from_attributes": True}


@router.get("", response_model=list[OrganizationApplication])
async def list_my_excursions(
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(
        select(Excursion)
        .options(undefer(Excursion.rejection_reason))
        .where(Excursion.organization_id == current_org.id)
        .order_by(Excursion.created_at.desc())
    )).scalars().all()
    return rows


@router.post("", response_model=ExcursionRead, status_code=status.HTTP_201_CREATED)
async def create_excursion(
    data: ExcursionCreate,
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    return await _save_excursion(data, current_org, db)


@router.post("/with-photos", response_model=ExcursionRead, status_code=status.HTTP_201_CREATED)
async def create_excursion_with_photos(
    data: str = Form(description="Данные ExcursionCreate в формате JSON"),
    photos: list[UploadFile] | None = File(default=None),
    place_photos: list[UploadFile] | None = File(default=None),
    place_photo_positions: list[int] | None = Form(default=None),
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    try:
        excursion = ExcursionCreate.model_validate_json(data)
    except ValidationError as exc:
        raise HTTPException(422, "Проверьте заполненные поля экскурсии.") from exc
    if excursion.photos or len(photos or []) > MAX_PHOTOS:
        raise HTTPException(422, "Выберите до пяти файлов без дополнительных ссылок на фото.")
    positions = place_photo_positions or []
    files = place_photos or []
    if (
        len(positions) != len(files)
        or len(set(positions)) != len(positions)
        or any(not 0 <= position < len(excursion.places) for position in positions)
    ):
        raise HTTPException(422, "Для каждого фото выберите соответствующее место экскурсии.")
    images = [await read_photo(file) for file in photos or []]
    place_images = {position: await read_photo(file) for position, file in zip(positions, files)}
    return await _save_excursion(excursion, current_org, db, images, place_images)


async def _save_excursion(
    data: ExcursionCreate, current_org: Organization, db: AsyncSession,
    images: list[bytes] | None = None,
    place_images: dict[int, bytes] | None = None,
):
    await _validate_guide(data.guide_id, current_org.id, db)
    await _validate_themes(data.theme_ids, db)

    sessions = [validated_session(item, data.max_participants) for item in data.sessions]
    if len({session["starts_at"] for session in sessions}) != len(sessions):
        raise HTTPException(422, "У сеансов экскурсии должно быть разное время начала.")
    payload = data.model_dump(exclude={"theme_ids", "photos", "places", "sessions"})
    excursion = Excursion(organization_id=current_org.id, **payload)
    db.add(excursion)
    await db.flush()   
    db.add_all(ExcursionSession(excursion_id=excursion.id, **session) for session in sessions)

    for tid in data.theme_ids:
        db.add(ExcursionTheme(excursion_id=excursion.id, theme_id=tid))

    for p in data.photos:
        db.add(ExcursionPhoto(excursion_id=excursion.id, **p.model_dump()))

    uploaded = [
        ExcursionPhoto(
            excursion_id=excursion.id, position=index, is_cover=index == 0,
            url="", image_data=image, image_content_type="image/jpeg",
        )
        for index, image in enumerate(images or [])
    ]
    if uploaded:
        db.add_all(uploaded)
        await db.flush()
        for photo in uploaded:
            photo.url = f"/site-media/excursion-photos/{photo.id}"

    for index, proposed in enumerate(data.places):
        slug = f"tour-{excursion.id}-place-{index + 1}"
        image = (place_images or {}).get(index)
        db.add(Place(
            **proposed.model_dump(), excursion_id=excursion.id, submission_position=index,
            slug=slug, image_data=image, is_proposed=True,
            photo_url=f"/site-media/places/{slug}" if image is not None else "",
        ))

    await db.commit()
    await db.refresh(excursion)
    return excursion


def validated_session(data: SessionInput, maximum: int) -> dict:
    starts_at = normalize_session_start(data.starts_at)
    ensure_future_start(starts_at)
    ensure_session_capacity(data.seats_total, maximum)
    return {"starts_at": starts_at, "seats_total": data.seats_total, "status": "open"}


@router.get("/{excursion_id}/sessions", response_model=list[OrganizationSessionRead])
async def list_organization_sessions(
    excursion_id: int,
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    excursion = await _get_own_excursion(excursion_id, current_org, db)
    return (await db.scalars(
        select(ExcursionSession)
        .where(ExcursionSession.excursion_id == excursion.id, ExcursionSession.starts_at > func.now())
        .order_by(ExcursionSession.starts_at, ExcursionSession.id)
    )).all()


@router.post("/{excursion_id}/sessions", response_model=OrganizationSessionRead, status_code=status.HTTP_201_CREATED)
async def create_organization_session(
    excursion_id: int,
    data: SessionInput,
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    excursion = await _get_own_excursion(excursion_id, current_org, db, lock=True)
    if excursion.is_blocked or excursion.status != "published":
        raise HTTPException(409, "Добавить сеанс можно только к опубликованной экскурсии без блокировки.")
    session = ExcursionSession(
        excursion_id=excursion.id, **validated_session(data, excursion.max_participants),
    )
    db.add(session)
    await commit_session(db)
    return session


@router.get("/{excursion_id}", response_model=ExcursionRead)
async def get_my_excursion(
    excursion_id: int,
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    return await _get_own_excursion(excursion_id, current_org, db)


@router.patch("/{excursion_id}", response_model=ExcursionRead)
async def update_excursion(
    excursion_id: int,
    data: ExcursionUpdate,
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    excursion = await _get_own_excursion(excursion_id, current_org, db, lock=True)

    if data.guide_id is not None:
        await _validate_guide(data.guide_id, current_org.id, db)
    if data.max_participants is not None and data.max_participants < excursion.max_participants:
        largest_session = await db.scalar(select(func.max(ExcursionSession.seats_total)).where(
            ExcursionSession.excursion_id == excursion.id,
            ExcursionSession.starts_at > func.now(),
            ExcursionSession.status != "cancelled",
        ))
        if largest_session is not None and data.max_participants < largest_session:
            raise HTTPException(409, f"В будущем сеансе уже предусмотрено мест: {largest_session}.")

    simple_fields = data.model_dump(
        exclude={"theme_ids", "guide_id"}, exclude_unset=True
    )
    for k, v in simple_fields.items():
        setattr(excursion, k, v)
    if data.guide_id is not None:
        excursion.guide_id = data.guide_id

    if data.theme_ids is not None:
        await _validate_themes(data.theme_ids, db)
        await db.execute(
            delete(ExcursionTheme).where(ExcursionTheme.excursion_id == excursion.id)
        )
        for tid in data.theme_ids:
            db.add(ExcursionTheme(excursion_id=excursion.id, theme_id=tid))

    await db.commit()
    await db.refresh(excursion)
    return excursion


@router.post("/{excursion_id}/publish", response_model=ExcursionRead)
async def publish_excursion(
    excursion_id: int,
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    excursion = await _get_own_excursion(excursion_id, current_org, db)
    if excursion.is_blocked:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Экскурсия заблокирована администратором.")
    if excursion.status == "published":
        return excursion

    if excursion.status != "unpublished" or excursion.published_at is None:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Первую публикацию экскурсии подтверждает администратор.",
        )
    excursion.status = "published"
    excursion.rejection_reason = None

    await db.commit()
    await db.refresh(excursion)
    return excursion


@router.post("/{excursion_id}/unpublish", response_model=ExcursionRead)
async def unpublish_excursion(
    excursion_id: int,
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    excursion = await _get_own_excursion(excursion_id, current_org, db, lock=True)
    if excursion.status != "published":
        return excursion

    excursion.status = "unpublished"
    await db.commit()
    await db.refresh(excursion)
    return excursion


@router.delete("/{excursion_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_excursion(
    excursion_id: int,
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    excursion = await _get_own_excursion(excursion_id, current_org, db, lock=True)
    try:
        await db.delete(excursion)
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "У экскурсии есть бронирования. Чтобы убрать её из каталога, снимите её с публикации.",
        ) from None



@router.post("/{excursion_id}/photos", response_model=ExcursionPhotoRead,
             status_code=status.HTTP_201_CREATED)
async def add_photo(
    excursion_id: int,
    data: ExcursionPhotoIn,
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    excursion = await _get_own_excursion(excursion_id, current_org, db)

    if data.is_cover:
        await db.execute(
            update(ExcursionPhoto)
            .where(ExcursionPhoto.excursion_id == excursion.id,
                   ExcursionPhoto.is_cover.is_(True))
            .values(is_cover=False)
        )

    photo = ExcursionPhoto(excursion_id=excursion.id, **data.model_dump())
    db.add(photo)
    await db.commit()
    await db.refresh(photo)
    return photo


@router.delete("/{excursion_id}/photos/{photo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_photo(
    excursion_id: int,
    photo_id: int,
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    excursion = await _get_own_excursion(excursion_id, current_org, db)
    photo = await db.scalar(
        select(ExcursionPhoto).where(
            ExcursionPhoto.id == photo_id,
            ExcursionPhoto.excursion_id == excursion.id,
        )
    )
    if photo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Фото не найдено")
    await db.delete(photo)
    await db.commit()


@router.post("/{excursion_id}/photos/{photo_id}/cover", response_model=list[ExcursionPhotoRead])
async def set_cover(
    excursion_id: int,
    photo_id: int,
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    excursion = await _get_own_excursion(excursion_id, current_org, db)
    photo = await db.scalar(
        select(ExcursionPhoto).where(
            ExcursionPhoto.id == photo_id,
            ExcursionPhoto.excursion_id == excursion.id,
        )
    )
    if photo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Фото не найдено")

    await db.execute(
        update(ExcursionPhoto)
        .where(ExcursionPhoto.excursion_id == excursion.id)
        .values(is_cover=False)
    )
    photo.is_cover = True
    await db.commit()

    return (await db.execute(
        select(ExcursionPhoto)
        .where(ExcursionPhoto.excursion_id == excursion.id)
        .order_by(ExcursionPhoto.position)
    )).scalars().all()
