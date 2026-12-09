from pydantic import BaseModel

class PlaceExcursion(BaseMoedl):
    id: int
    title: str

class PlaceRead(BaseModel):
    id: int
    slug: str
    title: str
    description: str
    address: str
    latitude: float
    longitude: float
    photo_url: str
    excursion: PlaceExcursion | None