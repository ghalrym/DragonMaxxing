import hashlib
import io
import json
import math
import os
import re
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime
from pathlib import Path
from typing import Annotated

import bleach
import markdown
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware

from .db import get_db
from .models import Article, Credential, User
from .security import api_csrf, check_password, csrf, current_user, issue_key, password_hash, require_user
from .seed import CATEGORIES

app = FastAPI(title='The Cedar Post API', version='1.0.0', description='Independent local news, for people and their agents. Premium means a free account, never a subscription.')
app.add_middleware(SessionMiddleware, secret_key=os.getenv('SECRET_KEY', 'local-cedar-post-development-secret'), same_site='lax', https_only=os.getenv('COOKIE_SECURE', 'false') == 'true', max_age=1209600)
app.mount('/static', StaticFiles(directory='app/static'), name='static')
app.mount('/seed/images', StaticFiles(directory='seed_data/images'), name='seed-images')
Path('uploads').mkdir(exist_ok=True)
app.mount('/uploads', StaticFiles(directory='uploads'), name='uploads')
templates = Jinja2Templates(directory='app/templates')
DB = Annotated[Session, Depends(get_db)]

def rich_text(value):
    html = markdown.markdown(value, extensions=['tables', 'fenced_code'])
    return bleach.clean(html, tags={'p','br','h2','h3','h4','strong','em','ul','ol','li','blockquote','a','table','thead','tbody','tr','th','td','code','pre','hr'}, attributes={'a': ['href', 'title'], 'th': ['align'], 'td': ['align']}, protocols={'http', 'https', 'mailto'})

templates.env.filters['markdown'] = rich_text
templates.env.filters['reading_time'] = lambda body: max(1, math.ceil(len(body.split()) / 220))

def render(request, name, db, status_code=200, **context):
    if 'csrf' not in request.session:
        request.session['csrf'] = secrets.token_urlsafe(24)
    return templates.TemplateResponse(request=request, name=name, context={'user': current_user(request, db), 'categories': CATEGORIES, 'csrf_token': request.session['csrf'], 'active': '', **context}, status_code=status_code)

@app.exception_handler(HTTPException)
async def http_error(request, exc):
    if request.url.path.startswith(('/api/', '/mcp')) or 'application/json' in request.headers.get('accept', ''):
        return JSONResponse({'detail': exc.detail}, status_code=exc.status_code, headers=exc.headers)
    return templates.TemplateResponse(request=request, name='error.html', context={'user':None, 'categories':CATEGORIES, 'active':'', 'code':exc.status_code, 'message':exc.detail}, status_code=exc.status_code)

@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    if request.url.path.startswith(('/api/', '/mcp')):
        return JSONResponse({'detail': json.loads(json.dumps(exc.errors(), default=str))}, status_code=422)
    return templates.TemplateResponse(request=request, name='error.html', context={'user':None, 'categories':CATEGORIES, 'active':'', 'code':422, 'message':'Some information is missing or too long. Go back and check the form.'}, status_code=422)


def article_query(category=None, q=None):
    stmt = select(Article).where(Article.published.is_(True))
    if category:
        if category not in CATEGORIES:
            raise HTTPException(404, 'That section does not exist.')
        stmt = stmt.where(Article.category == category)
    if q:
        term = '%' + q[:200].replace('%', '').replace('_', '') + '%'
        stmt = stmt.where(or_(Article.title.ilike(term), Article.summary.ilike(term), Article.body.ilike(term)))
    return stmt.order_by(Article.created_at.desc(), Article.id.desc())

@app.get('/', response_class=HTMLResponse)
def home(request: Request, db: DB):
    articles = list(db.scalars(select(Article).where(Article.published.is_(True)).order_by(Article.id)))
    latest_articles = list(db.scalars(select(Article).where(Article.published.is_(True)).order_by(Article.created_at.desc(), Article.id.desc()).limit(4)))
    return render(request, 'home.html', db, articles=articles, latest_articles=latest_articles)

@app.get('/category/{category}', response_class=HTMLResponse)
def category_page(category: str, request: Request, db: DB):
    articles = list(db.scalars(article_query(category)))
    return render(request, 'listing.html', db, articles=articles, title=CATEGORIES[category], eyebrow='YOUR TOWN, EVERY ANGLE', active=category, q='')

@app.get('/latest', response_class=HTMLResponse)
def latest_page(request: Request, db: DB):
    articles = list(db.scalars(article_query()))
    return render(request, 'listing.html', db, articles=articles, title='The latest stories', eyebrow='FRESH FROM THE NEWSROOM', q='')

@app.get('/search', response_class=HTMLResponse)
def search_page(request: Request, db: DB, q: str = ''):
    articles = list(db.scalars(article_query(q=q))) if q.strip() else []
    return render(request, 'listing.html', db, articles=articles, title='Search the Post', eyebrow='FOLLOW YOUR CURIOSITY', q=q, is_search=True)

@app.get('/story/{slug}', response_class=HTMLResponse)
def story(slug: str, request: Request, db: DB):
    article = db.scalar(select(Article).where(Article.slug == slug, Article.published.is_(True)))
    if not article:
        raise HTTPException(404, 'This story could not be found.')
    related = list(db.scalars(select(Article).where(Article.published.is_(True), Article.id != article.id).limit(3)))
    return render(request, 'story.html', db, article=article, active=article.category, related=related)

@app.get('/about')
def about(request: Request, db: DB):
    return render(request, 'about.html', db)

@app.get('/join')
def join(request: Request, db: DB, next: str = '/account'):
    return render(request, 'auth.html', db, mode='join', next=next)

@app.get('/login')
def login_page(request: Request, db: DB, next: str = '/account'):
    return render(request, 'auth.html', db, mode='login', next=next)

attempts = defaultdict(deque)
def throttle(request):
    ip = request.client.host if request.client else 'unknown'
    bucket = attempts[ip]
    now = time.monotonic()
    while bucket and bucket[0] < now - 300:
        bucket.popleft()
    if len(bucket) >= 20:
        raise HTTPException(429, 'Too many attempts. Please try again in five minutes.')
    bucket.append(now)
    if len(attempts) > 10000:
        for key in list(attempts):
            if not attempts[key] or attempts[key][-1] < now - 300:
                del attempts[key]

class AuthInput(BaseModel):
    username: str = Field(min_length=3, max_length=80, pattern=r'^[a-zA-Z0-9_.@+-]+$')
    password: str = Field(min_length=8, max_length=128)

class LoginInput(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=128)

def register_user(db, data):
    user = User(username=data.username.lower(), password_hash=password_hash(data.password), is_admin=False)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'That username is already taken.')
    return user

def authenticate(db, username, password):
    user = db.scalar(select(User).where(User.username == username.lower()))
    if not user or not check_password(password, user.password_hash):
        raise HTTPException(401, 'The username or password is incorrect.')
    return user

def safe_next(value):
    return value if value.startswith('/') and not value.startswith('//') and '\\' not in value else '/account'

@app.post('/auth/{mode}')
def auth_form(mode: str, request: Request, db: DB, username: str = Form(...), password: str = Form(...), csrf_token: str = Form(''), next: str = Form('/account')):
    csrf(request, csrf_token)
    throttle(request)
    if mode not in ('join', 'login'):
        raise HTTPException(404)
    try:
        if mode == 'join':
            try:
                data = AuthInput(username=username, password=password)
            except ValueError:
                raise HTTPException(422, 'Use a username of 3–80 letters, numbers, or . _ @ + - and a password of 8–128 characters.')
            user = register_user(db, data)
        else:
            user = authenticate(db, username, password)
        request.session.clear()
        request.session['token'] = issue_key(db, user, 'session', 'Browser session')
        request.session['csrf'] = secrets.token_urlsafe(24)
        return RedirectResponse(safe_next(next), 303)
    except HTTPException as exc:
        return render(request, 'auth.html', db, status_code=exc.status_code, mode=mode, next=next, error=exc.detail)

@app.post('/logout')
def logout(request: Request, db: DB, csrf_token: str = Form('')):
    csrf(request, csrf_token)
    token = request.session.get('token', '')
    cred = db.scalar(select(Credential).where(Credential.digest == hashlib.sha256(token.encode()).hexdigest()))
    if cred:
        db.delete(cred)
        db.commit()
    request.session.clear()
    return RedirectResponse('/', 303)

@app.get('/account')
def account(request: Request, db: DB):
    user = current_user(request, db)
    if not user:
        return RedirectResponse('/login?next=/account', 303)
    keys = list(db.scalars(select(Credential).where(Credential.user_id == user.id, Credential.kind == 'agent')))
    key = request.session.pop('new_key', None)
    return render(request, 'account.html', db, keys=keys, new_key=key)

@app.post('/account/keys')
def new_key(request: Request, db: DB, csrf_token: str = Form(''), label: str = Form('My news agent', max_length=100)):
    csrf(request, csrf_token)
    user = require_user(request, db)
    request.session['new_key'] = issue_key(db, user, label=label)
    return RedirectResponse('/account', 303)

@app.post('/account/keys/{key_id}/revoke')
def revoke_key(key_id: int, request: Request, db: DB, csrf_token: str = Form('')):
    csrf(request, csrf_token)
    user = require_user(request, db)
    key = db.get(Credential, key_id)
    if not key or key.user_id != user.id or key.kind != 'agent':
        raise HTTPException(404, 'Key not found.')
    db.delete(key)
    db.commit()
    return RedirectResponse('/account', 303)

class ArticleInput(BaseModel):
    title: str = Field(min_length=5, max_length=300)
    summary: str = Field(min_length=10, max_length=3000)
    body: str = Field(min_length=20, max_length=100000)
    author: str = Field(min_length=1, max_length=100)
    category: str
    image: str = Field(default='', max_length=300)
    image_alt: str = Field(default='', max_length=300)
    premium: bool = False
    published: bool = True
    @field_validator('category')
    @classmethod
    def valid_category(cls, value):
        if value not in CATEGORIES:
            raise ValueError('Choose a valid category.')
        return value
    @field_validator('image')
    @classmethod
    def valid_image(cls, value):
        if value and (not value.startswith(('/uploads/', '/seed/images/')) or '..' in value or '?' in value or '#' in value):
            raise ValueError('Use an uploaded or seed image path.')
        return value

def save_article(db, data, article=None):
    if article is None:
        slug = re.sub('[^a-z0-9]+', '-', data.title.lower()).strip('-')[:140] or 'story'
        if db.scalar(select(Article).where(Article.slug == slug)):
            slug += '-' + secrets.token_hex(4)
        article = Article(slug=slug)
        db.add(article)
    for key, value in data.model_dump().items():
        setattr(article, key, value)
    db.commit()
    return article

def article_data(article, user=None, include_body=False):
    locked = article.premium and not user
    data = {key: getattr(article, key) for key in ('id', 'slug', 'title', 'summary', 'author', 'category', 'image', 'image_alt', 'premium', 'published')}
    data.update(created_at=article.created_at.isoformat(), updated_at=article.updated_at.isoformat(), locked=bool(locked), url='/story/' + article.slug)
    if include_body and not locked:
        data['body'] = article.body
    return data

@app.get('/admin')
def admin(request: Request, db: DB):
    user = current_user(request, db)
    if not user:
        return render(request, 'auth.html', db, mode='login', next='/admin', admin_login=True)
    require_user(request, db, admin=True)
    articles = list(db.scalars(select(Article).order_by(Article.id.desc())))
    return render(request, 'admin.html', db, articles=articles)

@app.get('/admin/new')
@app.get('/admin/edit/{article_id}')
def editor(request: Request, db: DB, article_id: int | None = None):
    require_user(request, db, admin=True)
    article = db.get(Article, article_id) if article_id else None
    if article_id and not article:
        raise HTTPException(404, 'Story not found.')
    return render(request, 'editor.html', db, article=article)

async def store_upload(upload):
    if not upload or not upload.filename:
        return None
    raw = await upload.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        raise HTTPException(413, 'Choose an image smaller than 8 MB.')
    try:
        img = Image.open(io.BytesIO(raw))
        if img.width * img.height > 24000000:
            raise HTTPException(413, 'Image dimensions are too large.')
        img.load()
        img = img.convert('RGB')
        img.thumbnail((2400, 2400))
        filename = secrets.token_hex(16) + '.jpg'
        img.save(Path('uploads') / filename, 'JPEG', quality=90)
        return '/uploads/' + filename
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise HTTPException(422, 'Upload a valid JPEG, PNG, or WebP image.')

@app.post('/admin/save')
async def editor_save(request: Request, db: DB, title: str = Form(...), summary: str = Form(...), body: str = Form(...), author: str = Form(...), category: str = Form(...), image: str = Form(''), image_alt: str = Form(''), premium: bool = Form(False), published: bool = Form(False), article_id: str = Form(''), csrf_token: str = Form(''), upload: UploadFile | None = File(None)):
    require_user(request, db, admin=True)
    csrf(request, csrf_token)
    article = db.get(Article, int(article_id)) if article_id.isdigit() else None
    if article_id and not article:
        raise HTTPException(404, 'Story not found.')
    image = await store_upload(upload) or image
    try:
        data = ArticleInput(title=title, summary=summary, body=body, author=author, category=category, image=image, image_alt=image_alt, premium=premium, published=published)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    save_article(db, data, article)
    return RedirectResponse('/admin?saved=1', 303)

@app.post('/admin/delete/{article_id}')
def delete_form(article_id: int, request: Request, db: DB, csrf_token: str = Form('')):
    require_user(request, db, admin=True)
    csrf(request, csrf_token)
    article = db.get(Article, article_id)
    if not article:
        raise HTTPException(404, 'Story not found.')
    db.delete(article)
    db.commit()
    return RedirectResponse('/admin', 303)

@app.get('/api/categories')
def api_categories():
    return {'categories': [{'slug': key, 'name': value} for key, value in CATEGORIES.items()]}

@app.get('/api/articles')
def api_articles(request: Request, db: DB, category: str | None = None, q: str | None = None, limit: int = 20, offset: int = 0):
    if not 1 <= limit <= 100 or offset < 0:
        raise HTTPException(422, 'limit must be 1–100; offset must be nonnegative.')
    stmt = article_query(category, q)
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    user = current_user(request, db)
    return {'items': [article_data(a, user) for a in db.scalars(stmt.limit(limit).offset(offset))], 'total': total, 'limit': limit, 'offset': offset}

@app.get('/api/articles/{article_id}')
def api_article(article_id: int, request: Request, db: DB):
    user = current_user(request, db)
    article = db.get(Article, article_id)
    if not article or (not article.published and not (user and user.is_admin)):
        raise HTTPException(404, 'Story not found.')
    if article.premium and not user:
        raise HTTPException(401, 'This story is for free members. Create an account and use a bearer key.')
    return article_data(article, user, True)

@app.post('/api/auth/register', status_code=201)
def api_register(data: AuthInput, request: Request, db: DB):
    throttle(request)
    user = register_user(db, data)
    return {'access_token': issue_key(db, user, label='REST registration key'), 'token_type': 'bearer', 'username': user.username}

@app.post('/api/auth/login')
def api_login(data: LoginInput, request: Request, db: DB):
    throttle(request)
    user = authenticate(db, data.username, data.password)
    return {'access_token': issue_key(db, user, label='REST login key'), 'token_type': 'bearer', 'username': user.username}

@app.get('/api/me')
def api_me(request: Request, db: DB):
    user = require_user(request, db)
    return {'id': user.id, 'username': user.username, 'is_admin': user.is_admin}

@app.post('/api/articles', status_code=201)
def api_create(data: ArticleInput, request: Request, db: DB):
    user = require_user(request, db, admin=True)
    api_csrf(request)
    return article_data(save_article(db, data), user, True)

@app.put('/api/articles/{article_id}')
def api_update(article_id: int, data: ArticleInput, request: Request, db: DB):
    user = require_user(request, db, admin=True)
    api_csrf(request)
    article = db.get(Article, article_id)
    if not article:
        raise HTTPException(404, 'Story not found.')
    return article_data(save_article(db, data, article), user, True)

@app.delete('/api/articles/{article_id}', status_code=204)
def api_delete(article_id: int, request: Request, db: DB):
    require_user(request, db, admin=True)
    api_csrf(request)
    article = db.get(Article, article_id)
    if not article:
        raise HTTPException(404, 'Story not found.')
    db.delete(article)
    db.commit()
    return Response(status_code=204)

@app.post('/api/media', status_code=201)
async def api_media(request: Request, db: DB, file: UploadFile = File(...)):
    require_user(request, db, admin=True)
    api_csrf(request)
    path = await store_upload(file)
    if not path:
        raise HTTPException(422, 'An image is required.')
    return {'url': path}

@app.get('/health')
def health(db: DB):
    db.execute(select(1))
    return {'status': 'ok'}

# Stateless Streamable HTTP MCP: JSON responses, no server-side session required.
READ_TOOLS = [
    {'name': 'list_articles', 'description': 'Get the latest published Cedar Post headlines, with optional category and search. Call get_article for full text.', 'inputSchema': {'type':'object','properties':{'category':{'type':'string','enum':list(CATEGORIES)},'query':{'type':'string'},'limit':{'type':'integer','minimum':1,'maximum':100},'offset':{'type':'integer','minimum':0}},'additionalProperties':False}},
    {'name': 'get_article', 'description': 'Read a full article, including free member stories.', 'inputSchema': {'type':'object','properties':{'id':{'type':'integer'}},'required':['id'],'additionalProperties':False}},
    {'name':'list_categories','description':'List news sections and their slugs.','inputSchema':{'type':'object','properties':{},'additionalProperties':False}}
]
ADMIN_TOOLS = [
    {'name':'create_article','description':'Create a news article. Set premium=true to require a free account. Set published=false to save a draft. Upload images using POST /api/media first.', 'inputSchema':ArticleInput.model_json_schema()},
    {'name':'update_article','description':'Replace an article by id. All required article fields must be supplied.', 'inputSchema':{'type':'object','properties':{'id':{'type':'integer'},'article':ArticleInput.model_json_schema()},'required':['id','article']}},
    {'name':'delete_article','description':'Permanently delete an article by id.','inputSchema':{'type':'object','properties':{'id':{'type':'integer'}},'required':['id']}},
    {'name':'list_drafts','description':'List unpublished newsroom drafts.','inputSchema':{'type':'object','properties':{}}}
]

@app.get('/mcp')
def mcp_get():
    return Response(status_code=405, headers={'Allow':'POST, DELETE'})

@app.delete('/mcp')
def mcp_delete():
    return Response(status_code=405, headers={'Allow':'POST'})

@app.post('/mcp')
async def mcp(request: Request, db: DB):
    if not request.headers.get('authorization', '').lower().startswith('bearer '):
        raise HTTPException(401, 'Provide an agent key as Authorization: Bearer <key>.')
    user = require_user(request, db)
    origin = request.headers.get('origin')
    if origin and origin.rstrip('/') != str(request.base_url).rstrip('/'):
        raise HTTPException(403, 'Cross-origin MCP requests are not accepted.')
    try:
        message = await request.json()
    except Exception:
        return JSONResponse({'jsonrpc':'2.0','id':None,'error':{'code':-32700,'message':'Parse error'}}, status_code=400)
    if not isinstance(message, dict) or message.get('jsonrpc') != '2.0' or not isinstance(message.get('method'), str):
        return JSONResponse({'jsonrpc':'2.0','id':None,'error':{'code':-32600,'message':'Invalid Request'}}, status_code=400)
    method = message['method']
    ident = message.get('id')
    if 'id' not in message:
        return Response(status_code=202)
    params = message.get('params', {})
    if not isinstance(params, dict):
        return {'jsonrpc':'2.0','id':ident,'error':{'code':-32602,'message':'Invalid params'}}
    result = None
    if method == 'initialize':
        requested = params.get('protocolVersion')
        version = requested if requested in ('2024-11-05', '2025-03-26', '2025-06-18', '2025-11-25') else '2025-06-18'
        result = {'protocolVersion':version,'capabilities':{'tools':{'listChanged':False}},'serverInfo':{'name':'the-cedar-post','version':'1.0.0'},'instructions':'Independent local news. Membership is free. Reader keys can read; only administrator keys can publish.'}
    elif method == 'ping':
        result = {}
    elif method == 'tools/list':
        result = {'tools': READ_TOOLS + (ADMIN_TOOLS if user.is_admin else [])}
    elif method == 'tools/call':
        name = params.get('name')
        args = params.get('arguments') or {}
        try:
            if not isinstance(args, dict):
                raise ValueError('Arguments must be an object.')
            if name not in [t['name'] for t in READ_TOOLS + (ADMIN_TOOLS if user.is_admin else [])]:
                raise ValueError('Tool not available for this account.')
            if name == 'list_articles':
                data = api_articles(request, db, args.get('category'), args.get('query'), int(args.get('limit', 20)), int(args.get('offset', 0)))
            elif name == 'get_article':
                data = api_article(int(args['id']), request, db)
            elif name == 'list_categories':
                data = api_categories()
            elif name == 'list_drafts':
                data = {'items':[article_data(a, user, True) for a in db.scalars(select(Article).where(Article.published.is_(False)).order_by(Article.id.desc()))]}
            elif name == 'create_article':
                data = article_data(save_article(db, ArticleInput(**args)), user, True)
            elif name == 'update_article':
                article = db.get(Article, int(args['id']))
                if not article:
                    raise ValueError('Story not found.')
                data = article_data(save_article(db, ArticleInput(**args['article']), article), user, True)
            elif name == 'delete_article':
                article = db.get(Article, int(args['id']))
                if not article:
                    raise ValueError('Story not found.')
                db.delete(article)
                db.commit()
                data = {'deleted':True}
            result = {'content':[{'type':'text','text':json.dumps(data)}], 'isError':False}
        except (ValueError, KeyError, TypeError, HTTPException) as exc:
            result = {'content':[{'type':'text','text':str(exc.detail) if isinstance(exc, HTTPException) else str(exc)}], 'isError':True}
    else:
        return {'jsonrpc':'2.0','id':ident,'error':{'code':-32601,'message':'Method not found'}}
    return {'jsonrpc':'2.0','id':ident,'result':result}
