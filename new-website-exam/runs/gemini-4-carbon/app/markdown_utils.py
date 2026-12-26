import math
import re
import unicodedata
import bleach
import markdown as md

ALLOWED_TAGS = [
    "p",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "strong",
    "em",
    "b",
    "i",
    "u",
    "s",
    "blockquote",
    "ul",
    "ol",
    "li",
    "table",
    "thead",
    "tbody",
    "tr",
    "th",
    "td",
    "a",
    "img",
    "code",
    "pre",
    "hr",
    "br",
    "span",
    "div",
    "sup",
    "sub",
]

ALLOWED_ATTRIBUTES = {
    "a": ["href", "title", "target", "rel"],
    "img": ["src", "alt", "title", "loading"],
    "th": ["align"],
    "td": ["align"],
    "code": ["class"],
    "span": ["class"],
    "div": ["class"],
}

ALLOWED_PROTOCOLS = ["http", "https", "mailto"]


def slugify(value: str) -> str:
    cleaned = re.sub(r"[\u2010-\u2015\u2212]+", "-", value)
    cleaned = re.sub(r"['\u2018\u2019\u2032]+", "", cleaned)
    normalized = unicodedata.normalize("NFKD", cleaned).encode("ascii", "ignore").decode("ascii")
    normalized = normalized.lower()
    normalized = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")
    return normalized or "dispatch"


def render_markdown_safe(markdown_text: str) -> str:
    if not markdown_text:
        return ""
    # Rewrite relative `images/foo.jpg` references in inline markdown to `/media/seed/foo.jpg`
    rewritten = re.sub(r"\]\(images/([^)]+)\)", r"](/media/seed/\1)", markdown_text)
    raw_html = md.markdown(
        rewritten,
        extensions=["extra", "sane_lists", "smarty"],
        output_format="html5",
    )
    # Bleach strips style attributes unless CSSSanitizer is provided; convert style="text-align: center;" to align="center" first
    raw_html = re.sub(
        r'<(th|td)\s+style="text-align:\s*(left|center|right);?"\s*>',
        r'<\1 align="\2">',
        raw_html,
    )
    cleaned = bleach.clean(
        raw_html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols=ALLOWED_PROTOCOLS,
        strip=True,
    )
    return cleaned


def strip_markdown_to_text(markdown_text: str) -> str:
    html = render_markdown_safe(markdown_text)
    text = bleach.clean(html, tags=[], strip=True)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def extract_lead_paragraph_markdown(markdown_text: str) -> str:
    """Return the first meaningful prose paragraph of an article for teaser previews."""
    blocks = [b.strip() for b in re.split(r"\n\s*\n", markdown_text.strip()) if b.strip()]
    for block in blocks:
        if block.startswith("#") or block.startswith("![") or block.startswith("|"):
            continue
        return block
    return blocks[0] if blocks else ""


def extract_summary(markdown_text: str, max_chars: int = 240) -> str:
    lead = extract_lead_paragraph_markdown(markdown_text)
    plain = strip_markdown_to_text(lead)
    if len(plain) <= max_chars:
        return plain
    cut = plain[:max_chars].rsplit(" ", 1)[0]
    return f"{cut}…"


def estimate_reading_time_minutes(markdown_text: str) -> int:
    plain = strip_markdown_to_text(markdown_text)
    words = len(plain.split())
    return max(1, math.ceil(words / 200))
