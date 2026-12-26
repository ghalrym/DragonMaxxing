import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.articles import excerpt_from_body, slugify
from app.config import settings
from app.models import Article, Category

CATEGORY_MAP = {
    "Community & Events": ("community-events", "Lanterns, festivals, and the town square."),
    "Investigative Report": ("investigations", "Records, runoff, and what the packet left out."),
    "Food & Culture": ("food-culture", "Bakeries, kitchens, and Cedarbrook tables."),
    "Town Council & Politics": ("town-council", "Votes, hearings, and the depot fight."),
    "Science & Education": ("science-education", "Classrooms, telescopes, and Friday skies."),
    "Civic & Transit": ("civic-transit", "Ferries, fares, and fog on the channel."),
    "Business & Investigations": ("business", "Deeds, ridge land, and who is buying."),
    "Outdoors & Living": ("outdoors", "Trails, overlooks, and the river bend."),
}

BYLINE_RE = re.compile(
    r"^\*By\s+(?P<author>.+?)\s+·\s+(?P<category>.+?)(?:\s+·\s+Subscriber Exclusive)?\*$"
)
IMAGE_RE = re.compile(r"^!\[(?P<alt>.*?)\]\((?P<src>.*?)\)$")


def parse_article(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    title = lines[0].lstrip("# ").strip()
    author = "Staff"
    category_name = "Community & Events"
    premium = False
    image_src = None
    image_alt = None
    body_start = 1

    for index, line in enumerate(lines[1:], start=1):
        stripped = line.strip()
        if not stripped:
            continue
        byline = BYLINE_RE.match(stripped)
        if byline:
            author = byline.group("author").strip()
            category_name = byline.group("category").strip()
            premium = "Subscriber Exclusive" in stripped
            continue
        image = IMAGE_RE.match(stripped)
        if image:
            image_src = image.group("src")
            image_alt = image.group("alt")
            body_start = index + 1
            break
        body_start = index
        break

    body = "\n".join(lines[body_start:]).strip()
    return {
        "title": title,
        "author": author,
        "category_name": category_name,
        "premium": premium,
        "image_src": image_src,
        "image_alt": image_alt,
        "body": body,
        "source": path.name,
    }


def ensure_categories(db: Session) -> dict[str, Category]:
    by_name: dict[str, Category] = {}
    for name, (slug, note) in CATEGORY_MAP.items():
        category = db.query(Category).filter(Category.slug == slug).one_or_none()
        if category is None:
            category = Category(slug=slug, name=name, desk_note=note)
            db.add(category)
            db.flush()
        by_name[name] = category
    db.commit()
    return by_name


def copy_seed_images() -> None:
    seed_images = Path(settings.seed_dir) / "images"
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    if not seed_images.exists():
        return
    for image in seed_images.iterdir():
        if image.is_file():
            shutil.copy2(image, upload_dir / image.name)


def seed_articles(db: Session) -> None:
    ensure_categories(db)
    copy_seed_images()
    if db.query(Article).count() > 0:
        return

    categories = {c.name: c for c in db.query(Category).all()}
    seed_dir = Path(settings.seed_dir)
    files = sorted(seed_dir.glob("*.md"))
    base_time = datetime(2026, 11, 2, 8, 0, tzinfo=timezone.utc)

    for offset, path in enumerate(files):
        parsed = parse_article(path)
        category = categories.get(parsed["category_name"])
        if category is None:
            slug = slugify(parsed["category_name"])
            category = Category(slug=slug, name=parsed["category_name"], desk_note="")
            db.add(category)
            db.flush()
            categories[parsed["category_name"]] = category

        image_path = None
        if parsed["image_src"]:
            image_path = Path(parsed["image_src"]).name

        article = Article(
            slug=slugify(parsed["title"])[:180],
            title=parsed["title"],
            author=parsed["author"],
            excerpt=excerpt_from_body(parsed["body"]),
            body_markdown=parsed["body"],
            image_path=image_path,
            image_alt=parsed["image_alt"],
            is_premium=parsed["premium"],
            published_at=base_time + timedelta(days=offset, hours=offset),
            category=category,
        )
        db.add(article)
    db.commit()
