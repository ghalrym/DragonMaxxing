import secrets
from pathlib import Path

from fastapi import Depends, HTTPException, Request, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.markdown_utils import extract_summary, extract_teaser_markdown, slugify
from app.models import Article, Category, User
from app.schemas import ArticleDetailOut, ArticleSummaryOut
from app.security import resolve_user_from_token_str

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


def extract_auth_token(request: Request) -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    api_key = request.headers.get("X-API-Key", "").strip()
    if api_key:
        return api_key
    cookie_token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if cookie_token:
        return cookie_token.strip()
    return None


def get_optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    raw_token = extract_auth_token(request)
    if not raw_token:
        return None
    return resolve_user_from_token_str(raw_token, db)


def require_user(user: User | None = Depends(get_optional_user)) -> User:
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Create a free account or provide a Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_admin(user: User | None = Depends(get_optional_user)) -> User:
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required.",
        )
    return user


def ensure_unique_article_slug(
    db: Session, base_text: str, exclude_id: int | None = None
) -> str:
    base = slugify(base_text)[:240]
    candidate = base
    counter = 2
    while True:
        stmt = select(Article.id).where(Article.slug == candidate)
        if exclude_id is not None:
            stmt = stmt.where(Article.id != exclude_id)
        if db.scalar(stmt) is None:
            return candidate
        candidate = f"{base}-{counter}"
        counter += 1


def ensure_unique_category_slug(db: Session, base_text: str) -> str:
    base = slugify(base_text)[:100]
    candidate = base
    counter = 2
    while db.scalar(select(Category.id).where(Category.slug == candidate)) is not None:
        candidate = f"{base}-{counter}"
        counter += 1
    return candidate


def resolve_category(
    db: Session,
    *,
    category_id: int | None = None,
    category_slug: str | None = None,
    category_name: str | None = None,
    auto_create: bool = False,
) -> Category | None:
    if category_id is not None:
        cat = db.get(Category, category_id)
        if cat:
            return cat
    if category_slug:
        cat = db.scalar(select(Category).where(Category.slug == slugify(category_slug)))
        if cat:
            return cat
        cat = db.scalar(
            select(Category).where(func.lower(Category.name) == category_slug.strip().lower())
        )
        if cat:
            return cat
    if category_name:
        cat = db.scalar(
            select(Category).where(func.lower(Category.name) == category_name.strip().lower())
        )
        if cat:
            return cat
        cat = db.scalar(select(Category).where(Category.slug == slugify(category_name)))
        if cat:
            return cat
        if auto_create:
            new_cat = Category(
                name=category_name.strip(),
                slug=ensure_unique_category_slug(db, category_name),
                description=f"Dispatches and reporting in {category_name.strip()}.",
            )
            db.add(new_cat)
            db.flush()
            return new_cat
    if auto_create and category_slug:
        pretty_name = category_slug.replace("-", " ").title()
        new_cat = Category(
            name=pretty_name,
            slug=ensure_unique_category_slug(db, category_slug),
            description=f"Dispatches and reporting in {pretty_name}.",
        )
        db.add(new_cat)
        db.flush()
        return new_cat
    return None


def find_article_by_slug_or_id(db: Session, slug_or_id: str | int) -> Article | None:
    if isinstance(slug_or_id, int):
        return db.get(Article, slug_or_id)
    cleaned = str(slug_or_id).strip()
    if cleaned.isdigit():
        found = db.get(Article, int(cleaned))
        if found:
            return found
    return db.scalar(select(Article).where(Article.slug == cleaned))


def serialize_article_summary(article: Article, user: User | None) -> ArticleSummaryOut:
    is_locked = bool(article.is_premium and user is None)
    return ArticleSummaryOut(
        id=article.id,
        title=article.title,
        slug=article.slug,
        summary=article.summary,
        author_name=article.author_name,
        image_url=article.image_url,
        image_caption=article.image_caption,
        is_premium=article.is_premium,
        is_featured=article.is_featured,
        is_locked=is_locked,
        reading_time_minutes=article.reading_time_minutes,
        views_count=article.views_count,
        category_slug=article.category.slug,
        category_name=article.category.name,
        published_at=article.published_at,
        updated_at=article.updated_at,
    )


def serialize_article_detail(article: Article, user: User | None) -> ArticleDetailOut:
    is_locked = bool(article.is_premium and user is None)
    base = serialize_article_summary(article, user)
    if is_locked:
        return ArticleDetailOut(
            **base.model_dump(),
            content=None,
            teaser=extract_teaser_markdown(article.content, max_paragraphs=1),
            unlock_message=(
                "This is a Subscriber Exclusive story. Create a free Cedarbrook Lantern "
                "account to unlock the full article and connect your AI agent via MCP."
            ),
        )
    return ArticleDetailOut(
        **base.model_dump(),
        content=article.content,
        teaser=extract_summary(article.content),
        unlock_message=None,
    )


async def save_uploaded_image(upload: UploadFile) -> str:
    if not upload.filename:
        raise HTTPException(status_code=400, detail="Missing image filename.")
    ext = Path(upload.filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported image format '{ext}'. Allowed: {', '.join(sorted(ALLOWED_IMAGE_EXTENSIONS))}",
        )
    data = await upload.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="Image exceeds 10 MB size limit.")

    settings.UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    safe_stem = slugify(Path(upload.filename).stem)[:48]
    filename = f"{safe_stem}-{secrets.token_hex(4)}{ext}"
    dest = settings.UPLOADS_DIR / filename
    dest.write_bytes(data)
    return f"/uploads/{filename}"
