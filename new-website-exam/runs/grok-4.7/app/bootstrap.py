from app.db import SessionLocal
from app.models import User
from app.security import hash_password, new_api_token
from app.seed import seed_articles


def ensure_default_admin() -> None:
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.is_admin.is_(True)).one_or_none()
        if admin is None:
            db.add(
                User(
                    username="admin",
                    password_hash=hash_password("admin"),
                    is_admin=True,
                    api_token=new_api_token(),
                )
            )
            db.commit()
        seed_articles(db)
    finally:
        db.close()


if __name__ == "__main__":
    ensure_default_admin()
