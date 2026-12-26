from datetime import datetime, timezone
from pathlib import Path

from fastapi.templating import Jinja2Templates

from app.markdown_utils import render_markdown

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


def format_date(dt: datetime | None, fmt: str = "%B %d, %Y") -> str:
    if dt is None:
        return ""
    return dt.strftime(fmt).replace(" 0", " ")


def relative_time(dt: datetime | None) -> str:
    if dt is None:
        return ""
    now = datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    delta = now - dt
    seconds = int(delta.total_seconds())
    if seconds < 60:
        return "Just now"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes}m ago"
    hours = minutes // 60
    if hours < 24:
        return f"{hours}h ago"
    days = hours // 24
    if days == 1:
        return "Yesterday"
    if days < 14:
        return f"{days}d ago"
    return format_date(dt, "%b %d, %Y")


def today_masthead() -> str:
    return datetime.now(timezone.utc).strftime("%A, %B %d, %Y").replace(" 0", " ")


templates.env.filters["format_date"] = format_date
templates.env.filters["relative_time"] = relative_time
templates.env.filters["render_md"] = render_markdown
templates.env.globals["today_masthead"] = today_masthead
