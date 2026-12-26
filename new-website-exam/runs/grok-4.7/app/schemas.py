from datetime import datetime

from pydantic import BaseModel, Field


class CategoryOut(BaseModel):
    slug: str
    name: str
    desk_note: str
    article_count: int = 0

    model_config = {"from_attributes": True}


class ArticleSummary(BaseModel):
    slug: str
    title: str
    author: str
    excerpt: str
    image_path: str | None
    image_alt: str | None
    is_premium: bool
    published_at: datetime
    category_slug: str
    category_name: str


class ArticleDetail(ArticleSummary):
    body_markdown: str | None
    body_html: str | None
    locked: bool


class ArticleWrite(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    author: str = Field(min_length=1, max_length=120)
    category_slug: str
    body_markdown: str = Field(min_length=1)
    excerpt: str = ""
    image_path: str | None = None
    image_alt: str | None = None
    is_premium: bool = False
    slug: str | None = None


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=4, max_length=120)


class LoginIn(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    username: str
    is_admin: bool
    api_token: str

    model_config = {"from_attributes": True}


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    is_admin: bool
