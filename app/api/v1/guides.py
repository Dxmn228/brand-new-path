from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_organization
from app.db.session import get_db
from app.models.guide import Guide
from app.models.organization import Organization
from app.schemas.guide import GuideCreate, GuideRead

router = APIRouter(prefix="/organizations/guides", tags=["Guides"])


@router.get("", response_model=list[GuideRead])
async def list_my_guides(
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(
        select(Guide).where(Guide.organization_id == current_org.id).order_by(Guide.id)
    )).scalars().all()
    return rows


@router.post("", response_model=GuideRead, status_code=status.HTTP_201_CREATED)
async def create_guide(
    data: GuideCreate,
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    guide = Guide(organization_id=current_org.id, **data.model_dump())
    db.add(guide)
    await db.commit()
    await db.refresh(guide)
    return guide