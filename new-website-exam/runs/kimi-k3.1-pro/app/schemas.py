from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[a-zA-Z0-9_-]+$")
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: EmailStr
    role: str
    created_at: datetime


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    slug: str
    description: str
    article_count: int | None = None


class ArticleCreate(BaseModel):
    title: str = Field(min_length=5, max_length=240)
    slug: str | None = Field(default=None, max_length=240, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    dek: str = Field(default="", max_length=1000)
    content: str = Field(min_length=20)
    author: str = Field(min_length=2, max_length=120)
    category_slug: str
    image_path: str | None = None
    image_alt: str = Field(default="", max_length=500)
    premium: bool = False
    featured: bool = False
    status: Literal["draft", "published"] = "published"
    published_at: datetime | None = None


class ArticleUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=5, max_length=240)
    slug: str | None = Field(default=None, max_length=240, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    dek: str | None = Field(default=None, max_length=1000)
    content: str | None = Field(default=None, min_length=20)
    author: str | None = Field(default=None, min_length=2, max_length=120)
    category_slug: str | None = None
    image_path: str | None = None
    image_alt: str | None = Field(default=None, max_length=500)
    premium: bool | None = None
    featured: bool | None = None
    status: Literal["draft", "published"] | None = None
    published_at: datetime | None = None


class ArticleOut(BaseModel):
    id: int
    title: str
    slug: str
    dek: str
    content: str | None
    author: str
    image_path: str | None
    image_alt: str
    premium: bool
    featured: bool
    status: str
    is_locked: bool
    reading_time: int
    published_at: datetime
    updated_at: datetime
    category: CategoryOut
    url: str


class ArticleList(BaseModel):
    items: list[ArticleOut]
    total: int
    limit: int
    offset: int


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    prefix: str


class AuthOut(BaseModel):
    user: UserOut
    access_token: str
    token_type: str = "bearer"


class NewsletterRequest(BaseModel):
    email: EmailStr


class MessageOut(BaseModel):
    message: str
