import re
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, Query, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import get_db
from app.models import ApiToken, Article, Bookmark, McpActivityLog, User
from app.security import (
    create_session_cookie_value,
    decrypt_api_token,
    get_optional_user,
    hash_password,
    issue_api_token,
    verify_password,
)
from app.template_env import build_public_context, templates

router = APIRouter(include_in_schema=False)


def _safe_next_url(next_url: Optional[str], fallback: str = "/account") -> str:
    if not next_url:
        return fallback
    cleaned = next_url.strip()
    # Prevent open redirects and never redirect public login to hidden /admin
    if not cleaned.startswith("/") or cleaned.startswith("//") or cleaned.startswith("/admin"):
        return fallback
    return cleaned


def _attach_session_cookie(response: RedirectResponse, user_id: int) -> RedirectResponse:
    cookie_val = create_session_cookie_value(user_id)
    response.set_cookie(
        key=settings.session_cookie_name,
        value=cookie_val,
        max_age=settings.session_max_age_seconds,
        httponly=True,
        samesite="lax",
        path="/",
    )
    return response


@router.get("/register", response_class=HTMLResponse)
def register_page(
    request: Request,
    next: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    if current_user is not None:
        return RedirectResponse(url=_safe_next_url(next, "/account"), status_code=303)
    ctx = build_public_context(
        request,
        db,
        None,
        active_nav="register",
        next_url=_safe_next_url(next, "/account"),
        error=None,
        form_username="",
        form_email="",
        form_display_name="",
    )
    return templates.TemplateResponse(request=request, name="register.html", context=ctx)


@router.post("/register", response_class=HTMLResponse)
def register_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    email: str = Form(default=""),
    display_name: str = Form(default=""),
    next_url: str = Form(default="/account"),
    db: Session = Depends(get_db),
) -> Response:
    clean_username = username.strip()
    clean_email = email.strip() or None
    clean_display = display_name.strip() or clean_username
    target_next = _safe_next_url(next_url, "/account")

    error: Optional[str] = None
    if len(clean_username) < 3 or len(clean_username) > 50 or not re.match(r"^[A-Za-z0-9_.-]+$", clean_username):
        error = "Username must be 3–50 characters using letters, numbers, dots, hyphens, or underscores."
    elif len(password) < 4:
        error = "Password must be at least 4 characters."
    elif db.scalar(select(User).where(func.lower(User.username) == clean_username.lower())) is not None:
        error = f"Username '{clean_username}' is already registered."
    elif clean_email and db.scalar(select(User).where(func.lower(User.email) == clean_email.lower())) is not None:
        error = f"Email '{clean_email}' is already registered."

    if error:
        ctx = build_public_context(
            request,
            db,
            None,
            active_nav="register",
            next_url=target_next,
            error=error,
            form_username=clean_username,
            form_email=clean_email or "",
            form_display_name=display_name,
        )
        return templates.TemplateResponse(
            request=request, name="register.html", context=ctx, status_code=400
        )

    # Free reader account: strictly is_admin=False
    user = User(
        username=clean_username,
        email=clean_email,
        display_name=clean_display,
        password_hash=hash_password(password),
        is_admin=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    issue_api_token(db, user, name="Citizen Press Pass MCP Key")

    redirect_to = target_next
    if redirect_to.startswith("/article/"):
        sep = "&" if "?" in redirect_to else "?"
        redirect_to = f"{redirect_to}{sep}unlocked=1"
    elif redirect_to == "/account":
        redirect_to = "/account?welcome=1"

    resp = RedirectResponse(url=redirect_to, status_code=303)
    return _attach_session_cookie(resp, user.id)


@router.get("/login", response_class=HTMLResponse)
def login_page(
    request: Request,
    next: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    if current_user is not None:
        return RedirectResponse(url=_safe_next_url(next, "/account"), status_code=303)
    ctx = build_public_context(
        request,
        db,
        None,
        active_nav="login",
        next_url=_safe_next_url(next, "/account"),
        error=None,
        form_username="",
    )
    return templates.TemplateResponse(request=request, name="login.html", context=ctx)


@router.post("/login", response_class=HTMLResponse)
def login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    next_url: str = Form(default="/account"),
    db: Session = Depends(get_db),
) -> Response:
    clean_username = username.strip()
    target_next = _safe_next_url(next_url, "/account")
    user = db.scalar(select(User).where(func.lower(User.username) == clean_username.lower()))

    if user is None or not verify_password(password, user.password_hash):
        ctx = build_public_context(
            request,
            db,
            None,
            active_nav="login",
            next_url=target_next,
            error="Invalid username or password. Accounts are free — register below if you are new!",
            form_username=clean_username,
        )
        return templates.TemplateResponse(
            request=request, name="login.html", context=ctx, status_code=401
        )

    # Ensure user has at least one active MCP token
    has_tok = db.scalar(
        select(ApiToken).where(ApiToken.user_id == user.id, ApiToken.is_active.is_(True))
    )
    if has_tok is None:
        issue_api_token(db, user, name="Citizen Press Pass MCP Key")

    redirect_to = target_next
    if redirect_to.startswith("/article/"):
        sep = "&" if "?" in redirect_to else "?"
        redirect_to = f"{redirect_to}{sep}unlocked=1"

    resp = RedirectResponse(url=redirect_to, status_code=303)
    return _attach_session_cookie(resp, user.id)


@router.post("/logout")
@router.get("/logout")
def logout_action() -> Response:
    resp = RedirectResponse(url="/", status_code=303)
    resp.delete_cookie(key=settings.session_cookie_name, path="/")
    return resp


@router.get("/account", response_class=HTMLResponse)
def account_page(
    request: Request,
    welcome: Optional[str] = Query(default=None),
    token_created: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    if current_user is None:
        return RedirectResponse(url=f"/login?next={quote('/account')}", status_code=303)

    tokens_orm = db.scalars(
        select(ApiToken)
        .where(ApiToken.user_id == current_user.id, ApiToken.is_active.is_(True))
        .order_by(ApiToken.created_at.desc())
    ).all()
    if not tokens_orm:
        tok_obj, _ = issue_api_token(db, current_user, name="Citizen Press Pass MCP Key")
        tokens_orm = [tok_obj]

    tokens_view = [
        {
            "id": t.id,
            "name": t.name,
            "token_prefix": t.token_prefix,
            "raw_token": decrypt_api_token(t.token_encrypted),
            "last_used_at": t.last_used_at,
            "created_at": t.created_at,
        }
        for t in tokens_orm
    ]
    primary_token = tokens_view[0]["raw_token"] if tokens_view else ""

    bookmarks = db.scalars(
        select(Bookmark)
        .options(joinedload(Bookmark.article).joinedload(Article.category))
        .where(Bookmark.user_id == current_user.id)
        .order_by(Bookmark.created_at.desc())
    ).all()
    saved_articles = [bm.article for bm in bookmarks if bm.article and bm.article.is_published]

    recent_mcp_logs = db.scalars(
        select(McpActivityLog)
        .where(McpActivityLog.user_id == current_user.id)
        .order_by(McpActivityLog.created_at.desc())
        .limit(12)
    ).all()

    ctx = build_public_context(
        request,
        db,
        current_user,
        active_nav="account",
        tokens=tokens_view,
        primary_token=primary_token,
        saved_articles=saved_articles,
        recent_mcp_logs=recent_mcp_logs,
        welcome=(welcome == "1"),
        token_created=(token_created == "1"),
    )
    return templates.TemplateResponse(request=request, name="account.html", context=ctx)


@router.post("/account/tokens")
def account_create_token(
    name: str = Form(default="AI Agent MCP Key"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    if current_user is None:
        return RedirectResponse(url="/login?next=/account", status_code=303)
    issue_api_token(db, current_user, name=name.strip() or "AI Agent MCP Key")
    return RedirectResponse(url="/account?token_created=1", status_code=303)


@router.post("/account/tokens/{token_id}/revoke")
def account_revoke_token(
    token_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    if current_user is None:
        return RedirectResponse(url="/login?next=/account", status_code=303)
    tok = db.scalar(
        select(ApiToken).where(ApiToken.id == token_id, ApiToken.user_id == current_user.id)
    )
    if tok is not None:
        db.delete(tok)
        db.commit()
    return RedirectResponse(url="/account", status_code=303)


@router.post("/account/bookmarks/{article_id}/toggle")
def account_toggle_bookmark(
    article_id: int,
    next_url: str = Form(default="/account"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    if current_user is None:
        return RedirectResponse(url="/login", status_code=303)
    article = db.get(Article, article_id)
    if article is not None:
        existing = db.scalar(
            select(Bookmark).where(
                Bookmark.user_id == current_user.id, Bookmark.article_id == article.id
            )
        )
        if existing:
            db.delete(existing)
        else:
            db.add(Bookmark(user_id=current_user.id, article_id=article.id))
        db.commit()
    return RedirectResponse(url=_safe_next_url(next_url, "/account"), status_code=303)
