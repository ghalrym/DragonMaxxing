from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware
from starlette.routing import Route as StarletteRoute

from app import models  # noqa: F401
from app.categories import category_datalist, channel_info, get_channels
from app.cli import ensure_admin_token
from app.config import BASE_DIR, MEDIA_PATH, settings
from app.db import SessionLocal, get_db
from app.mcp_servers import McpContextMiddleware, admin_mcp, user_mcp
from app.models import Admin, ApiToken, Article, Comment, Subscriber, User
from app.schemas import ArticleCreate, ArticleDetail, ArticleUpdate, CommentCreate
from app.security import (
    Principal,
    current_admin,
    current_principal,
    current_user,
    generate_token,
    hash_password,
    verify_password,
)
from app.service import (
    build_article_filter,
    create_article_record,
    find_article,
    serialize_article,
    update_article_record,
)
from app.utils import make_excerpt, reading_time, render_markdown, save_uploaded_image, slugify, plain_text

from sqlalchemy.orm import Session
from fastapi import Depends


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with user_mcp.session_manager.run(), admin_mcp.session_manager.run():
        yield


app = FastAPI(
    title="Cedarbrook Signal API",
    description=(
        "Public REST API and Agent Relay (MCP over HTTP) for the Cedarbrook Signal newsroom. "
        "Authenticate with `Authorization: Bearer <token>` to read Subscriber Exclusive dispatches."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["Mcp-Session-Id"],
)
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.secret_key,
    session_cookie="cb_session",
    max_age=60 * 60 * 24 * 30,
    same_site="lax",
    https_only=settings.session_https_only,
)

STATIC_DIR = BASE_DIR / "app" / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.mount("/media", StaticFiles(directory=str(MEDIA_PATH)), name="media")

# Register MCP Streamable HTTP ASGI endpoints directly at both /path and /path/ to avoid 307 redirects.
for _mcp, _path, _name in ((user_mcp, "/mcp", "user-mcp"), (admin_mcp, "/admin/mcp", "admin-mcp")):
    _starlette = _mcp.streamable_http_app()
    for _route in _starlette.routes:
        _ep = getattr(_route, "endpoint", None)
        if _ep is None or type(_route).__name__ != "Route":
            continue
        _wrapped = McpContextMiddleware(_ep)
        app.router.routes.append(StarletteRoute(_path, _wrapped, methods=["GET", "POST", "DELETE"], name=_name, include_in_schema=False))
        app.router.routes.append(StarletteRoute(_path + "/", _wrapped, methods=["GET", "POST", "DELETE"], name=_name + "-slash", include_in_schema=False))

templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))

templates.env.filters["markdown"] = render_markdown
templates.env.filters["excerpt"] = make_excerpt
templates.env.filters["reading_time"] = reading_time
templates.env.filters["dtformat"] = lambda dt, fmt="%b %d, %Y": dt.strftime(fmt) if dt else ""
templates.env.globals["site_name"] = "Cedarbrook Signal"



def render_tpl(name: str, ctx: dict[str, Any], status_code: int = 200) -> HTMLResponse:
    ctx = dict(ctx)
    ctx.setdefault("request", None)
    return templates.TemplateResponse(request=ctx["request"], name=name, context=ctx, status_code=status_code)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": exc.errors(), "message": "Invalid request parameters"})


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    is_api = request.url.path.startswith(("/api", "/mcp", "/admin/mcp"))
    accepts_html = "text/html" in request.headers.get("accept", "")
    if exc.status_code == 404 and not is_api and (accepts_html or not request.url.path.startswith("/static")):
        with SessionLocal() as db:
            ctx = base_context(request, db)
            ctx["page_title"] = "Signal Lost (404) — Cedarbrook Signal"
            return render_tpl("404.html", ctx, status_code=404)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail}, headers=getattr(exc, "headers", None))


def base_context(request: Request, db: Session) -> dict[str, Any]:
    channels = get_channels(db)
    user = current_user(request, db)
    ticker_rows = db.scalars(
        select(Article).where(Article.is_published.is_(True)).order_by(Article.published_at.desc()).limit(8)
    ).all()
    return {
        "request": request,
        "channels": channels,
        "current_user": user,
        "ticker_articles": ticker_rows,
        "subscribed": request.query_params.get("subscribed") == "1",
        "current_year": datetime.now(timezone.utc).year,
    }


def safe_next(next_url: str | None, fallback: str = "/account") -> str:
    if next_url and next_url.startswith("/") and not next_url.startswith("//") and not next_url.startswith("/\\"):
        return next_url
    return fallback


# ---------------------------------------------------------------------------
# Public web pages
# ---------------------------------------------------------------------------


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def landing_page(request: Request, db: Session = Depends(get_db)):
    articles = db.scalars(
        select(Article).where(Article.is_published.is_(True)).order_by(Article.published_at.desc()).limit(60)
    ).all()
    principal = current_principal(request, db)
    can_premium = principal is not None

    hero = next((a for a in articles if a.source_file and a.source_file.startswith("01_")), articles[0] if articles else None)
    side_stack = [a for a in articles if hero and a.id != hero.id][:4]
    premium_spotlight = [a for a in articles if a.is_premium][:3]
    latest_wire = articles[:8]
    channel_shelves = []
    for ch in get_channels(db, include_empty_presets=False):
        rows = db.scalars(
            select(Article)
            .where(Article.is_published.is_(True), Article.category_slug == ch["slug"])
            .order_by(Article.published_at.desc())
            .limit(3)
        ).all()
        if rows:
            channel_shelves.append({"channel": ch, "articles": rows})

    total_members = db.scalar(select(func.count(User.id))) or 0
    ctx = base_context(request, db)
    ctx.update(
        hero=hero,
        side_stack=side_stack,
        premium_spotlight=premium_spotlight,
        latest_wire=latest_wire,
        channel_shelves=channel_shelves,
        can_premium=can_premium,
        member_count=total_members,
        total_articles=db.scalar(select(func.count(Article.id)).where(Article.is_published.is_(True))) or 0,
        page_title="Cedarbrook Signal — The valley, in frequency",
    )
    return render_tpl("index.html", ctx)


@app.get("/category/{slug}", response_class=HTMLResponse, include_in_schema=False)
async def category_page(slug: str, request: Request, page: int = Query(default=1, ge=1), db: Session = Depends(get_db)):
    ch_slug = slugify(slug)
    rows_count = db.scalar(
        select(func.count(Article.id)).where(Article.is_published.is_(True), Article.category_slug == ch_slug)
    )
    name_row = db.scalar(
        select(Article.category).where(Article.category_slug == ch_slug).limit(1)
    )
    info = channel_info(ch_slug, name_row)
    per_page = 12
    articles = db.scalars(
        select(Article)
        .where(Article.is_published.is_(True), Article.category_slug == ch_slug)
        .order_by(Article.published_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    ).all()
    ctx = base_context(request, db)
    ctx.update(
        channel=info,
        articles=articles,
        total_count=rows_count or 0,
        page=page,
        pages=max(1, ((rows_count or 0) + per_page - 1) // per_page),
        page_title=f"{info['label']} — Cedarbrook Signal",
    )
    return render_tpl("category.html", ctx)


def teaser_html(md: str) -> str:
    paragraphs = [p.strip() for p in md.split("\n\n") if p.strip() and not p.strip().startswith("!")]
    chosen = "\n\n".join(paragraphs[:1]) if paragraphs else make_excerpt(md, 35)
    if len(chosen) > 420:
        chosen = chosen[:420].rsplit(" ", 1)[0] + "…"
    return render_markdown(chosen)


@app.get("/article/{slug}", response_class=HTMLResponse, include_in_schema=False)
async def article_page(slug: str, request: Request, db: Session = Depends(get_db)):
    article = db.scalar(select(Article).where(Article.slug == slug, Article.is_published.is_(True)))
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    principal = current_principal(request, db)
    locked = article.is_premium and principal is None
    if not locked:
        article.views = (article.views or 0) + 1
        db.commit()

    related = db.scalars(
        select(Article)
        .where(Article.is_published.is_(True), Article.category_slug == article.category_slug, Article.id != article.id)
        .order_by(Article.published_at.desc())
        .limit(3)
    ).all()
    ctx = base_context(request, db)
    ctx.update(
        article=article,
        locked=locked,
        teaser_html=teaser_html(article.body_markdown) if locked else "",
        body_html=render_markdown(article.body_markdown) if not locked else "",
        channel=channel_info(article.category_slug, article.category),
        related=related,
        comments=article.comments,
        comment_error=request.query_params.get("comment_error"),
        page_title=f"{article.title} — Cedarbrook Signal",
    )
    return render_tpl("article.html", ctx)


@app.post("/article/{slug}/comment", include_in_schema=False)
async def post_comment(
    slug: str,
    request: Request,
    body: str = Form(...),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    if not user:
        return RedirectResponse(f"/login?next=/article/{slug}", status_code=303)
    article = db.scalar(select(Article).where(Article.slug == slug, Article.is_published.is_(True)))
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    clean = body.strip()
    if clean and len(clean) <= 2000:
        db.add(Comment(article_id=article.id, user_id=user.id, body=clean))
        db.commit()
    return RedirectResponse(f"/article/{slug}#dispatches", status_code=303)


@app.get("/search", response_class=HTMLResponse, include_in_schema=False)
async def search_page(request: Request, q: str = "", db: Session = Depends(get_db)):
    results = []
    if q.strip():
        results = db.scalars(
            build_article_filter(query=q.strip()).order_by(Article.published_at.desc()).limit(50)
        ).all()
    ctx = base_context(request, db)
    ctx.update(results=results, q=q, page_title=f"Search '{q}' — Cedarbrook Signal")
    return render_tpl("search.html", ctx)


@app.get("/developers", response_class=HTMLResponse, include_in_schema=False)
async def developers_page(request: Request, db: Session = Depends(get_db)):
    base_url = str(request.base_url).rstrip("/")
    ctx = base_context(request, db)
    ctx.update(page_title="Developer & Agent Relay — Cedarbrook Signal", mcp_url=f"{base_url}/mcp", base_url=base_url)
    return render_tpl("developers.html", ctx)


@app.post("/subscribe", include_in_schema=False)
async def subscribe_email(request: Request, email: str = Form(...), db: Session = Depends(get_db)):
    clean = email.strip().lower()
    if "@" in clean and "." in clean and len(clean) <= 255:
        exists = db.scalar(select(Subscriber).where(Subscriber.email == clean))
        if not exists:
            db.add(Subscriber(email=clean))
            db.commit()
    referer = request.headers.get("referer") or "/"
    path = referer.split("?")[0]
    return RedirectResponse(f"{path}?subscribed=1#dispatch-letter", status_code=303)


# ---------------------------------------------------------------------------
# User auth & account portal
# ---------------------------------------------------------------------------


@app.get("/login", response_class=HTMLResponse, include_in_schema=False)
async def login_form(request: Request, next: str = "", db: Session = Depends(get_db)):
    if current_user(request, db):
        return RedirectResponse(safe_next(next or None), status_code=303)
    ctx = base_context(request, db)
    ctx.update(page_title="Sign in — Cedarbrook Signal", next=next, error=None)
    return render_tpl("login.html", ctx)


@app.post("/login", response_class=HTMLResponse, include_in_schema=False)
async def login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    next: str = Form(default=""),
    db: Session = Depends(get_db),
):
    user = db.scalar(select(User).where(User.username == username.strip()))
    if not user or not verify_password(password, user.password_hash):
        ctx = base_context(request, db)
        ctx.update(page_title="Sign in — Cedarbrook Signal", next=next, error="That username and password do not match our masthead.")
        return render_tpl("login.html", ctx, status_code=401)
    request.session["user_id"] = user.id
    return RedirectResponse(safe_next(next or None, "/account"), status_code=303)


@app.get("/register", response_class=HTMLResponse, include_in_schema=False)
async def register_form(request: Request, next: str = "", db: Session = Depends(get_db)):
    if current_user(request, db):
        return RedirectResponse(safe_next(next or None), status_code=303)
    ctx = base_context(request, db)
    ctx.update(page_title="Create free account — Cedarbrook Signal", next=next, error=None)
    return render_tpl("register.html", ctx)


@app.post("/register", response_class=HTMLResponse, include_in_schema=False)
async def register_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    email: str = Form(default=""),
    next: str = Form(default=""),
    db: Session = Depends(get_db),
):
    clean_user = username.strip()
    clean_email = email.strip().lower() or None
    error = None
    if len(clean_user) < 3 or len(clean_user) > 64 or not all(c.isalnum() or c in "_-" for c in clean_user):
        error = "Username must be 3–64 characters using letters, numbers, underscores, or hyphens."
    elif len(password) < 4:
        error = "Password must be at least 4 characters."
    elif db.scalar(select(User).where(User.username == clean_user)):
        error = "That username is already on a masthead. Try another or sign in."
    elif clean_email and db.scalar(select(User).where(User.email == clean_email)):
        error = "An account already uses that email address."

    if error:
        ctx = base_context(request, db)
        ctx.update(page_title="Create free account — Cedarbrook Signal", next=next, error=error)
        return render_tpl("register.html", ctx, status_code=400)

    user = User(username=clean_user, email=clean_email, password_hash=hash_password(password))
    db.add(user)
    db.flush()
    token = ApiToken(token=generate_token("user"), label="Default reader relay", user_id=user.id)
    db.add(token)
    db.commit()
    request.session["user_id"] = user.id
    target = safe_next(next or None, "/account")
    sep = "&" if "?" in target else "?"
    return RedirectResponse(f"{target}{sep}welcome=1", status_code=303)


@app.post("/logout", include_in_schema=False)
async def logout(request: Request):
    request.session.pop("user_id", None)
    return RedirectResponse("/", status_code=303)


@app.get("/account", response_class=HTMLResponse, include_in_schema=False)
async def account_page(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login?next=/account", status_code=303)
    tokens = db.scalars(
        select(ApiToken).where(ApiToken.user_id == user.id).order_by(ApiToken.created_at.desc())
    ).all()
    base_url = str(request.base_url).rstrip("/")
    ctx = base_context(request, db)
    ctx.update(
        user=user,
        tokens=tokens,
        mcp_url=f"{base_url}/mcp",
        base_url=base_url,
        welcome=request.query_params.get("welcome") == "1",
        page_title="Your Field Kit — Cedarbrook Signal",
    )
    return render_tpl("account.html", ctx)


@app.post("/account/tokens", include_in_schema=False)
async def create_user_token(request: Request, label: str = Form(default="Agent token"), db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login?next=/account", status_code=303)
    clean_label = label.strip()[:120] or "Agent token"
    db.add(ApiToken(token=generate_token("user"), label=clean_label, user_id=user.id))
    db.commit()
    return RedirectResponse("/account#relay-keys", status_code=303)


@app.post("/account/tokens/{token_id}/revoke", include_in_schema=False)
async def revoke_user_token(token_id: int, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login?next=/account", status_code=303)
    tok = db.scalar(select(ApiToken).where(ApiToken.id == token_id, ApiToken.user_id == user.id))
    if tok:
        db.delete(tok)
        db.commit()
    return RedirectResponse("/account#relay-keys", status_code=303)


# ---------------------------------------------------------------------------
# Public REST API
# ---------------------------------------------------------------------------


@app.get("/api/health", tags=["System"])
async def api_health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    count = db.scalar(select(func.count(Article.id))) or 0
    return {"status": "ok", "database": "ok", "articles": count, "service": "cedarbrook-signal"}


@app.get("/api/categories", tags=["Categories"])
async def api_categories(db: Session = Depends(get_db)):
    rows = []
    for ch in get_channels(db):
        rows.append({"name": ch["label"], "slug": ch["slug"], "count": ch["count"], "freq": ch["freq"], "blurb": ch["blurb"]})
    return {"count": len(rows), "results": rows}


@app.get("/api/articles", tags=["Articles"])
async def api_articles(
    request: Request,
    category: str | None = Query(default=None, description="Category slug or exact name"),
    q: str | None = Query(default=None, description="Keyword search"),
    premium: bool | None = Query(default=None, description="Filter premium-only (true) or free-only (false)"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    since: datetime | None = Query(default=None, description="Only articles published after this ISO timestamp"),
    full: bool = Query(default=False, description="Include body_markdown for unlocked articles"),
    db: Session = Depends(get_db),
):
    stmt = build_article_filter(category=category, query=q, premium=premium, since=since)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(Article.published_at.desc()).offset(offset).limit(limit)).all()
    principal = current_principal(request, db)
    can_premium = principal is not None
    results = []
    for a in rows:
        item = serialize_article(a, can_premium, detail=full)
        if item.get("body_markdown") is None:
            item.pop("body_markdown", None)
            item.pop("body_html", None)
        results.append(item)
    return {
        "total": total,
        "count": len(results),
        "limit": limit,
        "offset": offset,
        "authenticated": principal is not None,
        "premium_access": can_premium,
        "results": results,
    }


@app.get("/api/articles/{slug}", response_model=ArticleDetail, tags=["Articles"], responses={403: {"description": "Premium article requires account"}})
async def api_article_detail(slug: str, request: Request, db: Session = Depends(get_db)):
    article = db.scalar(select(Article).where(Article.slug == slug, Article.is_published.is_(True)))
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    principal = current_principal(request, db)
    can_premium = principal is not None
    if article.is_premium and not can_premium:
        raise HTTPException(
            status_code=403,
            detail={
                "error": "premium_required",
                "message": "This is a premium Subscriber Exclusive article. Create a free account to read it and connect your AI agents.",
                "slug": article.slug,
                "title": article.title,
                "excerpt": make_excerpt(article.body_markdown, 40),
                "how_to_authenticate": "Send 'Authorization: Bearer <api_token>' from your Cedarbrook Signal account page.",
            },
        )
    data = serialize_article(article, True, detail=True)
    return ArticleDetail(**data)


@app.get("/api/articles/{slug}/comments", tags=["Articles"])
async def api_list_comments(slug: str, db: Session = Depends(get_db)):
    article = db.scalar(select(Article).where(Article.slug == slug, Article.is_published.is_(True)))
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    return {
        "results": [
            {"id": c.id, "username": c.user.username if c.user else "reader", "body": c.body, "created_at": c.created_at.isoformat()}
            for c in article.comments
        ]
    }


@app.post("/api/articles/{slug}/comments", status_code=201, tags=["Articles"])
async def api_create_comment(slug: str, payload: CommentCreate, request: Request, db: Session = Depends(get_db)):
    principal = current_principal(request, db)
    if not principal or principal.kind != "user":
        raise HTTPException(status_code=401, detail="User authentication required to post comments")
    article = db.scalar(select(Article).where(Article.slug == slug, Article.is_published.is_(True)))
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    comment = Comment(article_id=article.id, user_id=principal.id, body=payload.body.strip())
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return {"id": comment.id, "username": principal.username, "body": comment.body, "created_at": comment.created_at.isoformat()}


@app.post("/api/articles/{slug}/boost", tags=["Articles"])
async def api_boost(slug: str, db: Session = Depends(get_db)):
    article = db.scalar(select(Article).where(Article.slug == slug, Article.is_published.is_(True)))
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    article.boosts = (article.boosts or 0) + 1
    db.commit()
    return {"slug": article.slug, "boosts": article.boosts}


@app.get("/api/me", tags=["System"])
async def api_me(request: Request, db: Session = Depends(get_db)):
    principal = current_principal(request, db)
    if not principal:
        return {"authenticated": False, "kind": "anonymous"}
    return {"authenticated": True, "kind": principal.kind, "username": principal.username, "id": principal.id}


def require_admin_principal(request: Request, db: Session) -> Principal:
    p = current_principal(request, db)
    if not p or p.kind != "admin":
        raise HTTPException(status_code=401, detail="Admin authentication required (Bearer admin token or admin session)")
    return p


@app.post("/api/articles", status_code=201, tags=["Articles (Admin Write)"], response_model=ArticleDetail)
async def api_admin_create_article(payload: ArticleCreate, request: Request, db: Session = Depends(get_db)):
    principal = require_admin_principal(request, db)
    try:
        article = create_article_record(db, payload, default_author=principal.username)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return ArticleDetail(**serialize_article(article, True, detail=True))


@app.patch("/api/articles/{slug}", tags=["Articles (Admin Write)"], response_model=ArticleDetail)
async def api_admin_update_article(slug: str, payload: ArticleUpdate, request: Request, db: Session = Depends(get_db)):
    require_admin_principal(request, db)
    article = find_article(db, slug)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    try:
        updated = update_article_record(db, article, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return ArticleDetail(**serialize_article(updated, True, detail=True))


@app.put("/api/articles/{slug}", tags=["Articles (Admin Write)"], response_model=ArticleDetail)
async def api_admin_replace_article(slug: str, payload: ArticleUpdate, request: Request, db: Session = Depends(get_db)):
    return await api_admin_update_article(slug, payload, request, db)


@app.delete("/api/articles/{slug}", tags=["Articles (Admin Write)"])
async def api_admin_delete_article(slug: str, request: Request, db: Session = Depends(get_db)):
    require_admin_principal(request, db)
    article = find_article(db, slug)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    title = article.title
    db.delete(article)
    db.commit()
    return {"deleted": True, "slug": slug, "title": title}


@app.get("/rss.xml", include_in_schema=False)
async def rss_feed(request: Request, db: Session = Depends(get_db)):
    base_url = str(request.base_url).rstrip("/")
    rows = db.scalars(
        select(Article).where(Article.is_published.is_(True)).order_by(Article.published_at.desc()).limit(30)
    ).all()
    items = []
    for a in rows:
        desc = make_excerpt(a.body_markdown, 50) if a.is_premium else render_markdown(a.body_markdown)
        if a.is_premium:
            desc = make_excerpt(a.body_markdown, 50) + " [Subscriber Exclusive — free account required]"
        pub = a.published_at.strftime("%a, %d %b %Y %H:%M:%S GMT")
        items.append(
            f"<item><title>{escape(a.title)}</title><link>{escape(base_url + '/article/' + a.slug)}</link>"
            f"<guid>{escape(base_url + '/article/' + a.slug)}</guid><pubDate>{pub}</pubDate>"
            f"<category>{escape(a.category)}</category><description>{escape(desc)}</description></item>"
        )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<rss version="2.0"><channel><title>Cedarbrook Signal</title>'
        f"<link>{escape(base_url)}</link><description>The valley, in frequency. Independent dispatches from Cedarbrook.</description>"
        + "".join(items)
        + "</channel></rss>"
    )
    return Response(content=xml, media_type="application/rss+xml")


@app.get("/sitemap.xml", include_in_schema=False)
async def sitemap(request: Request, db: Session = Depends(get_db)):
    base_url = str(request.base_url).rstrip("/")
    urls = [base_url, f"{base_url}/developers", f"{base_url}/login", f"{base_url}/register"]
    for ch in get_channels(db, include_empty_presets=False):
        urls.append(f"{base_url}/category/{ch['slug']}")
    for a in db.scalars(select(Article.slug).where(Article.is_published.is_(True))).all():
        urls.append(f"{base_url}/article/{a}")
    body = "".join(f"<url><loc>{escape(u)}</loc></url>" for u in urls)
    return Response(
        content=f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>',
        media_type="application/xml",
    )


@app.get("/robots.txt", response_class=PlainTextResponse, include_in_schema=False)
async def robots():
    return "User-agent: *\nAllow: /\n"


# ---------------------------------------------------------------------------
# Hidden Admin CMS (/admin) — not linked anywhere on the public site
# ---------------------------------------------------------------------------


def ensure_admin_session_or_token(request: Request, db: Session) -> Admin | None:
    return current_admin(request, db)


@app.get("/admin", response_class=HTMLResponse, include_in_schema=False)
async def admin_dashboard(request: Request, edit: str = "", saved: int = 0, db: Session = Depends(get_db)):
    admin = current_admin(request, db)
    if not admin:
        ctx = base_context(request, db)
        return render_tpl("admin/login.html", {**ctx, "error": None, "page_title": "Operator Access"})

    token_obj = ensure_admin_token(db, admin)
    articles = db.scalars(select(Article).order_by(Article.published_at.desc())).all()
    edit_article = find_article(db, edit) if edit else None
    seed_img_dir = Path(settings.seed_dir) / "images"
    if not seed_img_dir.is_absolute():
        seed_img_dir = BASE_DIR / seed_img_dir
    seed_images = sorted(
        p.name for p in seed_img_dir.glob("*")
        if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")
    )
    user_count = db.scalar(select(func.count(User.id))) or 0
    sub_count = db.scalar(select(func.count(Subscriber.id))) or 0
    premium_count = sum(1 for a in articles if a.is_premium)
    base_url = str(request.base_url).rstrip("/")
    ctx = base_context(request, db)
    ctx.update(
        admin=admin,
        operator_logged_in=True,
        articles=articles,
        edit_article=edit_article,
        seed_images=seed_images,
        categories_list=category_datalist(db),
        admin_token=token_obj.token,
        admin_mcp_url=f"{base_url}/admin/mcp",
        user_mcp_url=f"{base_url}/mcp",
        stats={"total": len(articles), "premium": premium_count, "users": user_count, "subscribers": sub_count},
        saved=saved,
        form_error=request.session.pop("admin_form_error", None),
        page_title="Press Desk — Operator",
    )
    return render_tpl("admin/dashboard.html", ctx)


@app.post("/admin/login", response_class=HTMLResponse, include_in_schema=False)
async def admin_login(request: Request, username: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    admin = db.scalar(select(Admin).where(Admin.username == username.strip()))
    if not admin or not verify_password(password, admin.password_hash):
        ctx = base_context(request, db)
        return render_tpl("admin/login.html", {**ctx, "error": "Invalid operator credentials.", "page_title": "Operator Access"}, status_code=401)
    request.session["admin_id"] = admin.id
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/logout", include_in_schema=False)
async def admin_logout(request: Request):
    request.session.pop("admin_id", None)
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/articles", include_in_schema=False)
async def admin_save_article(
    request: Request,
    article_id: str = Form(default=""),
    title: str = Form(...),
    subtitle: str = Form(default=""),
    author: str = Form(default="Signal Desk"),
    category: str = Form(default="Community & Events"),
    tags: str = Form(default=""),
    body_markdown: str = Form(...),
    is_premium: str | None = Form(default=None),
    is_published: str | None = Form(default=None),
    image_url: str = Form(default=""),
    image_alt: str = Form(default=""),
    image_file: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
):
    admin = current_admin(request, db)
    if not admin:
        return RedirectResponse("/admin", status_code=303)
    resolved_image_url = image_url.strip() or None
    try:
        if image_file and image_file.filename:
            content = await image_file.read()
            resolved_image_url = save_uploaded_image(content, image_file.filename)
        tag_list = [t.strip() for t in tags.split(",") if t.strip()]
        premium_flag = is_premium in ("on", "true", "1")
        published_flag = is_published in ("on", "true", "1")
        if article_id:
            target = find_article(db, article_id)
            if not target:
                raise ValueError("Article to edit no longer exists")
            updated = update_article_record(
                db,
                target,
                ArticleUpdate(
                    title=title,
                    subtitle=subtitle or None,
                    author=author or "Signal Desk",
                    category=category or "Community & Events",
                    body_markdown=body_markdown,
                    tags=tag_list,
                    is_premium=premium_flag,
                    is_published=published_flag,
                    image_url=resolved_image_url,
                    image_alt=image_alt or title,
                ),
            )
            return RedirectResponse(f"/admin?edit={updated.id}&saved=1", status_code=303)
        created = create_article_record(
            db,
            ArticleCreate(
                title=title,
                subtitle=subtitle or None,
                author=author or admin.username,
                category=category or "Community & Events",
                body_markdown=body_markdown,
                tags=tag_list,
                is_premium=premium_flag,
                is_published=published_flag,
                image_url=resolved_image_url,
                image_alt=image_alt or title,
            ),
            default_author=admin.username,
        )
        return RedirectResponse(f"/admin?saved=1&edit={created.id}", status_code=303)
    except ValueError as exc:
        request.session["admin_form_error"] = str(exc)
        return RedirectResponse(f"/admin?edit={article_id}" if article_id else "/admin", status_code=303)


@app.post("/admin/articles/{article_id}/toggle-premium", include_in_schema=False)
async def admin_toggle_premium(article_id: int, request: Request, db: Session = Depends(get_db)):
    if not current_admin(request, db):
        return RedirectResponse("/admin", status_code=303)
    article = db.get(Article, article_id)
    if article:
        article.is_premium = not article.is_premium
        db.commit()
    referer = request.headers.get("referer") or ""
    return RedirectResponse("/admin" if "/admin" not in referer else referer, status_code=303)


@app.post("/admin/articles/{article_id}/toggle-publish", include_in_schema=False)
async def admin_toggle_publish(article_id: int, request: Request, db: Session = Depends(get_db)):
    if not current_admin(request, db):
        return RedirectResponse("/admin", status_code=303)
    article = db.get(Article, article_id)
    if article:
        article.is_published = not article.is_published
        db.commit()
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/articles/{article_id}/delete", include_in_schema=False)
async def admin_delete_article(article_id: int, request: Request, db: Session = Depends(get_db)):
    if not current_admin(request, db):
        return RedirectResponse("/admin", status_code=303)
    article = db.get(Article, article_id)
    if article:
        db.delete(article)
        db.commit()
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/token/rotate", include_in_schema=False)
async def admin_rotate_token(request: Request, db: Session = Depends(get_db)):
    admin = current_admin(request, db)
    if admin:
        for tok in db.scalars(select(ApiToken).where(ApiToken.admin_id == admin.id, ApiToken.label == "Admin primary key")).all():
            db.delete(tok)
        db.commit()
        db.add(ApiToken(token=generate_token("admin"), label="Admin primary key", admin_id=admin.id))
        db.commit()
    return RedirectResponse("/admin#agent-relay", status_code=303)


@app.post("/admin/preview", include_in_schema=False)
async def admin_markdown_preview(request: Request, db: Session = Depends(get_db)):
    if not current_admin(request, db):
        return JSONResponse(status_code=401, content={"detail": "Admin session required"})
    body = await request.json()
    return {"html": render_markdown(str(body.get("markdown", "")))}
