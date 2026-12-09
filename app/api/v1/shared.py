from sqlalchemy import ColumnElement

from app.models.excursion import Excursion
from app.models.organization import Organization
from app.models.guide import Guide


def visible_excursion_filters() -> list[ColumnElement[bool]]:
    return [
        Excursion.status == "published",
        Organization.is_active.is_(True),
        Organization.deleted_at.is_(None),
        Guide.is_published.is_(True),
    ]