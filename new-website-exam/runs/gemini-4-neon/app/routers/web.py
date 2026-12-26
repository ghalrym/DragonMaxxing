from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import get_db
from app.deps import get_optional_user
from app.markdown_utils import extract_teaser_markdown, render_markdown
from app.models import ApiToken, Article, Bookmark, Category, User
from app.security import create_access_token, generate_api_token, hash_password, verify_password
from app.templating import templates

router = APIRouter(tags=["Web"])

NEW_TOKEN_COOKIE = "lantern_flash_token"


def _get_nav_categories(db: Session) -> list[dict]:
    rows = db.execute(
        select(Category, func.count(Article.id).label("cnt"))
        .outerjoin(Article, Article.category_id == Category.id)
        .group_by(Category.id)
        .order_by(Category.display_order, Category.name)
    ).all()
    return [
        {
            "id": cat.id,
            "name": cat.name,
            "slug": cat.slug,
            "description": cat.description,
            "accent_color": cat.accent_color,
            "article_count": cnt,
        }
        for cat, cnt in rows
    ]


def _base_context(request: Request, db: Session, user: User | None, **extra) -> dict:
    return {
        "request": request,
        "user": user,
        "nav_categories": _get_nav_categories(db),
        "site_name": settings.APP_NAME,
        "site_tagline": settings.APP_TAGLINE,
        "base_url": str(request.base_url).rstrip("/"),
        **extra,
    }


def _set_session_cookie(response: RedirectResponse, user: User) -> None:
    token = create_access_token(user)
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )


@router.get("/", response_class=HTMLResponse)
def home_page(
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    all_articles = db.scalars(
        select(Article)
        .options(joinedload(Article.category))
        .order_by(desc(Article.is_featured), desc(Article.published_at))
    ).all()

    hero_article = all_articles[0] if all_articles else None
    secondary_articles = all_articles[1:4] if len(all_articles) > 1 else []
    premium_articles = [a for a in all_articles if a.is_premium]
    latest_free = [a for a in all_articles if not a.is_premium]

    # Build category spotlights (categories that have articles)
    categories_full = db.scalars(
        select(Category)
        .options(joinedload(Category.articles))
        .order_by(Category.display_order, Category.name)
    ).unique().all()

    return templates.TemplateResponse(
        request,
        "index.html",
        _base_context(
            request,
            db,
            user,
            page_title="Front Page",
            hero_article=hero_article,
            secondary_articles=secondary_articles,
            all_articles=all_articles,
            premium_articles=premium_articles,
            latest_free=latest_free,
            categories_full=categories_full,
        ),
    )


@router.get("/category/{slug}", response_class=HTMLResponse)
def category_page(
    slug: str,
    request: Request,
    tier: str = Query(default="all", pattern="^(all|free|premium)$"),
    sort: str = Query(default="newest", pattern="^(newest|oldest|popular)$"),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    category = db.scalar(select(Category).where(Category.slug == slug))
    if not category:
        return templates.TemplateResponse(
            request,
            "error.html",
            _base_context(
                request,
                db,
                user,
                page_title="Section Not Found",
                status_code=404,
                error_title="Section Not Found",
                error_message=f"We couldn't find a news section matching '{slug}'.",
            ),
            status_code=404,
        )

    stmt = (
        select(Article)
        .options(joinedload(Article.category))
        .where(Article.category_id == category.id)
    )
    if tier == "free":
        stmt = stmt.where(Article.is_premium.is_(False))
    elif tier == "premium":
        stmt = stmt.where(Article.is_premium.is_(True))

    if sort == "oldest":
        stmt = stmt.order_by(Article.published_at.asc())
    elif sort == "popular":
        stmt = stmt.order_by(desc(Article.views_count), desc(Article.published_at))
    else:
        stmt = stmt.order_by(desc(Article.published_at))

    articles = db.scalars(stmt).all()
    total_in_cat = (
        db.scalar(select(func.count(Article.id)).where(Article.category_id == category.id)) or 0
    )

    return templates.TemplateResponse(
        request,
        "category.html",
        _base_context(
            request,
            db,
            user,
            page_title=category.name,
            active_category_slug=category.slug,
            category=category,
            articles=articles,
            total_in_cat=total_in_cat,
            tier=tier,
            sort=sort,
        ),
    )


@router.get("/articles/{slug}", response_class=HTMLResponse)
def article_detail_page(
    slug: str,
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    article = db.scalar(
        select(Article).options(joinedload(Article.category)).where(Article.slug == slug)
    )
    if not article:
        return templates.TemplateResponse(
            request,
            "error.html",
            _base_context(
                request,
                db,
                user,
                page_title="Dispatch Not Found",
                status_code=404,
                error_title="Story Not Found",
                error_message="That Cedarbrook Lantern dispatch may have moved or been retired.",
            ),
            status_code=404,
        )

    article.views_count += 1
    db.commit()

    is_locked = bool(article.is_premium and user is None)
    rendered_html = (
        render_markdown(extract_teaser_markdown(article.content, max_paragraphs=2))
        if is_locked
        else render_markdown(article.content)
    )

    is_bookmarked = False
    if user:
        is_bookmarked = (
            db.scalar(
                select(Bookmark.id).where(
                    Bookmark.user_id == user.id, Bookmark.article_id == article.id
                )
            )
            is not None
        )

    related = db.scalars(
        select(Article)
        .options(joinedload(Article.category))
        .where(Article.id != article.id)
        .order_by(
            desc(Article.category_id == article.category_id),
            desc(Article.published_at),
        )
        .limit(3)
    ).all()

    return templates.TemplateResponse(
        request,
        "article.html",
        _base_context(
            request,
            db,
            user,
            page_title=article.title,
            active_category_slug=article.category.slug,
            article=article,
            is_locked=is_locked,
            rendered_html=rendered_html,
            is_bookmarked=is_bookmarked,
            related_articles=related,
            next_encoded=quote(f"/articles/{article.slug}", safe=""),
        ),
    )


@router.post("/articles/{slug}/bookmark")
def toggle_bookmark(
    slug: str,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    if not user:
        return RedirectResponse(url=f"/login?next=/articles/{slug}", status_code=303)
    article = db.scalar(select(Article).where(Article.slug == slug))
    if not article:
        return RedirectResponse(url="/", status_code=303)

    existing = db.scalar(
        select(Bookmark).where(Bookmark.user_id == user.id, Bookmark.article_id == article.id)
    )
    if existing:
        db.delete(existing)
    else:
        db.add(Bookmark(user_id=user.id, article_id=article.id))
    db.commit()
    return RedirectResponse(url=f"/articles/{slug}", status_code=303)


@router.get("/search", response_class=HTMLResponse)
def search_page(
    request: Request,
    q: str = Query(default=""),
    category: str = Query(default=""),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    stmt = select(Article).options(joinedload(Article.category))
    clean_q = q.strip()
    if clean_q:
        term = f"%{clean_q}%"
        stmt = stmt.where(
            or_(
                Article.title.ilike(term),
                Article.summary.ilike(term),
                Article.content.ilike(term),
                Article.author_name.ilike(term),
            )
        )
    if category.strip():
        cat = db.scalar(select(Category).where(Category.slug == category.strip()))
        if cat:
            stmt = stmt.where(Article.category_id == cat.id)

    articles = db.scalars(stmt.order_by(desc(Article.published_at))).all()

    return templates.TemplateResponse(
        request,
        "search.html",
        _base_context(
            request,
            db,
            user,
            page_title=f"Search: {clean_q}" if clean_q else "Archive & Search",
            query=clean_q,
            selected_category=category.strip(),
            articles=articles,
        ),
    )


@router.get("/mcp-guide", response_class=HTMLResponse)
def mcp_guide_page(
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    return templates.TemplateResponse(
        request,
        "mcp_guide.html",
        _base_context(
            request,
            db,
            user,
            page_title="AI Agent Wire (MCP)",
        ),
    )


# --- Free Reader Authentication & Account Hub ---


@router.get("/register", response_class=HTMLResponse)
def register_page(
    request: Request,
    next: str = Query(default="/account"),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    if user:
        return RedirectResponse(url="/account", status_code=303)
    return templates.TemplateResponse(
        request,
        "register.html",
        _base_context(request, db, None, page_title="Create Free Account", next_url=next, error=None),
    )


@router.post("/register", response_class=HTMLResponse)
def register_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    email: str = Form(default=""),
    display_name: str = Form(default=""),
    next_url: str = Form(default="/account"),
    db: Session = Depends(get_db),
):
    clean_user = username.strip()
    clean_email = email.strip().lower() or None

    error: str | None = None
    if len(clean_user) < 3 or not all(c.isalnum() or c in "_.-" for c in clean_user):
        error = "Username must be at least 3 characters (letters, numbers, _, ., -)."
    elif len(password) < 4:
        error = "Password must be at least 4 characters long."
    elif db.scalar(select(User.id).where(func.lower(User.username) == clean_user.lower())):
        error = f"The username '{clean_user}' is already taken."
    elif clean_email and db.scalar(select(User.id).where(func.lower(User.email) == clean_email)):
        error = "That email address is already registered."

    if error:
        return templates.TemplateResponse(
            request,
            "register.html",
            _base_context(
                request,
                db,
                None,
                page_title="Create Free Account",
                next_url=next_url,
                error=error,
                form_username=clean_user,
                form_email=email,
                form_display_name=display_name,
            ),
            status_code=400,
        )

    new_user = User(
        username=clean_user,
        email=clean_email,
        display_name=(display_name.strip() or clean_user),
        password_hash=hash_password(password),
        is_admin=False,
        preferred_categories=[],
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    _, raw_mcp_key = generate_api_token(new_user, "My First AI Agent Key", db)

    safe_next = next_url if next_url.startswith("/") and not next_url.startswith("/admin") else "/account"
    response = RedirectResponse(url=safe_next, status_code=303)
    _set_session_cookie(response, new_user)
    response.set_cookie(
        key=NEW_TOKEN_COOKIE,
        value=raw_mcp_key,
        httponly=True,
        samesite="lax",
        max_age=300,
        path="/account",
    )
    return response


@router.get("/login", response_class=HTMLResponse)
def login_page(
    request: Request,
    next: str = Query(default="/account"),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    if user:
        return RedirectResponse(url="/account", status_code=303)
    return templates.TemplateResponse(
        request,
        "login.html",
        _base_context(request, db, None, page_title="Reader Sign In", next_url=next, error=None),
    )


@router.post("/login", response_class=HTMLResponse)
def login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    next_url: str = Form(default="/account"),
    db: Session = Depends(get_db),
):
    user = db.scalar(select(User).where(User.username == username.strip()))
    if not user or not verify_password(password, user.password_hash):
        return templates.TemplateResponse(
            request,
            "login.html",
            _base_context(
                request,
                db,
                None,
                page_title="Reader Sign In",
                next_url=next_url,
                error="Invalid username or password.",
                form_username=username,
            ),
            status_code=401,
        )

    safe_next = next_url if next_url.startswith("/") and not next_url.startswith("/admin") else "/account"
    response = RedirectResponse(url=safe_next, status_code=303)
    _set_session_cookie(response, user)
    return response


@router.post("/logout")
@router.get("/logout")
def logout():
    response = RedirectResponse(url="/", status_code=303)
    response.delete_cookie(settings.SESSION_COOKIE_NAME, path="/")
    response.delete_cookie(NEW_TOKEN_COOKIE, path="/account")
    return response


@router.get("/account", response_class=HTMLResponse)
def account_page(
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    if not user:
        return RedirectResponse(url="/login?next=/account", status_code=303)

    tokens = db.scalars(
        select(ApiToken)
        .where(ApiToken.user_id == user.id, ApiToken.is_active.is_(True))
        .order_by(desc(ApiToken.created_at))
    ).all()

    bookmarks = db.scalars(
        select(Article)
        .join(Bookmark, Bookmark.article_id == Article.id)
        .options(joinedload(Article.category))
        .where(Bookmark.user_id == user.id)
        .order_by(desc(Bookmark.created_at))
    ).all()

    newly_created_token = request.cookies.get(NEW_TOKEN_COOKIE)

    response = templates.TemplateResponse(
        request,
        "account.html",
        _base_context(
            request,
            db,
            user,
            page_title="Reader & AI Agent Hub",
            tokens=tokens,
            bookmarks=bookmarks,
            newly_created_token=newly_created_token,
            mcp_endpoint=f"{str(request.base_url).rstrip('/')}/mcp",
        ),
    )
    if newly_created_token:
        response.delete_cookie(NEW_TOKEN_COOKIE, path="/account")
    return response


@router.post("/account/tokens")
def account_create_token(
    name: str = Form(default="AI Agent Key"),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    if not user:
        return RedirectResponse(url="/login?next=/account", status_code=303)
    _, raw_token = generate_api_token(user, name, db)
    response = RedirectResponse(url="/account", status_code=303)
    response.set_cookie(
        key=NEW_TOKEN_COOKIE,
        value=raw_token,
        httponly=True,
        samesite="lax",
        max_age=300,
        path="/account",
    )
    return response


@router.post("/account/tokens/{token_id}/revoke")
def account_revoke_token(
    token_id: int,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    if not user:
        return RedirectResponse(url="/login?next=/account", status_code=303)
    token_obj = db.scalar(
        select(ApiToken).where(ApiToken.id == token_id, ApiToken.user_id == user.id)
    )
    if token_obj:
        token_obj.is_active = False
        db.commit()
    return RedirectResponse(url="/account", status_code=303)


@router.post("/account/preferences")
async def account_update_preferences(
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    if not user:
        return RedirectResponse(url="/login?next=/account", status_code=303)
    form_data = await request.form()
    selected = [str(v) for v in form_data.getlist("categories")]
    user.preferred_categories = selected
    db.commit()
    return RedirectResponse(url="/account?saved=1", status_code=303)
