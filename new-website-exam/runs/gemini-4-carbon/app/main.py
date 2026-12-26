from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import HTTPException as FastAPIHTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import settings
from app.database import SessionLocal
from app.routers import admin_web, api, auth_web, mcp_http, web
from app.security import get_optional_user
from app.template_env import build_public_context, templates

app = FastAPI(
    title="The Cedarbrook Lantern — Public REST API",
    description=(
        "Public and authenticated REST API for **The Cedarbrook Lantern** (*Lantern Press & Wire Co.*). "
        "Query valley news, filter by editorial category, search full-text investigations, "
        "register a free Citizen Press Pass account, and mint Bearer keys for REST & MCP over HTTP (`/mcp`)."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Mcp-Session-Id", "mcp-session-id"],
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

SEED_IMAGES_DIR = Path(settings.seed_data_dir) / "images"
if SEED_IMAGES_DIR.exists():
    app.mount("/media/seed", StaticFiles(directory=str(SEED_IMAGES_DIR)), name="seed_media")
    app.mount("/images", StaticFiles(directory=str(SEED_IMAGES_DIR)), name="legacy_images")

UPLOADS_DIR = Path(settings.media_upload_dir)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/media/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads_media")

app.include_router(api.router)
app.include_router(mcp_http.router)
app.include_router(admin_web.router)
app.include_router(auth_web.router)
app.include_router(web.router)


@app.exception_handler(StarletteHTTPException)
@app.exception_handler(FastAPIHTTPException)
async def custom_http_exception_handler(request: Request, exc: StarletteHTTPException):
    if request.url.path.startswith("/api") or request.url.path.startswith("/mcp"):
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
            headers=getattr(exc, "headers", None),
        )

    with SessionLocal() as db:
        current_user = get_optional_user(request, db)
        title_map = {
            401: "401 — Sign-In Required",
            403: "403 — Restricted Area",
            404: "404 — Dispatch Not Found",
        }
        ctx = build_public_context(
            request,
            db,
            current_user,
            status_code=exc.status_code,
            error_title=title_map.get(exc.status_code, f"{exc.status_code} — Press Wire Notice"),
            error_message=str(exc.detail),
        )
        return templates.TemplateResponse(
            request=request,
            name="error.html",
            context=ctx,
            status_code=exc.status_code,
        )
