"""Stateless MCP Streamable HTTP endpoint with JSON responses."""
import json
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import HTTPException
from fastapi.responses import JSONResponse, Response
from pydantic import Field, ValidationError
from sqlalchemy.orm import Session

from api import (ArticleChanges, ArticleInput, Input, list_articles, list_categories,
                 publish_article, read_article, update_article)
from auth import get_bearer_user
from db import get_db

router = APIRouter(tags=["MCP"])
VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")

class Browse(Input):
    q: str = Field("", max_length=200, description="Search headlines, bylines and summaries")
    category: str = Field("", max_length=100, description="Section name or slug")
    limit: int = Field(20, ge=1, le=100)
    offset: int = Field(0, ge=0)

class Story(Input):
    slug: str = Field(min_length=1, max_length=300)

class Edit(Story):
    changes: ArticleChanges

TOOLS = {
    "list_articles": (Browse, "Find stories by search or section, newest first."),
    "get_article": (Story, "Read a full story, including member reporting, using its slug."),
    "list_categories": (Input, "List newsroom sections and article counts."),
    "publish_article": (ArticleInput, "Publish a story. Set is_premium to require a free reader account."),
    "update_article": (Edit, "Edit a published story or change its premium setting."),
}
WRITE_TOOLS = {"publish_article", "update_article"}

def result(rpc_id, value):
    return JSONResponse({"jsonrpc": "2.0", "id": rpc_id, "result": value},
                        headers={"Cache-Control": "no-store"})

def error(rpc_id, code, message, status=200):
    return JSONResponse({"jsonrpc": "2.0", "id": rpc_id,
                         "error": {"code": code, "message": message}}, status_code=status)

def tool_result(rpc_id, value, failed=False):
    text = value if failed else json.dumps(jsonable_encoder(value), ensure_ascii=False)
    return result(rpc_id, {"content": [{"type": "text", "text": text}], "isError": failed})

def call_tool(db, user, rpc_id, params):
    name = params.get("name")
    if not isinstance(name, str) or name not in TOOLS:
        return error(rpc_id, -32602, "Unknown tool")
    if name in WRITE_TOOLS and not user.is_admin:
        return tool_result(rpc_id, "Publishing requires an admin account.", True)
    try:
        arguments = TOOLS[name][0].model_validate(params.get("arguments", {}))
        if name == "get_article":
            value = read_article(db, arguments.slug, user)
        elif name == "list_articles":
            value = list_articles(db, **arguments.model_dump())
        elif name == "list_categories":
            value = list_categories(db)
        elif name == "publish_article":
            value = publish_article(db, user, arguments)
        else:
            value = update_article(db, user, arguments.slug, arguments.changes)
    except ValidationError as exc:
        messages = [f"{'.'.join(map(str, item['loc']))}: {item['msg']}" for item in exc.errors()]
        return error(rpc_id, -32602, "Invalid tool arguments. " + " ".join(messages))
    except HTTPException as exc:
        return tool_result(rpc_id, str(exc.detail), True)
    return tool_result(rpc_id, value)

@router.post("/mcp")
async def mcp(request: Request, db: Session = Depends(get_db)):
    """Connect an MCP client with a personal bearer token from the account page."""
    origin = request.headers.get("origin")
    if origin:
        try:
            source = urlsplit(origin)
            valid = source.scheme in ("http", "https") and source.netloc == request.url.netloc
        except ValueError:
            valid = False
        if not valid:
            return error(None, -32000, "Origin is not allowed.", 403)
    user = get_bearer_user(request, db)
    if not user:
        return JSONResponse({"detail": "A valid agent token is required."}, status_code=401,
                            headers={"WWW-Authenticate": "Bearer"})
    if request.headers.get("mcp-protocol-version", VERSIONS[0]) not in VERSIONS:
        return error(None, -32600, "Unsupported MCP protocol version.", 400)
    try:
        envelope = await request.json()
    except (ValueError, UnicodeError):
        return error(None, -32700, "Invalid JSON", 400)
    if not isinstance(envelope, dict) or envelope.get("jsonrpc") != "2.0":
        return error(None, -32600, "Invalid JSON-RPC request", 400)
    rpc_id = envelope.get("id")
    if "id" in envelope and type(rpc_id) not in (str, int):
        return error(None, -32600, "Invalid request id", 400)
    if "method" not in envelope and "id" in envelope and ("result" in envelope or "error" in envelope):
        return Response(status_code=202)
    method = envelope.get("method")
    params = envelope.get("params", {})
    if not isinstance(method, str) or not isinstance(params, dict):
        return error(rpc_id, -32600, "Invalid JSON-RPC request", 400)
    if "id" not in envelope:
        return Response(status_code=202)
    if method == "initialize":
        requested = params.get("protocolVersion")
        if not isinstance(requested, str):
            return error(rpc_id, -32602, "Supply a protocolVersion.")
        return result(rpc_id, {"protocolVersion": requested if requested in VERSIONS else VERSIONS[0],
                               "capabilities": {"tools": {}},
                               "serverInfo": {"name": "northline-news", "version": "1.0.0"}})
    if method == "ping":
        return result(rpc_id, {})
    if method == "tools/list":
        tools = [{"name": name, "description": description, "inputSchema": schema.model_json_schema()}
                 for name, (schema, description) in TOOLS.items()
                 if name not in WRITE_TOOLS or user.is_admin]
        return result(rpc_id, {"tools": tools})
    if method == "tools/call":
        return call_tool(db, user, rpc_id, params)
    return error(rpc_id, -32601, "Method not found")
