from sqlalchemy import ColumnElement, and_, or_, select

from app.models.excursion import Excursion, RoutePoint
from app.models.place import Place
from app.models.organization import Organization
from app.models.guide import Guide


def visible_excursion_filters() -> list[ColumnElement[bool]]:
    return [
        Excursion.status == "published",
        Excursion.is_blocked.is_(False),
        Organization.is_active.is_(True),
        Organization.deleted_at.is_(None),
        Guide.is_published.is_(True),
    ]


def published_place_excursions():
    return (
        select(Excursion.id, Excursion.title)
        .join_from(Excursion, Organization, Organization.id == Excursion.organization_id)
        .join_from(Excursion, Guide, Guide.id == Excursion.guide_id)
        .where(
            *visible_excursion_filters(),
            or_(
                Excursion.id == Place.excursion_id,
                select(RoutePoint.id).where(
                    RoutePoint.excursion_id == Excursion.id, RoutePoint.place_id == Place.id,
                ).correlate(Excursion, Place).exists(),
            ),
        )
        .correlate(Place)
    )


def public_place_filter():
    return and_(
        Place.is_proposed.is_(False),
        or_(
            Place.excursion_id.is_(None) & Place.submission_position.is_(None),
            published_place_excursions().exists(),
        ),
    )
