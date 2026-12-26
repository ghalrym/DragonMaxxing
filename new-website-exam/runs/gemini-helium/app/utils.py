import math
import re
from datetime import datetime, timezone
from pathlib import Path
import uuid

import markdown
import nh3
from slugify import slugify as _slugify
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Article, Category

settings = get_settings()

ALLOWED_TAGS = {
    "p", "br", "hr",
    "h1", "h2", "h3", "h4", "h5", "h6",
    "strong", "em", "b", "i", "u", "s", "code", "pre", "blockquote",
    "ul", "ol", "li",
    "table", "thead", "tbody", "tr", "th", "td",
    "a", "img", "figure", "figcaption", "span", "div",
}

ALLOWED_ATTRIBUTES = {
    "a": {"href", "title"},
    "img": {"src", "alt", "title", "loading"},
    "th": {"align"},
    "td": {"align"},
    "code": {"class"},
    "div": {"class"},
    "span": {"class"},
}

ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


def make_slug(text: str, max_length: int = 160) -> str:
    slug = _slugify(text or "article", max_length=max_length)
    return slug or f"item-{uuid.uuid4().hex[:8]}"


def ensure_unique_article_slug(db: Session, base_slug: str, exclude_id: int | None = None) -> str:
    slug = make_slug(base_slug)
    candidate = slug
    counter = 2
    while True:
        stmt = select(Article.id).where(Article.slug == candidate)
        if exclude_id is not None:
            stmt = stmt.where(Article.id != exclude_id)
        if db.scalar(stmt) is None:
            return candidate
        candidate = f"{slug}-{counter}"
        counter += 1


def ensure_unique_category_slug(db: Session, base_slug: str, exclude_id: int | None = None) -> str:
    slug = make_slug(base_slug, max_length=75)
    candidate = slug
    counter = 2
    while True:
        stmt = select(Category.id).where(Category.slug == candidate)
        if exclude_id is not None:
            stmt = stmt.where(Category.id != exclude_id)
        if db.scalar(stmt) is None:
            return candidate
        candidate = f"{slug}-{counter}"
        counter += 1


def estimate_reading_time(md_text: str) -> int:
    plain = re.sub(r"[#*_`>|!\[\]()-]", " ", md_text or "")
    words = len(plain.split())
    return max(1, math.ceil(words / 210))


def build_excerpt(md_text: str, max_chars: int = 240) -> str:
    # Grab the first meaningful prose paragraph
    blocks = [b.strip() for b in re.split(r"\n\s*\n", md_text or "") if b.strip()]
    chosen = ""
    for block in blocks:
        if block.startswith(("#", "![", "|", ">", "-", "*", "1.")):
            continue
        chosen = block
        break
    if not chosen:
        chosen = md_text or ""
    # Strip markdown formatting
    plain = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", chosen)
    plain = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", plain)
    plain = re.sub(r"[#*_`>]", "", plain)
    plain = re.sub(r"\s+", " ", plain).strip()
    if len(plain) <= max_chars:
        return plain
    truncated = plain[:max_chars].rsplit(" ", 1)[0].rstrip(".,;:")
    return truncated + "…"


def render_markdown(md_text: str) -> str:
    raw_html = markdown.markdown(
        md_text or "",
        extensions=["tables", "fenced_code", "sane_lists"],
        output_format="html5",
    )
    cleaned = nh3.clean(
        raw_html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        url_schemes={"http", "https", "mailto"},
        link_rel="noopener noreferrer",
    )
    return cleaned


def build_teaser_html(md_text: str) -> str:
    """Return a safe, enticing first-paragraph preview for gated premium articles."""
    blocks = [b.strip() for b in re.split(r"\n\s*\n", md_text or "") if b.strip()]
    preview_blocks: list[str] = []
    for block in blocks:
        if block.startswith(("#", "![")):
            continue
        preview_blocks.append(block)
        if len(preview_blocks) >= 1:
            break
    if not preview_blocks:
        return f"<p>{nh3.clean(build_excerpt(md_text, 220), tags=set())}</p>"
    return render_markdown("\n\n".join(preview_blocks))


def format_date(dt: datetime | None, fmt: str = "%b %d, %Y") -> str:
    if not dt:
        return "Draft"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.strftime(fmt)


def format_relative(dt: datetime | None) -> str:
    if not dt:
        return "Never"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    diff = datetime.now(timezone.utc) - dt
    secs = int(diff.total_seconds())
    if secs < 60:
        return "just now"
    if secs < 3600:
        mins = secs // 60
        return f"{mins}m ago"
    if secs < 86400:
        hrs = secs // 3600
        return f"{hrs}h ago"
    days = secs // 86400
    if days < 14:
        return f"{days}d ago"
    return dt.strftime("%b %d, %Y")


def safe_redirect_target(target: str | None, default: str = "/") -> str:
    if not target:
        return default
    if target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return default


def validate_upload_extension(filename: str) -> str | None:
    ext = Path(filename or "").suffix.lower()
    if ext in ALLOWED_IMAGE_EXTS:
        return ext
    return None


def list_available_media() -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    for folder, prefix, label in [
        (settings.uploads_dir, "/media/uploads", "Uploaded"),
        (settings.seed_images_dest, "/media/seed", "Library"),
    ]:
        if folder.exists():
            for p in sorted(folder.iterdir()):
                if p.is_file() and p.suffix.lower() in ALLOWED_IMAGE_EXTS:
                    items.append({
                        "filename": p.name,
                        "url": f"{prefix}/{p.name}",
                        "source": label,
                    })
    return items


def get_live_desk_status() -> dict[str, str]:
    """Playful Cedarbrook live wire telemetry grounded in the town's stories."""
    return {
        "edition": "Vol. 48 · Autumn–Winter Wire",
        "ferry": "M/V Cedar Belle: On Time",
        "observatory": "Observatory Lantern: GREEN (Fri 8 PM)",
        "river": "Cedar River: 4.1 ft · Clear",
        "bakery": "Harbor Hearth: 1978 Starter Active",
    }
