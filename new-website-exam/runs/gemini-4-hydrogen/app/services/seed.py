from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import shutil
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Article, User
from app.schemas import ArticleCreate
from app.services.articles import create_article_record, get_or_create_category
from app.services.markdown_utils import extract_summary, slugify

CATEGORY_DESCRIPTIONS = {
    "Community & Events": "Neighborhood gatherings, festivals, heritage projects, and civic milestones across Cedarbrook.",
    "Investigative Report": "Deep-dive public-records reporting and watchdog investigations into the Cedar River Valley.",
    "Food & Culture": "Local bakeries, markets, artisans, and the culinary traditions that bind the town together.",
    "Town Council & Politics": "Planning Board votes, Town Council hearings, municipal budgets, and land-use battles.",
    "Science & Education": "Schools, observatories, watershed ecology, and local STEM initiatives.",
    "Civic & Transit": "Ferry timetables, road updates, harbor operations, and essential public services.",
    "Business & Investigations": "Regional land deals, timber economics, infrastructure filings, and corporate accountability.",
    "Outdoors & Living": "Trail guides, river recreation, foraging notes, and field dispatches from the surrounding ridges.",
}


def parse_seed_markdown(md_path: Path) -> dict:
    """Parse a seed markdown file into structured article fields."""
    raw = md_path.read_text(encoding="utf-8").strip()
    lines = raw.splitlines()

    title = md_path.stem.replace("_", " ").title()
    author_name = "Cedarbrook Staff"
    category_name = "Community & Events"
    is_premium = False
    image_filename = None
    image_caption = None

    body_start_idx = 0

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if idx == 0 and stripped.startswith("# "):
            title = stripped[2:].strip()
            body_start_idx = idx + 1
            continue
        if stripped.startswith("*By ") and stripped.endswith("*"):
            meta = stripped.strip("*").strip()
            parts = [p.strip() for p in meta.split("·")]
            if parts and parts[0].startswith("By "):
                author_name = parts[0][3:].strip()
            if len(parts) >= 2:
                category_name = parts[1].strip()
            if any("subscriber exclusive" in p.lower() or "premium" in p.lower() for p in parts[2:]):
                is_premium = True
            body_start_idx = idx + 1
            continue
        img_match = re.match(r"^!\[(.*?)\]\((.*?)\)$", stripped)
        if img_match and image_filename is None:
            image_caption = img_match.group(1).strip()
            img_rel = img_match.group(2).strip()
            image_filename = Path(img_rel).name
            body_start_idx = idx + 1
            break
        if stripped and not stripped.startswith("*") and not stripped.startswith("#"):
            break

    body = "\n".join(lines[body_start_idx:]).strip()
    return {
        "title": title,
        "slug": slugify(title),
        "author_name": author_name,
        "category": category_name,
        "is_premium": is_premium,
        "image_filename": image_filename,
        "image_caption": image_caption,
        "content": body,
    }


def seed_database(db: Session, force: bool = False) -> int:
    """Seed database from seed_data markdown and image files. Returns number of seeded articles."""
    settings = get_settings()
    seed_dir = settings.seed_data_dir
    if not seed_dir.exists():
        return 0

    existing_count = db.scalar(select(func.count(Article.id))) or 0
    if existing_count > 0 and not force:
        # Ensure seed images are copied even on container rebuilds
        _copy_seed_images(seed_dir, settings.media_dir)
        return 0

    _copy_seed_images(seed_dir, settings.media_dir)

    admin_user = db.scalar(select(User).where(User.is_admin.is_(True)))
    md_files = sorted(seed_dir.glob("*.md"))
    created = 0

    base_time = datetime.now(timezone.utc) - timedelta(hours=len(md_files) * 4)

    for idx, md_path in enumerate(md_files):
        parsed = parse_seed_markdown(md_path)
        if db.scalar(select(Article.id).where(Article.slug == parsed["slug"])) is not None:
            continue

        cat_name = parsed["category"]
        get_or_create_category(
            db,
            cat_name,
            description=CATEGORY_DESCRIPTIONS.get(cat_name),
        )

        image_url = f"/media/seed/{parsed['image_filename']}" if parsed["image_filename"] else None
        # Feature the Mill Creek investigation (or first two stories) for a rich front page
        is_featured = md_path.name.startswith("02_") or md_path.name.startswith("01_")

        payload = ArticleCreate(
            title=parsed["title"],
            slug=parsed["slug"],
            content=parsed["content"],
            summary=extract_summary(parsed["content"]),
            author_name=parsed["author_name"],
            category=cat_name,
            image_url=image_url,
            image_caption=parsed["image_caption"],
            is_premium=parsed["is_premium"],
            is_published=True,
            is_featured=is_featured,
        )
        pub_time = base_time + timedelta(hours=idx * 4)
        create_article_record(db, payload, created_by=admin_user, published_at=pub_time)
        created += 1

    return created


def _copy_seed_images(seed_dir: Path, media_dir: Path) -> None:
    src_images = seed_dir / "images"
    if not src_images.exists():
        return
    dest_images = media_dir / "seed"
    dest_images.mkdir(parents=True, exist_ok=True)
    for img in src_images.iterdir():
        if img.is_file():
            target = dest_images / img.name
            if not target.exists():
                shutil.copy2(img, target)
