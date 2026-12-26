import re
from datetime import datetime, timezone

import markdown
from sqlalchemy.orm import Session, joinedload

from app.models import Article, Category, User
from app.schemas import ArticleDetail, ArticleSummary, ArticleWrite, CategoryOut

SLUG_RE = re.compile(r"[^a-z0-9]+")


def slugify(value: str) -> str:
    slug = SLUG_RE.sub("-", value.lower()).strip("-")
    return slug or "article"


def unique_slug(db: Session, base: str, exclude_id: int | None = None) -> str:
    slug = slugify(base)
    candidate = slug
    n = 2
    while True:
        query = db.query(Article).filter(Article.slug == candidate)
        if exclude_id is not None:
            query = query.filter(Article.id != exclude_id)
        if query.one_or_none() is None:
            return candidate
        candidate = f"{slug}-{n}"
        n += 1


def render_markdown(text: str) -> str:
    return markdown.markdown(text, extensions=["extra", "sane_lists", "tables"])


def can_read_body(article: Article, user: User | None) -> bool:
    return (not article.is_premium) or user is not None


def to_summary(article: Article) -> ArticleSummary:
    return ArticleSummary(
        slug=article.slug,
        title=article.title,
        author=article.author,
        excerpt=article.excerpt,
        image_path=article.image_path,
        image_alt=article.image_alt,
        is_premium=article.is_premium,
        published_at=article.published_at,
        category_slug=article.category.slug,
        category_name=article.category.name,
    )


def to_detail(article: Article, user: User | None) -> ArticleDetail:
    readable = can_read_body(article, user)
    summary = to_summary(article)
    return ArticleDetail(
        **summary.model_dump(),
        body_markdown=article.body_markdown if readable else None,
        body_html=render_markdown(article.body_markdown) if readable else None,
        locked=not readable,
    )


def list_categories(db: Session) -> list[CategoryOut]:
    categories = db.query(Category).order_by(Category.name).all()
    result = []
    for category in categories:
        result.append(
            CategoryOut(
                slug=category.slug,
                name=category.name,
                desk_note=category.desk_note,
                article_count=len(category.articles),
            )
        )
    return result


def list_articles(
    db: Session,
    category_slug: str | None = None,
    query: str | None = None,
    limit: int = 50,
) -> list[Article]:
    q = db.query(Article).options(joinedload(Article.category)).order_by(Article.published_at.desc())
    if category_slug:
        q = q.join(Category).filter(Category.slug == category_slug)
    if query:
        like = f"%{query.strip()}%"
        q = q.filter(Article.title.ilike(like) | Article.excerpt.ilike(like) | Article.body_markdown.ilike(like))
    return q.limit(limit).all()


def get_article(db: Session, slug: str) -> Article | None:
    return (
        db.query(Article)
        .options(joinedload(Article.category))
        .filter(Article.slug == slug)
        .one_or_none()
    )


def get_category(db: Session, slug: str) -> Category | None:
    return db.query(Category).filter(Category.slug == slug).one_or_none()


def excerpt_from_body(body: str) -> str:
    plain = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", body)
    plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", plain)
    plain = re.sub(r"[#>*_`]", "", plain)
    plain = re.sub(r"\s+", " ", plain).strip()
    if len(plain) <= 220:
        return plain
    cut = plain[:220].rsplit(" ", 1)[0]
    return cut + "…"


def create_article(db: Session, payload: ArticleWrite) -> Article:
    category = get_category(db, payload.category_slug)
    if category is None:
        raise ValueError(f"Unknown category: {payload.category_slug}")
    article = Article(
        slug=unique_slug(db, payload.slug or payload.title),
        title=payload.title,
        author=payload.author,
        excerpt=payload.excerpt or excerpt_from_body(payload.body_markdown),
        body_markdown=payload.body_markdown,
        image_path=payload.image_path,
        image_alt=payload.image_alt,
        is_premium=payload.is_premium,
        category=category,
        published_at=datetime.now(timezone.utc),
    )
    db.add(article)
    db.commit()
    db.refresh(article)
    return get_article(db, article.slug)  # type: ignore[return-value]


def update_article(db: Session, article: Article, payload: ArticleWrite) -> Article:
    category = get_category(db, payload.category_slug)
    if category is None:
        raise ValueError(f"Unknown category: {payload.category_slug}")
    if payload.slug and payload.slug != article.slug:
        article.slug = unique_slug(db, payload.slug, exclude_id=article.id)
    article.title = payload.title
    article.author = payload.author
    article.excerpt = payload.excerpt or excerpt_from_body(payload.body_markdown)
    article.body_markdown = payload.body_markdown
    article.image_path = payload.image_path
    article.image_alt = payload.image_alt
    article.is_premium = payload.is_premium
    article.category = category
    article.updated_at = datetime.now(timezone.utc)
    db.commit()
    return get_article(db, article.slug)  # type: ignore[return-value]


def delete_article(db: Session, article: Article) -> None:
    db.delete(article)
    db.commit()
