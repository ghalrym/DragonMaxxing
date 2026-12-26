"""Article queries and publishing shared by REST and MCP."""
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, Security
from fastapi.security import HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from auth import get_bearer_user, get_current_user
from db import Article, get_db, slugify

router = APIRouter(prefix="/api", tags=["News"])
agent_auth = HTTPBearer(auto_error=False, description="Generate an agent token on your account page.")

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=250)]
Byline = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Section = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Summary = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1500)]
Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=250000)]
ImageURL = Annotated[str, StringConstraints(max_length=500, pattern=r"^(https?://[^\s]+|/images/[A-Za-z0-9_.-]+|)$")]
Alt = Annotated[str, StringConstraints(max_length=400)]

class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")

class ArticleInput(Input):
    title: Title
    author: Byline
    category: Section
    summary: Summary
    body: Body = Field(description="Full article in Markdown")
    image_url: ImageURL = ""
    image_alt: Alt = ""
    is_premium: bool = False

class ArticleChanges(Input):
    title: Title | None = None
    author: Byline | None = None
    category: Section | None = None
    summary: Summary | None = None
    body: Body | None = None
    image_url: ImageURL | None = None
    image_alt: Alt | None = None
    is_premium: bool | None = None

    @model_validator(mode="after")
    def check_changes(self):
        if not self.model_fields_set or any(getattr(self, k) is None for k in self.model_fields_set):
            raise ValueError("Supply one or more fields with a value.")
        return self

def metadata(article):
    return {key: getattr(article, key) for key in (
        "id", "slug", "title", "category", "author", "summary",
        "image_url", "image_alt", "is_premium", "published_at"
    )}

def list_categories(db):
    rows = db.execute(select(Article.category, func.count(Article.id))
                      .group_by(Article.category).order_by(Article.category))
    return [{"name": name, "slug": slugify(name), "count": count} for name, count in rows]

def list_articles(db, q="", category="", limit=20, offset=0):
    query = select(Article)
    if category:
        matches = [entry["name"] for entry in list_categories(db)
                   if category.casefold() == entry["name"].casefold() or category == entry["slug"]]
        query = query.where(Article.category.in_(matches))
    if q.strip():
        term = q.strip().lower()
        query = query.where(or_(*(func.lower(col).contains(term, autoescape=True)
                                  for col in (Article.title, Article.author, Article.summary))))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    results = db.scalars(query.order_by(Article.published_at.desc(), Article.id.desc())
                         .offset(offset).limit(limit))
    return {"articles": [metadata(article) for article in results],
            "total": total, "limit": limit, "offset": offset}

def find_article(db, slug):
    article = db.scalar(select(Article).where(Article.slug == slug))
    if article is None:
        raise HTTPException(404, "Article not found")
    return article

def read_article(db, slug, user):
    article = find_article(db, slug)
    if article.is_premium and not user:
        raise HTTPException(401, "A free account is required to read this article.",
                            headers={"WWW-Authenticate": "Bearer"})
    return {**metadata(article), "body": article.body}

def require_admin(user):
    if not user:
        raise HTTPException(401, "Supply an agent token.", headers={"WWW-Authenticate": "Bearer"})
    if not user.is_admin:
        raise HTTPException(403, "Publishing requires an admin account.")

def publish_article(db, user, data):
    require_admin(user)
    slug = (slugify(data.title)[:140] or "story") + "-" + uuid4().hex[:10]
    article = Article(slug=slug, **data.model_dump())
    db.add(article)
    db.commit()
    db.refresh(article)
    return {**metadata(article), "body": article.body}

def update_article(db, user, slug, data):
    require_admin(user)
    article = find_article(db, slug)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(article, key, value)
    db.commit()
    db.refresh(article)
    return {**metadata(article), "body": article.body}

@router.get("/categories")
def categories(db: Session = Depends(get_db)):
    return list_categories(db)

@router.get("/articles")
def articles(q: str = Query("", max_length=200), category: str = Query("", max_length=100),
             limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
             db: Session = Depends(get_db)):
    """Browse public story metadata, ordered by publication date."""
    return list_articles(db, q, category, limit, offset)

@router.get("/articles/{slug}", dependencies=[Security(agent_auth)])
def article(slug: str, request: Request, response: Response, db: Session = Depends(get_db)):
    """Read the full article. Member stories require a session or bearer token."""
    response.headers["Cache-Control"] = "private, no-store"
    return read_article(db, slug, get_current_user(request, db))

@router.post("/articles", status_code=201, dependencies=[Security(agent_auth)])
def publish(data: ArticleInput, request: Request, db: Session = Depends(get_db)):
    """Publish using an administrator's bearer token."""
    return publish_article(db, get_bearer_user(request, db), data)

@router.patch("/articles/{slug}", dependencies=[Security(agent_auth)])
def update(slug: str, data: ArticleChanges, request: Request, db: Session = Depends(get_db)):
    """Edit a story, including its member access setting."""
    return update_article(db, get_bearer_user(request, db), slug, data)
