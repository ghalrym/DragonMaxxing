from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.articles import get_article, get_category, list_articles, list_categories, render_markdown, to_detail
from app.db import get_db
from app.models import User
from app.security import hash_password, new_api_token, user_from_session, verify_password
from app.templating import templates

router = APIRouter()


def page_context(request: Request, db: Session, **extra):
    user = user_from_session(request, db)
    return {
        "request": request,
        "user": user,
        "categories": list_categories(db),
        **extra,
    }


@router.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(get_db)):
    articles = list_articles(db, limit=12)
    lead = articles[0] if articles else None
    rest = articles[1:] if articles else []
    return templates.TemplateResponse(
        "home.html",
        page_context(request, db, lead=lead, articles=rest),
    )


@router.get("/category/{slug}", response_class=HTMLResponse)
def category_page(slug: str, request: Request, db: Session = Depends(get_db)):
    category = get_category(db, slug)
    if category is None:
        return templates.TemplateResponse("not_found.html", page_context(request, db), status_code=404)
    articles = list_articles(db, category_slug=slug, limit=50)
    return templates.TemplateResponse(
        "category.html",
        page_context(request, db, category=category, articles=articles),
    )


@router.get("/article/{slug}", response_class=HTMLResponse)
def article_page(slug: str, request: Request, db: Session = Depends(get_db)):
    article = get_article(db, slug)
    if article is None:
        return templates.TemplateResponse("not_found.html", page_context(request, db), status_code=404)
    user = user_from_session(request, db)
    detail = to_detail(article, user)
    related = [
        item
        for item in list_articles(db, category_slug=article.category.slug, limit=4)
        if item.slug != article.slug
    ][:3]
    body_html = render_markdown(article.body_markdown) if not detail.locked else None
    return templates.TemplateResponse(
        "article.html",
        page_context(request, db, article=article, detail=detail, body_html=body_html, related=related),
    )


@router.get("/search", response_class=HTMLResponse)
def search_page(request: Request, q: str = "", db: Session = Depends(get_db)):
    articles = list_articles(db, query=q, limit=30) if q.strip() else []
    return templates.TemplateResponse(
        "search.html",
        page_context(request, db, query=q, articles=articles),
    )


@router.get("/login", response_class=HTMLResponse)
def login_form(request: Request, db: Session = Depends(get_db)):
    return templates.TemplateResponse("login.html", page_context(request, db, error=None))


@router.post("/login")
def login(
    request: Request,
    username: str = Form(),
    password: str = Form(),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.username == username.strip()).one_or_none()
    if user is None or user.is_admin or not verify_password(password, user.password_hash):
        return templates.TemplateResponse(
            "login.html",
            page_context(request, db, error="Those credentials did not match a reader account."),
            status_code=401,
        )
    request.session["user_id"] = user.id
    return RedirectResponse("/account", status_code=303)


@router.get("/register", response_class=HTMLResponse)
def register_form(request: Request, db: Session = Depends(get_db)):
    return templates.TemplateResponse("register.html", page_context(request, db, error=None))


@router.post("/register")
def register(
    request: Request,
    username: str = Form(),
    password: str = Form(),
    db: Session = Depends(get_db),
):
    username = username.strip()
    if len(username) < 3 or len(password) < 4:
        return templates.TemplateResponse(
            "register.html",
            page_context(request, db, error="Use a username of at least 3 characters and a password of at least 4."),
            status_code=400,
        )
    if db.query(User).filter(User.username == username).one_or_none():
        return templates.TemplateResponse(
            "register.html",
            page_context(request, db, error="That username is already taken."),
            status_code=400,
        )
    user = User(
        username=username,
        password_hash=hash_password(password),
        is_admin=False,
        api_token=new_api_token(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    request.session["user_id"] = user.id
    return RedirectResponse("/account", status_code=303)


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/", status_code=303)


@router.get("/account", response_class=HTMLResponse)
def account(request: Request, db: Session = Depends(get_db)):
    user = user_from_session(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    if user.is_admin:
        return RedirectResponse("/admin", status_code=303)
    return templates.TemplateResponse("account.html", page_context(request, db))


@router.post("/account/token")
def rotate_token(request: Request, db: Session = Depends(get_db)):
    user = user_from_session(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    user.api_token = new_api_token()
    db.commit()
    return RedirectResponse("/account", status_code=303)
