from datetime import datetime
from pydantic import BaseModel, Field
from decimal import Decimal


class ReviewCreate(BaseModel):
    booking_id: int
    rating: int = Field(..., ge=1, le=5)
    comment: str = Field(..., min_length=1, max_length=2000)


class ReviewUpdate(BaseModel):
    rating: int | None = Field(default=None, ge=1, le=5)
    comment: str | None = Field(default=None, min_length=1, max_length=2000)


class ReviewUserShort(BaseModel):
    id: int
    full_name: str
    model_config = {"from_attributes": True}


class ReviewRead(BaseModel):
    id: int
    booking_id: int
    excursion_id: int
    guide_id: int
    rating: int
    comment: str
    created_at: datetime
    updated_at: datetime
    user: ReviewUserShort
    model_config = {"from_attributes": True}


class PublicReviewRead(BaseModel):
    id: int
    excursion_id: int
    excursion_title: str
    author_name: str
    rating: int
    comment: str


class ReviewBrief(BaseModel):
    id: int
    is_hidden: bool
    rating: int
    comment: str
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}


class ExcursionBrief(BaseModel):
    id: int
    title: str
    price: Decimal
    cover_url: str | None = None
    model_config = {"from_attributes": True}


class UserReviewRead(BaseModel):
    id: int
    is_hidden: bool
    booking_id: int
    excursion_id: int
    rating: int
    comment: str
    created_at: datetime
    updated_at: datetime
    excursion: ExcursionBrief
    model_config = {"from_attributes": True}
