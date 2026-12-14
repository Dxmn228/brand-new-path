from datetime import datetime
from decimal import Decimal
from pydantic import AliasChoices, BaseModel, Field, model_validator

from app.schemas.guide import GuideShort
from app.schemas.place import PlacePreview, ProposedPlace


class ThemeRead(BaseModel):
    id: int
    name: str
    slug: str
    model_config = {"from_attributes": True}


class OrganizationShort(BaseModel):
    id: int
    name: str
    model_config = {"from_attributes": True}


class ExcursionPhotoRead(BaseModel):
    id: int
    url: str
    position: int
    is_cover: bool
    model_config = {"from_attributes": True}


class ExcursionPhotoIn(BaseModel):
    url: str = Field(..., min_length=1, max_length=2000)
    position: int = Field(default=0, ge=0)
    is_cover: bool = False


class SessionInput(BaseModel):
    starts_at: datetime
    seats_total: int = Field(gt=0, le=32767)


class ExcursionCreate(BaseModel):
    places: list[ProposedPlace] = Field(default_factory=list, max_length=30)
    sessions: list[SessionInput] = Field(default_factory=list, max_length=30)
    guide_id: int
    plan_template_id: int | None = None
    title: str = Field(..., min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    program: str | None = Field(default=None, max_length=10000)
    price: Decimal = Field(..., ge=0, max_digits=10, decimal_places=2)
    duration_minutes: int = Field(..., gt=0)
    max_participants: int = Field(..., gt=0, le=32767)
    meeting_point_address: str = Field(..., min_length=1)
    meeting_point_note: str | None = None
    meeting_lat: Decimal = Field(..., ge=-90, le=90, max_digits=9, decimal_places=6)
    meeting_lng: Decimal = Field(..., ge=-180, le=180, max_digits=9, decimal_places=6)
    theme_ids: list[int] = Field(default_factory=list)
    photos: list[ExcursionPhotoIn] = Field(default_factory=list)

    @model_validator(mode="after")
    def _only_one_cover(self):
        if sum(1 for p in self.photos if p.is_cover) > 1:
            raise ValueError("Cover-фото может быть только одно")
        return self


class ExcursionUpdate(BaseModel):
    guide_id: int | None = None
    plan_template_id: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    program: str | None = Field(default=None, max_length=10000)
    price: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    duration_minutes: int | None = Field(default=None, gt=0)
    max_participants: int | None = Field(default=None, gt=0, le=32767)
    meeting_point_address: str | None = None
    meeting_point_note: str | None = None
    meeting_lat: Decimal | None = Field(default=None, ge=-90, le=90, max_digits=9, decimal_places=6)
    meeting_lng: Decimal | None = Field(default=None, ge=-180, le=180, max_digits=9, decimal_places=6)
    theme_ids: list[int] | None = None

    @model_validator(mode="after")
    def validate_required_fields(self):
        required_fields = {
            "title", "price", "duration_minutes", "max_participants",
            "meeting_point_address", "meeting_lat", "meeting_lng",
        }
        for field in required_fields & self.model_fields_set:
            value = getattr(self, field)
            if value is None or (isinstance(value, str) and not value.strip()):
                raise ValueError(f"Поле {field} обязательно.")
        return self


class ExcursionShort(BaseModel):
    id: int
    title: str
    slug: str | None = Field(default=None, validation_alias=AliasChoices("loaded_slug", "slug"))
    price: Decimal
    duration_minutes: int
    max_participants: int
    rating_avg: Decimal
    reviews_count: int
    status: str
    cover_url: str | None = None
    guide: GuideShort
    organization: OrganizationShort
    themes: list[ThemeRead] = []
    model_config = {"from_attributes": True}

class RoutePointRead(BaseModel):
    id: int
    title: str
    description: str | None
    latitude: float
    longitude: float
    address: str | None = None
    photo_url: str | None = None
    place_slug: str | None = None


class ExcursionRead(BaseModel):
    route_url: str | None = None
    id: int
    title: str
    slug: str | None = Field(default=None, validation_alias=AliasChoices("loaded_slug", "slug"))
    travel_mode: str = Field(default="foot", validation_alias=AliasChoices("loaded_travel_mode", "travel_mode"))
    description: str | None = None
    program: str | None = None
    price: Decimal
    duration_minutes: int
    max_participants: int
    meeting_point_address: str
    meeting_point_note: str | None = None
    meeting_lat: Decimal
    meeting_lng: Decimal
    rating_avg: Decimal
    reviews_count: int
    status: str
    published_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    guide: GuideShort
    organization: OrganizationShort
    themes: list[ThemeRead] = []
    photos: list[ExcursionPhotoRead] = []
    route_points: list[RoutePointRead] = Field(default_factory=list)
    places: list[PlacePreview] = Field(default_factory=list)
    cover_url: str | None = None

    model_config = {"from_attributes": True}

class SessionPublic(BaseModel):
    id: int
    starts_at: datetime
    seats_total: int
    seats_left: int
    status: str
