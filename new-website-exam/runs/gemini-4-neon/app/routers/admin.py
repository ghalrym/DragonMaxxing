from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import get_db
from app.deps import (
    ensure_unique_article_slug,
    ensure_unique_category_slug,
    get_optional_user,
    save_uploaded_image,
)
from app.markdown_utils import estimate_reading_time, extract_summary
from app.models import ApiToken, Article, Category, User
from app.security import create_access_token, generate_api_token, verify_password
from app.templating import templates

router = APIRouter(prefix="/admin", tags=["Admin"], include_in_schema=False)

ADMIN_TOKEN_FLASH_COOKIE = "lantern_admin_flash_token"


def _admin_gate(request: Request, user: User | None):
    """Enforce hidden admin access: unauthenticated -> /admin/login; non-admin -> 403."""
    if user is None:
        return RedirectResponse(url="/admin/login", status_code=302)
    if not user.is_admin:
        return templates.TemplateResponse(
            request,
            "error.html",
            {
                "request": request,
                "user": user,
                "nav_categories": [],
                "site_name": settings.APP_NAME,
                "site_tagline": settings.APP_TAGLINE,
                "page_title": "403 Forbidden",
                "status_code": 403,
                "error_title": "Access Restricted",
                "error_message": "This area is restricted to the newsroom editor.",
            },
            status_code=403,
        )
    return None


@router.get("/login", response_class=HTMLResponse)
def admin_login_page(
    request: Request,
    user: User | None = Depends(get_optional_user),
):
    if user and user.is_admin:
        return RedirectResponse(url="/admin", status_code=303)
    return templates.TemplateResponse(
        request,
        "admin/login.html",
        {
            "request": request,
            "site_name": settings.APP_NAME,
            "error": None,
        },
    )


@router.post("/login", response_class=HTMLResponse)
def admin_login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    admin = db.scalar(
        select(User).where(User.username == username.strip(), User.is_admin.is_(True))
    )
    if not admin or not verify_password(password, admin.password_hash):
        return templates.TemplateResponse(
            request,
            "admin/login.html",
            {
                "request": request,
                "site_name": settings.APP_NAME,
                "error": "Invalid newsroom administrator credentials.",
                "form_username": username,
            },
            status_code=401,
        )

    token = create_access_token(admin)
    response = RedirectResponse(url="/admin", status_code=303)
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    return response


@router.post("/logout")
def admin_logout():
    response = RedirectResponse(url="/admin/login", status_code=303)
    response.delete_cookie(settings.SESSION_COOKIE_NAME, path="/")
    return response


@router.get("", response_class=HTMLResponse)
@router.get("/", response_class=HTMLResponse)
def admin_dashboard(
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    blocked = _admin_gate(request, user)
    if blocked:
        return blocked

    articles = db.scalars(
        select(Article).options(joinedload(Article.category)).order_by(desc(Article.published_at))
    ).all()
    total_articles = len(articles)
    premium_count = sum(1 for a in articles if a.is_premium)
    total_categories = db.scalar(select(func.count(Category.id))) or 0
    total_readers = db.scalar(select(func.count(User.id)).where(User.is_admin.is_(False))) or 0
    active_tokens = (
        db.scalar(select(func.count(ApiToken.id)).where(ApiToken.is_active.is_(True))) or 0
    )

    return templates.TemplateResponse(
        request,
        "admin/dashboard.html",
        {
            "request": request,
            "admin": user,
            "site_name": settings.APP_NAME,
            "active_nav": "articles",
            "articles": articles,
            "stats": {
                "total_articles": total_articles,
                "premium_count": premium_count,
                "free_count": total_articles - premium_count,
                "total_categories": total_categories,
                "total_readers": total_readers,
                "active_tokens": active_tokens,
            },
        },
    )


@router.get("/articles/new", response_class=HTMLResponse)
def admin_new_article_page(
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    blocked = _admin_gate(request, user)
    if blocked:
        return blocked

    categories = db.scalars(select(Category).order_by(Category.display_order, Category.name)).all()
    return templates.TemplateResponse(
        request,
        "admin/editor.html",
        {
            "request": request,
            "admin": user,
            "site_name": settings.APP_NAME,
            "active_nav": "new",
            "article": None,
            "categories": categories,
            "error": None,
        },
    )


@router.post("/articles/new")
async def admin_create_article(
    request: Request,
    title: str = Form(...),
    category_id: int = Form(...),
    author_name: str = Form(default="Cedarbrook Lantern Staff"),
    summary: str = Form(default=""),
    content: str = Form(...),
    image_url: str = Form(default=""),
    image_caption: str = Form(default=""),
    is_premium: str | None = Form(default=None),
    is_featured: str | None = Form(default=None),
    image_file: UploadFile | None = File(default=None),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    blocked = _admin_gate(request, user)
    if blocked:
        return blocked
    assert user is not None

    final_image_url = image_url.strip() or None
    if image_file and image_file.filename:
        final_image_url = await save_uploaded_image(image_file)

    article = Article(
        title=title.strip(),
        slug=ensure_unique_article_slug(db, title),
        summary=summary.strip() or extract_summary(content),
        content=content.strip(),
        author_name=author_name.strip() or "Cedarbrook Lantern Staff",
        image_url=final_image_url,
        image_caption=image_caption.strip() or None,
        is_premium=bool(is_premium),
        is_featured=bool(is_featured),
        reading_time_minutes=estimate_reading_time(content),
        category_id=category_id,
        created_by_id=user.id,
    )
    db.add(article)
    db.commit()
    return RedirectResponse(url="/admin", status_code=303)


@router.get("/articles/{article_id}/edit", response_class=HTMLResponse)
def admin_edit_article_page(
    article_id: int,
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    blocked = _admin_gate(request, user)
    if blocked:
        return blocked

    article = db.get(Article, article_id)
    if not article:
        return RedirectResponse(url="/admin", status_code=303)
    categories = db.scalars(select(Category).order_by(Category.display_order, Category.name)).all()
    return templates.TemplateResponse(
        request,
        "admin/editor.html",
        {
            "request": request,
            "admin": user,
            "site_name": settings.APP_NAME,
            "active_nav": "articles",
            "article": article,
            "categories": categories,
            "error": None,
        },
    )


@router.post("/articles/{article_id}/edit")
async def admin_update_article(
    article_id: int,
    request: Request,
    title: str = Form(...),
    category_id: int = Form(...),
    author_name: str = Form(default="Cedarbrook Lantern Staff"),
    summary: str = Form(default=""),
    content: str = Form(...),
    image_url: str = Form(default=""),
    image_caption: str = Form(default=""),
    is_premium: str | None = Form(default=None),
    is_featured: str | None = Form(default=None),
    image_file: UploadFile | None = File(default=None),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    blocked = _admin_gate(request, user)
    if blocked:
        return blocked

    article = db.get(Article, article_id)
    if not article:
        return RedirectResponse(url="/admin", status_code=303)

    final_image_url = image_url.strip() or article.image_url
    if image_file and image_file.filename:
        final_image_url = await save_uploaded_image(image_file)

    article.title = title.strip()
    article.category_id = category_id
    article.author_name = author_name.strip() or "Cedarbrook Lantern Staff"
    article.content = content.strip()
    article.summary = summary.strip() or extract_summary(content)
    article.image_url = final_image_url
    article.image_caption = image_caption.strip() or None
    article.is_premium = bool(is_premium)
    article.is_featured = bool(is_featured)
    article.reading_time_minutes = estimate_reading_time(content)

    db.commit()
    return RedirectResponse(url="/admin", status_code=303)


@router.post("/articles/{article_id}/toggle-premium")
def admin_toggle_premium(
    article_id: int,
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    if user is None:
        return JSONResponse({"detail": "Unauthorized"}, status_code=401)
    if not user.is_admin:
        return JSONResponse({"detail": "Forbidden"}, status_code=403)

    article = db.get(Article, article_id)
    if not article:
        return JSONResponse({"detail": "Not found"}, status_code=404)

    article.is_premium = not article.is_premium
    db.commit()

    if "application/json" in request.headers.get("Accept", ""):
        return JSONResponse({"id": article.id, "is_premium": article.is_premium})
    return RedirectResponse(url="/admin", status_code=303)


@router.post("/articles/{article_id}/delete")
def admin_delete_article(
    article_id: int,
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    blocked = _admin_gate(request, user)
    if blocked:
        return blocked
    article = db.get(Article, article_id)
    if article:
        db.delete(article)
        db.commit()
    return RedirectResponse(url="/admin", status_code=303)


@router.get("/categories", response_class=HTMLResponse)
def admin_categories_page(
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    blocked = _admin_gate(request, user)
    if blocked:
        return blocked

    rows = db.execute(
        select(Category, func.count(Article.id).label("cnt"))
        .outerjoin(Article, Article.category_id == Category.id)
        .group_by(Category.id)
        .order_by(Category.display_order, Category.name)
    ).all()
    return templates.TemplateResponse(
        request,
        "admin/categories.html",
        {
            "request": request,
            "admin": user,
            "site_name": settings.APP_NAME,
            "active_nav": "categories",
            "categories": rows,
            "error": request.query_params.get("error"),
        },
    )


@router.post("/categories")
def admin_create_category(
    request: Request,
    name: str = Form(...),
    description: str = Form(default=""),
    accent_color: str = Form(default="#1B3B2B"),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    blocked = _admin_gate(request, user)
    if blocked:
        return blocked

    clean_name = name.strip()
    if not clean_name:
        return RedirectResponse(url="/admin/categories?error=Name+is+required", status_code=303)
    if db.scalar(select(Category.id).where(func.lower(Category.name) == clean_name.lower())):
        return RedirectResponse(
            url="/admin/categories?error=Category+already+exists", status_code=303
        )

    cat = Category(
        name=clean_name,
        slug=ensure_unique_category_slug(db, clean_name),
        description=description.strip(),
        accent_color=accent_color.strip() or "#1B3B2B",
    )
    db.add(cat)
    db.commit()
    return RedirectResponse(url="/admin/categories", status_code=303)


@router.post("/categories/{category_id}/delete")
def admin_delete_category(
    category_id: int,
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    blocked = _admin_gate(request, user)
    if blocked:
        return blocked
    cat = db.get(Category, category_id)
    if cat:
        cnt = db.scalar(select(func.count(Article.id)).where(Article.category_id == cat.id)) or 0
        if cnt > 0:
            return RedirectResponse(
                url="/admin/categories?error=Cannot+delete+a+section+that+still+has+articles",
                status_code=303,
            )
        db.delete(cat)
        db.commit()
    return RedirectResponse(url="/admin/categories", status_code=303)


@router.get("/mcp", response_class=HTMLResponse)
def admin_mcp_page(
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    blocked = _admin_gate(request, user)
    if blocked:
        return blocked
    assert user is not None

    tokens = db.scalars(
        select(ApiToken)
        .where(ApiToken.user_id == user.id, ApiToken.is_active.is_(True))
        .order_by(desc(ApiToken.created_at))
    ).all()
    newly_created_token = request.cookies.get(ADMIN_TOKEN_FLASH_COOKIE)
    base_url = str(request.base_url).rstrip("/")

    response = templates.TemplateResponse(
        request,
        "admin/mcp_keys.html",
        {
            "request": request,
            "admin": user,
            "site_name": settings.APP_NAME,
            "active_nav": "mcp",
            "tokens": tokens,
            "newly_created_token": newly_created_token,
            "mcp_endpoint": f"{base_url}/mcp",
            "mcp_admin_endpoint": f"{base_url}/mcp/admin",
        },
    )
    if newly_created_token:
        response.delete_cookie(ADMIN_TOKEN_FLASH_COOKIE, path="/admin")
    return response


@router.post("/mcp/tokens")
def admin_create_mcp_token(
    request: Request,
    name: str = Form(default="Editorial Publishing Agent"),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    blocked = _admin_gate(request, user)
    if blocked:
        return blocked
    assert user is not None

    _, raw_token = generate_api_token(user, name, db)
    response = RedirectResponse(url="/admin/mcp", status_code=303)
    response.set_cookie(
        key=ADMIN_TOKEN_FLASH_COOKIE,
        value=raw_token,
        httponly=True,
        samesite="lax",
        max_age=300,
        path="/admin",
    )
    return response


@router.post("/mcp/tokens/{token_id}/revoke")
def admin_revoke_mcp_token(
    token_id: int,
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    blocked = _admin_gate(request, user)
    if blocked:
        return blocked
    assert user is not None

    token_obj = db.scalar(
        select(ApiToken).where(ApiToken.id == token_id, ApiToken.user_id == user.id)
    )
    if token_obj:
        token_obj.is_active = False
        db.commit()
    return RedirectResponse(url="/admin/mcp", status_code=303)
