from pydantic import BaseModel, ConfigDict, Field, model_validator



class PlaceCreate(BaseModel):
    slug: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=200)
    description: str
    address: str
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    photo_url: str = Field(min_length=1)
    excursion_id: int | None = Field(default=None, gt=0)



class PlaceUpdate(BaseModel):
    slug: str | None = Field(default=None, min_length=1, max_length=100)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    address: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    photo_url: str | None = Field(default=None, min_length=1)
    excursion_id: int | None = Field(default=None, gt=0)


    @model_validator(mode="after")
    def reject_null_fields(self) -> "PlaceUpdate":
        for field in self.model_fields_set - {"excursion_id"}:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self



class PlaceExcursion(BaseModel):
    id: int
    title: str


class PlacePreview(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    title: str
    photo_url: str


class PlaceRead(PlacePreview):
    description: str
    address: str
    latitude: float
    longitude: float
    excursion_id: int | None = None
    excursion: PlaceExcursion | None = None
