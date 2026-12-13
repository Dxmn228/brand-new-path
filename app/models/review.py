from datetime import datetime
from typing import TYPE_CHECKING
from sqlalchemy import (
    BigInteger, SmallInteger, Text, DateTime, ForeignKey, CheckConstraint, Boolean, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.booking import Booking
    from app.models.excursion import Excursion
    from app.models.user import User


class Review(Base):
    __tablename__ = "reviews"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    booking_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("bookings.id", ondelete="RESTRICT"),
        nullable=False, unique=True,
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    excursion_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("excursions.id", ondelete="CASCADE"), nullable=False
    )
    guide_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("guides.id", ondelete="CASCADE"), nullable=False
    )
    rating: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    is_hidden: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    hidden_reason: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    hidden_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    user: Mapped["User"] = relationship(lazy="selectin")

    booking: Mapped["Booking"] = relationship(back_populates="review")
    excursion: Mapped["Excursion"] = relationship(lazy="selectin")

    __table_args__ = (
        CheckConstraint("rating >= 1 AND rating <= 5", name="reviews_rating_check"),
        CheckConstraint(
            "char_length(comment) >= 1 AND char_length(comment) <= 2000",
            name="reviews_comment_check",
        ),
    )
