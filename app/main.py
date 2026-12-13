from pathlib import Path
from urllib.parse import urlencode

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.core.config import settings
from app.services.session_lifecycle import session_lifespan

app = FastAPI(
    title="brand-new-path API",
    description="API для бронирования экскурсий",
    version="0.2.0",
    lifespan=session_lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.exception_handler(RequestValidationError)
async def handle_request_validation(request: Request, error: RequestValidationError):
    is_profile_change = request.method == "PATCH" and request.url.path in {"/users/me", "/organizations/me"}
    is_registration = request.method == "POST" and request.url.path in {
        "/auth/register/user", "/auth/register/organization", "/admin/users/administrators",
    }
    if is_profile_change or is_registration:
        details = [
            {key: issue[key] for key in ("loc", "msg", "type")}
            for issue in error.errors()
        ]
        if len(details) == 1 and details[0]["type"] == "account_email":
            return JSONResponse(status_code=422, content={"detail": details[0]["msg"]})
        return JSONResponse(status_code=422, content={"detail": details})
    return await request_validation_exception_handler(request, error)


@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "ok"}


class SiteFiles(StaticFiles):
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        if Path(path).suffix.lower() in {"", ".html", ".js", ".css"}:
            response.headers["Cache-Control"] = "no-cache"
        return response


frontend_dir = Path(__file__).resolve().parents[1] / "frontend"
if frontend_dir.is_dir():
    @app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
    async def redirect_home():
        return RedirectResponse("site/")

    @app.get("/site/places/{slug}.html", include_in_schema=False)
    async def redirect_legacy_place(slug: str):
        query = urlencode({"slug": slug})
        return RedirectResponse(f"../place.html?{query}")

    app.mount("/site", SiteFiles(directory=frontend_dir, html=True), name="frontend")
