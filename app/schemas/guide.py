from decimal import Decimal
from pydantic import BaseModel, Field, field_validator


def _dedupe_languages(v: list[str] | None) -> list[str] | None:
    if v is None:
        return v
    return list(dict.fromkeys(v)) 

class GuideCreate(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=120)
    bio: str | None = Field(default=None, max_length=5000)
    photo_url: str | None = Field(default=None, max_length=2000)
    languages: list[str] = Field(default_factory=lambda: ["rus"], min_length=1)
    experience_years: int | None = Field(default=None, ge=0, le=32767)

    _dedupe = field_validator("languages")(classmethod(lambda cls, v: _dedupe_languages(v)))


class GuideUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    bio: str | None = Field(default=None, max_length=5000)
    photo_url: str | None = Field(default=None, max_length=2000)
    languages: list[str] | None = Field(default=None, min_length=1)
    experience_years: int | None = Field(default=None, ge=0, le=32767)
    is_published: bool | None = None

    _dedupe = field_validator("languages")(classmethod(lambda cls, v: _dedupe_languages(v)))


class GuideShort(BaseModel):
    id: int
    full_name: str
    photo_url: str | None = None
    rating_avg: Decimal
    reviews_count: int
    model_config = {"from_attributes": True}


class GuideRead(BaseModel):
    id: int
    full_name: str
    bio: str | None = None
    photo_url: str | None = None
    languages: list[str]
    experience_years: int | None = None
    rating_avg: Decimal
    reviews_count: int
    is_published: bool
    model_config = {"from_attributes": True}