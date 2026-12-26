"""Run inside the Compose web container against the running PostgreSQL app."""
import json
import re
import secrets
import httpx
from sqlalchemy import delete, select
from app.db import SessionLocal
from app.models import Credential, User

base = 'http://localhost:8000'
username = 'smoke-' + secrets.token_hex(6)
article_id = None
admin_header = None
try:
    with httpx.Client(base_url=base, follow_redirects=True) as c:
        assert c.get('/health').json() == {'status':'ok'}
        items = c.get('/api/articles').json()['items']
        assert len(items) == 8
        premium = next(a for a in items if a['premium'])
        assert c.get('/api/articles/'+str(premium['id'])).status_code == 401
        register = c.post('/api/auth/register',json={'username':username,'password':'smoke-password-123'})
        assert register.status_code == 201, register.text
        reader = {'Authorization':'Bearer '+register.json()['access_token']}
        assert c.get('/api/articles/'+str(premium['id']),headers=reader).json()['body']
        admin = c.post('/api/auth/login',json={'username':'admin','password':'admin'})
        assert admin.status_code == 200, admin.text
        admin_header = {'Authorization':'Bearer '+admin.json()['access_token']}
        def mcp(name,args):
            response=c.post('/mcp',headers=admin_header,json={'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':name,'arguments':args}})
            result=response.json()['result']
            assert not result['isError'],result
            return json.loads(result['content'][0]['text'])
        payload={'title':'Live smoke test story','summary':'A temporary story for testing the running site.','body':'This temporary article checks live publishing and access control in PostgreSQL.','category':'community','author':'Smoke test','premium':True,'published':False}
        made=mcp('create_article',payload)
        article_id=made['id']
        assert c.get('/api/articles/'+str(article_id),headers=reader).status_code == 404
        assert c.get(made['url']).status_code == 404
        payload['published']=True
        updated=mcp('update_article',{'id':article_id,'article':payload})
        assert c.get('/api/articles/'+str(article_id)).status_code == 401
        assert c.get('/api/articles/'+str(article_id),headers=reader).status_code == 200
        page=c.get(updated['url'])
        assert 'Read with a free account' in page.text
        assert payload['body'] not in page.text
        login=c.get('/admin')
        csrf=re.search('name="csrf_token" value="([^"]+)"',login.text).group(1)
        result=c.post('/auth/login',data={'username':'admin','password':'admin','csrf_token':csrf,'next':'/admin'})
        assert 'The newsroom' in result.text
        edit=c.get('/admin/edit/'+str(article_id))
        assert edit.status_code==200
        csrf=re.search('name="csrf_token" value="([^"]+)"',edit.text).group(1)
        result=c.post('/admin/save',data={**payload,'article_id':str(article_id),'csrf_token':csrf,'premium':'true','published':'true','image_alt':'','image':''})
        assert 'Story saved.' in result.text,result.text
        account=c.get('/account')
        assert account.status_code==200 and 'Your agent keys' in account.text
        assert 'temporary article checks' in c.get(updated['url']).text
        print('LIVE PASS: PostgreSQL seed, free signup, premium gating, admin login/editor, MCP create/update, account page.')
finally:
    with httpx.Client(base_url=base) as c:
        if article_id and admin_header:
            c.delete('/api/articles/'+str(article_id),headers=admin_header)
    with SessionLocal() as db:
        user=db.scalar(select(User).where(User.username==username))
        if user:
            db.execute(delete(Credential).where(Credential.user_id==user.id))
            db.delete(user)
        if admin_header:
            import hashlib
            digest=hashlib.sha256(admin_header['Authorization'][7:].encode()).hexdigest()
            db.execute(delete(Credential).where(Credential.digest==digest))
        db.commit()
