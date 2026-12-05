from typing import Literal

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import cast, exists, func, nullslast, or_, select
from sqlalchemy.dialects.postgresql import REGCONFIG
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.excursion import Excursion, ExcursionSession
from app.models.guide import Guide
from app.models.organization import Organization
from app.models.theme import Theme
from app.models.booking import Booking
from app.schemas.excursion import ExcursionRead, ExcursionShort, SessionPublic
from app.schemas.pagination import Page

SortBy = Literal[
    "relevance", "new",
    "price_asc", "price_desc",
    "rating_asc", "rating_desc",
    "title_asc", "title_desc",
]

router = APIRouter(prefix="/excursions", tags=["Excursions"])


def _escape_like(s: str) -> str:
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _dt_utc(d: date, *, end_of_day: bool = False) -> datetime:
    """date → UTC-полночь (или полночь следующего дня для 'до')."""
    if end_of_day:
        return datetime.combine(d + timedelta(days=1), time.min, tzinfo=timezone.utc)
    return datetime.combine(d, time.min, tzinfo=timezone.utc)

def _build_order_by(sort_by: str, tsq):
    """Возвращает кортеж ORDER BY. Все режимы заканчиваются стабильным tiebreaker'ом."""
    if sort_by == "relevance":
        if tsq is None:
            return (nullslast(Excursion.published_at.desc()), Excursion.id.desc())
        return (
            func.ts_rank_cd(Excursion.search_vector, tsq).desc(),
            Excursion.rating_avg.desc(),
            Excursion.id.desc(),
        )
    if sort_by == "new":
        return (nullslast(Excursion.published_at.desc()), Excursion.id.desc())
    if sort_by == "price_asc":
        return (Excursion.price.asc(), Excursion.id.desc())
    if sort_by == "price_desc":
        return (Excursion.price.desc(), Excursion.id.desc())
    if sort_by == "rating_asc":
        return (
            Excursion.rating_avg.asc(),
            Excursion.reviews_count.desc(),
            Excursion.id.desc(),
        )
    if sort_by == "rating_desc":
        return (
            Excursion.rating_avg.desc(),
            Excursion.reviews_count.desc(),
            Excursion.id.desc(),
        )
    if sort_by == "title_asc":
        return (func.lower(Excursion.title).asc(), Excursion.id.desc())
    if sort_by == "title_desc":
        return (func.lower(Excursion.title).desc(), Excursion.id.desc())
    return (Excursion.id.desc(),)

@router.get("", response_model=Page[ExcursionShort])
async def search_catalog(
    q: str | None = Query(default=None, max_length=200,
                         description="Поиск по названию, описанию и адресу встречи"),
    # дата: «есть открытая сессия в диапазоне»
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    # цена, ₽
    price_min: Decimal | None = Query(default=None, ge=0),
    price_max: Decimal | None = Query(default=None, ge=0),
    # продолжительность, минуты
    duration_min: int | None = Query(default=None, ge=1),
    duration_max: int | None = Query(default=None, ge=1),
    # рейтинг, 0..5
    rating_min: Decimal | None = Query(default=None, ge=0, le=5),
    # тематика (slug, любая из перечисленных)
    theme_slugs: list[str] = Query(default=[]),
    # сортировка
    sort_by: SortBy = Query(
        default="relevance",
        description=(
            "Сортировка. relevance — релевантность поиска (если задан q), "
            "иначе новые; new — по дате публикации; "
            "price_asc / price_desc; rating_asc / rating_desc; title_asc / title_desc"
        ),
    ),
    # пагинация
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    # --- валидация диапазонов ---
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "date_from > date_to")
    if price_min is not None and price_max is not None and price_min > price_max:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "price_min > price_max")
    if duration_min is not None and duration_max is not None and duration_min > duration_max:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "duration_min > duration_max")

    # --- базовые условия видимости ---
    conditions = [
        Excursion.status == "published",
        Organization.is_active.is_(True),
        Organization.deleted_at.is_(None),
        Guide.is_published.is_(True),
    ]

    # --- текстовый поиск ---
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

    # --- фильтр по дате: EXISTS (excursion_sessions open в диапазоне) ---
    if date_from or date_to:
        session_conds = [
            ExcursionSession.excursion_id == Excursion.id,
            ExcursionSession.status == "open",
        ]
        if date_from:
            session_conds.append(ExcursionSession.starts_at >= _dt_utc(date_from))
        if date_to:
            session_conds.append(
                ExcursionSession.starts_at < _dt_utc(date_to, end_of_day=True)
            )
        conditions.append(exists().where(*session_conds))

    # --- цена ---
    if price_min is not None:
        conditions.append(Excursion.price >= price_min)
    if price_max is not None:
        conditions.append(Excursion.price <= price_max)

    # --- продолжительность ---
    if duration_min is not None:
        conditions.append(Excursion.duration_minutes >= duration_min)
    if duration_max is not None:
        conditions.append(Excursion.duration_minutes <= duration_max)

    # --- рейтинг ---
    if rating_min is not None:
        conditions.append(Excursion.rating_avg >= rating_min)

    # --- тематика (любая из перечисленных) ---
    if theme_slugs:
        conditions.append(Excursion.themes.any(Theme.slug.in_(theme_slugs)))

    # --- total ---
    total = await db.scalar(
        select(func.count())
        .select_from(Excursion)
        .join(Organization, Excursion.organization_id == Organization.id)
        .join(Guide, Excursion.guide_id == Guide.id)
        .where(*conditions)
    ) or 0

    # --- сортировка ---
    order_by = _build_order_by(sort_by, tsq)

    rows = (await db.execute(
        select(Excursion)
        .join(Organization, Excursion.organization_id == Organization.id)
        .join(Guide, Excursion.guide_id == Guide.id)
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


@router.get("/{excursion_id}/sessions", response_model=list[SessionPublic])
async def list_excursion_sessions(
    excursion_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Открытые будущие сессии опубликованной экскурсии."""
    visible = await db.scalar(
        select(Excursion.id)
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
    if visible is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Экскурсия не найдена")

    now = datetime.now(timezone.utc)
    occupied = (
        func.coalesce(
            func.sum(Booking.seats).filter(
                Booking.status.in_(("pending", "confirmed"))
            ),
            0,
        )
    ).label("occupied")

    rows = (await db.execute(
        select(ExcursionSession, occupied)
        .outerjoin(Booking, Booking.session_id == ExcursionSession.id)
        .where(
            ExcursionSession.excursion_id == excursion_id,
            ExcursionSession.status == "open",
            ExcursionSession.starts_at > now,
        )
        .group_by(ExcursionSession.id)
        .order_by(ExcursionSession.starts_at)
    )).all()

    return [
        SessionPublic(
            id=s.id,
            starts_at=s.starts_at,
            seats_total=s.seats_total,
            seats_left=s.seats_total - int(occ),
            status=s.status,
        )
        for s, occ in rows
    ]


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