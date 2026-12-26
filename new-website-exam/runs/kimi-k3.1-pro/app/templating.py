from datetime import datetime

from fastapi.templating import Jinja2Templates

from .config import BASE_DIR, MCP_ENDPOINT, SITE_NAME, SITE_URL
from .models import Category
from .services import plain_excerpt, render_markdown


templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))
templates.env.filters["markdown"] = render_markdown
templates.env.filters["excerpt"] = plain_excerpt
templates.env.globals.update(site_name=SITE_NAME, site_url=SITE_URL, mcp_endpoint=MCP_ENDPOINT)


def date_filter(value: datetime, fmt: str = "%B %-d, %Y") -> str:
    return value.strftime(fmt)


templates.env.filters["date"] = date_filter


def navigation(db):
    return db.query(Category).order_by(Category.name).all()
