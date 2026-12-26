import re
from pathlib import Path
from sqlalchemy import select
from .models import Article

CATEGORIES = {'community': 'Community', 'investigations': 'Investigations', 'culture': 'Food & Culture', 'town-hall': 'Town Hall', 'science': 'Science', 'transit': 'Getting Around', 'business': 'Business', 'outdoors': 'Outdoors'}
SEED_CATEGORIES = ['community', 'investigations', 'culture', 'town-hall', 'science', 'transit', 'business', 'outdoors']

def seed(db):
    for index, path in enumerate(sorted(Path('seed_data').glob('*.md'))):
        source = path.read_text()
        title = source.splitlines()[0].removeprefix('# ')
        slug = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:160]
        if db.scalar(select(Article).where(Article.slug == slug)):
            continue
        byline = re.search(r'\*By (.*?) ·', source).group(1)
        image = re.search(r'!\[(.*?)\]\((.*?)\)', source)
        body = re.sub(r'^# .*?\n|^\*By .*?\n|!\[.*?\]\(.*?\)', '', source, flags=re.M).strip()
        summary = re.sub(r'[*_]', '', body.split('\n\n')[0])
        db.add(Article(slug=slug, title=title, author=byline, category=SEED_CATEGORIES[index], summary=summary, body=body, image='/seed/' + image.group(2), image_alt=image.group(1), premium='Subscriber Exclusive' in source))
    db.commit()
