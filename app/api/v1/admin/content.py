from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin
from app.db.session import get_db
from app.models.place import Place
from app.models.excursion import Excursion, ExcursionPhoto
from app.models.guide import Guide
from app.models.user import User
from app.schemas.place import PlaceCreate, PlaceUpdate, PlaceRead
from pydantic import BaseModel
from decimal import Decimal

router = APIRouter(prefix="/admin/content", tags=["Admin: Content"])

@router.get("/places", response_model=list[PlaceRead])
async def list_places(_admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    return (await db.execute(select(Place).order_by(Place.id))).scalars().all()

@router.post("/places", response_model=PlaceRead, status_code=status.HTTP_201_CREATED)
async def create_place(
    data: PlaceCreate, _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    place = Place(**data.model_dump())
    db.add(place)
    await db.commit()
    await db.refresh(place)
    return place

@router.patch("/places/{place_id}", response_model=PlaceRead)
async def update_place(
    place_id: int, data: PlaceUpdate, 
    _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    place = await db.get(Place, place_id)
    if not place: raise HTTPException(404, "Место не найдено")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(place, k, v)
    await db.commit()
    await db.refresh(place)
    return place

@router.delete("/places/{place_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_place(
    place_id: int, _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    place = await db.get(Place, place_id)
    if not place: raise HTTPException(404, "Место не найдено")
    await db.delete(place)
    await db.commit()


class AdminExcursionUpdate(BaseModel):
    price: Decimal | None = None
    guide_id: int | None = None
    status: str | None = None  
    cover_url: str | None = None

class AdminExcursionOption(BaseModel):
    id: int
    title: str
    max_participants: int


@router.get("/excursions", response_model=list[AdminExcursionOption])
async def list_excursion_options(
    _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    rows = await db.execute(
        select(Excursion.id, Excursion.title, Excursion.max_participants).order_by(Excursion.title, Excursion.id)
    )
    return rows.mappings().all()


@router.patch("/excursions/{excursion_id}")
async def admin_update_excursion(
    excursion_id: int, data: AdminExcursionUpdate,
    _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    excursion = await db.get(Excursion, excursion_id)
    if not excursion: raise HTTPException(404, "Экскурсия не найдена")
    
    if data.price is not None: excursion.price = data.price
    if data.guide_id is not None: excursion.guide_id = data.guide_id
    if data.status is not None: excursion.status = data.status
    
    if data.cover_url is not None:
        cover = next((photo for photo in excursion.photos if photo.is_cover), None)
        if cover is None:
            db.add(ExcursionPhoto(excursion_id=excursion.id, url=data.cover_url, is_cover=True))
        else:
            cover.url = data.cover_url
        
    await db.commit()
    return {"status": "ok"}

class AdminGuideUpdate(BaseModel):
    full_name: str | None = None
    bio: str | None = None
    is_published: bool | None = None

@router.patch("/guides/{guide_id}")
async def admin_update_guide(
    guide_id: int, data: AdminGuideUpdate,
    _admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)
):
    guide = await db.get(Guide, guide_id)
    if not guide: raise HTTPException(404, "Гид не найден")
    
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(guide, k, v)
        
    await db.commit()
    return {"status": "ok"}
