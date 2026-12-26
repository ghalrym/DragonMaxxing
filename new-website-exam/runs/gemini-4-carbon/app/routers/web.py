from datetime import datetime, timezone
from html import escape
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import get_db
from app.markdown_utils import (
    estimate_reading_time_minutes,
    extract_lead_paragraph_markdown,
    render_markdown_safe,
    strip_markdown_to_text,
)
from app.models import ApiToken, Article, Bookmark, Category, User
from app.security import decrypt_api_token, get_optional_user
from app.template_env import build_public_context, templates

router = APIRouter(include_in_schema=False)


@router.get("/", response_class=HTMLResponse)
def home_page(
    request: Request,
    filter_type: str = Query(default="all", alias="filter"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    all_articles = db.scalars(
        select(Article)
        .options(joinedload(Article.category))
        .where(Article.is_published.is_(True))
        .order_by(Article.published_at.desc(), Article.id.desc())
    ).all()

    featured_articles = [a for a in all_articles if a.is_featured]
    hero_article = featured_articles[0] if featured_articles else (all_articles[0] if all_articles else None)
    secondary_featured = [a for a in featured_articles if hero_article and a.id != hero_article.id][:3]
    if len(secondary_featured) < 3:
        used_ids = {hero_article.id} if hero_article else set()
        used_ids.update(a.id for a in secondary_featured)
        for art in all_articles:
            if art.id not in used_ids:
                secondary_featured.append(art)
                used_ids.add(art.id)
            if len(secondary_featured) >= 3:
                break

    premium_exclusives = [a for a in all_articles if a.is_premium][:4]

    if filter_type == "premium":
        stream_articles = [a for a in all_articles if a.is_premium]
    elif filter_type == "free":
        stream_articles = [a for a in all_articles if not a.is_premium]
    else:
        stream_articles = all_articles

    # Build map pins for the interactive Cedarbrook River Valley SVG Dispatch Map
    map_pins = []
    for idx, art in enumerate(all_articles[:12]):
        mx = art.map_x if art.map_x is not None else float(22 + (idx * 13) % 62)
        my = art.map_y if art.map_y is not None else float(25 + (idx * 17) % 52)
        map_pins.append(
            {
                "id": art.id,
                "slug": art.slug,
                "title": art.title,
                "summary": art.summary,
                "author": art.author,
                "category_name": art.category.name if art.category else "Valley News",
                "category_slug": art.category.slug if art.category else "community-events",
                "location_tag": art.location_tag or "Cedarbrook Valley",
                "image_url": art.image_url,
                "is_premium": art.is_premium,
                "map_x": mx,
                "map_y": my,
                "reading_time": estimate_reading_time_minutes(art.content),
            }
        )

    # Group articles by category for section desks showcase
    categories = db.scalars(
        select(Category)
        .options(joinedload(Category.articles))
        .order_by(Category.display_order.asc(), Category.name.asc())
    ).unique().all()

    category_sections = []
    for cat in categories:
        pub = sorted(
            [a for a in cat.articles if a.is_published],
            key=lambda x: x.published_at,
            reverse=True,
        )
        if pub:
            category_sections.append(
                {
                    "category": cat,
                    "articles": pub[:3],
                    "total_count": len(pub),
                }
            )

    ctx = build_public_context(
        request,
        db,
        current_user,
        active_nav="home",
        filter_type=filter_type,
        hero_article=hero_article,
        secondary_featured=secondary_featured,
        premium_exclusives=premium_exclusives,
        stream_articles=stream_articles,
        map_pins=map_pins,
        category_sections=category_sections,
    )
    return templates.TemplateResponse(request=request, name="index.html", context=ctx)


@router.get("/category/{slug}", response_class=HTMLResponse)
def category_page(
    request: Request,
    slug: str,
    filter_type: str = Query(default="all", alias="filter"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    category = db.scalar(select(Category).where(Category.slug == slug))
    if category is None:
        raise HTTPException(status_code=404, detail="Editorial category desk not found.")

    articles = db.scalars(
        select(Article)
        .options(joinedload(Article.category))
        .where(Article.category_id == category.id, Article.is_published.is_(True))
        .order_by(Article.published_at.desc(), Article.id.desc())
    ).all()

    if filter_type == "premium":
        displayed_articles = [a for a in articles if a.is_premium]
    elif filter_type == "free":
        displayed_articles = [a for a in articles if not a.is_premium]
    else:
        displayed_articles = articles

    # Other desks sidebar
    other_articles = db.scalars(
        select(Article)
        .options(joinedload(Article.category))
        .where(Article.category_id != category.id, Article.is_published.is_(True))
        .order_by(Article.published_at.desc())
        .limit(4)
    ).all()

    ctx = build_public_context(
        request,
        db,
        current_user,
        active_nav=f"cat:{category.slug}",
        category=category,
        articles=displayed_articles,
        total_in_category=len(articles),
        premium_in_category=sum(1 for a in articles if a.is_premium),
        filter_type=filter_type,
        other_articles=other_articles,
    )
    return templates.TemplateResponse(request=request, name="category.html", context=ctx)


@router.get("/article/{slug}", response_class=HTMLResponse)
def article_page(
    request: Request,
    slug: str,
    unlocked: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    article = db.scalar(
        select(Article)
        .options(joinedload(Article.category))
        .where(Article.slug == slug, Article.is_published.is_(True))
    )
    if article is None:
        raise HTTPException(status_code=404, detail="Dispatch not found in the Cedarbrook archive.")

    article.views_count += 1
    db.commit()

    # STRICT SERVER-SIDE PREMIUM ENFORCEMENT:
    # Unauthenticated visitors never receive full article HTML or plain text for premium articles.
    can_read_full = (not article.is_premium) or (current_user is not None)

    if can_read_full:
        article_html: Optional[str] = render_markdown_safe(article.content)
        article_plain_speech: Optional[str] = (
            f"{article.title}. By {article.author}. {strip_markdown_to_text(article.content)}"
        )
        preview_html = None
    else:
        article_html = None
        article_plain_speech = None
        lead_md = extract_lead_paragraph_markdown(article.content)
        preview_html = render_markdown_safe(lead_md)

    is_bookmarked = False
    active_user_token = None
    if current_user is not None:
        bm = db.scalar(
            select(Bookmark).where(
                Bookmark.user_id == current_user.id, Bookmark.article_id == article.id
            )
        )
        is_bookmarked = bm is not None
        tok_obj = db.scalar(
            select(ApiToken)
            .where(ApiToken.user_id == current_user.id, ApiToken.is_active.is_(True))
            .order_by(ApiToken.created_at.desc())
        )
        if tok_obj:
            active_user_token = decrypt_api_token(tok_obj.token_encrypted)

    related_articles = db.scalars(
        select(Article)
        .options(joinedload(Article.category))
        .where(Article.id != article.id, Article.is_published.is_(True))
        .order_by(
            (Article.category_id == article.category_id).desc(),
            Article.published_at.desc(),
        )
        .limit(3)
    ).all()

    ctx = build_public_context(
        request,
        db,
        current_user,
        active_nav=f"cat:{article.category.slug}" if article.category else "home",
        article=article,
        can_read_full=can_read_full,
        article_html=article_html,
        article_plain_speech=article_plain_speech,
        preview_html=preview_html,
        is_bookmarked=is_bookmarked,
        active_user_token=active_user_token,
        related_articles=related_articles,
        just_unlocked=(unlocked == "1"),
    )
    return templates.TemplateResponse(request=request, name="article.html", context=ctx)


@router.get("/search", response_class=HTMLResponse)
def search_page(
    request: Request,
    q: str = Query(default=""),
    category: str = Query(default=""),
    premium: str = Query(default="all"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    stmt = (
        select(Article)
        .options(joinedload(Article.category))
        .where(Article.is_published.is_(True))
        .order_by(Article.published_at.desc())
    )

    clean_q = q.strip()
    if clean_q:
        pat = f"%{clean_q}%"
        stmt = stmt.where(
            or_(
                Article.title.ilike(pat),
                Article.summary.ilike(pat),
                Article.content.ilike(pat),
                Article.author.ilike(pat),
                Article.location_tag.ilike(pat),
            )
        )

    clean_cat = category.strip()
    if clean_cat:
        stmt = stmt.join(Article.category).where(Category.slug == clean_cat)

    if premium == "premium":
        stmt = stmt.where(Article.is_premium.is_(True))
    elif premium == "free":
        stmt = stmt.where(Article.is_premium.is_(False))

    results = db.scalars(stmt).all()
    ctx = build_public_context(
        request,
        db,
        current_user,
        active_nav="search",
        query=clean_q,
        selected_category=clean_cat,
        selected_premium=premium,
        results=results,
    )
    return templates.TemplateResponse(request=request, name="search.html", context=ctx)


@router.get("/ai-wire", response_class=HTMLResponse)
def ai_wire_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    active_token_value = None
    if current_user is not None:
        tok = db.scalar(
            select(ApiToken)
            .where(ApiToken.user_id == current_user.id, ApiToken.is_active.is_(True))
            .order_by(ApiToken.created_at.desc())
        )
        if tok:
            active_token_value = decrypt_api_token(tok.token_encrypted)

    ctx = build_public_context(
        request,
        db,
        current_user,
        active_nav="ai-wire",
        active_token_value=active_token_value,
    )
    return templates.TemplateResponse(request=request, name="ai_wire.html", context=ctx)


@router.get("/developers", response_class=HTMLResponse)
def developers_api_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> Response:
    active_token_value = None
    if current_user is not None:
        tok = db.scalar(
            select(ApiToken)
            .where(ApiToken.user_id == current_user.id, ApiToken.is_active.is_(True))
            .order_by(ApiToken.created_at.desc())
        )
        if tok:
            active_token_value = decrypt_api_token(tok.token_encrypted)

    ctx = build_public_context(
        request,
        db,
        current_user,
        active_nav="developers",
        active_token_value=active_token_value,
    )
    return templates.TemplateResponse(request=request, name="developers.html", context=ctx)


@router.get("/feed.xml")
def rss_feed(db: Session = Depends(get_db)) -> Response:
    articles = db.scalars(
        select(Article)
        .options(joinedload(Article.category))
        .where(Article.is_published.is_(True))
        .order_by(Article.published_at.desc())
        .limit(25)
    ).all()

    base = settings.site_base_url.rstrip("/")
    now_rfc = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
    items_xml = []
    for art in articles:
        pub_rfc = (
            art.published_at.strftime("%a, %d %b %Y %H:%M:%S +0000")
            if art.published_at
            else now_rfc
        )
        desc = art.summary
        if art.is_premium:
            desc = f"[Subscriber Exclusive — Free Reader Account & MCP Key Required] {desc}"
        items_xml.append(
            f"""    <item>
      <title>{escape(art.title)}</title>
      <link>{escape(base)}/article/{escape(art.slug)}</link>
      <guid>{escape(base)}/article/{escape(art.slug)}</guid>
      <pubDate>{pub_rfc}</pubDate>
      <category>{escape(art.category.name if art.category else 'News')}</category>
      <description>{escape(desc)}</description>
    </item>"""
        )

    rss_doc = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>{escape(settings.app_name)}</title>
    <link>{escape(base)}</link>
    <description>{escape(settings.tagline)}</description>
    <lastBuildDate>{now_rfc}</lastBuildDate>
{chr(10).join(items_xml)}
  </channel>
</rss>"""
    return Response(content=rss_doc, media_type="application/rss+xml; charset=utf-8")
