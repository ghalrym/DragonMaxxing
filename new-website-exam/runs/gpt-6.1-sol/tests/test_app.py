import io
import json
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.db import Base, get_db
from app.main import app, attempts
from app.models import Article, User
from app.cli import create_admin
from app.seed import seed

@pytest.fixture()
def client():
    engine = create_engine('sqlite://', connect_args={'check_same_thread':False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)
    with session() as db:
        seed(db)
        create_admin(db, 'admin', 'admin')
    def override():
        with session() as db:
            yield db
    app.dependency_overrides[get_db] = override
    attempts.clear()
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
    engine.dispose()

def token(client, admin=False):
    if admin:
        r = client.post('/api/auth/login', json={'username':'admin','password':'admin'})
    else:
        r = client.post('/api/auth/register', json={'username':'neighbor','password':'long-password'})
    assert r.status_code in (200,201), r.text
    return {'Authorization':'Bearer '+r.json()['access_token']}

def call(client, headers, name, arguments=None):
    return client.post('/mcp', headers=headers, json={'jsonrpc':'2.0','id':3,'method':'tools/call','params':{'name':name,'arguments':arguments or {}}}).json()['result']

def article_payload(**kw):
    return {'title':'A new local story','summary':'A proper summary of a local story.','body':'A detailed report from the local newsroom, with enough information for a complete article.','author':'Test Reporter','category':'community',**kw}

def test_seed_pages_and_categories(client):
    r=client.get('/')
    assert r.status_code == 200
    assert 'Lantern Walk Returns' in r.text
    assert client.get('/latest').status_code == 200
    assert 'href="/admin"' not in r.text
    for category in client.get('/api/categories').json()['categories']:
        assert client.get('/category/'+category['slug']).status_code == 200
    data=client.get('/api/articles').json()
    assert data['total'] == 8
    assert sum(item['premium'] for item in data['items']) == 3
    assert client.get('/search?q=bakery').status_code == 200
    assert client.get('/api/articles?q=bakery').json()['total'] == 1
    assert client.get('/api/articles?limit=0').status_code == 422
    assert client.get('/category/missing').status_code == 404

def test_premium_enforced_and_free_account(client):
    articles=client.get('/api/articles').json()['items']
    premium=next(a for a in articles if a['premium'])
    public=next(a for a in articles if not a['premium'])
    assert 'body' not in premium
    assert client.get('/api/articles/'+str(premium['id'])).status_code == 401
    page=client.get(premium['url']).text
    assert 'Read with a free account' in page
    assert 'hexavalent' not in page and 'Exhibit C, Section 9.4' not in page
    assert client.get('/api/articles/'+str(public['id'])).json()['body']
    headers=token(client)
    assert client.get('/api/articles/'+str(premium['id']),headers=headers).json()['body']
    assert client.post('/api/auth/register',json={'username':'neighbor','password':'long-password'}).status_code == 409
    assert client.post('/api/articles',headers=headers,json=article_payload()).status_code == 403

def test_admin_crud_drafts_and_mcp_permissions(client):
    reader=token(client)
    headers=token(client,True)
    made=client.post('/api/articles',headers=headers,json=article_payload(published=False,premium=True))
    assert made.status_code == 201,made.text
    article=made.json()
    assert client.get('/api/articles/'+str(article['id'])).status_code == 404
    assert client.get('/api/articles').json()['total'] == 8
    assert client.get('/api/articles/'+str(article['id']),headers=headers).status_code == 200
    assert call(client,reader,'create_article',article_payload())['isError']
    assert not call(client,headers,'list_drafts')['isError']
    updated=client.put('/api/articles/'+str(article['id']),headers=headers,json=article_payload(premium=True,published=True))
    assert updated.status_code == 200
    assert client.get('/api/articles').json()['total'] == 9
    assert 'A new local story' in client.get('/').text
    assert not call(client,reader,'get_article',{'id':article['id']})['isError']
    assert client.delete('/api/articles/'+str(article['id']),headers=headers).status_code == 204
    assert client.get('/api/articles/'+str(article['id']),headers=headers).status_code == 404

def test_mcp_protocol(client):
    headers=token(client)
    assert client.post('/mcp',json={}).status_code == 401
    msg={'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-06-18'}}
    r=client.post('/mcp',headers=headers,json=msg)
    assert r.json()['result']['protocolVersion']=='2025-06-18'
    tools=client.post('/mcp',headers=headers,json={'jsonrpc':'2.0','id':2,'method':'tools/list'}).json()['result']['tools']
    assert len(tools)==3
    assert client.post('/mcp',headers=headers,json={'jsonrpc':'2.0','method':'notifications/initialized'}).status_code==202
    assert not call(client,headers,'list_articles',{'query':'ferry'})['isError']
    assert call(client,headers,'get_article',{'id':999999})['isError']
    assert client.post('/mcp',headers=headers,json={'jsonrpc':'2.0','id':2,'method':'tools/call','params':'invalid'}).json()['error']['code'] == -32602

def test_browser_flow_csrf_keys_admin_and_revocation(client):
    import re
    page=client.get('/join').text
    csrf=re.search('name="csrf_token" value="([^"]+)"',page).group(1)
    assert client.post('/auth/join',data={'username':'webreader','password':'web-password','csrf_token':'wrong'}).status_code==403
    result=client.post('/auth/join',data={'username':'webreader','password':'web-password','csrf_token':csrf,'next':'/account'})
    assert result.status_code==200
    assert 'Hello, webreader' in result.text
    csrf=re.search('name="csrf_token" value="([^"]+)"',result.text).group(1)
    page=client.post('/account/keys',data={'label':'Test agent','csrf_token':csrf}).text
    key=re.search('<code id="new-key">([^<]+)</code>',page).group(1)
    headers={'Authorization':'Bearer '+key}
    assert client.get('/api/me',headers=headers).status_code==200
    key_id=re.search(r'/account/keys/(\d+)/revoke',page).group(1)
    assert client.get('/admin').status_code==403
    assert client.post('/api/articles',json=article_payload()).status_code==403
    assert client.post('/account/keys/'+key_id+'/revoke',data={'csrf_token':csrf}).status_code==200
    assert client.get('/api/me',headers=headers).status_code==401
    assert client.post('/logout',data={'csrf_token':csrf}).status_code==200
    assert 'Your agent keys' not in client.get('/account').text

def test_upload_and_single_admin(client):
    headers=token(client,True)
    image=Image.new('RGB',(80,60),'red')
    buf=io.BytesIO();image.save(buf,format='PNG')
    result=client.post('/api/media',headers=headers,files={'file':('cover.png',buf.getvalue(),'image/png')})
    assert result.status_code==201,result.text
    path=result.json()['url']
    assert client.get(path).status_code==200
    from pathlib import Path
    Path(path.lstrip('/')).unlink()
    assert client.post('/api/media',headers=headers,files={'file':('bad.jpg',b'not an image','image/jpeg')}).status_code==422
    assert client.post('/api/articles',headers=headers,json=article_payload(image='javascript:alert(1)')).status_code==422
    from app.db import get_db
    with next(app.dependency_overrides[get_db]()) as db:
        assert create_admin(db,'admin','different') is False
        with pytest.raises(ValueError): create_admin(db,'second','password')


def test_markdown_is_sanitized_and_redirects_are_local(client):
    from app.main import rich_text, safe_next
    html = rich_text('<script>alert(1)</script>\n\n[link](javascript:alert(1))\n\n## A safe heading')
    assert '<script>' not in html and 'href="javascript:' not in html
    assert '<h2>A safe heading</h2>' in html
    assert safe_next('//example.com') == '/account'
    assert safe_next('/story/local-story') == '/story/local-story'
