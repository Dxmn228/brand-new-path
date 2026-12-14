from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Any, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import Select, cast, exists, func, nullslast, or_, select, text
from sqlalchemy.dialects.postgresql import REGCONFIG
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import undefer

from app.api.v1.shared import visible_excursion_filters
from app.db.session import get_db
from app.models.booking import Booking
from app.models.excursion import Excursion, ExcursionSession, RoutePoint
from app.models.guide import Guide
from app.models.organization import Organization
from app.models.place import Place
from app.models.theme import Theme
from app.schemas.excursion import ExcursionRead, ExcursionShort, RoutePointRead, SessionPublic
from app.schemas.pagination import Page
from app.schemas.place import PlacePreview

router = APIRouter(prefix="/excursions", tags=["Excursions"])
MOSCOW = ZoneInfo("Europe/Moscow")

SortBy = Literal[
    "relevance", "new",
    "price_asc", "price_desc",
    "rating_asc", "rating_desc",
    "title_asc", "title_desc",
]


def _escape_like(s: str) -> str:
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def _catalog_columns(db: AsyncSession) -> set[tuple[str, str]]:
    rows = await db.execute(text("""
        SELECT table_name, column_name
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND ((table_name = 'excursions' AND column_name IN ('slug', 'travel_mode'))
            OR (table_name = 'places' AND column_name = 'excursion_id')
            OR (table_name = 'route_points' AND column_name = 'place_id'))
    """))
    return set(rows.tuples())


def _moscow_midnight(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=MOSCOW)


def _build_order_by(sort_by: str, tsq: Any | None):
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
        return (Excursion.rating_avg.asc(), Excursion.reviews_count.desc(), Excursion.id.desc())
    if sort_by == "rating_desc":
        return (Excursion.rating_avg.desc(), Excursion.reviews_count.desc(), Excursion.id.desc())
    if sort_by == "title_asc":
        return (func.lower(Excursion.title).asc(), Excursion.id.desc())
    if sort_by == "title_desc":
        return (func.lower(Excursion.title).desc(), Excursion.id.desc())
    return (Excursion.id.desc(),)


def _validate_ranges(
    date_from: date | None, date_to: date | None,
    price_min: Decimal | None, price_max: Decimal | None,
    duration_min: int | None, duration_max: int | None,
):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "date_from > date_to")
    if price_min is not None and price_max is not None and price_min > price_max:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "price_min > price_max")
    if duration_min is not None and duration_max is not None and duration_min > duration_max:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "duration_min > duration_max")


def _build_catalog_query(
    q: str | None,
    title_only: bool,
    date_from: date | None, date_to: date | None,
    price_min: Decimal | None, price_max: Decimal | None,
    duration_min: int | None, duration_max: int | None,
    rating_min: Decimal | None,
    theme_slugs: list[str],
) -> tuple[Select, Any | None]:
    conditions = visible_excursion_filters()
    
    cleaned = (q or "").strip()
    tsq = None
    if cleaned:
        like = f"%{_escape_like(cleaned)}%"
        title_match = Excursion.title.ilike(like, escape="\\")
        if title_only:
            conditions.append(title_match)
        else:
            tsq = func.websearch_to_tsquery(cast("russian", REGCONFIG), cleaned)
            conditions.append(or_(
                Excursion.search_vector.op("@@")(tsq),
                title_match,
                Excursion.description.ilike(like, escape="\\"),
                Excursion.meeting_point_address.ilike(like, escape="\\"),
            ))

    if date_from or date_to:
        occupied = (
            select(func.coalesce(func.sum(Booking.seats), 0))
            .where(
                Booking.session_id == ExcursionSession.id,
                Booking.status.in_(("pending", "confirmed")),
            )
            .scalar_subquery()
        )
        session_conds = [
            ExcursionSession.excursion_id == Excursion.id,
            ExcursionSession.status == "open",
            ExcursionSession.starts_at > func.now(),
            ExcursionSession.seats_total > occupied,
        ]
        if date_from:
            session_conds.append(ExcursionSession.starts_at >= _moscow_midnight(date_from))
        if date_to and date_to < date.max:
            session_conds.append(ExcursionSession.starts_at < _moscow_midnight(date_to + timedelta(days=1)))
        conditions.append(exists().where(*session_conds))

    if price_min is not None:
        conditions.append(Excursion.price >= price_min)
    if price_max is not None:
        conditions.append(Excursion.price <= price_max)
    if duration_min is not None:
        conditions.append(Excursion.duration_minutes >= duration_min)
    if duration_max is not None:
        conditions.append(Excursion.duration_minutes <= duration_max)
    if rating_min is not None:
        conditions.append(Excursion.rating_avg >= rating_min)
    if theme_slugs:
        conditions.append(Excursion.themes.any(Theme.slug.in_(theme_slugs)))

    stmt = (
        select(Excursion)
        .join(Organization, Excursion.organization_id == Organization.id)
        .join(Guide, Excursion.guide_id == Guide.id)
        .where(*conditions)
    )
    return stmt, tsq


@router.get("", response_model=Page[ExcursionShort])
async def search_catalog(
    q: str | None = Query(default=None, max_length=200),
    title_only: bool = Query(default=False),
    slug: list[str] = Query(default=[], max_length=20),
    date_from: date | None = Query(default=None, ge=date(2, 1, 1)),
    date_to: date | None = Query(default=None, ge=date(2, 1, 1), le=date(9999, 12, 30)),
    price_min: Decimal | None = Query(default=None, ge=0, le=Decimal("99999999.99"), multiple_of=Decimal("0.01")),
    price_max: Decimal | None = Query(default=None, ge=0, le=Decimal("99999999.99"), multiple_of=Decimal("0.01")),
    duration_min: int | None = Query(default=None, ge=1, le=2147483647),
    duration_max: int | None = Query(default=None, ge=1, le=2147483647),
    rating_min: Decimal | None = Query(default=None, ge=0, le=5),
    theme_slugs: list[str] = Query(default=[]),
    sort_by: SortBy = Query(default="relevance"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    _validate_ranges(date_from, date_to, price_min, price_max, duration_min, duration_max)

    base_stmt, tsq = _build_catalog_query(
        q, title_only, date_from, date_to, price_min, price_max,
        duration_min, duration_max, rating_min, theme_slugs
    )

    has_slug = ("excursions", "slug") in await _catalog_columns(db)
    if slug:
        base_stmt = base_stmt.where(Excursion.slug.in_(slug) if has_slug else False)

    count_stmt = base_stmt.with_only_columns(Excursion.id, maintain_column_froms=True)
    total = await db.scalar(select(func.count()).select_from(count_stmt.subquery())) or 0

    order_by = _build_order_by(sort_by, tsq)
    
    stmt = (
        base_stmt
        .order_by(*order_by)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    if has_slug:
        stmt = stmt.options(undefer(Excursion.slug))

    rows = (await db.execute(stmt)).scalars().all()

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
    visible = await db.scalar(
        select(Excursion.id)
        .join(Organization, Excursion.organization_id == Organization.id)
        .join(Guide, Excursion.guide_id == Guide.id)
        .where(
            Excursion.id == excursion_id,
            *visible_excursion_filters(),
        )
    )
    if visible is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Экскурсия не найдена")

    now = datetime.now(timezone.utc)
    occupied = (
        func.coalesce(
            func.sum(Booking.seats).filter(Booking.status.in_(("pending", "confirmed"))),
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
    columns = await _catalog_columns(db)
    options = [
        undefer(column) for column in (Excursion.slug, Excursion.travel_mode)
        if ("excursions", column.key) in columns
    ]
    excursion = await db.scalar(
        select(Excursion)
        .options(*options)
        .join(Organization, Excursion.organization_id == Organization.id)
        .join(Guide, Excursion.guide_id == Guide.id)
        .where(
            Excursion.id == excursion_id,
            *visible_excursion_filters(),
        )
    )
    if excursion is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Экскурсия не найдена")
    result = ExcursionRead.model_validate(excursion)
    if ("places", "excursion_id") in columns:
        places = await db.execute(
            select(Place.id, Place.slug, Place.title, Place.photo_url, Place.latitude, Place.longitude)
            .where(Place.excursion_id == excursion_id, Place.is_proposed.is_(False))
            .order_by(Place.submission_position, Place.id)
        )
        result.places = [PlacePreview.model_validate(place) for place in places.mappings()]

    if ("route_points", "place_id") not in columns:
        return result

    points = await db.execute(
        select(RoutePoint, Place.slug, Place.title, Place.address, Place.photo_url, Place.latitude, Place.longitude)
        .outerjoin(
            Place,
            Place.id == RoutePoint.place_id,
        )
        .where(RoutePoint.excursion_id == excursion_id)
        .order_by(RoutePoint.position, RoutePoint.id)
    )
    result.route_points = [
        RoutePointRead(
            id=point.id, title=title or point.title, description=point.description,
            latitude=lat if lat is not None else float(point.lat),
            longitude=lng if lng is not None else float(point.lng),
            address=address, photo_url=photo_url, place_slug=point_slug,
        )
        for point, point_slug, title, address, photo_url, lat, lng in points
        if (lat is not None and lng is not None) or (point.lat is not None and point.lng is not None)
    ]
    return result
