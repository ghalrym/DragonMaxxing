from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: str
    accent_color: str
    sort_order: int = 0
    article_count: int = 0


class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    slug: str | None = Field(default=None, max_length=80)
    description: str = Field(default="", max_length=400)
    accent_color: str = Field(default="#1E4D3B", max_length=20)
    sort_order: int = 0


class ArticleSummaryOut(BaseModel):
    id: int
    slug: str
    title: str
    summary: str
    author: str
    category: CategoryOut
    cover_image_url: str | None
    cover_image_caption: str | None
    is_premium: bool
    is_published: bool
    is_featured: bool
    created_via_mcp: bool
    reading_time_minutes: int
    view_count: int
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime
    locked: bool = False
    teaser: str | None = None
    url: str


class ArticleDetailOut(ArticleSummaryOut):
    body_markdown: str | None = None
    body_html: str | None = None
    auth_hint: str | None = None


class ArticleCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=300)
    slug: str | None = Field(default=None, max_length=200)
    summary: str = Field(default="", max_length=600)
    body_markdown: str = Field(..., min_length=1)
    author: str = Field(default="Cedarbrook Lantern Staff", max_length=120)
    category_slug: str = Field(..., min_length=1, max_length=80)
    cover_image_url: str | None = Field(default=None, max_length=500)
    cover_image_caption: str | None = Field(default=None, max_length=500)
    is_premium: bool = False
    is_published: bool = True
    is_featured: bool = False


class ArticleUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=300)
    slug: str | None = Field(default=None, max_length=200)
    summary: str | None = Field(default=None, max_length=600)
    body_markdown: str | None = Field(default=None, min_length=1)
    author: str | None = Field(default=None, max_length=120)
    category_slug: str | None = Field(default=None, max_length=80)
    cover_image_url: str | None = Field(default=None, max_length=500)
    cover_image_caption: str | None = Field(default=None, max_length=500)
    is_premium: bool | None = None
    is_published: bool | None = None
    is_featured: bool | None = None


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    display_name: str | None = Field(default=None, max_length=120)


class LoginRequest(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str | None
    display_name: str
    is_active: bool
    reader_pass_number: str
    created_at: datetime


class TokenCreateRequest(BaseModel):
    name: str = Field(default="My AI Agent", min_length=1, max_length=120)


class TokenOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    scope: str
    token_prefix: str
    last_used_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime
    is_active: bool


class TokenCreatedOut(TokenOut):
    token: str
    mcp_url: str


class ArticleListResponse(BaseModel):
    items: list[ArticleSummaryOut]
    total: int
    limit: int
    offset: int


class StatsOut(BaseModel):
    total_articles: int
    published_articles: int
    draft_articles: int
    premium_articles: int
    free_articles: int
    mcp_created_articles: int
    total_categories: int
    total_readers: int
    active_user_tokens: int
    active_admin_tokens: int
