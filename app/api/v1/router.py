from fastapi import APIRouter
from app.api.v1 import (
    auth, organizations, users,
    guides, themes, organization_excursions, excursions,
    bookings, favoritses, reciews, places,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(user_history.router)
api_router.include_router(organizations.router)
api_router.include_router(guides.router)
api_router.include_router(themes.router)
api_router.include_router(organization_excursions.router)
api_router.include_router(excursions.router) 
api_router.include_router(bookings.router)
api_router.include_router(favorites.router)
api_router.include_router(reviews.router) 
api_router.include_router(places.router)
api_router.include_router(admin_reviews.router)
api_router.include_router(admin_users.router)
api_router.include_router(admin_bookings.router)
api_router.include_router(admin_content.router)