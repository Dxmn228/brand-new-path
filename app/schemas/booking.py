from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator
from app.schemas.review import ReviewBrief


class BookingCreate(BaseModel):
    session_id: int
    seats: int = Field(..., ge=1, le=50)
    comment: str | None = Field(default=None, max_length=2000)


class DemoOrderItem(BaseModel):
    session_id: int = Field(gt=0)
    seats: int = Field(ge=1, le=99)


class DemoOrderCreate(BaseModel):
    checkout_id: UUID
    order_type: Literal["quick", "cart"]
    items: list[DemoOrderItem] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def validate_items(self) -> "DemoOrderCreate":
        if self.order_type == "quick" and len(self.items) != 1:
            raise ValueError("Быстрая покупка оформляется на один сеанс.")
        if len({item.session_id for item in self.items}) != len(self.items):
            raise ValueError("Каждый сеанс можно указать один раз.")
        return self


class DemoOrderRead(BaseModel):
    booking_ids: list[int]
    total_price: Decimal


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
