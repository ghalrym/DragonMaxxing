from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class CategoryBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    description: str | None = None
    accent_color: str = Field(default="#1E5631", max_length=20)


class CategoryCreate(CategoryBase):
    slug: str | None = Field(default=None, max_length=80)


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: str | None = None
    accent_color: str
    article_count: int = 0


class ArticleBase(BaseModel):
    title: str = Field(..., min_length=3, max_length=240)
    content: str = Field(..., min_length=10)
    summary: str | None = None
    author_name: str = Field(default="Cedarbrook Staff", min_length=1, max_length=120)
    image_url: str | None = Field(default=None, max_length=500)
    image_caption: str | None = Field(default=None, max_length=500)
    is_premium: bool = False
    is_published: bool = True
    is_featured: bool = False


class ArticleCreate(ArticleBase):
    category: str = Field(..., min_length=1, max_length=80, description="Category name or slug")
    slug: str | None = Field(default=None, max_length=260)


class ArticleUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=240)
    content: str | None = Field(default=None, min_length=10)
    summary: str | None = None
    author_name: str | None = Field(default=None, min_length=1, max_length=120)
    category: str | None = Field(default=None, max_length=80)
    image_url: str | None = Field(default=None, max_length=500)
    image_caption: str | None = Field(default=None, max_length=500)
    is_premium: bool | None = None
    is_published: bool | None = None
    is_featured: bool | None = None


class ArticleSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    slug: str
    summary: str
    author_name: str
    category_name: str
    category_slug: str
    image_url: str | None = None
    image_caption: str | None = None
    is_premium: bool
    is_published: bool
    is_featured: bool
    is_locked: bool = False
    reading_time_minutes: int
    published_at: datetime
    content: str | None = None


class ArticleDetailOut(ArticleSummaryOut):
    created_at: datetime
    updated_at: datetime


class UserRegister(BaseModel):
    username: str = Field(..., min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(..., min_length=4, max_length=128)
    email: str | None = Field(default=None, max_length=255)
    display_name: str | None = Field(default=None, max_length=120)


class UserLogin(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str | None = None
    display_name: str | None = None
    is_admin: bool
    mcp_token: str
    created_at: datetime


class AuthTokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ArticleListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    authenticated: bool
    items: list[ArticleSummaryOut]
