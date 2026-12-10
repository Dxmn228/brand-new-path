from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field
from app.schemas.review import ReviewBrief


class BookingCreate(BaseModel):
    session_id: int
    seats: int = Field(..., ge=1, le=50)
    comment: str | None = Field(default=None, max_length=2000)


class BookingSessionInfo(BaseModel):
    id: int
    starts_at: datetime
    seats_total: int
    status: str
    model_config = {"from_attributes": True}


class BookingExcursionInfo(BaseModel):
    id: int
    title: str
    price: Decimal
    duration_minutes: int
    cover_url: str | None = None
    model_config = {"from_attributes": True}


class BookingRead(BaseModel):
    id: int
    seats: int
    total_price: Decimal
    status: str
    payment_status: str
    comment: str | None = None
    created_at: datetime
    updated_at: datetime
    cancelled_at: datetime | None = None
    session: BookingSessionInfo
    excursion: BookingExcursionInfo

    review: ReviewBrief | None = None
    can_review: bool = False
    ended_at: datetime | None = None

    model_config = {"from_attributes": True}