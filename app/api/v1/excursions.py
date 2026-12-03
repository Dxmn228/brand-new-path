from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.excursion import Excursion
from app.models.organization import Organization
from app.schemas.excursion import ExcursionRead

router = APIRouter(prefix="/excursions", tags=["Excursions"])


@router.get("/{excursion_id}", response_model=ExcursionRead)
async def get_public_excursion(
    excursion_id: int,
    db: AsyncSession = Depends(get_db),
):
    excursion = await db.scalar(
        select(Excursion)
        .join(Organization, Excursion.organization_id == Organization.id)
        .where(
            Excursion.id == excursion_id,
            Excursion.status == "published",
            Organization.is_active.is_(True),
            Organization.deleted_at.is_(None),
        )
    )
    if excursion is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Экскурсия не найдена")
    return excursion