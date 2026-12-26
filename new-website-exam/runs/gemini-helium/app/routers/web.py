from datetime import datetime, timezone
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import ApiToken, Article, Category, User
from app.security import (
    clear_reader_session,
    generate_api_token,
    get_current_reader,
    hash_password,
    set_reader_session,
    verify_password,
)
from app.templating import templates
from app.utils import (
    build_teaser_html,
    get_live_desk_status,
    render_markdown,
    safe_redirect_target,
)

router = APIRouter(include_in_schema=False)


def _nav_categories(db: Session) -> list[dict]:
    counts = dict(
        db.execute(
            select(Article.category_id, func.count(Article.id))
            .where(Article.is_published.is_(True))
            .group_by(Article.category_id)
        ).all()
    )
    cats = db.scalars(select(Category).order_by(Category.sort_order, Category.name)).all()
    return [
        {
            "id": c.id,
            "name": c.name,
            "slug": c.slug,
            "description": c.description,
            "accent_color": c.accent_color,
            "count": counts.get(c.id, 0),
        }
        for c in cats
    ]


def _base_ctx(request: Request, db: Session, **extra) -> dict:
    user = get_current_reader(request, db)
    ctx = {
        "request": request,
        "current_user": user,
        "categories": _nav_categories(db),
        "live_desk": get_live_desk_status(),
        "now_year": datetime.now(timezone.utc).year,
        "today_label": datetime.now(timezone.utc).strftime("%A, %B %d, %Y"),
        "active_category": None,
    }
    ctx.update(extra)
    return ctx


@router.get("/", response_class=HTMLResponse)
def landing_page(request: Request, db: Session = Depends(get_db)) -> Response:
    articles = db.scalars(
        select(Article)
        .options(joinedload(Article.category))
        .where(Article.is_published.is_(True))
        .order_by(Article.published_at.desc().nullslast(), Article.created_at.desc())
    ).all()

    featured = [a for a in articles if a.is_featured]
    lead_story = featured[0] if featured else (articles[0] if articles else None)
    secondary_featured = [a for a in featured if lead_story and a.id != lead_story.id][:3]
    if len(secondary_featured) < 3:
        seen = {lead_story.id} if lead_story else set()
        seen.update(a.id for a in secondary_featured)
        for a in articles:
            if a.id not in seen:
                secondary_featured.append(a)
                seen.add(a.id)
            if len(secondary_featured) >= 3:
                break

    premium_stories = [a for a in articles if a.is_premium]
    free_stories = [a for a in articles if not a.is_premium]

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context=_base_ctx(
            request,
            db,
            lead_story=lead_story,
            secondary_featured=secondary_featured,
            all_articles=articles,
            premium_stories=premium_stories,
            free_stories=free_stories,
            total_count=len(articles),
            premium_count=len(premium_stories),
        ),
    )


@router.get("/category/{slug}", response_class=HTMLResponse)
def category_page(slug: str, request: Request, db: Session = Depends(get_db)) -> Response:
    category = db.scalar(select(Category).where(Category.slug == slug))
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")
    articles = db.scalars(
        select(Article)
        .options(joinedload(Article.category))
        .where(Article.is_published.is_(True), Article.category_id == category.id)
        .order_by(Article.published_at.desc().nullslast(), Article.created_at.desc())
    ).all()
    other_categories = [c for c in _nav_categories(db) if c["slug"] != slug]
    return templates.TemplateResponse(
        request=request,
        name="category.html",
        context=_base_ctx(
            request,
            db,
            category=category,
            articles=articles,
            other_categories=other_categories,
            active_category=slug,
        ),
    )


@router.get("/article/{slug}", response_class=HTMLResponse)
def article_page(slug: str, request: Request, db: Session = Depends(get_db)) -> Response:
    article = db.scalar(
        select(Article)
        .options(joinedload(Article.category))
        .where(Article.slug == slug, Article.is_published.is_(True))
    )
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")

    user = get_current_reader(request, db)
    locked = bool(article.is_premium and user is None)

    # Track page views gently
    article.view_count = (article.view_count or 0) + 1
    db.commit()

    body_html = None if locked else render_markdown(article.body_markdown)
    teaser_html = build_teaser_html(article.body_markdown) if locked else None

    related = db.scalars(
        select(Article)
        .options(joinedload(Article.category))
        .where(
            Article.is_published.is_(True),
            Article.id != article.id,
        )
        .order_by((Article.category_id == article.category_id).desc(), Article.published_at.desc().nullslast())
        .limit(3)
    ).all()

    return templates.TemplateResponse(
        request=request,
        name="article.html",
        context=_base_ctx(
            request,
            db,
            article=article,
            locked=locked,
            body_html=body_html,
            teaser_html=teaser_html,
            related_articles=related,
            active_category=article.category.slug,
            next_url=quote(f"/article/{article.slug}", safe="/"),
        ),
    )


@router.get("/search", response_class=HTMLResponse)
def search_page(
    request: Request,
    q: str = Query(default="", max_length=200),
    category: str = Query(default="", max_length=80),
    tier: str = Query(default="all", max_length=20),
    db: Session = Depends(get_db),
) -> Response:
    user = get_current_reader(request, db)
    stmt = (
        select(Article)
        .options(joinedload(Article.category))
        .where(Article.is_published.is_(True))
    )
    if category:
        cat = db.scalar(select(Category).where(Category.slug == category))
        if cat:
            stmt = stmt.where(Article.category_id == cat.id)
    if tier == "free":
        stmt = stmt.where(Article.is_premium.is_(False))
    elif tier == "premium":
        stmt = stmt.where(Article.is_premium.is_(True))
    if q.strip():
        like = f"%{q.strip()}%"
        if user:
            stmt = stmt.where(
                or_(
                    Article.title.ilike(like),
                    Article.summary.ilike(like),
                    Article.author.ilike(like),
                    Article.body_markdown.ilike(like),
                )
            )
        else:
            stmt = stmt.where(
                or_(
                    Article.title.ilike(like),
                    Article.summary.ilike(like),
                    Article.author.ilike(like),
                    (Article.is_premium.is_(False) & Article.body_markdown.ilike(like)),
                )
            )
    results = db.scalars(stmt.order_by(Article.published_at.desc().nullslast())).all()
    return templates.TemplateResponse(
        request=request,
        name="search.html",
        context=_base_ctx(
            request,
            db,
            query=q,
            selected_category=category,
            selected_tier=tier,
            results=results,
        ),
    )


@router.get("/connect-agent", response_class=HTMLResponse)
def mcp_guide_page(request: Request, db: Session = Depends(get_db)) -> Response:
    base_url = str(request.base_url).rstrip("/")
    return templates.TemplateResponse(
        request=request,
        name="mcp_guide.html",
        context=_base_ctx(request, db, base_url=base_url),
    )


# --- Reader Authentication ---

@router.get("/login", response_class=HTMLResponse)
def login_form(request: Request, next: str = "/", db: Session = Depends(get_db)) -> Response:
    safe_next = safe_redirect_target(next)
    return templates.TemplateResponse(
        request=request,
        name="auth_login.html",
        context=_base_ctx(request, db, next_url=safe_next, error=None, username=""),
    )


@router.post("/login", response_class=HTMLResponse)
def login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    next: str = Form(default="/"),
    db: Session = Depends(get_db),
) -> Response:
    ident = username.strip()
    user = db.scalar(
        select(User).where(
            or_(func.lower(User.username) == ident.lower(), func.lower(User.email) == ident.lower())
        )
    )
    if not user or not user.is_active or not verify_password(password, user.password_hash):
        return templates.TemplateResponse(
            request=request,
            name="auth_login.html",
            status_code=401,
            context=_base_ctx(
                request,
                db,
                next_url=safe_redirect_target(next),
                error="Invalid username/email or password. Please try again.",
                username=ident,
            ),
        )
    target = safe_redirect_target(next, default="/account")
    resp = RedirectResponse(url=target, status_code=303)
    set_reader_session(resp, user.id)
    return resp


@router.get("/register", response_class=HTMLResponse)
def register_form(request: Request, next: str = "/account", db: Session = Depends(get_db)) -> Response:
    safe_next = safe_redirect_target(next, default="/account")
    return templates.TemplateResponse(
        request=request,
        name="auth_register.html",
        context=_base_ctx(
            request,
            db,
            next_url=safe_next,
            error=None,
            form_data={},
        ),
    )


@router.post("/register", response_class=HTMLResponse)
def register_submit(
    request: Request,
    username: str = Form(...),
    email: str = Form(...),
    display_name: str = Form(default=""),
    password: str = Form(...),
    confirm_password: str = Form(...),
    next: str = Form(default="/account"),
    db: Session = Depends(get_db),
) -> Response:
    u_clean = username.strip()
    e_clean = email.strip().lower()
    d_clean = display_name.strip() or u_clean
    safe_next = safe_redirect_target(next, default="/account")
    form_data = {"username": u_clean, "email": e_clean, "display_name": d_clean}

    error = None
    if len(u_clean) < 3:
        error = "Username must be at least 3 characters."
    elif "@" not in e_clean or "." not in e_clean:
        error = "Please enter a valid email address."
    elif len(password) < 6:
        error = "Password must be at least 6 characters."
    elif password != confirm_password:
        error = "Passwords do not match."
    elif db.scalar(select(User).where(func.lower(User.username) == u_clean.lower())):
        error = "That username is already taken. Try another!"
    elif db.scalar(select(User).where(func.lower(User.email) == e_clean)):
        error = "An account with that email already exists."

    if error:
        return templates.TemplateResponse(
            request=request,
            name="auth_register.html",
            status_code=400,
            context=_base_ctx(request, db, next_url=safe_next, error=error, form_data=form_data),
        )

    user = User(
        username=u_clean,
        email=e_clean,
        display_name=d_clean,
        password_hash=hash_password(password),
        is_admin=False,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    resp = RedirectResponse(url=safe_next, status_code=303)
    set_reader_session(resp, user.id)
    return resp


@router.post("/logout")
def logout_submit() -> Response:
    resp = RedirectResponse(url="/", status_code=303)
    clear_reader_session(resp)
    return resp


# --- Reader Account & Personal MCP Desk ---

@router.get("/account", response_class=HTMLResponse)
def account_page(
    request: Request,
    new_token: str | None = None,
    notice: str | None = None,
    db: Session = Depends(get_db),
) -> Response:
    user = get_current_reader(request, db)
    if not user:
        return RedirectResponse(url="/login?next=/account", status_code=303)
    tokens = db.scalars(
        select(ApiToken)
        .where(ApiToken.user_id == user.id, ApiToken.scope == "reader")
        .order_by(ApiToken.created_at.desc())
    ).all()
    base_url = str(request.base_url).rstrip("/")
    premium_stories = db.scalars(
        select(Article)
        .options(joinedload(Article.category))
        .where(Article.is_published.is_(True), Article.is_premium.is_(True))
        .order_by(Article.published_at.desc().nullslast())
        .limit(4)
    ).all()
    return templates.TemplateResponse(
        request=request,
        name="account.html",
        context=_base_ctx(
            request,
            db,
            tokens=tokens,
            new_token=new_token,
            notice=notice,
            base_url=base_url,
            mcp_url=f"{base_url}/mcp",
            premium_stories=premium_stories,
        ),
    )


@router.post("/account/tokens")
def account_create_token(
    request: Request,
    name: str = Form(default="My AI Agent"),
    db: Session = Depends(get_db),
) -> Response:
    user = get_current_reader(request, db)
    if not user:
        return RedirectResponse(url="/login?next=/account", status_code=303)
    _, raw_token = generate_api_token(db, user, name=name[:120], scope="reader")
    tokens = db.scalars(
        select(ApiToken)
        .where(ApiToken.user_id == user.id, ApiToken.scope == "reader")
        .order_by(ApiToken.created_at.desc())
    ).all()
    base_url = str(request.base_url).rstrip("/")
    premium_stories = db.scalars(
        select(Article)
        .options(joinedload(Article.category))
        .where(Article.is_published.is_(True), Article.is_premium.is_(True))
        .order_by(Article.published_at.desc().nullslast())
        .limit(4)
    ).all()
    return templates.TemplateResponse(
        request=request,
        name="account.html",
        context=_base_ctx(
            request,
            db,
            tokens=tokens,
            new_token=raw_token,
            notice="New MCP agent token minted! Copy it now — it won't be shown again.",
            base_url=base_url,
            mcp_url=f"{base_url}/mcp",
            premium_stories=premium_stories,
        ),
    )


@router.post("/account/tokens/{token_id}/revoke")
def account_revoke_token(
    token_id: int,
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    user = get_current_reader(request, db)
    if not user:
        return RedirectResponse(url="/login?next=/account", status_code=303)
    tok = db.scalar(
        select(ApiToken).where(ApiToken.id == token_id, ApiToken.user_id == user.id, ApiToken.scope == "reader")
    )
    if tok:
        tok.revoked_at = datetime.now(timezone.utc)
        db.commit()
    return RedirectResponse(url="/account?notice=Token+revoked.", status_code=303)


# --- SEO helpers (intentionally omit /admin!) ---

@router.get("/robots.txt", response_class=PlainTextResponse)
def robots_txt(request: Request) -> str:
    base = str(request.base_url).rstrip("/")
    return f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n"


@router.get("/sitemap.xml")
def sitemap_xml(request: Request, db: Session = Depends(get_db)) -> Response:
    base = str(request.base_url).rstrip("/")
    cats = db.scalars(select(Category).order_by(Category.sort_order)).all()
    arts = db.scalars(select(Article).where(Article.is_published.is_(True))).all()
    urls = [f"{base}/", f"{base}/connect-agent", f"{base}/register", f"{base}/login"]
    urls.extend(f"{base}/category/{c.slug}" for c in cats)
    urls.extend(f"{base}/article/{a.slug}" for a in arts)
    xml_items = "".join(f"<url><loc>{u}</loc></url>" for u in urls)
    xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{xml_items}</urlset>'
    return Response(content=xml, media_type="application/xml")
