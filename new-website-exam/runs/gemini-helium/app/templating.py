from pathlib import Path
from fastapi.templating import Jinja2Templates

from app.config import get_settings
from app.utils import format_date, format_relative, get_live_desk_status

settings = get_settings()
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
templates.env.filters["format_date"] = format_date
templates.env.filters["format_relative"] = format_relative
templates.env.globals["site_name"] = settings.SITE_NAME
templates.env.globals["site_tagline"] = settings.SITE_TAGLINE
templates.env.globals["live_desk_status"] = get_live_desk_status
