import json
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from ..article_service import create_article, update_article
from ..config import MCP_ENDPOINT, SITE_NAME
from ..database import get_db
from ..dependencies import bearer_user
from ..models import Article, Category
from ..schemas import ArticleCreate, ArticleUpdate
from ..services import serialize_article

router = APIRouter(tags=["MCP"])

READER_TOOLS = [
    {
        "name": "latest_news",
        "description": "Get the latest Cedarbrook reporting. Authenticated readers can retrieve every premium article.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "minimum": 1, "maximum": 20, "default": 5},
                "category": {"type": "string", "description": "Category slug, such as civic-transit or investigations"},
                "query": {"type": "string", "description": "Optional words to find in headlines and reporting"},
            },
        },
    },
    {
        "name": "search_news",
        "description": "Search Cedarbrook articles by headline, author, summary, or full text.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 20, "default": 5},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_article",
        "description": "Read one complete article by its slug, including subscriber-exclusive reporting.",
        "inputSchema": {
            "type": "object",
            "properties": {"slug": {"type": "string"}},
            "required": ["slug"],
        },
    },
    {
        "name": "list_categories",
        "description": "List all news sections and their slugs.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]

ADMIN_TOOLS = [
    {
        "name": "publish_article",
        "description": "Publish a new article on behalf of the administrator. Content accepts Markdown.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "dek": {"type": "string"},
                "content": {"type": "string"},
                "author": {"type": "string"},
                "category_slug": {"type": "string"},
                "premium": {"type": "boolean", "default": False},
                "featured": {"type": "boolean", "default": False},
                "status": {"type": "string", "enum": ["draft", "published"]},
                "image_path": {"type": "string"},
                "image_alt": {"type": "string"},
            },
            "required": ["title", "content", "author", "category_slug"],
        },
    },
    {
        "name": "update_article",
        "description": "Update an existing article, including its premium access setting or publication status.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "slug": {"type": "string"},
                "changes": {"type": "object", "description": "Article fields to change"},
            },
            "required": ["slug", "changes"],
        },
    },
]


def rpc_result(request_id: Any, result: Any) -> JSONResponse:
    return JSONResponse({"jsonrpc": "2.0", "id": request_id, "result": result}, headers={"MCP-Protocol-Version": "2025-03-26"})


def rpc_error(request_id: Any, code: int, message: str, http_status: int = 200) -> JSONResponse:
    return JSONResponse(
        {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}},
        status_code=http_status,
        headers={"MCP-Protocol-Version": "2025-03-26"},
    )


def tool_payload(data: Any) -> dict:
    encoded = jsonable_encoder(data)
    return {
        "content": [{"type": "text", "text": json.dumps(encoded, ensure_ascii=False)}],
        "structuredContent": encoded,
        "isError": False,
    }


def article_query(db: Session, arguments: dict) -> list[dict]:
    limit = min(20, max(1, int(arguments.get("limit", 5))))
    query = db.query(Article).options(joinedload(Article.category)).filter(Article.status == "published")
    if arguments.get("category"):
        query = query.join(Category).filter(Category.slug == arguments["category"])
    if arguments.get("query"):
        term = f"%{arguments['query']}%"
        query = query.filter(or_(Article.title.ilike(term), Article.dek.ilike(term), Article.content.ilike(term), Article.author.ilike(term)))
    return [serialize_article(item, user=None, include_content=False) for item in query.order_by(Article.published_at.desc()).limit(limit).all()]


@router.post("/mcp")
async def mcp(request: Request, db: Session = Depends(get_db)) -> Response:
    try:
        message = await request.json()
    except Exception:
        return rpc_error(None, -32700, "Parse error", 400)
    request_id = message.get("id")
    method = message.get("method")
    if message.get("jsonrpc") != "2.0" or not method:
        return rpc_error(request_id, -32600, "Invalid JSON-RPC request", 400)
    if method.startswith("notifications/"):
        return Response(status_code=202)
    if method == "ping":
        return rpc_result(request_id, {})
    if method == "initialize":
        requested_version = message.get("params", {}).get("protocolVersion", "2025-03-26")
        return rpc_result(request_id, {
            "protocolVersion": requested_version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "cedarbrook-signal", "title": SITE_NAME, "version": "1.0.0"},
            "instructions": f"Connect with Authorization: Bearer <your token>. Reader tokens unlock all reporting at {MCP_ENDPOINT}. Admin tokens additionally expose publishing tools.",
        })
    user = bearer_user(request, db)
    if not user:
        return rpc_error(request_id, -32001, "Authentication required. Use Authorization: Bearer <token>.", 401)
    if method == "tools/list":
        tools = READER_TOOLS + (ADMIN_TOOLS if user.role == "admin" else [])
        return rpc_result(request_id, {"tools": tools})
    if method != "tools/call":
        return rpc_error(request_id, -32601, "Method not found")
    params = message.get("params", {})
    name = params.get("name")
    arguments = params.get("arguments") or {}
    try:
        if name in {"latest_news", "search_news"}:
            if name == "search_news" and not arguments.get("query"):
                return rpc_error(request_id, -32602, "query is required")
            items = article_query(db, arguments)
            for item in items:
                item.pop("content", None)
                item.pop("is_locked", None)
            return rpc_result(request_id, tool_payload({"articles": items, "count": len(items)}))
        if name == "list_categories":
            items = [{"name": c.name, "slug": c.slug, "description": c.description} for c in db.query(Category).order_by(Category.name)]
            return rpc_result(request_id, tool_payload({"categories": items}))
        if name == "get_article":
            article = db.query(Article).options(joinedload(Article.category)).filter(Article.slug == arguments.get("slug"), Article.status == "published").first()
            if not article:
                return rpc_error(request_id, -32602, "Article not found")
            return rpc_result(request_id, tool_payload(serialize_article(article, user)))
        if name == "publish_article" and user.role == "admin":
            data = ArticleCreate(**arguments)
            article = create_article(db, data)
            return rpc_result(request_id, tool_payload(serialize_article(article, user)))
        if name == "update_article" and user.role == "admin":
            article = db.query(Article).filter(Article.slug == arguments.get("slug")).first()
            if not article:
                return rpc_error(request_id, -32602, "Article not found")
            data = ArticleUpdate(**(arguments.get("changes") or {}))
            article = update_article(db, article, data)
            return rpc_result(request_id, tool_payload(serialize_article(article, user)))
        return rpc_error(request_id, -32601, "Unknown tool or insufficient permissions")
    except ValidationError as exc:
        return rpc_error(request_id, -32602, str(exc))
    except ValueError as exc:
        return rpc_error(request_id, -32602, str(exc))


@router.get("/mcp", include_in_schema=False)
def mcp_info() -> dict:
    return {
        "name": "cedarbrook-signal",
        "transport": "Streamable HTTP",
        "endpoint": MCP_ENDPOINT,
        "authentication": "Bearer token",
        "documentation": "/agents",
    }
