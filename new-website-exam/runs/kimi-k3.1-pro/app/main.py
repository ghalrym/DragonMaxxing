from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .config import BASE_DIR, MEDIA_ROOT, SECRET_KEY, SITE_NAME
from .database import SessionLocal
from .routers import admin, api, mcp, web
from .templating import navigation, templates

MEDIA_ROOT.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title=f"{SITE_NAME} API",
    description="Independent Cedarbrook journalism, available to readers and their AI agents.",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY, session_cookie="cbs_session", same_site="lax", https_only=False)
app.mount("/static", StaticFiles(directory=BASE_DIR / "app" / "static"), name="static")
app.mount("/media", StaticFiles(directory=MEDIA_ROOT), name="media")
app.include_router(api.router)
app.include_router(mcp.router)
app.include_router(web.router)
app.include_router(admin.router)


@app.exception_handler(401)
def unauthorized(request: Request, exc: HTTPException):
    if request.url.path.startswith("/admin"):
        return RedirectResponse("/login?next=/admin", 303)
    return JSONResponse({"detail": getattr(exc, "detail", "Authentication required")}, status_code=401)


@app.exception_handler(404)
def not_found(request: Request, exc: HTTPException):
    if request.url.path.startswith("/api/") or request.url.path == "/mcp":
        return JSONResponse({"detail": getattr(exc, "detail", "Not found")}, status_code=404)
    db = SessionLocal()
    try:
        return templates.TemplateResponse("404.html", {"request": request, "nav_categories": navigation(db), "user": None}, status_code=404)
    finally:
        db.close()
