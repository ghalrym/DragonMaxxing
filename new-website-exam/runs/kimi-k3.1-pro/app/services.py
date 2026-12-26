import re
import unicodedata

import bleach
import markdown
from sqlalchemy.orm import Session

from .models import Article, User

ALLOWED_TAGS = [
    "p", "br", "strong", "em", "b", "i", "h2", "h3", "h4", "ul", "ol", "li",
    "blockquote", "a", "table", "thead", "tbody", "tr", "th", "td", "code", "pre", "hr",
]
ALLOWED_ATTRIBUTES = {"a": ["href", "title"], "th": ["align"], "td": ["align"]}


def slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", value).strip("-")[:220]


def unique_slug(db: Session, title: str, article_id: int | None = None) -> str:
    base = slugify(title)
    candidate = base
    number = 2
    while True:
        query = db.query(Article).filter(Article.slug == candidate)
        if article_id is not None:
            query = query.filter(Article.id != article_id)
        if not query.first():
            return candidate
        candidate = f"{base}-{number}"
        number += 1


def render_markdown(value: str) -> str:
    rendered = markdown.markdown(value, extensions=["tables", "fenced_code", "sane_lists"])
    return bleach.clean(rendered, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRIBUTES, protocols=["http", "https", "mailto"], strip=True)


def plain_excerpt(value: str, length: int = 210) -> str:
    text = bleach.clean(markdown.markdown(value), tags=[], strip=True)
    text = " ".join(text.split())
    return text if len(text) <= length else f"{text[:length].rsplit(' ', 1)[0]}…"


def serialize_article(article: Article, user: User | None = None, include_content: bool = True) -> dict:
    locked = article.premium and user is None
    return {
        "id": article.id,
        "title": article.title,
        "slug": article.slug,
        "dek": article.dek,
        "content": None if locked or not include_content else article.content,
        "author": article.author,
        "image_path": article.image_path,
        "image_alt": article.image_alt,
        "premium": article.premium,
        "featured": article.featured,
        "status": article.status,
        "is_locked": locked,
        "reading_time": max(1, round(len(article.content.split()) / 220)),
        "published_at": article.published_at,
        "updated_at": article.updated_at,
        "category": article.category,
        "url": f"/article/{article.slug}",
    }
