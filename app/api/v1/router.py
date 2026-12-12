from fastapi import APIRouter
from app.api.v1 import (
    auth, organizations, users,
    guides, themes, organization_excursions, excursions,
    bookings, favorites, reviews, places, user_history, site_media,
)

from app.api.v1.admin import bookings as admin_bookings
from app.api.v1.admin import content as admin_content
from app.api.v1.admin import organizations as admin_organizations
from app.api.v1.admin import reviews as admin_reviews
from app.api.v1.admin import sessions as admin_sessions
from app.api.v1.admin import userAs as admin_users

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(user_history.router)
api_router.include_router(organizations.router)
api_router.include_router(guides.router)
api_router.include_router(guides.public_router)
api_router.include_router(themes.router)
api_router.include_router(organization_excursions.router)
api_router.include_router(excursions.router) 
api_router.include_router(bookings.router)
api_router.include_router(favorites.router)
api_router.include_router(reviews.router) 
api_router.include_router(places.router)
api_router.include_router(site_media.router)
api_router.include_router(admin_reviews.router)
api_router.include_router(admin_users.router)
api_router.include_router(admin_organizations.router)
api_router.include_router(admin_bookings.router)
api_router.include_router(admin_content.router)
api_router.include_router(admin_sessions.router)
