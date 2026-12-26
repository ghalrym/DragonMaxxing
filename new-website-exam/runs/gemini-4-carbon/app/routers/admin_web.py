import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import get_db
from app.markdown_utils import extract_summary, render_markdown_safe
from app.models import ApiToken, Article, Category, McpActivityLog, User
from app.security import (
    create_session_cookie_value,
    decrypt_api_token,
    get_optional_user,
    issue_api_token,
    verify_password,
)
from app.seed import ensure_unique_article_slug, get_or_create_category
from app.template_env import build_public_context, templates

# Strictly hidden from OpenAPI schema and never linked from any public template
router = APIRouter(prefix="/admin", include_in_schema=False)

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg"}

SEED_GALLERY_CHOICES = [
    ("/media/seed/bridge_lanterns.jpg", "Covered Bridge Lantern Walk"),
    ("/media/seed/mill_creek.jpg", "Mill Creek Tannery Spillway"),
    ("/media/seed/sourdough_bakery.jpg", "Harbor Hearth Sourdough Loaves"),
    ("/media/seed/old_depot.jpg", "1912 Cedarbrook Brick Rail Depot"),
    ("/media/seed/observatory.jpg", "Balsam Hill 1964 Brass Observatory"),
    ("/media/seed/winter_ferry.jpg", "M/V Cedar Belle Winter Ferry"),
    ("/media/seed/timber_tract.jpg", "North Ridge Douglas Fir Watershed"),
    ("/media/seed/maple_trail.jpg", "Maple Hollow Golden Forest Loop"),
]


def _check_admin_access(
    request: Request, db: Session, current_user: Optional[User]
) -> Optional[Response]:
    """Enforce admin-only access on /admin routes.
    - Unauthenticated -> 303 redirect to /admin/login
    - Authenticated non-admin reader -> 403 Forbidden
    - Authenticated admin -> None (proceed)
    """
    if current_user is None:
        return RedirectResponse(url="/admin/login", status_code=303)
    if not current_user.is_admin:
        ctx = build_public_context(
            request,
            db,
            current_user,
            status_code=403,
            error_title="403 — Restricted Area",
            error_message="This route is restricted and is not accessible to reader accounts.",
        )
        return templates.TemplateResponse(
            request=request, name="error.html", context=ctx, status_code=403
        )
    return None


def _save_uploaded_image(upload: Optional[UploadFile]) -> Optional[str]:
    if upload is None or not upload.filename:
        return None
    ext = Path(upload.filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        return None
    dest_dir = Path(settings.media_upload_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    unique_name = f"{datetime.now(timezone.utc).strftime('%Y%m%d')}_{uuid.uuid4().hex[:10]}{ext}"
    dest_path = dest_dir / unique_name
    with dest_path.open("wb") as out_file:
        shutil.copyfileobj(upload.file, out_file)
    return f"/media/uploads/{unique_name}"


@router.get("/login", response_class=HTMLResponse)
def admin_login_page(
    request: Request,
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    if current_user is not None and current_user.is_admin:
        return RedirectResponse(url="/admin", status_code=303)
    return templates.TemplateResponse(
        request=request,
        name="admin/login.html",
        context={
            "request": request,
            "site_name": settings.app_name,
            "error": None,
            "current_user": current_user,
        },
    )


@router.post("/login", response_class=HTMLResponse)
def admin_login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
) -> Response:
    clean_username = username.strip()
    user = db.scalar(select(User).where(func.lower(User.username) == clean_username.lower()))

    if user is None or not verify_password(password, user.password_hash):
        return templates.TemplateResponse(
            request=request,
            name="admin/login.html",
            context={
                "request": request,
                "site_name": settings.app_name,
                "error": "Invalid Pressroom credentials.",
                "current_user": None,
            },
            status_code=401,
        )

    if not user.is_admin:
        return templates.TemplateResponse(
            request=request,
            name="admin/login.html",
            context={
                "request": request,
                "site_name": settings.app_name,
                "error": "Access Denied: Reader accounts do not have Pressroom Administrator privileges.",
                "current_user": None,
            },
            status_code=403,
        )

    resp = RedirectResponse(url="/admin", status_code=303)
    resp.set_cookie(
        key=settings.session_cookie_name,
        value=create_session_cookie_value(user.id),
        max_age=settings.session_max_age_seconds,
        httponly=True,
        samesite="lax",
        path="/",
    )
    return resp


@router.post("/logout")
def admin_logout() -> Response:
    resp = RedirectResponse(url="/", status_code=303)
    resp.delete_cookie(key=settings.session_cookie_name, path="/")
    return resp


@router.get("", response_class=HTMLResponse)
@router.get("/", response_class=HTMLResponse)
def admin_dashboard(
    request: Request,
    notice: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    guard = _check_admin_access(request, db, current_user)
    if guard is not None:
        return guard
    assert current_user is not None

    articles = db.scalars(
        select(Article)
        .options(joinedload(Article.category))
        .order_by(Article.published_at.desc(), Article.id.desc())
    ).all()

    categories = db.scalars(
        select(Category).order_by(Category.display_order.asc(), Category.name.asc())
    ).all()

    admin_tokens_orm = db.scalars(
        select(ApiToken)
        .where(ApiToken.user_id == current_user.id, ApiToken.is_active.is_(True))
        .order_by(ApiToken.created_at.desc())
    ).all()
    if not admin_tokens_orm:
        tok_obj, _ = issue_api_token(db, current_user, name="Pressroom Admin MCP Key")
        admin_tokens_orm = [tok_obj]

    admin_tokens = [
        {
            "id": t.id,
            "name": t.name,
            "token_prefix": t.token_prefix,
            "raw_token": decrypt_api_token(t.token_encrypted),
            "last_used_at": t.last_used_at,
            "created_at": t.created_at,
        }
        for t in admin_tokens_orm
    ]
    primary_admin_token = admin_tokens[0]["raw_token"] if admin_tokens else ""

    mcp_logs = db.scalars(
        select(McpActivityLog)
        .options(joinedload(McpActivityLog.user))
        .order_by(McpActivityLog.created_at.desc())
        .limit(15)
    ).all()

    reader_count = db.scalar(select(func.count(User.id)).where(User.is_admin.is_(False))) or 0
    active_tokens_total = (
        db.scalar(select(func.count(ApiToken.id)).where(ApiToken.is_active.is_(True))) or 0
    )
    total_views = sum(a.views_count for a in articles)
    total_sparks = sum(a.sparks_count for a in articles)

    return templates.TemplateResponse(
        request=request,
        name="admin/dashboard.html",
        context={
            "request": request,
            "site_name": settings.app_name,
            "site_base_url": settings.site_base_url.rstrip("/"),
            "current_user": current_user,
            "articles": articles,
            "categories": categories,
            "admin_tokens": admin_tokens,
            "primary_admin_token": primary_admin_token,
            "mcp_logs": mcp_logs,
            "notice": notice,
            "metrics": {
                "total_articles": len(articles),
                "published_articles": sum(1 for a in articles if a.is_published),
                "premium_articles": sum(1 for a in articles if a.is_premium),
                "free_articles": sum(1 for a in articles if not a.is_premium),
                "mcp_posted_articles": sum(1 for a in articles if a.created_via == "admin_mcp"),
                "readers": int(reader_count),
                "active_tokens": int(active_tokens_total),
                "total_views": total_views,
                "total_sparks": total_sparks,
            },
        },
    )


@router.get("/articles/new", response_class=HTMLResponse)
def admin_new_article_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    guard = _check_admin_access(request, db, current_user)
    if guard is not None:
        return guard

    categories = db.scalars(
        select(Category).order_by(Category.display_order.asc(), Category.name.asc())
    ).all()

    return templates.TemplateResponse(
        request=request,
        name="admin/editor.html",
        context={
            "request": request,
            "site_name": settings.app_name,
            "current_user": current_user,
            "categories": categories,
            "gallery_choices": SEED_GALLERY_CHOICES,
            "article": None,
            "error": None,
        },
    )


@router.post("/articles/new", response_class=HTMLResponse)
def admin_create_article_submit(
    request: Request,
    title: str = Form(...),
    author: str = Form(default="Cedarbrook Pressroom Desk"),
    category_name: str = Form(default="Community & Events"),
    new_category_name: str = Form(default=""),
    summary: str = Form(default=""),
    content: str = Form(...),
    location_tag: str = Form(default="Cedarbrook Valley"),
    image_url: str = Form(default=""),
    image_alt: str = Form(default=""),
    image_file: Optional[UploadFile] = File(default=None),
    is_premium: Optional[str] = Form(default=None),
    is_featured: Optional[str] = Form(default=None),
    is_published: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    guard = _check_admin_access(request, db, current_user)
    if guard is not None:
        return guard
    assert current_user is not None

    clean_title = title.strip()
    clean_content = content.strip()
    if not clean_title or not clean_content:
        categories = db.scalars(select(Category).order_by(Category.display_order.asc())).all()
        return templates.TemplateResponse(
            request=request,
            name="admin/editor.html",
            context={
                "request": request,
                "site_name": settings.app_name,
                "current_user": current_user,
                "categories": categories,
                "gallery_choices": SEED_GALLERY_CHOICES,
                "article": None,
                "error": "Headline and Markdown body are required.",
            },
            status_code=400,
        )

    chosen_cat_name = new_category_name.strip() or category_name.strip() or "Community & Events"
    category = get_or_create_category(db, chosen_cat_name)

    uploaded_path = _save_uploaded_image(image_file)
    final_image_url = uploaded_path or image_url.strip() or "/media/seed/bridge_lanterns.jpg"
    final_image_alt = image_alt.strip() or f"Editorial photograph for {clean_title}"
    final_summary = summary.strip() or extract_summary(clean_content, max_chars=250)

    article = Article(
        title=clean_title,
        slug=ensure_unique_article_slug(db, clean_title),
        summary=final_summary,
        content=clean_content,
        author=author.strip() or "Cedarbrook Pressroom Desk",
        category_id=category.id,
        author_user_id=current_user.id,
        image_url=final_image_url,
        image_alt=final_image_alt,
        location_tag=location_tag.strip() or "Cedarbrook Valley",
        map_x=50.0,
        map_y=50.0,
        is_premium=(is_premium is not None and is_premium.lower() in {"on", "true", "1", "yes"}),
        is_featured=(is_featured is not None and is_featured.lower() in {"on", "true", "1", "yes"}),
        is_published=(is_published is not None and is_published.lower() in {"on", "true", "1", "yes"}),
        created_via="admin_web",
        published_at=datetime.now(timezone.utc),
    )
    db.add(article)
    db.commit()
    return RedirectResponse(url="/admin?notice=created", status_code=303)


@router.get("/articles/{article_id}/edit", response_class=HTMLResponse)
def admin_edit_article_page(
    request: Request,
    article_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    guard = _check_admin_access(request, db, current_user)
    if guard is not None:
        return guard

    article = db.scalar(
        select(Article).options(joinedload(Article.category)).where(Article.id == article_id)
    )
    if article is None:
        return RedirectResponse(url="/admin?notice=notfound", status_code=303)

    categories = db.scalars(
        select(Category).order_by(Category.display_order.asc(), Category.name.asc())
    ).all()

    return templates.TemplateResponse(
        request=request,
        name="admin/editor.html",
        context={
            "request": request,
            "site_name": settings.app_name,
            "current_user": current_user,
            "categories": categories,
            "gallery_choices": SEED_GALLERY_CHOICES,
            "article": article,
            "error": None,
        },
    )


@router.post("/articles/{article_id}/edit", response_class=HTMLResponse)
def admin_edit_article_submit(
    request: Request,
    article_id: int,
    title: str = Form(...),
    author: str = Form(...),
    category_name: str = Form(...),
    new_category_name: str = Form(default=""),
    summary: str = Form(default=""),
    content: str = Form(...),
    location_tag: str = Form(default="Cedarbrook Valley"),
    image_url: str = Form(default=""),
    image_alt: str = Form(default=""),
    image_file: Optional[UploadFile] = File(default=None),
    is_premium: Optional[str] = Form(default=None),
    is_featured: Optional[str] = Form(default=None),
    is_published: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    guard = _check_admin_access(request, db, current_user)
    if guard is not None:
        return guard

    article = db.get(Article, article_id)
    if article is None:
        return RedirectResponse(url="/admin?notice=notfound", status_code=303)

    chosen_cat_name = new_category_name.strip() or category_name.strip() or "Community & Events"
    category = get_or_create_category(db, chosen_cat_name)
    uploaded_path = _save_uploaded_image(image_file)

    article.title = title.strip() or article.title
    article.author = author.strip() or article.author
    article.category_id = category.id
    article.content = content.strip() or article.content
    article.summary = summary.strip() or extract_summary(article.content, max_chars=250)
    article.location_tag = location_tag.strip() or "Cedarbrook Valley"
    if uploaded_path:
        article.image_url = uploaded_path
    elif image_url.strip():
        article.image_url = image_url.strip()
    article.image_alt = image_alt.strip() or article.image_alt
    article.is_premium = is_premium is not None and is_premium.lower() in {"on", "true", "1", "yes"}
    article.is_featured = is_featured is not None and is_featured.lower() in {"on", "true", "1", "yes"}
    article.is_published = is_published is not None and is_published.lower() in {"on", "true", "1", "yes"}

    db.commit()
    return RedirectResponse(url="/admin?notice=updated", status_code=303)


@router.post("/articles/{article_id}/toggle-premium")
def admin_toggle_premium(
    request: Request,
    article_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    guard = _check_admin_access(request, db, current_user)
    if guard is not None:
        if "application/json" in request.headers.get("accept", ""):
            return JSONResponse(status_code=403, content={"error": "Admin authentication required."})
        return guard

    article = db.get(Article, article_id)
    if article is None:
        if "application/json" in request.headers.get("accept", ""):
            return JSONResponse(status_code=404, content={"error": "Article not found."})
        return RedirectResponse(url="/admin?notice=notfound", status_code=303)

    article.is_premium = not article.is_premium
    db.commit()

    if "application/json" in request.headers.get("accept", ""):
        return JSONResponse(
            content={
                "id": article.id,
                "slug": article.slug,
                "is_premium": article.is_premium,
                "label": "Subscriber Exclusive" if article.is_premium else "Free Public",
            }
        )
    return RedirectResponse(url="/admin?notice=toggled", status_code=303)


@router.post("/articles/{article_id}/toggle-featured")
def admin_toggle_featured(
    request: Request,
    article_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    guard = _check_admin_access(request, db, current_user)
    if guard is not None:
        return guard
    article = db.get(Article, article_id)
    if article is not None:
        article.is_featured = not article.is_featured
        db.commit()
    return RedirectResponse(url="/admin", status_code=303)


@router.post("/articles/{article_id}/delete")
def admin_delete_article(
    request: Request,
    article_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    guard = _check_admin_access(request, db, current_user)
    if guard is not None:
        return guard
    article = db.get(Article, article_id)
    if article is not None:
        db.delete(article)
        db.commit()
    return RedirectResponse(url="/admin?notice=deleted", status_code=303)


@router.post("/preview-markdown")
async def admin_preview_markdown(
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    guard = _check_admin_access(request, db, current_user)
    if guard is not None:
        return JSONResponse(status_code=403, content={"error": "Forbidden"})
    payload = await request.json()
    md_text = str(payload.get("content", ""))
    return JSONResponse(content={"html": render_markdown_safe(md_text)})


@router.post("/tokens")
def admin_create_mcp_token(
    request: Request,
    name: str = Form(default="Admin Publishing Agent"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    guard = _check_admin_access(request, db, current_user)
    if guard is not None:
        return guard
    assert current_user is not None
    issue_api_token(db, current_user, name=name.strip() or "Admin Publishing Agent")
    return RedirectResponse(url="/admin?notice=token_created#mcp-pressroom", status_code=303)


@router.post("/tokens/{token_id}/revoke")
def admin_revoke_mcp_token(
    request: Request,
    token_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    guard = _check_admin_access(request, db, current_user)
    if guard is not None:
        return guard
    assert current_user is not None
    tok = db.scalar(
        select(ApiToken).where(ApiToken.id == token_id, ApiToken.user_id == current_user.id)
    )
    if tok is not None:
        db.delete(tok)
        db.commit()
    return RedirectResponse(url="/admin#mcp-pressroom", status_code=303)
