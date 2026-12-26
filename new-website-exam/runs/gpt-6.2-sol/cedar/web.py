import io
import secrets
from urllib.parse import urlencode, urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from cedar.auth import (
    account_name, authenticate, browser_account, check_csrf, csrf_token, issue_key, passwords,
    valid_username,
)
from cedar.db import ROOT, UPLOAD_PATH, get_db
from cedar.models import AccessKey, Account, Article, Category
from cedar.news import NewsError, categories, find_article, markdown, newsroom_list, save_article
from cedar.schemas import ArticleInput


router = APIRouter(include_in_schema=False)
templates = Jinja2Templates(directory=ROOT / "cedar" / "templates")
templates.env.filters["story_date"] = lambda dt: f"{dt:%b} {dt.day}, {dt.year}"
templates.env.globals["urlencode"] = urlencode
Image.MAX_IMAGE_PIXELS = 24_000_000


def page(request, db, template, *, status_code=200, **context):
    response = templates.TemplateResponse(
        request, template, {
            "sections": categories(db),
            "viewer": browser_account(db, request),
            "csrf": csrf_token(request),
            **context,
        },
        status_code=status_code,
    )
    response.headers["Cache-Control"] = "private, no-store"
    return response


def redirect(path):
    response = RedirectResponse(path, status_code=303)
    response.headers["Cache-Control"] = "no-store"
    return response


def login_target(destination, mode="login"):
    return f"/{mode}?{urlencode({'next': destination})}"


def safe_next(candidate, default="/account"):
    if not candidate or not candidate.startswith("/") or candidate.startswith("//"):
        return default
    if "\\" in candidate or any(ord(char) < 32 for char in candidate):
        return default
    parts = urlsplit(candidate)
    return default if parts.scheme or parts.netloc else candidate


@router.get("/")
def homepage(request: Request, db=Depends(get_db)):
    stories, _ = newsroom_list(db, limit=8)
    lead = stories[0] if stories else None
    latest = [story for story in stories if not lead or story.id != lead.id][:4]
    premium, _ = newsroom_list(db, premium=True, limit=3)
    features = [story for story in stories if not story.premium and story != lead]
    return page(request, db, "home.html", lead=lead, latest=latest,
                premium_stories=premium, features=features)


@router.get("/category/{slug}")
def category_page(request: Request, slug: str, page_number: int = 1, db=Depends(get_db)):
    section = db.get(Category, slug)
    if section is None:
        raise HTTPException(404, "Section not found.")
    page_number = max(1, min(page_number, 10000))
    stories, total = newsroom_list(db, category=slug, limit=12, offset=(page_number - 1) * 12)
    return page(request, db, "listing.html", section=section, stories=stories,
                total=total, current=page_number, has_more=page_number * 12 < total)


@router.get("/search")
def search(request: Request, q: str = "", page_number: int = 1, db=Depends(get_db)):
    query = q.strip()[:100]
    page_number = max(1, min(page_number, 10000))
    stories, total = newsroom_list(db, query=query, limit=12, offset=(page_number - 1) * 12)
    return page(request, db, "listing.html", query=query, stories=stories,
                total=total, current=page_number, has_more=page_number * 12 < total)


@router.get("/articles/{slug}")
def article_page(request: Request, slug: str, db=Depends(get_db)):
    article = find_article(db, slug)
    locked = article.premium and browser_account(db, request) is None
    related, _ = newsroom_list(db, limit=7)
    related = sorted(
        (story for story in related if story.id != article.id),
        key=lambda story: story.category_slug != article.category_slug,
    )[:3]
    return page(request, db, "article.html", article=article, locked=locked,
                content=None if locked else markdown.render(article.body), related=related,
                login_url=login_target(request.url.path),
                signup_url=login_target(request.url.path, "signup"))


@router.get("/developers")
def developer_page(request: Request, db=Depends(get_db)):
    return page(request, db, "developers.html")


@router.get("/login")
@router.get("/signup")
def show_auth(request: Request, next: str = "", db=Depends(get_db)):
    next_path = safe_next(next)
    if browser_account(db, request):
        return redirect(next_path)
    return page(request, db, "auth.html", signup=request.url.path == "/signup",
                next_path=next_path, username="")


@router.post("/login")
@router.post("/signup")
async def submit_auth(request: Request, db=Depends(get_db)):
    async with request.form() as form:
        check_csrf(request, str(form.get("csrf", "")))
        username = account_name(str(form.get("username", "")))
        password = str(form.get("password", ""))
        next_path = safe_next(str(form.get("next", "")))

    signup = request.url.path == "/signup"
    account = None
    if signup:
        error = None
        if not valid_username(username):
            error = "Use 3–40 characters: letters, numbers, periods, hyphens or underscores."
        elif not 8 <= len(password) <= 128:
            error = "Use a password between 8 and 128 characters."
        else:
            password_hash = await run_in_threadpool(passwords.hash, password)
            account = Account(username=username, password_hash=password_hash)
            db.add(account)
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
                account = None
                error = "That username is already in use."
    else:
        account = await run_in_threadpool(authenticate, db, username, password)
        error = "That username or password didn’t match."
    if account is None:
        return page(request, db, "auth.html", status_code=400, signup=signup, error=error,
                    next_path=next_path, username=username, admin_login=next_path == "/admin")
    request.session.clear()
    request.session["account_id"] = account.id
    return redirect(next_path)


@router.post("/logout")
async def logout(request: Request):
    async with request.form() as form:
        check_csrf(request, str(form.get("csrf", "")))
    request.session.clear()
    return redirect("/")


@router.get("/account")
def account_page(request: Request, db=Depends(get_db)):
    account = browser_account(db, request)
    if not account:
        return redirect(login_target("/account"))
    return show_account(request, db, account)


def show_account(request, db, account, **context):
    keys = db.scalars(
        select(AccessKey).where(AccessKey.account_id == account.id)
        .order_by(AccessKey.created_at.desc(), AccessKey.id.desc())
    ).all()
    endpoint = str(request.base_url).rstrip("/")
    return page(request, db, "account.html", keys=keys, endpoint=endpoint, **context)


@router.post("/account/keys")
async def create_key(request: Request, db=Depends(get_db)):
    account = browser_account(db, request)
    if not account:
        return redirect(login_target("/account"))
    async with request.form() as form:
        check_csrf(request, str(form.get("csrf", "")))
        label = str(form.get("label", "")).strip()
    if not 1 <= len(label) <= 80:
        return show_account(request, db, account, status_code=400,
                            error="Enter a name of up to 80 characters for this key.")
    return show_account(request, db, account, new_key=issue_key(db, account, label))


@router.post("/account/keys/{key_id}/revoke")
async def revoke_key(request: Request, key_id: int, db=Depends(get_db)):
    account = browser_account(db, request)
    if not account:
        return redirect(login_target("/account"))
    async with request.form() as form:
        check_csrf(request, str(form.get("csrf", "")))
    key = db.get(AccessKey, key_id)
    if key and key.account_id == account.id:
        db.delete(key)
        db.commit()
    return redirect("/account?revoked=1")


def admin_only(request, db):
    account = browser_account(db, request)
    if account and not account.is_admin:
        raise HTTPException(404, "Page not found.")
    return account


@router.get("/admin")
def admin_home(request: Request, state: str = "", db=Depends(get_db)):
    if not admin_only(request, db):
        return page(request, db, "auth.html", admin_login=True, next_path="/admin", username="")
    statement = select(Article).order_by(Article.updated_at.desc(), Article.id.desc())
    if state == "drafts":
        statement = statement.where(Article.published_at.is_(None))
    if state == "published":
        statement = statement.where(Article.published_at.is_not(None))
    stories = db.scalars(statement).all()
    return page(request, db, "admin.html", stories=stories, state=state)


@router.get("/admin/new")
@router.get("/admin/edit/{slug}")
def admin_editor(request: Request, slug: str | None = None, db=Depends(get_db)):
    if not admin_only(request, db):
        return redirect("/admin")
    article = find_article(db, slug, include_drafts=True) if slug else None
    return page(request, db, "editor.html", story=article, values=None)


def store_image(data):
    if len(data) > 8 * 1024 * 1024:
        raise NewsError("Use an image smaller than 8 MB.", 422)
    name = f"{secrets.token_hex(16)}.jpg"
    try:
        with Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as source:
            if source.width * source.height > Image.MAX_IMAGE_PIXELS:
                raise NewsError("Use a cover image under 24 megapixels.", 422)
            image = ImageOps.exif_transpose(source).convert("RGB")
            image.thumbnail((1800, 1800))
            buffer = io.BytesIO()
            image.save(buffer, "JPEG", quality=88, optimize=True)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise NewsError("Upload a readable JPEG, PNG or WebP image.", 422) from exc
    (UPLOAD_PATH / name).write_bytes(buffer.getvalue())
    return name


@router.post("/admin/new")
@router.post("/admin/edit/{slug}")
async def admin_save(request: Request, slug: str | None = None, db=Depends(get_db)):
    if not admin_only(request, db):
        return redirect("/admin")
    article = find_article(db, slug, include_drafts=True) if slug else None
    upload_name = None
    async with request.form(max_files=1, max_fields=20, max_part_size=200_000) as form:
        check_csrf(request, str(form.get("csrf", "")))
        values = {
            field: str(form.get(field, ""))
            for field in ("title", "summary", "body", "byline", "category_slug", "image_url", "image_alt")
        }
        values["premium"] = form.get("premium") == "on"
        values["published"] = form.get("action") == "publish"
        submitted = values.copy()
        try:
            fields = ArticleInput.model_validate(values)
            upload = form.get("image")
            if isinstance(upload, UploadFile) and upload.filename:
                data = await upload.read(8 * 1024 * 1024 + 1)
                upload_name = await run_in_threadpool(store_image, data)
                fields.image_url = f"/media/uploads/{upload_name}"
            saved = save_article(db, fields, article)
        except (NewsError, ValidationError) as exc:
            if upload_name:
                (UPLOAD_PATH / upload_name).unlink(missing_ok=True)
            error = str(exc)
            if isinstance(exc, ValidationError):
                first = exc.errors()[0]
                field = str(first["loc"][0]).replace("_", " ").capitalize() if first["loc"] else "Story"
                error = f"{field}: {first['msg']}"
            return page(request, db, "editor.html", status_code=exc.status_code if isinstance(exc, NewsError) else 422,
                        story=article, values=submitted, error=error)
    params = urlencode({"saved": "published" if saved.published_at else "draft"})
    return redirect(f"/admin?{params}")
