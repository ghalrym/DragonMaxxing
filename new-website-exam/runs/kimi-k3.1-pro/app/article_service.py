from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .models import Article, Category
from .schemas import ArticleCreate, ArticleUpdate
from .services import unique_slug


def category_or_404(db: Session, slug: str) -> Category:
    category = db.query(Category).filter(Category.slug == slug).first()
    if not category:
        raise HTTPException(status_code=422, detail=f"Unknown category: {slug}")
    return category


def create_article(db: Session, data: ArticleCreate) -> Article:
    requested_slug = data.slug or unique_slug(db, data.title)
    if db.query(Article).filter(Article.slug == requested_slug).first():
        raise HTTPException(status_code=409, detail="That article slug is already in use")
    article = Article(
        **data.model_dump(exclude={"category_slug", "slug", "published_at"}),
        slug=requested_slug,
        category=category_or_404(db, data.category_slug),
        published_at=data.published_at or datetime.now(timezone.utc),
    )
    if article.featured:
        db.query(Article).filter(Article.featured.is_(True)).update({"featured": False})
    db.add(article)
    db.commit()
    db.refresh(article)
    return article


def update_article(db: Session, article: Article, data: ArticleUpdate) -> Article:
    values = data.model_dump(exclude_unset=True, exclude={"category_slug"})
    category_slug = values.pop("category_slug", None) if "category_slug" in values else None
    if data.category_slug is not None:
        category_slug = data.category_slug
    if "slug" in values and values["slug"] != article.slug:
        if db.query(Article).filter(Article.slug == values["slug"], Article.id != article.id).first():
            raise HTTPException(status_code=409, detail="That article slug is already in use")
    if data.title and not data.slug:
        values["slug"] = unique_slug(db, data.title, article.id)
    if category_slug:
        article.category = category_or_404(db, category_slug)
    if values.get("featured"):
        db.query(Article).filter(Article.featured.is_(True), Article.id != article.id).update({"featured": False})
    for key, value in values.items():
        setattr(article, key, value)
    article.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(article)
    return article
