from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    tagline: Optional[str] = None
    description: Optional[str] = None
    accent_color: str = "#b85d19"
    article_count: int = 0
    premium_article_count: int = 0


class CategorySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    accent_color: str = "#b85d19"


class ArticleListItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    title: str
    summary: str
    author: str
    category: CategorySummary
    image_url: Optional[str] = None
    image_alt: Optional[str] = None
    location_tag: Optional[str] = None
    is_premium: bool
    is_featured: bool
    is_locked: bool
    reading_time_minutes: int
    views_count: int
    sparks_count: int
    created_via: str
    published_at: datetime


class ArticleDetailOut(ArticleListItemOut):
    content: Optional[str] = None
    content_html: Optional[str] = None
    preview: Optional[str] = None
    access_note: Optional[str] = None


class PaginatedArticlesOut(BaseModel):
    items: list[ArticleListItemOut]
    total: int
    page: int
    limit: int
    pages: int


class CategoryDetailOut(CategoryOut):
    articles: list[ArticleListItemOut]


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(..., min_length=4, max_length=128)
    email: Optional[str] = Field(default=None, max_length=255)
    display_name: Optional[str] = Field(default=None, max_length=120)


class TokenLoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)
    token_name: str = Field(default="REST & MCP Agent Key", max_length=120)


class CreateTokenRequest(BaseModel):
    name: str = Field(default="AI Agent MCP Key", min_length=1, max_length=120)


class TokenCreatedOut(BaseModel):
    id: int
    name: str
    token_prefix: str
    token: str
    mcp_endpoint: str
    created_at: datetime


class TokenInfoOut(BaseModel):
    id: int
    name: str
    token_prefix: str
    is_active: bool
    last_used_at: Optional[datetime] = None
    created_at: datetime


class UserProfileOut(BaseModel):
    id: int
    username: str
    display_name: Optional[str] = None
    email: Optional[str] = None
    pass_number: str
    is_admin: bool
    created_at: datetime
    bookmarks_count: int = 0
    active_tokens_count: int = 0


class RegisterResponseOut(BaseModel):
    user: UserProfileOut
    mcp_token: str
    mcp_endpoint: str
    message: str


class ReactionResponseOut(BaseModel):
    slug: str
    sparks_count: int
    message: str


class NewsroomStatsOut(BaseModel):
    publication: str
    company: str
    tagline: str
    total_articles: int
    free_articles: int
    premium_articles: int
    categories_count: int
    registered_readers: int
    mcp_endpoints: dict[str, str]
