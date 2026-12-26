from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markdown_it import MarkdownIt
from markupsafe import Markup
from PIL import Image, ImageOps
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.datastructures import FormData

import api
from articles import ArticleId, search_filter
from database import (
    Article,
    Bookmark,
    SessionLocal,
    User,
    authenticate,
    create_user,
    get_db,
    issue_token,
    resolve_token,
    revoke_all,
    revoke_token,
)

app = FastAPI(title="Cedarbrook Post", lifespan=api.lifespan)
api.install(app)
Path("media").mkdir(exist_ok=True)
for url, folder in [
    ("static", "static"),
    ("images", "seed_data/images"),
    ("media", "media"),
]:
    app.mount("/" + url, StaticFiles(directory=folder), name=url)

templates = Jinja2Templates(directory="templates")
markdown = MarkdownIt("commonmark", {"html": False}).enable("table")
SECTIONS = {
    "Community & Events": "Community",
    "Investigative Report": "Investigations",
    "Food & Culture": "Food & Culture",
    "Town Council & Politics": "Politics",
    "Science & Education": "Education",
    "Civic & Transit": "Transit",
    "Business & Investigations": "Business",
    "Outdoors & Living": "Outdoors",
}


def elapsed(when):
    seconds = (datetime.now(UTC) - when.replace(tzinfo=UTC)).total_seconds()
    if seconds < 60:
        return "Just now"
    if seconds < 3600:
        return f"{int(seconds // 60)} min ago"
    if seconds < 86400:
        hours = int(seconds // 3600)
        return f"{hours} hour{'s' if hours > 1 else ''} ago"
    if seconds < 172800:
        return "Yesterday"
    return when.strftime("%b %-d, %Y")


templates.env.filters.update(
    ago=elapsed,
    minutes=lambda story: max(1, (len(story.body.split()) + 199) // 200),
    markdown=lambda body: Markup(markdown.render(body)),
    section=lambda name: SECTIONS.get(name, name),
)


@app.middleware("http")
async def protect_browser(request: Request, call_next):
    if request.method == "POST" and not request.url.path.startswith(("/api/", "/mcp")):
        origin = request.headers.get("origin")
        if (
            origin and origin != str(request.base_url).rstrip("/")
        ) or request.headers.get("sec-fetch-site") == "cross-site":
            return Response(status_code=403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["X-Frame-Options"] = "DENY"
    if not request.url.path.startswith(("/images/", "/static/", "/media/")):
        response.headers["Cache-Control"] = "private, no-store"
    return response


def destination(path, default="/"):
    if (
        path
        and path.startswith("/")
        and not path.startswith("//")
        and not any(c in path for c in "\\\r\n\t")
    ):
        return path
    return default


Database = Annotated[Session, Depends(get_db)]


def viewer(request: Request, db: Database):
    cookie = request.cookies.get("session")
    return resolve_token(db, cookie, "session") if cookie else None


Viewer = Annotated[User | None, Depends(viewer)]


def page(request, db, user, template, status=200, **context):
    categories = db.scalars(
        select(Article.category).distinct().order_by(Article.category)
    ).all()
    saved = (
        set(db.scalars(select(Bookmark.article_id).where(Bookmark.user_id == user.id)))
        if user
        else set()
    )
    path = request.url.path
    return templates.TemplateResponse(
        request=request,
        name=template + ".html",
        status_code=status,
        context=dict(
            user=user,
            saved=saved,
            sections=sorted(
                categories,
                key=lambda name: list(SECTIONS).index(name) if name in SECTIONS else 99,
            ),
            today=datetime.now(UTC).strftime("%A, %B %-d, %Y"),
            back=path + ("?" + request.url.query if request.url.query else ""),
            **context,
        ),
    )


@app.exception_handler(404)
async def page_not_found(request: Request, exc):
    if request.url.path.startswith(
        ("/api/", "/mcp")
    ) or "text/html" not in request.headers.get("accept", ""):
        return await http_exception_handler(request, exc)
    with SessionLocal() as db:
        return page(request, db, viewer(request, db), "missing", status=404)


async def submitted_form(request: Request):
    async with request.form() as form:
        yield form


Form = Annotated[FormData, Depends(submitted_form)]


def html_route(path, methods=("GET",)):
    return app.api_route(path, methods=list(methods), include_in_schema=False)


def ordered():
    return select(Article).order_by(Article.published_at.desc(), Article.id.desc())


@html_route("/")
def front(request: Request, db: Database, user: Viewer):
    return page(request, db, user, "home", stories=db.scalars(ordered().limit(8)).all())


@html_route("/latest")
@html_route("/category/{category:path}")
@html_route("/search")
@html_route("/saved")
def listing(
    request: Request,
    db: Database,
    user: Viewer,
    category: str = "",
    q: str = "",
):
    query = ordered()
    path = request.url.path
    q = q.replace("\0", "").strip()[:150]
    title = "Latest stories"
    if path == "/search":
        title = "Search"
        if q:
            query = query.where(search_filter(q, member=user is not None))
    elif path == "/saved":
        if not user:
            return RedirectResponse("/login?next=/saved")
        title = "Saved stories"
        query = (
            query.join(Bookmark)
            .where(Bookmark.user_id == user.id)
            .order_by(None)
            .order_by(Bookmark.saved_at.desc())
        )
    elif path.startswith("/category/"):
        if "\0" in category:
            raise HTTPException(404)
        query = query.where(Article.category == category)
        title = category
    try:
        number = max(1, min(int(request.query_params.get("page", "1")), 1000000))
    except ValueError:
        number = 1
    size = 12
    stories = db.scalars(query.limit(size + 1).offset((number - 1) * size)).all()
    if path.startswith("/category/") and not stories:
        raise HTTPException(404)
    return page(
        request,
        db,
        user,
        "listing",
        title=title,
        category=category,
        q=q,
        stories=stories[:size],
        number=number,
        has_next=len(stories) > size,
    )


def get_story(db, article_id):
    article = db.get(Article, article_id)
    if not article:
        raise HTTPException(404)
    return article


@html_route("/article/{article_id}")
def article(request: Request, article_id: ArticleId, db: Database, user: Viewer):
    story = get_story(db, article_id)
    more = db.scalars(ordered().where(Article.id != article_id).limit(3)).all()
    return page(
        request,
        db,
        user,
        "article",
        story=story,
        more=more,
        locked=story.premium and not user,
    )


@html_route("/save/{article_id}", ("POST",))
def save(
    form: Form, request: Request, article_id: ArticleId, db: Database, user: Viewer
):
    back = destination(form.get("back"))
    if not user:
        return RedirectResponse("/login?next=/saved", 303)
    get_story(db, article_id)
    bookmark = db.scalar(
        select(Bookmark).where(
            Bookmark.user_id == user.id, Bookmark.article_id == article_id
        )
    )
    if bookmark:
        db.delete(bookmark)
    else:
        db.add(Bookmark(article_id=article_id, user_id=user.id))
    db.commit()
    if request.headers.get("accept") == "application/json":
        return {"saved": not bookmark}
    return RedirectResponse(back, 303)


@html_route("/login", ("GET", "POST"))
@html_route("/register", ("GET", "POST"))
def login(request: Request, form: Form, db: Database, user: Viewer):
    registering = request.url.path == "/register"
    next_page = destination(request.query_params.get("next"))
    if user:
        return RedirectResponse(next_page, 303)
    error = username = ""
    if request.method == "POST":
        username = form.get("username", "").strip()
        password = form.get("password", "")
        try:
            member = (create_user if registering else authenticate)(
                db, username, password
            )
            if member:
                if member.is_admin and next_page == "/":
                    next_page = "/admin"
                response = RedirectResponse(next_page, 303)
                response.set_cookie(
                    "session",
                    issue_token(db, member, "session"),
                    max_age=30 * 86400,
                    httponly=True,
                    samesite="lax",
                    secure=request.url.scheme == "https",
                )
                return response
            error = "That username or password is incorrect."
        except ValueError as exc:
            error = str(exc)
    return page(
        request,
        db,
        user,
        "auth",
        400 if error else 200,
        register=registering,
        username=username,
        error=error,
        next_page=next_page,
    )


@html_route("/logout", ("POST",))
def logout(request: Request, db: Database):
    if token := request.cookies.get("session"):
        revoke_token(db, token)
    response = RedirectResponse("/", 303)
    response.delete_cookie("session")
    return response


@html_route("/account", ("GET", "POST"))
def account(request: Request, form: Form, db: Database, user: Viewer):
    if not user:
        return RedirectResponse("/login?next=/account", 303)
    token = None
    if request.method == "POST":
        action = form.get("action")
        if action not in ("issue", "revoke"):
            raise HTTPException(400)
        revoke_all(db, user, "api")
        if action == "revoke":
            return RedirectResponse("/account?revoked=1", 303)
        token = issue_token(db, user, "api")
    return page(request, db, user, "account", token=token)


@html_route("/admin")
def newsroom(request: Request, db: Database, user: Viewer):
    if not user:
        return RedirectResponse("/login?next=/admin", 303)
    if not user.is_admin:
        raise HTTPException(404)
    return page(request, db, user, "admin", stories=db.scalars(ordered()).all())


def upload_photo(upload):
    if upload.size > 10 * 1024 * 1024:
        raise ValueError("Choose a photo smaller than 10 MB.")
    filename = f"{uuid4()}.jpg"
    try:
        with Image.open(upload.file, formats=("JPEG", "PNG", "WEBP")) as photo:
            if photo.width * photo.height > 24000000:
                raise ValueError("Please use a photo under 24 megapixels.")
            photo.thumbnail((2400, 2400))
            ImageOps.exif_transpose(photo).convert("RGB").save(
                Path("media") / filename, quality=90
            )
    except (OSError, Image.DecompressionBombError):
        raise ValueError("Choose a valid JPEG, PNG or WebP photo.")
    return "/media/" + filename


@html_route("/admin/new", ("GET", "POST"))
@html_route("/admin/edit/{article_id}", ("GET", "POST"))
def editor(
    request: Request,
    form: Form,
    db: Database,
    user: Viewer,
    article_id: ArticleId | None = None,
):
    if not user or not user.is_admin:
        raise HTTPException(404)
    existing = get_story(db, article_id) if article_id else None
    data = existing or {}
    error = ""
    if request.method == "POST":
        if form.get("action") == "delete" and existing:
            api.delete_article(db, existing)
            return RedirectResponse("/admin?deleted=1", 303)
        data = {key: form.get(key, "") for key in api.ArticleInput.model_fields}
        data["premium"] = "premium" in form
        try:
            incoming = api.ArticleInput(**data)
            upload = form.get("photo")
            if upload and upload.filename:
                incoming.image_url = upload_photo(upload)
            story = api.save_article(db, incoming, existing)
            return RedirectResponse(f"/article/{story.id}", 303)
        except ValidationError as exc:
            issue = exc.errors()[0]
            error = f"{issue['loc'][0].replace('_', ' ').capitalize()} — {issue['msg']}"
        except ValueError as exc:
            error = str(exc)
    return page(
        request,
        db,
        user,
        "editor",
        400 if error else 200,
        story=data,
        editing=bool(existing),
        error=error,
    )
