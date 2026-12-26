from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request, status
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import get_settings
from app.database import SessionLocal
from app.mcp_server import mcp_router
from app.routers.admin import admin_router
from app.routers.api import api_router
from app.routers.web import web_router
from app.security import resolve_user_from_request
from app.services.articles import list_categories_with_counts

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    (settings.media_dir / "seed").mkdir(parents=True, exist_ok=True)
    (settings.media_dir / "uploads").mkdir(parents=True, exist_ok=True)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        description=(
            "The Cedarbrook Dispatch — Independent Valley Journalism with Free Reader Accounts, "
            "REST API, and HTTP MCP endpoints for Reader & Admin AI Agents."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    # Ensure media directories exist before mounting StaticFiles
    (settings.media_dir / "seed").mkdir(parents=True, exist_ok=True)
    (settings.media_dir / "uploads").mkdir(parents=True, exist_ok=True)

    app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
    app.mount("/media", StaticFiles(directory=str(settings.media_dir)), name="media")

    app.include_router(api_router)
    app.include_router(mcp_router)
    app.include_router(admin_router)
    app.include_router(web_router)

    @app.exception_handler(StarletteHTTPException)
    async def custom_http_exception_handler(request: Request, exc: StarletteHTTPException):
        if (
            request.url.path.startswith("/api/")
            or request.url.path.startswith("/mcp")
            or "application/json" in request.headers.get("accept", "")
        ):
            return JSONResponse(
                status_code=exc.status_code,
                content={"detail": exc.detail},
                headers=getattr(exc, "headers", None),
            )
        with SessionLocal() as db:
            user = resolve_user_from_request(request, db)
            categories = list_categories_with_counts(db, published_only=True)
        heading = "Page Not Found" if exc.status_code == 404 else "Access Restricted"
        message = (
            "The requested dispatch or desk could not be found."
            if exc.status_code == 404
            else str(exc.detail)
        )
        return templates.TemplateResponse(
            request,
            "error.html",
            {
                "request": request,
                "user": user,
                "categories": categories,
                "status_code": exc.status_code,
                "heading": heading,
                "message": message,
            },
            status_code=exc.status_code,
        )

    return app


app = create_app()
