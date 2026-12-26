import base64
import binascii
import re
import secrets
from pathlib import Path

import markdown as md_lib
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import MEDIA_PATH
from app.models import Article

MD_EXTRAS = ["tables", "fenced_code", "sane_lists", "attr_list"]

ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".avif", ".svg"}


def render_markdown(text: str) -> str:
    return md_lib.markdown(text or "", extensions=MD_EXTRAS, output_format="html5")


def plain_text(md: str) -> str:
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", md or "")
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^#{1,6}\s+", "", text, flags=re.M)
    text = re.sub(r"^>\s?", "", text, flags=re.M)
    text = re.sub(r"[*_`~|]", "", text)
    text = re.sub(r"^\s*[-\d.]+\s+", "", text, flags=re.M)
    return re.sub(r"\s+", " ", text).strip()


def make_excerpt(md: str, words: int = 42) -> str:
    clean = plain_text(md)
    parts = clean.split()
    if len(parts) <= words:
        return clean
    return " ".join(parts[:words]).rstrip(".,;:") + "…"


def reading_time(md: str) -> int:
    words = len(plain_text(md).split())
    return max(1, round(words / 200))


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return slug[:90] or "dispatch"


def unique_slug(db: Session, title: str, exclude_id: int | None = None) -> str:
    base = slugify(title)
    candidate = base
    counter = 2
    while True:
        stmt = select(Article.id).where(Article.slug == candidate)
        if exclude_id is not None:
            stmt = stmt.where(Article.id != exclude_id)
        if db.scalar(stmt) is None:
            return candidate
        candidate = f"{base}-{counter}"
        counter += 1


def save_base64_image(image_base64: str, filename: str | None = None) -> str:
    raw = image_base64.strip()
    if raw.startswith("data:"):
        header, _, raw = raw.partition(",")
        if filename is None and "." in header:
            mime = header.split(";")[0].replace("data:image/", "")
            filename = f"upload.{mime}"
    try:
        data = base64.b64decode(raw, validate=False)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Invalid base64 image data") from exc
    ext = Path(filename or "upload.jpg").suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        ext = ".jpg"
    if len(data) > 15 * 1024 * 1024:
        raise ValueError("Image exceeds 15 MB limit")
    out_name = f"{secrets.token_hex(8)}{ext}"
    (MEDIA_PATH / out_name).write_bytes(data)
    return f"/media/{out_name}"


def save_uploaded_image(content: bytes, filename: str) -> str:
    ext = Path(filename or "upload.jpg").suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        raise ValueError("Unsupported image format. Use JPG, PNG, GIF, WEBP, AVIF, or SVG.")
    if len(content) > 15 * 1024 * 1024:
        raise ValueError("Image exceeds 15 MB limit")
    out_name = f"{secrets.token_hex(8)}{ext}"
    (MEDIA_PATH / out_name).write_bytes(content)
    return f"/media/{out_name}"
