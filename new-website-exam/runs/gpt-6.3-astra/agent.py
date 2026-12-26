"""Stateless Streamable HTTP MCP with a separate publishing toolset."""

import os
from contextlib import asynccontextmanager
from functools import wraps
from typing import Annotated

from fastapi import FastAPI
from fastapi.security.utils import get_authorization_scheme_param
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import AwareDatetime, Field
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse

from articles import (
    ArticleChanges,
    ArticleDetail,
    ArticleId,
    ArticleInput,
    ArticlePage,
    Category,
    categories,
    find_articles,
    save_article,
)
from database import Article, SessionLocal, resolve_token

Limit = Annotated[int, Field(ge=1, le=100)]
Offset = Annotated[int, Field(ge=0, le=2147483647)]
Section = Annotated[str, Field(max_length=80, pattern=r"^[^\x00]*$")]


def list_categories() -> list[Category]:
    """List available news sections and their article counts."""
    with SessionLocal() as db:
        return categories(db)


def list_articles(
    category: Section = "",
    since: AwareDatetime | None = None,
    premium: bool | None = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> ArticlePage:
    """List the latest stories, newest first. Use an ISO 8601 timestamp with timezone for since."""
    with SessionLocal() as db:
        return find_articles(
            db,
            member=True,
            category=category,
            since=since,
            premium=premium,
            limit=limit,
            offset=offset,
        )


def search_articles(
    query: Annotated[str, Field(min_length=1, max_length=200, pattern=r"^[^\x00]*$")],
    category: Section = "",
    limit: Limit = 20,
    offset: Offset = 0,
) -> ArticlePage:
    """Search titles, authors, categories, summaries, and article text."""
    with SessionLocal() as db:
        return find_articles(
            db, member=True, q=query, category=category, limit=limit, offset=offset
        )


def get_article(article_id: ArticleId) -> ArticleDetail:
    """Read the full article by numeric ID, including premium content, in Markdown."""
    with SessionLocal() as db:
        article = db.get(Article, article_id)
        if article is None:
            raise ValueError("Article not found")
        return ArticleDetail.model_validate(article)


def publish_article(
    title: str,
    author: str,
    category: str,
    body: str,
    summary: str = "",
    premium: bool = False,
    image_url: str = "",
    image_alt: str = "",
) -> ArticleDetail:
    """Publish Markdown immediately. Set premium=true to require sign-in. The summary stays public."""
    data = ArticleInput(
        title=title,
        author=author,
        category=category,
        body=body,
        summary=summary,
        premium=premium,
        image_url=image_url,
        image_alt=image_alt,
    )
    with SessionLocal() as db:
        return ArticleDetail.model_validate(save_article(db, data))


def update_article(article_id: ArticleId, changes: ArticleChanges) -> ArticleDetail:
    """Update only supplied fields of a published article. For example, changes={"premium": true}."""
    with SessionLocal() as db:
        article = db.get(Article, article_id)
        if article is None:
            raise ValueError("Article not found")
        return ArticleDetail.model_validate(
            save_article(db, changes.apply(article), article)
        )


def threaded(tool):
    # The MCP event loop must stay responsive during synchronous database calls.
    @wraps(tool)
    async def run(*args, **kwargs):
        return await run_in_threadpool(tool, *args, **kwargs)

    return run


def server(*, publisher: bool) -> FastMCP:
    hosts = ["localhost", "127.0.0.1", "[::1]", "testserver"]
    hosts += [
        host.strip()
        for host in os.getenv("MCP_ALLOWED_HOSTS", "").split(",")
        if host.strip()
    ]
    allowed = hosts + [
        f"{host}:*" for host in hosts if ":" not in host or host.endswith("]")
    ]
    security = TransportSecuritySettings(
        allowed_hosts=allowed,
        allowed_origins=[
            f"{scheme}://{host}" for host in allowed for scheme in ("https", "http")
        ],
    )
    mcp = FastMCP(
        "Cedarbrook Post",
        stateless_http=True,
        json_response=True,
        streamable_http_path="/mcp",
        transport_security=security,
    )
    for tool in (list_articles, search_articles, get_article, list_categories):
        mcp.add_tool(threaded(tool), annotations=ToolAnnotations(readOnlyHint=True))
    if publisher:
        mcp.add_tool(
            threaded(publish_article),
            annotations=ToolAnnotations(destructiveHint=False),
        )
        mcp.add_tool(threaded(update_article))
    return mcp


@asynccontextmanager
async def lifespan(app: FastAPI):
    reader = server(publisher=False)
    publisher = server(publisher=True)
    app.state.reader_mcp = reader.streamable_http_app()
    app.state.publisher_mcp = publisher.streamable_http_app()
    async with reader.session_manager.run(), publisher.session_manager.run():
        yield


def is_publisher(token: str) -> bool | None:
    with SessionLocal() as db:
        user = resolve_token(db, token, "api")
        return user.is_admin if user else None


class AgentEndpoint:
    """Recheck the token on every request, including tool execution and discovery."""

    async def __call__(self, scope, receive, send):
        request = Request(scope)
        scheme, token = get_authorization_scheme_param(
            request.headers.get("authorization")
        )
        publisher = None
        if scheme.lower() == "bearer" and token:
            publisher = await run_in_threadpool(is_publisher, token)
        if publisher is None:
            response = JSONResponse(
                {
                    "detail": "Provide a valid account token in the Authorization header."
                },
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            return await response(scope, receive, send)
        state = request.app.state
        app = state.publisher_mcp if publisher else state.reader_mcp
        await app(scope, receive, send)
