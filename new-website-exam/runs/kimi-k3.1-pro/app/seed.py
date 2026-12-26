import shutil
from datetime import datetime, timezone
from pathlib import Path

from .cli import create_admin
from .config import MEDIA_ROOT, SEED_DIR
from .database import SessionLocal
from .models import Article, Category, User
from .services import plain_excerpt, slugify

STORIES = [
    ("01_lantern_bridge_festival.md", "Mara Callahan", "Community & Events", "The people, gatherings, and small moments that make Cedarbrook feel like home.", datetime(2026, 11, 3, 16, 0, tzinfo=timezone.utc), True),
    ("02_mill_creek_water_investigation.md", "Devon Ortiz", "Investigations", "Accountability reporting, public records, and the details behind the official story.", datetime(2026, 11, 4, 12, 0, tzinfo=timezone.utc), False),
    ("03_harbor_bakery_sourdough.md", "Clara Nguyen", "Food & Culture", "The kitchens, makers, memories, and traditions feeding our valley.", datetime(2026, 11, 2, 10, 0, tzinfo=timezone.utc), False),
    ("04_old_depot_zoning_battle.md", "Devon Ortiz", "Town Council", "Clear-eyed coverage of public decisions, civic meetings, and local power.", datetime(2026, 11, 5, 14, 0, tzinfo=timezone.utc), False),
    ("05_high_school_observatory.md", "Mara Callahan", "Science & Education", "Discovery in our classrooms, on our ridgelines, and beyond the night sky.", datetime(2026, 11, 1, 18, 0, tzinfo=timezone.utc), False),
    ("06_winter_ferry_schedule.md", "Samuel Cho", "Civic & Transit", "Essential routes, schedules, services, and ways to move around Cedarbrook.", datetime(2026, 10, 30, 9, 0, tzinfo=timezone.utc), False),
    ("07_north_ridge_timber_deal.md", "Devon Ortiz", "Business", "The local economy, land deals, work, and who stands to benefit.", datetime(2026, 11, 6, 11, 0, tzinfo=timezone.utc), False),
    ("08_maple_hollow_trail_guide.md", "Clara Nguyen", "Outdoors & Living", "Field notes and practical guides for a life lived close to the natural world.", datetime(2026, 10, 29, 15, 0, tzinfo=timezone.utc), False),
]


def parse_story(path: Path) -> dict:
    raw = path.read_text()
    lines = raw.splitlines()
    title = lines[0].removeprefix("# ").strip()
    image_line = next(line for line in lines if line.startswith("!["))
    alt = image_line.split("](", 1)[0][2:]
    relative_image = image_line.split("](", 1)[1].rstrip(")")
    body_lines = [line for line in lines[1:] if not line.startswith("*By ") and not line.startswith("![")]
    content = "\n".join(body_lines).strip()
    first_paragraph = next(part for part in content.split("\n\n") if part.strip() and not part.startswith("#"))
    return {
        "title": title,
        "slug": slugify(title),
        "content": content,
        "dek": plain_excerpt(first_paragraph, 240),
        "image_alt": alt,
        "relative_image": relative_image,
        "premium": "Subscriber Exclusive" in lines[2],
    }


def seed() -> None:
    MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
    db = SessionLocal()
    try:
        for filename, author, category_name, description, published_at, featured in STORIES:
            category = db.query(Category).filter(Category.name == category_name).first()
            if not category:
                category = Category(name=category_name, slug=slugify(category_name), description=description)
                db.add(category)
                db.flush()
            data = parse_story(SEED_DIR / filename)
            image_source = SEED_DIR / data.pop("relative_image")
            image_destination = MEDIA_ROOT / image_source.name
            shutil.copy2(image_source, image_destination)
            if db.query(Article).filter(Article.slug == data["slug"]).first():
                continue
            article = Article(
                **data,
                author=author,
                category=category,
                image_path=f"/media/{image_destination.name}",
                published_at=published_at,
                featured=featured,
            )
            db.add(article)
        db.commit()
    finally:
        db.close()
    db = SessionLocal()
    try:
        has_admin = db.query(User).filter(User.role == "admin").first() is not None
    finally:
        db.close()
    if not has_admin:
        create_admin("admin", "admin")
    print("Seeded Cedarbrook stories, sections, media, and the default administrator.")


if __name__ == "__main__":
    seed()
