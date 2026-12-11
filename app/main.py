from pathlib import Path
from urllib.parse import urlencode

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.core.config import settings

app = FastAPI(
    title="brand-new-path API",
    description="API для бронирования экскурсий",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)

@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "ok"}

frontend_dir = Path(__file__).resolve().parents[1] / "frontend"
if frontend_dir.is_dir():
    @app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
    async def redirect_home():
        return RedirectResponse("site/")

    @app.get("/site/places/{slug}.html", include_in_schema=False)
    async def redirect_legacy_place(slug: str):
        query = urlencode({"slug": slug})
        return RedirectResponse(f"../place.html?{query}")

    app.mount("/site", StaticFiles(directory=frontend_dir, html=True), name="frontend")
