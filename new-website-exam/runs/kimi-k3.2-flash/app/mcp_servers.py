from contextvars import ContextVar
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from sqlalchemy.orm import Session

from app.categories import get_channels
from app.db import SessionLocal
from app.models import Article
from app.schemas import ArticleCreate, ArticleUpdate
from app.security import Principal, touch_and_resolve_token
from app.service import (
    build_article_filter,
    category_summary_list,
    create_article_record,
    find_article,
    serialize_article,
    update_article_record,
)
from sqlalchemy import func, select

mcp_token_ctx: ContextVar[str | None] = ContextVar("mcp_token", default=None)

TRANSPORT_SECURITY = TransportSecuritySettings(enable_dns_rebinding_protection=False)

user_mcp = FastMCP(
    "Cedarbrook Signal Reader Relay",
    instructions=(
        "Read public dispatches from the Cedarbrook Signal. Connect with a free member's Bearer token "
        "(Authorization: Bearer cbs_u_...) to unlock Subscriber Exclusive premium articles."
    ),
    stateless_http=True,
    json_response=True,
    streamable_http_path="/",
    transport_security=TRANSPORT_SECURITY,
)

admin_mcp = FastMCP(
    "Cedarbrook Signal Press Desk",
    instructions=(
        "Admin newsroom relay. Authenticate with an admin API token in the Authorization: Bearer header. "
        "File, update, publish, and toggle premium status on Cedarbrook Signal dispatches."
    ),
    stateless_http=True,
    json_response=True,
    streamable_http_path="/",
    max_request_body_size=25 * 1024 * 1024,
    transport_security=TRANSPORT_SECURITY,
)


class McpContextMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        raw_headers = list(scope.get("headers", []))
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in raw_headers}
        accept = headers.get("accept", "")
        if "text/event-stream" not in accept:
            raw_headers = [(k, v) for k, v in raw_headers if k.decode("latin-1").lower() != "accept"]
            raw_headers.append((b"accept", b"application/json, text/event-stream"))
        if "mcp-protocol-version" not in headers:
            raw_headers.append((b"mcp-protocol-version", b"2025-06-18"))
        scope = {**scope, "headers": raw_headers}
        token = None
        auth = headers.get("authorization", "")
        if auth.lower().startswith("bearer "):
            token = auth[7:].strip()
        elif headers.get("x-api-key"):
            token = headers["x-api-key"]
        reset = mcp_token_ctx.set(token)
        try:
            await self.app(scope, receive, send)
        finally:
            mcp_token_ctx.reset(reset)


def _principal(db: Session) -> Principal | None:
    return touch_and_resolve_token(db, mcp_token_ctx.get())


def _can_read_premium(p: Principal | None) -> bool:
    return p is not None


def _reader_list(
    db: Session,
    p: Principal | None,
    category: str | None = None,
    query: str | None = None,
    premium_only: bool = False,
    limit: int = 10,
    offset: int = 0,
) -> list[dict[str, Any]]:
    limit = max(1, min(int(limit or 10), 100))
    offset = max(0, int(offset or 0))
    stmt = build_article_filter(category=category, query=query, premium=True if premium_only else None)
    rows = db.scalars(stmt.order_by(Article.published_at.desc()).offset(offset).limit(limit)).all()
    return [serialize_article(a, _can_read_premium(p), detail=False) for a in rows]


@user_mcp.tool()
async def get_latest_news(limit: int = 10, category: str | None = None) -> list[dict[str, Any]]:
    """Get the latest published Cedarbrook news dispatches, newest first. Optional category name or slug filter."""
    with SessionLocal() as db:
        p = _principal(db)
        stmt = build_article_filter(category=category).order_by(Article.published_at.desc()).limit(max(1, min(limit, 50)))
        rows = db.scalars(stmt).all()
        return [serialize_article(a, _can_read_premium(p)) for a in rows]


@user_mcp.tool()
async def list_articles(
    category: str | None = None,
    query: str | None = None,
    premium_only: bool = False,
    limit: int = 20,
    offset: int = 0,
) -> dict[str, Any]:
    """List published articles with optional category, search query, and premium filters, with pagination."""
    with SessionLocal() as db:
        p = _principal(db)
        stmt = build_article_filter(category=category, query=query, premium=True if premium_only else None)
        total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        limit_c = max(1, min(int(limit or 20), 100))
        offset_c = max(0, int(offset or 0))
        rows = db.scalars(stmt.order_by(Article.published_at.desc()).offset(offset_c).limit(limit_c)).all()
        return {
            "total": total,
            "count": len(rows),
            "offset": offset_c,
            "limit": limit_c,
            "authenticated": p is not None,
            "articles": [serialize_article(a, _can_read_premium(p)) for a in rows],
        }


@user_mcp.tool()
async def get_article(slug_or_id: str) -> dict[str, Any]:
    """Fetch a full article by slug or numeric ID. Premium articles require a member Bearer token."""
    with SessionLocal() as db:
        p = _principal(db)
        article = find_article(db, slug_or_id)
        if not article or not article.is_published:
            return {"error": "not_found", "message": f"Article '{slug_or_id}' was not found."}
        data = serialize_article(article, _can_read_premium(p), detail=True)
        if data.get("locked"):
            data["note"] = (
                "This is a Subscriber Exclusive article. Ask the user to create a free Cedarbrook Signal account, "
                "generate an API token on their account page, and pass it as 'Authorization: Bearer <token>' to this MCP server."
            )
        else:
            data["body_markdown"] = data.get("body_markdown")
        return data


@user_mcp.tool()
async def search_articles(query: str, limit: int = 10) -> list[dict[str, Any]]:
    """Full-text keyword search across article titles, bodies, authors, and categories."""
    with SessionLocal() as db:
        p = _principal(db)
        return _reader_list(db, p, query=query, limit=limit)


@user_mcp.tool()
async def list_categories() -> list[dict[str, Any]]:
    """List all news channel categories with slugs and article counts."""
    with SessionLocal() as db:
        return category_summary_list(db)


def _require_admin(db: Session) -> Principal:
    p = _principal(db)
    if not p or p.kind != "admin":
        raise PermissionError(
            "Admin MCP requires an admin Bearer token. Pass 'Authorization: Bearer <admin_token>' in your MCP HTTP headers."
        )
    return p


@admin_mcp.tool()
async def create_article(
    title: str,
    body_markdown: str,
    category: str = "Community & Events",
    author: str = "Signal Desk",
    is_premium: bool = False,
    subtitle: str | None = None,
    image_url: str | None = None,
    image_base64: str | None = None,
    image_filename: str | None = None,
    image_alt: str | None = None,
    tags: list[str] | None = None,
    is_published: bool = True,
) -> dict[str, Any]:
    """Post a new article on behalf of the admin. Set is_premium=True to restrict full reading to free account holders.
    Provide image_url (external URL or /media/... path) or image_base64 for uploaded media."""
    with SessionLocal() as db:
        p = _require_admin(db)
        data = ArticleCreate(
            title=title,
            body_markdown=body_markdown,
            category=category,
            author=author or p.username,
            is_premium=is_premium,
            subtitle=subtitle,
            image_url=image_url,
            image_base64=image_base64,
            image_filename=image_filename,
            image_alt=image_alt,
            tags=tags or [],
            is_published=is_published,
        )
        article = create_article_record(db, data, default_author=p.username)
        return serialize_article(article, True, detail=True)


@admin_mcp.tool()
async def update_article(
    article_id_or_slug: str,
    title: str | None = None,
    body_markdown: str | None = None,
    category: str | None = None,
    author: str | None = None,
    subtitle: str | None = None,
    is_premium: bool | None = None,
    is_published: bool | None = None,
    image_url: str | None = None,
    image_base64: str | None = None,
    image_alt: str | None = None,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    """Update fields on an existing article. Only provided fields are changed."""
    with SessionLocal() as db:
        _require_admin(db)
        article = find_article(db, article_id_or_slug)
        if not article:
            raise ValueError(f"Article '{article_id_or_slug}' not found")
        patch: dict[str, Any] = {}
        if title is not None:
            patch["title"] = title
        if body_markdown is not None:
            patch["body_markdown"] = body_markdown
        if category is not None:
            patch["category"] = category
        if author is not None:
            patch["author"] = author
        if subtitle is not None:
            patch["subtitle"] = subtitle
        if is_premium is not None:
            patch["is_premium"] = is_premium
        if is_published is not None:
            patch["is_published"] = is_published
        if image_url is not None:
            patch["image_url"] = image_url
        if image_base64 is not None:
            patch["image_base64"] = image_base64
        if image_alt is not None:
            patch["image_alt"] = image_alt
        if tags is not None:
            patch["tags"] = tags
        updated = update_article_record(db, article, ArticleUpdate(**patch))
        return serialize_article(updated, True, detail=True)


@admin_mcp.tool()
async def toggle_premium(article_id_or_slug: str, is_premium: bool | None = None) -> dict[str, Any]:
    """Toggle (or explicitly set) whether an article is premium (account required to read full body)."""
    with SessionLocal() as db:
        _require_admin(db)
        article = find_article(db, article_id_or_slug)
        if not article:
            raise ValueError(f"Article '{article_id_or_slug}' not found")
        target = (not article.is_premium) if is_premium is None else is_premium
        updated = update_article_record(db, article, ArticleUpdate(is_premium=target))
        return serialize_article(updated, True, detail=True)


@admin_mcp.tool()
async def delete_article(article_id_or_slug: str) -> dict[str, Any]:
    """Delete an article by slug or numeric ID."""
    with SessionLocal() as db:
        _require_admin(db)
        article = find_article(db, article_id_or_slug)
        if not article:
            raise ValueError(f"Article '{article_id_or_slug}' not found")
        title = article.title
        db.delete(article)
        db.commit()
        return {"deleted": True, "title": title, "ref": article_id_or_slug}


@admin_mcp.tool()
async def list_all_articles(limit: int = 50, offset: int = 0) -> dict[str, Any]:
    """List all articles (including drafts and premium) for newsroom management."""
    with SessionLocal() as db:
        _require_admin(db)
        limit_c = max(1, min(int(limit or 50), 200))
        offset_c = max(0, int(offset or 0))
        stmt = select(Article).order_by(Article.published_at.desc())
        total = db.scalar(select(func.count(Article.id))) or 0
        rows = db.scalars(stmt.offset(offset_c).limit(limit_c)).all()
        return {"total": total, "articles": [serialize_article(a, True) for a in rows]}


@admin_mcp.tool()
async def get_article(slug_or_id: str) -> dict[str, Any]:
    """Fetch full article content by slug or numeric ID (admin view)."""
    with SessionLocal() as db:
        _require_admin(db)
        article = find_article(db, slug_or_id)
        if not article:
            return {"error": "not_found", "message": f"Article '{slug_or_id}' not found."}
        return serialize_article(article, True, detail=True)


@admin_mcp.tool()
async def list_categories() -> list[dict[str, Any]]:
    """List news channel categories with slugs and published counts."""
    with SessionLocal() as db:
        return category_summary_list(db)


@admin_mcp.tool()
async def get_newsroom_stats() -> dict[str, Any]:
    """Get newsroom metrics: total articles, premium count, channel count."""
    with SessionLocal() as db:
        _require_admin(db)
        total = db.scalar(select(func.count(Article.id))) or 0
        premium = db.scalar(select(func.count(Article.id)).where(Article.is_premium.is_(True))) or 0
        return {"total_articles": total, "premium_articles": premium, "channels": len(get_channels(db))}
