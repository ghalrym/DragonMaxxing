import json
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Article, Category, User
from app.schemas import ArticleCreate, ArticleUpdate, CategoryCreate
from app.security import get_current_admin, get_current_user
from app.services.articles import (
    create_article_record,
    delete_article_record,
    get_article_by_identifier,
    get_or_create_category,
    list_articles,
    list_categories_with_counts,
    serialize_article,
    update_article_record,
)

mcp_router = APIRouter(tags=["MCP over HTTP"])

SUPPORTED_PROTOCOL_VERSIONS = ("2025-03-26", "2024-11-05")

USER_TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_latest_news",
        "description": (
            "Fetch the most up-to-date published news dispatches from The Cedarbrook Dispatch, "
            "including full text of Subscriber Exclusive (premium) articles for authenticated users."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of articles to return (1-50).",
                    "default": 10,
                    "minimum": 1,
                    "maximum": 50,
                },
                "category": {
                    "type": "string",
                    "description": "Optional category slug or name to filter by.",
                },
                "include_premium": {
                    "type": "boolean",
                    "description": "Whether to include Subscriber Exclusive articles (default true).",
                    "default": True,
                },
            },
        },
    },
    {
        "name": "search_news",
        "description": "Search articles by keyword across headlines, summaries, authors, and full text.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Keyword or phrase to search for.",
                },
                "category": {
                    "type": "string",
                    "description": "Optional category slug or name.",
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum results to return (1-50).",
                    "default": 10,
                    "minimum": 1,
                    "maximum": 50,
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_article",
        "description": "Retrieve the complete text and metadata of a single article by slug or numeric ID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "identifier": {
                    "type": "string",
                    "description": "The article slug or numeric ID.",
                }
            },
            "required": ["identifier"],
        },
    },
    {
        "name": "list_categories",
        "description": "List all Cedarbrook Dispatch news categories with descriptions and article counts.",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
]

ADMIN_TOOLS: list[dict[str, Any]] = [
    {
        "name": "create_article",
        "description": (
            "Admin-only: Publish or draft a new news article on behalf of the Newsroom Admin. "
            "Supports Markdown content, category assignment, and toggling Subscriber Exclusive (is_premium)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Headline of the article."},
                "content": {"type": "string", "description": "Full Markdown body of the article."},
                "category": {
                    "type": "string",
                    "description": "Category name or slug (created automatically if new).",
                },
                "author_name": {
                    "type": "string",
                    "description": "Reporter or byline name.",
                    "default": "Cedarbrook Staff",
                },
                "summary": {
                    "type": "string",
                    "description": "Optional short dek/summary (auto-extracted if omitted).",
                },
                "image_url": {"type": "string", "description": "Optional cover image URL."},
                "image_caption": {"type": "string", "description": "Optional cover image caption."},
                "is_premium": {
                    "type": "boolean",
                    "description": "Set true to make this a Subscriber Exclusive article.",
                    "default": False,
                },
                "is_published": {
                    "type": "boolean",
                    "description": "Set true to publish immediately, false for draft.",
                    "default": True,
                },
                "is_featured": {
                    "type": "boolean",
                    "description": "Pin as a featured front-page story.",
                    "default": False,
                },
            },
            "required": ["title", "content", "category"],
        },
    },
    {
        "name": "update_article",
        "description": "Admin-only: Edit an existing article or toggle its premium/published flags.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "identifier": {"type": "string", "description": "Article slug or numeric ID."},
                "title": {"type": "string"},
                "content": {"type": "string"},
                "category": {"type": "string"},
                "author_name": {"type": "string"},
                "summary": {"type": "string"},
                "image_url": {"type": "string"},
                "image_caption": {"type": "string"},
                "is_premium": {"type": "boolean"},
                "is_published": {"type": "boolean"},
                "is_featured": {"type": "boolean"},
            },
            "required": ["identifier"],
        },
    },
    {
        "name": "delete_article",
        "description": "Admin-only: Permanently delete an article by slug or numeric ID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "identifier": {"type": "string", "description": "Article slug or numeric ID."}
            },
            "required": ["identifier"],
        },
    },
    {
        "name": "create_category",
        "description": "Admin-only: Create a new news category.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "description": {"type": "string"},
                "accent_color": {"type": "string", "default": "#1E5631"},
            },
            "required": ["name"],
        },
    },
    {
        "name": "get_newsroom_stats",
        "description": "Admin-only: View newsroom metrics including published, draft, premium, and reader counts.",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
]


def _json_dumps(data: Any) -> str:
    return json.dumps(data, indent=2, default=str)


def _rpc_result(req_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _rpc_error(req_id: Any, code: int, message: str, data: Any = None) -> dict[str, Any]:
    err: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": "2.0", "id": req_id, "error": err}


def _tool_text(payload: Any, *, is_error: bool = False) -> dict[str, Any]:
    text = payload if isinstance(payload, str) else _json_dumps(payload)
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def _execute_tool(
    name: str,
    arguments: dict[str, Any],
    *,
    db: Session,
    user: User,
    allow_admin: bool,
) -> dict[str, Any]:
    if name == "get_latest_news":
        limit = max(1, min(int(arguments.get("limit", 10)), 50))
        category = arguments.get("category")
        include_premium = bool(arguments.get("include_premium", True))
        premium_filter = None if include_premium else False
        articles, total = list_articles(
            db,
            category_slug=category,
            is_premium=premium_filter,
            limit=limit,
            offset=0,
        )
        return _tool_text(
            {
                "total": total,
                "returned": len(articles),
                "reader": user.username,
                "articles": [
                    serialize_article(a, user, include_content=True) for a in articles
                ],
            }
        )

    if name == "search_news":
        query = str(arguments.get("query", "")).strip()
        if not query:
            return _tool_text("Parameter 'query' is required.", is_error=True)
        category = arguments.get("category")
        limit = max(1, min(int(arguments.get("limit", 10)), 50))
        articles, total = list_articles(
            db,
            category_slug=category,
            query=query,
            limit=limit,
            offset=0,
        )
        return _tool_text(
            {
                "query": query,
                "total": total,
                "articles": [
                    serialize_article(a, user, include_content=True) for a in articles
                ],
            }
        )

    if name == "get_article":
        identifier = str(arguments.get("identifier", "")).strip()
        if not identifier:
            return _tool_text("Parameter 'identifier' is required.", is_error=True)
        article = get_article_by_identifier(
            db, identifier, include_unpublished=bool(allow_admin and user.is_admin)
        )
        if not article:
            return _tool_text(f"Article '{identifier}' not found.", is_error=True)
        return _tool_text(
            serialize_article(article, user, include_content=True, include_timestamps=True)
        )

    if name == "list_categories":
        return _tool_text({"categories": list_categories_with_counts(db)})

    # Admin-only tools
    admin_tool_names = {t["name"] for t in ADMIN_TOOLS}
    if name in admin_tool_names:
        if not (allow_admin and user.is_admin):
            return _tool_text("Admin privileges required for this tool.", is_error=True)

        if name == "create_article":
            try:
                payload = ArticleCreate(
                    title=arguments["title"],
                    content=arguments["content"],
                    category=arguments["category"],
                    author_name=arguments.get("author_name") or "Cedarbrook Staff",
                    summary=arguments.get("summary"),
                    image_url=arguments.get("image_url"),
                    image_caption=arguments.get("image_caption"),
                    is_premium=bool(arguments.get("is_premium", False)),
                    is_published=bool(arguments.get("is_published", True)),
                    is_featured=bool(arguments.get("is_featured", False)),
                )
            except (KeyError, ValidationError, TypeError) as exc:
                return _tool_text(f"Invalid article payload: {exc}", is_error=True)
            article = create_article_record(db, payload, created_by=user)
            return _tool_text(
                {
                    "status": "created",
                    "article": serialize_article(
                        article, user, include_content=True, include_timestamps=True
                    ),
                }
            )

        if name == "update_article":
            identifier = str(arguments.get("identifier", "")).strip()
            article = get_article_by_identifier(db, identifier, include_unpublished=True)
            if not article:
                return _tool_text(f"Article '{identifier}' not found.", is_error=True)
            update_fields = {
                k: v
                for k, v in arguments.items()
                if k != "identifier" and v is not None
            }
            try:
                payload = ArticleUpdate(**update_fields)
            except ValidationError as exc:
                return _tool_text(f"Invalid update payload: {exc}", is_error=True)
            updated = update_article_record(db, article, payload)
            return _tool_text(
                {
                    "status": "updated",
                    "article": serialize_article(
                        updated, user, include_content=True, include_timestamps=True
                    ),
                }
            )

        if name == "delete_article":
            identifier = str(arguments.get("identifier", "")).strip()
            article = get_article_by_identifier(db, identifier, include_unpublished=True)
            if not article:
                return _tool_text(f"Article '{identifier}' not found.", is_error=True)
            title = article.title
            delete_article_record(db, article)
            return _tool_text({"status": "deleted", "identifier": identifier, "title": title})

        if name == "create_category":
            try:
                payload = CategoryCreate(
                    name=arguments["name"],
                    description=arguments.get("description"),
                    accent_color=arguments.get("accent_color") or "#1E5631",
                )
            except (KeyError, ValidationError, TypeError) as exc:
                return _tool_text(f"Invalid category payload: {exc}", is_error=True)
            cat = get_or_create_category(
                db,
                payload.name,
                description=payload.description,
                accent_color=payload.accent_color,
            )
            db.commit()
            return _tool_text(
                {
                    "status": "ready",
                    "category": {
                        "id": cat.id,
                        "name": cat.name,
                        "slug": cat.slug,
                        "description": cat.description,
                        "accent_color": cat.accent_color,
                    },
                }
            )

        if name == "get_newsroom_stats":
            total_articles = db.scalar(select(func.count(Article.id))) or 0
            published_articles = (
                db.scalar(select(func.count(Article.id)).where(Article.is_published.is_(True)))
                or 0
            )
            premium_articles = (
                db.scalar(select(func.count(Article.id)).where(Article.is_premium.is_(True))) or 0
            )
            total_users = (
                db.scalar(select(func.count(User.id)).where(User.is_admin.is_(False))) or 0
            )
            total_categories = db.scalar(select(func.count(Category.id))) or 0
            return _tool_text(
                {
                    "total_articles": total_articles,
                    "published_articles": published_articles,
                    "draft_articles": total_articles - published_articles,
                    "premium_articles": premium_articles,
                    "free_articles": total_articles - premium_articles,
                    "registered_readers": total_users,
                    "categories": total_categories,
                }
            )

    return _tool_text(f"Unknown tool '{name}'.", is_error=True)


def _handle_single_rpc(
    msg: dict[str, Any],
    *,
    db: Session,
    user: User,
    allow_admin: bool,
) -> dict[str, Any] | None:
    method = msg.get("method")
    req_id = msg.get("id")
    params = msg.get("params") or {}

    if not isinstance(method, str):
        if req_id is None:
            return None
        return _rpc_error(req_id, -32600, "Invalid Request")

    # Notifications have no id (or null id in notification methods)
    if method.startswith("notifications/") or req_id is None:
        return None

    if method == "initialize":
        requested = params.get("protocolVersion", "2025-03-26")
        negotiated = (
            requested if requested in SUPPORTED_PROTOCOL_VERSIONS else SUPPORTED_PROTOCOL_VERSIONS[0]
        )
        server_name = (
            "cedarbrook-dispatch-admin-mcp" if allow_admin else "cedarbrook-dispatch-mcp"
        )
        return _rpc_result(
            req_id,
            {
                "protocolVersion": negotiated,
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"subscribe": False, "listChanged": False},
                },
                "serverInfo": {"name": server_name, "version": "1.0.0"},
                "instructions": (
                    "Connected to The Cedarbrook Dispatch MCP server as "
                    f"{'Newsroom Admin' if allow_admin and user.is_admin else 'Reader'} ({user.username})."
                ),
            },
        )

    if method == "ping":
        return _rpc_result(req_id, {})

    if method == "tools/list":
        tools = list(USER_TOOLS)
        if allow_admin and user.is_admin:
            tools.extend(ADMIN_TOOLS)
        return _rpc_result(req_id, {"tools": tools})

    if method == "tools/call":
        tool_name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(tool_name, str) or not isinstance(arguments, dict):
            return _rpc_error(req_id, -32602, "Invalid params for tools/call")
        result = _execute_tool(
            tool_name, arguments, db=db, user=user, allow_admin=allow_admin
        )
        return _rpc_result(req_id, result)

    if method == "resources/list":
        articles, _ = list_articles(db, limit=25, offset=0)
        resources = [
            {
                "uri": "news://latest",
                "name": "Latest Cedarbrook Dispatches",
                "description": "Most recent articles from The Cedarbrook Dispatch.",
                "mimeType": "application/json",
            },
            {
                "uri": "news://categories",
                "name": "News Categories",
                "description": "All content categories and article counts.",
                "mimeType": "application/json",
            },
        ]
        for art in articles:
            resources.append(
                {
                    "uri": f"news://article/{art.slug}",
                    "name": art.title,
                    "description": f"{art.category.name} · By {art.author_name}",
                    "mimeType": "text/markdown",
                }
            )
        return _rpc_result(req_id, {"resources": resources})

    if method == "resources/read":
        uri = str(params.get("uri", ""))
        if uri == "news://latest":
            articles, _ = list_articles(db, limit=15, offset=0)
            payload = [serialize_article(a, user, include_content=True) for a in articles]
            return _rpc_result(
                req_id,
                {
                    "contents": [
                        {
                            "uri": uri,
                            "mimeType": "application/json",
                            "text": _json_dumps(payload),
                        }
                    ]
                },
            )
        if uri == "news://categories":
            return _rpc_result(
                req_id,
                {
                    "contents": [
                        {
                            "uri": uri,
                            "mimeType": "application/json",
                            "text": _json_dumps(list_categories_with_counts(db)),
                        }
                    ]
                },
            )
        if uri.startswith("news://article/"):
            slug = uri.removeprefix("news://article/").strip()
            article = get_article_by_identifier(db, slug)
            if not article:
                return _rpc_error(req_id, -32002, f"Resource not found: {uri}")
            md_text = (
                f"# {article.title}\n\n"
                f"*By {article.author_name} · {article.category.name}*\n\n"
                f"{article.content}"
            )
            return _rpc_result(
                req_id,
                {
                    "contents": [
                        {
                            "uri": uri,
                            "mimeType": "text/markdown",
                            "text": md_text,
                        }
                    ]
                },
            )
        return _rpc_error(req_id, -32002, f"Unknown resource URI: {uri}")

    return _rpc_error(req_id, -32601, f"Method not found: {method}")


async def _process_mcp_post(
    request: Request,
    *,
    db: Session,
    user: User,
    allow_admin: bool,
) -> Response:
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(
            _rpc_error(None, -32700, "Parse error: invalid JSON"),
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    session_id = request.headers.get("Mcp-Session-Id") or str(uuid.uuid4())
    headers = {"Mcp-Session-Id": session_id}

    if isinstance(body, list):
        responses = []
        for item in body:
            if isinstance(item, dict):
                res = _handle_single_rpc(item, db=db, user=user, allow_admin=allow_admin)
                if res is not None:
                    responses.append(res)
            else:
                responses.append(_rpc_error(None, -32600, "Invalid Request"))
        if not responses:
            return Response(status_code=status.HTTP_202_ACCEPTED, headers=headers)
        return JSONResponse(responses, headers=headers)

    if isinstance(body, dict):
        res = _handle_single_rpc(body, db=db, user=user, allow_admin=allow_admin)
        if res is None:
            return Response(status_code=status.HTTP_202_ACCEPTED, headers=headers)
        return JSONResponse(res, headers=headers)

    return JSONResponse(
        _rpc_error(None, -32600, "Invalid JSON-RPC payload"),
        status_code=status.HTTP_400_BAD_REQUEST,
    )


@mcp_router.post("/mcp")
@mcp_router.post("/mcp/user")
async def mcp_user_post(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """MCP over HTTP endpoint for authenticated users (and admin if using admin token)."""
    return await _process_mcp_post(request, db=db, user=user, allow_admin=user.is_admin)


@mcp_router.post("/mcp/admin")
async def mcp_admin_post(
    request: Request,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Dedicated Admin MCP over HTTP endpoint for publishing and managing news."""
    return await _process_mcp_post(request, db=db, user=admin, allow_admin=True)


@mcp_router.get("/mcp")
@mcp_router.get("/mcp/user")
async def mcp_user_get(user: User = Depends(get_current_user)):
    raise HTTPException(
        status_code=status.HTTP_405_METHOD_NOT_ALLOWED,
        detail="Use POST for Streamable HTTP MCP JSON-RPC requests.",
    )


@mcp_router.get("/mcp/admin")
async def mcp_admin_get(admin: User = Depends(get_current_admin)):
    raise HTTPException(
        status_code=status.HTTP_405_METHOD_NOT_ALLOWED,
        detail="Use POST for Streamable HTTP MCP JSON-RPC requests.",
    )


@mcp_router.delete("/mcp")
@mcp_router.delete("/mcp/user")
async def mcp_user_delete(user: User = Depends(get_current_user)):
    return Response(status_code=status.HTTP_200_OK)


@mcp_router.delete("/mcp/admin")
async def mcp_admin_delete(admin: User = Depends(get_current_admin)):
    return Response(status_code=status.HTTP_200_OK)
