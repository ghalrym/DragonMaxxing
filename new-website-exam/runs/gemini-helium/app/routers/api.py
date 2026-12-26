from datetime import datetime, timezone
from pathlib import Path
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.models import AgentAuditLog, ApiToken, Article, Category, User
from app.schemas import (
    ArticleCreate,
    ArticleDetailOut,
    ArticleListResponse,
    ArticleSummaryOut,
    ArticleUpdate,
    CategoryCreate,
    CategoryOut,
    LoginRequest,
    RegisterRequest,
    StatsOut,
    TokenCreatedOut,
    TokenCreateRequest,
    TokenOut,
    UserOut,
)
from app.security import (
    clear_reader_session,
    generate_api_token,
    get_current_admin_api,
    get_current_api_user,
    hash_password,
    set_reader_session,
    verify_password,
)
from app.utils import (
    build_excerpt,
    ensure_unique_article_slug,
    ensure_unique_category_slug,
    estimate_reading_time,
    get_live_desk_status,
    render_markdown,
    validate_upload_extension,
)

settings = get_settings()
router = APIRouter(prefix="/api/v1", tags=["REST API"])


def _category_to_out(cat: Category, count: int = 0) -> CategoryOut:
    return CategoryOut(
        id=cat.id,
        name=cat.name,
        slug=cat.slug,
        description=cat.description,
        accent_color=cat.accent_color,
        sort_order=cat.sort_order,
        article_count=count,
    )


def _article_to_summary(article: Article, can_read_premium: bool, cat_count: int = 0) -> ArticleSummaryOut:
    locked = bool(article.is_premium and not can_read_premium)
    teaser = build_excerpt(article.body_markdown, max_chars=260) if locked else None
    return ArticleSummaryOut(
        id=article.id,
        slug=article.slug,
        title=article.title,
        summary=article.summary,
        author=article.author,
        category=_category_to_out(article.category, cat_count),
        cover_image_url=article.cover_image_url,
        cover_image_caption=article.cover_image_caption,
        is_premium=article.is_premium,
        is_published=article.is_published,
        is_featured=article.is_featured,
        created_via_mcp=article.created_via_mcp,
        reading_time_minutes=article.reading_time_minutes,
        view_count=article.view_count,
        published_at=article.published_at,
        created_at=article.created_at,
        updated_at=article.updated_at,
        locked=locked,
        teaser=teaser,
        url=f"/article/{article.slug}",
    )


def _article_to_detail(article: Article, can_read_premium: bool, cat_count: int = 0) -> ArticleDetailOut:
    summary = _article_to_summary(article, can_read_premium, cat_count)
    if summary.locked:
        return ArticleDetailOut(
            **summary.model_dump(),
            body_markdown=None,
            body_html=None,
            auth_hint=(
                "This is a Subscriber Exclusive article. Create a free account at /register "
                "and pass your Bearer token in the Authorization header (or sign in) to read the full story."
            ),
        )
    return ArticleDetailOut(
        **summary.model_dump(),
        body_markdown=article.body_markdown,
        body_html=render_markdown(article.body_markdown),
        auth_hint=None,
    )


def _find_article_by_ref(db: Session, id_or_slug: str, include_drafts: bool = False) -> Article | None:
    stmt = select(Article).options(joinedload(Article.category))
    if not include_drafts:
        stmt = stmt.where(Article.is_published.is_(True))
    if id_or_slug.isdigit():
        stmt = stmt.where(Article.id == int(id_or_slug))
    else:
        stmt = stmt.where(Article.slug == id_or_slug)
    return db.scalar(stmt)


def _category_counts(db: Session, only_published: bool = True) -> dict[int, int]:
    stmt = select(Article.category_id, func.count(Article.id)).group_by(Article.category_id)
    if only_published:
        stmt = stmt.where(Article.is_published.is_(True))
    return dict(db.execute(stmt).all())


# --- Health & Wire Status ---

@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    db.execute(select(1))
    return {"status": "ok", "service": settings.SITE_NAME}


@router.get("/edition/status")
def edition_status() -> dict[str, str]:
    return get_live_desk_status()


# --- Categories ---

@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)) -> list[CategoryOut]:
    counts = _category_counts(db, only_published=True)
    cats = db.scalars(select(Category).order_by(Category.sort_order, Category.name)).all()
    return [_category_to_out(c, counts.get(c.id, 0)) for c in cats]


@router.get("/categories/{slug}/articles", response_model=ArticleListResponse)
def list_category_articles(
    slug: str,
    request: Request,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> ArticleListResponse:
    cat = db.scalar(select(Category).where(Category.slug == slug))
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")
    auth = get_current_api_user(request, db)
    can_read_premium = auth is not None

    base = select(Article).where(Article.is_published.is_(True), Article.category_id == cat.id)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.scalars(
        base.options(joinedload(Article.category))
        .order_by(Article.published_at.desc().nullslast(), Article.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return ArticleListResponse(
        items=[_article_to_summary(a, can_read_premium, total) for a in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


# --- Articles & Search ---

@router.get("/articles", response_model=ArticleListResponse)
def list_articles(
    request: Request,
    category: str | None = Query(default=None, description="Category slug filter"),
    is_premium: bool | None = Query(default=None),
    featured: bool | None = Query(default=None),
    q: str | None = Query(default=None, description="Search query"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> ArticleListResponse:
    auth = get_current_api_user(request, db)
    can_read_premium = auth is not None

    stmt = select(Article).where(Article.is_published.is_(True))
    if category:
        cat = db.scalar(select(Category).where(Category.slug == category))
        if not cat:
            return ArticleListResponse(items=[], total=0, limit=limit, offset=offset)
        stmt = stmt.where(Article.category_id == cat.id)
    if is_premium is not None:
        stmt = stmt.where(Article.is_premium.is_(is_premium))
    if featured is not None:
        stmt = stmt.where(Article.is_featured.is_(featured))
    if q and q.strip():
        like = f"%{q.strip()}%"
        # Never search inside gated premium article bodies for unauthenticated callers
        if can_read_premium:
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

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.options(joinedload(Article.category))
        .order_by(Article.published_at.desc().nullslast(), Article.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    counts = _category_counts(db, only_published=True)
    return ArticleListResponse(
        items=[_article_to_summary(a, can_read_premium, counts.get(a.category_id, 0)) for a in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/search", response_model=ArticleListResponse)
def search_articles(
    request: Request,
    q: str = Query(..., min_length=1, max_length=200),
    category: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> ArticleListResponse:
    return list_articles(
        request=request,
        category=category,
        is_premium=None,
        featured=None,
        q=q,
        limit=limit,
        offset=offset,
        db=db,
    )


@router.get("/articles/{id_or_slug}", response_model=ArticleDetailOut)
def get_article(
    id_or_slug: str,
    request: Request,
    db: Session = Depends(get_db),
) -> ArticleDetailOut:
    auth = get_current_api_user(request, db)
    can_read_premium = auth is not None
    include_drafts = bool(auth and auth[0].is_admin)

    article = _find_article_by_ref(db, id_or_slug, include_drafts=include_drafts)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    counts = _category_counts(db, only_published=True)
    return _article_to_detail(article, can_read_premium, counts.get(article.category_id, 0))


# --- Auth & Reader Account ---

@router.post("/auth/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register_user(payload: RegisterRequest, response: Response, db: Session = Depends(get_db)) -> UserOut:
    username = payload.username.strip()
    email = payload.email.strip().lower()
    if "@" not in email:
        raise HTTPException(status_code=400, detail="Please provide a valid email address.")

    if db.scalar(select(User).where(func.lower(User.username) == username.lower())):
        raise HTTPException(status_code=409, detail="Username is already taken.")
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise HTTPException(status_code=409, detail="An account with that email already exists.")

    user = User(
        username=username,
        email=email,
        display_name=(payload.display_name or username).strip(),
        password_hash=hash_password(payload.password),
        is_admin=False,  # Public registration can never create an admin
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    set_reader_session(response, user.id)
    return UserOut.model_validate(user)


@router.post("/auth/login", response_model=UserOut)
def login_user(payload: LoginRequest, response: Response, db: Session = Depends(get_db)) -> UserOut:
    ident = payload.username.strip()
    user = db.scalar(
        select(User).where(
            or_(func.lower(User.username) == ident.lower(), func.lower(User.email) == ident.lower())
        )
    )
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    set_reader_session(response, user.id)
    return UserOut.model_validate(user)


@router.post("/auth/logout")
def logout_user(response: Response) -> dict:
    clear_reader_session(response)
    return {"status": "logged_out"}


@router.get("/me", response_model=UserOut)
def get_me(request: Request, db: Session = Depends(get_db)) -> UserOut:
    auth = get_current_api_user(request, db)
    if not auth:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return UserOut.model_validate(auth[0])


@router.get("/me/tokens", response_model=list[TokenOut])
def list_my_tokens(request: Request, db: Session = Depends(get_db)) -> list[TokenOut]:
    auth = get_current_api_user(request, db)
    if not auth:
        raise HTTPException(status_code=401, detail="Authentication required.")
    user, _ = auth
    tokens = db.scalars(
        select(ApiToken)
        .where(ApiToken.user_id == user.id, ApiToken.scope == "reader")
        .order_by(ApiToken.created_at.desc())
    ).all()
    return [TokenOut.model_validate(t) for t in tokens]


@router.post("/me/tokens", response_model=TokenCreatedOut, status_code=status.HTTP_201_CREATED)
def create_my_token(
    payload: TokenCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenCreatedOut:
    auth = get_current_api_user(request, db)
    if not auth:
        raise HTTPException(status_code=401, detail="Authentication required.")
    user, _ = auth
    token_obj, raw = generate_api_token(db, user, name=payload.name, scope="reader")
    base = str(request.base_url).rstrip("/")
    return TokenCreatedOut(
        **TokenOut.model_validate(token_obj).model_dump(),
        token=raw,
        mcp_url=f"{base}/mcp",
    )


@router.delete("/me/tokens/{token_id}")
def revoke_my_token(token_id: int, request: Request, db: Session = Depends(get_db)) -> dict:
    auth = get_current_api_user(request, db)
    if not auth:
        raise HTTPException(status_code=401, detail="Authentication required.")
    user, _ = auth
    tok = db.scalar(
        select(ApiToken).where(ApiToken.id == token_id, ApiToken.user_id == user.id)
    )
    if not tok:
        raise HTTPException(status_code=404, detail="Token not found.")
    tok.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return {"status": "revoked", "id": token_id}


# --- Admin REST API (strictly hidden / admin-authenticated) ---

def _require_admin(request: Request, db: Session = Depends(get_db)) -> tuple[User, ApiToken | None]:
    auth = get_current_admin_api(request, db)
    if not auth:
        raise HTTPException(status_code=403, detail="Admin credentials required.")
    return auth


@router.get("/admin/stats", response_model=StatsOut, include_in_schema=False)
def admin_stats(
    admin_auth: tuple[User, ApiToken | None] = Depends(_require_admin),
    db: Session = Depends(get_db),
) -> StatsOut:
    return StatsOut(
        total_articles=db.scalar(select(func.count(Article.id))) or 0,
        published_articles=db.scalar(select(func.count(Article.id)).where(Article.is_published.is_(True))) or 0,
        draft_articles=db.scalar(select(func.count(Article.id)).where(Article.is_published.is_(False))) or 0,
        premium_articles=db.scalar(select(func.count(Article.id)).where(Article.is_premium.is_(True))) or 0,
        free_articles=db.scalar(select(func.count(Article.id)).where(Article.is_premium.is_(False))) or 0,
        mcp_created_articles=db.scalar(select(func.count(Article.id)).where(Article.created_via_mcp.is_(True))) or 0,
        total_categories=db.scalar(select(func.count(Category.id))) or 0,
        total_readers=db.scalar(select(func.count(User.id)).where(User.is_admin.is_(False))) or 0,
        active_user_tokens=db.scalar(
            select(func.count(ApiToken.id)).where(ApiToken.scope == "reader", ApiToken.revoked_at.is_(None))
        ) or 0,
        active_admin_tokens=db.scalar(
            select(func.count(ApiToken.id)).where(ApiToken.scope == "admin", ApiToken.revoked_at.is_(None))
        ) or 0,
    )


@router.get("/admin/articles", response_model=ArticleListResponse, include_in_schema=False)
def admin_list_articles(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    admin_auth: tuple[User, ApiToken | None] = Depends(_require_admin),
    db: Session = Depends(get_db),
) -> ArticleListResponse:
    total = db.scalar(select(func.count(Article.id))) or 0
    rows = db.scalars(
        select(Article)
        .options(joinedload(Article.category))
        .order_by(Article.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    counts = _category_counts(db, only_published=False)
    return ArticleListResponse(
        items=[_article_to_summary(a, True, counts.get(a.category_id, 0)) for a in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/admin/articles", response_model=ArticleDetailOut, status_code=201, include_in_schema=False)
def admin_create_article(
    payload: ArticleCreate,
    admin_auth: tuple[User, ApiToken | None] = Depends(_require_admin),
    db: Session = Depends(get_db),
) -> ArticleDetailOut:
    admin_user, tok = admin_auth
    cat = db.scalar(select(Category).where(Category.slug == payload.category_slug))
    if not cat:
        raise HTTPException(status_code=400, detail=f"Category '{payload.category_slug}' not found.")
    slug = ensure_unique_article_slug(db, payload.slug or payload.title)
    summary = (payload.summary or "").strip() or build_excerpt(payload.body_markdown)
    now = datetime.now(timezone.utc)
    article = Article(
        slug=slug,
        title=payload.title.strip(),
        summary=summary,
        body_markdown=payload.body_markdown,
        author=payload.author.strip() or "Cedarbrook Lantern Staff",
        category_id=cat.id,
        cover_image_url=payload.cover_image_url or None,
        cover_image_caption=payload.cover_image_caption or None,
        is_premium=payload.is_premium,
        is_published=payload.is_published,
        is_featured=payload.is_featured,
        created_via_mcp=False,
        reading_time_minutes=estimate_reading_time(payload.body_markdown),
        published_at=now if payload.is_published else None,
        author_user_id=admin_user.id,
    )
    db.add(article)
    db.flush()
    db.add(
        AgentAuditLog(
            token_id=tok.id if tok else None,
            user_id=admin_user.id,
            channel="rest_admin",
            action="create_article",
            target_type="article",
            target_id=article.slug,
            summary=f"Created article '{article.title}' (premium={article.is_premium})",
        )
    )
    db.commit()
    db.refresh(article)
    article = _find_article_by_ref(db, str(article.id), include_drafts=True)
    return _article_to_detail(article, True)


@router.patch("/admin/articles/{id_or_slug}", response_model=ArticleDetailOut, include_in_schema=False)
def admin_update_article(
    id_or_slug: str,
    payload: ArticleUpdate,
    admin_auth: tuple[User, ApiToken | None] = Depends(_require_admin),
    db: Session = Depends(get_db),
) -> ArticleDetailOut:
    admin_user, tok = admin_auth
    article = _find_article_by_ref(db, id_or_slug, include_drafts=True)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found.")
    data = payload.model_dump(exclude_unset=True)
    if "category_slug" in data and data["category_slug"]:
        cat = db.scalar(select(Category).where(Category.slug == data["category_slug"]))
        if not cat:
            raise HTTPException(status_code=400, detail=f"Category '{data['category_slug']}' not found.")
        article.category_id = cat.id
    if "title" in data and data["title"] is not None:
        article.title = data["title"].strip()
    if "slug" in data and data["slug"]:
        article.slug = ensure_unique_article_slug(db, data["slug"], exclude_id=article.id)
    if "summary" in data and data["summary"] is not None:
        article.summary = data["summary"].strip()
    if "body_markdown" in data and data["body_markdown"] is not None:
        article.body_markdown = data["body_markdown"]
        article.reading_time_minutes = estimate_reading_time(article.body_markdown)
    if "author" in data and data["author"] is not None:
        article.author = data["author"].strip()
    if "cover_image_url" in data:
        article.cover_image_url = data["cover_image_url"] or None
    if "cover_image_caption" in data:
        article.cover_image_caption = data["cover_image_caption"] or None
    if "is_premium" in data and data["is_premium"] is not None:
        article.is_premium = data["is_premium"]
    if "is_featured" in data and data["is_featured"] is not None:
        article.is_featured = data["is_featured"]
    if "is_published" in data and data["is_published"] is not None:
        was_pub = article.is_published
        article.is_published = data["is_published"]
        if article.is_published and not was_pub and not article.published_at:
            article.published_at = datetime.now(timezone.utc)

    db.add(
        AgentAuditLog(
            token_id=tok.id if tok else None,
            user_id=admin_user.id,
            channel="rest_admin",
            action="update_article",
            target_type="article",
            target_id=article.slug,
            summary=f"Updated article '{article.title}'",
        )
    )
    db.commit()
    article = _find_article_by_ref(db, str(article.id), include_drafts=True)
    return _article_to_detail(article, True)


@router.delete("/admin/articles/{id_or_slug}", include_in_schema=False)
def admin_delete_article(
    id_or_slug: str,
    admin_auth: tuple[User, ApiToken | None] = Depends(_require_admin),
    db: Session = Depends(get_db),
) -> dict:
    admin_user, tok = admin_auth
    article = _find_article_by_ref(db, id_or_slug, include_drafts=True)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found.")
    title, slug = article.title, article.slug
    db.delete(article)
    db.add(
        AgentAuditLog(
            token_id=tok.id if tok else None,
            user_id=admin_user.id,
            channel="rest_admin",
            action="delete_article",
            target_type="article",
            target_id=slug,
            summary=f"Deleted article '{title}'",
        )
    )
    db.commit()
    return {"status": "deleted", "slug": slug}


@router.post("/admin/categories", response_model=CategoryOut, status_code=201, include_in_schema=False)
def admin_create_category(
    payload: CategoryCreate,
    admin_auth: tuple[User, ApiToken | None] = Depends(_require_admin),
    db: Session = Depends(get_db),
) -> CategoryOut:
    if db.scalar(select(Category).where(func.lower(Category.name) == payload.name.strip().lower())):
        raise HTTPException(status_code=409, detail="Category name already exists.")
    slug = ensure_unique_category_slug(db, payload.slug or payload.name)
    cat = Category(
        name=payload.name.strip(),
        slug=slug,
        description=payload.description.strip(),
        accent_color=payload.accent_color.strip() or "#1E4D3B",
        sort_order=payload.sort_order,
    )
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return _category_to_out(cat, 0)


@router.post("/admin/uploads", include_in_schema=False)
async def admin_upload_image(
    file: UploadFile = File(...),
    admin_auth: tuple[User, ApiToken | None] = Depends(_require_admin),
) -> dict:
    ext = validate_upload_extension(file.filename or "")
    if not ext:
        raise HTTPException(
            status_code=400,
            detail="Unsupported image format. Use .jpg, .jpeg, .png, .webp, or .gif.",
        )
    content = await file.read()
    if len(content) > settings.MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="Image exceeds 10 MB limit.")
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}{ext}"
    dest = Path(settings.uploads_dir) / filename
    dest.write_bytes(content)
    return {"url": f"/media/uploads/{filename}", "filename": filename}
