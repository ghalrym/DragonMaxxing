import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session, joinedload

from ..article_service import create_article, update_article
from ..auth import issue_token
from ..config import MEDIA_ROOT
from ..database import get_db
from ..dependencies import current_admin
from ..models import AccessToken, Article, Category, NewsletterSubscriber, User
from ..schemas import ArticleCreate, ArticleUpdate
from ..templating import navigation, templates
from .web import web_user

router = APIRouter(prefix="/admin", include_in_schema=False)
ALLOWED_IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}


def web_admin(request: Request, db: Session = Depends(get_db)) -> User:
    user = web_user(request, db)
    if not user:
        raise HTTPException(status_code=401)
    if user.role != "admin":
        raise HTTPException(status_code=403)
    return user


def render(request: Request, name: str, db: Session, admin: User, **context):
    return templates.TemplateResponse(name, {
        "request": request,
        "user": admin,
        "admin": admin,
        "nav_categories": navigation(db),
        "now": datetime.now(timezone.utc),
        **context,
    })


async def save_image(image: UploadFile | None) -> str | None:
    if not image or not image.filename:
        return None
    extension = ALLOWED_IMAGE_TYPES.get(image.content_type or "")
    if not extension:
        raise HTTPException(status_code=422, detail="Upload a JPEG, PNG, WebP, or GIF image")
    content = await image.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=422, detail="Images must be 5 MB or smaller")
    destination = MEDIA_ROOT / "uploads"
    destination.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}{extension}"
    (destination / filename).write_bytes(content)
    return f"/media/uploads/{filename}"


@router.get("")
def dashboard(request: Request, db: Session = Depends(get_db), admin: User = Depends(web_admin)):
    articles = db.query(Article).options(joinedload(Article.category)).order_by(Article.updated_at.desc()).all()
    return render(
        request,
        "admin/dashboard.html",
        db,
        admin,
        articles=articles,
        published_count=sum(a.status == "published" for a in articles),
        premium_count=sum(a.premium for a in articles),
        subscriber_count=db.query(NewsletterSubscriber).count(),
        reader_count=db.query(User).filter(User.role == "reader").count(),
    )


@router.get("/articles/new")
def new_article(request: Request, db: Session = Depends(get_db), admin: User = Depends(web_admin)):
    return render(request, "admin/editor.html", db, admin, article=None, categories=navigation(db))


@router.post("/articles/new")
async def create_article_web(
    request: Request,
    title: str = Form(...),
    slug: str = Form(""),
    dek: str = Form(""),
    author: str = Form(...),
    category_slug: str = Form(...),
    content: str = Form(...),
    image_alt: str = Form(""),
    premium: bool = Form(False),
    featured: bool = Form(False),
    status: str = Form("published"),
    image: UploadFile | None = File(None),
    db: Session = Depends(get_db),
    admin: User = Depends(web_admin),
):
    image_path = await save_image(image)
    data = ArticleCreate(
        title=title,
        slug=slug or None,
        dek=dek,
        author=author,
        category_slug=category_slug,
        content=content,
        image_path=image_path,
        image_alt=image_alt,
        premium=premium,
        featured=featured,
        status=status,
    )
    article = create_article(db, data)
    return RedirectResponse(f"/admin/articles/{article.slug}/edit?saved=1", 303)


@router.get("/articles/{slug}/edit")
def edit_article(request: Request, slug: str, db: Session = Depends(get_db), admin: User = Depends(web_admin)):
    article = db.query(Article).filter(Article.slug == slug).first()
    if not article:
        raise HTTPException(status_code=404)
    return render(request, "admin/editor.html", db, admin, article=article, categories=navigation(db), saved=request.query_params.get("saved"))


@router.post("/articles/{slug}/edit")
async def update_article_web(
    request: Request,
    slug: str,
    title: str = Form(...),
    new_slug: str = Form("", alias="slug"),
    dek: str = Form(""),
    author: str = Form(...),
    category_slug: str = Form(...),
    content: str = Form(...),
    image_alt: str = Form(""),
    premium: bool = Form(False),
    featured: bool = Form(False),
    status: str = Form("published"),
    image: UploadFile | None = File(None),
    db: Session = Depends(get_db),
    admin: User = Depends(web_admin),
):
    article = db.query(Article).filter(Article.slug == slug).first()
    if not article:
        raise HTTPException(status_code=404)
    image_path = await save_image(image)
    data = ArticleUpdate(
        title=title,
        slug=new_slug or article.slug,
        dek=dek,
        author=author,
        category_slug=category_slug,
        content=content,
        image_path=image_path if image_path is not None else article.image_path,
        image_alt=image_alt,
        premium=premium,
        featured=featured,
        status=status,
    )
    article = update_article(db, article, data)
    return RedirectResponse(f"/admin/articles/{article.slug}/edit?saved=1", 303)


@router.post("/articles/{slug}/premium")
def toggle_premium(slug: str, db: Session = Depends(get_db), admin: User = Depends(web_admin)):
    article = db.query(Article).filter(Article.slug == slug).first()
    if not article:
        raise HTTPException(status_code=404)
    article.premium = not article.premium
    db.commit()
    return RedirectResponse("/admin", 303)


@router.post("/articles/{slug}/status")
def toggle_status(slug: str, db: Session = Depends(get_db), admin: User = Depends(web_admin)):
    article = db.query(Article).filter(Article.slug == slug).first()
    if not article:
        raise HTTPException(status_code=404)
    article.status = "draft" if article.status == "published" else "published"
    if article.status == "published" and not article.published_at:
        article.published_at = datetime.now(timezone.utc)
    db.commit()
    return RedirectResponse("/admin", 303)


@router.post("/articles/{slug}/delete")
def delete_article(slug: str, db: Session = Depends(get_db), admin: User = Depends(web_admin)):
    article = db.query(Article).filter(Article.slug == slug).first()
    if article:
        db.delete(article)
        db.commit()
    return RedirectResponse("/admin", 303)


@router.get("/agents")
def agent_settings(request: Request, db: Session = Depends(get_db), admin: User = Depends(web_admin)):
    tokens = db.query(AccessToken).filter(AccessToken.user_id == admin.id).order_by(AccessToken.created_at.desc()).all()
    return render(request, "admin/agents.html", db, admin, tokens=tokens, new_token=None)


@router.post("/agents/tokens")
def create_agent_token(request: Request, label: str = Form("Newsroom agent"), db: Session = Depends(get_db), admin: User = Depends(web_admin)):
    raw, _ = issue_token(db, admin, label)
    tokens = db.query(AccessToken).filter(AccessToken.user_id == admin.id).order_by(AccessToken.created_at.desc()).all()
    return render(request, "admin/agents.html", db, admin, tokens=tokens, new_token=raw)
