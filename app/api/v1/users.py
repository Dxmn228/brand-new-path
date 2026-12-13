from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.security import verify_password
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import AccountDeleteRequest, UserRead, UserUpdate

from datetime import datetime, timezone
from sqlalchemy import update
from app.models.session import Session
from app.services.account_profile import update_account_profile

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserRead)
async def get_my_profile(current_user: User = Depends(get_current_user)):
    """Вернуть данные текущего пользователя."""
    return current_user


@router.patch("/me", response_model=UserRead)
async def update_my_profile(
    data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await update_account_profile(db, current_user, data)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_account(
    data: AccountDeleteRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Soft-delete аккаунта пользователя."""
    if not verify_password(data.password, current_user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Неверный пароль")

    now = datetime.now(timezone.utc)

    current_user.email = f"deleted-{current_user.id}@deleted.local"
    current_user.phone = f"+7{current_user.id:010d}"
    current_user.is_active = False
    current_user.deleted_at = now

    await db.execute(
        update(Session)
        .where(Session.user_id == current_user.id, Session.revoked_at.is_(None))
        .values(revoked_at=now)
    )

    await db.commit()
