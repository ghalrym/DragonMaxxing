"""Streamable HTTP MCP Servers for The Cedarbrook Lantern.

- User News MCP:  POST /mcp         (requires reader or admin Bearer token)
- Admin Desk MCP: POST /mcp/admin   (requires admin-scoped Bearer token)

Implements MCP JSON-RPC 2.0 over Streamable HTTP (protocolVersion 2025-03-26,
compatible with 2024-11-05 clients). Supports both application/json and
text/event-stream response negotiation.
"""

from datetime import datetime, timedelta, timezone
import json
from typing import Any
import uuid

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.models import AgentAuditLog, ApiToken, Article, Category, User
from app.security import get_bearer_auth
from app.utils import (
    build_excerpt,
    ensure_unique_article_slug,
    ensure_unique_category_slug,
    estimate_reading_time,
    get_live_desk_status,
)

settings = get_settings()
router = APIRouter(tags=["MCP over HTTP"])

SUPPORTED_PROTOCOL_VERSION = "2025-03-26"

# ---------------------------------------------------------------------------
# Tool Definitions (JSON Schema)
# ---------------------------------------------------------------------------

USER_TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_latest_news",
        "description": "Retrieve the most up-to-date published news articles from The Cedarbrook Lantern. Authenticated readers receive full text including Subscriber Exclusive investigations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10},
                "category": {"type": "string", "description": "Optional category slug filter (e.g., investigations, town-council, community)."},
                "include_premium": {"type": "boolean", "default": True},
                "include_body": {"type": "boolean", "default": False, "description": "Set true to include full markdown body for each story."},
            },
        },
    },
    {
        "name": "search_news",
        "description": "Search published articles across titles, summaries, authors, and full article text.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Keywords to search for."},
                "category": {"type": "string", "description": "Optional category slug filter."},
                "limit": {"type": "integer", "minimum": 1, "maximum": 30, "default": 10},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_article",
        "description": "Fetch the complete text and metadata of a single article by slug or numeric ID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "slug_or_id": {"type": "string", "description": "Article slug or ID."},
            },
            "required": ["slug_or_id"],
        },
    },
    {
        "name": "list_categories",
        "description": "List all news categories with descriptions and published article counts.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_category_news",
        "description": "Fetch the latest published articles within a specific category slug.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "category_slug": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 30, "default": 10},
            },
            "required": ["category_slug"],
        },
    },
    {
        "name": "get_front_page",
        "description": "Retrieve today's curated front page: lead story, featured stories, Subscriber Exclusives, and Cedarbrook live wire status.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_briefing",
        "description": "Generate an executive news digest ready for an AI agent to summarize for its reader.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "minimum": 1, "maximum": 15, "default": 5},
                "since_hours": {"type": "integer", "minimum": 1, "maximum": 720, "description": "Optional window in hours."},
            },
        },
    },
]

ADMIN_TOOLS: list[dict[str, Any]] = [
    {
        "name": "create_article",
        "description": "Publish a new article (or save a draft) on behalf of the admin editor. Automatically records MCP authorship in the audit log.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "body_markdown": {"type": "string", "description": "Full article body in Markdown."},
                "category_slug": {"type": "string", "description": "Existing category slug (call list_categories to inspect)."},
                "summary": {"type": "string", "description": "Optional short excerpt; auto-generated if omitted."},
                "author": {"type": "string", "default": "Cedarbrook Lantern Staff"},
                "is_premium": {"type": "boolean", "default": False, "description": "If true, requires a free reader account to read."},
                "is_published": {"type": "boolean", "default": True},
                "is_featured": {"type": "boolean", "default": False},
                "cover_image_url": {"type": "string"},
                "cover_image_caption": {"type": "string"},
                "slug": {"type": "string"},
            },
            "required": ["title", "body_markdown", "category_slug"],
        },
    },
    {
        "name": "update_article",
        "description": "Update an existing article by slug or ID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id_or_slug": {"type": "string"},
                "title": {"type": "string"},
                "body_markdown": {"type": "string"},
                "category_slug": {"type": "string"},
                "summary": {"type": "string"},
                "author": {"type": "string"},
                "is_premium": {"type": "boolean"},
                "is_published": {"type": "boolean"},
                "is_featured": {"type": "boolean"},
                "cover_image_url": {"type": "string"},
                "cover_image_caption": {"type": "string"},
            },
            "required": ["id_or_slug"],
        },
    },
    {
        "name": "toggle_article_premium",
        "description": "Toggle whether an article is Subscriber Exclusive (premium) or free.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id_or_slug": {"type": "string"},
                "is_premium": {"type": "boolean"},
            },
            "required": ["id_or_slug", "is_premium"],
        },
    },
    {
        "name": "toggle_article_published",
        "description": "Publish or unpublish (draft) an article.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id_or_slug": {"type": "string"},
                "is_published": {"type": "boolean"},
            },
            "required": ["id_or_slug", "is_published"],
        },
    },
    {
        "name": "delete_article",
        "description": "Permanently delete an article by slug or ID.",
        "inputSchema": {
            "type": "object",
            "properties": {"id_or_slug": {"type": "string"}},
            "required": ["id_or_slug"],
        },
    },
    {
        "name": "list_articles",
        "description": "List articles across the newsroom including drafts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "include_drafts": {"type": "boolean", "default": True},
                "category": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 50},
            },
        },
    },
    {
        "name": "get_article",
        "description": "Fetch full details of any article (including drafts) by slug or ID.",
        "inputSchema": {
            "type": "object",
            "properties": {"id_or_slug": {"type": "string"}},
            "required": ["id_or_slug"],
        },
    },
    {
        "name": "list_categories",
        "description": "List all categories in the CMS.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "create_category",
        "description": "Create a new content category.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "slug": {"type": "string"},
                "description": {"type": "string", "default": ""},
                "accent_color": {"type": "string", "default": "#1E4D3B"},
            },
            "required": ["name"],
        },
    },
    {
        "name": "get_site_stats",
        "description": "Return newsroom statistics: articles, drafts, premium counts, readers, tokens.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_agent_activity",
        "description": "Return recent MCP/API audit log entries for the admin desk.",
        "inputSchema": {
            "type": "object",
            "properties": {"limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20}},
        },
    },
]


# ---------------------------------------------------------------------------
# Serialization Helpers
# ---------------------------------------------------------------------------

def _serialize_article(article: Article, base_url: str, include_body: bool = False) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": article.id,
        "slug": article.slug,
        "title": article.title,
        "summary": article.summary,
        "author": article.author,
        "category": article.category.name if article.category else None,
        "category_slug": article.category.slug if article.category else None,
        "is_premium": article.is_premium,
        "is_published": article.is_published,
        "is_featured": article.is_featured,
        "created_via_mcp": article.created_via_mcp,
        "reading_time_minutes": article.reading_time_minutes,
        "published_at": article.published_at.isoformat() if article.published_at else None,
        "cover_image_url": (
            f"{base_url}{article.cover_image_url}"
            if article.cover_image_url and article.cover_image_url.startswith("/")
            else article.cover_image_url
        ),
        "url": f"{base_url}/article/{article.slug}",
    }
    if include_body:
        data["body_markdown"] = article.body_markdown
    return data


def _find_article(db: Session, ref: str, include_drafts: bool = False) -> Article | None:
    stmt = select(Article).options(joinedload(Article.category))
    if not include_drafts:
        stmt = stmt.where(Article.is_published.is_(True))
    if str(ref).isdigit():
        stmt = stmt.where(Article.id == int(ref))
    else:
        stmt = stmt.where(Article.slug == str(ref))
    return db.scalar(stmt)


def _tool_ok(payload: Any) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": json.dumps(payload, indent=2, default=str)}],
        "structuredContent": payload if isinstance(payload, dict) else {"items": payload},
        "isError": False,
    }


def _tool_err(message: str) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": message}],
        "isError": True,
    }


def _audit(
    db: Session,
    user: User,
    token: ApiToken,
    channel: str,
    action: str,
    target_type: str | None = None,
    target_id: str | None = None,
    summary: str = "",
) -> None:
    db.add(
        AgentAuditLog(
            token_id=token.id,
            user_id=user.id,
            channel=channel,
            action=action,
            target_type=target_type,
            target_id=target_id,
            summary=summary,
        )
    )


# ---------------------------------------------------------------------------
# User Tool Handlers
# ---------------------------------------------------------------------------

def _execute_user_tool(
    name: str, args: dict[str, Any], db: Session, user: User, base_url: str
) -> dict[str, Any]:
    if name == "get_latest_news":
        limit = max(1, min(int(args.get("limit", 10)), 50))
        include_premium = bool(args.get("include_premium", True))
        include_body = bool(args.get("include_body", False))
        category = args.get("category")

        stmt = (
            select(Article)
            .options(joinedload(Article.category))
            .where(Article.is_published.is_(True))
        )
        if not include_premium:
            stmt = stmt.where(Article.is_premium.is_(False))
        if category:
            cat = db.scalar(select(Category).where(Category.slug == category))
            if not cat:
                return _tool_ok({"articles": [], "count": 0, "note": f"No category '{category}'."})
            stmt = stmt.where(Article.category_id == cat.id)
        rows = db.scalars(
            stmt.order_by(Article.published_at.desc().nullslast(), Article.created_at.desc()).limit(limit)
        ).all()
        return _tool_ok({
            "reader": user.username,
            "count": len(rows),
            "articles": [_serialize_article(a, base_url, include_body=include_body) for a in rows],
        })

    if name == "search_news":
        query = str(args.get("query", "")).strip()
        if not query:
            return _tool_err("Parameter 'query' is required.")
        limit = max(1, min(int(args.get("limit", 10)), 30))
        category = args.get("category")
        like = f"%{query}%"
        stmt = (
            select(Article)
            .options(joinedload(Article.category))
            .where(
                Article.is_published.is_(True),
                or_(
                    Article.title.ilike(like),
                    Article.summary.ilike(like),
                    Article.author.ilike(like),
                    Article.body_markdown.ilike(like),
                ),
            )
        )
        if category:
            cat = db.scalar(select(Category).where(Category.slug == category))
            if cat:
                stmt = stmt.where(Article.category_id == cat.id)
        rows = db.scalars(
            stmt.order_by(Article.published_at.desc().nullslast()).limit(limit)
        ).all()
        return _tool_ok({
            "query": query,
            "count": len(rows),
            "articles": [_serialize_article(a, base_url, include_body=False) for a in rows],
        })

    if name == "get_article":
        ref = str(args.get("slug_or_id", "")).strip()
        if not ref:
            return _tool_err("Parameter 'slug_or_id' is required.")
        article = _find_article(db, ref, include_drafts=False)
        if not article:
            return _tool_err(f"Article '{ref}' not found.")
        return _tool_ok(_serialize_article(article, base_url, include_body=True))

    if name == "list_categories":
        counts = dict(
            db.execute(
                select(Article.category_id, func.count(Article.id))
                .where(Article.is_published.is_(True))
                .group_by(Article.category_id)
            ).all()
        )
        cats = db.scalars(select(Category).order_by(Category.sort_order, Category.name)).all()
        return _tool_ok({
            "categories": [
                {
                    "name": c.name,
                    "slug": c.slug,
                    "description": c.description,
                    "article_count": counts.get(c.id, 0),
                    "url": f"{base_url}/category/{c.slug}",
                }
                for c in cats
            ]
        })

    if name == "get_category_news":
        cat_slug = str(args.get("category_slug", "")).strip()
        limit = max(1, min(int(args.get("limit", 10)), 30))
        cat = db.scalar(select(Category).where(Category.slug == cat_slug))
        if not cat:
            return _tool_err(f"Category '{cat_slug}' not found.")
        rows = db.scalars(
            select(Article)
            .options(joinedload(Article.category))
            .where(Article.is_published.is_(True), Article.category_id == cat.id)
            .order_by(Article.published_at.desc().nullslast())
            .limit(limit)
        ).all()
        return _tool_ok({
            "category": cat.name,
            "slug": cat.slug,
            "count": len(rows),
            "articles": [_serialize_article(a, base_url, include_body=False) for a in rows],
        })

    if name == "get_front_page":
        rows = db.scalars(
            select(Article)
            .options(joinedload(Article.category))
            .where(Article.is_published.is_(True))
            .order_by(Article.published_at.desc().nullslast())
            .limit(20)
        ).all()
        featured = [a for a in rows if a.is_featured]
        lead = featured[0] if featured else (rows[0] if rows else None)
        exclusives = [a for a in rows if a.is_premium]
        return _tool_ok({
            "publication": settings.SITE_NAME,
            "live_desk": get_live_desk_status(),
            "lead_story": _serialize_article(lead, base_url) if lead else None,
            "featured": [_serialize_article(a, base_url) for a in featured[:4]],
            "subscriber_exclusives": [_serialize_article(a, base_url) for a in exclusives[:5]],
            "latest": [_serialize_article(a, base_url) for a in rows[:8]],
        })

    if name == "get_briefing":
        limit = max(1, min(int(args.get("limit", 5)), 15))
        since_hours = args.get("since_hours")
        stmt = (
            select(Article)
            .options(joinedload(Article.category))
            .where(Article.is_published.is_(True))
        )
        if since_hours:
            cutoff = datetime.now(timezone.utc) - timedelta(hours=int(since_hours))
            stmt = stmt.where(Article.published_at >= cutoff)
        rows = db.scalars(
            stmt.order_by(Article.published_at.desc().nullslast()).limit(limit)
        ).all()
        lines = [f"# {settings.SITE_NAME} — Reader Briefing for {user.display_name or user.username}"]
        for i, a in enumerate(rows, start=1):
            badge = " [Subscriber Exclusive]" if a.is_premium else ""
            lines.append(
                f"{i}. **{a.title}**{badge} ({a.category.name}, by {a.author})\n"
                f"   {a.summary}\n   Read: {base_url}/article/{a.slug}"
            )
        return {
            "content": [{"type": "text", "text": "\n\n".join(lines)}],
            "structuredContent": {
                "count": len(rows),
                "briefing": [_serialize_article(a, base_url) for a in rows],
            },
            "isError": False,
        }

    return _tool_err(f"Unknown tool: {name}")


# ---------------------------------------------------------------------------
# Admin Tool Handlers
# ---------------------------------------------------------------------------

def _execute_admin_tool(
    name: str,
    args: dict[str, Any],
    db: Session,
    admin_user: User,
    token: ApiToken,
    base_url: str,
) -> dict[str, Any]:
    if name == "create_article":
        title = str(args.get("title", "")).strip()
        body_md = str(args.get("body_markdown", "")).strip()
        cat_slug = str(args.get("category_slug", "")).strip()
        if not title or not body_md or not cat_slug:
            return _tool_err("Parameters 'title', 'body_markdown', and 'category_slug' are required.")
        cat = db.scalar(select(Category).where(Category.slug == cat_slug))
        if not cat:
            return _tool_err(f"Category '{cat_slug}' not found. Call list_categories to see valid slugs.")

        slug = ensure_unique_article_slug(db, args.get("slug") or title)
        summary = str(args.get("summary") or "").strip() or build_excerpt(body_md)
        is_premium = bool(args.get("is_premium", False))
        is_published = bool(args.get("is_published", True))
        is_featured = bool(args.get("is_featured", False))
        now = datetime.now(timezone.utc)

        article = Article(
            slug=slug,
            title=title,
            summary=summary,
            body_markdown=body_md,
            author=str(args.get("author") or "Cedarbrook Lantern Staff").strip(),
            category_id=cat.id,
            cover_image_url=args.get("cover_image_url") or None,
            cover_image_caption=args.get("cover_image_caption") or None,
            is_premium=is_premium,
            is_published=is_published,
            is_featured=is_featured,
            created_via_mcp=True,
            reading_time_minutes=estimate_reading_time(body_md),
            published_at=now if is_published else None,
            author_user_id=admin_user.id,
        )
        db.add(article)
        db.flush()
        _audit(
            db, admin_user, token, "mcp_admin", "create_article", "article", article.slug,
            f"Agent published '{article.title}' (premium={is_premium}, published={is_published})",
        )
        db.commit()
        article = _find_article(db, str(article.id), include_drafts=True)
        return _tool_ok({"status": "created", "article": _serialize_article(article, base_url, include_body=True)})

    if name == "update_article":
        ref = str(args.get("id_or_slug", "")).strip()
        article = _find_article(db, ref, include_drafts=True)
        if not article:
            return _tool_err(f"Article '{ref}' not found.")
        changes: list[str] = []
        if "category_slug" in args and args["category_slug"]:
            cat = db.scalar(select(Category).where(Category.slug == args["category_slug"]))
            if not cat:
                return _tool_err(f"Category '{args['category_slug']}' not found.")
            article.category_id = cat.id
            changes.append(f"category={cat.slug}")
        for field in ("title", "summary", "author", "cover_image_url", "cover_image_caption"):
            if field in args and args[field] is not None:
                setattr(article, field, str(args[field]).strip() if field != "cover_image_url" else (args[field] or None))
                changes.append(field)
        if "body_markdown" in args and args["body_markdown"] is not None:
            article.body_markdown = str(args["body_markdown"])
            article.reading_time_minutes = estimate_reading_time(article.body_markdown)
            changes.append("body_markdown")
        for bfield in ("is_premium", "is_featured"):
            if bfield in args and args[bfield] is not None:
                setattr(article, bfield, bool(args[bfield]))
                changes.append(f"{bfield}={bool(args[bfield])}")
        if "is_published" in args and args["is_published"] is not None:
            was_pub = article.is_published
            article.is_published = bool(args["is_published"])
            if article.is_published and not was_pub and not article.published_at:
                article.published_at = datetime.now(timezone.utc)
            changes.append(f"is_published={article.is_published}")
        _audit(
            db, admin_user, token, "mcp_admin", "update_article", "article", article.slug,
            f"Agent updated '{article.title}' ({', '.join(changes) or 'no changes'})",
        )
        db.commit()
        article = _find_article(db, str(article.id), include_drafts=True)
        return _tool_ok({"status": "updated", "article": _serialize_article(article, base_url, include_body=True)})

    if name == "toggle_article_premium":
        ref = str(args.get("id_or_slug", "")).strip()
        article = _find_article(db, ref, include_drafts=True)
        if not article:
            return _tool_err(f"Article '{ref}' not found.")
        article.is_premium = bool(args.get("is_premium"))
        _audit(
            db, admin_user, token, "mcp_admin", "toggle_article_premium", "article", article.slug,
            f"Set premium={article.is_premium} on '{article.title}'",
        )
        db.commit()
        return _tool_ok({"status": "updated", "slug": article.slug, "is_premium": article.is_premium})

    if name == "toggle_article_published":
        ref = str(args.get("id_or_slug", "")).strip()
        article = _find_article(db, ref, include_drafts=True)
        if not article:
            return _tool_err(f"Article '{ref}' not found.")
        article.is_published = bool(args.get("is_published"))
        if article.is_published and not article.published_at:
            article.published_at = datetime.now(timezone.utc)
        _audit(
            db, admin_user, token, "mcp_admin", "toggle_article_published", "article", article.slug,
            f"Set published={article.is_published} on '{article.title}'",
        )
        db.commit()
        return _tool_ok({"status": "updated", "slug": article.slug, "is_published": article.is_published})

    if name == "delete_article":
        ref = str(args.get("id_or_slug", "")).strip()
        article = _find_article(db, ref, include_drafts=True)
        if not article:
            return _tool_err(f"Article '{ref}' not found.")
        title, slug = article.title, article.slug
        db.delete(article)
        _audit(
            db, admin_user, token, "mcp_admin", "delete_article", "article", slug,
            f"Agent deleted '{title}'",
        )
        db.commit()
        return _tool_ok({"status": "deleted", "slug": slug, "title": title})

    if name == "list_articles":
        include_drafts = bool(args.get("include_drafts", True))
        limit = max(1, min(int(args.get("limit", 50)), 100))
        category = args.get("category")
        stmt = select(Article).options(joinedload(Article.category))
        if not include_drafts:
            stmt = stmt.where(Article.is_published.is_(True))
        if category:
            cat = db.scalar(select(Category).where(Category.slug == category))
            if cat:
                stmt = stmt.where(Article.category_id == cat.id)
        rows = db.scalars(stmt.order_by(Article.created_at.desc()).limit(limit)).all()
        return _tool_ok({
            "count": len(rows),
            "articles": [_serialize_article(a, base_url, include_body=False) for a in rows],
        })

    if name == "get_article":
        ref = str(args.get("id_or_slug", "")).strip()
        article = _find_article(db, ref, include_drafts=True)
        if not article:
            return _tool_err(f"Article '{ref}' not found.")
        return _tool_ok(_serialize_article(article, base_url, include_body=True))

    if name == "list_categories":
        counts = dict(
            db.execute(
                select(Article.category_id, func.count(Article.id)).group_by(Article.category_id)
            ).all()
        )
        cats = db.scalars(select(Category).order_by(Category.sort_order, Category.name)).all()
        return _tool_ok({
            "categories": [
                {
                    "id": c.id,
                    "name": c.name,
                    "slug": c.slug,
                    "description": c.description,
                    "accent_color": c.accent_color,
                    "article_count": counts.get(c.id, 0),
                }
                for c in cats
            ]
        })

    if name == "create_category":
        cat_name = str(args.get("name", "")).strip()
        if not cat_name:
            return _tool_err("Parameter 'name' is required.")
        if db.scalar(select(Category).where(func.lower(Category.name) == cat_name.lower())):
            return _tool_err(f"Category '{cat_name}' already exists.")
        slug = ensure_unique_category_slug(db, args.get("slug") or cat_name)
        cat = Category(
            name=cat_name,
            slug=slug,
            description=str(args.get("description", "")).strip(),
            accent_color=str(args.get("accent_color", "#1E4D3B")).strip(),
        )
        db.add(cat)
        db.flush()
        _audit(
            db, admin_user, token, "mcp_admin", "create_category", "category", cat.slug,
            f"Agent created category '{cat.name}'",
        )
        db.commit()
        return _tool_ok({"status": "created", "category": {"id": cat.id, "name": cat.name, "slug": cat.slug}})

    if name == "get_site_stats":
        return _tool_ok({
            "total_articles": db.scalar(select(func.count(Article.id))) or 0,
            "published_articles": db.scalar(select(func.count(Article.id)).where(Article.is_published.is_(True))) or 0,
            "draft_articles": db.scalar(select(func.count(Article.id)).where(Article.is_published.is_(False))) or 0,
            "premium_articles": db.scalar(select(func.count(Article.id)).where(Article.is_premium.is_(True))) or 0,
            "mcp_created_articles": db.scalar(select(func.count(Article.id)).where(Article.created_via_mcp.is_(True))) or 0,
            "total_categories": db.scalar(select(func.count(Category.id))) or 0,
            "total_readers": db.scalar(select(func.count(User.id)).where(User.is_admin.is_(False))) or 0,
        })

    if name == "list_agent_activity":
        limit = max(1, min(int(args.get("limit", 20)), 100))
        logs = db.scalars(
            select(AgentAuditLog).order_by(AgentAuditLog.created_at.desc()).limit(limit)
        ).all()
        return _tool_ok({
            "entries": [
                {
                    "id": log.id,
                    "channel": log.channel,
                    "action": log.action,
                    "target_type": log.target_type,
                    "target_id": log.target_id,
                    "summary": log.summary,
                    "created_at": log.created_at.isoformat() if log.created_at else None,
                }
                for log in logs
            ]
        })

    return _tool_err(f"Unknown admin tool: {name}")


# ---------------------------------------------------------------------------
# JSON-RPC Dispatcher (Streamable HTTP)
# ---------------------------------------------------------------------------

def _rpc_result(req_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _rpc_error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _format_mcp_response(
    request: Request, payload: dict[str, Any] | list[dict[str, Any]], session_id: str | None = None
) -> Response:
    accept = request.headers.get("accept", "")
    headers: dict[str, str] = {}
    if session_id:
        headers["Mcp-Session-Id"] = session_id

    if "text/event-stream" in accept and "application/json" not in accept:
        body = f"event: message\ndata: {json.dumps(payload, default=str)}\n\n"
        return StreamingResponse(iter([body]), media_type="text/event-stream", headers=headers)
    return JSONResponse(content=payload, headers=headers)


async def _handle_mcp_post(
    request: Request,
    db: Session,
    *,
    is_admin_endpoint: bool,
) -> Response:
    auth = get_bearer_auth(request, db)
    if not auth:
        return JSONResponse(
            status_code=401,
            headers={"WWW-Authenticate": 'Bearer realm="Cedarbrook Lantern MCP"'},
            content={
                "jsonrpc": "2.0",
                "id": None,
                "error": {
                    "code": -32001,
                    "message": "Unauthorized. Provide a valid Bearer token in the Authorization header.",
                },
            },
        )
    user, token = auth
    if is_admin_endpoint and not (user.is_admin and token.scope == "admin"):
        return JSONResponse(
            status_code=403,
            content={
                "jsonrpc": "2.0",
                "id": None,
                "error": {
                    "code": -32003,
                    "message": "Forbidden. This endpoint requires an admin-scoped MCP Bearer token.",
                },
            },
        )

    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content=_rpc_error(None, -32700, "Parse error: invalid JSON"))

    if not isinstance(body, dict) or body.get("jsonrpc") != "2.0":
        return JSONResponse(status_code=400, content=_rpc_error(None, -32600, "Invalid JSON-RPC 2.0 request"))

    method = body.get("method")
    req_id = body.get("id")
    params = body.get("params") or {}
    base_url = str(request.base_url).rstrip("/")
    session_id = request.headers.get("mcp-session-id") or uuid.uuid4().hex

    # Notifications have no id
    if method in ("notifications/initialized", "notifications/cancelled") or (
        isinstance(method, str) and method.startswith("notifications/") and req_id is None
    ):
        return Response(status_code=202, headers={"Mcp-Session-Id": session_id})

    if method == "initialize":
        client_version = params.get("protocolVersion", SUPPORTED_PROTOCOL_VERSION)
        server_name = "cedarbrook-lantern-admin-mcp" if is_admin_endpoint else "cedarbrook-lantern-news-mcp"
        instructions = (
            "Publishing desk MCP server for The Cedarbrook Lantern. Create, edit, toggle premium status, and manage categories on behalf of the editor-in-chief."
            if is_admin_endpoint
            else "Newsroom MCP server for The Cedarbrook Lantern. Query latest news, search articles, read full Subscriber Exclusive stories, and fetch briefings."
        )
        capabilities: dict[str, Any] = {"tools": {"listChanged": False}}
        if not is_admin_endpoint:
            capabilities["resources"] = {"subscribe": False, "listChanged": False}
        result = {
            "protocolVersion": client_version if client_version in ("2025-03-26", "2024-11-05") else SUPPORTED_PROTOCOL_VERSION,
            "capabilities": capabilities,
            "serverInfo": {"name": server_name, "version": "1.0.0"},
            "instructions": instructions,
        }
        return _format_mcp_response(request, _rpc_result(req_id, result), session_id=session_id)

    if method == "ping":
        return _format_mcp_response(request, _rpc_result(req_id, {}), session_id=session_id)

    if method == "tools/list":
        tools = ADMIN_TOOLS if is_admin_endpoint else USER_TOOLS
        return _format_mcp_response(request, _rpc_result(req_id, {"tools": tools}), session_id=session_id)

    if method == "tools/call":
        tool_name = params.get("name", "")
        tool_args = params.get("arguments") or {}
        if not isinstance(tool_args, dict):
            return _format_mcp_response(request, _rpc_error(req_id, -32602, "Tool arguments must be an object."), session_id=session_id)
        if is_admin_endpoint:
            tool_result = _execute_admin_tool(tool_name, tool_args, db, user, token, base_url)
        else:
            tool_result = _execute_user_tool(tool_name, tool_args, db, user, base_url)
        return _format_mcp_response(request, _rpc_result(req_id, tool_result), session_id=session_id)

    if not is_admin_endpoint and method == "resources/list":
        rows = db.scalars(
            select(Article)
            .where(Article.is_published.is_(True))
            .order_by(Article.published_at.desc().nullslast())
            .limit(20)
        ).all()
        resources = [
            {
                "uri": "news://latest",
                "name": "Latest News Feed",
                "description": "Most recent published stories from The Cedarbrook Lantern.",
                "mimeType": "application/json",
            },
            {
                "uri": "news://categories",
                "name": "News Categories",
                "description": "All content categories and article counts.",
                "mimeType": "application/json",
            },
        ]
        for a in rows:
            resources.append({
                "uri": f"news://article/{a.slug}",
                "name": a.title,
                "description": a.summary,
                "mimeType": "application/json",
            })
        return _format_mcp_response(request, _rpc_result(req_id, {"resources": resources}), session_id=session_id)

    if not is_admin_endpoint and method == "resources/read":
        uri = str(params.get("uri", ""))
        if uri == "news://latest":
            rows = db.scalars(
                select(Article).options(joinedload(Article.category))
                .where(Article.is_published.is_(True))
                .order_by(Article.published_at.desc().nullslast())
                .limit(20)
            ).all()
            text_out = json.dumps([_serialize_article(a, base_url) for a in rows], indent=2)
        elif uri == "news://categories":
            cats = db.scalars(select(Category).order_by(Category.sort_order, Category.name)).all()
            text_out = json.dumps(
                [{"name": c.name, "slug": c.slug, "description": c.description} for c in cats],
                indent=2,
            )
        elif uri.startswith("news://article/"):
            slug = uri.removeprefix("news://article/").strip()
            article = _find_article(db, slug, include_drafts=False)
            if not article:
                return _format_mcp_response(request, _rpc_error(req_id, -32002, f"Resource not found: {uri}"), session_id=session_id)
            text_out = json.dumps(_serialize_article(article, base_url, include_body=True), indent=2)
        else:
            return _format_mcp_response(request, _rpc_error(req_id, -32002, f"Unknown resource URI: {uri}"), session_id=session_id)
        return _format_mcp_response(
            request,
            _rpc_result(req_id, {"contents": [{"uri": uri, "mimeType": "application/json", "text": text_out}]}),
            session_id=session_id,
        )

    return _format_mcp_response(request, _rpc_error(req_id, -32601, f"Method not found: {method}"), session_id=session_id)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/mcp")
async def mcp_user_post(request: Request, db: Session = Depends(get_db)) -> Response:
    return await _handle_mcp_post(request, db, is_admin_endpoint=False)


@router.get("/mcp")
async def mcp_user_info(request: Request) -> JSONResponse:
    # Informational metadata for browsers/discovery (never leaks tokens or admin URL)
    base = str(request.base_url).rstrip("/")
    return JSONResponse({
        "server": "cedarbrook-lantern-news-mcp",
        "transport": "streamable-http",
        "protocolVersion": SUPPORTED_PROTOCOL_VERSION,
        "endpoint": f"{base}/mcp",
        "authentication": "Authorization: Bearer <reader_token>",
        "how_to_get_token": f"{base}/account",
        "tools": [t["name"] for t in USER_TOOLS],
    })


@router.delete("/mcp")
async def mcp_user_delete() -> Response:
    return Response(status_code=204)


@router.post("/mcp/admin", include_in_schema=False)
async def mcp_admin_post(request: Request, db: Session = Depends(get_db)) -> Response:
    return await _handle_mcp_post(request, db, is_admin_endpoint=True)


@router.delete("/mcp/admin", include_in_schema=False)
async def mcp_admin_delete() -> Response:
    return Response(status_code=204)
