from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_organization
from app.core.security import verify_password
from app.db.session import get_db
from app.models.organization import Organization
from app.schemas.auth import (
    AccountDeleteRequest, OrganizationRead, OrganizationUpdate
)

from datetime import datetime, timezone
from sqlalchemy import update
from app.models.session import Session
from app.services.account_profile import update_account_profile

router = APIRouter(prefix="/organizations", tags=["Organizations"])


@router.get("/me", response_model=OrganizationRead)
async def get_my_organization(current_org: Organization = Depends(get_current_organization)):
    """Вернуть данные текущей организации."""
    return current_org


@router.patch("/me", response_model=OrganizationRead)
async def update_my_organization(
    data: OrganizationUpdate,
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    return await update_account_profile(db, current_org, data)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_organization(
    data: AccountDeleteRequest,
    current_org: Organization = Depends(get_current_organization),
    db: AsyncSession = Depends(get_db),
):
    """Soft-delete аккаунта организации."""
    if not verify_password(data.password, current_org.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Неверный пароль")

    now = datetime.now(timezone.utc)

    current_org.email = f"deleted-{current_org.id}@deleted.local"
    current_org.phone = f"+7{current_org.id:010d}"
    current_org.is_active = False
    current_org.deleted_at = now

    await db.execute(
        update(Session)
        .where(
            Session.organization_id == current_org.id,
            Session.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )

    await db.commit()