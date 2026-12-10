from datetime import datetime
from decimal import Decimal
from sqlalchemy import (
    BigInteger, LargeBinary, String, Text, DateTime, Boolean, SmallInteger,
    Integer, Numeric, ForeignKey, UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Guide(Base):
    __tablename__ = "guides"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    organization_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    photo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    image_data: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    image_content_type: Mapped[str | None] = mapped_column(String(32), deferred=True)
    languages: Mapped[list[str]] = mapped_column(
        ARRAY(String), nullable=False, server_default="{rus}"
    )
    experience_years: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    rating_avg: Mapped[Decimal] = mapped_column(Numeric(3, 2), nullable=False, server_default="0")
    reviews_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("id", "organization_id", name="guides_id_organization_id_key"),
    )
    