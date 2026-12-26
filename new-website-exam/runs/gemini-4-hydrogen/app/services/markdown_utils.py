import math
import re
import bleach
import markdown as md

ALLOWED_TAGS = [
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "p",
    "br",
    "hr",
    "strong",
    "b",
    "em",
    "i",
    "u",
    "s",
    "blockquote",
    "ul",
    "ol",
    "li",
    "code",
    "pre",
    "a",
    "img",
    "table",
    "thead",
    "tbody",
    "tr",
    "th",
    "td",
]

ALLOWED_ATTRS = {
    "a": ["href", "title", "target", "rel"],
    "img": ["src", "alt", "title"],
    "th": ["align"],
    "td": ["align"],
}


def slugify(text: str) -> str:
    """Convert text into a URL-safe kebab-case slug."""
    cleaned = re.sub(r"[^a-zA-Z0-9\s-]", "", text).strip().lower()
    slug = re.sub(r"[\s_-]+", "-", cleaned).strip("-")
    return slug or "item"


def estimate_reading_time(content: str) -> int:
    """Estimate reading time in minutes (at ~210 words/min)."""
    words = len(re.findall(r"\b\w+\b", content))
    return max(1, math.ceil(words / 210))


def extract_summary(content: str, max_len: int = 260) -> str:
    """Extract a clean summary from the first non-heading prose paragraph."""
    for block in content.split("\n\n"):
        line = block.strip()
        if not line:
            continue
        if line.startswith("#") or line.startswith("![") or line.startswith("|") or line.startswith(">"):
            continue
        plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line)
        plain = re.sub(r"[*_`]+", "", plain).strip()
        if len(plain) > 25:
            if len(plain) > max_len:
                return plain[: max_len - 3].rsplit(" ", 1)[0] + "..."
            return plain
    fallback = re.sub(r"[#*_`>|]", "", content).strip()
    if len(fallback) > max_len:
        return fallback[: max_len - 3].rsplit(" ", 1)[0] + "..."
    return fallback


def render_markdown(content: str) -> str:
    """Render Markdown (including tables) into sanitized HTML."""
    raw_html = md.markdown(
        content,
        extensions=["tables", "fenced_code", "sane_lists", "smarty"],
    )
    return bleach.clean(
        raw_html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRS,
        strip=True,
    )
