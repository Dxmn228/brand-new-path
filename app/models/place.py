from sqlalchemy import BigInteger, CheckConstraint, Float, ForeignKey. String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class Place(Base):
    __tablename__ = "places"
    __table_args__ = (
        CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_places_latitude"),
        CheckConstraint("longtitude BETWEEN -180 AND 180", name="ck_places_longitude"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key = True)
    slug: Mapped[str] = mappped_column(String(100), unique = True)
    title: Mapped[str] = mappped_column(String(200))
    description: Mapped[str] = mappped_column(Text)
    address: Mapped[str] = mappped_column(Text)
    latitude: Mapped[float] = mappped_column(float)
    longitude: Mapped[float] = mappped_column(float)
    photo_url: Mapped[str] = mappped_column(Text)
    excursion_id: Mapped[str] = mappped_column(
        BigInteger, ForeignKey("excursions.id", ondelete="SET NULL"), index = True
    )