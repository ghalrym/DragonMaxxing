"""REST endpoints and FastAPI integration for the MCP transport."""

from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import AwareDatetime, ValidationError
from sqlalchemy.orm import Session

from agent import AgentEndpoint, lifespan
from articles import (
    ArticleChanges,
    ArticleDetail,
    ArticleId,
    ArticleInput,
    ArticlePage,
    Category,
    categories,
    delete_article,
    find_articles,
    save_article,
)
from database import Article, User, get_db, resolve_token

__all__ = ["ArticleInput", "delete_article", "install", "lifespan", "save_article"]

router = APIRouter(prefix="/api", tags=["News"])
Database = Annotated[Session, Depends(get_db)]
bearer = HTTPBearer(
    auto_error=False, description="Generate a token on your account page."
)


def current_user(
    request: Request,
    db: Database,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User | None:
    if "authorization" in request.headers:
        user = credentials and resolve_token(db, credentials.credentials, "api")
        if not user:
            raise HTTPException(
                401,
                "Invalid or revoked API token",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return user
    if request.method == "GET" and (cookie := request.cookies.get("session")):
        return resolve_token(db, cookie, "session")
    return None


Reader = Annotated[User | None, Depends(current_user)]


def require_admin(user: Reader):
    if not user:
        raise HTTPException(
            401, "API token required", headers={"WWW-Authenticate": "Bearer"}
        )
    if not user.is_admin:
        raise HTTPException(403, "Publishing requires an administrator token")


def lookup(db: Session, article_id: int) -> Article:
    article = db.get(Article, article_id)
    if article is None:
        raise HTTPException(404, "Article not found")
    return article


@router.get("/categories")
def list_categories(db: Database, user: Reader) -> list[Category]:
    """All sections with published article counts."""
    return categories(db)


@router.get("/articles")
def list_articles(
    db: Database,
    user: Reader,
    q: str = Query("", max_length=200, pattern=r"^[^\x00]*$"),
    category: str = Query("", max_length=80, pattern=r"^[^\x00]*$"),
    author: str = Query("", max_length=120, pattern=r"^[^\x00]*$"),
    premium: bool | None = None,
    since: AwareDatetime | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=2147483647),
) -> ArticlePage:
    """Newest first. Search public metadata and accessible article text. Use since for new publications."""
    return find_articles(
        db,
        member=user is not None,
        q=q,
        category=category,
        author=author,
        premium=premium,
        since=since,
        limit=limit,
        offset=offset,
    )


@router.get("/articles/{article_id}")
def read_article(article_id: ArticleId, db: Database, user: Reader) -> ArticleDetail:
    """Read Markdown. Premium articles require a free account."""
    article = lookup(db, article_id)
    if article.premium and user is None:
        raise HTTPException(
            401,
            "Sign in to read premium articles",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return ArticleDetail.model_validate(article)


@router.post("/articles", status_code=201, dependencies=[Depends(require_admin)])
def publish_article(
    data: ArticleInput, db: Database, response: Response
) -> ArticleDetail:
    """Publish immediately with an administrator token."""
    article = save_article(db, data)
    response.headers["Location"] = f"/api/articles/{article.id}"
    return ArticleDetail.model_validate(article)


@router.put("/articles/{article_id}", dependencies=[Depends(require_admin)])
def replace_article(
    article_id: ArticleId, data: ArticleInput, db: Database
) -> ArticleDetail:
    """Replace an article while preserving its ID and publication date."""
    return ArticleDetail.model_validate(save_article(db, data, lookup(db, article_id)))


@router.patch("/articles/{article_id}", dependencies=[Depends(require_admin)])
def edit_article(
    article_id: ArticleId, changes: ArticleChanges, db: Database
) -> ArticleDetail:
    """Update only the supplied fields. Use an empty string to clear optional text."""
    article = lookup(db, article_id)
    try:
        data = changes.apply(article)
    except ValidationError as exc:
        raise HTTPException(
            422, exc.errors(include_context=False, include_input=False)
        ) from exc
    return ArticleDetail.model_validate(save_article(db, data, article))


@router.delete(
    "/articles/{article_id}", status_code=204, dependencies=[Depends(require_admin)]
)
def remove_article(article_id: ArticleId, db: Database) -> Response:
    """Permanently remove an article."""
    delete_article(db, lookup(db, article_id))
    return Response(status_code=204)


def install(app: FastAPI):
    app.include_router(router)
    app.add_route("/mcp", AgentEndpoint(), methods=["GET", "POST", "DELETE"])
