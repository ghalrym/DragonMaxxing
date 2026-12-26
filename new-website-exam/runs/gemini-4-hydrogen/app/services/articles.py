from datetime import datetime, timezone
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models import Article, Category, User
from app.schemas import ArticleCreate, ArticleUpdate
from app.services.markdown_utils import estimate_reading_time, extract_summary, slugify

CATEGORY_PALETTE = [
    "#1E5631",
    "#8C3B2B",
    "#264653",
    "#9E5A1E",
    "#3D405B",
    "#2A6F97",
    "#5C4742",
    "#4A6B3E",
]


def _unique_article_slug(db: Session, base_slug: str, exclude_id: int | None = None) -> str:
    slug = base_slug
    counter = 2
    while True:
        stmt = select(Article.id).where(Article.slug == slug)
        if exclude_id is not None:
            stmt = stmt.where(Article.id != exclude_id)
        if db.scalar(stmt) is None:
            return slug
        slug = f"{base_slug}-{counter}"
        counter += 1


def get_or_create_category(
    db: Session,
    name_or_slug: str,
    description: str | None = None,
    accent_color: str | None = None,
) -> Category:
    cleaned = name_or_slug.strip()
    cat_slug = slugify(cleaned)
    category = db.scalar(
        select(Category).where(
            or_(
                func.lower(Category.name) == cleaned.lower(),
                Category.slug == cat_slug,
            )
        )
    )
    if category:
        return category

    count = db.scalar(select(func.count(Category.id))) or 0
    color = accent_color or CATEGORY_PALETTE[count % len(CATEGORY_PALETTE)]
    category = Category(
        name=cleaned,
        slug=cat_slug,
        description=description or f"Reporting and dispatches from Cedarbrook's {cleaned} desk.",
        accent_color=color,
    )
    db.add(category)
    db.flush()
    return category


def list_categories_with_counts(db: Session, published_only: bool = True) -> list[dict]:
    categories = db.scalars(select(Category).order_by(Category.name.asc())).all()
    stmt = select(Article.category_id, func.count(Article.id)).group_by(Article.category_id)
    if published_only:
        stmt = stmt.where(Article.is_published.is_(True))
    counts = dict(db.execute(stmt).all())
    return [
        {
            "id": cat.id,
            "name": cat.name,
            "slug": cat.slug,
            "description": cat.description,
            "accent_color": cat.accent_color,
            "article_count": counts.get(cat.id, 0),
        }
        for cat in categories
    ]


def list_articles(
    db: Session,
    *,
    category_slug: str | None = None,
    query: str | None = None,
    is_premium: bool | None = None,
    include_unpublished: bool = False,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[Article], int]:
    stmt = select(Article).options(joinedload(Article.category))
    count_stmt = select(func.count(Article.id))

    filters = []
    if not include_unpublished:
        filters.append(Article.is_published.is_(True))
    if is_premium is not None:
        filters.append(Article.is_premium.is_(is_premium))
    if category_slug:
        cat = db.scalar(
            select(Category).where(
                or_(Category.slug == category_slug, func.lower(Category.name) == category_slug.lower())
            )
        )
        if not cat:
            return [], 0
        filters.append(Article.category_id == cat.id)
    if query:
        pattern = f"%{query.strip()}%"
        filters.append(
            or_(
                Article.title.ilike(pattern),
                Article.summary.ilike(pattern),
                Article.content.ilike(pattern),
                Article.author_name.ilike(pattern),
            )
        )

    if filters:
        stmt = stmt.where(*filters)
        count_stmt = count_stmt.where(*filters)

    total = db.scalar(count_stmt) or 0
    items = (
        db.scalars(
            stmt.order_by(Article.published_at.desc(), Article.id.desc())
            .offset(offset)
            .limit(limit)
        )
        .unique()
        .all()
    )
    return list(items), total


def get_article_by_identifier(
    db: Session,
    identifier: str | int,
    *,
    include_unpublished: bool = False,
) -> Article | None:
    stmt = select(Article).options(joinedload(Article.category))
    if isinstance(identifier, int) or (isinstance(identifier, str) and identifier.isdigit()):
        stmt = stmt.where(or_(Article.id == int(identifier), Article.slug == str(identifier)))
    else:
        stmt = stmt.where(Article.slug == str(identifier))
    if not include_unpublished:
        stmt = stmt.where(Article.is_published.is_(True))
    return db.scalar(stmt)


def serialize_article(
    article: Article,
    user: User | None,
    *,
    include_content: bool = True,
    include_timestamps: bool = False,
) -> dict:
    """Serialize an Article while enforcing premium access gating."""
    is_locked = bool(article.is_premium and user is None)
    data = {
        "id": article.id,
        "title": article.title,
        "slug": article.slug,
        "summary": article.summary,
        "author_name": article.author_name,
        "category_name": article.category.name if article.category else "General",
        "category_slug": article.category.slug if article.category else "general",
        "image_url": article.image_url,
        "image_caption": article.image_caption,
        "is_premium": article.is_premium,
        "is_published": article.is_published,
        "is_featured": article.is_featured,
        "is_locked": is_locked,
        "reading_time_minutes": article.reading_time_minutes,
        "published_at": article.published_at,
        "content": None if (is_locked or not include_content) else article.content,
    }
    if include_timestamps:
        data["created_at"] = article.created_at
        data["updated_at"] = article.updated_at
    return data


def create_article_record(
    db: Session,
    payload: ArticleCreate,
    *,
    created_by: User | None = None,
    published_at: datetime | None = None,
) -> Article:
    category = get_or_create_category(db, payload.category)
    base_slug = slugify(payload.slug or payload.title)
    unique_slug = _unique_article_slug(db, base_slug)
    summary = (payload.summary or "").strip() or extract_summary(payload.content)
    reading_time = estimate_reading_time(payload.content)

    article = Article(
        title=payload.title.strip(),
        slug=unique_slug,
        summary=summary,
        content=payload.content.strip(),
        author_name=payload.author_name.strip() or "Cedarbrook Staff",
        category_id=category.id,
        image_url=payload.image_url.strip() if payload.image_url else None,
        image_caption=payload.image_caption.strip() if payload.image_caption else None,
        is_premium=payload.is_premium,
        is_published=payload.is_published,
        is_featured=payload.is_featured,
        reading_time_minutes=reading_time,
        created_by_id=created_by.id if created_by else None,
        published_at=published_at or datetime.now(timezone.utc),
    )
    db.add(article)
    db.commit()
    db.refresh(article)
    # Eager load category
    _ = article.category
    return article


def update_article_record(
    db: Session,
    article: Article,
    payload: ArticleUpdate,
) -> Article:
    if payload.title is not None:
        article.title = payload.title.strip()
    if payload.content is not None:
        article.content = payload.content.strip()
        article.reading_time_minutes = estimate_reading_time(article.content)
        if payload.summary is None and not article.summary:
            article.summary = extract_summary(article.content)
    if payload.summary is not None:
        cleaned_sum = payload.summary.strip()
        article.summary = cleaned_sum or extract_summary(article.content)
    if payload.author_name is not None:
        article.author_name = payload.author_name.strip() or "Cedarbrook Staff"
    if payload.category is not None:
        category = get_or_create_category(db, payload.category)
        article.category_id = category.id
    if payload.image_url is not None:
        article.image_url = payload.image_url.strip() or None
    if payload.image_caption is not None:
        article.image_caption = payload.image_caption.strip() or None
    if payload.is_premium is not None:
        article.is_premium = payload.is_premium
    if payload.is_published is not None:
        article.is_published = payload.is_published
    if payload.is_featured is not None:
        article.is_featured = payload.is_featured

    db.commit()
    db.refresh(article)
    _ = article.category
    return article


def delete_article_record(db: Session, article: Article) -> None:
    db.delete(article)
    db.commit()
