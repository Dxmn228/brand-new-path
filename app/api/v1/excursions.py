from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import cast, func, nullslast, or_, select
from sqlalchemy.dialects.postgresql import REGCONFIG
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.excursion import Excursion
from app.models.guide import Guide
from app.models.organization import Organization
from app.schemas.excursion import ExcursionRead, ExcursionShort
from app.schemas.pagination import Page

router = APIRouter(prefix="/excursions", tags=["Excursions"])


def _escape_like(s: str) -> str:
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@router.get("", response_model=Page[ExcursionShort])
async def search_catalog(
    q: str | None = Query(
        default=None, max_length=200,
        description="Поиск по названию, описанию и адресу встречи",
    ),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Каталог опубликованных экскурсий с текстовым поиском."""
    conditions = [
        Excursion.status == "published",
        Organization.is_active.is_(True),
        Organization.deleted_at.is_(None),
        Guide.is_published.is_(True),
    ]

    cleaned = (q or "").strip()
    tsq = None
    if cleaned:
        tsq = func.websearch_to_tsquery(cast("russian", REGCONFIG), cleaned)
        like = f"%{_escape_like(cleaned)}%"
        conditions.append(or_(
            Excursion.search_vector.op("@@")(tsq),
            Excursion.title.ilike(like, escape="\\"),
            Excursion.description.ilike(like, escape="\\"),
            Excursion.meeting_point_address.ilike(like, escape="\\"),
        ))

    base_join = (
        select(Excursion)
        .join(Organization, Excursion.organization_id == Organization.id)
        .join(Guide, Excursion.guide_id == Guide.id)
    )

    total = await db.scalar(
        select(func.count())
        .select_from(Excursion)
        .join(Organization, Excursion.organization_id == Organization.id)
        .join(Guide, Excursion.guide_id == Guide.id)
        .where(*conditions)
    ) or 0

    if tsq is not None:
        order_by = (
            func.ts_rank_cd(Excursion.search_vector, tsq).desc(),
            Excursion.rating_avg.desc(),
            Excursion.id.desc(),
        )
    else:
        order_by = (nullslast(Excursion.published_at.desc()), Excursion.id.desc())

    rows = (await db.execute(
        base_join
        .where(*conditions)
        .order_by(*order_by)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )).scalars().all()

    return Page[ExcursionShort](
        items=rows,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total else 0,
    )


@router.get("/{excursion_id}", response_model=ExcursionRead)
async def get_public_excursion(
    excursion_id: int,
    db: AsyncSession = Depends(get_db),
):
    excursion = await db.scalar(
        select(Excursion)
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
    if excursion is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Экскурсия не найдена")
    return excursion