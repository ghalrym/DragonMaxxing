from typing import Annotated
from urllib.parse import urlsplit

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse

from cedar.auth import bearer_account
from cedar.db import Session
from cedar.news import categories, find_article, newsroom_list, save_article
from cedar.schemas import ArticleChanges, ArticleDetail, ArticleInfo, ArticleInput, ArticlePage, CategoryInfo


def make_server(name, instructions):
    return FastMCP(
        name, instructions=instructions, host="0.0.0.0",
        streamable_http_path="/mcp", stateless_http=True, json_response=True,
    )


reader = make_server("The Cedar Post", "Find and read local stories from Cedarbrook and the valley.")
newsroom = make_server("The Cedar Post Newsroom", "Read, publish and update Cedar Post stories.")


def list_categories() -> list[CategoryInfo]:
    """List all Cedar Post sections and their slugs."""
    with Session() as db:
        return [CategoryInfo.model_validate(section) for section in categories(db)]


def list_articles(
    category: Annotated[str | None, Field(max_length=48)] = None,
    query: Annotated[str | None, Field(max_length=100)] = None,
    premium: bool | None = None,
    limit: Annotated[int, Field(ge=1, le=50)] = 10,
    offset: Annotated[int, Field(ge=0, le=100_000)] = 0,
) -> ArticlePage:
    """Find published stories, newest first. Search headlines, summaries and bylines."""
    with Session() as db:
        items, total = newsroom_list(db, category=category, query=query, premium=premium,
                                     limit=limit, offset=offset)
        return ArticlePage(items=[ArticleInfo.model_validate(item) for item in items],
                           total=total, limit=limit, offset=offset)


def read_article(slug: str) -> ArticleDetail:
    """Read the full Markdown body and metadata of a published story by its slug."""
    with Session() as db:
        return ArticleDetail.model_validate(find_article(db, slug))


def publish_article(article: ArticleInput) -> ArticleDetail:
    """Create a story. Set premium to require an account, or published to false to save a draft."""
    with Session() as db:
        return ArticleDetail.model_validate(save_article(db, article))


def update_article(slug: str, changes: ArticleChanges) -> ArticleDetail:
    """Update a story by slug, including its premium flag and published status."""
    with Session() as db:
        article = find_article(db, slug, include_drafts=True)
        return ArticleDetail.model_validate(save_article(db, changes, article))


for server in (reader, newsroom):
    for tool in (list_categories, list_articles, read_article):
        server.add_tool(tool, annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))

newsroom.add_tool(publish_article, annotations=ToolAnnotations(destructiveHint=False, openWorldHint=True))
newsroom.add_tool(update_article, annotations=ToolAnnotations(destructiveHint=True, openWorldHint=True))


def authenticate_agent(authorization):
    with Session() as db:
        return bearer_account(db, authorization)


class AgentEndpoint:
    def __init__(self):
        self.reader_app = reader.streamable_http_app()
        self.newsroom_app = newsroom.streamable_http_app()

    async def __call__(self, scope, receive, send):
        request = Request(scope)
        origin = request.headers.get("origin")
        if origin:
            try:
                parsed = urlsplit(origin)
                allowed = parsed.scheme == request.url.scheme and parsed.netloc == request.url.netloc
            except ValueError:
                allowed = False
            if not allowed:
                response = JSONResponse({"error": "Origin is not allowed."}, status_code=403)
                await response(scope, receive, send)
                return
        account = await run_in_threadpool(authenticate_agent, request.headers.get("authorization"))
        if account is None:
            response = JSONResponse(
                {"error": "Provide a Cedar Post access key as a Bearer token."},
                status_code=401, headers={"WWW-Authenticate": 'Bearer realm="The Cedar Post"'},
            )
            await response(scope, receive, send)
            return
        app = self.newsroom_app if account.is_admin else self.reader_app
        await app(scope, receive, send)
