from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import ValidationError
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from ..auth import authenticate, create_user, issue_token
from ..database import get_db
from ..models import AccessToken, Article, Category, NewsletterSubscriber, User
from ..schemas import UserCreate
from ..services import plain_excerpt, render_markdown
from ..templating import navigation, templates

router = APIRouter(include_in_schema=False)


def web_user(request: Request, db: Session) -> User | None:
    user_id = request.session.get("user_id")
    if not user_id:
        return None
    user = db.get(User, user_id)
    return user if user and user.is_active else None


def published(db: Session):
    return db.query(Article).options(joinedload(Article.category)).filter(Article.status == "published")


def render(request: Request, name: str, db: Session, **context):
    return templates.TemplateResponse(name, {
        "request": request,
        "user": web_user(request, db),
        "nav_categories": navigation(db),
        "now": datetime.now(timezone.utc),
        **context,
    })


@router.get("/")
def home(request: Request, db: Session = Depends(get_db)):
    query = published(db).order_by(Article.published_at.desc())
    lead = query.filter(Article.featured.is_(True)).first() or query.first()
    latest = query.all()
    secondary = [item for item in latest if not lead or item.id != lead.id]
    popular = published(db).filter(Article.premium.is_(True)).order_by(Article.published_at.desc()).limit(3).all()
    return render(request, "home.html", db, lead=lead, latest=latest, secondary=secondary, popular=popular, subscribed=request.query_params.get("subscribed"))


@router.get("/section/{slug}")
def section(request: Request, slug: str, db: Session = Depends(get_db)):
    category = db.query(Category).filter(Category.slug == slug).first()
    if not category:
        raise HTTPException(status_code=404)
    articles = published(db).filter(Article.category_id == category.id).order_by(Article.published_at.desc()).all()
    return render(request, "section.html", db, category=category, articles=articles)


@router.get("/article/{slug}")
def article(request: Request, slug: str, db: Session = Depends(get_db)):
    item = db.query(Article).options(joinedload(Article.category)).filter(Article.slug == slug).first()
    user = web_user(request, db)
    if not item or (item.status != "published" and (not user or user.role != "admin")):
        raise HTTPException(status_code=404)
    locked = item.premium and not user
    if locked:
        opening = item.content.split("\n\n")[0]
        content = render_markdown(opening)
    else:
        content = render_markdown(item.content)
    related = published(db).filter(Article.category_id == item.category_id, Article.id != item.id).order_by(Article.published_at.desc()).limit(3).all()
    more = published(db).filter(Article.id != item.id).order_by(Article.published_at.desc()).limit(3).all()
    return render(request, "article.html", db, article=item, content=content, locked=locked, related=related or more, reading_time=max(1, round(len(item.content.split()) / 220)))


@router.get("/search")
def search(request: Request, q: str = "", db: Session = Depends(get_db)):
    results = []
    if q.strip():
        term = f"%{q.strip()}%"
        results = published(db).filter(or_(Article.title.ilike(term), Article.dek.ilike(term), Article.content.ilike(term), Article.author.ilike(term))).order_by(Article.published_at.desc()).all()
    return render(request, "search.html", db, q=q, results=results)


@router.get("/agents")
def agents(request: Request, db: Session = Depends(get_db)):
    return render(request, "agents.html", db)


@router.get("/about")
def about(request: Request, db: Session = Depends(get_db)):
    return render(request, "about.html", db)


@router.get("/register")
def register_page(request: Request, db: Session = Depends(get_db)):
    if web_user(request, db):
        return RedirectResponse("/account", 303)
    return render(request, "auth/register.html", db, error=None, values={})


@router.post("/register")
def register(
    request: Request,
    username: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    password_confirm: str = Form(...),
    db: Session = Depends(get_db),
):
    values = {"username": username, "email": email}
    if password != password_confirm:
        return templates.TemplateResponse("auth/register.html", {"request": request, "user": None, "nav_categories": navigation(db), "error": "The passwords do not match.", "values": values}, status_code=422)
    try:
        user = create_user(db, UserCreate(username=username, email=email, password=password))
    except (ValidationError, HTTPException) as exc:
        message = "Choose a username of 3–32 letters, numbers, dashes, or underscores; a valid email; and a password of at least 8 characters."
        if isinstance(exc, HTTPException):
            message = exc.detail
        return templates.TemplateResponse("auth/register.html", {"request": request, "user": None, "nav_categories": navigation(db), "error": message, "values": values}, status_code=422)
    request.session["user_id"] = user.id
    return RedirectResponse("/account?welcome=1", 303)


@router.get("/login")
def login_page(request: Request, db: Session = Depends(get_db), next: str = "/account"):
    if web_user(request, db):
        return RedirectResponse(next if next.startswith("/") and not next.startswith("//") else "/account", 303)
    return render(request, "auth/login.html", db, error=None, next=next)


@router.post("/login")
def login(request: Request, username: str = Form(...), password: str = Form(...), next: str = Form("/account"), db: Session = Depends(get_db)):
    user = authenticate(db, username, password)
    if not user:
        return templates.TemplateResponse("auth/login.html", {"request": request, "user": None, "nav_categories": navigation(db), "error": "Those credentials did not match our records.", "next": next}, status_code=401)
    request.session.clear()
    request.session["user_id"] = user.id
    destination = next if next.startswith("/") and not next.startswith("//") else "/account"
    if user.role == "admin" and destination == "/account":
        destination = "/admin"
    return RedirectResponse(destination, 303)


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/", 303)


@router.get("/account")
def account(request: Request, db: Session = Depends(get_db)):
    user = web_user(request, db)
    if not user:
        return RedirectResponse("/login?next=/account", 303)
    tokens = db.query(AccessToken).filter(AccessToken.user_id == user.id).order_by(AccessToken.created_at.desc()).all()
    premium_count = published(db).filter(Article.premium.is_(True)).count()
    return render(request, "account.html", db, tokens=tokens, premium_count=premium_count, new_token=None, welcome=request.query_params.get("welcome"))


@router.post("/account/tokens")
def account_token(request: Request, label: str = Form("My news agent"), db: Session = Depends(get_db)):
    user = web_user(request, db)
    if not user:
        return RedirectResponse("/login?next=/account", 303)
    raw, _ = issue_token(db, user, label.strip() or "My news agent")
    tokens = db.query(AccessToken).filter(AccessToken.user_id == user.id).order_by(AccessToken.created_at.desc()).all()
    premium_count = published(db).filter(Article.premium.is_(True)).count()
    return render(request, "account.html", db, tokens=tokens, premium_count=premium_count, new_token=raw, welcome=None)


@router.post("/account/tokens/{token_id}/revoke")
def revoke_token(request: Request, token_id: int, db: Session = Depends(get_db)):
    user = web_user(request, db)
    if not user:
        return RedirectResponse("/login", 303)
    token = db.query(AccessToken).filter(AccessToken.id == token_id, AccessToken.user_id == user.id).first()
    if token:
        db.delete(token)
        db.commit()
    return RedirectResponse("/account", 303)


@router.post("/newsletter")
def newsletter(request: Request, email: str = Form(...), db: Session = Depends(get_db)):
    email = email.strip().lower()
    if email and "@" in email and not db.query(NewsletterSubscriber).filter(func.lower(NewsletterSubscriber.email) == email).first():
        db.add(NewsletterSubscriber(email=email))
        db.commit()
    return RedirectResponse("/?subscribed=1#newsletter", 303)
