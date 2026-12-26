from datetime import datetime, timezone
from pathlib import Path
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.models import AgentAuditLog, ApiToken, Article, Category, User
from app.security import (
    clear_admin_session,
    generate_api_token,
    get_current_admin,
    set_admin_session,
    verify_password,
)
from app.templating import templates
from app.utils import (
    build_excerpt,
    ensure_unique_article_slug,
    ensure_unique_category_slug,
    estimate_reading_time,
    list_available_media,
    render_markdown,
    validate_upload_extension,
)

settings = get_settings()
router = APIRouter(prefix="/admin", include_in_schema=False)


def _require_admin_html(request: Request, db: Session) -> User | None:
    return get_current_admin(request, db)


def _admin_ctx(request: Request, admin: User, **extra) -> dict:
    ctx = {
        "request": request,
        "admin_user": admin,
        "now_year": datetime.now(timezone.utc).year,
        "active_nav": "dashboard",
    }
    ctx.update(extra)
    return ctx


def _log_admin_action(
    db: Session, admin: User, action: str, target_type: str, target_id: str, summary: str
) -> None:
    db.add(
        AgentAuditLog(
            user_id=admin.id,
            channel="web_admin",
            action=action,
            target_type=target_type,
            target_id=target_id,
            summary=summary,
        )
    )


# --- Admin Auth ---

@router.get("/login", response_class=HTMLResponse)
def admin_login_page(request: Request, db: Session = Depends(get_db)) -> Response:
    if get_current_admin(request, db):
        return RedirectResponse(url="/admin", status_code=303)
    return templates.TemplateResponse(
        request=request,
        name="admin/login.html",
        context={"request": request, "error": None, "username": ""},
    )


@router.post("/login", response_class=HTMLResponse)
def admin_login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
) -> Response:
    user = db.scalar(
        select(User).where(
            func.lower(User.username) == username.strip().lower(),
            User.is_admin.is_(True),
        )
    )
    if not user or not user.is_active or not verify_password(password, user.password_hash):
        return templates.TemplateResponse(
            request=request,
            name="admin/login.html",
            status_code=401,
            context={
                "request": request,
                "error": "Invalid editor credentials.",
                "username": username.strip(),
            },
        )
    resp = RedirectResponse(url="/admin", status_code=303)
    set_admin_session(resp, user.id)
    return resp


@router.post("/logout")
def admin_logout() -> Response:
    resp = RedirectResponse(url="/admin/login", status_code=303)
    clear_admin_session(resp)
    return resp


# --- Admin Dashboard ---

@router.get("", response_class=HTMLResponse)
@router.get("/", response_class=HTMLResponse)
def admin_dashboard(
    request: Request,
    notice: str | None = None,
    filter_tier: str = "all",
    filter_status: str = "all",
    db: Session = Depends(get_db),
) -> Response:
    admin = _require_admin_html(request, db)
    if not admin:
        return RedirectResponse(url="/admin/login", status_code=303)

    stmt = select(Article).options(joinedload(Article.category))
    if filter_tier == "premium":
        stmt = stmt.where(Article.is_premium.is_(True))
    elif filter_tier == "free":
        stmt = stmt.where(Article.is_premium.is_(False))
    if filter_status == "published":
        stmt = stmt.where(Article.is_published.is_(True))
    elif filter_status == "draft":
        stmt = stmt.where(Article.is_published.is_(False))

    articles = db.scalars(stmt.order_by(Article.created_at.desc())).all()
    stats = {
        "total": db.scalar(select(func.count(Article.id))) or 0,
        "published": db.scalar(select(func.count(Article.id)).where(Article.is_published.is_(True))) or 0,
        "drafts": db.scalar(select(func.count(Article.id)).where(Article.is_published.is_(False))) or 0,
        "premium": db.scalar(select(func.count(Article.id)).where(Article.is_premium.is_(True))) or 0,
        "mcp_posts": db.scalar(select(func.count(Article.id)).where(Article.created_via_mcp.is_(True))) or 0,
        "readers": db.scalar(select(func.count(User.id)).where(User.is_admin.is_(False))) or 0,
        "categories": db.scalar(select(func.count(Category.id))) or 0,
        "active_tokens": db.scalar(select(func.count(ApiToken.id)).where(ApiToken.revoked_at.is_(None))) or 0,
    }
    recent_activity = db.scalars(
        select(AgentAuditLog).order_by(AgentAuditLog.created_at.desc()).limit(8)
    ).all()

    return templates.TemplateResponse(
        request=request,
        name="admin/dashboard.html",
        context=_admin_ctx(
            request,
            admin,
            articles=articles,
            stats=stats,
            recent_activity=recent_activity,
            notice=notice,
            filter_tier=filter_tier,
            filter_status=filter_status,
            active_nav="dashboard",
        ),
    )


# --- Article Create / Edit / Delete / Quick Toggles ---

@router.get("/articles/new", response_class=HTMLResponse)
def admin_new_article_form(request: Request, db: Session = Depends(get_db)) -> Response:
    admin = _require_admin_html(request, db)
    if not admin:
        return RedirectResponse(url="/admin/login", status_code=303)
    categories = db.scalars(select(Category).order_by(Category.sort_order, Category.name)).all()
    return templates.TemplateResponse(
        request=request,
        name="admin/article_form.html",
        context=_admin_ctx(
            request,
            admin,
            article=None,
            categories=categories,
            media_items=list_available_media(),
            error=None,
            active_nav="new_article",
        ),
    )


@router.post("/articles/new", response_class=HTMLResponse)
async def admin_create_article_submit(
    request: Request,
    title: str = Form(...),
    slug: str = Form(default=""),
    summary: str = Form(default=""),
    body_markdown: str = Form(...),
    author: str = Form(default="Cedarbrook Lantern Staff"),
    category_id: int = Form(...),
    cover_image_url: str = Form(default=""),
    cover_image_caption: str = Form(default=""),
    cover_image_file: UploadFile | None = File(default=None),
    is_premium: bool = Form(default=False),
    is_published: bool = Form(default=False),
    is_featured: bool = Form(default=False),
    db: Session = Depends(get_db),
) -> Response:
    admin = _require_admin_html(request, db)
    if not admin:
        return RedirectResponse(url="/admin/login", status_code=303)

    final_image_url = cover_image_url.strip() or None
    if cover_image_file and cover_image_file.filename:
        ext = validate_upload_extension(cover_image_file.filename)
        if not ext:
            categories = db.scalars(select(Category).order_by(Category.sort_order, Category.name)).all()
            return templates.TemplateResponse(
                request=request,
                name="admin/article_form.html",
                status_code=400,
                context=_admin_ctx(
                    request,
                    admin,
                    article=None,
                    categories=categories,
                    media_items=list_available_media(),
                    error="Unsupported image format. Please upload JPG, PNG, WebP, or GIF.",
                    active_nav="new_article",
                ),
            )
        content = await cover_image_file.read()
        if len(content) <= settings.MAX_UPLOAD_BYTES:
            settings.uploads_dir.mkdir(parents=True, exist_ok=True)
            fname = f"{uuid.uuid4().hex}{ext}"
            (Path(settings.uploads_dir) / fname).write_bytes(content)
            final_image_url = f"/media/uploads/{fname}"

    unique_slug = ensure_unique_article_slug(db, slug.strip() or title)
    final_summary = summary.strip() or build_excerpt(body_markdown)
    now = datetime.now(timezone.utc)

    article = Article(
        slug=unique_slug,
        title=title.strip(),
        summary=final_summary,
        body_markdown=body_markdown,
        author=author.strip() or "Cedarbrook Lantern Staff",
        category_id=category_id,
        cover_image_url=final_image_url,
        cover_image_caption=cover_image_caption.strip() or None,
        is_premium=is_premium,
        is_published=is_published,
        is_featured=is_featured,
        created_via_mcp=False,
        reading_time_minutes=estimate_reading_time(body_markdown),
        published_at=now if is_published else None,
        author_user_id=admin.id,
    )
    db.add(article)
    db.flush()
    _log_admin_action(
        db, admin, "create_article", "article", article.slug,
        f"Published '{article.title}' (premium={is_premium}, published={is_published})",
    )
    db.commit()
    return RedirectResponse(url="/admin?notice=Article+saved+successfully.", status_code=303)


@router.get("/articles/{article_id}/edit", response_class=HTMLResponse)
def admin_edit_article_form(article_id: int, request: Request, db: Session = Depends(get_db)) -> Response:
    admin = _require_admin_html(request, db)
    if not admin:
        return RedirectResponse(url="/admin/login", status_code=303)
    article = db.get(Article, article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    categories = db.scalars(select(Category).order_by(Category.sort_order, Category.name)).all()
    return templates.TemplateResponse(
        request=request,
        name="admin/article_form.html",
        context=_admin_ctx(
            request,
            admin,
            article=article,
            categories=categories,
            media_items=list_available_media(),
            error=None,
            active_nav="dashboard",
        ),
    )


@router.post("/articles/{article_id}/edit", response_class=HTMLResponse)
async def admin_edit_article_submit(
    article_id: int,
    request: Request,
    title: str = Form(...),
    slug: str = Form(default=""),
    summary: str = Form(default=""),
    body_markdown: str = Form(...),
    author: str = Form(default="Cedarbrook Lantern Staff"),
    category_id: int = Form(...),
    cover_image_url: str = Form(default=""),
    cover_image_caption: str = Form(default=""),
    cover_image_file: UploadFile | None = File(default=None),
    is_premium: bool = Form(default=False),
    is_published: bool = Form(default=False),
    is_featured: bool = Form(default=False),
    db: Session = Depends(get_db),
) -> Response:
    admin = _require_admin_html(request, db)
    if not admin:
        return RedirectResponse(url="/admin/login", status_code=303)
    article = db.get(Article, article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")

    final_image_url = cover_image_url.strip() or None
    if cover_image_file and cover_image_file.filename:
        ext = validate_upload_extension(cover_image_file.filename)
        if ext:
            content = await cover_image_file.read()
            if len(content) <= settings.MAX_UPLOAD_BYTES:
                settings.uploads_dir.mkdir(parents=True, exist_ok=True)
                fname = f"{uuid.uuid4().hex}{ext}"
                (Path(settings.uploads_dir) / fname).write_bytes(content)
                final_image_url = f"/media/uploads/{fname}"

    article.title = title.strip()
    article.slug = ensure_unique_article_slug(db, slug.strip() or article.slug, exclude_id=article.id)
    article.summary = summary.strip() or build_excerpt(body_markdown)
    article.body_markdown = body_markdown
    article.author = author.strip() or "Cedarbrook Lantern Staff"
    article.category_id = category_id
    article.cover_image_url = final_image_url
    article.cover_image_caption = cover_image_caption.strip() or None
    article.is_premium = is_premium
    article.is_featured = is_featured
    was_pub = article.is_published
    article.is_published = is_published
    if is_published and not was_pub and not article.published_at:
        article.published_at = datetime.now(timezone.utc)
    article.reading_time_minutes = estimate_reading_time(body_markdown)

    _log_admin_action(
        db, admin, "update_article", "article", article.slug,
        f"Updated '{article.title}' (premium={is_premium}, published={is_published})",
    )
    db.commit()
    return RedirectResponse(url="/admin?notice=Article+updated.", status_code=303)


@router.post("/articles/{article_id}/toggle-premium")
def admin_toggle_premium(article_id: int, request: Request, db: Session = Depends(get_db)) -> Response:
    admin = _require_admin_html(request, db)
    if not admin:
        return RedirectResponse(url="/admin/login", status_code=303)
    article = db.get(Article, article_id)
    if article:
        article.is_premium = not article.is_premium
        label = "Premium (Subscriber Exclusive)" if article.is_premium else "Free"
        _log_admin_action(
            db, admin, "toggle_premium", "article", article.slug,
            f"Switched '{article.title}' to {label}",
        )
        db.commit()
    return RedirectResponse(url="/admin?notice=Premium+status+updated.", status_code=303)


@router.post("/articles/{article_id}/toggle-published")
def admin_toggle_published(article_id: int, request: Request, db: Session = Depends(get_db)) -> Response:
    admin = _require_admin_html(request, db)
    if not admin:
        return RedirectResponse(url="/admin/login", status_code=303)
    article = db.get(Article, article_id)
    if article:
        article.is_published = not article.is_published
        if article.is_published and not article.published_at:
            article.published_at = datetime.now(timezone.utc)
        state = "Published" if article.is_published else "Draft"
        _log_admin_action(
            db, admin, "toggle_published", "article", article.slug,
            f"Switched '{article.title}' to {state}",
        )
        db.commit()
    return RedirectResponse(url="/admin?notice=Publish+status+updated.", status_code=303)


@router.post("/articles/{article_id}/delete")
def admin_delete_article(article_id: int, request: Request, db: Session = Depends(get_db)) -> Response:
    admin = _require_admin_html(request, db)
    if not admin:
        return RedirectResponse(url="/admin/login", status_code=303)
    article = db.get(Article, article_id)
    if article:
        title, slug = article.title, article.slug
        db.delete(article)
        _log_admin_action(db, admin, "delete_article", "article", slug, f"Deleted '{title}'")
        db.commit()
    return RedirectResponse(url="/admin?notice=Article+deleted.", status_code=303)


@router.post("/preview-markdown")
async def admin_preview_markdown(request: Request, db: Session = Depends(get_db)) -> JSONResponse:
    admin = _require_admin_html(request, db)
    if not admin:
        return JSONResponse({"error": "Unauthorized"}, status_code=401)
    payload = await request.json()
    return JSONResponse({"html": render_markdown(str(payload.get("markdown", "")))})


# --- Categories Manager ---

@router.get("/categories", response_class=HTMLResponse)
def admin_categories_page(
    request: Request,
    notice: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
) -> Response:
    admin = _require_admin_html(request, db)
    if not admin:
        return RedirectResponse(url="/admin/login", status_code=303)
    counts = dict(
        db.execute(select(Article.category_id, func.count(Article.id)).group_by(Article.category_id)).all()
    )
    cats = db.scalars(select(Category).order_by(Category.sort_order, Category.name)).all()
    return templates.TemplateResponse(
        request=request,
        name="admin/categories.html",
        context=_admin_ctx(
            request,
            admin,
            categories=cats,
            counts=counts,
            notice=notice,
            error=error,
            active_nav="categories",
        ),
    )


@router.post("/categories")
def admin_create_category(
    request: Request,
    name: str = Form(...),
    slug: str = Form(default=""),
    description: str = Form(default=""),
    accent_color: str = Form(default="#1E4D3B"),
    sort_order: int = Form(default=10),
    db: Session = Depends(get_db),
) -> Response:
    admin = _require_admin_html(request, db)
    if not admin:
        return RedirectResponse(url="/admin/login", status_code=303)
    if db.scalar(select(Category).where(func.lower(Category.name) == name.strip().lower())):
        return RedirectResponse(url="/admin/categories?error=Category+already+exists.", status_code=303)
    cat = Category(
        name=name.strip(),
        slug=ensure_unique_category_slug(db, slug.strip() or name),
        description=description.strip(),
        accent_color=accent_color.strip() or "#1E4D3B",
        sort_order=sort_order,
    )
    db.add(cat)
    db.flush()
    _log_admin_action(db, admin, "create_category", "category", cat.slug, f"Created category '{cat.name}'")
    db.commit()
    return RedirectResponse(url="/admin/categories?notice=Category+created.", status_code=303)


@router.post("/categories/{cat_id}/delete")
def admin_delete_category(cat_id: int, request: Request, db: Session = Depends(get_db)) -> Response:
    admin = _require_admin_html(request, db)
    if not admin:
        return RedirectResponse(url="/admin/login", status_code=303)
    cat = db.get(Category, cat_id)
    if not cat:
        return RedirectResponse(url="/admin/categories?error=Category+not+found.", status_code=303)
    count = db.scalar(select(func.count(Article.id)).where(Article.category_id == cat_id)) or 0
    if count > 0:
        return RedirectResponse(
            url="/admin/categories?error=Move+or+delete+articles+in+this+category+first.",
            status_code=303,
        )
    db.delete(cat)
    db.commit()
    return RedirectResponse(url="/admin/categories?notice=Category+removed.", status_code=303)


# --- Readers Directory ---

@router.get("/readers", response_class=HTMLResponse)
def admin_readers_page(request: Request, db: Session = Depends(get_db)) -> Response:
    admin = _require_admin_html(request, db)
    if not admin:
        return RedirectResponse(url="/admin/login", status_code=303)
    readers = db.scalars(
        select(User).where(User.is_admin.is_(False)).order_by(User.created_at.desc())
    ).all()
    tok_counts = dict(
        db.execute(
            select(ApiToken.user_id, func.count(ApiToken.id))
            .where(ApiToken.revoked_at.is_(None))
            .group_by(ApiToken.user_id)
        ).all()
    )
    return templates.TemplateResponse(
        request=request,
        name="admin/readers.html",
        context=_admin_ctx(
            request,
            admin,
            readers=readers,
            tok_counts=tok_counts,
            active_nav="readers",
        ),
    )


# --- Admin MCP Publishing Desk ---

@router.get("/mcp", response_class=HTMLResponse)
def admin_mcp_page(request: Request, notice: str | None = None, db: Session = Depends(get_db)) -> Response:
    admin = _require_admin_html(request, db)
    if not admin:
        return RedirectResponse(url="/admin/login", status_code=303)
    tokens = db.scalars(
        select(ApiToken)
        .where(ApiToken.user_id == admin.id, ApiToken.scope == "admin")
        .order_by(ApiToken.created_at.desc())
    ).all()
    logs = db.scalars(
        select(AgentAuditLog).order_by(AgentAuditLog.created_at.desc()).limit(25)
    ).all()
    base_url = str(request.base_url).rstrip("/")
    return templates.TemplateResponse(
        request=request,
        name="admin/mcp.html",
        context=_admin_ctx(
            request,
            admin,
            tokens=tokens,
            logs=logs,
            new_token=None,
            notice=notice,
            base_url=base_url,
            admin_mcp_url=f"{base_url}/mcp/admin",
            active_nav="mcp",
        ),
    )


@router.post("/mcp/tokens", response_class=HTMLResponse)
def admin_create_mcp_token(
    request: Request,
    name: str = Form(default="Editorial AI Agent"),
    db: Session = Depends(get_db),
) -> Response:
    admin = _require_admin_html(request, db)
    if not admin:
        return RedirectResponse(url="/admin/login", status_code=303)
    _, raw_token = generate_api_token(db, admin, name=name[:120], scope="admin")
    _log_admin_action(db, admin, "create_admin_token", "token", name[:80], f"Minted admin MCP token '{name[:80]}'")
    db.commit()
    tokens = db.scalars(
        select(ApiToken)
        .where(ApiToken.user_id == admin.id, ApiToken.scope == "admin")
        .order_by(ApiToken.created_at.desc())
    ).all()
    logs = db.scalars(
        select(AgentAuditLog).order_by(AgentAuditLog.created_at.desc()).limit(25)
    ).all()
    base_url = str(request.base_url).rstrip("/")
    return templates.TemplateResponse(
        request=request,
        name="admin/mcp.html",
        context=_admin_ctx(
            request,
            admin,
            tokens=tokens,
            logs=logs,
            new_token=raw_token,
            notice="Admin MCP token created! Copy it now — it won't be displayed again.",
            base_url=base_url,
            admin_mcp_url=f"{base_url}/mcp/admin",
            active_nav="mcp",
        ),
    )


@router.post("/mcp/tokens/{token_id}/revoke")
def admin_revoke_mcp_token(token_id: int, request: Request, db: Session = Depends(get_db)) -> Response:
    admin = _require_admin_html(request, db)
    if not admin:
        return RedirectResponse(url="/admin/login", status_code=303)
    tok = db.scalar(
        select(ApiToken).where(ApiToken.id == token_id, ApiToken.user_id == admin.id, ApiToken.scope == "admin")
    )
    if tok:
        tok.revoked_at = datetime.now(timezone.utc)
        _log_admin_action(db, admin, "revoke_admin_token", "token", tok.name, f"Revoked admin token '{tok.name}'")
        db.commit()
    return RedirectResponse(url="/admin/mcp?notice=Admin+MCP+token+revoked.", status_code=303)
