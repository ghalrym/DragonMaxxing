import argparse
import os
import re
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from cedar.auth import account_name, passwords, valid_username
from cedar.db import ROOT, Session
from cedar.models import Account, Article, Category


SECTIONS = [
    ("community", "Community & Events", "Community", "Gatherings, traditions and the people who bring the valley together."),
    ("investigations", "Investigative Report", "Investigations", "Original reporting that follows the records and asks what’s missing."),
    ("food-culture", "Food & Culture", "Food & Culture", "The kitchens, artists and traditions that give Cedarbrook its character."),
    ("politics", "Town Council & Politics", "Politics", "The votes, proposals and public debates shaping the town."),
    ("science-education", "Science & Education", "Science & Schools", "Discovery in classrooms, laboratories and under the valley sky."),
    ("civic-transit", "Civic & Transit", "Civic & Transit", "Schedules, services and public information for getting around the valley."),
    ("business", "Business & Investigations", "Business", "The local economy, its changing landscape and the money behind it."),
    ("outdoors", "Outdoors & Living", "Outdoors", "Trail guides and stories from beyond the town limits."),
]

STORIES = [
    ("lantern-bridge-festival", "More than 1,100 neighbors carried a Cedarbrook tradition back across Alder Crossing after a two-year restoration.", 27),
    ("mill-creek-water-investigation", "Lab sheets obtained by The Post show what happened downstream after heavy rain and what the council’s public memo left out.", 26),
    ("harbor-bakery-sourdough", "Ingrid Lindholm carried a crock to safety during the flood. Nearly five decades later, it still gives Harbor Hearth its first rise.", 24),
    ("old-depot-zoning-battle", "A late-night vote moves the old train depot closer to becoming waterfront lofts. A clause in the development deal has neighbors looking closer.", 25),
    ("high-school-observatory", "A student astronomy club put a 1964 refractor back in working order. This Friday, the whole town gets a turn at the eyepiece.", 22),
    ("winter-ferry-schedule", "The Cedarbrook–Pine Island crossing gains an early commuter sailing and loses two late departures. See the new timetable.", 23),
    ("north-ridge-timber-deal", "Nine land deals along Cedarbrook’s eastern watershed point to plans that may reach well beyond forestry.", 21),
    ("maple-hollow-trail-guide", "Freshly cleared and turning gold, this 4.6-mile loop takes in a nurse-log footbridge, old-growth moss and a view of the Cedar River bend.", 20),
]


def seed(db):
    for position, section in enumerate(SECTIONS, start=1):
        slug, name, label, description = section
        db.execute(insert(Category).values(
            slug=slug, name=name, nav_label=label, description=description, position=position
        ).on_conflict_do_nothing(index_elements=[Category.slug]))

    sources = sorted((ROOT / "seed_data").glob("*.md"))
    if len(sources) != len(STORIES):
        raise RuntimeError("The eight source articles are required to seed The Cedar Post.")
    for source, section, story in zip(sources, SECTIONS, STORIES, strict=True):
        slug, summary, day = story
        title, metadata, image, body = source.read_text().strip().split("\n\n", 3)
        byline = metadata.removeprefix("*By ").split(" · ", 1)[0]
        match = re.fullmatch(r"!\[(.+)\]\(images/([^/]+)\)", image)
        if not match:
            raise RuntimeError(f"Invalid image markup in {source.name}")
        image_alt, image_file = match.groups()
        db.execute(insert(Article).values(
            slug=slug, title=title.removeprefix("# "), summary=summary, body=body, byline=byline,
            category_slug=section[0], image_url=f"/media/seed/{image_file}", image_alt=image_alt,
            premium="Subscriber Exclusive" in metadata,
            published_at=datetime(2026, 10, day, 14, tzinfo=timezone.utc),
        ).on_conflict_do_nothing(index_elements=[Article.slug]))
    db.commit()


def create_admin(db, username, password):
    username = account_name(username)
    if not valid_username(username) or not 1 <= len(password) <= 128:
        raise ValueError("Use a 3–40 character username and a 1–128 character password.")
    db.add(Account(username=username, password_hash=passwords.hash(password), role="admin"))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("An admin already exists or that username is taken.") from exc


def create_admin_command():
    parser = argparse.ArgumentParser(description="Create the newsroom’s single administrator.")
    parser.add_argument("username")
    parser.add_argument("password")
    args = parser.parse_args()
    with Session() as db:
        try:
            create_admin(db, args.username, args.password)
        except ValueError as exc:
            parser.exit(1, f"{exc}\n")
    print(f"Created administrator {account_name(args.username)}.")


if __name__ == "__main__":
    with Session() as db:
        if db.scalar(select(Account.id).where(Account.role == "admin")) is None:
            create_admin(db, os.getenv("INITIAL_ADMIN_USER", "admin"),
                         os.getenv("INITIAL_ADMIN_PASSWORD", "admin"))
        seed(db)
