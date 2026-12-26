from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text

from cedar.auth import request_account
from cedar.db import get_db
from cedar.news import categories, find_article, newsroom_list, require_full_story, save_article
from cedar.schemas import ArticleChanges, ArticleDetail, ArticleInfo, ArticleInput, ArticlePage, CategoryInfo


api = APIRouter(prefix="/api/v1")
access_key = HTTPBearer(auto_error=False, scheme_name="Cedar Post access key")


def read_account(request: Request, db=Depends(get_db),
                 credentials: HTTPAuthorizationCredentials | None = Depends(access_key)):
    return request_account(db, request)


def admin_account(request: Request, db=Depends(get_db),
                  credentials: HTTPAuthorizationCredentials | None = Depends(access_key)):
    account = request_account(db, request, require_bearer=True)
    if not account.is_admin:
        raise HTTPException(403, "A newsroom access key is required to publish.")
    return account


@api.get("/categories", response_model=list[CategoryInfo], tags=["Read"])
def list_categories(db=Depends(get_db)):
    return categories(db)


@api.get("/articles", response_model=ArticlePage, tags=["Read"])
def list_articles(
    category: Annotated[str | None, Query(max_length=48)] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    premium: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 24,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
    db=Depends(get_db),
):
    items, total = newsroom_list(db, category=category, query=q, premium=premium,
                                 limit=limit, offset=offset)
    return ArticlePage(items=[ArticleInfo.model_validate(item) for item in items],
                       total=total, limit=limit, offset=offset)


@api.get("/articles/{slug}", response_model=ArticleDetail, tags=["Read"],
         responses={403: {"description": "A free account is required for premium content."}})
def read_article(slug: str, db=Depends(get_db), account=Depends(read_account)):
    article = find_article(db, slug)
    require_full_story(article, account)
    return article


@api.post("/articles", response_model=ArticleDetail, status_code=201, tags=["Newsroom"])
def publish_article(fields: ArticleInput, db=Depends(get_db), account=Depends(admin_account)):
    return save_article(db, fields)


@api.patch("/articles/{slug}", response_model=ArticleDetail, tags=["Newsroom"])
def edit_article(slug: str, fields: ArticleChanges, db=Depends(get_db), account=Depends(admin_account)):
    return save_article(db, fields, find_article(db, slug, include_drafts=True))


def health(db=Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}
