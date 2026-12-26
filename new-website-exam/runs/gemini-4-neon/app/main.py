from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import settings
from app.routers import admin, api, mcp, web
from app.templating import templates

APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"

settings.UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="The Cedarbrook Lantern",
    description=(
        "Independent Valley Journalism — Full-scale News Website, REST API, "
        "and MCP over HTTP server for human readers and their AI agents."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Mcp-Session-Id"],
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.mount("/uploads", StaticFiles(directory=str(settings.UPLOADS_DIR)), name="uploads")

app.include_router(api.router)
app.include_router(mcp.router)
app.include_router(admin.router)
app.include_router(web.router)


@app.exception_handler(StarletteHTTPException)
async def custom_http_exception_handler(request: Request, exc: StarletteHTTPException):
    if (
        request.url.path.startswith("/api/")
        or request.url.path.startswith("/mcp")
        or "application/json" in request.headers.get("Accept", "")
    ):
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
            headers=getattr(exc, "headers", None),
        )
    return templates.TemplateResponse(
        request,
        "error.html",
        {
            "request": request,
            "user": None,
            "nav_categories": [],
            "site_name": settings.APP_NAME,
            "site_tagline": settings.APP_TAGLINE,
            "page_title": f"Error {exc.status_code}",
            "status_code": exc.status_code,
            "error_title": "Page Not Found" if exc.status_code == 404 else "Request Error",
            "error_message": str(exc.detail),
        },
        status_code=exc.status_code,
    )
