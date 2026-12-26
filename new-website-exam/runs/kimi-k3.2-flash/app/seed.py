import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select

from app.categories import category_slug
from app.config import BASE_DIR, MEDIA_PATH, settings
from app.db import SessionLocal
from app.models import Article
from app.utils import slugify, unique_slug


def parse_seed_markdown(text: str) -> dict:
    lines = text.splitlines()
    title = "Untitled Dispatch"
    author = "Signal Staff"
    category = "Community & Events"
    image_rel = None
    image_alt = None
    body_start = 0

    for idx, raw in enumerate(lines):
        line = raw.strip()
        if line.startswith("# ") and title == "Untitled Dispatch":
            title = line[2:].strip()
            body_start = idx + 1
            continue
        if line.startswith("*By ") and line.endswith("*"):
            parts = [p.strip() for p in line.strip("*").removeprefix("By").split("·")]
            if parts and parts[0]:
                author = parts[0]
            cats = [p for p in parts[1:] if p.lower() != "subscriber exclusive"]
            if cats:
                category = " · ".join(cats)
            body_start = idx + 1
            continue
        img_match = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", line)
        if img_match and image_rel is None:
            image_alt = img_match.group(1)
            image_rel = img_match.group(2)
            body_start = idx + 1
            continue
        if body_start and line and not line.startswith("*") and not line.startswith("!"):
            break

    body = "\n".join(lines[body_start:]).strip()
    is_premium = "subscriber exclusive" in text.split("\n\n")[1].lower() if len(text.split("\n\n")) > 1 else False
    if "Subscriber Exclusive" in text[:400]:
        is_premium = True
    return {
        "title": title,
        "author": author,
        "category": category,
        "image_rel": image_rel,
        "image_alt": image_alt,
        "body": body,
        "is_premium": is_premium,
    }


def seed_articles() -> int:
    seed_dir = Path(settings.seed_dir)
    if not seed_dir.is_absolute():
        seed_dir = BASE_DIR / seed_dir
    if not seed_dir.exists():
        print(f"[seed] seed_data directory not found at {seed_dir}; skipping")
        return 0

    md_files = sorted(seed_dir.glob("*.md"))
    created = 0
    now = datetime.now(timezone.utc)
    db = SessionLocal()
    try:
        for idx, path in enumerate(md_files):
            exists = db.scalar(select(Article.id).where(Article.source_file == path.name))
            if exists:
                continue
            parsed = parse_seed_markdown(path.read_text(encoding="utf-8"))
            image_path = None
            if parsed["image_rel"]:
                src = (path.parent / parsed["image_rel"]).resolve()
                if src.exists():
                    dest_name = Path(parsed["image_rel"]).name
                    shutil.copy2(src, MEDIA_PATH / dest_name)
                    image_path = f"/media/{dest_name}"
            base_slug = slugify(re.sub(r"^\d+_", "", path.stem).replace("_", " "))
            existing_slug = db.scalar(select(Article.slug).where(Article.slug == base_slug))
            final_slug = unique_slug(db, base_slug) if existing_slug else base_slug
            published_at = now - timedelta(hours=idx * 4)
            article = Article(
                slug=final_slug,
                title=parsed["title"],
                subtitle=None,
                author=parsed["author"],
                category=parsed["category"],
                category_slug=category_slug(parsed["category"]),
                tags=[parsed["category"].split(" ")[0].lower(), "cedarbrook"],
                body_markdown=parsed["body"],
                image_path=image_path,
                image_alt=parsed["image_alt"] or parsed["title"],
                is_premium=parsed["is_premium"],
                is_published=True,
                source_file=path.name,
                created_at=published_at,
                updated_at=published_at,
                published_at=published_at,
            )
            db.add(article)
            created += 1
        db.commit()
    finally:
        db.close()
    print(f"[seed] inserted {created} new articles ({len(md_files)} seed files present)")
    return created


if __name__ == "__main__":
    seed_articles()
