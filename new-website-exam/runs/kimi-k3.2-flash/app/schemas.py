from datetime import datetime

from pydantic import BaseModel, Field, ConfigDict


class ArticleCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    body_markdown: str = Field(min_length=1)
    category: str = Field(default="Community & Events", min_length=1, max_length=120)
    author: str = Field(default="Signal Staff", min_length=1, max_length=160)
    subtitle: str | None = None
    is_premium: bool = False
    is_published: bool = True
    image_url: str | None = None
    image_base64: str | None = None
    image_filename: str | None = None
    image_alt: str | None = None
    tags: list[str] = Field(default_factory=list)
    slug: str | None = None


class ArticleUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    body_markdown: str | None = Field(default=None, min_length=1)
    category: str | None = Field(default=None, min_length=1, max_length=120)
    author: str | None = Field(default=None, min_length=1, max_length=160)
    subtitle: str | None = None
    is_premium: bool | None = None
    is_published: bool | None = None
    image_url: str | None = None
    image_base64: str | None = None
    image_filename: str | None = None
    image_alt: str | None = None
    tags: list[str] | None = None


class ArticleSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    title: str
    subtitle: str | None
    author: str
    category: str
    category_slug: str
    excerpt: str
    image_path: str | None
    image_alt: str | None
    is_premium: bool
    is_published: bool
    locked: bool
    tags: list[str]
    views: int
    boosts: int
    reading_time: int
    published_at: datetime
    url: str


class ArticleDetail(ArticleSummary):
    body_markdown: str | None = None
    body_html: str | None = None
    updated_at: datetime | None = None


class CategoryOut(BaseModel):
    name: str
    slug: str
    count: int
    freq: str
    blurb: str


class CommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


class CommentOut(BaseModel):
    id: int
    username: str
    body: str
    created_at: datetime
