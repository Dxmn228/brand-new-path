from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin
from app.db.session import get_db
from app.models.organization import Organization
from app.models.user import User
from app.schemas.admin import AdminOrganizationRead
from app.schemas.pagination import Page

router = APIRouter(prefix="/admin/organizations", tags=["Admin: Organizations"])


@router.get("", response_model=Page[AdminOrganizationRead])
async def list_organizations(
    q: str | None = Query(None, max_length=254, description="Поиск по названию или email"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Organization)
    if q and (term := q.strip()):
        stmt = stmt.where(or_(
            Organization.name.icontains(term, autoescape=True),
            Organization.email.icontains(term, autoescape=True),
        ))

    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    organizations = (await db.scalars(
        stmt.order_by(Organization.created_at.desc(), Organization.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )).all()
    return Page[AdminOrganizationRead](
        items=organizations, total=total, page=page, page_size=page_size,
        pages=(total + page_size - 1) // page_size,
    )


@router.patch("/{organization_id}/{action}", response_model=AdminOrganizationRead)
async def change_organization_status(
    organization_id: int,
    action: Literal["block", "unblock"],
    _admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    organization = await db.get(Organization, organization_id, with_for_update=True)
    if organization is None or organization.deleted_at is not None:
        raise HTTPException(404, "Организация не найдена.")
    organization.is_active = action == "unblock"
    await db.commit()
    await db.refresh(organization)
    return organization
