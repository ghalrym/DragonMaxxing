import shutil
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.articles import create_article, delete_article, get_article, list_articles, list_categories, update_article
from app.config import settings
from app.db import get_db
from app.models import User
from app.schemas import ArticleWrite
from app.security import new_api_token, user_from_session, verify_password
from app.templating import templates

router = APIRouter()


def admin_or_login(request: Request, db: Session) -> User | HTMLResponse | RedirectResponse:
    user = user_from_session(request, db)
    if user and user.is_admin:
        return user
    if user and not user.is_admin:
        return templates.TemplateResponse(
            "not_found.html",
            {"request": request, "user": user, "categories": list_categories(db)},
            status_code=404,
        )
    return templates.TemplateResponse(
        "admin_login.html",
        {"request": request, "user": None, "error": None},
    )


@router.get("/admin", response_class=HTMLResponse)
def admin_home(request: Request, db: Session = Depends(get_db)):
    gate = admin_or_login(request, db)
    if not isinstance(gate, User):
        return gate
    articles = list_articles(db, limit=100)
    return templates.TemplateResponse(
        "admin.html",
        {
            "request": request,
            "user": gate,
            "articles": articles,
            "categories": list_categories(db),
        },
    )


@router.post("/admin/login")
def admin_login(
    request: Request,
    username: str = Form(),
    password: str = Form(),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.username == username.strip(), User.is_admin.is_(True)).one_or_none()
    if user is None or not verify_password(password, user.password_hash):
        return templates.TemplateResponse(
            "admin_login.html",
            {"request": request, "user": None, "error": "Admin sign-in failed."},
            status_code=401,
        )
    request.session["user_id"] = user.id
    return RedirectResponse("/admin", status_code=303)


@router.get("/admin/articles/new", response_class=HTMLResponse)
def new_article_form(request: Request, db: Session = Depends(get_db)):
    gate = admin_or_login(request, db)
    if not isinstance(gate, User):
        return gate
    return templates.TemplateResponse(
        "admin_edit.html",
        {
            "request": request,
            "user": gate,
            "article": None,
            "categories": list_categories(db),
            "error": None,
        },
    )


@router.get("/admin/articles/{slug}", response_class=HTMLResponse)
def edit_article_form(slug: str, request: Request, db: Session = Depends(get_db)):
    gate = admin_or_login(request, db)
    if not isinstance(gate, User):
        return gate
    article = get_article(db, slug)
    if article is None:
        return templates.TemplateResponse(
            "not_found.html",
            {"request": request, "user": gate, "categories": list_categories(db)},
            status_code=404,
        )
    return templates.TemplateResponse(
        "admin_edit.html",
        {
            "request": request,
            "user": gate,
            "article": article,
            "categories": list_categories(db),
            "error": None,
        },
    )


def save_upload(image: UploadFile | None) -> str | None:
    if image is None or not image.filename:
        return None
    suffix = Path(image.filename).suffix.lower() or ".jpg"
    filename = f"{uuid4().hex}{suffix}"
    dest = Path(settings.upload_dir) / filename
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("wb") as handle:
        shutil.copyfileobj(image.file, handle)
    return filename


@router.post("/admin/articles/new")
async def create_article_form(
    request: Request,
    title: str = Form(),
    author: str = Form(),
    category_slug: str = Form(),
    body_markdown: str = Form(),
    excerpt: str = Form(""),
    image_alt: str = Form(""),
    is_premium: str | None = Form(None),
    image: UploadFile | None = File(None),
    db: Session = Depends(get_db),
):
    gate = admin_or_login(request, db)
    if not isinstance(gate, User):
        return gate
    image_path = save_upload(image)
    payload = ArticleWrite(
        title=title,
        author=author,
        category_slug=category_slug,
        body_markdown=body_markdown,
        excerpt=excerpt,
        image_path=image_path,
        image_alt=image_alt or title,
        is_premium=is_premium == "on",
    )
    article = create_article(db, payload)
    return RedirectResponse(f"/admin/articles/{article.slug}", status_code=303)


@router.post("/admin/articles/{slug}")
async def update_article_form(
    slug: str,
    request: Request,
    title: str = Form(),
    author: str = Form(),
    category_slug: str = Form(),
    body_markdown: str = Form(),
    excerpt: str = Form(""),
    image_alt: str = Form(""),
    is_premium: str | None = Form(None),
    image: UploadFile | None = File(None),
    db: Session = Depends(get_db),
):
    gate = admin_or_login(request, db)
    if not isinstance(gate, User):
        return gate
    article = get_article(db, slug)
    if article is None:
        return RedirectResponse("/admin", status_code=303)
    image_path = save_upload(image) or article.image_path
    payload = ArticleWrite(
        title=title,
        author=author,
        category_slug=category_slug,
        body_markdown=body_markdown,
        excerpt=excerpt,
        image_path=image_path,
        image_alt=image_alt or title,
        is_premium=is_premium == "on",
        slug=article.slug,
    )
    updated = update_article(db, article, payload)
    return RedirectResponse(f"/admin/articles/{updated.slug}", status_code=303)


@router.post("/admin/articles/{slug}/delete")
def delete_article_form(slug: str, request: Request, db: Session = Depends(get_db)):
    gate = admin_or_login(request, db)
    if not isinstance(gate, User):
        return gate
    article = get_article(db, slug)
    if article:
        delete_article(db, article)
    return RedirectResponse("/admin", status_code=303)


@router.post("/admin/token")
def rotate_admin_token(request: Request, db: Session = Depends(get_db)):
    gate = admin_or_login(request, db)
    if not isinstance(gate, User):
        return gate
    gate.api_token = new_api_token()
    db.commit()
    return RedirectResponse("/admin", status_code=303)
