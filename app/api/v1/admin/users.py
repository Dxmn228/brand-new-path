from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin
from app.db.session import get_db
from app.models.user import User
from app.schemas.admin import AdminUserRead
from app.schemas.pagination import Page

router = APIRouter(prefix="/admin/users", tags=["Admin: Users"])

@router.get("", response_model=Page[AdminUserRead])
async def list_users(
    q: str | None = Query(None, description="Поиск по имени или email"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(User)
    if q:
        q_clean = f"%{q}%"
        stmt = stmt.where(or_(
            User.full_name.ilike(q_clean), 
            User.email.ilike(q_clean)
        ))

    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = (await db.execute(
        stmt.order_by(User.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )).scalars().all()

    return Page[AdminUserRead](
        items=rows, total=total, page=page, page_size=page_size,
        pages=(total + page_size - 1) // page_size if total else 0
    )

@router.patch("/{user_id}/block")
async def block_user(
    user_id: int, 
    _admin: User = Depends(get_current_admin), 
    db: AsyncSession = Depends(get_db)
):
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(404, "Пользователь не найден")
    user.is_active = False
    await db.commit()
    return {"status": "blocked"}

@router.patch("/{user_id}/unblock")
async def unblock_user(
    user_id: int, 
    _admin: User = Depends(get_current_admin), 
    db: AsyncSession = Depends(get_db)
):
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(404, "Пользователь не найден")
    user.is_active = True
    await db.commit()
    return {"status": "active"}