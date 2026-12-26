from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.config import settings
from app.mcp_server import router as mcp_router
from app.routers.admin import router as admin_router
from app.routers.api import router as api_router
from app.routers.pages import router as pages_router

app = FastAPI(title=settings.site_name, version="1.0.0")
app.add_middleware(SessionMiddleware, secret_key=settings.secret_key, same_site="lax")

static_dir = Path(__file__).resolve().parent.parent / "static"
upload_dir = Path(settings.upload_dir)
upload_dir.mkdir(parents=True, exist_ok=True)

app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
app.mount("/media", StaticFiles(directory=str(upload_dir)), name="media")

app.include_router(pages_router)
app.include_router(admin_router)
app.include_router(api_router)
app.include_router(mcp_router)
