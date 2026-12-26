from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.categories import category_slug, get_channels
from app.models import Article
from app.schemas import ArticleCreate, ArticleUpdate
from app.utils import make_excerpt, reading_time, render_markdown, save_base64_image, slugify, unique_slug


def resolve_image(payload_image_url: str | None, payload_b64: str | None, filename: str | None) -> str | None:
    if payload_b64:
        return save_base64_image(payload_b64, filename)
    if payload_image_url:
        url = payload_image_url.strip()
        if url.startswith("media/"):
            return "/" + url
        return url
    return None


def create_article_record(db: Session, data: ArticleCreate, default_author: str = "Signal Staff") -> Article:
    cat = data.category.strip()
    slug = unique_slug(db, data.slug or data.title) if not data.slug else unique_slug(db, data.slug)
    image_path = resolve_image(data.image_url, data.image_base64, data.image_filename)
    now = datetime.now(timezone.utc)
    article = Article(
        slug=slug,
        title=data.title.strip(),
        subtitle=data.subtitle.strip() if data.subtitle else None,
        author=(data.author or default_author).strip(),
        category=cat,
        category_slug=category_slug(cat),
        tags=[t.strip().lstrip("#") for t in data.tags if t.strip()][:12],
        body_markdown=data.body_markdown,
        image_path=image_path,
        image_alt=data.image_alt or data.title.strip(),
        is_premium=data.is_premium,
        is_published=data.is_published,
        published_at=now,
        created_at=now,
        updated_at=now,
    )
    db.add(article)
    db.commit()
    db.refresh(article)
    return article


def update_article_record(db: Session, article: Article, data: ArticleUpdate) -> Article:
    fields = data.model_fields_set
    if "title" in fields and data.title:
        article.title = data.title.strip()
    if "body_markdown" in fields and data.body_markdown:
        article.body_markdown = data.body_markdown
    if "category" in fields and data.category:
        article.category = data.category.strip()
        article.category_slug = category_slug(article.category)
    if "author" in fields and data.author:
        article.author = data.author.strip()
    if "subtitle" in fields:
        article.subtitle = data.subtitle.strip() if data.subtitle else None
    if "is_premium" in fields and data.is_premium is not None:
        article.is_premium = data.is_premium
    if "is_published" in fields and data.is_published is not None:
        article.is_published = data.is_published
    if "tags" in fields and data.tags is not None:
        article.tags = [t.strip().lstrip("#") for t in data.tags if t.strip()][:12]
    if "image_alt" in fields:
        article.image_alt = data.image_alt
    if ("image_base64" in fields and data.image_base64) or ("image_url" in fields and data.image_url):
        new_img = resolve_image(data.image_url, data.image_base64, data.image_filename)
        if new_img:
            article.image_path = new_img
    article.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(article)
    return article


def serialize_article(article: Article, can_read_premium: bool, detail: bool = False) -> dict:
    locked = article.is_premium and not can_read_premium
    base = {
        "id": article.id,
        "slug": article.slug,
        "title": article.title,
        "subtitle": article.subtitle,
        "author": article.author,
        "category": article.category,
        "category_slug": article.category_slug,
        "excerpt": make_excerpt(article.body_markdown, 36 if locked else 48),
        "image_path": article.image_path,
        "image_alt": article.image_alt or article.title,
        "is_premium": article.is_premium,
        "is_published": article.is_published,
        "locked": locked,
        "tags": article.tags or [],
        "views": article.views or 0,
        "boosts": article.boosts or 0,
        "reading_time": reading_time(article.body_markdown),
        "published_at": article.published_at.isoformat() if article.published_at else None,
        "url": f"/article/{article.slug}",
    }
    if detail:
        base["updated_at"] = article.updated_at.isoformat() if article.updated_at else None
        if not locked:
            base["body_markdown"] = article.body_markdown
            base["body_html"] = render_markdown(article.body_markdown)
    return base


def find_article(db: Session, ref: str | int) -> Article | None:
    s = str(ref)
    if s.isdigit():
        found = db.get(Article, int(s))
        if found:
            return found
    return db.scalar(select(Article).where(Article.slug == s))


def build_article_filter(
    category: str | None = None,
    query: str | None = None,
    premium: bool | None = None,
    published_only: bool = True,
    since: datetime | None = None,
):
    stmt = select(Article)
    if published_only:
        stmt = stmt.where(Article.is_published.is_(True))
    if category:
        stmt = stmt.where((Article.category_slug == category_slug(category)) | (Article.category == category))
    if premium is not None:
        stmt = stmt.where(Article.is_premium.is_(premium))
    if query:
        like = f"%{query.strip()}%"
        stmt = stmt.where(
            Article.title.ilike(like)
            | Article.body_markdown.ilike(like)
            | Article.author.ilike(like)
            | Article.category.ilike(like)
        )
    if since is not None:
        stmt = stmt.where(Article.published_at >= since)
    return stmt


def category_summary_list(db: Session) -> list[dict]:
    return [
        {"name": c["label"], "slug": c["slug"], "count": c["count"], "freq": c["freq"], "blurb": c["blurb"]}
        for c in get_channels(db)
    ]
