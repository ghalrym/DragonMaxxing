import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware
from starlette.routing import Route

from cedar.api import api, health
from cedar.db import ROOT, UPLOAD_PATH, Session, session_secret
from cedar.mcp_endpoint import AgentEndpoint, newsroom, reader
from cedar.news import NewsError
from cedar.web import page, router


agent_endpoint = AgentEndpoint()


@asynccontextmanager
async def lifespan(app):
    async with reader.session_manager.run(), newsroom.session_manager.run():
        yield


app = FastAPI(
    title="The Cedar Post API", version="1.0.0", lifespan=lifespan,
    description="Local reporting from Cedarbrook and the valley. Use a free account’s access key "
                "to read premium content. Newsroom keys can publish and update stories.",
    redoc_url=None,
)
app.add_middleware(
    SessionMiddleware, secret_key=session_secret(), session_cookie="cedar_session",
    https_only=os.environ.get("SECURE_COOKIES", "false").lower() == "true",
)
app.include_router(api)
app.include_router(router)
app.add_api_route("/health", health, include_in_schema=False)
app.router.routes.append(Route("/mcp", agent_endpoint, methods=["POST", "GET", "DELETE"]))
app.mount("/static", StaticFiles(directory=ROOT / "cedar" / "static"), name="static")
app.mount("/media/seed", StaticFiles(directory=ROOT / "seed_data" / "images"), name="seed_media")
app.mount("/media/uploads", StaticFiles(directory=UPLOAD_PATH), name="upload_media")


@app.middleware("http")
async def response_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["X-Frame-Options"] = "DENY"
    if request.url.path != "/docs":
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' https: http:; "
            "object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
        )
    if request.url.path == "/admin" or request.url.path.startswith("/admin/"):
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
    if request.url.path.startswith("/api/") or request.url.path == "/mcp":
        response.headers["Cache-Control"] = "private, no-store"
    return response


def error_response(request, status, detail, headers=None):
    if request.url.path.startswith(("/api/", "/mcp", "/media/", "/static/")):
        return JSONResponse({"detail": detail}, status_code=status, headers=headers)
    with Session() as db:
        return page(request, db, "error.html", status_code=status, message=detail)


@app.exception_handler(NewsError)
def handle_news_error(request: Request, exc: NewsError):
    return error_response(request, exc.status_code, str(exc))


@app.exception_handler(StarletteHTTPException)
def handle_http_error(request: Request, exc: HTTPException):
    return error_response(request, exc.status_code, exc.detail, exc.headers)
