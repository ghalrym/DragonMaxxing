import json
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import (
    ensure_unique_article_slug,
    ensure_unique_category_slug,
    find_article_by_slug_or_id,
    get_optional_user,
    resolve_category,
)
from app.markdown_utils import estimate_reading_time, extract_summary
from app.models import ApiToken, Article, Bookmark, Category, User

router = APIRouter(tags=["MCP over HTTP"])

SUPPORTED_PROTOCOL_VERSIONS = {"2025-06-18", "2025-03-26", "2024-11-05"}
DEFAULT_PROTOCOL_VERSION = "2025-03-26"

READER_TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_latest_news",
        "description": (
            "Fetch the most up-to-date news articles from The Cedarbrook Lantern, "
            "including full Subscriber Exclusive articles unlocked by your account."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "description": "Number of latest articles to return (1-50, default 10).",
                    "default": 10,
                    "minimum": 1,
                    "maximum": 50,
                },
                "category": {
                    "type": "string",
                    "description": "Optional category slug or name filter.",
                },
                "only_premium": {
                    "type": "boolean",
                    "description": "If true, return only Subscriber Exclusive articles.",
                    "default": False,
                },
                "include_content": {
                    "type": "boolean",
                    "description": "Include full article markdown body (default true).",
                    "default": True,
                },
            },
        },
    },
    {
        "name": "get_article",
        "description": "Read the complete text, metadata, and details of a specific article by slug or numeric ID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "slug_or_id": {
                    "type": "string",
                    "description": "Article slug or numeric ID.",
                }
            },
            "required": ["slug_or_id"],
        },
    },
    {
        "name": "search_news",
        "description": "Search across all Cedarbrook Lantern articles (free and Subscriber Exclusive) by keyword.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search terms to match against titles, summaries, body text, and authors.",
                },
                "category": {
                    "type": "string",
                    "description": "Optional category slug or name filter.",
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of results (1-30, default 10).",
                    "default": 10,
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "list_categories",
        "description": "List all news sections/categories on The Cedarbrook Lantern with article counts.",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "get_my_briefing",
        "description": (
            "Generate a personalized news briefing tailored to the authenticated reader's "
            "preferred categories and saved Clipping Box bookmarks."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of stories in the briefing (1-20, default 6).",
                    "default": 6,
                }
            },
        },
    },
]

ADMIN_TOOLS: list[dict[str, Any]] = [
    {
        "name": "create_article",
        "description": "Publish a new article on The Cedarbrook Lantern on behalf of the admin.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Article headline."},
                "content": {"type": "string", "description": "Full Markdown body of the article."},
                "category": {
                    "type": "string",
                    "description": "Category slug or name (auto-created if it does not yet exist).",
                },
                "author": {
                    "type": "string",
                    "description": "Author byline name (defaults to 'Cedarbrook Lantern Staff').",
                },
                "summary": {
                    "type": "string",
                    "description": "Optional short excerpt/deck (auto-generated if omitted).",
                },
                "is_premium": {
                    "type": "boolean",
                    "description": "Whether this article is a Subscriber Exclusive (requires free account).",
                    "default": False,
                },
                "is_featured": {
                    "type": "boolean",
                    "description": "Feature this story prominently on the front page.",
                    "default": False,
                },
                "image_url": {
                    "type": "string",
                    "description": "Optional hero image URL (e.g. '/uploads/...').",
                },
                "image_caption": {
                    "type": "string",
                    "description": "Optional caption for the hero image.",
                },
                "slug": {
                    "type": "string",
                    "description": "Optional custom URL slug.",
                },
            },
            "required": ["title", "content", "category"],
        },
    },
    {
        "name": "update_article",
        "description": "Update an existing article's headline, body, category, author, or premium status.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "slug_or_id": {"type": "string", "description": "Article slug or numeric ID."},
                "title": {"type": "string"},
                "content": {"type": "string"},
                "category": {"type": "string"},
                "author": {"type": "string"},
                "summary": {"type": "string"},
                "is_premium": {"type": "boolean"},
                "is_featured": {"type": "boolean"},
                "image_url": {"type": "string"},
                "image_caption": {"type": "string"},
            },
            "required": ["slug_or_id"],
        },
    },
    {
        "name": "toggle_article_premium",
        "description": "Toggle or explicitly set whether an article is a Subscriber Exclusive (premium).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "slug_or_id": {"type": "string", "description": "Article slug or numeric ID."},
                "is_premium": {
                    "type": "boolean",
                    "description": "Explicit true/false value; omit to flip the current setting.",
                },
            },
            "required": ["slug_or_id"],
        },
    },
    {
        "name": "delete_article",
        "description": "Delete an article from The Cedarbrook Lantern.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "slug_or_id": {"type": "string", "description": "Article slug or numeric ID."},
            },
            "required": ["slug_or_id"],
        },
    },
    {
        "name": "create_category",
        "description": "Create a new editorial category/section.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Display name of the category."},
                "description": {"type": "string", "description": "Short editorial description."},
                "accent_color": {
                    "type": "string",
                    "description": "Hex accent color (e.g. '#1B3B2B').",
                },
                "slug": {"type": "string", "description": "Optional URL slug."},
            },
            "required": ["name"],
        },
    },
    {
        "name": "get_newsroom_stats",
        "description": "Get live newsroom metrics: articles, premium stories, categories, readers, and active MCP keys.",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
]

ADMIN_TOOL_NAMES = {tool["name"] for tool in ADMIN_TOOLS}


def _jsonrpc_result(req_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(req_id: Any, code: int, message: str, data: Any = None) -> dict[str, Any]:
    err: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": "2.0", "id": req_id, "error": err}


def _article_dict(article: Article, include_content: bool = True) -> dict[str, Any]:
    data = {
        "id": article.id,
        "title": article.title,
        "slug": article.slug,
        "category": article.category.name,
        "category_slug": article.category.slug,
        "author": article.author_name,
        "is_premium": article.is_premium,
        "is_featured": article.is_featured,
        "reading_time_minutes": article.reading_time_minutes,
        "summary": article.summary,
        "image_url": article.image_url,
        "image_caption": article.image_caption,
        "published_at": article.published_at.isoformat(),
        "url": f"/articles/{article.slug}",
    }
    if include_content:
        data["content"] = article.content
    return data


def _tool_ok(payload: Any) -> dict[str, Any]:
    text_body = json.dumps(payload, indent=2, default=str)
    return {
        "content": [{"type": "text", "text": text_body}],
        "isError": False,
    }


def _tool_err(message: str) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": json.dumps({"error": message})}],
        "isError": True,
    }


def _execute_tool(name: str, args: dict[str, Any], user: User, db: Session) -> dict[str, Any]:
    if name in ADMIN_TOOL_NAMES and not user.is_admin:
        raise PermissionError(f"Admin privileges are required to invoke '{name}'.")

    if name == "get_latest_news":
        limit = max(1, min(int(args.get("limit", 10)), 50))
        category = args.get("category")
        only_premium = bool(args.get("only_premium", False))
        include_content = bool(args.get("include_content", True))

        stmt = select(Article).options(joinedload(Article.category))
        if category:
            cat = resolve_category(db, category_slug=str(category), category_name=str(category))
            if not cat:
                return _tool_ok({"articles": [], "note": f"No category matched '{category}'."})
            stmt = stmt.where(Article.category_id == cat.id)
        if only_premium:
            stmt = stmt.where(Article.is_premium.is_(True))

        articles = db.scalars(stmt.order_by(desc(Article.published_at)).limit(limit)).all()
        return _tool_ok(
            {
                "publication": "The Cedarbrook Lantern",
                "reader": user.username,
                "premium_access": True,
                "count": len(articles),
                "articles": [_article_dict(a, include_content=include_content) for a in articles],
            }
        )

    if name == "get_article":
        slug_or_id = args.get("slug_or_id")
        if slug_or_id is None or str(slug_or_id).strip() == "":
            return _tool_err("Parameter 'slug_or_id' is required.")
        article = find_article_by_slug_or_id(db, str(slug_or_id))
        if not article:
            return _tool_err(f"Article '{slug_or_id}' not found.")
        _ = article.category
        return _tool_ok(_article_dict(article, include_content=True))

    if name == "search_news":
        query = str(args.get("query", "")).strip()
        if not query:
            return _tool_err("Parameter 'query' is required.")
        limit = max(1, min(int(args.get("limit", 10)), 30))
        category = args.get("category")

        term = f"%{query}%"
        stmt = (
            select(Article)
            .options(joinedload(Article.category))
            .where(
                or_(
                    Article.title.ilike(term),
                    Article.summary.ilike(term),
                    Article.content.ilike(term),
                    Article.author_name.ilike(term),
                )
            )
        )
        if category:
            cat = resolve_category(db, category_slug=str(category), category_name=str(category))
            if cat:
                stmt = stmt.where(Article.category_id == cat.id)
        articles = db.scalars(stmt.order_by(desc(Article.published_at)).limit(limit)).all()
        return _tool_ok(
            {
                "query": query,
                "count": len(articles),
                "articles": [_article_dict(a, include_content=True) for a in articles],
            }
        )

    if name == "list_categories":
        rows = db.execute(
            select(Category, func.count(Article.id))
            .outerjoin(Article, Article.category_id == Category.id)
            .group_by(Category.id)
            .order_by(Category.display_order, Category.name)
        ).all()
        return _tool_ok(
            {
                "categories": [
                    {
                        "id": c.id,
                        "name": c.name,
                        "slug": c.slug,
                        "description": c.description,
                        "article_count": cnt,
                    }
                    for c, cnt in rows
                ]
            }
        )

    if name == "get_my_briefing":
        limit = max(1, min(int(args.get("limit", 6)), 20))
        preferred = list(user.preferred_categories or [])
        stmt = select(Article).options(joinedload(Article.category))
        if preferred:
            cat_ids = db.scalars(select(Category.id).where(Category.slug.in_(preferred))).all()
            if cat_ids:
                stmt = stmt.where(Article.category_id.in_(cat_ids))
        stories = db.scalars(stmt.order_by(desc(Article.published_at)).limit(limit)).all()
        saved_ids = db.scalars(
            select(Bookmark.article_id).where(Bookmark.user_id == user.id)
        ).all()
        saved_articles = []
        if saved_ids:
            saved_articles = db.scalars(
                select(Article)
                .options(joinedload(Article.category))
                .where(Article.id.in_(saved_ids))
                .order_by(desc(Article.published_at))
            ).all()
        return _tool_ok(
            {
                "reader": user.username,
                "preferred_categories": preferred,
                "briefing_stories": [_article_dict(a, include_content=True) for a in stories],
                "saved_clippings": [
                    _article_dict(a, include_content=False) for a in saved_articles
                ],
            }
        )

    # --- Admin-Only Tools ---

    if name == "create_article":
        title = str(args.get("title", "")).strip()
        content = str(args.get("content", "")).strip()
        cat_input = str(args.get("category", "")).strip()
        if not title or not content or not cat_input:
            return _tool_err("Parameters 'title', 'content', and 'category' are required.")

        category = resolve_category(
            db, category_slug=cat_input, category_name=cat_input, auto_create=True
        )
        assert category is not None
        slug = ensure_unique_article_slug(db, str(args.get("slug") or title))
        summary = str(args.get("summary") or "").strip() or extract_summary(content)
        article = Article(
            title=title,
            slug=slug,
            summary=summary,
            content=content,
            author_name=str(args.get("author") or "Cedarbrook Lantern Staff").strip(),
            image_url=args.get("image_url") or None,
            image_caption=args.get("image_caption") or None,
            is_premium=bool(args.get("is_premium", False)),
            is_featured=bool(args.get("is_featured", False)),
            reading_time_minutes=estimate_reading_time(content),
            category_id=category.id,
            created_by_id=user.id,
        )
        db.add(article)
        db.commit()
        db.refresh(article)
        _ = article.category
        return _tool_ok(
            {
                "status": "published",
                "article": _article_dict(article, include_content=True),
            }
        )

    if name == "update_article":
        slug_or_id = args.get("slug_or_id")
        if not slug_or_id:
            return _tool_err("Parameter 'slug_or_id' is required.")
        article = find_article_by_slug_or_id(db, str(slug_or_id))
        if not article:
            return _tool_err(f"Article '{slug_or_id}' not found.")

        if args.get("title"):
            article.title = str(args["title"]).strip()
        if args.get("content"):
            article.content = str(args["content"]).strip()
            article.reading_time_minutes = estimate_reading_time(article.content)
        if args.get("summary") is not None:
            article.summary = str(args["summary"]).strip() or extract_summary(article.content)
        if args.get("author"):
            article.author_name = str(args["author"]).strip()
        if "is_premium" in args and args["is_premium"] is not None:
            article.is_premium = bool(args["is_premium"])
        if "is_featured" in args and args["is_featured"] is not None:
            article.is_featured = bool(args["is_featured"])
        if "image_url" in args:
            article.image_url = args["image_url"] or None
        if "image_caption" in args:
            article.image_caption = args["image_caption"] or None
        if args.get("category"):
            cat = resolve_category(
                db,
                category_slug=str(args["category"]),
                category_name=str(args["category"]),
                auto_create=True,
            )
            if cat:
                article.category_id = cat.id

        db.commit()
        db.refresh(article)
        _ = article.category
        return _tool_ok({"status": "updated", "article": _article_dict(article, include_content=True)})

    if name == "toggle_article_premium":
        slug_or_id = args.get("slug_or_id")
        if not slug_or_id:
            return _tool_err("Parameter 'slug_or_id' is required.")
        article = find_article_by_slug_or_id(db, str(slug_or_id))
        if not article:
            return _tool_err(f"Article '{slug_or_id}' not found.")
        if "is_premium" in args and args["is_premium"] is not None:
            article.is_premium = bool(args["is_premium"])
        else:
            article.is_premium = not article.is_premium
        db.commit()
        db.refresh(article)
        _ = article.category
        return _tool_ok(
            {
                "status": "updated",
                "slug": article.slug,
                "title": article.title,
                "is_premium": article.is_premium,
            }
        )

    if name == "delete_article":
        slug_or_id = args.get("slug_or_id")
        if not slug_or_id:
            return _tool_err("Parameter 'slug_or_id' is required.")
        article = find_article_by_slug_or_id(db, str(slug_or_id))
        if not article:
            return _tool_err(f"Article '{slug_or_id}' not found.")
        deleted_info = {"id": article.id, "slug": article.slug, "title": article.title}
        db.delete(article)
        db.commit()
        return _tool_ok({"status": "deleted", "article": deleted_info})

    if name == "create_category":
        cat_name = str(args.get("name", "")).strip()
        if not cat_name:
            return _tool_err("Parameter 'name' is required.")
        existing = db.scalar(select(Category).where(func.lower(Category.name) == cat_name.lower()))
        if existing:
            return _tool_err(f"Category '{cat_name}' already exists (slug: '{existing.slug}').")
        cat = Category(
            name=cat_name,
            slug=ensure_unique_category_slug(db, str(args.get("slug") or cat_name)),
            description=str(args.get("description") or "").strip(),
            accent_color=str(args.get("accent_color") or "#1B3B2B").strip(),
        )
        db.add(cat)
        db.commit()
        db.refresh(cat)
        return _tool_ok(
            {
                "status": "created",
                "category": {
                    "id": cat.id,
                    "name": cat.name,
                    "slug": cat.slug,
                    "description": cat.description,
                },
            }
        )

    if name == "get_newsroom_stats":
        total_articles = db.scalar(select(func.count(Article.id))) or 0
        premium_articles = (
            db.scalar(select(func.count(Article.id)).where(Article.is_premium.is_(True))) or 0
        )
        total_categories = db.scalar(select(func.count(Category.id))) or 0
        total_readers = db.scalar(select(func.count(User.id)).where(User.is_admin.is_(False))) or 0
        active_tokens = (
            db.scalar(select(func.count(ApiToken.id)).where(ApiToken.is_active.is_(True))) or 0
        )
        return _tool_ok(
            {
                "total_articles": total_articles,
                "premium_articles": premium_articles,
                "free_articles": total_articles - premium_articles,
                "total_categories": total_categories,
                "total_readers": total_readers,
                "active_mcp_tokens": active_tokens,
            }
        )

    raise KeyError(f"Unknown tool '{name}'.")


def _handle_jsonrpc_message(
    msg: dict[str, Any],
    user: User,
    db: Session,
) -> tuple[dict[str, Any] | None, str | None]:
    """Process one JSON-RPC 2.0 MCP message. Returns (response_or_none, new_session_id)."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
        return _jsonrpc_error(msg.get("id") if isinstance(msg, dict) else None, -32600, "Invalid JSON-RPC 2.0 request."), None

    req_id = msg.get("id")
    method = msg["method"]
    params = msg.get("params") or {}
    is_notification = "id" not in msg

    if method == "initialize":
        requested_ver = params.get("protocolVersion")
        negotiated_ver = (
            requested_ver if requested_ver in SUPPORTED_PROTOCOL_VERSIONS else DEFAULT_PROTOCOL_VERSION
        )
        role_label = "admin-publisher" if user.is_admin else "reader"
        session_id = uuid.uuid4().hex
        result = {
            "protocolVersion": negotiated_ver,
            "capabilities": {
                "tools": {"listChanged": False},
                "resources": {"subscribe": False, "listChanged": False},
                "prompts": {"listChanged": False},
            },
            "serverInfo": {
                "name": "The Cedarbrook Lantern MCP",
                "version": "1.0.0",
            },
            "instructions": (
                f"Connected to The Cedarbrook Lantern as '{user.username}' ({role_label}). "
                + (
                    "You have full reader access PLUS admin publishing tools (create_article, update_article, toggle_article_premium, delete_article, create_category)."
                    if user.is_admin
                    else "You have full reader access to all free and Subscriber Exclusive articles via get_latest_news, get_article, search_news, list_categories, and get_my_briefing."
                )
            ),
        }
        return _jsonrpc_result(req_id, result), session_id

    if method in ("notifications/initialized", "notifications/cancelled"):
        return None, None

    if is_notification:
        return None, None

    if method == "ping":
        return _jsonrpc_result(req_id, {}), None

    if method == "tools/list":
        tools = list(READER_TOOLS) + (list(ADMIN_TOOLS) if user.is_admin else [])
        return _jsonrpc_result(req_id, {"tools": tools}), None

    if method == "tools/call":
        tool_name = params.get("name")
        tool_args = params.get("arguments") or {}
        if not tool_name:
            return _jsonrpc_error(req_id, -32602, "Missing required parameter 'name'."), None
        try:
            result = _execute_tool(tool_name, tool_args, user, db)
            return _jsonrpc_result(req_id, result), None
        except PermissionError as exc:
            return _jsonrpc_error(req_id, -32003, str(exc)), None
        except KeyError as exc:
            return _jsonrpc_error(req_id, -32601, str(exc)), None
        except Exception as exc:
            return _jsonrpc_result(req_id, _tool_err(f"Tool execution failed: {exc}")), None

    if method == "resources/list":
        articles = db.scalars(
            select(Article).options(joinedload(Article.category)).order_by(desc(Article.published_at)).limit(25)
        ).all()
        resources = [
            {
                "uri": "news://latest",
                "name": "Latest Cedarbrook Lantern Headlines",
                "description": "JSON feed of the latest stories (free and Subscriber Exclusive).",
                "mimeType": "application/json",
            },
            {
                "uri": "news://categories",
                "name": "Cedarbrook Lantern Categories",
                "description": "All editorial categories and article counts.",
                "mimeType": "application/json",
            },
        ]
        for a in articles:
            resources.append(
                {
                    "uri": f"news://articles/{a.slug}",
                    "name": a.title,
                    "description": f"{a.category.name} · By {a.author_name}"
                    + (" · Subscriber Exclusive" if a.is_premium else ""),
                    "mimeType": "text/markdown",
                }
            )
        return _jsonrpc_result(req_id, {"resources": resources}), None

    if method == "resources/templates/list":
        return (
            _jsonrpc_result(
                req_id,
                {
                    "resourceTemplates": [
                        {
                            "uriTemplate": "news://articles/{slug}",
                            "name": "Cedarbrook Lantern Article",
                            "description": "Full Markdown text of an article by slug.",
                            "mimeType": "text/markdown",
                        },
                        {
                            "uriTemplate": "news://category/{slug}",
                            "name": "Cedarbrook Lantern Category Feed",
                            "description": "JSON feed of articles in a specific category.",
                            "mimeType": "application/json",
                        },
                    ]
                },
            ),
            None,
        )

    if method == "resources/read":
        uri = str(params.get("uri", "")).strip()
        if uri == "news://latest":
            articles = db.scalars(
                select(Article)
                .options(joinedload(Article.category))
                .order_by(desc(Article.published_at))
                .limit(15)
            ).all()
            return (
                _jsonrpc_result(
                    req_id,
                    {
                        "contents": [
                            {
                                "uri": uri,
                                "mimeType": "application/json",
                                "text": json.dumps(
                                    [_article_dict(a, include_content=True) for a in articles],
                                    indent=2,
                                ),
                            }
                        ]
                    },
                ),
                None,
            )
        if uri == "news://categories":
            rows = db.execute(
                select(Category, func.count(Article.id))
                .outerjoin(Article, Article.category_id == Category.id)
                .group_by(Category.id)
                .order_by(Category.display_order, Category.name)
            ).all()
            return (
                _jsonrpc_result(
                    req_id,
                    {
                        "contents": [
                            {
                                "uri": uri,
                                "mimeType": "application/json",
                                "text": json.dumps(
                                    [
                                        {
                                            "name": c.name,
                                            "slug": c.slug,
                                            "description": c.description,
                                            "article_count": cnt,
                                        }
                                        for c, cnt in rows
                                    ],
                                    indent=2,
                                ),
                            }
                        ]
                    },
                ),
                None,
            )
        if uri.startswith("news://articles/"):
            slug = uri.removeprefix("news://articles/").strip()
            article = find_article_by_slug_or_id(db, slug)
            if not article:
                return _jsonrpc_error(req_id, -32002, f"Resource not found: {uri}"), None
            _ = article.category
            md_doc = (
                f"# {article.title}\n\n"
                f"*By {article.author_name} · {article.category.name}"
                f"{' · Subscriber Exclusive' if article.is_premium else ''}*\n\n"
                f"{article.content}\n"
            )
            return (
                _jsonrpc_result(
                    req_id,
                    {
                        "contents": [
                            {
                                "uri": uri,
                                "mimeType": "text/markdown",
                                "text": md_doc,
                            }
                        ]
                    },
                ),
                None,
            )
        if uri.startswith("news://category/"):
            slug = uri.removeprefix("news://category/").strip()
            cat = resolve_category(db, category_slug=slug, category_name=slug)
            if not cat:
                return _jsonrpc_error(req_id, -32002, f"Category resource not found: {uri}"), None
            articles = db.scalars(
                select(Article)
                .options(joinedload(Article.category))
                .where(Article.category_id == cat.id)
                .order_by(desc(Article.published_at))
            ).all()
            return (
                _jsonrpc_result(
                    req_id,
                    {
                        "contents": [
                            {
                                "uri": uri,
                                "mimeType": "application/json",
                                "text": json.dumps(
                                    [_article_dict(a, include_content=True) for a in articles],
                                    indent=2,
                                ),
                            }
                        ]
                    },
                ),
                None,
            )
        return _jsonrpc_error(req_id, -32002, f"Unknown resource URI: {uri}"), None

    if method == "prompts/list":
        prompts = [
            {
                "name": "cedarbrook-daily-briefing",
                "description": "Summarize today's top stories and investigations from The Cedarbrook Lantern.",
                "arguments": [
                    {
                        "name": "category",
                        "description": "Optional category slug to focus on.",
                        "required": False,
                    }
                ],
            }
        ]
        if user.is_admin:
            prompts.append(
                {
                    "name": "draft-news-dispatch",
                    "description": "Editorial template for drafting and publishing a new Cedarbrook Lantern story.",
                    "arguments": [
                        {
                            "name": "topic",
                            "description": "Topic or news tip to report on.",
                            "required": True,
                        }
                    ],
                }
            )
        return _jsonrpc_result(req_id, {"prompts": prompts}), None

    if method == "prompts/get":
        prompt_name = params.get("name")
        p_args = params.get("arguments") or {}
        if prompt_name == "cedarbrook-daily-briefing":
            cat_filter = p_args.get("category")
            focus = f" focusing on the '{cat_filter}' section" if cat_filter else ""
            return (
                _jsonrpc_result(
                    req_id,
                    {
                        "description": "Cedarbrook Lantern Daily News Briefing",
                        "messages": [
                            {
                                "role": "user",
                                "content": {
                                    "type": "text",
                                    "text": (
                                        f"Use the get_latest_news tool to fetch the latest stories from "
                                        f"The Cedarbrook Lantern{focus}, then present a concise, crisp "
                                        f"morning briefing highlighting key local facts and any Subscriber "
                                        f"Exclusive investigative findings."
                                    ),
                                },
                            }
                        ],
                    },
                ),
                None,
            )
        if prompt_name == "draft-news-dispatch" and user.is_admin:
            topic = p_args.get("topic", "local Cedarbrook news")
            return (
                _jsonrpc_result(
                    req_id,
                    {
                        "description": "Draft and publish a Cedarbrook Lantern dispatch",
                        "messages": [
                            {
                                "role": "user",
                                "content": {
                                    "type": "text",
                                    "text": (
                                        f"Draft a well-structured Markdown news article for The Cedarbrook "
                                        f"Lantern about '{topic}' and publish it using the create_article tool."
                                    ),
                                },
                            }
                        ],
                    },
                ),
                None,
            )
        return _jsonrpc_error(req_id, -32602, f"Unknown prompt '{prompt_name}'."), None

    return _jsonrpc_error(req_id, -32601, f"Method '{method}' not found."), None


async def _process_mcp_post(
    request: Request,
    user: User | None,
    db: Session,
    *,
    admin_only: bool = False,
) -> Response:
    if user is None:
        return JSONResponse(
            status_code=401,
            content=_jsonrpc_error(
                None,
                -32001,
                "Authentication required. Provide 'Authorization: Bearer <your_mcp_token>' "
                "or create a free account at /register to get your personal MCP key.",
            ),
            headers={"WWW-Authenticate": "Bearer"},
        )
    if admin_only and not user.is_admin:
        return JSONResponse(
            status_code=403,
            content=_jsonrpc_error(
                None,
                -32003,
                "Admin privileges required for /mcp/admin.",
            ),
        )

    try:
        payload = await request.json()
    except Exception:
        return JSONResponse(
            status_code=400,
            content=_jsonrpc_error(None, -32700, "Parse error: invalid JSON body."),
        )

    session_id = request.headers.get("Mcp-Session-Id")

    if isinstance(payload, list):
        if not payload:
            return JSONResponse(
                status_code=400,
                content=_jsonrpc_error(None, -32600, "Empty JSON-RPC batch."),
            )
        responses = []
        for item in payload:
            resp, new_sid = _handle_jsonrpc_message(item, user, db)
            if new_sid:
                session_id = new_sid
            if resp is not None:
                responses.append(resp)
        if not responses:
            return Response(status_code=202)
        response_data: Any = responses
    else:
        resp, new_sid = _handle_jsonrpc_message(payload, user, db)
        if new_sid:
            session_id = new_sid
        if resp is None:
            headers = {"Mcp-Session-Id": session_id} if session_id else {}
            return Response(status_code=202, headers=headers)
        response_data = resp

    headers: dict[str, str] = {}
    if session_id:
        headers["Mcp-Session-Id"] = session_id

    accept = request.headers.get("Accept", "application/json").lower()
    wants_only_sse = "text/event-stream" in accept and "application/json" not in accept
    if wants_only_sse:
        sse_payload = f"event: message\ndata: {json.dumps(response_data)}\n\n"
        return StreamingResponse(
            iter([sse_payload]),
            media_type="text/event-stream",
            headers=headers,
        )

    return JSONResponse(content=response_data, headers=headers)


@router.post("/mcp", summary="MCP over HTTP (Streamable HTTP JSON-RPC 2.0)")
async def mcp_endpoint(
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    return await _process_mcp_post(request, user, db, admin_only=False)


@router.get("/mcp", include_in_schema=False)
async def mcp_get(user: User | None = Depends(get_optional_user)):
    if user is None:
        return JSONResponse(
            status_code=401,
            content={"detail": "Authentication required for MCP endpoint."},
            headers={"WWW-Authenticate": "Bearer"},
        )
    # Per MCP Streamable HTTP spec, 405 indicates server does not offer unsolicited GET SSE stream
    return Response(status_code=405, headers={"Allow": "POST, DELETE"})


@router.delete("/mcp", include_in_schema=False)
async def mcp_delete():
    return Response(status_code=204)


@router.post("/mcp/admin", include_in_schema=False)
async def mcp_admin_endpoint(
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    return await _process_mcp_post(request, user, db, admin_only=True)


@router.get("/mcp/admin", include_in_schema=False)
async def mcp_admin_get(user: User | None = Depends(get_optional_user)):
    if user is None:
        return JSONResponse(status_code=401, content={"detail": "Admin auth required."})
    if not user.is_admin:
        return JSONResponse(status_code=403, content={"detail": "Admin privileges required."})
    return Response(status_code=405, headers={"Allow": "POST, DELETE"})


@router.delete("/mcp/admin", include_in_schema=False)
async def mcp_admin_delete():
    return Response(status_code=204)
