from sqlalchemy import BigInteger, CheckConstraint, Float, ForeignKey, LargeBinary, SmallInteger, String, Text, false
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class Place(Base):
    __tablename__ = "places"
    __table_args__ = (
        CheckConstraint("(latitude IS NULL) = (longitude IS NULL)", name="ck_place_coordinate_pair"),
        CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_places_latitude"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_places_longitude"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key = True)
    slug: Mapped[str] = mapped_column(String(100), unique = True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    address: Mapped[str] = mapped_column(Text)
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    photo_url: Mapped[str] = mapped_column(Text)
    image_data: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    submission_position: Mapped[int | None] = mapped_column(SmallInteger)
    is_proposed: Mapped[bool] = mapped_column(server_default=false())
    excursion_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("excursions.id", ondelete="SET NULL"), index = True
    )
