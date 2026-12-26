import re
from datetime import timedelta
from pathlib import Path

from database import Article, SeedBatch, SessionLocal, set_admin, utcnow

STORIES = {
    "01": (
        1,
        "More than 1,100 people gathered at Alder Crossing as hundreds of handmade lanterns lit the restored bridge for the first time in two years.",
    ),
    "02": (
        3,
        "Storm samples taken near the old tannery tell a different story from the water quality summaries sent to the Town Council.",
    ),
    "03": (
        5,
        "Ingrid Lindholm carried a jar of starter out of the 1978 flood. Now she’s passing it on to a new generation of bakers.",
    ),
    "04": (
        8,
        "Lofts or a public market? Neighbors packed a five-hour hearing over the future of the waterfront landmark.",
    ),
    "05": (
        20,
        "Nine students spent fourteen months restoring a brass telescope. On Friday, the dome opens to the whole town.",
    ),
    "06": (
        28,
        "A new early crossing for hospital staff and fewer evening sailings are coming to the Cedar River. See the full timetable.",
    ),
    "07": (
        52,
        "Nine deeds, a Delaware company and a $4.85 million question in the forest overlooking Cedarbrook.",
    ),
    "08": (
        76,
        "The trail crew cleared the last of the windfall just in time for peak maple color. Here are three stops worth a detour.",
    ),
}


def read_story(path, now):
    title, byline, image, body = path.read_text(encoding="utf-8").split("\n\n", 3)
    author, category, *flags = (
        byline.removeprefix("*By ").removesuffix("*").split(" · ")
    )
    alt, filename = re.fullmatch(r"!\[(.+)\]\((images/.+)\)", image).groups()
    if not (path.parent / filename).is_file():
        raise FileNotFoundError(filename)
    hours, summary = STORIES[path.name[:2]]
    published = now - timedelta(hours=hours)
    return Article(
        title=title.removeprefix("# "),
        author=author,
        category=category,
        summary=summary,
        body=body.strip(),
        premium="Subscriber Exclusive" in flags,
        image_url="/" + filename,
        image_alt=alt,
        published_at=published,
        updated_at=published,
    )


def main():
    with SessionLocal() as db:
        set_admin(db, "admin", "admin", bootstrap=True)
        if db.get(SeedBatch, "cedarbrook"):
            return
        now = utcnow()
        root = Path(__file__).parent / "seed_data"
        files = sorted(root.glob("*.md"))
        if [file.name[:2] for file in files] != list(STORIES):
            raise ValueError("Expected the eight numbered Cedarbrook seed stories.")
        db.add(SeedBatch(name="cedarbrook"))
        db.add_all(read_story(file, now) for file in files)
        db.commit()


if __name__ == "__main__":
    main()
