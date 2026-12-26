from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, Depends, Form, Query, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import Category, User
from app.security import (
    create_session_token,
    generate_mcp_token,
    get_optional_user,
    hash_password,
    verify_password,
)
from app.services.articles import (
    get_article_by_identifier,
    list_articles,
    list_categories_with_counts,
)
from app.services.markdown_utils import render_markdown

templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))

web_router = APIRouter(include_in_schema=False)


def _base_context(request: Request, db: Session, user: User | None) -> dict:
    categories = list_categories_with_counts(db, published_only=True)
    return {
        "request": request,
        "user": user,
        "categories": categories,
        "today_str": datetime.now(timezone.utc).strftime("%A, %B %d, %Y"),
    }


@web_router.get("/", response_class=HTMLResponse)
def landing_page(
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    articles, total = list_articles(db, limit=30, offset=0)
    featured = next((a for a in articles if a.is_featured), articles[0] if articles else None)
    remaining = [a for a in articles if not featured or a.id != featured.id]
    exclusives = [a for a in articles if a.is_premium]
    free_stories = [a for a in articles if not a.is_premium]

    ctx = _base_context(request, db, user)
    ctx.update(
        {
            "featured": featured,
            "stories": remaining,
            "exclusives": exclusives,
            "free_stories": free_stories,
            "total_articles": total,
        }
    )
    return templates.TemplateResponse(request, "index.html", ctx)


@web_router.get("/category/{slug}", response_class=HTMLResponse)
def category_page(
    slug: str,
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    category = db.scalar(select(Category).where(Category.slug == slug))
    if not category:
        ctx = _base_context(request, db, user)
        ctx.update(
            {
                "status_code": 404,
                "heading": "Desk Not Found",
                "message": f"We don't have a category desk matching '{slug}'.",
            }
        )
        return templates.TemplateResponse(
            request, "error.html", ctx, status_code=status.HTTP_404_NOT_FOUND
        )

    articles, total = list_articles(db, category_slug=category.slug, limit=50, offset=0)
    ctx = _base_context(request, db, user)
    ctx.update(
        {
            "category": category,
            "articles": articles,
            "total_articles": total,
        }
    )
    return templates.TemplateResponse(request, "category.html", ctx)


@web_router.get("/articles/{slug}", response_class=HTMLResponse)
@web_router.get("/article/{slug}", response_class=HTMLResponse)
def article_detail_page(
    slug: str,
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    article = get_article_by_identifier(
        db, slug, include_unpublished=bool(user and user.is_admin)
    )
    if not article:
        ctx = _base_context(request, db, user)
        ctx.update(
            {
                "status_code": 404,
                "heading": "Story Not Found",
                "message": "This dispatch may have been moved or unpublished.",
            }
        )
        return templates.TemplateResponse(
            request, "error.html", ctx, status_code=status.HTTP_404_NOT_FOUND
        )

    is_locked = bool(article.is_premium and user is None)
    rendered_html = "" if is_locked else render_markdown(article.content)

    # Related stories (excluding current)
    all_in_cat, _ = list_articles(db, category_slug=article.category.slug, limit=4)
    related = [a for a in all_in_cat if a.id != article.id][:3]
    if len(related) < 3:
        recent, _ = list_articles(db, limit=6)
        seen_ids = {article.id} | {r.id for r in related}
        for r in recent:
            if r.id not in seen_ids:
                related.append(r)
                seen_ids.add(r.id)
            if len(related) >= 3:
                break

    ctx = _base_context(request, db, user)
    ctx.update(
        {
            "article": article,
            "is_locked": is_locked,
            "rendered_html": rendered_html,
            "related_articles": related,
        }
    )
    return templates.TemplateResponse(request, "article.html", ctx)


@web_router.get("/search", response_class=HTMLResponse)
def search_page(
    request: Request,
    q: str = Query(default=""),
    category: str | None = Query(default=None),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    articles, total = list_articles(
        db,
        category_slug=category or None,
        query=q.strip() or None,
        limit=40,
        offset=0,
    )
    ctx = _base_context(request, db, user)
    ctx.update(
        {
            "query": q,
            "selected_category": category,
            "articles": articles,
            "total": total,
        }
    )
    return templates.TemplateResponse(request, "search.html", ctx)


@web_router.get("/mcp-guide", response_class=HTMLResponse)
def mcp_guide_page(
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    base_url = str(request.base_url).rstrip("/")
    ctx = _base_context(request, db, user)
    ctx.update({"mcp_url": f"{base_url}/mcp"})
    return templates.TemplateResponse(request, "mcp_guide.html", ctx)


@web_router.get("/register", response_class=HTMLResponse)
def register_form(
    request: Request,
    next_url: str = Query(default="/account", alias="next"),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    if user:
        return RedirectResponse(url="/account", status_code=status.HTTP_303_SEE_OTHER)
    ctx = _base_context(request, db, user)
    ctx.update({"error": None, "next_url": next_url})
    return templates.TemplateResponse(request, "register.html", ctx)


@web_router.post("/register", response_class=HTMLResponse)
def register_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    email: str = Form(default=""),
    display_name: str = Form(default=""),
    next_url: str = Form(default="/account"),
    db: Session = Depends(get_db),
):
    clean_username = username.strip()
    clean_email = email.strip() or None

    if len(clean_username) < 3 or len(password) < 4:
        ctx = _base_context(request, db, None)
        ctx.update(
            {
                "error": "Username must be at least 3 characters and password at least 4 characters.",
                "next_url": next_url,
            }
        )
        return templates.TemplateResponse(
            request, "register.html", ctx, status_code=status.HTTP_400_BAD_REQUEST
        )

    existing = db.scalar(
        select(User).where(
            or_(
                User.username == clean_username,
                (User.email == clean_email) if clean_email else False,
            )
        )
    )
    if existing:
        ctx = _base_context(request, db, None)
        ctx.update(
            {
                "error": "That username or email is already taken. Try signing in instead.",
                "next_url": next_url,
            }
        )
        return templates.TemplateResponse(
            request, "register.html", ctx, status_code=status.HTTP_409_CONFLICT
        )

    new_user = User(
        username=clean_username,
        email=clean_email,
        display_name=(display_name.strip() or clean_username),
        hashed_password=hash_password(password),
        is_admin=False,
        is_active=True,
        mcp_token=generate_mcp_token(is_admin=False),
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    settings = get_settings()
    target = next_url if next_url.startswith("/") and not next_url.startswith("/admin") else "/account"
    resp = RedirectResponse(url=target, status_code=status.HTTP_303_SEE_OTHER)
    resp.set_cookie(
        key=settings.session_cookie_name,
        value=create_session_token(new_user.id),
        httponly=True,
        samesite="lax",
        max_age=settings.session_max_age,
    )
    return resp


@web_router.get("/login", response_class=HTMLResponse)
def login_form(
    request: Request,
    next_url: str = Query(default="/account", alias="next"),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    if user:
        return RedirectResponse(url="/account", status_code=status.HTTP_303_SEE_OTHER)
    ctx = _base_context(request, db, user)
    ctx.update({"error": None, "next_url": next_url})
    return templates.TemplateResponse(request, "login.html", ctx)


@web_router.post("/login", response_class=HTMLResponse)
def login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    next_url: str = Form(default="/account"),
    db: Session = Depends(get_db),
):
    user = db.scalar(select(User).where(User.username == username.strip()))
    if not user or not verify_password(password, user.hashed_password):
        ctx = _base_context(request, db, None)
        ctx.update({"error": "Invalid username or password.", "next_url": next_url})
        return templates.TemplateResponse(
            request, "login.html", ctx, status_code=status.HTTP_401_UNAUTHORIZED
        )

    settings = get_settings()
    target = next_url if next_url.startswith("/") and not next_url.startswith("/admin") else "/account"
    resp = RedirectResponse(url=target, status_code=status.HTTP_303_SEE_OTHER)
    resp.set_cookie(
        key=settings.session_cookie_name,
        value=create_session_token(user.id),
        httponly=True,
        samesite="lax",
        max_age=settings.session_max_age,
    )
    return resp


@web_router.post("/logout")
def logout_submit():
    settings = get_settings()
    resp = RedirectResponse(url="/", status_code=status.HTTP_303_SEE_OTHER)
    resp.delete_cookie(settings.session_cookie_name)
    return resp


@web_router.get("/account", response_class=HTMLResponse)
def account_page(
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    if not user:
        return RedirectResponse(url="/login?next=/account", status_code=status.HTTP_303_SEE_OTHER)

    base_url = str(request.base_url).rstrip("/")
    exclusives, _ = list_articles(db, is_premium=True, limit=6)
    ctx = _base_context(request, db, user)
    ctx.update(
        {
            "mcp_url": f"{base_url}/mcp",
            "api_url": f"{base_url}/api/articles",
            "exclusives": exclusives,
        }
    )
    return templates.TemplateResponse(request, "account.html", ctx)


@web_router.post("/account/rotate-token")
def account_rotate_token(
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    user.mcp_token = generate_mcp_token(is_admin=user.is_admin)
    db.commit()
    return RedirectResponse(url="/account", status_code=status.HTTP_303_SEE_OTHER)
