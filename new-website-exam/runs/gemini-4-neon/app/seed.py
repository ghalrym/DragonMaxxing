import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.markdown_utils import estimate_reading_time, extract_summary, slugify
from app.models import Article, Category, User

CATEGORY_METADATA: dict[str, tuple[str, str, int]] = {
    "Community & Events": (
        "Festival dispatches, town traditions, volunteer drives, and valley gatherings.",
        "#B45309",
        1,
    ),
    "Investigative Report": (
        "Deep public-records journalism, environmental testing, and accountability reporting.",
        "#991B1B",
        2,
    ),
    "Town Council & Politics": (
        "Zoning debates, planning board votes, municipal budgets, and civic power.",
        "#1E3A5F",
        3,
    ),
    "Business & Investigations": (
        "Follow-the-money land records, local enterprise, and regional development.",
        "#7C2D12",
        4,
    ),
    "Food & Culture": (
        "Sourdough starters, harbor kitchens, artisan makers, and Cedarbrook heritage.",
        "#92400E",
        5,
    ),
    "Science & Education": (
        "School labs, night skies above Balsam Hill, and valley natural history.",
        "#1D4ED8",
        6,
    ),
    "Civic & Transit": (
        "Ferry schedules, bridge maintenance, weather advisories, and public utilities.",
        "#0F766E",
        7,
    ),
    "Outdoors & Living": (
        "Trail guides, foraging ethics, river bends, and Pacific Northwest living.",
        "#166534",
        8,
    ),
}


def parse_seed_markdown(md_path: Path) -> dict:
    raw = md_path.read_text(encoding="utf-8").strip()
    lines = raw.splitlines()

    title = md_path.stem.replace("_", " ").title()
    author = "Cedarbrook Lantern Staff"
    category_name = "Community & Events"
    is_premium = False
    image_filename: str | None = None
    image_caption: str | None = None

    body_start_idx = 0
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if idx == 0 and stripped.startswith("# "):
            title = stripped[2:].strip()
            body_start_idx = idx + 1
            continue
        if stripped.startswith("*By ") and stripped.endswith("*"):
            meta_inner = stripped.strip("*").strip()
            parts = [p.strip() for p in meta_inner.split("·")]
            if parts and parts[0].lower().startswith("by "):
                author = parts[0][3:].strip()
            if len(parts) >= 2:
                category_name = parts[1].strip()
            if any("exclusive" in p.lower() or "premium" in p.lower() for p in parts[2:]):
                is_premium = True
            body_start_idx = idx + 1
            continue
        img_match = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", stripped)
        if img_match and image_filename is None:
            image_caption = img_match.group(1).strip()
            rel_img = img_match.group(2).strip()
            image_filename = Path(rel_img).name
            body_start_idx = idx + 1
            continue
        if stripped:
            break

    body_md = "\n".join(lines[body_start_idx:]).strip()
    summary = extract_summary(body_md, max_chars=260)

    return {
        "title": title,
        "slug": slugify(title),
        "author_name": author,
        "category_name": category_name,
        "is_premium": is_premium,
        "image_filename": image_filename,
        "image_caption": image_caption,
        "summary": summary,
        "content": body_md,
        "reading_time_minutes": estimate_reading_time(body_md),
    }


def copy_seed_images(seed_dir: Path, uploads_dir: Path) -> int:
    images_dir = seed_dir / "images"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    copied = 0
    if not images_dir.exists():
        return copied
    for src in sorted(images_dir.iterdir()):
        if src.is_file():
            dst = uploads_dir / src.name
            if not dst.exists():
                shutil.copy2(src, dst)
                copied += 1
    return copied


def seed_database(
    db: Session,
    seed_dir: Path | None = None,
    uploads_dir: Path | None = None,
) -> dict[str, int]:
    s_dir = seed_dir or settings.SEED_DATA_DIR
    u_dir = uploads_dir or settings.UPLOADS_DIR

    copied_images = copy_seed_images(s_dir, u_dir)
    if not s_dir.exists():
        return {"categories_created": 0, "articles_created": 0, "images_copied": copied_images}

    md_files = sorted(s_dir.glob("*.md"))
    admin_user = db.scalar(select(User).where(User.is_admin.is_(True)))

    categories_created = 0
    articles_created = 0
    now = datetime.now(timezone.utc)

    for index, md_file in enumerate(md_files):
        parsed = parse_seed_markdown(md_file)
        cat_name = parsed["category_name"]
        cat_slug = slugify(cat_name)

        category = db.scalar(select(Category).where(Category.slug == cat_slug))
        if category is None:
            desc, accent, order = CATEGORY_METADATA.get(
                cat_name,
                (f"Reporting and community stories in {cat_name}.", "#1B3B2B", 50 + index),
            )
            category = Category(
                name=cat_name,
                slug=cat_slug,
                description=desc,
                accent_color=accent,
                display_order=order,
            )
            db.add(category)
            db.flush()
            categories_created += 1

        existing = db.scalar(select(Article).where(Article.slug == parsed["slug"]))
        if existing is not None:
            continue

        image_url = f"/uploads/{parsed['image_filename']}" if parsed["image_filename"] else None
        # Stagger publication timestamps across recent days; highlight the lantern festival & investigations
        hours_ago = (len(md_files) - index) * 9
        published_at = now - timedelta(hours=hours_ago)
        is_featured = index in (0, 1)

        article = Article(
            title=parsed["title"],
            slug=parsed["slug"],
            summary=parsed["summary"],
            content=parsed["content"],
            author_name=parsed["author_name"],
            image_url=image_url,
            image_caption=parsed["image_caption"],
            is_premium=parsed["is_premium"],
            is_featured=is_featured,
            reading_time_minutes=parsed["reading_time_minutes"],
            views_count=120 + (len(md_files) - index) * 37,
            category_id=category.id,
            created_by_id=admin_user.id if admin_user else None,
            published_at=published_at,
            updated_at=published_at,
        )
        db.add(article)
        articles_created += 1

    db.commit()
    return {
        "categories_created": categories_created,
        "articles_created": articles_created,
        "images_copied": copied_images,
    }


def run_seed() -> dict[str, int]:
    with SessionLocal() as db:
        return seed_database(db)
