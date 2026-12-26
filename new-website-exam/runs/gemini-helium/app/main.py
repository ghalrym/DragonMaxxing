from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.database import SessionLocal
from app.routers import admin, api, mcp, web
from app.security import get_current_reader
from app.templating import templates
from app.utils import get_live_desk_status

settings = get_settings()
BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.seed_images_dest.mkdir(parents=True, exist_ok=True)
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=f"{settings.SITE_NAME} API",
        description=(
            "Independent River-Valley Journalism — REST API for querying articles, "
            "categories, and managing reader MCP tokens. "
            "Connect your AI agent via Streamable HTTP MCP at `/mcp`."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    # Ensure media directories exist before mounting
    settings.seed_images_dest.mkdir(parents=True, exist_ok=True)
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)

    app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
    app.mount("/media", StaticFiles(directory=str(settings.MEDIA_DIR)), name="media")

    app.include_router(api.router)
    app.include_router(mcp.router)
    app.include_router(admin.router)
    app.include_router(web.router)

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        if request.url.path.startswith("/api/") or request.url.path.startswith("/mcp"):
            return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
        user = None
        cats = []
        try:
            from sqlalchemy import select
            from app.models import Category
            with SessionLocal() as db:
                user = get_current_reader(request, db)
                cats = [
                    {"name": c.name, "slug": c.slug, "accent_color": c.accent_color, "count": 0}
                    for c in db.scalars(select(Category).order_by(Category.sort_order)).all()
                ]
        except Exception:
            pass
        return templates.TemplateResponse(
            request=request,
            name="error.html",
            status_code=exc.status_code,
            context={
                "request": request,
                "status_code": exc.status_code,
                "detail": exc.detail,
                "current_user": user,
                "categories": cats,
                "live_desk": get_live_desk_status(),
                "now_year": datetime.now(timezone.utc).year,
                "today_label": datetime.now(timezone.utc).strftime("%A, %B %d, %Y"),
                "active_category": None,
            },
        )

    return app


app = create_app()
