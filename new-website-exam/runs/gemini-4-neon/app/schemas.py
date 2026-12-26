from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CategoryBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    description: str = ""
    accent_color: str = "#1B3B2B"
    display_order: int = 0


class CategoryCreate(CategoryBase):
    slug: str | None = None


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: str
    accent_color: str
    article_count: int = 0


class ArticleSummaryOut(BaseModel):
    id: int
    title: str
    slug: str
    summary: str
    author_name: str
    image_url: str | None = None
    image_caption: str | None = None
    is_premium: bool
    is_featured: bool
    is_locked: bool = False
    reading_time_minutes: int
    views_count: int
    category_slug: str
    category_name: str
    published_at: datetime
    updated_at: datetime


class ArticleDetailOut(ArticleSummaryOut):
    content: str | None = None
    teaser: str | None = None
    unlock_message: str | None = None


class ArticleCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    content: str = Field(..., min_length=10)
    category_slug: str | None = None
    category_id: int | None = None
    category_name: str | None = None
    author_name: str = "Cedarbrook Lantern Staff"
    summary: str | None = None
    image_url: str | None = None
    image_caption: str | None = None
    is_premium: bool = False
    is_featured: bool = False
    slug: str | None = None


class ArticleUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=255)
    content: str | None = Field(default=None, min_length=10)
    category_slug: str | None = None
    category_id: int | None = None
    author_name: str | None = None
    summary: str | None = None
    image_url: str | None = None
    image_caption: str | None = None
    is_premium: bool | None = None
    is_featured: bool | None = None


class PremiumToggleIn(BaseModel):
    is_premium: bool | None = None


class RegisterIn(BaseModel):
    username: str = Field(..., min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(..., min_length=4, max_length=128)
    email: str | None = None
    display_name: str | None = None


class LoginIn(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str | None = None
    display_name: str | None = None
    is_admin: bool
    preferred_categories: list[str] = []
    created_at: datetime


class AuthResponseOut(BaseModel):
    user: UserOut
    access_token: str
    token_type: str = "bearer"
    mcp_api_key: str | None = None
    mcp_endpoint: str


class ApiTokenCreate(BaseModel):
    name: str = Field(default="AI Agent Key", min_length=1, max_length=100)


class ApiTokenOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    token_prefix: str
    is_active: bool
    last_used_at: datetime | None = None
    created_at: datetime


class ApiTokenCreatedOut(ApiTokenOut):
    token: str
    mcp_endpoint: str


class NewsroomStatsOut(BaseModel):
    total_articles: int
    premium_articles: int
    free_articles: int
    total_categories: int
    total_readers: int
    active_mcp_tokens: int
    total_views: int
