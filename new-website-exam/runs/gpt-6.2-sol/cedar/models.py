from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from cedar.db import Base


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        Index("one_admin", "role", unique=True, postgresql_where=text("role = 'admin'")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(40), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(String(10), default="reader", server_default="reader")

    @property
    def is_admin(self):
        return self.role == "admin"


class AccessKey(Base):
    __tablename__ = "access_keys"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(80))
    prefix: Mapped[str] = mapped_column(String(16))
    digest: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    account: Mapped[Account] = relationship()


class Category(Base):
    __tablename__ = "categories"

    slug: Mapped[str] = mapped_column(String(48), primary_key=True)
    name: Mapped[str] = mapped_column(String(70))
    nav_label: Mapped[str] = mapped_column(String(30))
    description: Mapped[str] = mapped_column(Text)
    position: Mapped[int]


class Article(Base):
    __tablename__ = "articles"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(160), unique=True)
    title: Mapped[str] = mapped_column(String(220))
    summary: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)
    byline: Mapped[str] = mapped_column(String(100))
    category_slug: Mapped[str] = mapped_column(ForeignKey("categories.slug"), index=True)
    image_url: Mapped[str] = mapped_column(Text, default="", server_default="")
    image_alt: Mapped[str] = mapped_column(String(240), default="", server_default="")
    premium: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    category: Mapped[Category] = relationship(lazy="joined")
