from sqlalchemy.orm import Session

from app.models import User
from app.security import hash_password, new_api_token


def upsert_admin(db: Session, username: str, password: str) -> User:
    username = username.strip()
    if not username or not password:
        raise ValueError("Username and password are required")

    existing_name = db.query(User).filter(User.username == username).one_or_none()
    admin = db.query(User).filter(User.is_admin.is_(True)).one_or_none()

    if existing_name and not existing_name.is_admin:
        raise ValueError("That username already belongs to a reader account")

    if admin is None:
        admin = User(
            username=username,
            password_hash=hash_password(password),
            is_admin=True,
            api_token=new_api_token(),
        )
        db.add(admin)
    else:
        admin.username = username
        admin.password_hash = hash_password(password)
        admin.api_token = new_api_token()

    db.commit()
    db.refresh(admin)
    return admin
