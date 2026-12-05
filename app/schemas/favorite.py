from datetime import datetime
from pydantic import BaseModel

from app.schemas.excursion import ExcursionShort


class FavoriteRead(BaseModel):
    excursion_id: int
    created_at: datetime
    excursion: ExcursionShort
    model_config = {"from_attributes": True}