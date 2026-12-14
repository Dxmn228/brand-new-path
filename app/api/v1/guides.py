from fastapi import APIRouter, Depends, Form, HTTPException, Query, UploadFile, status
from pydantic import ValidationError
from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_organization
from app.db.session import get_db
from app.models.excursion import Excursion
from app.models.guide import Guide
from app.models.organization import Organization
from app.schemas.guide import GuideCreate, GuideRead, GuideUpdate
from app.services.guide_deletion import delete_guide_record
from app.services.photo_uploads import read_photo

router = APIRouter(prefix="/organizations/guides", tags=["Guides"])
public_router = APIRouter(tags=["Public guides"])



@public_router.get("/guides", response_model=list[GuideRead])
async def list_public_guides(db: AsyncSession = Depends(get_db)):
    return (await db.scalars(
        select(Guide)
        .join(Organization, Organization.id == Guide.organization_id)
        .where(
            Guide.is_published.is_(True),
            Organization.is_active.is_(True),
            Organization.deleted_at.is_(None),
            exists().where(
                Excursion.guide_id == Guide.id,
                Excursion.status == "published",
                Excursion.is_blocked.is_(False),
            ),
        )
        .order_by(Guide.id)
    )).all()

_NOT_FOUND = HTTPException(status.HTTP_404_NOT_FOUND, "Гид не найден")


async def _get_own_guide(
    guide_id: int,
    org: Organization,
    db: AsyncSession,
    *,
    lock: bool = False,
) -> Guide:
    query = select(Guide).where(
        Guide.id == guide_id,
        Guide.organization_id == org.id,
    )
    if lock:
        query = query.with_for_update()
    guide = await db.scalar(query)
    if guide is None:
        raise _NOT_FOUND
    return guide


@router.get("", response_model=list[GuideRead])
async def list_my_guides(
    published_only: bool = Query(
        default=False,
        description="Только опубликованные гиды (для выпадающего списка при создании экскурсии)",
    ),
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(Guide)
        .where(Guide.organization_id == current_org.id)
        .order_by(Guide.full_name)
    )
    if published_only:
        stmt = stmt.where(Guide.is_published.is_(True))
    return (await db.execute(stmt)).scalars().all()


@router.post("", response_model=GuideRead, status_code=status.HTTP_201_CREATED)
async def create_guide(
    data: GuideCreate,
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    return await _save_guide(data, current_org, db)


@router.post("/with-photo", response_model=GuideRead, status_code=status.HTTP_201_CREATED)
async def create_guide_with_photo(
    photo: UploadFile,
    full_name: str = Form(min_length=1, max_length=120, pattern=r"\S"),
    bio: str | None = Form(default=None, max_length=5000),
    experience_years: int | None = Form(default=None, ge=0, le=32767),
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    return await _save_guide(
        GuideCreate(
            full_name=full_name.strip(), bio=bio, experience_years=experience_years,
        ),
        current_org, db, await read_photo(photo),
    )


async def _save_guide(data: GuideCreate, org: Organization, db: AsyncSession, photo: bytes | None = None):
    guide = Guide(organization_id=org.id, **data.model_dump())
    db.add(guide)
    if photo is not None:
        await db.flush()
        _set_guide_photo(guide, photo)
    await db.commit()
    await db.refresh(guide)
    return guide


def _set_guide_photo(guide: Guide, photo: bytes) -> None:
    guide.photo_url = f"/site-media/guides/{guide.id}"
    guide.image_data = photo
    guide.image_content_type = "image/jpeg"


@router.get("/{guide_id}", response_model=GuideRead)
async def get_my_guide(
    guide_id: int,
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    return await _get_own_guide(guide_id, current_org, db)


@router.patch("/{guide_id}", response_model=GuideRead)
async def update_guide(
    guide_id: int,
    data: GuideUpdate,
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    guide = await _get_own_guide(guide_id, current_org, db)
    return await _save_guide_changes(guide, data, db)


@router.patch("/{guide_id}/with-photo", response_model=GuideRead)
async def update_guide_with_photo(
    guide_id: int,
    photo: UploadFile,
    data: str = Form(),
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    guide = await _get_own_guide(guide_id, current_org, db, lock=True)
    try:
        changes = GuideUpdate.model_validate_json(data)
    except ValidationError as error:
        raise HTTPException(422, "Проверьте данные гида.") from error
    return await _save_guide_changes(guide, changes, db, await read_photo(photo))


async def _save_guide_changes(
    guide: Guide, data: GuideUpdate, db: AsyncSession, photo: bytes | None = None,
):
    dump = data.model_dump(exclude_unset=True)

    if "full_name" in dump and dump["full_name"] is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "full_name не может быть null")
    if "languages" in dump and dump["languages"] is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "languages не может быть null")

    for k, v in dump.items():
        setattr(guide, k, v)
    if photo is not None:
        _set_guide_photo(guide, photo)

    await db.commit()
    await db.refresh(guide)
    return guide


@router.delete("/{guide_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_guide(
    guide_id: int,
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    guide = await _get_own_guide(guide_id, current_org, db, lock=True)
    await delete_guide_record(db, guide)
