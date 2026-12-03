from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.theme import Theme
from app.schemas.excursion import ThemeRead

router = APIRouter(prefix="/themes", tags=["Themes"])


@router.get("", response_model=list[ThemeRead])
async def list_themes(db: AsyncSession = Depends(get_db)):
    return (await db.execute(select(Theme).order_by(Theme.name))).scalars().all()