from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.articles import (
    create_article,
    delete_article,
    get_article,
    get_category,
    list_articles,
    list_categories,
    to_detail,
    to_summary,
    update_article,
)
from app.db import get_db
from app.models import User
from app.routers.admin import save_upload
from app.schemas import ArticleDetail, ArticleSummary, ArticleWrite, CategoryOut, LoginIn, RegisterIn, TokenOut, UserOut
from app.security import current_user, hash_password, new_api_token, require_admin, require_user, verify_password

router = APIRouter(prefix="/api")


@router.get("/health")
def health():
    return {"ok": True, "site": "The Cedarbrook Lantern"}


@router.get("/categories", response_model=list[CategoryOut])
def api_categories(db: Session = Depends(get_db)):
    return list_categories(db)


@router.get("/categories/{slug}/articles", response_model=list[ArticleSummary])
def api_category_articles(slug: str, db: Session = Depends(get_db)):
    if get_category(db, slug) is None:
        raise HTTPException(status_code=404, detail="Category not found")
    return [to_summary(article) for article in list_articles(db, category_slug=slug)]


@router.get("/articles", response_model=list[ArticleSummary])
def api_articles(category: str | None = None, q: str | None = None, db: Session = Depends(get_db)):
    return [to_summary(article) for article in list_articles(db, category_slug=category, query=q)]


@router.get("/articles/{slug}", response_model=ArticleDetail)
def api_article(slug: str, db: Session = Depends(get_db), user: User | None = Depends(current_user)):
    article = get_article(db, slug)
    if article is None:
        raise HTTPException(status_code=404, detail="Article not found")
    return to_detail(article, user)


@router.post("/auth/register", response_model=UserOut)
def api_register(payload: RegisterIn, db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == payload.username).one_or_none():
        raise HTTPException(status_code=400, detail="Username already taken")
    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        is_admin=False,
        api_token=new_api_token(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/auth/login", response_model=TokenOut)
def api_login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return TokenOut(access_token=user.api_token, username=user.username, is_admin=user.is_admin)


@router.get("/me", response_model=UserOut)
def api_me(user: User = Depends(require_user)):
    return user


@router.post("/admin/articles", response_model=ArticleDetail)
def api_create_article(
    payload: ArticleWrite,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    try:
        article = create_article(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return to_detail(article, admin)


@router.put("/admin/articles/{slug}", response_model=ArticleDetail)
def api_update_article(
    slug: str,
    payload: ArticleWrite,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    article = get_article(db, slug)
    if article is None:
        raise HTTPException(status_code=404, detail="Article not found")
    try:
        updated = update_article(db, article, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return to_detail(updated, admin)


@router.delete("/admin/articles/{slug}")
def api_delete_article(slug: str, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    article = get_article(db, slug)
    if article is None:
        raise HTTPException(status_code=404, detail="Article not found")
    delete_article(db, article)
    return {"deleted": slug}


@router.post("/admin/media")
def api_upload_media(image: UploadFile = File(), admin: User = Depends(require_admin)):
    filename = save_upload(image)
    return {"image_path": filename, "url": f"/media/{filename}"}
