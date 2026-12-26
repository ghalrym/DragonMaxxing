from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Article
from app.utils import slugify

CHANNEL_PRESETS: dict[str, dict] = {
    "community-events": {
        "label": "Community & Events",
        "freq": "88.1",
        "accent": "#d9772b",
        "icon": "lantern",
        "blurb": "Lantern walks, firehouse suppers, and the people who show up for Cedarbrook.",
    },
    "investigative-report": {
        "label": "Investigative Report",
        "freq": "88.7",
        "accent": "#c8432b",
        "icon": "compass",
        "blurb": "Public-records digs, raw lab sheets, and the memos that miss the council packet.",
    },
    "food-culture": {
        "label": "Food & Culture",
        "freq": "89.3",
        "accent": "#b45309",
        "icon": "wheat",
        "blurb": "1978 sourdough starters, harbor smokehouses, and recipes passed across counters.",
    },
    "town-council-politics": {
        "label": "Town Council & Politics",
        "freq": "90.1",
        "accent": "#6d4aff",
        "icon": "column",
        "blurb": "Midnight votes, zoning fights, and Exhibit C clauses read after the room thins out.",
    },
    "science-education": {
        "label": "Science & Education",
        "freq": "91.3",
        "accent": "#1d7a8c",
        "icon": "telescope",
        "blurb": "Brass refractors on Balsam Hill, classroom inventions, and Friday-night stargazing.",
    },
    "civic-transit": {
        "label": "Civic & Transit",
        "freq": "92.5",
        "accent": "#2f5f98",
        "icon": "ferry",
        "blurb": "Ferry timetables, fog protocols, road crews, and getting across the channel.",
    },
    "business-investigations": {
        "label": "Business & Investigations",
        "freq": "94.7",
        "accent": "#3d7a52",
        "icon": "pine",
        "blurb": "Shell LLCs, timber deeds, substation corridors, and who owns the ridgeline.",
    },
    "outdoors-living": {
        "label": "Outdoors & Living",
        "freq": "96.1",
        "accent": "#7a8f2e",
        "icon": "trail",
        "blurb": "Nurse-log footbridges, chanterelle etiquette, and fog-laced ridge trails.",
    },
}

FALLBACK_ACCENTS = ["#c8432b", "#2f5f98", "#3d7a52", "#b45309", "#6d4aff", "#1d7a8c"]
FALLBACK_ICONS = ["signal", "lantern", "compass", "pine", "telescope"]


def category_slug(name: str) -> str:
    return slugify(name)


def channel_info(slug: str, name: str | None = None) -> dict:
    if slug in CHANNEL_PRESETS:
        info = dict(CHANNEL_PRESETS[slug])
    else:
        idx = sum(ord(c) for c in slug)
        info = {
            "label": name or slug.replace("-", " ").title(),
            "freq": f"{88 + (idx % 20)}.{idx % 9}",
            "accent": FALLBACK_ACCENTS[idx % len(FALLBACK_ACCENTS)],
            "icon": FALLBACK_ICONS[idx % len(FALLBACK_ICONS)],
            "blurb": f"Dispatches filed under {name or slug.replace('-', ' ').title()} from the Cedarbrook newsroom.",
        }
    info["slug"] = slug
    return info


def get_channels(db: Session, include_empty_presets: bool = True) -> list[dict]:
    rows = db.execute(
        select(Article.category_slug, func.max(Article.category), func.count(Article.id))
        .where(Article.is_published.is_(True))
        .group_by(Article.category_slug)
    ).all()
    counts = {r[0]: r[2] for r in rows}
    names = {r[0]: r[1] for r in rows}
    slugs: list[str] = []
    for slug in CHANNEL_PRESETS:
        if include_empty_presets or counts.get(slug):
            slugs.append(slug)
    for slug in sorted(counts):
        if slug not in slugs:
            slugs.append(slug)
    channels = []
    for slug in slugs:
        info = channel_info(slug, names.get(slug))
        info["count"] = counts.get(slug, 0)
        channels.append(info)
    return channels


def category_datalist(db: Session) -> list[str]:
    cats = set(db.scalars(select(Article.category).distinct()).all())
    cats.update(p["label"] for p in CHANNEL_PRESETS.values())
    return sorted(cats)
