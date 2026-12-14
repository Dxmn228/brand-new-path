from pydantic import BaseModel, ConfigDict, Field, model_validator



class ProposedPlace(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=200)
    address: str = Field(min_length=1, max_length=500)
    description: str = Field(default="", max_length=5000)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def validate_coordinate_pair(self) -> "ProposedPlace":
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Укажите и широту, и долготу места.")
        return self


class PlaceCoordinates(BaseModel):
    id: int = Field(gt=0)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class PlaceCreate(BaseModel):
    slug: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(max_length=5000)
    address: str = Field(min_length=1, max_length=500)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    photo_url: str = Field(default="", max_length=2000)
    excursion_id: int | None = Field(default=None, gt=0)



class PlaceUpdate(BaseModel):
    slug: str | None = Field(default=None, min_length=1, max_length=100)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    address: str | None = Field(default=None, min_length=1, max_length=500)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    photo_url: str | None = Field(default=None, max_length=2000)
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
    latitude: float | None = None
    longitude: float | None = None


class PlaceRead(PlacePreview):
    description: str
    address: str
    excursion_id: int | None = None
    excursion: PlaceExcursion | None = None
