import os, secrets, re
from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import select
from pydantic import BaseModel, Field
import markdown, bleach
from app.db import Session, User, Article
from app.security import hash_password, check_password, token_hash

app = FastAPI(title='The Cedar Current API')
app.add_middleware(SessionMiddleware, secret_key=os.getenv('SECRET_KEY', 'local-dev-change-me'), same_site='lax')
app.mount('/static', StaticFiles(directory='app/static'), name='static')
app.mount('/seed_data/images', StaticFiles(directory='seed_data/images'), name='images')
templates = Jinja2Templates(directory='app/templates')
def render_md(text):
    return bleach.clean(markdown.markdown(text, extensions=['tables']), tags=['p','h2','h3','strong','em','blockquote','ul','ol','li','table','thead','tbody','tr','th','td','a'], attributes={'a':['href','title']}, strip=True)
templates.env.filters['markdown'] = render_md

def current(request, db):
    auth = request.headers.get('authorization', '')
    if auth.lower().startswith('bearer '): return db.scalar(select(User).where(User.token_hash == token_hash(auth[7:])))
    uid = request.session.get('uid')
    return db.get(User, uid) if uid else None

def context(request, db, **kwargs):
    categories = list(db.scalars(select(Article.category).distinct().order_by(Article.category)))
    return dict(request=request, user=current(request, db), categories=categories, **kwargs)
def view(request, name, **kwargs):
    with Session() as db: return templates.TemplateResponse(request, name, context(request, db, **kwargs))
def serial(a, user, full=True):
    data = dict(id=a.id, slug=a.slug, title=a.title, author=a.author, category=a.category, image=a.image, premium=a.premium, published_at=a.published_at.isoformat())
    if full and (not a.premium or user): data['body'] = a.body
    return data

@app.get('/', response_class=HTMLResponse)
def home(request: Request):
    with Session() as db:
        articles = list(db.scalars(select(Article).order_by(Article.id)))
        return templates.TemplateResponse(request, 'home.html', context(request, db, articles=articles, category=None))
@app.get('/category/{category}', response_class=HTMLResponse)
def category(request: Request, category: str):
    with Session() as db:
        articles = list(db.scalars(select(Article).where(Article.category == category).order_by(Article.id.desc())))
        if not articles: raise HTTPException(404)
        return templates.TemplateResponse(request, 'home.html', context(request, db, articles=articles, category=category))
@app.get('/article/{slug}', response_class=HTMLResponse)
def article(request: Request, slug: str):
    with Session() as db:
        a = db.scalar(select(Article).where(Article.slug == slug))
        if not a: raise HTTPException(404)
        return templates.TemplateResponse(request, 'article.html', context(request, db, article=a))
@app.get('/login', response_class=HTMLResponse)
def login_page(request: Request): return view(request, 'auth.html', mode='login', error=None)
@app.get('/register', response_class=HTMLResponse)
def register_page(request: Request): return view(request, 'auth.html', mode='register', error=None)
@app.post('/{mode}')
def auth(request: Request, mode: str, username: str = Form(...), password: str = Form(...)):
    if mode not in ('login','register'): raise HTTPException(404)
    username = username.strip()
    with Session() as db:
        u = db.scalar(select(User).where(User.username == username))
        error = None
        if mode == 'register':
            if not 3 <= len(username) <= 80 or len(password) < 8: error = 'Use a username of at least 3 characters and a password of at least 8 characters.'
            elif u: error = 'That username is already taken.'
            else:
                u = User(username=username, password=hash_password(password)); db.add(u); db.commit()
        elif not u or not check_password(password, u.password): error = 'Incorrect username or password.'
        if error: return templates.TemplateResponse(request, 'auth.html', context(request, db, mode=mode, error=error), status_code=400)
        request.session.clear(); request.session['uid'] = u.id
    return RedirectResponse('/account', status_code=303)
@app.post('/logout')
def logout(request: Request):
    request.session.clear(); return RedirectResponse('/', status_code=303)
@app.get('/account', response_class=HTMLResponse)
def account(request: Request):
    with Session() as db:
        if not current(request, db): return RedirectResponse('/login', status_code=303)
        return templates.TemplateResponse(request, 'account.html', context(request, db, token=None))
@app.post('/account/token', response_class=HTMLResponse)
def make_token(request: Request):
    with Session() as db:
        u = current(request, db)
        if not u: raise HTTPException(401)
        token = secrets.token_urlsafe(32); u.token_hash = token_hash(token); db.commit()
        return templates.TemplateResponse(request, 'account.html', context(request, db, token=token))
@app.get('/admin', response_class=HTMLResponse)
def admin(request: Request):
    with Session() as db:
        u = current(request, db)
        if not u or not u.is_admin: raise HTTPException(404)
        articles = list(db.scalars(select(Article).order_by(Article.id.desc())))
        return templates.TemplateResponse(request, 'admin.html', context(request, db, articles=articles))
class ArticleInput(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    author: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=120)
    body: str = Field(min_length=1)
    image: str = ''
    premium: bool = False

def create(db, data):
    slug = re.sub(r'[^a-z0-9]+', '-', data.title.lower()).strip('-')[:160] or 'story'
    slug += '-' + secrets.token_hex(3)
    a = Article(slug=slug, **data.model_dump()); db.add(a); db.commit(); db.refresh(a); return a
@app.post('/admin')
def admin_post(request: Request, title: str = Form(...), author: str = Form(...), category: str = Form(...), body: str = Form(...), image: str = Form(''), premium: bool = Form(False)):
    with Session() as db:
        u = current(request, db)
        if not u or not u.is_admin: raise HTTPException(404)
        create(db, ArticleInput(title=title, author=author, category=category, body=body, image=image, premium=premium))
    return RedirectResponse('/admin', status_code=303)
@app.post('/admin/{article_id}/premium')
def toggle(request: Request, article_id: int):
    with Session() as db:
        u = current(request, db)
        if not u or not u.is_admin: raise HTTPException(404)
        a = db.get(Article, article_id)
        if not a: raise HTTPException(404)
        a.premium = not a.premium; db.commit()
    return RedirectResponse('/admin', status_code=303)
@app.get('/api/articles')
def api_articles(request: Request, category: str | None = None, limit: int = 20, offset: int = 0):
    with Session() as db:
        q = select(Article).order_by(Article.id.desc())
        if category: q = q.where(Article.category == category)
        return [serial(a, current(request, db), False) for a in db.scalars(q.offset(max(0, offset)).limit(min(max(limit, 1), 100)))]
@app.get('/api/articles/{slug}')
def api_article(request: Request, slug: str):
    with Session() as db:
        a = db.scalar(select(Article).where(Article.slug == slug)); u = current(request, db)
        if not a: raise HTTPException(404)
        if a.premium and not u: raise HTTPException(401, 'Free account required')
        return serial(a, u)
@app.post('/api/articles', status_code=201)
def api_create(request: Request, data: ArticleInput):
    with Session() as db:
        u = current(request, db)
        if not u or not u.is_admin: raise HTTPException(403)
        return serial(create(db, data), u)
@app.post('/mcp')
async def mcp(request: Request):
    with Session() as db:
        u = current(request, db)
        if not u: return JSONResponse({'error':'Bearer token required'}, status_code=401, headers={'WWW-Authenticate':'Bearer'})
        msg = await request.json(); method = msg.get('method'); id = msg.get('id')
        if method and method.startswith('notifications/'): return JSONResponse({}, status_code=202)
        tools = [{'name':'list_articles','description':'List the latest Cedarbrook stories','inputSchema':{'type':'object','properties':{'category':{'type':'string'},'limit':{'type':'integer'}}}}, {'name':'read_article','description':'Read a story by slug','inputSchema':{'type':'object','properties':{'slug':{'type':'string'}},'required':['slug']}}]
        if u.is_admin: tools.append({'name':'publish_article','description':'Publish a news story','inputSchema':ArticleInput.model_json_schema()})
        if method == 'initialize': result = {'protocolVersion':'2025-03-26','capabilities':{'tools':{}},'serverInfo':{'name':'cedar-current','version':'1.0.0'}}
        elif method == 'ping': result = {}
        elif method == 'tools/list': result = {'tools':tools}
        elif method == 'tools/call':
            params = msg.get('params', {}); name = params.get('name'); args = params.get('arguments', {})
            try:
                if name == 'list_articles':
                    q = select(Article).order_by(Article.id.desc())
                    if args.get('category'): q = q.where(Article.category == args['category'])
                    output = [serial(a,u,False) for a in db.scalars(q.limit(min(max(int(args.get('limit',20)),1),100)))]
                elif name == 'read_article':
                    a = db.scalar(select(Article).where(Article.slug == args.get('slug')))
                    if not a: raise ValueError('Article not found')
                    output = serial(a,u)
                elif name == 'publish_article' and u.is_admin: output = serial(create(db, ArticleInput(**args)),u)
                else: raise ValueError('Unknown tool')
                import json
                result = {'content':[{'type':'text','text':json.dumps(output)}]}
            except Exception as e: result = {'content':[{'type':'text','text':str(e)}], 'isError':True}
        else: return {'jsonrpc':'2.0','id':id,'error':{'code':-32601,'message':'Method not found'}}
        return {'jsonrpc':'2.0','id':id,'result':result}
