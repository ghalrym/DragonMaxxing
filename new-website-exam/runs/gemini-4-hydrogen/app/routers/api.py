from pathlib import Path
import secrets
from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import User
from app.schemas import (
    ArticleCreate,
    ArticleDetailOut,
    ArticleListResponse,
    ArticleUpdate,
    AuthTokenOut,
    CategoryCreate,
    CategoryOut,
    UserLogin,
    UserOut,
    UserRegister,
)
from app.security import (
    create_session_token,
    generate_mcp_token,
    get_current_admin,
    get_current_user,
    get_optional_user,
    hash_password,
    verify_password,
)
from app.services.articles import (
    create_article_record,
    delete_article_record,
    get_article_by_identifier,
    get_or_create_category,
    list_articles,
    list_categories_with_counts,
    serialize_article,
    update_article_record,
)

api_router = APIRouter(prefix="/api", tags=["REST API"])

ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


def save_uploaded_media(upload: UploadFile) -> str:
    """Validate and persist an uploaded image file, returning its public /media URL."""
    settings = get_settings()
    filename = Path(upload.filename or "upload.jpg").name
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported image extension '{ext}'. Allowed: {', '.join(sorted(ALLOWED_IMAGE_EXTS))}",
        )
    content = upload.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image exceeds 10 MB size limit.",
        )
    uploads_dir = settings.media_dir / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{secrets.token_hex(12)}{ext}"
    target = uploads_dir / safe_name
    target.write_bytes(content)
    return f"/media/uploads/{safe_name}"


@api_router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "cedarbrook-dispatch"}


@api_router.post("/auth/register", response_model=AuthTokenOut, status_code=status.HTTP_201_CREATED)
def api_register(
    payload: UserRegister,
    response: Response,
    db: Session = Depends(get_db),
):
    existing = db.scalar(
        select(User).where(
            or_(
                User.username == payload.username,
                (User.email == payload.email) if payload.email else False,
            )
        )
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username or email is already registered.",
        )

    user = User(
        username=payload.username.strip(),
        email=payload.email.strip() if payload.email else None,
        display_name=(payload.display_name or payload.username).strip(),
        hashed_password=hash_password(payload.password),
        is_admin=False,
        is_active=True,
        mcp_token=generate_mcp_token(is_admin=False),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    settings = get_settings()
    response.set_cookie(
        key=settings.session_cookie_name,
        value=create_session_token(user.id),
        httponly=True,
        samesite="lax",
        max_age=settings.session_max_age,
    )
    return AuthTokenOut(access_token=user.mcp_token, user=UserOut.model_validate(user))


@api_router.post("/auth/login", response_model=AuthTokenOut)
def api_login(
    payload: UserLogin,
    response: Response,
    db: Session = Depends(get_db),
):
    user = db.scalar(select(User).where(User.username == payload.username.strip()))
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled.")

    settings = get_settings()
    response.set_cookie(
        key=settings.session_cookie_name,
        value=create_session_token(user.id),
        httponly=True,
        samesite="lax",
        max_age=settings.session_max_age,
    )
    return AuthTokenOut(access_token=user.mcp_token, user=UserOut.model_validate(user))


@api_router.get("/auth/me", response_model=UserOut)
def api_me(user: User = Depends(get_current_user)):
    return user


@api_router.post("/auth/rotate-token", response_model=UserOut)
def api_rotate_token(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user.mcp_token = generate_mcp_token(is_admin=user.is_admin)
    db.commit()
    db.refresh(user)
    return user


@api_router.get("/categories", response_model=list[CategoryOut])
def api_list_categories(db: Session = Depends(get_db)):
    return list_categories_with_counts(db, published_only=True)


@api_router.get("/articles", response_model=ArticleListResponse)
def api_list_articles(
    category: str | None = Query(default=None, description="Filter by category slug or name"),
    q: str | None = Query(default=None, description="Search query across titles, summaries, body"),
    is_premium: bool | None = Query(default=None, description="Filter by premium status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    articles, total = list_articles(
        db,
        category_slug=category,
        query=q,
        is_premium=is_premium,
        include_unpublished=False,
        limit=limit,
        offset=offset,
    )
    return ArticleListResponse(
        total=total,
        limit=limit,
        offset=offset,
        authenticated=user is not None,
        items=[serialize_article(a, user, include_content=True) for a in articles],
    )


@api_router.get("/articles/{identifier}", response_model=ArticleDetailOut)
def api_get_article(
    identifier: str,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    article = get_article_by_identifier(
        db, identifier, include_unpublished=bool(user and user.is_admin)
    )
    if not article:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found.")
    if article.is_premium and user is None:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={
                "detail": "Free account required to read Subscriber Exclusive articles.",
                "is_premium": True,
                "is_locked": True,
                "title": article.title,
                "slug": article.slug,
                "summary": article.summary,
                "author_name": article.author_name,
                "category_name": article.category.name if article.category else None,
            },
        )
    return serialize_article(article, user, include_content=True, include_timestamps=True)


# --- Admin REST Endpoints ---


@api_router.post("/admin/articles", response_model=ArticleDetailOut, status_code=status.HTTP_201_CREATED)
def api_admin_create_article(
    payload: ArticleCreate,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    article = create_article_record(db, payload, created_by=admin)
    return serialize_article(article, admin, include_content=True, include_timestamps=True)


@api_router.patch("/admin/articles/{identifier}", response_model=ArticleDetailOut)
def api_admin_update_article(
    identifier: str,
    payload: ArticleUpdate,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    article = get_article_by_identifier(db, identifier, include_unpublished=True)
    if not article:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found.")
    updated = update_article_record(db, article, payload)
    return serialize_article(updated, admin, include_content=True, include_timestamps=True)


@api_router.delete("/admin/articles/{identifier}", status_code=status.HTTP_204_NO_CONTENT)
def api_admin_delete_article(
    identifier: str,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    article = get_article_by_identifier(db, identifier, include_unpublished=True)
    if not article:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found.")
    delete_article_record(db, article)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@api_router.post("/admin/categories", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
def api_admin_create_category(
    payload: CategoryCreate,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    cat = get_or_create_category(
        db,
        payload.name,
        description=payload.description,
        accent_color=payload.accent_color,
    )
    db.commit()
    db.refresh(cat)
    return CategoryOut(
        id=cat.id,
        name=cat.name,
        slug=cat.slug,
        description=cat.description,
        accent_color=cat.accent_color,
        article_count=0,
    )


@api_router.post("/admin/media")
def api_admin_upload_media(
    file: UploadFile = File(...),
    admin: User = Depends(get_current_admin),
):
    image_url = save_uploaded_media(file)
    return {"image_url": image_url}
