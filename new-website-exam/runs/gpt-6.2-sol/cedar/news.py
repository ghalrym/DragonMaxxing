from datetime import datetime, timezone

from markdown_it import MarkdownIt
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from cedar.models import Article, Category
from cedar.schemas import ArticleChanges, ArticleInput


markdown = MarkdownIt("commonmark", {"html": False}).enable("table")


class NewsError(Exception):
    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.status_code = status_code


def categories(db):
    return db.scalars(select(Category).order_by(Category.position)).all()


def newsroom_list(db, *, category=None, query=None, premium=None, limit=24, offset=0):
    filters = [Article.published_at.is_not(None)]
    if category:
        filters.append(Article.category_slug == category)
    if query:
        filters.append(or_(
            Article.title.icontains(query, autoescape=True),
            Article.summary.icontains(query, autoescape=True),
            Article.byline.icontains(query, autoescape=True),
        ))
    if premium is not None:
        filters.append(Article.premium == premium)
    items = db.scalars(
        select(Article).where(*filters)
        .order_by(Article.published_at.desc(), Article.id.desc()).offset(offset).limit(limit)
    ).all()
    total = db.scalar(select(func.count()).select_from(Article).where(*filters))
    return items, total


def find_article(db, slug, *, include_drafts=False):
    statement = select(Article).where(Article.slug == slug)
    if not include_drafts:
        statement = statement.where(Article.published_at.is_not(None))
    article = db.scalar(statement)
    if article is None:
        raise NewsError("Story not found.", 404)
    return article


def require_full_story(article, account):
    if article.premium and account is None:
        raise NewsError("A free Cedar Post account is required to read this story.", 403)


def make_slug(title):
    import re
    import unicodedata

    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_title.lower()).strip("-")[:130].rstrip("-") or "story"


def save_article(db, fields: ArticleInput | ArticleChanges, article=None):
    values = fields.model_dump(exclude_unset=article is not None)
    category_slug = values.get("category_slug")
    if category_slug and db.get(Category, category_slug) is None:
        raise NewsError("Choose a section from the category list.", 422)
    published = values.pop("published", None)
    if article is None:
        base_slug = make_slug(values["title"])
        slug = base_slug
        number = 2
        while db.scalar(select(Article.id).where(Article.slug == slug)) is not None:
            slug = f"{base_slug}-{number}"
            number += 1
        article = Article(slug=slug)
        db.add(article)
    for field, value in values.items():
        setattr(article, field, value)
    if published is True and article.published_at is None:
        article.published_at = datetime.now(timezone.utc)
    elif published is False:
        article.published_at = None
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise NewsError("The story changed during this request. Please try again.", 409) from exc
    db.refresh(article)
    return article
