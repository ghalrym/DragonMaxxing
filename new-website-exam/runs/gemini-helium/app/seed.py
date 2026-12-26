import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select

from app.config import get_settings
from app.database import SessionLocal
from app.models import Article, Category, User
from app.utils import build_excerpt, estimate_reading_time

settings = get_settings()

CATEGORY_SPECS = [
    {
        "slug": "investigations",
        "name": "Investigations",
        "description": "Public-records deep dives, environmental monitoring, and following the paper trail across the Cedar Valley.",
        "accent_color": "#A93F31",
        "sort_order": 1,
    },
    {
        "slug": "town-council",
        "name": "Town Council",
        "description": "Zoning battles, public budgets, and the late-night hearings that decide Cedarbrook's future.",
        "accent_color": "#264653",
        "sort_order": 2,
    },
    {
        "slug": "community",
        "name": "Community",
        "description": "Festivals, bridge restorations, volunteer crews, and the neighbors keeping Cedarbrook glowing.",
        "accent_color": "#C46D0F",
        "sort_order": 3,
    },
    {
        "slug": "food-culture",
        "name": "Food & Culture",
        "description": "Harbor bakeries, heirloom recipes, folk musicians, and the stories served warm along Water Street.",
        "accent_color": "#8C4A2F",
        "sort_order": 4,
    },
    {
        "slug": "science-education",
        "name": "Science & Education",
        "description": "Hilltop observatories, student machinists, river ecology, and curiosity in action.",
        "accent_color": "#2F5278",
        "sort_order": 5,
    },
    {
        "slug": "civic-transit",
        "name": "Civic & Transit",
        "description": "Ferry schedules, fog protocols, road work, and the nuts and bolts of valley life.",
        "accent_color": "#38665A",
        "sort_order": 6,
    },
    {
        "slug": "outdoors",
        "name": "Outdoors",
        "description": "Trail guides, cedar ridges, river crossings, and seasonal field notes from the surrounding forest.",
        "accent_color": "#1E4D3B",
        "sort_order": 7,
    },
]

# Explicit curated metadata mapping per seed filename so every story lands cleanly
ARTICLE_OVERRIDES = {
    "01_lantern_bridge_festival.md": {
        "slug": "lantern-walk-returns-cedarbrook-covered-bridge",
        "category_slug": "community",
        "is_featured": True,
        "days_ago": 0,
        "hours_ago": 2,
    },
    "02_mill_creek_water_investigation.md": {
        "slug": "mill-creek-runoff-readings-investigation",
        "category_slug": "investigations",
        "is_featured": True,
        "days_ago": 1,
        "hours_ago": 4,
    },
    "03_harbor_bakery_sourdough.md": {
        "slug": "harbor-bakery-1978-flood-sourdough-starter",
        "category_slug": "food-culture",
        "is_featured": False,
        "days_ago": 2,
        "hours_ago": 1,
    },
    "04_old_depot_zoning_battle.md": {
        "slug": "planning-board-vote-1912-union-rail-depot",
        "category_slug": "town-council",
        "is_featured": True,
        "days_ago": 3,
        "hours_ago": 3,
    },
    "05_high_school_observatory.md": {
        "slug": "cedarbrook-high-restores-1964-brass-observatory",
        "category_slug": "science-education",
        "is_featured": False,
        "days_ago": 4,
        "hours_ago": 5,
    },
    "06_winter_ferry_schedule.md": {
        "slug": "winter-ferry-schedule-cedarbrook-pine-island",
        "category_slug": "civic-transit",
        "is_featured": False,
        "days_ago": 5,
        "hours_ago": 2,
    },
    "07_north_ridge_timber_deal.md": {
        "slug": "shell-llc-north-ridge-640-acres-investigation",
        "category_slug": "investigations",
        "is_featured": True,
        "days_ago": 6,
        "hours_ago": 6,
    },
    "08_maple_hollow_trail_guide.md": {
        "slug": "autumn-field-guide-maple-hollow-loop",
        "category_slug": "outdoors",
        "is_featured": False,
        "days_ago": 7,
        "hours_ago": 1,
    },
}


def parse_seed_markdown(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8").strip()
    lines = raw.splitlines()

    title = path.stem.replace("_", " ").title()
    author = "Cedarbrook Lantern Staff"
    is_premium = False
    cover_image_url = None
    cover_image_caption = None
    body_start = 0

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("# ") and body_start == 0:
            title = stripped[2:].strip()
            body_start = idx + 1
            continue
        if stripped.startswith("*") and stripped.endswith("*") and "By " in stripped:
            meta = stripped.strip("*").strip()
            parts = [p.strip() for p in meta.split("·")]
            if parts and parts[0].lower().startswith("by "):
                author = parts[0][3:].strip()
            if any("subscriber exclusive" in p.lower() or "premium" in p.lower() for p in parts):
                is_premium = True
            body_start = idx + 1
            continue
        img_match = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", stripped)
        if img_match and cover_image_url is None:
            cover_image_caption = img_match.group(1).strip() or None
            img_path = img_match.group(2).strip()
            img_filename = Path(img_path).name
            cover_image_url = f"/media/seed/{img_filename}"
            body_start = idx + 1
            continue
        break

    body_markdown = "\n".join(lines[body_start:]).strip()
    # Replace any remaining relative images/... links inside body
    body_markdown = re.sub(
        r"\(images/([^)]+)\)",
        r"(/media/seed/\1)",
        body_markdown,
    )

    return {
        "title": title,
        "author": author,
        "is_premium": is_premium,
        "cover_image_url": cover_image_url,
        "cover_image_caption": cover_image_caption,
        "body_markdown": body_markdown,
    }


def sync_seed_images() -> int:
    src_dir = settings.SEED_DATA_DIR / "images"
    dest_dir = settings.seed_images_dest
    dest_dir.mkdir(parents=True, exist_ok=True)
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)

    copied = 0
    if src_dir.exists():
        for img in src_dir.iterdir():
            if img.is_file():
                target = dest_dir / img.name
                if not target.exists() or target.stat().st_size != img.stat().st_size:
                    shutil.copy2(img, target)
                    copied += 1
    return copied


def run_seed() -> None:
    copied = sync_seed_images()
    print(f"Synced {copied} new seed images to {settings.seed_images_dest}.")

    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        admin_user = db.scalar(select(User).where(User.is_admin.is_(True)))
        categories_by_slug: dict[str, Category] = {}

        for spec in CATEGORY_SPECS:
            cat = db.scalar(select(Category).where(Category.slug == spec["slug"]))
            if not cat:
                cat = Category(**spec)
                db.add(cat)
                db.flush()
            categories_by_slug[cat.slug] = cat

        seed_files = sorted(settings.SEED_DATA_DIR.glob("*.md"))
        created_count = 0
        skipped_count = 0

        for md_file in seed_files:
            override = ARTICLE_OVERRIDES.get(md_file.name, {})
            parsed = parse_seed_markdown(md_file)
            slug = override.get("slug") or md_file.stem.replace("_", "-")

            existing = db.scalar(select(Article).where(Article.slug == slug))
            if existing:
                skipped_count += 1
                continue

            cat_slug = override.get("category_slug", "community")
            category = categories_by_slug.get(cat_slug) or next(iter(categories_by_slug.values()))
            published_at = now - timedelta(
                days=override.get("days_ago", 1),
                hours=override.get("hours_ago", 0),
            )
            summary = build_excerpt(parsed["body_markdown"], max_chars=230)

            article = Article(
                slug=slug,
                title=parsed["title"],
                summary=summary,
                body_markdown=parsed["body_markdown"],
                author=parsed["author"],
                category_id=category.id,
                cover_image_url=parsed["cover_image_url"],
                cover_image_caption=parsed["cover_image_caption"],
                is_premium=parsed["is_premium"],
                is_published=True,
                is_featured=override.get("is_featured", False),
                created_via_mcp=False,
                reading_time_minutes=estimate_reading_time(parsed["body_markdown"]),
                published_at=published_at,
                author_user_id=admin_user.id if admin_user else None,
            )
            db.add(article)
            created_count += 1

        db.commit()
        print(
            f"Seed complete: {len(categories_by_slug)} categories ensured, "
            f"{created_count} articles created, {skipped_count} already present."
        )


if __name__ == "__main__":
    run_seed()
