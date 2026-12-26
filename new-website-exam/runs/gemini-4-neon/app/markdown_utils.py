import math
import re

import bleach
import markdown

ALLOWED_TAGS = [
    "p",
    "br",
    "strong",
    "b",
    "em",
    "i",
    "u",
    "s",
    "del",
    "blockquote",
    "pre",
    "code",
    "hr",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "ul",
    "ol",
    "li",
    "a",
    "img",
    "table",
    "thead",
    "tbody",
    "tr",
    "th",
    "td",
    "figure",
    "figcaption",
    "span",
    "div",
]

ALLOWED_ATTRIBUTES = {
    "a": ["href", "title", "rel", "target"],
    "img": ["src", "alt", "title"],
    "th": ["align", "style"],
    "td": ["align", "style"],
    "code": ["class"],
    "pre": ["class"],
}


def slugify(text_value: str) -> str:
    slug = re.sub(r"[^\w\s-]", "", text_value.lower()).strip()
    slug = re.sub(r"[-\s]+", "-", slug)
    return slug.strip("-") or "untitled"


def strip_markdown(md_text: str) -> str:
    text_out = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", md_text)
    text_out = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text_out)
    text_out = re.sub(r"[#*_`>~]", "", text_out)
    text_out = re.sub(r"\|", " ", text_out)
    text_out = re.sub(r"\s+", " ", text_out).strip()
    return text_out


def extract_summary(md_text: str, max_chars: int = 260) -> str:
    paragraphs = [
        p.strip()
        for p in re.split(r"\n\s*\n", md_text.strip())
        if p.strip()
        and not p.strip().startswith("#")
        and not p.strip().startswith("![")
        and not p.strip().startswith("|")
    ]
    raw = strip_markdown(paragraphs[0]) if paragraphs else strip_markdown(md_text)
    if len(raw) <= max_chars:
        return raw
    truncated = raw[:max_chars].rsplit(" ", 1)[0].rstrip(",;:")
    return f"{truncated}..."


def extract_teaser_markdown(md_text: str, max_paragraphs: int = 2) -> str:
    blocks = [b.strip() for b in re.split(r"\n\s*\n", md_text.strip()) if b.strip()]
    chosen: list[str] = []
    for block in blocks:
        if block.startswith("##") or block.startswith("|"):
            if chosen:
                break
            continue
        chosen.append(block)
        if len(chosen) >= max_paragraphs:
            break
    return "\n\n".join(chosen) if chosen else (blocks[0] if blocks else "")


def estimate_reading_time(md_text: str) -> int:
    words = len(strip_markdown(md_text).split())
    return max(1, math.ceil(words / 210))


def render_markdown(md_text: str) -> str:
    html = markdown.markdown(
        md_text or "",
        extensions=[
            "tables",
            "fenced_code",
            "sane_lists",
            "smarty",
            "nl2br",
        ],
    )
    cleaned = bleach.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols=["http", "https", "mailto"],
        strip=True,
    )
    return cleaned
