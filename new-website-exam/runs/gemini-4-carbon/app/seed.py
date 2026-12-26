import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.markdown_utils import extract_summary, slugify
from app.models import Article, Category


CATEGORY_METADATA: dict[str, dict[str, object]] = {
    "Investigative Report": {
        "tagline": "FOIA packets, lab sheets, and accountability reporting across Cedar County.",
        "description": (
            "Deep-dive public-interest investigations uncovered through county records requests, "
            "independent laboratory testing, and historic archive cross-checks."
        ),
        "icon_name": "search",
        "accent_color": "#9a3412",
        "display_order": 10,
    },
    "Town Council & Politics": {
        "tagline": "Late-night floor votes, zoning battles, and municipal governance.",
        "description": (
            "Complete coverage of Cedarbrook Town Hall, the Planning Board, tax abatement exhibits, "
            "and civic petitions shaping our riverfront future."
        ),
        "icon_name": "landmark",
        "accent_color": "#7c2d12",
        "display_order": 20,
    },
    "Business & Investigations": {
        "tagline": "Deed filings, timberland valuations, utility corridors, and local commerce.",
        "description": (
            "Tracking corporate land assembly, county assessor records, watershed rights, "
            "and the independent businesses anchoring Main and Water Streets."
        ),
        "icon_name": "briefcase",
        "accent_color": "#b45309",
        "display_order": 30,
    },
    "Civic & Transit": {
        "tagline": "Ferry schedules, fog protocols, harbor dry-dock logs, and public works.",
        "description": (
            "Essential dispatches from the Cedarbrook Marine Transit District, M/V Cedar Belle crossings "
            "to Pine Island, road weight advisories, and river conditions."
        ),
        "icon_name": "ship",
        "accent_color": "#1d4ed8",
        "display_order": 40,
    },
    "Community & Events": {
        "tagline": "Covered bridge traditions, volunteer crews, and valley gatherings.",
        "description": (
            "Neighbors, milestones, historical society restorations, and seasonal celebrations "
            "from the 1894 Alder Crossing Bridge to the firehouse."
        ),
        "icon_name": "flame",
        "accent_color": "#c2410c",
        "display_order": 50,
    },
    "Food & Culture": {
        "tagline": "Heritage starters, orchard cider presses, smokehouses, and local makers.",
        "description": (
            "Stories from Cedarbrook's bakers, growers, fishers, and storytellers keeping "
            "generations-old craft alive along Water Street."
        ),
        "icon_name": "wheat",
        "accent_color": "#a16207",
        "display_order": 60,
    },
    "Science & Education": {
        "tagline": "Balsam Hill stargazing, classroom restorations, and valley ecology.",
        "description": (
            "Dispatches from Cedarbrook High School labs, the 1964 brass observatory dome, "
            "hydrology studies, and youth discoveries."
        ),
        "icon_name": "telescope",
        "accent_color": "#4338ca",
        "display_order": 70,
    },
    "Outdoors & Living": {
        "tagline": "Trailhead conditions, foraging ethics, and Cedar River field guides.",
        "description": (
            "Weekend loops, windfall clearing reports, cutthroat creek crossings, and seasonal "
            "guides across Cedarbrook's municipal community forest."
        ),
        "icon_name": "trees",
        "accent_color": "#15803d",
        "display_order": 80,
    },
}

ARTICLE_ENRICHMENT: dict[str, dict[str, object]] = {
    "01_lantern_bridge_festival.md": {
        "location_tag": "1894 Alder Crossing Covered Bridge",
        "map_x": 47.0,
        "map_y": 52.0,
        "is_featured": True,
        "hours_ago": 6,
        "sparks_count": 48,
        "views_count": 412,
    },
    "02_mill_creek_water_investigation.md": {
        "location_tag": "Mill Creek & 1923 Halvorsen Tannery",
        "map_x": 64.0,
        "map_y": 44.0,
        "is_featured": True,
        "hours_ago": 3,
        "sparks_count": 94,
        "views_count": 738,
    },
    "03_harbor_bakery_sourdough.md": {
        "location_tag": "Water Street · Harbor Hearth Bakery",
        "map_x": 34.0,
        "map_y": 63.0,
        "is_featured": False,
        "hours_ago": 18,
        "sparks_count": 63,
        "views_count": 519,
    },
    "04_old_depot_zoning_battle.md": {
        "location_tag": "1912 Cedarbrook Union Rail Depot",
        "map_x": 41.0,
        "map_y": 68.0,
        "is_featured": True,
        "hours_ago": 11,
        "sparks_count": 77,
        "views_count": 605,
    },
    "05_high_school_observatory.md": {
        "location_tag": "Balsam Hill 1964 Brass Observatory",
        "map_x": 27.0,
        "map_y": 34.0,
        "is_featured": False,
        "hours_ago": 27,
        "sparks_count": 55,
        "views_count": 384,
    },
    "06_winter_ferry_schedule.md": {
        "location_tag": "Pine Island Ferry Channel",
        "map_x": 19.0,
        "map_y": 73.0,
        "is_featured": False,
        "hours_ago": 14,
        "sparks_count": 31,
        "views_count": 490,
    },
    "07_north_ridge_timber_deal.md": {
        "location_tag": "North Ridge Watershed & 230 kV Pass",
        "map_x": 79.0,
        "map_y": 23.0,
        "is_featured": True,
        "hours_ago": 5,
        "sparks_count": 88,
        "views_count": 682,
    },
    "08_maple_hollow_trail_guide.md": {
        "location_tag": "Maple Hollow Loop & Hawk Rock",
        "map_x": 57.0,
        "map_y": 27.0,
        "is_featured": False,
        "hours_ago": 36,
        "sparks_count": 44,
        "views_count": 347,
    },
}


def parse_seed_markdown(md_path: Path) -> dict[str, object]:
    raw = md_path.read_text(encoding="utf-8").strip()
    lines = raw.splitlines()

    title = md_path.stem.replace("_", " ").title()
    author = "Cedarbrook Editorial Desk"
    category_name = "Community & Events"
    is_premium = False
    image_url = None
    image_alt = None

    consumed_indices: set[int] = set()

    # 1. Extract H1 title
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("# "):
            title = stripped[2:].strip()
            consumed_indices.add(idx)
            break

    # 2. Extract italic byline: *By Author · Category [· Subscriber Exclusive]*
    for idx, line in enumerate(lines):
        if idx in consumed_indices:
            continue
        stripped = line.strip()
        if not stripped:
            continue
        m_byline = re.match(r"^\*(.+)\*$", stripped)
        if m_byline and "·" in m_byline.group(1):
            parts = [p.strip() for p in m_byline.group(1).split("·") if p.strip()]
            if parts:
                first = parts[0]
                if first.lower().startswith("by "):
                    author = first[3:].strip()
                else:
                    author = first
            if len(parts) >= 2:
                category_name = parts[1]
            for extra in parts[2:]:
                if "subscriber exclusive" in extra.lower() or "premium" in extra.lower():
                    is_premium = True
            consumed_indices.add(idx)
        break

    # 3. Extract lead hero image: ![alt](images/foo.jpg)
    for idx, line in enumerate(lines):
        if idx in consumed_indices:
            continue
        stripped = line.strip()
        if not stripped:
            continue
        m_img = re.match(r"^!\[(.*?)\]\((.*?)\)$", stripped)
        if m_img:
            image_alt = m_img.group(1).strip()
            img_target = m_img.group(2).strip()
            if img_target.startswith("images/"):
                image_url = f"/media/seed/{img_target.split('/', 1)[1]}"
            else:
                image_url = img_target
            consumed_indices.add(idx)
        break

    remaining_lines = [line for idx, line in enumerate(lines) if idx not in consumed_indices]
    body_markdown = "\n".join(remaining_lines).strip()
    summary = extract_summary(body_markdown, max_chars=250)

    return {
        "title": title,
        "author": author,
        "category_name": category_name,
        "is_premium": is_premium,
        "image_url": image_url,
        "image_alt": image_alt,
        "content": body_markdown,
        "summary": summary,
        "source_file": md_path.name,
    }


def get_or_create_category(db: Session, category_name: str) -> Category:
    clean_name = category_name.strip()
    cat_slug = slugify(clean_name)
    existing = db.scalar(
        select(Category).where((Category.slug == cat_slug) | (Category.name == clean_name))
    )
    if existing:
        return existing

    meta = CATEGORY_METADATA.get(clean_name, {})
    cat = Category(
        name=clean_name,
        slug=cat_slug,
        tagline=str(meta.get("tagline", f"Dispatches and reporting from the {clean_name} desk.")),
        description=str(
            meta.get(
                "description",
                f"Cedarbrook Lantern coverage, field notes, and valley dispatches filed under {clean_name}.",
            )
        ),
        icon_name=str(meta.get("icon_name", "newspaper")),
        accent_color=str(meta.get("accent_color", "#b85d19")),
        display_order=int(meta.get("display_order", 100)),
    )
    db.add(cat)
    db.flush()
    return cat


def ensure_unique_article_slug(db: Session, desired_title_or_slug: str, exclude_id: int | None = None) -> str:
    base_slug = slugify(desired_title_or_slug)[:290]
    candidate = base_slug
    counter = 2
    while True:
        stmt = select(Article).where(Article.slug == candidate)
        if exclude_id is not None:
            stmt = stmt.where(Article.id != exclude_id)
        if db.scalar(stmt) is None:
            return candidate
        candidate = f"{base_slug}-{counter}"
        counter += 1


def seed_from_directory(db: Session, seed_dir: Path | None = None) -> int:
    target_dir = seed_dir or Path(settings.seed_data_dir)
    if not target_dir.exists():
        print(f"Warning: Seed directory {target_dir} does not exist.")
        return 0

    # Ensure all canonical seed categories exist in display order
    for cat_name in CATEGORY_METADATA:
        get_or_create_category(db, cat_name)
    db.commit()

    md_files = sorted(target_dir.glob("*.md"))
    inserted = 0
    now = datetime.now(timezone.utc)

    for md_file in md_files:
        existing_article = db.scalar(select(Article).where(Article.source_file == md_file.name))
        if existing_article is not None:
            continue

        parsed = parse_seed_markdown(md_file)
        category = get_or_create_category(db, str(parsed["category_name"]))
        enrich = ARTICLE_ENRICHMENT.get(md_file.name, {})
        hours_ago = int(enrich.get("hours_ago", 12))
        published_at = now - timedelta(hours=hours_ago)

        article = Article(
            title=str(parsed["title"]),
            slug=ensure_unique_article_slug(db, str(parsed["title"])),
            summary=str(parsed["summary"]),
            content=str(parsed["content"]),
            author=str(parsed["author"]),
            category_id=category.id,
            image_url=parsed["image_url"] if isinstance(parsed["image_url"], str) else None,
            image_alt=parsed["image_alt"] if isinstance(parsed["image_alt"], str) else None,
            location_tag=str(enrich["location_tag"]) if "location_tag" in enrich else "Cedarbrook Valley",
            map_x=float(enrich["map_x"]) if "map_x" in enrich else 50.0,
            map_y=float(enrich["map_y"]) if "map_y" in enrich else 50.0,
            is_premium=bool(parsed["is_premium"]),
            is_featured=bool(enrich.get("is_featured", False)),
            is_published=True,
            created_via="seed",
            source_file=md_file.name,
            views_count=int(enrich.get("views_count", 120)),
            sparks_count=int(enrich.get("sparks_count", 18)),
            published_at=published_at,
        )
        db.add(article)
        inserted += 1

    db.commit()
    return inserted


def main() -> None:
    with SessionLocal() as db:
        count = seed_from_directory(db)
        total = len(db.scalars(select(Article)).all())
        print(f"Seed complete: {count} new article(s) added ({total} total articles in database).")


if __name__ == "__main__":
    main()
