from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import (
    ensure_unique_article_slug,
    ensure_unique_category_slug,
    find_article_by_slug_or_id,
    get_optional_user,
    require_admin,
    require_user,
    resolve_category,
    save_uploaded_image,
    serialize_article_detail,
    serialize_article_summary,
)
from app.markdown_utils import estimate_reading_time, extract_summary
from app.models import ApiToken, Article, Category, User
from app.schemas import (
    ApiTokenCreate,
    ApiTokenCreatedOut,
    ApiTokenOut,
    ArticleCreate,
    ArticleDetailOut,
    ArticleSummaryOut,
    ArticleUpdate,
    AuthResponseOut,
    CategoryCreate,
    CategoryOut,
    LoginIn,
    NewsroomStatsOut,
    PremiumToggleIn,
    RegisterIn,
    UserOut,
)
from app.security import create_access_token, generate_api_token, hash_password, verify_password

router = APIRouter(prefix="/api/v1", tags=["REST API"])


def _base_url(request: Request) -> str:
    return str(request.base_url).rstrip("/")


@router.get("/health", summary="Health Check")
def health_check(db: Session = Depends(get_db)):
    db.execute(select(1))
    return {"status": "ok", "service": "The Cedarbrook Lantern"}


# --- Authentication & Personal API/MCP Tokens ---


@router.post(
    "/auth/register",
    response_model=AuthResponseOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a free reader account and receive an MCP API key",
)
def api_register(payload: RegisterIn, request: Request, db: Session = Depends(get_db)):
    clean_username = payload.username.strip()
    if db.scalar(select(User.id).where(func.lower(User.username) == clean_username.lower())):
        raise HTTPException(status_code=409, detail="Username is already taken.")

    clean_email = payload.email.strip().lower() if payload.email and payload.email.strip() else None
    if clean_email and db.scalar(select(User.id).where(func.lower(User.email) == clean_email)):
        raise HTTPException(status_code=409, detail="Email is already registered.")

    user = User(
        username=clean_username,
        email=clean_email,
        display_name=(payload.display_name or clean_username).strip(),
        password_hash=hash_password(payload.password),
        is_admin=False,
        preferred_categories=[],
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    _, raw_mcp_key = generate_api_token(user, "Default MCP Agent Key", db)
    access_token = create_access_token(user)
    return AuthResponseOut(
        user=UserOut.model_validate(user),
        access_token=access_token,
        mcp_api_key=raw_mcp_key,
        mcp_endpoint=f"{_base_url(request)}/mcp",
    )


@router.post("/auth/login", response_model=AuthResponseOut, summary="Authenticate and obtain JWT")
def api_login(payload: LoginIn, request: Request, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == payload.username.strip()))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    access_token = create_access_token(user)
    return AuthResponseOut(
        user=UserOut.model_validate(user),
        access_token=access_token,
        mcp_api_key=None,
        mcp_endpoint=f"{_base_url(request)}/mcp",
    )


@router.get("/auth/me", response_model=UserOut, summary="Current authenticated user")
def api_me(user: User = Depends(require_user)):
    return UserOut.model_validate(user)


@router.get("/auth/tokens", response_model=list[ApiTokenOut], summary="List API / MCP tokens")
def api_list_tokens(user: User = Depends(require_user), db: Session = Depends(get_db)):
    tokens = db.scalars(
        select(ApiToken)
        .where(ApiToken.user_id == user.id, ApiToken.is_active.is_(True))
        .order_by(desc(ApiToken.created_at))
    ).all()
    return [ApiTokenOut.model_validate(t) for t in tokens]


@router.post(
    "/auth/tokens",
    response_model=ApiTokenCreatedOut,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a new personal API / MCP token",
)
def api_create_token(
    payload: ApiTokenCreate,
    request: Request,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    token_obj, raw_token = generate_api_token(user, payload.name, db)
    return ApiTokenCreatedOut(
        id=token_obj.id,
        name=token_obj.name,
        token_prefix=token_obj.token_prefix,
        is_active=token_obj.is_active,
        last_used_at=token_obj.last_used_at,
        created_at=token_obj.created_at,
        token=raw_token,
        mcp_endpoint=f"{_base_url(request)}/mcp",
    )


@router.delete(
    "/auth/tokens/{token_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke an API / MCP token",
)
def api_revoke_token(
    token_id: int,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    token_obj = db.scalar(
        select(ApiToken).where(ApiToken.id == token_id, ApiToken.user_id == user.id)
    )
    if not token_obj:
        raise HTTPException(status_code=404, detail="Token not found.")
    token_obj.is_active = False
    db.commit()


# --- Public & Authenticated News Endpoints ---


@router.get("/categories", response_model=list[CategoryOut], summary="List all content categories")
def api_list_categories(db: Session = Depends(get_db)):
    rows = db.execute(
        select(Category, func.count(Article.id).label("cnt"))
        .outerjoin(Article, Article.category_id == Category.id)
        .group_by(Category.id)
        .order_by(Category.display_order, Category.name)
    ).all()
    return [
        CategoryOut(
            id=cat.id,
            name=cat.name,
            slug=cat.slug,
            description=cat.description,
            accent_color=cat.accent_color,
            article_count=cnt,
        )
        for cat, cnt in rows
    ]


@router.get("/categories/{slug}", summary="Get a category and its articles")
def api_get_category(
    slug: str,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    category = db.scalar(select(Category).where(Category.slug == slug))
    if not category:
        raise HTTPException(status_code=404, detail="Category not found.")

    articles = db.scalars(
        select(Article)
        .options(joinedload(Article.category))
        .where(Article.category_id == category.id)
        .order_by(desc(Article.published_at))
    ).all()

    return {
        "category": CategoryOut(
            id=category.id,
            name=category.name,
            slug=category.slug,
            description=category.description,
            accent_color=category.accent_color,
            article_count=len(articles),
        ),
        "articles": [serialize_article_summary(a, user) for a in articles],
    }


@router.get("/articles", response_model=list[ArticleSummaryOut], summary="Query news articles")
def api_list_articles(
    category: str | None = Query(default=None, description="Filter by category slug or name"),
    is_premium: bool | None = Query(default=None, description="Filter by premium status"),
    author: str | None = Query(default=None, description="Filter by author name"),
    q: str | None = Query(default=None, description="Search keyword across headline & body"),
    sort: str = Query(default="newest", pattern="^(newest|oldest|popular)$"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    stmt = select(Article).options(joinedload(Article.category))
    if category:
        cat = resolve_category(db, category_slug=category, category_name=category)
        if not cat:
            return []
        stmt = stmt.where(Article.category_id == cat.id)
    if is_premium is not None:
        stmt = stmt.where(Article.is_premium.is_(is_premium))
    if author:
        stmt = stmt.where(Article.author_name.ilike(f"%{author.strip()}%"))
    if q and q.strip():
        term = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Article.title.ilike(term),
                Article.summary.ilike(term),
                Article.content.ilike(term),
                Article.author_name.ilike(term),
            )
        )

    if sort == "oldest":
        stmt = stmt.order_by(Article.published_at.asc())
    elif sort == "popular":
        stmt = stmt.order_by(desc(Article.views_count), desc(Article.published_at))
    else:
        stmt = stmt.order_by(desc(Article.published_at))

    articles = db.scalars(stmt.offset(offset).limit(limit)).all()
    return [serialize_article_summary(a, user) for a in articles]


@router.get(
    "/articles/{slug_or_id}",
    response_model=ArticleDetailOut,
    summary="Read a single article (full content for premium requires authentication)",
)
def api_get_article(
    slug_or_id: str,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    article = find_article_by_slug_or_id(db, slug_or_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found.")
    _ = article.category
    return serialize_article_detail(article, user)


@router.get("/search", response_model=list[ArticleSummaryOut], summary="Search Cedarbrook Lantern")
def api_search(
    q: str = Query(..., min_length=1, description="Search query"),
    limit: int = Query(default=20, ge=1, le=100),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    term = f"%{q.strip()}%"
    articles = db.scalars(
        select(Article)
        .options(joinedload(Article.category))
        .where(
            or_(
                Article.title.ilike(term),
                Article.summary.ilike(term),
                Article.content.ilike(term),
                Article.author_name.ilike(term),
            )
        )
        .order_by(desc(Article.published_at))
        .limit(limit)
    ).all()
    return [serialize_article_summary(a, user) for a in articles]


# --- Admin REST Endpoints (Protected, hidden from public UI) ---


@router.get(
    "/admin/stats",
    response_model=NewsroomStatsOut,
    tags=["Admin API"],
    include_in_schema=False,
)
def api_admin_stats(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    total_articles = db.scalar(select(func.count(Article.id))) or 0
    premium_articles = (
        db.scalar(select(func.count(Article.id)).where(Article.is_premium.is_(True))) or 0
    )
    total_categories = db.scalar(select(func.count(Category.id))) or 0
    total_readers = db.scalar(select(func.count(User.id)).where(User.is_admin.is_(False))) or 0
    active_tokens = (
        db.scalar(select(func.count(ApiToken.id)).where(ApiToken.is_active.is_(True))) or 0
    )
    total_views = db.scalar(select(func.coalesce(func.sum(Article.views_count), 0))) or 0
    return NewsroomStatsOut(
        total_articles=total_articles,
        premium_articles=premium_articles,
        free_articles=total_articles - premium_articles,
        total_categories=total_categories,
        total_readers=total_readers,
        active_mcp_tokens=active_tokens,
        total_views=int(total_views),
    )


@router.post(
    "/admin/articles",
    response_model=ArticleDetailOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Admin API"],
    include_in_schema=False,
)
def api_admin_create_article(
    payload: ArticleCreate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    category = resolve_category(
        db,
        category_id=payload.category_id,
        category_slug=payload.category_slug,
        category_name=payload.category_name,
        auto_create=bool(payload.category_name),
    )
    if not category:
        raise HTTPException(
            status_code=400,
            detail="Valid category_id, category_slug, or category_name is required.",
        )

    slug = ensure_unique_article_slug(db, payload.slug or payload.title)
    summary = (payload.summary or "").strip() or extract_summary(payload.content)
    article = Article(
        title=payload.title.strip(),
        slug=slug,
        summary=summary,
        content=payload.content.strip(),
        author_name=(payload.author_name or "Cedarbrook Lantern Staff").strip(),
        image_url=payload.image_url,
        image_caption=payload.image_caption,
        is_premium=payload.is_premium,
        is_featured=payload.is_featured,
        reading_time_minutes=estimate_reading_time(payload.content),
        category_id=category.id,
        created_by_id=admin.id,
    )
    db.add(article)
    db.commit()
    db.refresh(article)
    _ = article.category
    return serialize_article_detail(article, admin)


@router.put(
    "/admin/articles/{slug_or_id}",
    response_model=ArticleDetailOut,
    tags=["Admin API"],
    include_in_schema=False,
)
@router.patch(
    "/admin/articles/{slug_or_id}",
    response_model=ArticleDetailOut,
    tags=["Admin API"],
    include_in_schema=False,
)
def api_admin_update_article(
    slug_or_id: str,
    payload: ArticleUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    article = find_article_by_slug_or_id(db, slug_or_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found.")

    if payload.title is not None:
        article.title = payload.title.strip()
    if payload.content is not None:
        article.content = payload.content.strip()
        article.reading_time_minutes = estimate_reading_time(article.content)
    if payload.summary is not None:
        article.summary = payload.summary.strip() or extract_summary(article.content)
    if payload.author_name is not None:
        article.author_name = payload.author_name.strip()
    if payload.image_url is not None:
        article.image_url = payload.image_url or None
    if payload.image_caption is not None:
        article.image_caption = payload.image_caption or None
    if payload.is_premium is not None:
        article.is_premium = payload.is_premium
    if payload.is_featured is not None:
        article.is_featured = payload.is_featured
    if payload.category_id is not None or payload.category_slug is not None:
        cat = resolve_category(
            db, category_id=payload.category_id, category_slug=payload.category_slug
        )
        if not cat:
            raise HTTPException(status_code=400, detail="Category not found.")
        article.category_id = cat.id

    db.commit()
    db.refresh(article)
    _ = article.category
    return serialize_article_detail(article, admin)


@router.patch(
    "/admin/articles/{slug_or_id}/premium",
    response_model=ArticleDetailOut,
    tags=["Admin API"],
    include_in_schema=False,
)
def api_admin_toggle_premium(
    slug_or_id: str,
    payload: PremiumToggleIn | None = None,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    article = find_article_by_slug_or_id(db, slug_or_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found.")
    if payload is not None and payload.is_premium is not None:
        article.is_premium = payload.is_premium
    else:
        article.is_premium = not article.is_premium
    db.commit()
    db.refresh(article)
    _ = article.category
    return serialize_article_detail(article, admin)


@router.delete(
    "/admin/articles/{slug_or_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Admin API"],
    include_in_schema=False,
)
def api_admin_delete_article(
    slug_or_id: str,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    article = find_article_by_slug_or_id(db, slug_or_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found.")
    db.delete(article)
    db.commit()


@router.post("/admin/media", tags=["Admin API"], include_in_schema=False)
async def api_admin_upload_media(
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
):
    url = await save_uploaded_image(file)
    return {"image_url": url}


@router.post(
    "/admin/categories",
    response_model=CategoryOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Admin API"],
    include_in_schema=False,
)
def api_admin_create_category(
    payload: CategoryCreate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if db.scalar(select(Category.id).where(func.lower(Category.name) == payload.name.strip().lower())):
        raise HTTPException(status_code=409, detail="Category with this name already exists.")
    cat = Category(
        name=payload.name.strip(),
        slug=ensure_unique_category_slug(db, payload.slug or payload.name),
        description=payload.description.strip(),
        accent_color=payload.accent_color.strip() or "#1B3B2B",
        display_order=payload.display_order,
    )
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return CategoryOut(
        id=cat.id,
        name=cat.name,
        slug=cat.slug,
        description=cat.description,
        accent_color=cat.accent_color,
        article_count=0,
    )


@router.delete(
    "/admin/categories/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Admin API"],
    include_in_schema=False,
)
def api_admin_delete_category(
    category_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    cat = db.get(Category, category_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found.")
    count = db.scalar(select(func.count(Article.id)).where(Article.category_id == cat.id)) or 0
    if count > 0:
        raise HTTPException(
            status_code=409,
            detail="Cannot delete a category that still has published articles.",
        )
    db.delete(cat)
    db.commit()
