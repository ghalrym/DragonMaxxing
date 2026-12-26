import argparse
import re
from sqlalchemy import select
from .db import SessionLocal
from .models import User
from .security import password_hash
from .seed import seed

def create_admin(db, username, password):
    username = username.lower()
    if not re.fullmatch(r'[a-z0-9_.@+\-]{3,80}', username) or not 1 <= len(password) <= 128:
        raise ValueError('Use a username of 3–80 letters, numbers, or . _ @ + - and a password of 1–128 characters.')
    existing = db.scalar(select(User).where(User.is_admin.is_(True)))
    if existing:
        if existing.username != username:
            raise ValueError('An administrator already exists. Only one administrator is allowed.')
        return False
    if db.scalar(select(User).where(User.username == username)):
        raise ValueError('That username belongs to a reader. Choose another username.')
    db.add(User(username=username.lower(), password_hash=password_hash(password), is_admin=True))
    db.commit()
    return True

def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='command', required=True)
    admin = sub.add_parser('create-admin')
    admin.add_argument('user')
    admin.add_argument('password')
    sub.add_parser('seed')
    args = parser.parse_args()
    with SessionLocal() as db:
        try:
            if args.command == 'create-admin':
                created = create_admin(db, args.user, args.password)
                print('Administrator created.' if created else 'Administrator already exists; password unchanged.')
            else:
                seed(db)
                print('Seed articles loaded.')
        except ValueError as exc:
            parser.exit(1, str(exc) + '\n')

if __name__ == '__main__':
    main()
