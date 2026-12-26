from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import Request
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.markdown_utils import estimate_reading_time_minutes, render_markdown_safe
from app.models import Article, Category, User

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

FERRY_SAILINGS = [
    {"cedarbrook": "06:00", "pine_island": "06:30", "label": "6:00 AM", "vessel": "M/V Cedar Belle", "vehicles": True},
    {"cedarbrook": "07:15", "pine_island": "07:45", "label": "7:15 AM", "vessel": "M/V Cedar Belle", "vehicles": True},
    {"cedarbrook": "09:00", "pine_island": "09:30", "label": "9:00 AM", "vessel": "M/V Cedar Belle", "vehicles": True},
    {"cedarbrook": "12:30", "pine_island": "13:00", "label": "12:30 PM", "vessel": "M/V Cedar Belle", "vehicles": True},
    {"cedarbrook": "15:45", "pine_island": "16:15", "label": "3:45 PM", "vessel": "M/V Cedar Belle", "vehicles": True},
    {"cedarbrook": "17:30", "pine_island": "18:00", "label": "5:30 PM", "vessel": "M/V Cedar Belle", "vehicles": True},
    {"cedarbrook": "19:45", "pine_island": "20:15", "label": "7:45 PM", "vessel": "M/V Osprey (Foot)", "vehicles": False},
]


def format_editorial_date(dt: Optional[datetime]) -> str:
    if dt is None:
        return ""
    return dt.strftime("%b %d, %Y")


def format_editorial_datetime(dt: Optional[datetime]) -> str:
    if dt is None:
        return ""
    return dt.strftime("%b %d, %Y · %I:%M %p")


def time_ago_filter(dt: Optional[datetime]) -> str:
    if dt is None:
        return ""
    now = datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    diff = now - dt
    secs = max(0, int(diff.total_seconds()))
    if secs < 60:
        return "Just now"
    mins = secs // 60
    if mins < 60:
        return f"{mins}m ago"
    hours = mins // 60
    if hours < 24:
        return f"{hours}h ago"
    days = hours // 24
    if days < 14:
        return f"{days}d ago"
    return dt.strftime("%b %d")


templates.env.filters["editorial_date"] = format_editorial_date
templates.env.filters["editorial_datetime"] = format_editorial_datetime
templates.env.filters["time_ago"] = time_ago_filter
templates.env.filters["reading_time"] = estimate_reading_time_minutes
templates.env.filters["markdown"] = render_markdown_safe


def build_public_context(
    request: Request,
    db: Session,
    current_user: Optional[User],
    **extra: Any,
) -> dict[str, Any]:
    categories = db.scalars(
        select(Category)
        .options(joinedload(Category.articles))
        .order_by(Category.display_order.asc(), Category.name.asc())
    ).unique().all()

    nav_categories = []
    for cat in categories:
        pub_count = sum(1 for a in cat.articles if a.is_published)
        nav_categories.append(
            {
                "id": cat.id,
                "name": cat.name,
                "slug": cat.slug,
                "tagline": cat.tagline,
                "description": cat.description,
                "accent_color": cat.accent_color,
                "article_count": pub_count,
            }
        )

    total_pub = db.scalar(select(func.count(Article.id)).where(Article.is_published.is_(True))) or 0
    premium_pub = (
        db.scalar(
            select(func.count(Article.id)).where(
                Article.is_published.is_(True), Article.is_premium.is_(True)
            )
        )
        or 0
    )

    now = datetime.now(timezone.utc)
    ctx: dict[str, Any] = {
        "request": request,
        "current_user": current_user,
        "site_name": settings.app_name,
        "company_name": settings.company_name,
        "site_tagline": settings.tagline,
        "site_base_url": settings.site_base_url.rstrip("/"),
        "edition_date": now.strftime("%A, %B %d, %Y"),
        "nav_categories": nav_categories,
        "ferry_sailings": FERRY_SAILINGS,
        "stats_total_articles": int(total_pub),
        "stats_premium_articles": int(premium_pub),
    }
    ctx.update(extra)
    return ctx
