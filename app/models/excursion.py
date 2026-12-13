from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from sqlalchemy import (
    BigInteger, Integer, LargeBinary, SmallInteger, String, Text, Boolean,
    DateTime, Numeric, ForeignKey, Computed, CheckConstraint, Identity, UniqueConstraint, func, text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.guide import Guide
    from app.models.organization import Organization
    from app.models.theme import Theme


class ExcursionPhoto(Base):
    __tablename__ = "excursion_photos"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    excursion_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("excursions.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    url: Mapped[str] = mapped_column(Text, nullable=False)
    image_data: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    image_content_type: Mapped[str | None] = mapped_column(String(32), deferred=True)
    position: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="0")
    is_cover: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")


class ExcursionTheme(Base):
    __tablename__ = "excursion_themes"

    excursion_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("excursions.id", ondelete="CASCADE"), primary_key=True
    )
    theme_id: Mapped[int] = mapped_column(
        SmallInteger, ForeignKey("themes.id", ondelete="CASCADE"), primary_key=True
    )


class ExcursionPlanTemplate(Base):
    __tablename__ = "excursion_plan_templates"
    __table_args__ = (
        CheckConstraint("duration_minutes > 0", name="excursion_plan_templates_duration_minutes_check"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(always=True), primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    duration_minutes: Mapped[int | None] = mapped_column(Integer)
    steps: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default="true")


class Excursion(Base):
    __tablename__ = "excursions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    organization_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    guide_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("guides.id"), nullable=False, index=True
    )
    plan_template_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("excursion_plan_templates.id", ondelete="SET NULL"),
        nullable=True,
    )

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str | None] = mapped_column(String(100), unique=True, deferred=True)
    travel_mode: Mapped[str] = mapped_column(String(4), nullable=False, server_default="foot", deferred=True)
    route_url: Mapped[str | None] = mapped_column(String(2048))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    program: Mapped[str | None] = mapped_column(Text, nullable=True)

    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    max_participants: Mapped[int] = mapped_column(SmallInteger, nullable=False)

    meeting_point_address: Mapped[str] = mapped_column(Text, nullable=False)
    meeting_point_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    meeting_lat: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    meeting_lng: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)

    rating_avg: Mapped[Decimal] = mapped_column(Numeric(3, 2), nullable=False, server_default="0")
    reviews_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    search_vector: Mapped[str | None] = mapped_column(
        TSVECTOR,
        Computed(
            "to_tsvector('russian', "
            "coalesce(title::text, '') || ' ' || coalesce(description, ''))",
            persisted=True,
        ),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(String(12), nullable=False, server_default="draft")
    is_blocked: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    rejection_reason: Mapped[str | None] = mapped_column(String(1000), deferred=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    guide: Mapped["Guide"] = relationship(lazy="selectin")
    organization: Mapped["Organization"] = relationship(lazy="selectin")
    photos: Mapped[list[ExcursionPhoto]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ExcursionPhoto.position",
        lazy="selectin",
    )
    themes: Mapped[list["Theme"]] = relationship(
        secondary="excursion_themes",
        lazy="selectin",
    )
    @property
    def loaded_slug(self) -> str | None:
        return self.__dict__.get("slug")

    @property
    def loaded_travel_mode(self) -> str:
        return self.__dict__.get("travel_mode", "foot")


    @property
    def cover_url(self) -> str | None:
        for p in self.photos:
            if p.is_cover:
                return p.url
        return None

class RoutePoint(Base):
    __tablename__ = "route_points"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    excursion_id: Mapped[int] = mapped_column(ForeignKey("excursions.id", ondelete="CASCADE"))
    place_id: Mapped[int | None] = mapped_column(ForeignKey("places.id", ondelete="SET NULL"))
    position: Mapped[int] = mapped_column(SmallInteger)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    lat: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    lng: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))

class ExcursionSession(Base):
    __tablename__ = "excursion_sessions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    excursion_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("excursions.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    seats_total: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, server_default="open")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    excursion: Mapped["Excursion"] = relationship(lazy="selectin")
    
    __table_args__ = (
        UniqueConstraint(
            "excursion_id", "starts_at",
            name="excursion_sessions_excursion_id_starts_at_key",
        ),
    )
