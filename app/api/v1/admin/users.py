from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin
from app.core.security import hash_password
from app.db.session import get_db
from app.models.user import User
from app.schemas.admin import AdminUserRead
from app.schemas.auth import UserRegister
from app.schemas.pagination import Page

router = APIRouter(prefix="/admin/users", tags=["Admin: Users"])


@router.post("/administrators", response_model=AdminUserRead, status_code=status.HTTP_201_CREATED)
async def create_administrator(
    data: UserRegister,
    _admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    name = data.full_name.strip()
    if not name:
        raise HTTPException(422, "Укажите имя администратора.")
    if len(data.password.encode("utf-8")) > 72:
        raise HTTPException(422, "Пароль слишком длинный. Допустимо до 72 байт в UTF-8.")

    user = User(
        full_name=name,
        email=data.email,
        phone=data.phone,
        password_hash=hash_password(data.password),
        is_admin=True,
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        if getattr(error.orig, "sqlstate", None) == "23505":
            raise HTTPException(409, "Email или телефон уже занят. Проверьте список пользователей.") from error
        raise
    return user


@router.patch("/{user_id}/promote", response_model=AdminUserRead)
async def promote_user(
    user_id: int = Path(gt=0),
    _admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id, with_for_update=True)
    if not user or user.deleted_at is not None:
        raise HTTPException(404, "Пользователь не найден.")
    if not user.is_active:
        raise HTTPException(409, "Сначала разблокируйте пользователя.")
    user.is_admin = True
    await db.commit()
    return user


@router.get("", response_model=Page[AdminUserRead])
async def list_users(
    q: str | None = Query(None, max_length=254, description="Поиск по имени или email"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(User)
    if q and (term := q.strip()):
        stmt = stmt.where(or_(
            User.full_name.icontains(term, autoescape=True),
            User.email.icontains(term, autoescape=True),
        ))

    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = (await db.execute(
        stmt.order_by(User.created_at.desc(), User.id.desc())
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


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: int = Path(gt=0),
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    if user_id == admin.id:
        raise HTTPException(409, "Нельзя удалить собственный аккаунт администратора.")

    try:
        deleted_id = await db.scalar(
            delete(User).where(User.id == user_id, User.is_admin.is_(False)).returning(User.id)
        )
        if deleted_id is None:
            if await db.scalar(select(User.id).where(User.id == user_id)) is None:
                raise HTTPException(404, "Пользователь не найден.")
            raise HTTPException(409, "Аккаунт администратора защищён от удаления.")
        await db.commit()
    except DBAPIError as error:
        await db.rollback()
        sqlstate = getattr(error.orig, "sqlstate", None)
        if sqlstate in {"23001", "23503"}:
            raise HTTPException(
                409,
                "С аккаунтом связаны записи, например бронирования или отзывы. "
                "Для ограничения доступа заблокируйте аккаунт.",
            ) from error
        if sqlstate == "42501":
            raise HTTPException(503, "В базе данных ещё не выданы права на удаление пользователей.") from error
        raise
