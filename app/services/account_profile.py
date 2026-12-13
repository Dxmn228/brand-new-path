from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.security import hash_password, verify_password
from app.models.organization import Organization
from app.models.user import User
from app.schemas.auth import OrganizationUpdate, UserUpdate


async def update_account_profile(
    db: AsyncSession,
    account: User | Organization,
    data: UserUpdate | OrganizationUpdate,
) -> User | Organization:
    changes = data.model_dump(
        exclude_none=True, exclude={"current_password", "password", "password_confirm"},
    )
    if not changes and data.password is None:
        return account
    if not data.current_password:
        raise HTTPException(400, "Введите текущий пароль.")

    account = await db.get(type(account), account.id, populate_existing=True, with_for_update={"key_share": True})
    if account is None or not account.is_active or account.deleted_at is not None:
        raise HTTPException(401, "Учетная запись недоступна.")
    if not await run_in_threadpool(verify_password, data.current_password, account.password_hash):
        raise HTTPException(400, "Неверный текущий пароль.")

    if data.password is not None:
        changes["password_hash"] = await run_in_threadpool(hash_password, data.password)
    for field, value in changes.items():
        setattr(account, field, value)
    try:
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        if getattr(error.orig, "sqlstate", None) == "23505":
            raise HTTPException(409, "Этот e-mail или номер телефона уже используется.") from error
        raise
    await db.refresh(account)
    return account
