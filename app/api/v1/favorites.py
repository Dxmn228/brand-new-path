from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.excursion import Excursion
from app.models.favorite import Favorite
from app.models.guide import Guide
from app.models.organization import Organization
from app.models.user import User
from app.schemas.favorite import FavoriteRead
from app.schemas.pagination import Page

router = APIRouter(prefix="/favorites", tags=["Favorites"])


async def _ensure_visible_excursion(excursion_id: int, db: AsyncSession) -> None:
    ok = await db.scalar(
        select(Excursion.id)
        .join(Organization, Excursion.organization_id == Organization.id)
        .join(Guide, Excursion.guide_id == Guide.id)
        .where(
            Excursion.id == excursion_id,
            Excursion.status == "published",
            Organization.is_active.is_(True),
            Organization.deleted_at.is_(None),
            Guide.is_published.is_(True),
        )
    )
    if ok is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Экскурсия не найдена")


@router.get("", response_model=Page[FavoriteRead])
async def list_my_favorites(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    total = await db.scalar(
        select(func.count()).select_from(Favorite).where(Favorite.user_id == current_user.id)
    ) or 0

    rows = (await db.execute(
        select(Favorite)
        .where(Favorite.user_id == current_user.id)
        .order_by(Favorite.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )).scalars().all()

    return Page[FavoriteRead](
        items=rows,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total else 0,
    )


@router.post("/{excursion_id}", status_code=status.HTTP_201_CREATED)
async def add_favorite(
    excursion_id: int,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _ensure_visible_excursion(excursion_id, db)

    existing = await db.scalar(
        select(Favorite).where(
            Favorite.user_id == current_user.id,
            Favorite.excursion_id == excursion_id,
        )
    )
    if existing is not None:
        # Идемпотентно: не 409, а 200
        response.status_code = status.HTTP_200_OK
        return {"status": "already_favorited"}

    db.add(Favorite(user_id=current_user.id, excursion_id=excursion_id))
    await db.commit()
    return {"status": "added"}


@router.delete("/{excursion_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_favorite(
    excursion_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await db.execute(
        delete(Favorite).where(
            Favorite.user_id == current_user.id,
            Favorite.excursion_id == excursion_id,
        )
    )
    await db.commit()


@router.get("/{excursion_id}/is-favorite")
async def is_favorite(
    excursion_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    exists = await db.scalar(
        select(Favorite.user_id).where(
            Favorite.user_id == current_user.id,
            Favorite.excursion_id == excursion_id,
        )
    )
    return {"is_favorite": exists is not None}