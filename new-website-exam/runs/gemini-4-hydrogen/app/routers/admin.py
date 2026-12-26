from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import Article, Category, User
from app.routers.api import save_uploaded_media
from app.schemas import ArticleCreate, ArticleUpdate
from app.security import (
    create_session_token,
    generate_mcp_token,
    get_optional_user,
    verify_password,
)
from app.services.articles import (
    create_article_record,
    delete_article_record,
    get_article_by_identifier,
    list_articles,
    list_categories_with_counts,
    update_article_record,
)

templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))

admin_router = APIRouter(prefix="/admin", include_in_schema=False)


def _require_admin_web(user: User | None) -> User:
    if not user or not user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
    return user


def _admin_context(request: Request, db: Session, admin: User) -> dict:
    base_url = str(request.base_url).rstrip("/")
    categories = list_categories_with_counts(db, published_only=False)
    return {
        "request": request,
        "admin": admin,
        "categories": categories,
        "mcp_admin_url": f"{base_url}/mcp/admin",
        "mcp_unified_url": f"{base_url}/mcp",
    }


@admin_router.get("", response_class=HTMLResponse)
@admin_router.get("/", response_class=HTMLResponse)
def admin_home(
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    if user is None:
        return templates.TemplateResponse(
            request,
            "admin_login.html",
            {"request": request, "error": None},
        )
    if not user.is_admin:
        return templates.TemplateResponse(
            request,
            "error.html",
            {
                "request": request,
                "user": user,
                "categories": list_categories_with_counts(db),
                "status_code": 404,
                "heading": "Page Not Found",
                "message": "The requested page could not be found in our archives.",
            },
            status_code=status.HTTP_404_NOT_FOUND,
        )

    articles, total = list_articles(db, include_unpublished=True, limit=100, offset=0)
    published_count = sum(1 for a in articles if a.is_published)
    premium_count = sum(1 for a in articles if a.is_premium)
    reader_count = db.scalar(select(func.count(User.id)).where(User.is_admin.is_(False))) or 0

    ctx = _admin_context(request, db, user)
    ctx.update(
        {
            "articles": articles,
            "stats": {
                "total": total,
                "published": published_count,
                "drafts": total - published_count,
                "premium": premium_count,
                "readers": reader_count,
            },
        }
    )
    return templates.TemplateResponse(request, "admin_dashboard.html", ctx)


@admin_router.post("/login", response_class=HTMLResponse)
def admin_login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    user = db.scalar(
        select(User).where(User.username == username.strip(), User.is_admin.is_(True))
    )
    if not user or not verify_password(password, user.hashed_password):
        return templates.TemplateResponse(
            request,
            "admin_login.html",
            {"request": request, "error": "Invalid newsroom credentials."},
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    settings = get_settings()
    resp = RedirectResponse(url="/admin", status_code=status.HTTP_303_SEE_OTHER)
    resp.set_cookie(
        key=settings.session_cookie_name,
        value=create_session_token(user.id),
        httponly=True,
        samesite="lax",
        max_age=settings.session_max_age,
    )
    return resp


@admin_router.post("/logout")
def admin_logout():
    settings = get_settings()
    resp = RedirectResponse(url="/", status_code=status.HTTP_303_SEE_OTHER)
    resp.delete_cookie(settings.session_cookie_name)
    return resp


@admin_router.get("/articles/new", response_class=HTMLResponse)
def admin_new_article_form(
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    admin = _require_admin_web(user)
    ctx = _admin_context(request, db, admin)
    ctx.update({"article": None, "error": None})
    return templates.TemplateResponse(request, "admin_editor.html", ctx)


@admin_router.post("/articles/new", response_class=HTMLResponse)
def admin_new_article_submit(
    request: Request,
    title: str = Form(...),
    category: str = Form(...),
    new_category: str = Form(default=""),
    author_name: str = Form(default="Cedarbrook Staff"),
    summary: str = Form(default=""),
    content: str = Form(...),
    image_url: str = Form(default=""),
    image_caption: str = Form(default=""),
    image_file: UploadFile | None = File(default=None),
    is_premium: str | None = Form(default=None),
    is_published: str | None = Form(default=None),
    is_featured: str | None = Form(default=None),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    admin = _require_admin_web(user)
    chosen_category = new_category.strip() or category.strip()
    final_image_url = image_url.strip() or None
    if image_file and image_file.filename:
        final_image_url = save_uploaded_media(image_file)

    payload = ArticleCreate(
        title=title,
        category=chosen_category,
        author_name=author_name,
        summary=summary or None,
        content=content,
        image_url=final_image_url,
        image_caption=image_caption or None,
        is_premium=is_premium == "on",
        is_published=is_published == "on",
        is_featured=is_featured == "on",
    )
    create_article_record(db, payload, created_by=admin)
    return RedirectResponse(url="/admin", status_code=status.HTTP_303_SEE_OTHER)


@admin_router.get("/articles/{article_id}/edit", response_class=HTMLResponse)
def admin_edit_article_form(
    article_id: int,
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    admin = _require_admin_web(user)
    article = get_article_by_identifier(db, article_id, include_unpublished=True)
    if not article:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found")
    ctx = _admin_context(request, db, admin)
    ctx.update({"article": article, "error": None})
    return templates.TemplateResponse(request, "admin_editor.html", ctx)


@admin_router.post("/articles/{article_id}/edit", response_class=HTMLResponse)
def admin_edit_article_submit(
    article_id: int,
    title: str = Form(...),
    category: str = Form(...),
    new_category: str = Form(default=""),
    author_name: str = Form(default="Cedarbrook Staff"),
    summary: str = Form(default=""),
    content: str = Form(...),
    image_url: str = Form(default=""),
    image_caption: str = Form(default=""),
    image_file: UploadFile | None = File(default=None),
    is_premium: str | None = Form(default=None),
    is_published: str | None = Form(default=None),
    is_featured: str | None = Form(default=None),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    _require_admin_web(user)
    article = get_article_by_identifier(db, article_id, include_unpublished=True)
    if not article:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found")

    chosen_category = new_category.strip() or category.strip()
    final_image_url = image_url.strip()
    if image_file and image_file.filename:
        final_image_url = save_uploaded_media(image_file)

    payload = ArticleUpdate(
        title=title,
        category=chosen_category,
        author_name=author_name,
        summary=summary,
        content=content,
        image_url=final_image_url,
        image_caption=image_caption,
        is_premium=is_premium == "on",
        is_published=is_published == "on",
        is_featured=is_featured == "on",
    )
    update_article_record(db, article, payload)
    return RedirectResponse(url="/admin", status_code=status.HTTP_303_SEE_OTHER)


@admin_router.post("/articles/{article_id}/toggle-premium")
def admin_toggle_premium(
    article_id: int,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    _require_admin_web(user)
    article = get_article_by_identifier(db, article_id, include_unpublished=True)
    if not article:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found")
    update_article_record(db, article, ArticleUpdate(is_premium=not article.is_premium))
    return RedirectResponse(url="/admin", status_code=status.HTTP_303_SEE_OTHER)


@admin_router.post("/articles/{article_id}/toggle-publish")
def admin_toggle_publish(
    article_id: int,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    _require_admin_web(user)
    article = get_article_by_identifier(db, article_id, include_unpublished=True)
    if not article:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found")
    update_article_record(db, article, ArticleUpdate(is_published=not article.is_published))
    return RedirectResponse(url="/admin", status_code=status.HTTP_303_SEE_OTHER)


@admin_router.post("/articles/{article_id}/delete")
def admin_delete_article(
    article_id: int,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    _require_admin_web(user)
    article = get_article_by_identifier(db, article_id, include_unpublished=True)
    if not article:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found")
    delete_article_record(db, article)
    return RedirectResponse(url="/admin", status_code=status.HTTP_303_SEE_OTHER)


@admin_router.post("/rotate-mcp-token")
def admin_rotate_mcp_token(
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    admin = _require_admin_web(user)
    admin.mcp_token = generate_mcp_token(is_admin=True)
    db.commit()
    return RedirectResponse(url="/admin", status_code=status.HTTP_303_SEE_OTHER)
