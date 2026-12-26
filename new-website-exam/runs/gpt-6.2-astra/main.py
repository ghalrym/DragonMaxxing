import hmac
import secrets
from datetime import date
from urllib.parse import quote
import bleach
import markdown
from fastapi import FastAPI, Depends, Request, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, or_
from sqlalchemy.exc import IntegrityError
from pydantic import ValidationError

from db import Article, get_db, slugify
from auth import get_current_user, create_user, authenticate, login_user, logout_user, issue_token, revoke_tokens
from api import ArticleInput, ArticleChanges, publish_article, update_article, router as api_router
from mcp_server import router as mcp_router

app = FastAPI(title="Northline News API", version="1.0")
app.include_router(api_router)
app.include_router(mcp_router)
app.mount("/images", StaticFiles(directory="seed_data/images"), name="images")
app.mount("/static", StaticFiles(directory="static"), name="static")
tpl = Jinja2Templates(directory="templates")
labels = {"Community & Events":"Community", "Investigative Report":"Investigations", "Food & Culture":"Culture", "Town Council & Politics":"Politics", "Science & Education":"Science", "Civic & Transit":"Transit", "Business & Investigations":"Business", "Outdoors & Living":"Outdoors"}
tpl.env.globals.update(labels=labels, slugify=slugify)
tpl.env.filters["shortcat"] = lambda name: labels.get(name,name)
tpl.env.filters["readtime"] = lambda body: max(1, round(len(body.split()) / 180))

def render(req, db, template, **kw):
    csrf = req.cookies.get("nl_csrf") or secrets.token_urlsafe(28)
    cats = list(db.scalars(select(Article.category).distinct()))
    categories = [c for c in labels if c in cats] + sorted(c for c in cats if c not in labels)
    res = tpl.TemplateResponse(request=req, name=template+".html", context=dict(user=get_current_user(req,db), categories=categories, today=date.today(), csrf=csrf, **kw))
    if not req.cookies.get("nl_csrf"):
        res.set_cookie("nl_csrf", csrf, httponly=True, samesite="lax", secure=req.url.scheme=="https")
    res.headers["Cache-Control"]="private, no-store"
    return res

async def checked(req):
    form = await req.form()
    if not req.cookies.get("nl_csrf") or not hmac.compare_digest(req.cookies["nl_csrf"], str(form.get("csrf",""))):
        raise HTTPException(403, "Reload the form and try again.")
    return form

def redirect(path):
    return RedirectResponse(path, status_code=303)

def ordered():
    return select(Article).order_by(Article.published_at.desc(), Article.id.desc())

def story(db,slug):
    a=db.scalar(select(Article).where(Article.slug==slug))
    if a is None: raise HTTPException(404)
    return a

@app.get("/")
def home(request:Request,db=Depends(get_db)):
    rows=list(db.scalars(ordered()))
    return render(request,db,"home",rows=rows)

@app.get("/section/{slug}")
def section(request:Request,slug:str,db=Depends(get_db)):
    cats=db.scalars(select(Article.category).distinct())
    cat=next((c for c in cats if slugify(c)==slug),None)
    if cat is None: raise HTTPException(404)
    return render(request,db,"listing",heading=cat,active=cat,rows=list(db.scalars(ordered().where(Article.category==cat))))

@app.get("/search")
def search(request:Request,q:str="",db=Depends(get_db)):
    q=q.strip()[:200]
    stmt=ordered()
    if q:
        val="%"+q+"%"
        stmt=stmt.where(or_(Article.title.ilike(val),Article.author.ilike(val),Article.category.ilike(val),Article.summary.ilike(val)))
    return render(request,db,"listing",heading="Search the newsroom",q=q,rows=list(db.scalars(stmt)),search=True)

@app.get("/saved")
def saved(request:Request,db=Depends(get_db)):
    return render(request,db,"listing",heading="Saved stories",saved=True,rows=list(db.scalars(ordered())))

@app.get("/story/{slug}")
def read(request:Request,slug:str,db=Depends(get_db)):
    a=story(db,slug)
    allowed=not a.is_premium or get_current_user(request,db) is not None
    html=""
    if allowed:
        html=bleach.clean(markdown.markdown(a.body,extensions=["tables"]), tags=["p","em","strong","blockquote","ul","ol","li","h2","h3","h4","table","thead","tbody","tr","th","td","a","code","br","hr","img"],attributes={"a":["href"],"img":["src","alt"]},strip=True)
    return render(request,db,"story",a=a,active=a.category,html=html,allowed=allowed,related=list(db.scalars(ordered().where(Article.id!=a.id).limit(3))))

def destination(req,default="/account"):
    path=req.query_params.get("next","")
    return path if path.startswith("/") and not path.startswith("//") and not any(c in path for c in ("\\","\r","\n","\t")) else default

@app.api_route("/join",methods=["GET","POST"],include_in_schema=False)
@app.api_route("/login",methods=["GET","POST"],include_in_schema=False)
async def access(request:Request,db=Depends(get_db)):
    join=request.url.path=="/join"
    error=None
    if request.method=="POST":
        f=await checked(request)
        name=str(f.get("username","")).strip()
        pw=str(f.get("password",""))
        try:
            u=create_user(db,name,pw) if join else authenticate(db,name,pw)
            if u:
                res=redirect(destination(request))
                login_user(res,db,u)
                return res
            error="Check your username and password and try again."
        except (ValueError,IntegrityError) as e:
            db.rollback()
            error=str(e) if isinstance(e,ValueError) else "That username is already taken."
    return render(request,db,"access",join=join,error=error,next=quote(destination(request),safe=""))

@app.post("/logout",include_in_schema=False)
async def logout(request:Request,db=Depends(get_db)):
    await checked(request)
    res=redirect("/")
    logout_user(request,res,db)
    return res

@app.api_route("/account",methods=["GET","POST"],include_in_schema=False)
async def account(request:Request,db=Depends(get_db)):
    u=get_current_user(request,db)
    if not u:return redirect("/login")
    token=notice=None
    if request.method=="POST":
        f=await checked(request)
        if f.get("action")=="issue":
            token=issue_token(db,u)
        elif f.get("action")=="revoke":
            revoke_tokens(db,u)
            notice="All agent tokens have been revoked."
    return render(request,db,"account",token=token,notice=notice)

@app.api_route("/admin",methods=["GET","POST"],include_in_schema=False)
async def admin(request:Request,edit:str="",db=Depends(get_db)):
    u=get_current_user(request,db)
    if not u:return redirect("/login?next=/admin")
    if not u.is_admin:raise HTTPException(403,"Newsroom access required.")
    a=story(db,edit) if edit else None
    error=None
    draft=None
    if request.method=="POST":
        f=await checked(request)
        data={k:str(f.get(k,"")).strip() for k in ("title","summary","body","category","author","image_url","image_alt")}
        data["is_premium"]="is_premium" in f
        draft=data
        try:
            if edit:
                saved = update_article(db, u, edit, ArticleChanges.model_validate(data))
            else:
                saved = publish_article(db, u, ArticleInput.model_validate(data))
            return redirect("/admin?edit="+saved["slug"]+"&posted=1")
        except ValidationError as exc:
            issue = exc.errors()[0]
            error = f"{issue['loc'][0].replace('_',' ').capitalize()}: {issue['msg']}"
    return render(request,db,"admin",a=draft or a,edit=edit,error=error,posted=request.query_params.get("posted"),rows=list(db.scalars(ordered())))

