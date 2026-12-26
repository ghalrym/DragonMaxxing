from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, or_, text
from sqlalchemy.orm import Session, joinedload

from ..article_service import create_article, update_article
from ..auth import authenticate, create_user, issue_token
from ..database import get_db
from ..dependencies import current_admin, current_user, optional_user
from ..models import AccessToken, Article, Category, NewsletterSubscriber, User
from ..schemas import (
    ArticleCreate,
    ArticleList,
    ArticleOut,
    ArticleUpdate,
    AuthOut,
    CategoryOut,
    MessageOut,
    NewsletterRequest,
    TokenOut,
    UserCreate,
    UserLogin,
    UserOut,
)
from ..services import serialize_article

router = APIRouter(prefix="/api/v1", tags=["REST API"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    db.execute(text("SELECT 1"))
    return {"status": "ok", "service": "cedarbrook-signal"}


@router.post("/auth/register", response_model=AuthOut, status_code=201)
def register(data: UserCreate, db: Session = Depends(get_db)) -> dict:
    user = create_user(db, data)
    raw, _ = issue_token(db, user)
    return {"user": user, "access_token": raw}


@router.post("/auth/login", response_model=AuthOut)
def login(data: UserLogin, db: Session = Depends(get_db)) -> dict:
    user = authenticate(db, data.username, data.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    raw, _ = issue_token(db, user)
    return {"user": user, "access_token": raw}


@router.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(current_user)) -> User:
    return user


@router.post("/tokens", response_model=TokenOut)
def new_token(label: str = "My news agent", user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    raw, token = issue_token(db, user, label)
    return {"access_token": raw, "prefix": token.prefix}


@router.delete("/tokens/{token_id}", response_model=MessageOut)
def revoke_token(token_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    token = db.query(AccessToken).filter(AccessToken.id == token_id, AccessToken.user_id == user.id).first()
    if not token:
        raise HTTPException(status_code=404, detail="Token not found")
    db.delete(token)
    db.commit()
    return {"message": "Token revoked"}


@router.get("/categories", response_model=list[CategoryOut])
def categories(db: Session = Depends(get_db)) -> list[Category]:
    return db.query(Category).order_by(Category.name).all()


@router.get("/categories/{slug}", response_model=CategoryOut)
def category(slug: str, db: Session = Depends(get_db)) -> Category:
    item = db.query(Category).filter(Category.slug == slug).first()
    if not item:
        raise HTTPException(status_code=404, detail="Category not found")
    return item


@router.get("/articles", response_model=ArticleList)
def articles(
    category: str | None = None,
    q: str | None = Query(default=None, max_length=100),
    premium: bool | None = None,
    featured: bool | None = None,
    article_status: str | None = Query(default=None, alias="status", pattern=r"^(draft|published)$"),
    sort: str = Query(default="latest", pattern=r"^(latest|oldest)$"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    include_content: bool = True,
    db: Session = Depends(get_db),
    user: User | None = Depends(optional_user),
) -> dict:
    query = db.query(Article).options(joinedload(Article.category))
    if not user or user.role != "admin":
        query = query.filter(Article.status == "published")
    elif article_status:
        query = query.filter(Article.status == article_status)
    if category:
        query = query.join(Category).filter(Category.slug == category)
    if q:
        term = f"%{q.strip()}%"
        query = query.filter(or_(Article.title.ilike(term), Article.dek.ilike(term), Article.content.ilike(term), Article.author.ilike(term)))
    if premium is not None:
        query = query.filter(Article.premium == premium)
    if featured is not None:
        query = query.filter(Article.featured == featured)
    total = query.count()
    order = Article.published_at.asc() if sort == "oldest" else Article.published_at.desc()
    items = query.order_by(order).offset(offset).limit(limit).all()
    return {
        "items": [serialize_article(item, user, include_content) for item in items],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/articles/{slug}", response_model=ArticleOut)
def article(slug: str, db: Session = Depends(get_db), user: User | None = Depends(optional_user)) -> dict:
    item = db.query(Article).options(joinedload(Article.category)).filter(Article.slug == slug).first()
    if not item or (item.status != "published" and (not user or user.role != "admin")):
        raise HTTPException(status_code=404, detail="Article not found")
    return serialize_article(item, user)


@router.post("/articles", response_model=ArticleOut, status_code=201)
def publish_article(data: ArticleCreate, db: Session = Depends(get_db), admin: User = Depends(current_admin)) -> dict:
    return serialize_article(create_article(db, data), admin)


@router.patch("/articles/{slug}", response_model=ArticleOut)
def edit_article(slug: str, data: ArticleUpdate, db: Session = Depends(get_db), admin: User = Depends(current_admin)) -> dict:
    item = db.query(Article).filter(Article.slug == slug).first()
    if not item:
        raise HTTPException(status_code=404, detail="Article not found")
    return serialize_article(update_article(db, item, data), admin)


@router.delete("/articles/{slug}", response_model=MessageOut)
def delete_article(slug: str, db: Session = Depends(get_db), admin: User = Depends(current_admin)) -> dict:
    item = db.query(Article).filter(Article.slug == slug).first()
    if not item:
        raise HTTPException(status_code=404, detail="Article not found")
    db.delete(item)
    db.commit()
    return {"message": "Article deleted"}


@router.post("/newsletter", response_model=MessageOut, status_code=201)
def newsletter(data: NewsletterRequest, response: Response, db: Session = Depends(get_db)) -> dict:
    email = str(data.email).lower()
    if db.query(NewsletterSubscriber).filter(func.lower(NewsletterSubscriber.email) == email).first():
        response.status_code = status.HTTP_200_OK
        return {"message": "You are already on the Morning Wire list"}
    db.add(NewsletterSubscriber(email=email))
    db.commit()
    return {"message": "Welcome to the Morning Wire"}
