import json
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.articles import (
    create_article,
    delete_article,
    get_article,
    list_articles,
    list_categories,
    to_detail,
    to_summary,
    update_article,
)
from app.db import get_db
from app.models import User
from app.schemas import ArticleWrite
from app.security import user_from_token

router = APIRouter()
SESSIONS: dict[str, dict[str, Any]] = {}
PROTOCOL_VERSIONS = {"2024-11-05", "2025-03-26", "2025-06-18"}

READER_TOOLS = [
    {
        "name": "list_categories",
        "description": "List Cedarbrook Lantern news desks and article counts.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "latest_news",
        "description": "Get the newest headlines. Premium stories include title and excerpt only.",
        "inputSchema": {
            "type": "object",
            "properties": {"limit": {"type": "integer", "minimum": 1, "maximum": 20}},
        },
    },
    {
        "name": "list_articles",
        "description": "List articles, optionally filtered by category slug.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "category": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50},
            },
        },
    },
    {
        "name": "search_articles",
        "description": "Search headlines and story text.",
        "inputSchema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "get_article",
        "description": "Read one article by slug. Premium bodies require a signed-in account token.",
        "inputSchema": {
            "type": "object",
            "properties": {"slug": {"type": "string"}},
            "required": ["slug"],
        },
    },
]

ADMIN_TOOLS = [
    {
        "name": "create_article",
        "description": "Publish a story as the Cedarbrook Lantern admin.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "author": {"type": "string"},
                "category_slug": {"type": "string"},
                "body_markdown": {"type": "string"},
                "excerpt": {"type": "string"},
                "image_path": {"type": "string"},
                "image_alt": {"type": "string"},
                "is_premium": {"type": "boolean"},
            },
            "required": ["title", "author", "category_slug", "body_markdown"],
        },
    },
    {
        "name": "update_article",
        "description": "Edit an existing story, including the premium toggle.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "slug": {"type": "string"},
                "title": {"type": "string"},
                "author": {"type": "string"},
                "category_slug": {"type": "string"},
                "body_markdown": {"type": "string"},
                "excerpt": {"type": "string"},
                "image_path": {"type": "string"},
                "image_alt": {"type": "string"},
                "is_premium": {"type": "boolean"},
            },
            "required": ["slug"],
        },
    },
    {
        "name": "set_article_premium",
        "description": "Turn premium access on or off for a story.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "slug": {"type": "string"},
                "is_premium": {"type": "boolean"},
            },
            "required": ["slug", "is_premium"],
        },
    },
    {
        "name": "delete_article",
        "description": "Remove a story from the lantern desk.",
        "inputSchema": {
            "type": "object",
            "properties": {"slug": {"type": "string"}},
            "required": ["slug"],
        },
    },
]


def jsonrpc_result(request_id: Any, result: Any) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def jsonrpc_error(request_id: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def tool_text(payload: Any, is_error: bool = False) -> dict:
    text = payload if isinstance(payload, str) else json.dumps(payload, default=str, indent=2)
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def authenticate(authorization: str | None, db: Session, admin_only: bool) -> User:
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    user = user_from_token(token, db)
    if user is None:
        raise HTTPException(status_code=401, detail="MCP requires a Bearer API token")
    if admin_only and not user.is_admin:
        raise HTTPException(status_code=403, detail="Admin MCP requires the admin token")
    return user


def call_reader_tool(db: Session, user: User, name: str, arguments: dict) -> dict:
    if name == "list_categories":
        return tool_text([c.model_dump() for c in list_categories(db)])
    if name == "latest_news":
        limit = int(arguments.get("limit") or 8)
        articles = list_articles(db, limit=limit)
        return tool_text([to_summary(a).model_dump() for a in articles])
    if name == "list_articles":
        articles = list_articles(
            db,
            category_slug=arguments.get("category"),
            limit=int(arguments.get("limit") or 20),
        )
        return tool_text([to_summary(a).model_dump() for a in articles])
    if name == "search_articles":
        query = str(arguments.get("query") or "").strip()
        if not query:
            return tool_text("query is required", is_error=True)
        articles = list_articles(db, query=query, limit=20)
        return tool_text([to_summary(a).model_dump() for a in articles])
    if name == "get_article":
        article = get_article(db, str(arguments.get("slug") or ""))
        if article is None:
            return tool_text("Article not found", is_error=True)
        return tool_text(to_detail(article, user).model_dump())
    return tool_text(f"Unknown tool: {name}", is_error=True)


def call_admin_tool(db: Session, user: User, name: str, arguments: dict) -> dict:
    if name in {tool["name"] for tool in READER_TOOLS}:
        return call_reader_tool(db, user, name, arguments)
    if name == "create_article":
        try:
            article = create_article(db, ArticleWrite.model_validate(arguments))
        except Exception as exc:
            return tool_text(str(exc), is_error=True)
        return tool_text(to_detail(article, user).model_dump())
    if name == "update_article":
        article = get_article(db, str(arguments.get("slug") or ""))
        if article is None:
            return tool_text("Article not found", is_error=True)
        payload = {
            "title": arguments.get("title", article.title),
            "author": arguments.get("author", article.author),
            "category_slug": arguments.get("category_slug", article.category.slug),
            "body_markdown": arguments.get("body_markdown", article.body_markdown),
            "excerpt": arguments.get("excerpt", article.excerpt),
            "image_path": arguments.get("image_path", article.image_path),
            "image_alt": arguments.get("image_alt", article.image_alt),
            "is_premium": arguments.get("is_premium", article.is_premium),
            "slug": article.slug,
        }
        try:
            updated = update_article(db, article, ArticleWrite.model_validate(payload))
        except Exception as exc:
            return tool_text(str(exc), is_error=True)
        return tool_text(to_detail(updated, user).model_dump())
    if name == "set_article_premium":
        article = get_article(db, str(arguments.get("slug") or ""))
        if article is None:
            return tool_text("Article not found", is_error=True)
        payload = ArticleWrite(
            title=article.title,
            author=article.author,
            category_slug=article.category.slug,
            body_markdown=article.body_markdown,
            excerpt=article.excerpt,
            image_path=article.image_path,
            image_alt=article.image_alt,
            is_premium=bool(arguments.get("is_premium")),
            slug=article.slug,
        )
        updated = update_article(db, article, payload)
        return tool_text(to_summary(updated).model_dump())
    if name == "delete_article":
        article = get_article(db, str(arguments.get("slug") or ""))
        if article is None:
            return tool_text("Article not found", is_error=True)
        delete_article(db, article)
        return tool_text({"deleted": arguments.get("slug")})
    return tool_text(f"Unknown tool: {name}", is_error=True)


async def handle_mcp(
    request: Request,
    db: Session,
    authorization: str | None,
    session_id: str | None,
    admin_only: bool,
) -> Response:
    user = authenticate(authorization, db, admin_only)
    try:
        message = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Expected JSON-RPC body") from exc

    method = message.get("method")
    request_id = message.get("id")
    params = message.get("params") or {}

    if method == "initialize":
        client_version = (params.get("protocolVersion") or "2025-03-26")
        version = client_version if client_version in PROTOCOL_VERSIONS else "2025-03-26"
        new_session = str(uuid.uuid4())
        SESSIONS[new_session] = {"user_id": user.id, "admin_only": admin_only}
        body = jsonrpc_result(
            request_id,
            {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {
                    "name": "Cedarbrook Lantern Admin" if admin_only else "Cedarbrook Lantern",
                    "version": "1.0.0",
                },
                "instructions": (
                    "Post and edit stories for The Cedarbrook Lantern."
                    if admin_only
                    else "Fetch current Cedarbrook news for a signed-in reader."
                ),
            },
        )
        response = JSONResponse(body)
        response.headers["Mcp-Session-Id"] = new_session
        response.headers["MCP-Protocol-Version"] = version
        return response

    if method == "notifications/initialized":
        return Response(status_code=202)

    if request_id is None:
        return Response(status_code=202)

    if method == "ping":
        return JSONResponse(jsonrpc_result(request_id, {}))

    tools = READER_TOOLS + ADMIN_TOOLS if admin_only else READER_TOOLS
    if method == "tools/list":
        return JSONResponse(jsonrpc_result(request_id, {"tools": tools}))

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if admin_only:
            result = call_admin_tool(db, user, name, arguments)
        else:
            result = call_reader_tool(db, user, name, arguments)
        return JSONResponse(jsonrpc_result(request_id, result))

    return JSONResponse(jsonrpc_error(request_id, -32601, f"Method not found: {method}"))


@router.api_route("/mcp", methods=["GET", "POST", "DELETE"])
async def reader_mcp(
    request: Request,
    db: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
    mcp_session_id: str | None = Header(default=None, alias="Mcp-Session-Id"),
) -> Response:
    if request.method == "GET":
        authenticate(authorization, db, admin_only=False)
        return Response(status_code=405)
    if request.method == "DELETE":
        if mcp_session_id:
            SESSIONS.pop(mcp_session_id, None)
        return Response(status_code=204)
    return await handle_mcp(request, db, authorization, mcp_session_id, admin_only=False)


@router.api_route("/admin/mcp", methods=["GET", "POST", "DELETE"])
async def admin_mcp(
    request: Request,
    db: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
    mcp_session_id: str | None = Header(default=None, alias="Mcp-Session-Id"),
) -> Response:
    if request.method == "GET":
        authenticate(authorization, db, admin_only=True)
        return Response(status_code=405)
    if request.method == "DELETE":
        authenticate(authorization, db, admin_only=True)
        if mcp_session_id:
            SESSIONS.pop(mcp_session_id, None)
        return Response(status_code=204)
    return await handle_mcp(request, db, authorization, mcp_session_id, admin_only=True)
