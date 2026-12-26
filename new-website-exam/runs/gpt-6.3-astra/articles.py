"""Article validation, persistence, and queries shared by the three interfaces."""

import re
from datetime import UTC, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, TypeAdapter, field_validator
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, defer

from database import Article

ArticleId = Annotated[int, Field(ge=1, le=2147483647)]


class ArticleInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=300)
    author: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=80)
    body: str = Field(min_length=1, max_length=200_000, description="Markdown")
    summary: str = Field(
        "", max_length=600, description="Public teaser, even for premium stories"
    )
    premium: bool = False
    image_url: str = Field("", max_length=2048)
    image_alt: str = Field("", max_length=500)

    @field_validator("*")
    @classmethod
    def no_null_bytes(cls, value):
        if isinstance(value, str) and "\0" in value:
            raise ValueError("Remove null characters")
        return value

    @field_validator("image_url")
    @classmethod
    def check_image(cls, value: str) -> str:
        if not value or re.fullmatch(
            r"/(?:images|media)/[a-zA-Z0-9_-]+\.(?:png|jpe?g|webp|gif|avif)",
            value,
            re.IGNORECASE,
        ):
            return value
        if not value.startswith("https://"):
            raise ValueError("Use an HTTPS image URL or a local photograph")
        return str(TypeAdapter(HttpUrl).validate_python(value))


class ArticleSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    author: str
    category: str
    summary: str
    premium: bool
    image_url: str
    image_alt: str
    published_at: datetime
    updated_at: datetime

    @field_validator("published_at", "updated_at")
    @classmethod
    def with_timezone(cls, value: datetime) -> datetime:
        # SQLite drops the UTC marker. Clients can pass this timestamp back as since.
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value


class ArticleDetail(ArticleSummary):
    body: str


class ArticlePage(BaseModel):
    items: list[ArticleSummary]
    total: int
    limit: int
    offset: int


class Category(BaseModel):
    name: str
    count: int


def save_article(
    db: Session, data: ArticleInput, article: Article | None = None
) -> Article:
    if article is None:
        article = Article()
        db.add(article)
    for field, value in data.model_dump().items():
        setattr(article, field, value)
    db.commit()
    db.refresh(article)
    return article


def delete_article(db: Session, article: Article) -> None:
    db.delete(article)
    db.commit()


def categories(db: Session) -> list[Category]:
    counts = (
        select(Article.category, func.count())
        .group_by(Article.category)
        .order_by(Article.category)
    )
    return [Category(name=name, count=count) for name, count in db.execute(counts)]


def search_filter(query: str, member: bool):
    # Don't allow guests to infer premium text by searching for specific terms.
    body = Article.body.icontains(query, autoescape=True)
    if not member:
        body = Article.premium.is_(False) & body
    return or_(
        body,
        *(
            field.icontains(query, autoescape=True)
            for field in (
                Article.title,
                Article.summary,
                Article.category,
                Article.author,
            )
        ),
    )


def find_articles(
    db: Session,
    *,
    member: bool,
    q: str = "",
    category: str = "",
    author: str = "",
    premium: bool | None = None,
    since: datetime | None = None,
    limit: int = 20,
    offset: int = 0,
) -> ArticlePage:
    stmt = select(Article)
    if category:
        stmt = stmt.where(func.lower(Article.category) == category.strip().lower())
    if author:
        stmt = stmt.where(func.lower(Article.author) == author.strip().lower())
    if premium is not None:
        stmt = stmt.where(Article.premium == premium)
    if since is not None:
        stmt = stmt.where(Article.published_at > since)
    if q.strip():
        stmt = stmt.where(search_filter(q.strip(), member))
    total = db.scalar(stmt.with_only_columns(func.count(Article.id)))
    rows = db.scalars(
        stmt.options(defer(Article.body))
        .order_by(Article.published_at.desc(), Article.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return ArticlePage(
        items=[ArticleSummary.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


class ArticleChanges(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str | None = None
    author: str | None = None
    category: str | None = None
    body: str | None = None
    summary: str | None = None
    premium: bool | None = None
    image_url: str | None = None
    image_alt: str | None = None

    def apply(self, article: Article) -> ArticleInput:
        values = {key: getattr(article, key) for key in ArticleInput.model_fields}
        values.update(self.model_dump(exclude_unset=True))
        return ArticleInput.model_validate(values)
