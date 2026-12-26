import asyncio
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import SessionLocal, get_db
from app.markdown_utils import estimate_reading_time_minutes, extract_summary
from app.models import ApiToken, Article, Bookmark, Category, McpActivityLog, User
from app.security import resolve_user_from_token_or_basic, decode_session_cookie_value
from app.seed import ensure_unique_article_slug, get_or_create_category

router = APIRouter(include_in_schema=False)

SUPPORTED_PROTOCOL_VERSIONS = {"2024-11-05", "2025-03-26", "2025-06-18"}
DEFAULT_PROTOCOL_VERSION = "2025-03-26"

# Active SSE sessions for 2024-11-05 HTTP+SSE transport
_SSE_SESSIONS: dict[str, dict[str, Any]] = {}
# Active Streamable HTTP session IDs
_STREAMABLE_SESSIONS: dict[str, dict[str, Any]] = {}


def _authenticate_mcp_request(
    request: Request, db: Session, require_admin: bool = False
) -> tuple[Optional[User], Optional[ApiToken], Optional[JSONResponse]]:
    user, api_token = resolve_user_from_token_or_basic(request, db)

    # Also allow browser session cookie so the in-browser Citizen Press Pass & Admin MCP Playground works seamlessly
    if user is None:
        cookie_val = request.cookies.get(settings.session_cookie_name)
        if cookie_val:
            uid = decode_session_cookie_value(cookie_val)
            if uid is not None:
                user = db.get(User, uid)

    if user is None:
        return (
            None,
            None,
            JSONResponse(
                status_code=401,
                headers={"WWW-Authenticate": 'Bearer realm="Cedarbrook Lantern MCP Wire"'},
                content={
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {
                        "code": -32001,
                        "message": (
                            "Authentication required for Cedarbrook Lantern MCP. "
                            "Create a free reader account to obtain your personal Bearer MCP token."
                        ),
                    },
                },
            ),
        )

    if require_admin and not user.is_admin:
        return (
            None,
            None,
            JSONResponse(
                status_code=403,
                content={
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {
                        "code": -32003,
                        "message": "Forbidden: Administrator Pressroom credentials required for /mcp/admin.",
                    },
                },
            ),
        )

    return user, api_token, None


def _log_mcp_call(
    db: Session, user: User, api_token: Optional[ApiToken], tool_name: str, summary: str
) -> None:
    entry = McpActivityLog(
        user_id=user.id,
        token_id=api_token.id if api_token else None,
        tool_name=tool_name[:100],
        summary=summary[:400],
    )
    db.add(entry)
    db.commit()


def _find_article_by_identifier(
    db: Session, identifier: Any, published_only: bool = True
) -> Optional[Article]:
    if identifier is None:
        return None
    raw = str(identifier).strip()
    if not raw:
        return None
    stmt = select(Article).options(joinedload(Article.category))
    if published_only:
        stmt = stmt.where(Article.is_published.is_(True))
    if raw.isdigit():
        found = db.scalar(stmt.where(Article.id == int(raw)))
        if found:
            return found
    return db.scalar(stmt.where(Article.slug == raw))


def _serialize_article_for_mcp(article: Article, include_full_content: bool = True) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": article.id,
        "slug": article.slug,
        "title": article.title,
        "author": article.author,
        "category": article.category.name if article.category else None,
        "category_slug": article.category.slug if article.category else None,
        "is_premium": article.is_premium,
        "is_featured": article.is_featured,
        "is_published": article.is_published,
        "summary": article.summary,
        "location_tag": article.location_tag,
        "image_url": (
            f"{settings.site_base_url}{article.image_url}"
            if article.image_url and article.image_url.startswith("/")
            else article.image_url
        ),
        "reading_time_minutes": estimate_reading_time_minutes(article.content),
        "url": f"{settings.site_base_url}/article/{article.slug}",
        "published_at": article.published_at.isoformat() if article.published_at else None,
        "views_count": article.views_count,
        "sparks_count": article.sparks_count,
        "created_via": article.created_via,
    }
    if include_full_content:
        data["content"] = article.content
    return data


def _get_tools_catalog(allow_admin_tools: bool) -> list[dict[str, Any]]:
    tools: list[dict[str, Any]] = [
        {
            "name": "get_latest_news",
            "description": (
                "Fetch the latest published articles from The Cedarbrook Lantern, including "
                "Subscriber Exclusive (premium) dispatches unlocked by the user's account."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "category": {
                        "type": "string",
                        "description": "Optional category slug or name filter (e.g., 'investigative-report', 'civic-transit').",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of articles to return (1-50, default 10).",
                        "default": 10,
                    },
                    "premium_only": {
                        "type": "boolean",
                        "description": "If true, only return Subscriber Exclusive premium articles.",
                        "default": False,
                    },
                    "featured_only": {
                        "type": "boolean",
                        "description": "If true, only return front-page featured stories.",
                        "default": False,
                    },
                    "include_full_content": {
                        "type": "boolean",
                        "description": "If true, include the complete Markdown body of each article.",
                        "default": True,
                    },
                },
            },
        },
        {
            "name": "get_article",
            "description": (
                "Retrieve the complete text, metadata, author, and publication details of a specific "
                "Cedarbrook Lantern article by slug or numeric ID (includes premium articles)."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "slug_or_id": {
                        "type": "string",
                        "description": "Article slug (e.g. 'inside-the-mill-creek-runoff-readings-town-hall-kept-out-of-the-packet') or numeric ID.",
                    },
                },
                "required": ["slug_or_id"],
            },
        },
        {
            "name": "search_news",
            "description": "Search Cedarbrook Lantern articles across headlines, authors, locations, and full body text.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search keywords (e.g., 'chromium', 'ferry', 'North Ridge', 'sourdough').",
                    },
                    "category": {
                        "type": "string",
                        "description": "Optional category slug or name to narrow results.",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum results (default 10).",
                        "default": 10,
                    },
                },
                "required": ["query"],
            },
        },
        {
            "name": "list_categories",
            "description": "List all editorial categories/desks on The Cedarbrook Lantern along with article counts.",
            "inputSchema": {
                "type": "object",
                "properties": {},
            },
        },
        {
            "name": "get_daily_briefing",
            "description": (
                "Compile a structured, up-to-date Cedarbrook Valley briefing with top featured headlines, "
                "unlocked Subscriber Exclusive investigations, and civic transit bulletins."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "max_stories": {
                        "type": "integer",
                        "description": "Number of top stories to include in the briefing (default 5).",
                        "default": 5,
                    }
                },
            },
        },
        {
            "name": "manage_reading_list",
            "description": "List, save (bookmark), or remove articles on the user's personal Cedarbrook reading list.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["list", "save", "remove"],
                        "description": "Action to perform on the user's reading list.",
                    },
                    "slug_or_id": {
                        "type": "string",
                        "description": "Article slug or ID (required for 'save' and 'remove').",
                    },
                },
                "required": ["action"],
            },
        },
    ]

    if allow_admin_tools:
        tools.extend(
            [
                {
                    "name": "create_article",
                    "description": (
                        "ADMIN ONLY: Publish or draft a new article on The Cedarbrook Lantern on behalf of the admin. "
                        "Supports toggling Subscriber Exclusive (is_premium) status and creating or assigning categories."
                    ),
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string", "description": "Headline of the article."},
                            "content": {
                                "type": "string",
                                "description": "Full article body in Markdown format (supports headings, tables, blockquotes, lists).",
                            },
                            "category": {
                                "type": "string",
                                "description": "Category name or slug (e.g., 'Investigative Report', 'Community & Events'). Auto-created if new.",
                                "default": "Community & Events",
                            },
                            "author": {
                                "type": "string",
                                "description": "Byline author name.",
                                "default": "Cedarbrook Pressroom Desk",
                            },
                            "summary": {
                                "type": "string",
                                "description": "Optional summary/deck. Auto-extracted from lead paragraph if omitted.",
                            },
                            "is_premium": {
                                "type": "boolean",
                                "description": "Set true to make this a Subscriber Exclusive (premium) article requiring a user account.",
                                "default": False,
                            },
                            "is_featured": {
                                "type": "boolean",
                                "description": "Set true to feature prominently on the landing page.",
                                "default": False,
                            },
                            "is_published": {
                                "type": "boolean",
                                "description": "Set true to publish immediately, or false to save as draft.",
                                "default": True,
                            },
                            "image_url": {
                                "type": "string",
                                "description": "Optional hero image URL or /media/... path.",
                            },
                            "image_alt": {
                                "type": "string",
                                "description": "Optional accessible description/caption for the hero image.",
                            },
                            "location_tag": {
                                "type": "string",
                                "description": "Optional Cedarbrook Valley location label for the dispatch map.",
                            },
                        },
                        "required": ["title", "content"],
                    },
                },
                {
                    "name": "update_article",
                    "description": "ADMIN ONLY: Update an existing article's content, headline, category, or premium status.",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "slug_or_id": {"type": "string", "description": "Target article slug or numeric ID."},
                            "title": {"type": "string"},
                            "content": {"type": "string"},
                            "summary": {"type": "string"},
                            "category": {"type": "string"},
                            "author": {"type": "string"},
                            "is_premium": {"type": "boolean"},
                            "is_featured": {"type": "boolean"},
                            "is_published": {"type": "boolean"},
                            "image_url": {"type": "string"},
                            "image_alt": {"type": "string"},
                            "location_tag": {"type": "string"},
                        },
                        "required": ["slug_or_id"],
                    },
                },
                {
                    "name": "toggle_premium",
                    "description": "ADMIN ONLY: Toggle or explicitly set whether an article is a Premium (Subscriber Exclusive) dispatch.",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "slug_or_id": {"type": "string", "description": "Target article slug or numeric ID."},
                            "is_premium": {
                                "type": "boolean",
                                "description": "Optional explicit boolean. If omitted, flips the current premium state.",
                            },
                        },
                        "required": ["slug_or_id"],
                    },
                },
                {
                    "name": "delete_article",
                    "description": "ADMIN ONLY: Permanently delete an article by slug or numeric ID.",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "slug_or_id": {"type": "string", "description": "Target article slug or numeric ID."}
                        },
                        "required": ["slug_or_id"],
                    },
                },
                {
                    "name": "list_admin_articles",
                    "description": "ADMIN ONLY: List all articles in the newsroom database, including unpublished drafts and metrics.",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "include_drafts": {"type": "boolean", "default": True},
                            "limit": {"type": "integer", "default": 30},
                        },
                    },
                },
            ]
        )

    return tools


def _execute_tool_call(
    db: Session,
    user: User,
    api_token: Optional[ApiToken],
    allow_admin_tools: bool,
    tool_name: str,
    arguments: dict[str, Any],
) -> tuple[dict[str, Any], bool]:
    admin_only_names = {
        "create_article",
        "update_article",
        "toggle_premium",
        "delete_article",
        "list_admin_articles",
    }

    if tool_name in admin_only_names and not (user.is_admin and allow_admin_tools):
        return (
            {
                "error": f"Permission denied: Tool '{tool_name}' requires Administrator Pressroom MCP access."
            },
            True,
        )

    if tool_name == "get_latest_news":
        limit = max(1, min(int(arguments.get("limit", 10)), 50))
        cat_filter = arguments.get("category")
        premium_only = bool(arguments.get("premium_only", False))
        featured_only = bool(arguments.get("featured_only", False))
        include_full = bool(arguments.get("include_full_content", True))

        stmt = (
            select(Article)
            .options(joinedload(Article.category))
            .where(Article.is_published.is_(True))
            .order_by(Article.published_at.desc(), Article.id.desc())
        )
        if cat_filter:
            cat_str = str(cat_filter).strip().lower()
            stmt = stmt.join(Article.category).where(
                or_(func.lower(Category.slug) == cat_str, func.lower(Category.name) == cat_str)
            )
        if premium_only:
            stmt = stmt.where(Article.is_premium.is_(True))
        if featured_only:
            stmt = stmt.where(Article.is_featured.is_(True))

        articles = db.scalars(stmt.limit(limit)).all()
        _log_mcp_call(
            db,
            user,
            api_token,
            "get_latest_news",
            f"Fetched {len(articles)} latest dispatches" + (f" in '{cat_filter}'" if cat_filter else ""),
        )
        return (
            {
                "publication": settings.app_name,
                "authenticated_as": user.username,
                "premium_unlocked": True,
                "count": len(articles),
                "articles": [_serialize_article_for_mcp(a, include_full_content=include_full) for a in articles],
            },
            False,
        )

    if tool_name == "get_article":
        ident = arguments.get("slug_or_id") or arguments.get("slug") or arguments.get("id")
        article = _find_article_by_identifier(db, ident, published_only=not user.is_admin)
        if article is None:
            return ({"error": f"Article '{ident}' not found."}, True)
        article.views_count += 1
        db.commit()
        _log_mcp_call(db, user, api_token, "get_article", f"Read '{article.title}'")
        return (
            {
                "publication": settings.app_name,
                "authenticated_as": user.username,
                "article": _serialize_article_for_mcp(article, include_full_content=True),
            },
            False,
        )

    if tool_name == "search_news":
        query = str(arguments.get("query", "")).strip()
        if not query:
            return ({"error": "Parameter 'query' cannot be empty."}, True)
        limit = max(1, min(int(arguments.get("limit", 10)), 50))
        cat_filter = arguments.get("category")
        pattern = f"%{query}%"

        stmt = (
            select(Article)
            .options(joinedload(Article.category))
            .where(
                Article.is_published.is_(True),
                or_(
                    Article.title.ilike(pattern),
                    Article.summary.ilike(pattern),
                    Article.content.ilike(pattern),
                    Article.author.ilike(pattern),
                    Article.location_tag.ilike(pattern),
                ),
            )
            .order_by(Article.published_at.desc())
        )
        if cat_filter:
            cat_str = str(cat_filter).strip().lower()
            stmt = stmt.join(Article.category).where(
                or_(func.lower(Category.slug) == cat_str, func.lower(Category.name) == cat_str)
            )

        articles = db.scalars(stmt.limit(limit)).all()
        _log_mcp_call(db, user, api_token, "search_news", f"Searched '{query}' ({len(articles)} matches)")
        return (
            {
                "query": query,
                "count": len(articles),
                "articles": [_serialize_article_for_mcp(a, include_full_content=True) for a in articles],
            },
            False,
        )

    if tool_name == "list_categories":
        categories = db.scalars(
            select(Category).order_by(Category.display_order.asc(), Category.name.asc())
        ).all()
        result_cats = []
        for cat in categories:
            pub_articles = [a for a in cat.articles if a.is_published]
            result_cats.append(
                {
                    "id": cat.id,
                    "name": cat.name,
                    "slug": cat.slug,
                    "tagline": cat.tagline,
                    "description": cat.description,
                    "article_count": len(pub_articles),
                    "premium_article_count": sum(1 for a in pub_articles if a.is_premium),
                    "url": f"{settings.site_base_url}/category/{cat.slug}",
                }
            )
        _log_mcp_call(db, user, api_token, "list_categories", f"Listed {len(result_cats)} editorial desks")
        return ({"categories": result_cats}, False)

    if tool_name == "get_daily_briefing":
        max_stories = max(1, min(int(arguments.get("max_stories", 5)), 20))
        all_pub = db.scalars(
            select(Article)
            .options(joinedload(Article.category))
            .where(Article.is_published.is_(True))
            .order_by(Article.published_at.desc())
        ).all()
        featured = [a for a in all_pub if a.is_featured][:max_stories]
        exclusives = [a for a in all_pub if a.is_premium][:max_stories]
        latest = all_pub[:max_stories]

        _log_mcp_call(db, user, api_token, "get_daily_briefing", "Generated personalized Cedarbrook Daily Briefing")
        return (
            {
                "publication": settings.app_name,
                "edition_timestamp": datetime.now(timezone.utc).isoformat(),
                "reader": user.username,
                "press_pass": user.pass_number,
                "top_featured": [_serialize_article_for_mcp(a, include_full_content=True) for a in featured],
                "subscriber_exclusives": [
                    _serialize_article_for_mcp(a, include_full_content=True) for a in exclusives
                ],
                "latest_wire": [_serialize_article_for_mcp(a, include_full_content=False) for a in latest],
            },
            False,
        )

    if tool_name == "manage_reading_list":
        action = str(arguments.get("action", "list")).strip().lower()
        if action == "list":
            bms = db.scalars(
                select(Bookmark)
                .options(joinedload(Bookmark.article).joinedload(Article.category))
                .where(Bookmark.user_id == user.id)
                .order_by(Bookmark.created_at.desc())
            ).all()
            saved = [
                _serialize_article_for_mcp(bm.article, include_full_content=False)
                for bm in bms
                if bm.article and bm.article.is_published
            ]
            _log_mcp_call(db, user, api_token, "manage_reading_list", f"Listed {len(saved)} saved articles")
            return ({"action": "list", "count": len(saved), "saved_articles": saved}, False)

        ident = arguments.get("slug_or_id")
        article = _find_article_by_identifier(db, ident, published_only=True)
        if article is None:
            return ({"error": f"Article '{ident}' not found."}, True)

        existing_bm = db.scalar(
            select(Bookmark).where(Bookmark.user_id == user.id, Bookmark.article_id == article.id)
        )
        if action == "save":
            if existing_bm is None:
                db.add(Bookmark(user_id=user.id, article_id=article.id))
                db.commit()
            _log_mcp_call(db, user, api_token, "manage_reading_list", f"Saved '{article.title}'")
            return ({"action": "save", "saved": True, "article": article.slug}, False)
        if action == "remove":
            if existing_bm is not None:
                db.delete(existing_bm)
                db.commit()
            _log_mcp_call(db, user, api_token, "manage_reading_list", f"Removed '{article.title}'")
            return ({"action": "remove", "removed": True, "article": article.slug}, False)

        return ({"error": f"Unsupported action '{action}'. Use 'list', 'save', or 'remove'."}, True)

    # ---- ADMIN PUBLISHING TOOLS ----
    if tool_name == "create_article":
        title = str(arguments.get("title", "")).strip()
        content = str(arguments.get("content", "")).strip()
        if not title or not content:
            return ({"error": "Both 'title' and 'content' are required to publish an article."}, True)

        cat_name = str(arguments.get("category") or "Community & Events").strip()
        category = get_or_create_category(db, cat_name)
        author = str(arguments.get("author") or user.display_name or "Cedarbrook Pressroom Desk").strip()
        raw_summary = str(arguments.get("summary") or "").strip()
        summary = raw_summary if raw_summary else extract_summary(content, max_chars=250)
        is_premium = bool(arguments.get("is_premium", False))
        is_featured = bool(arguments.get("is_featured", False))
        is_published = bool(arguments.get("is_published", True))
        image_url = str(arguments.get("image_url") or "").strip() or "/media/seed/bridge_lanterns.jpg"
        image_alt = str(arguments.get("image_alt") or "").strip() or f"Editorial illustration for {title}"
        location_tag = str(arguments.get("location_tag") or "").strip() or "Cedarbrook Valley"

        article = Article(
            title=title,
            slug=ensure_unique_article_slug(db, title),
            summary=summary,
            content=content,
            author=author,
            category_id=category.id,
            author_user_id=user.id,
            image_url=image_url,
            image_alt=image_alt,
            location_tag=location_tag,
            map_x=51.0,
            map_y=48.0,
            is_premium=is_premium,
            is_featured=is_featured,
            is_published=is_published,
            created_via="admin_mcp",
            published_at=datetime.now(timezone.utc),
        )
        db.add(article)
        db.commit()
        db.refresh(article)
        # Ensure category relationship is loaded
        article = db.scalar(
            select(Article).options(joinedload(Article.category)).where(Article.id == article.id)
        )
        assert article is not None
        _log_mcp_call(
            db,
            user,
            api_token,
            "create_article",
            f"Published '{article.title}' ({'Premium' if article.is_premium else 'Free'}) via Admin MCP",
        )
        return (
            {
                "status": "created",
                "message": f"Article '{article.title}' published on behalf of admin '{user.username}'.",
                "article": _serialize_article_for_mcp(article, include_full_content=True),
            },
            False,
        )

    if tool_name == "update_article":
        ident = arguments.get("slug_or_id") or arguments.get("slug") or arguments.get("id")
        article = _find_article_by_identifier(db, ident, published_only=False)
        if article is None:
            return ({"error": f"Article '{ident}' not found."}, True)

        if "title" in arguments and arguments["title"] is not None:
            new_title = str(arguments["title"]).strip()
            if new_title:
                article.title = new_title
        if "content" in arguments and arguments["content"] is not None:
            new_content = str(arguments["content"]).strip()
            if new_content:
                article.content = new_content
                if "summary" not in arguments:
                    article.summary = extract_summary(new_content, max_chars=250)
        if "summary" in arguments and arguments["summary"] is not None:
            article.summary = str(arguments["summary"]).strip() or extract_summary(article.content, 250)
        if "category" in arguments and arguments["category"]:
            cat = get_or_create_category(db, str(arguments["category"]))
            article.category_id = cat.id
        if "author" in arguments and arguments["author"]:
            article.author = str(arguments["author"]).strip()
        if "is_premium" in arguments and arguments["is_premium"] is not None:
            article.is_premium = bool(arguments["is_premium"])
        if "is_featured" in arguments and arguments["is_featured"] is not None:
            article.is_featured = bool(arguments["is_featured"])
        if "is_published" in arguments and arguments["is_published"] is not None:
            article.is_published = bool(arguments["is_published"])
        if "image_url" in arguments and arguments["image_url"] is not None:
            article.image_url = str(arguments["image_url"]).strip() or None
        if "image_alt" in arguments and arguments["image_alt"] is not None:
            article.image_alt = str(arguments["image_alt"]).strip() or None
        if "location_tag" in arguments and arguments["location_tag"] is not None:
            article.location_tag = str(arguments["location_tag"]).strip() or None

        db.commit()
        article = db.scalar(
            select(Article).options(joinedload(Article.category)).where(Article.id == article.id)
        )
        assert article is not None
        _log_mcp_call(db, user, api_token, "update_article", f"Updated '{article.title}' via Admin MCP")
        return (
            {
                "status": "updated",
                "article": _serialize_article_for_mcp(article, include_full_content=True),
            },
            False,
        )

    if tool_name == "toggle_premium":
        ident = arguments.get("slug_or_id") or arguments.get("slug") or arguments.get("id")
        article = _find_article_by_identifier(db, ident, published_only=False)
        if article is None:
            return ({"error": f"Article '{ident}' not found."}, True)

        if "is_premium" in arguments and arguments["is_premium"] is not None:
            article.is_premium = bool(arguments["is_premium"])
        else:
            article.is_premium = not article.is_premium

        db.commit()
        _log_mcp_call(
            db,
            user,
            api_token,
            "toggle_premium",
            f"Set premium={article.is_premium} on '{article.title}'",
        )
        return (
            {
                "status": "updated",
                "id": article.id,
                "slug": article.slug,
                "title": article.title,
                "is_premium": article.is_premium,
            },
            False,
        )

    if tool_name == "delete_article":
        ident = arguments.get("slug_or_id") or arguments.get("slug") or arguments.get("id")
        article = _find_article_by_identifier(db, ident, published_only=False)
        if article is None:
            return ({"error": f"Article '{ident}' not found."}, True)

        deleted_slug = article.slug
        deleted_title = article.title
        db.delete(article)
        db.commit()
        _log_mcp_call(db, user, api_token, "delete_article", f"Deleted '{deleted_title}' via Admin MCP")
        return (
            {
                "status": "deleted",
                "slug": deleted_slug,
                "title": deleted_title,
            },
            False,
        )

    if tool_name == "list_admin_articles":
        include_drafts = bool(arguments.get("include_drafts", True))
        limit = max(1, min(int(arguments.get("limit", 30)), 100))
        stmt = select(Article).options(joinedload(Article.category)).order_by(Article.published_at.desc())
        if not include_drafts:
            stmt = stmt.where(Article.is_published.is_(True))
        articles = db.scalars(stmt.limit(limit)).all()
        _log_mcp_call(db, user, api_token, "list_admin_articles", f"Inspected {len(articles)} pressroom articles")
        return (
            {
                "count": len(articles),
                "articles": [_serialize_article_for_mcp(a, include_full_content=False) for a in articles],
            },
            False,
        )

    return ({"error": f"Unknown MCP tool '{tool_name}'."}, True)


def _handle_single_jsonrpc(
    msg: dict[str, Any],
    db: Session,
    user: User,
    api_token: Optional[ApiToken],
    allow_admin_tools: bool,
) -> tuple[Optional[dict[str, Any]], Optional[str]]:
    """Process a single JSON-RPC 2.0 message. Returns (response_dict_or_None_if_notification, new_session_id)."""
    method = msg.get("method")
    has_id = "id" in msg
    req_id = msg.get("id")
    params = msg.get("params") or {}

    if not isinstance(method, str):
        if not has_id:
            return None, None
        return (
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32600, "message": "Invalid JSON-RPC request: missing method."},
            },
            None,
        )

    # JSON-RPC Notifications (no `id`) -> no response payload
    if not has_id:
        return None, None

    if method == "initialize":
        requested_version = str(params.get("protocolVersion", DEFAULT_PROTOCOL_VERSION))
        negotiated_version = (
            requested_version if requested_version in SUPPORTED_PROTOCOL_VERSIONS else DEFAULT_PROTOCOL_VERSION
        )
        new_session_id = str(uuid.uuid4())
        _STREAMABLE_SESSIONS[new_session_id] = {
            "user_id": user.id,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        role_desc = (
            "Pressroom Administrator (full read + publish/edit/toggle-premium access)"
            if (user.is_admin and allow_admin_tools)
            else "Citizen Reader Pass (full read access including Subscriber Exclusive articles)"
        )
        return (
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": negotiated_version,
                    "capabilities": {
                        "tools": {"listChanged": False},
                        "resources": {"subscribe": False, "listChanged": False},
                        "prompts": {"listChanged": False},
                    },
                    "serverInfo": {
                        "name": "cedarbrook-lantern-mcp",
                        "version": "1.0.0",
                    },
                    "instructions": (
                        f"Connected to The Cedarbrook Lantern MCP Wire as '{user.username}' [{role_desc}]. "
                        "Use tools to query up-to-date Cedarbrook news, search investigations, or (for admins) publish articles."
                    ),
                },
            },
            new_session_id,
        )

    if method == "ping":
        return ({"jsonrpc": "2.0", "id": req_id, "result": {}}, None)

    if method == "tools/list":
        return (
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"tools": _get_tools_catalog(allow_admin_tools=allow_admin_tools)},
            },
            None,
        )

    if method == "tools/call":
        tool_name = str(params.get("name", ""))
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            return (
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": "Tool arguments must be a JSON object."},
                },
                None,
            )
        payload, is_err = _execute_tool_call(
            db=db,
            user=user,
            api_token=api_token,
            allow_admin_tools=allow_admin_tools,
            tool_name=tool_name,
            arguments=arguments,
        )
        return (
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(payload, indent=2, ensure_ascii=False),
                        }
                    ],
                    "structuredContent": payload,
                    "isError": is_err,
                },
            },
            None,
        )

    if method == "resources/list":
        latest_articles = db.scalars(
            select(Article).where(Article.is_published.is_(True)).order_by(Article.published_at.desc()).limit(15)
        ).all()
        resources = [
            {
                "uri": "news://cedarbrook/latest",
                "name": "Cedarbrook Lantern — Latest Dispatches Feed",
                "description": "Up-to-date headlines, summaries, and metadata from Cedarbrook.",
                "mimeType": "application/json",
            },
            {
                "uri": "news://cedarbrook/categories",
                "name": "Cedarbrook Lantern — Editorial Category Desks",
                "description": "Directory of all newspaper sections and article counts.",
                "mimeType": "application/json",
            },
        ]
        for art in latest_articles:
            resources.append(
                {
                    "uri": f"news://cedarbrook/article/{art.slug}",
                    "name": art.title,
                    "description": f"{'[Subscriber Exclusive] ' if art.is_premium else ''}By {art.author} — {art.summary[:120]}",
                    "mimeType": "text/markdown",
                }
            )
        return ({"jsonrpc": "2.0", "id": req_id, "result": {"resources": resources}}, None)

    if method == "resources/templates/list":
        return (
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "resourceTemplates": [
                        {
                            "uriTemplate": "news://cedarbrook/article/{slug}",
                            "name": "Cedarbrook Article by Slug",
                            "description": "Read the full Markdown text of any published Cedarbrook Lantern article.",
                            "mimeType": "text/markdown",
                        }
                    ]
                },
            },
            None,
        )

    if method == "resources/read":
        uri = str(params.get("uri", ""))
        if uri == "news://cedarbrook/latest":
            payload, _ = _execute_tool_call(
                db, user, api_token, allow_admin_tools, "get_latest_news", {"limit": 10}
            )
            return (
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "contents": [
                            {
                                "uri": uri,
                                "mimeType": "application/json",
                                "text": json.dumps(payload, indent=2, ensure_ascii=False),
                            }
                        ]
                    },
                },
                None,
            )
        if uri == "news://cedarbrook/categories":
            payload, _ = _execute_tool_call(db, user, api_token, allow_admin_tools, "list_categories", {})
            return (
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "contents": [
                            {
                                "uri": uri,
                                "mimeType": "application/json",
                                "text": json.dumps(payload, indent=2, ensure_ascii=False),
                            }
                        ]
                    },
                },
                None,
            )
        if uri.startswith("news://cedarbrook/article/"):
            slug = uri.removeprefix("news://cedarbrook/article/").strip("/")
            article = _find_article_by_identifier(db, slug, published_only=not user.is_admin)
            if article is None:
                return (
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "error": {"code": -32002, "message": f"Resource '{uri}' not found."},
                    },
                    None,
                )
            md_doc = (
                f"# {article.title}\n\n"
                f"*By {article.author} · {article.category.name if article.category else 'News'}"
                f"{' · Subscriber Exclusive' if article.is_premium else ''}*\n\n"
                f"{article.content}"
            )
            return (
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "contents": [
                            {
                                "uri": uri,
                                "mimeType": "text/markdown",
                                "text": md_doc,
                            }
                        ]
                    },
                },
                None,
            )
        return (
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32002, "message": f"Unknown resource URI '{uri}'."},
            },
            None,
        )

    if method == "prompts/list":
        prompts = [
            {
                "name": "morning_valley_briefing",
                "description": "Summarize today's most important Cedarbrook news and subscriber investigations.",
                "arguments": [
                    {
                        "name": "focus_topic",
                        "description": "Optional topic focus (e.g., water quality, ferry transit, trails).",
                        "required": False,
                    }
                ],
            }
        ]
        if allow_admin_tools:
            prompts.append(
                {
                    "name": "publish_editorial_dispatch",
                    "description": "Draft and publish a Cedarbrook Lantern article using the create_article tool.",
                    "arguments": [
                        {"name": "topic", "description": "Story assignment or notes.", "required": True},
                        {
                            "name": "is_premium",
                            "description": "Whether to mark as Subscriber Exclusive ('true' or 'false').",
                            "required": False,
                        },
                    ],
                }
            )
        return ({"jsonrpc": "2.0", "id": req_id, "result": {"prompts": prompts}}, None)

    if method == "prompts/get":
        pname = str(params.get("name", ""))
        pargs = params.get("arguments") or {}
        if pname == "morning_valley_briefing":
            focus = pargs.get("focus_topic")
            focus_clause = f" Pay special attention to stories related to '{focus}'." if focus else ""
            return (
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "description": "Cedarbrook Morning Briefing prompt",
                        "messages": [
                            {
                                "role": "user",
                                "content": {
                                    "type": "text",
                                    "text": (
                                        "Call `get_daily_briefing` on The Cedarbrook Lantern MCP server and "
                                        "present a crisp morning news briefing with key takeaways, civic dates, "
                                        f"and highlights from Subscriber Exclusive investigations.{focus_clause}"
                                    ),
                                },
                            }
                        ],
                    },
                },
                None,
            )
        if pname == "publish_editorial_dispatch" and allow_admin_tools:
            topic = pargs.get("topic", "Cedarbrook breaking news")
            prem = pargs.get("is_premium", "false")
            return (
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "description": "Pressroom Admin Publishing prompt",
                        "messages": [
                            {
                                "role": "user",
                                "content": {
                                    "type": "text",
                                    "text": (
                                        f"Write a well-reported Cedarbrook Lantern article about: {topic}. "
                                        f"Then publish it via the `create_article` MCP tool with is_premium={prem}."
                                    ),
                                },
                            }
                        ],
                    },
                },
                None,
            )
        return (
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": f"Unknown prompt '{pname}'."},
            },
            None,
        )

    return (
        {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method '{method}' not found."},
        },
        None,
    )


async def _handle_streamable_http_post(
    request: Request, db: Session, require_admin: bool, allow_admin_tools_if_admin: bool
) -> Response:
    user, api_token, auth_err = _authenticate_mcp_request(request, db, require_admin=require_admin)
    if auth_err is not None or user is None:
        return auth_err  # type: ignore[return-value]

    try:
        body = await request.json()
    except Exception:
        return JSONResponse(
            status_code=400,
            content={
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error: invalid JSON payload."},
            },
        )

    allow_admin = bool(user.is_admin and allow_admin_tools_if_admin)
    session_id_header = request.headers.get("mcp-session-id")

    if isinstance(body, list):
        if not body:
            return JSONResponse(
                status_code=400,
                content={
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32600, "message": "Invalid Request: empty batch."},
                },
            )
        responses: list[dict[str, Any]] = []
        created_sid: Optional[str] = None
        for item in body:
            if not isinstance(item, dict):
                responses.append(
                    {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32600, "message": "Invalid JSON-RPC batch item."},
                    }
                )
                continue
            resp, new_sid = _handle_single_jsonrpc(item, db, user, api_token, allow_admin)
            if new_sid:
                created_sid = new_sid
            if resp is not None:
                responses.append(resp)

        headers = {}
        if created_sid or session_id_header:
            headers["Mcp-Session-Id"] = created_sid or session_id_header  # type: ignore[assignment]
        if not responses:
            return Response(status_code=202, headers=headers)
        return JSONResponse(status_code=200, content=responses, headers=headers)

    if not isinstance(body, dict):
        return JSONResponse(
            status_code=400,
            content={
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Invalid JSON-RPC message."},
            },
        )

    resp, new_sid = _handle_single_jsonrpc(body, db, user, api_token, allow_admin)
    headers = {}
    effective_sid = new_sid or session_id_header
    if effective_sid:
        headers["Mcp-Session-Id"] = effective_sid

    if resp is None:
        return Response(status_code=202, headers=headers)
    return JSONResponse(status_code=200, content=resp, headers=headers)


def _handle_streamable_http_get(request: Request, db: Session, require_admin: bool) -> Response:
    user, _, auth_err = _authenticate_mcp_request(request, db, require_admin=require_admin)
    if auth_err is not None or user is None:
        return auth_err  # type: ignore[return-value]

    accept = request.headers.get("accept", "")
    if "text/event-stream" in accept:
        # Per MCP Streamable HTTP specification (Section 2.2), returning 405 cleanly signals
        # that responses are delivered synchronously on POST without an unsolicited GET push stream.
        return Response(status_code=405, headers={"Allow": "POST, DELETE"})

    return JSONResponse(
        status_code=200,
        content={
            "server": "cedarbrook-lantern-mcp",
            "version": "1.0.0",
            "transport": "streamable-http",
            "sse_legacy_endpoint": "/mcp/sse",
            "authenticated_user": user.username,
            "role": "admin" if user.is_admin else "reader",
        },
    )


def _handle_streamable_http_delete(request: Request, db: Session, require_admin: bool) -> Response:
    user, _, auth_err = _authenticate_mcp_request(request, db, require_admin=require_admin)
    if auth_err is not None or user is None:
        return auth_err  # type: ignore[return-value]
    sid = request.headers.get("mcp-session-id")
    if sid:
        _STREAMABLE_SESSIONS.pop(sid, None)
    return Response(status_code=204)


# ---- Streamable HTTP Endpoints: /mcp (unified), /mcp/user, /mcp/admin ----


@router.post("/mcp")
async def mcp_unified_post(request: Request, db: Session = Depends(get_db)) -> Response:
    return await _handle_streamable_http_post(
        request, db, require_admin=False, allow_admin_tools_if_admin=True
    )


@router.get("/mcp")
def mcp_unified_get(request: Request, db: Session = Depends(get_db)) -> Response:
    return _handle_streamable_http_get(request, db, require_admin=False)


@router.delete("/mcp")
def mcp_unified_delete(request: Request, db: Session = Depends(get_db)) -> Response:
    return _handle_streamable_http_delete(request, db, require_admin=False)


@router.post("/mcp/user")
async def mcp_user_post(request: Request, db: Session = Depends(get_db)) -> Response:
    return await _handle_streamable_http_post(
        request, db, require_admin=False, allow_admin_tools_if_admin=False
    )


@router.get("/mcp/user")
def mcp_user_get(request: Request, db: Session = Depends(get_db)) -> Response:
    return _handle_streamable_http_get(request, db, require_admin=False)


@router.delete("/mcp/user")
def mcp_user_delete(request: Request, db: Session = Depends(get_db)) -> Response:
    return _handle_streamable_http_delete(request, db, require_admin=False)


@router.post("/mcp/admin")
async def mcp_admin_post(request: Request, db: Session = Depends(get_db)) -> Response:
    return await _handle_streamable_http_post(
        request, db, require_admin=True, allow_admin_tools_if_admin=True
    )


@router.get("/mcp/admin")
def mcp_admin_get(request: Request, db: Session = Depends(get_db)) -> Response:
    return _handle_streamable_http_get(request, db, require_admin=True)


@router.delete("/mcp/admin")
def mcp_admin_delete(request: Request, db: Session = Depends(get_db)) -> Response:
    return _handle_streamable_http_delete(request, db, require_admin=True)


# ---- Legacy HTTP + SSE Transport (MCP 2024-11-05): /mcp/sse, /mcp/user/sse, /mcp/admin/sse ----


async def _open_sse_stream(
    request: Request, db: Session, require_admin: bool, allow_admin_tools_if_admin: bool
) -> Response:
    user, api_token, auth_err = _authenticate_mcp_request(request, db, require_admin=require_admin)
    if auth_err is not None or user is None:
        return auth_err  # type: ignore[return-value]

    session_id = str(uuid.uuid4())
    queue: asyncio.Queue[Optional[str]] = asyncio.Queue()
    _SSE_SESSIONS[session_id] = {
        "queue": queue,
        "user_id": user.id,
        "token_id": api_token.id if api_token else None,
        "allow_admin_tools": bool(user.is_admin and allow_admin_tools_if_admin),
    }

    endpoint_url = f"/mcp/messages?session_id={session_id}"

    async def event_generator():
        try:
            yield f"event: endpoint\ndata: {endpoint_url}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=15.0)
                    if msg is None:
                        break
                    yield f"event: message\ndata: {msg}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            _SSE_SESSIONS.pop(session_id, None)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/mcp/sse")
async def mcp_sse_unified(request: Request, db: Session = Depends(get_db)) -> Response:
    return await _open_sse_stream(request, db, require_admin=False, allow_admin_tools_if_admin=True)


@router.get("/mcp/user/sse")
async def mcp_sse_user(request: Request, db: Session = Depends(get_db)) -> Response:
    return await _open_sse_stream(request, db, require_admin=False, allow_admin_tools_if_admin=False)


@router.get("/mcp/admin/sse")
async def mcp_sse_admin(request: Request, db: Session = Depends(get_db)) -> Response:
    return await _open_sse_stream(request, db, require_admin=True, allow_admin_tools_if_admin=True)


@router.post("/mcp/messages")
async def mcp_sse_messages(request: Request, session_id: str) -> Response:
    session_info = _SSE_SESSIONS.get(session_id)
    if session_info is None:
        return JSONResponse(
            status_code=404,
            content={"error": f"Unknown or expired MCP SSE session '{session_id}'."},
        )

    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"error": "Invalid JSON body."})

    queue: asyncio.Queue[Optional[str]] = session_info["queue"]
    allow_admin = bool(session_info["allow_admin_tools"])

    with SessionLocal() as db:
        user = db.get(User, int(session_info["user_id"]))
        if user is None:
            return JSONResponse(status_code=401, content={"error": "Session user no longer exists."})
        api_token = (
            db.get(ApiToken, int(session_info["token_id"]))
            if session_info.get("token_id") is not None
            else None
        )

        items = body if isinstance(body, list) else [body]
        for item in items:
            if not isinstance(item, dict):
                continue
            resp, _ = _handle_single_jsonrpc(item, db, user, api_token, allow_admin)
            if resp is not None:
                await queue.put(json.dumps(resp, ensure_ascii=False))

    return Response(status_code=202)
