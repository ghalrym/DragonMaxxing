import re
from datetime import timedelta
from pathlib import Path

from sqlalchemy import select

from db import Article, SessionLocal, slugify, utcnow


def seed():
    with SessionLocal.begin() as db:
        now = utcnow()
        for index, path in enumerate(sorted(Path("seed_data").glob("*.md"))):
            if db.scalar(select(Article.id).where(Article.seed_key == path.stem)):
                continue
            heading, byline, image, body = path.read_text().strip().split("\n\n", 3)
            author, category, *tags = byline.strip("*").removeprefix("By ").split(" · ")
            alt, filename = re.fullmatch(r"!\[(.+?)\]\(images/([^/)]+)\)", image).groups()
            title = heading.removeprefix("# ")
            summary = body.split("\n\n", 1)[0].replace("**", "")
            if len(summary) > 220:
                summary = summary[:217].rsplit(" ", 1)[0] + "…"
            db.add(Article(seed_key=path.stem, title=title, slug=slugify(title), author=author,
                           category=category, summary=summary, body=body, image_alt=alt,
                           image_url="/images/" + filename, is_premium="Subscriber Exclusive" in tags,
                           published_at=now - timedelta(hours=index * 3 + 1)))


if __name__ == "__main__":
    seed()
