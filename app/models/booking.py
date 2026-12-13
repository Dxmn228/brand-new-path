from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID
from sqlalchemy import (
    BigInteger, SmallInteger, String, Text, Numeric, Uuid,
    DateTime, ForeignKey, CheckConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.excursion import ExcursionSession
    from app.models.review import Review
    from app.models.user import User


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False, index=True,
    )
    session_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("excursion_sessions.id", ondelete="RESTRICT"),
        nullable=False, index=True,
    )
    seats: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    total_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, server_default="pending")
    payment_status: Mapped[str] = mapped_column(String(10), nullable=False, server_default="unpaid")
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    
    order_type: Mapped[str] = mapped_column(String(10), default="quick", server_default="quick", nullable=False)
    checkout_id: Mapped[UUID | None] = mapped_column(Uuid, deferred=True)

    user: Mapped["User"] = relationship(lazy="raise")
    session: Mapped["ExcursionSession"] = relationship(lazy="selectin")
    
    review: Mapped["Review | None"] = relationship(
        back_populates="booking",
        uselist=False,
        lazy="selectin",
    )

    @property
    def excursion(self):
        return self.session.excursion if self.session else None

    @property
    def ended_at(self) -> datetime | None:
        """Момент окончания экскурсии. None, если сессия не загружена."""
        if self.session is None or self.session.excursion is None:
            return None
        return self.session.starts_at + timedelta(
            minutes=self.session.excursion.duration_minutes
        )

    @property
    def can_review(self) -> bool:
        """Можно ли оставить отзыв по этой брони."""
        if self.review is not None:
            return False
        if self.status not in ("confirmed", "completed"):
            return False
        if self.session is None or self.session.status == "cancelled":
            return False
        ends = self.ended_at
        if ends is None:
            return False
        return ends <= datetime.now(timezone.utc)

    __table_args__ = (
        CheckConstraint("seats > 0", name="bookings_seats_check"),
        CheckConstraint("total_price >= 0", name="bookings_total_price_check"),
        CheckConstraint(
            "status IN ('pending','confirmed','cancelled','completed')",
            name="bookings_status_check",
        ),
        CheckConstraint(
            "payment_status IN ('unpaid','paid','refunded')",
            name="bookings_payment_status_check",
        ),
    )
