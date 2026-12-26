import argparse, re
from pathlib import Path
from sqlalchemy import select
from app.db import Session, User, Article
from app.security import hash_password

def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='command', required=True)
    a = sub.add_parser('create-admin'); a.add_argument('user'); a.add_argument('password'); a.add_argument('--if-missing', action='store_true')
    sub.add_parser('seed')
    args = parser.parse_args()
    with Session() as db:
        if args.command == 'create-admin':
            existing = db.scalar(select(User).where(User.is_admin == True))
            if existing:
                if args.if_missing: return
                parser.error('An admin account already exists')
            if db.scalar(select(User).where(User.username == args.user)): parser.error('Username already exists')
            db.add(User(username=args.user, password=hash_password(args.password), is_admin=True))
        else:
            for path in sorted(Path('seed_data').glob('*.md')):
                text = path.read_text(); lines = text.splitlines()
                title = lines[0][2:]; parts = lines[2].strip('*').removeprefix('By ').split(' · ')
                image = re.search(r'\]\((images/[^)]+)\)', text)
                slug = path.stem
                if not db.scalar(select(Article).where(Article.slug == slug)):
                    body = '\n'.join(lines[6:]).strip()
                    db.add(Article(slug=slug, title=title, author=parts[0], category=parts[1], image='/seed_data/'+image.group(1) if image else '', body=body, premium='Subscriber Exclusive' in parts))
        db.commit()
if __name__ == '__main__': main()
