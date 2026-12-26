from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=220)]
Summary = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]
Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150_000)]
Byline = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
CategorySlug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]+$", max_length=48)]
ImageURL = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2048)]
ImageAlt = Annotated[str, StringConstraints(strip_whitespace=True, max_length=240)]


def validate_image_url(value):
    from urllib.parse import urlsplit

    if not value:
        return value
    parsed = urlsplit(value)
    if value.startswith(("/media/seed/", "/media/uploads/")) and not parsed.netloc:
        return value
    if parsed.scheme in {"http", "https"} and parsed.hostname and not parsed.username:
        return value
    raise ValueError("Use an HTTP or HTTPS image URL.")


class ArticleChanges(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Title | None = None
    summary: Summary | None = None
    body: Body | None = None
    byline: Byline | None = None
    category_slug: CategorySlug | None = None
    image_url: ImageURL | None = None
    image_alt: ImageAlt | None = None
    premium: bool | None = None
    published: bool | None = None

    @field_validator("image_url")
    @classmethod
    def check_image(cls, value):
        return validate_image_url(value)

    @model_validator(mode="after")
    def reject_null_changes(self):
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Omit fields you want to leave as they are.")
        return self


class ArticleInput(ArticleChanges):
    title: Title
    summary: Summary
    body: Body
    byline: Byline
    category_slug: CategorySlug
    image_url: ImageURL = ""
    image_alt: ImageAlt = ""
    premium: bool = False
    published: bool = True


class CategoryInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    slug: str
    name: str
    description: str


class ArticleInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    slug: str
    title: str
    summary: str
    byline: str
    category: CategoryInfo
    image_url: str
    image_alt: str
    premium: bool
    published_at: datetime | None


class ArticlePage(BaseModel):
    items: list[ArticleInfo]
    total: int
    limit: int
    offset: int


class ArticleDetail(ArticleInfo):
    body: str = Field(description="Full article in Markdown.")
    updated_at: datetime
