import math
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import get_db
from app.markdown_utils import (
    estimate_reading_time_minutes,
    extract_lead_paragraph_markdown,
    render_markdown_safe,
    strip_markdown_to_text,
)
from app.models import ApiToken, Article, Bookmark, Category, User
from app.schemas import (
    ArticleDetailOut,
    ArticleListItemOut,
    CategoryDetailOut,
    CategoryOut,
    CategorySummary,
    CreateTokenRequest,
    NewsroomStatsOut,
    PaginatedArticlesOut,
    ReactionResponseOut,
    RegisterRequest,
    RegisterResponseOut,
    TokenCreatedOut,
    TokenInfoOut,
    TokenLoginRequest,
    UserProfileOut,
)
from app.security import (
    get_optional_user,
    hash_password,
    issue_api_token,
    require_authenticated_user,
    verify_password,
)

router = APIRouter(prefix="/api", tags=["REST API"])


def _to_article_list_item(article: Article, current_user: Optional[User]) -> ArticleListItemOut:
    is_locked = bool(article.is_premium and current_user is None)
    return ArticleListItemOut(
        id=article.id,
        slug=article.slug,
        title=article.title,
        summary=article.summary,
        author=article.author,
        category=CategorySummary(
            id=article.category.id,
            name=article.category.name,
            slug=article.category.slug,
            accent_color=article.category.accent_color,
        ),
        image_url=article.image_url,
        image_alt=article.image_alt,
        location_tag=article.location_tag,
        is_premium=article.is_premium,
        is_featured=article.is_featured,
        is_locked=is_locked,
        reading_time_minutes=estimate_reading_time_minutes(article.content),
        views_count=article.views_count,
        sparks_count=article.sparks_count,
        created_via=article.created_via,
        published_at=article.published_at,
    )


def _to_article_detail(article: Article, current_user: Optional[User]) -> ArticleDetailOut:
    base = _to_article_list_item(article, current_user)
    if base.is_locked:
        lead_preview = strip_markdown_to_text(extract_lead_paragraph_markdown(article.content))
        return ArticleDetailOut(
            **base.model_dump(),
            content=None,
            content_html=None,
            preview=lead_preview or article.summary,
            access_note=(
                "Subscriber Exclusive: Create a free Cedarbrook Lantern account and authenticate "
                "with a Bearer token (or sign in) to read the full article and unlock MCP agent access."
            ),
        )
    return ArticleDetailOut(
        **base.model_dump(),
        content=article.content,
        content_html=render_markdown_safe(article.content),
        preview=article.summary,
        access_note=None,
    )


def _to_user_profile(db: Session, user: User) -> UserProfileOut:
    bm_count = db.scalar(select(func.count(Bookmark.id)).where(Bookmark.user_id == user.id)) or 0
    tok_count = (
        db.scalar(
            select(func.count(ApiToken.id)).where(
                ApiToken.user_id == user.id, ApiToken.is_active.is_(True)
            )
        )
        or 0
    )
    return UserProfileOut(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        email=user.email,
        pass_number=user.pass_number,
        is_admin=user.is_admin,
        created_at=user.created_at,
        bookmarks_count=int(bm_count),
        active_tokens_count=int(tok_count),
    )


@router.get("/health", summary="Health & Wire Status")
def api_health(db: Session = Depends(get_db)) -> dict[str, object]:
    total_articles = db.scalar(select(func.count(Article.id)).where(Article.is_published.is_(True))) or 0
    return {
        "status": "ok",
        "publication": settings.app_name,
        "company": settings.company_name,
        "published_articles": int(total_articles),
        "mcp_http_endpoint": f"{settings.site_base_url}/mcp",
        "mcp_sse_endpoint": f"{settings.site_base_url}/mcp/sse",
    }


@router.get("/stats", response_model=NewsroomStatsOut, summary="Newsroom & Archive Statistics")
def api_stats(db: Session = Depends(get_db)) -> NewsroomStatsOut:
    total_pub = db.scalar(select(func.count(Article.id)).where(Article.is_published.is_(True))) or 0
    prem_pub = (
        db.scalar(
            select(func.count(Article.id)).where(
                Article.is_published.is_(True), Article.is_premium.is_(True)
            )
        )
        or 0
    )
    cats_cnt = db.scalar(select(func.count(Category.id))) or 0
    readers_cnt = db.scalar(select(func.count(User.id)).where(User.is_admin.is_(False))) or 0
    return NewsroomStatsOut(
        publication=settings.app_name,
        company=settings.company_name,
        tagline=settings.tagline,
        total_articles=int(total_pub),
        free_articles=int(total_pub - prem_pub),
        premium_articles=int(prem_pub),
        categories_count=int(cats_cnt),
        registered_readers=int(readers_cnt),
        mcp_endpoints={
            "streamable_http": f"{settings.site_base_url}/mcp",
            "user_streamable_http": f"{settings.site_base_url}/mcp/user",
            "legacy_sse": f"{settings.site_base_url}/mcp/sse",
        },
    )


@router.get("/articles", response_model=PaginatedArticlesOut, summary="List & Filter Published Articles")
def api_list_articles(
    category: Optional[str] = Query(default=None, description="Filter by category slug or name"),
    q: Optional[str] = Query(default=None, description="Search keyword across title, summary, content, author"),
    premium: Optional[bool] = Query(default=None, description="Filter by premium (Subscriber Exclusive) status"),
    featured: Optional[bool] = Query(default=None, description="Filter by featured status"),
    author: Optional[str] = Query(default=None, description="Filter by author name"),
    sort: str = Query(default="newest", pattern="^(newest|oldest|popular)$"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> PaginatedArticlesOut:
    stmt = (
        select(Article)
        .options(joinedload(Article.category))
        .where(Article.is_published.is_(True))
    )

    if category:
        cat_norm = category.strip().lower()
        stmt = stmt.join(Article.category).where(
            or_(func.lower(Category.slug) == cat_norm, func.lower(Category.name) == cat_norm)
        )

    if q and q.strip():
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Article.title.ilike(pat),
                Article.summary.ilike(pat),
                Article.content.ilike(pat),
                Article.author.ilike(pat),
                Article.location_tag.ilike(pat),
            )
        )

    if premium is not None:
        stmt = stmt.where(Article.is_premium.is_(premium))
    if featured is not None:
        stmt = stmt.where(Article.is_featured.is_(featured))
    if author and author.strip():
        stmt = stmt.where(Article.author.ilike(f"%{author.strip()}%"))

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = int(db.scalar(count_stmt) or 0)

    if sort == "oldest":
        stmt = stmt.order_by(Article.published_at.asc(), Article.id.asc())
    elif sort == "popular":
        stmt = stmt.order_by(Article.sparks_count.desc(), Article.views_count.desc())
    else:
        stmt = stmt.order_by(Article.published_at.desc(), Article.id.desc())

    offset = (page - 1) * limit
    rows = db.scalars(stmt.offset(offset).limit(limit)).all()
    pages = max(1, math.ceil(total / limit)) if total else 1

    return PaginatedArticlesOut(
        items=[_to_article_list_item(a, current_user) for a in rows],
        total=total,
        page=page,
        limit=limit,
        pages=pages,
    )


@router.get("/articles/{slug_or_id}", response_model=ArticleDetailOut, summary="Get Article by Slug or ID")
def api_get_article(
    slug_or_id: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> ArticleDetailOut:
    stmt = (
        select(Article)
        .options(joinedload(Article.category))
        .where(Article.is_published.is_(True))
    )
    article: Optional[Article] = None
    if slug_or_id.isdigit():
        article = db.scalar(stmt.where(Article.id == int(slug_or_id)))
    if article is None:
        article = db.scalar(stmt.where(Article.slug == slug_or_id))
    if article is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found.")

    article.views_count += 1
    db.commit()
    return _to_article_detail(article, current_user)


@router.post(
    "/articles/{slug_or_id}/react",
    response_model=ReactionResponseOut,
    summary="Send a Lantern Spark Reaction to an Article",
)
def api_react_article(
    slug_or_id: str,
    db: Session = Depends(get_db),
) -> ReactionResponseOut:
    stmt = select(Article).where(Article.is_published.is_(True))
    article = (
        db.scalar(stmt.where(Article.id == int(slug_or_id)))
        if slug_or_id.isdigit()
        else db.scalar(stmt.where(Article.slug == slug_or_id))
    )
    if article is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found.")
    article.sparks_count += 1
    db.commit()
    return ReactionResponseOut(
        slug=article.slug,
        sparks_count=article.sparks_count,
        message="Lantern spark recorded.",
    )


@router.get("/categories", response_model=list[CategoryOut], summary="List All Content Categories")
def api_list_categories(db: Session = Depends(get_db)) -> list[CategoryOut]:
    categories = db.scalars(
        select(Category)
        .options(joinedload(Category.articles))
        .order_by(Category.display_order.asc(), Category.name.asc())
    ).unique().all()

    results: list[CategoryOut] = []
    for cat in categories:
        pub = [a for a in cat.articles if a.is_published]
        results.append(
            CategoryOut(
                id=cat.id,
                name=cat.name,
                slug=cat.slug,
                tagline=cat.tagline,
                description=cat.description,
                accent_color=cat.accent_color,
                article_count=len(pub),
                premium_article_count=sum(1 for a in pub if a.is_premium),
            )
        )
    return results


@router.get("/categories/{slug}", response_model=CategoryDetailOut, summary="Get Category & Its Articles")
def api_get_category(
    slug: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> CategoryDetailOut:
    cat = db.scalar(select(Category).where(Category.slug == slug))
    if cat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")

    pub_articles = db.scalars(
        select(Article)
        .options(joinedload(Article.category))
        .where(Article.category_id == cat.id, Article.is_published.is_(True))
        .order_by(Article.published_at.desc())
    ).all()

    return CategoryDetailOut(
        id=cat.id,
        name=cat.name,
        slug=cat.slug,
        tagline=cat.tagline,
        description=cat.description,
        accent_color=cat.accent_color,
        article_count=len(pub_articles),
        premium_article_count=sum(1 for a in pub_articles if a.is_premium),
        articles=[_to_article_list_item(a, current_user) for a in pub_articles],
    )


@router.get("/search", response_model=PaginatedArticlesOut, summary="Search Articles")
def api_search(
    q: str = Query(..., min_length=1, description="Search query"),
    category: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> PaginatedArticlesOut:
    return api_list_articles(
        category=category,
        q=q,
        premium=None,
        featured=None,
        author=None,
        sort="newest",
        page=page,
        limit=limit,
        db=db,
        current_user=current_user,
    )


# ---- Free Reader Account Registration & MCP / API Token Endpoints ----


@router.post(
    "/auth/register",
    response_model=RegisterResponseOut,
    status_code=status.HTTP_201_CREATED,
    summary="Register a Free Reader Account & Receive an MCP Agent Key",
)
def api_register_user(payload: RegisterRequest, db: Session = Depends(get_db)) -> RegisterResponseOut:
    clean_username = payload.username.strip()
    if db.scalar(select(User).where(func.lower(User.username) == clean_username.lower())) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Username '{clean_username}' is already taken.",
        )

    clean_email = payload.email.strip() if payload.email and payload.email.strip() else None
    if clean_email and db.scalar(select(User).where(func.lower(User.email) == clean_email.lower())) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Email '{clean_email}' is already registered.",
        )

    # Public registration NEVER sets is_admin=True
    user = User(
        username=clean_username,
        email=clean_email,
        display_name=(payload.display_name.strip() if payload.display_name else clean_username),
        password_hash=hash_password(payload.password),
        is_admin=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    _, raw_token = issue_api_token(db, user, name="Citizen Press Pass MCP Key")
    return RegisterResponseOut(
        user=_to_user_profile(db, user),
        mcp_token=raw_token,
        mcp_endpoint=f"{settings.site_base_url}/mcp",
        message="Free Cedarbrook Lantern reader account created. Premium articles and MCP access are unlocked.",
    )


@router.post(
    "/auth/token",
    response_model=TokenCreatedOut,
    summary="Authenticate Username & Password to Mint a Bearer API / MCP Key",
)
def api_issue_token(payload: TokenLoginRequest, db: Session = Depends(get_db)) -> TokenCreatedOut:
    user = db.scalar(select(User).where(User.username == payload.username.strip()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )
    token_obj, raw_token = issue_api_token(db, user, name=payload.token_name)
    return TokenCreatedOut(
        id=token_obj.id,
        name=token_obj.name,
        token_prefix=token_obj.token_prefix,
        token=raw_token,
        mcp_endpoint=f"{settings.site_base_url}/mcp",
        created_at=token_obj.created_at,
    )


@router.get("/me", response_model=UserProfileOut, summary="Current Authenticated User Profile")
def api_me(
    current_user: User = Depends(require_authenticated_user),
    db: Session = Depends(get_db),
) -> UserProfileOut:
    return _to_user_profile(db, current_user)


@router.get("/me/tokens", response_model=list[TokenInfoOut], summary="List Active API & MCP Tokens")
def api_list_my_tokens(
    current_user: User = Depends(require_authenticated_user),
    db: Session = Depends(get_db),
) -> list[TokenInfoOut]:
    tokens = db.scalars(
        select(ApiToken).where(ApiToken.user_id == current_user.id).order_by(ApiToken.created_at.desc())
    ).all()
    return [
        TokenInfoOut(
            id=t.id,
            name=t.name,
            token_prefix=t.token_prefix,
            is_active=t.is_active,
            last_used_at=t.last_used_at,
            created_at=t.created_at,
        )
        for t in tokens
    ]


@router.post(
    "/me/tokens",
    response_model=TokenCreatedOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a Named MCP / REST API Token",
)
def api_create_my_token(
    payload: CreateTokenRequest,
    current_user: User = Depends(require_authenticated_user),
    db: Session = Depends(get_db),
) -> TokenCreatedOut:
    tok, raw = issue_api_token(db, current_user, name=payload.name)
    return TokenCreatedOut(
        id=tok.id,
        name=tok.name,
        token_prefix=tok.token_prefix,
        token=raw,
        mcp_endpoint=f"{settings.site_base_url}/mcp",
        created_at=tok.created_at,
    )


@router.delete("/me/tokens/{token_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Revoke an API / MCP Token")
def api_revoke_my_token(
    token_id: int,
    current_user: User = Depends(require_authenticated_user),
    db: Session = Depends(get_db),
) -> None:
    tok = db.scalar(
        select(ApiToken).where(ApiToken.id == token_id, ApiToken.user_id == current_user.id)
    )
    if tok is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Token not found.")
    db.delete(tok)
    db.commit()


@router.get("/me/bookmarks", response_model=list[ArticleListItemOut], summary="List Saved Articles")
def api_my_bookmarks(
    current_user: User = Depends(require_authenticated_user),
    db: Session = Depends(get_db),
) -> list[ArticleListItemOut]:
    bms = db.scalars(
        select(Bookmark)
        .options(joinedload(Bookmark.article).joinedload(Article.category))
        .where(Bookmark.user_id == current_user.id)
        .order_by(Bookmark.created_at.desc())
    ).all()
    return [
        _to_article_list_item(bm.article, current_user)
        for bm in bms
        if bm.article and bm.article.is_published
    ]
