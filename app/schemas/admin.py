from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, EmailStr, Field

class AdminUserRead(BaseModel):
    id: int
    full_name: str
    email: str
    is_active: bool
    is_admin: bool
    created_at: datetime
    deleted_at: datetime | None = None
    model_config = {"from_attributes": True}


class AdminOrganizationRead(BaseModel):
    id: int
    name: str
    email: str
    phone: str
    is_active: bool
    created_at: datetime
    deleted_at: datetime | None = None
    model_config = {"from_attributes": True}


class AdminUserShort(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    model_config = {"from_attributes": True}

class AdminExcursionShort(BaseModel):
    id: int
    title: str
    model_config = {"from_attributes": True}

class AdminReviewRead(BaseModel):
    id: int
    rating: int
    comment: str
    created_at: datetime
    is_hidden: bool
    hidden_reason: str | None = None
    user: AdminUserShort
    excursion: AdminExcursionShort
    model_config = {"from_attributes": True}

class HideReviewRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)


class AdminBookingSessionShort(BaseModel):
    id: int
    starts_at: datetime
    model_config = {"from_attributes": True}

class AdminBookingRead(BaseModel):
    id: int
    seats: int
    total_price: Decimal
    status: str
    payment_status: str
    order_type: str
    created_at: datetime
    user: AdminUserShort
    excursion: AdminExcursionShort
    session: AdminBookingSessionShort
    model_config = {"from_attributes": True}
