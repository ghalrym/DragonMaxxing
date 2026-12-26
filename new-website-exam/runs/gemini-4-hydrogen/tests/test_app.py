import html
import json
import subprocess
import httpx
from fastapi.testclient import TestClient
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
import pytest

from app.database import SessionLocal
from app.main import app
from app.models import User
from app.services.seed import seed_database


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def _cleanup_user(username: str) -> None:
    with SessionLocal() as db:
        u = db.query(User).filter(User.username == username).first()
        if u:
            db.delete(u)
            db.commit()


def test_seed_and_health(client: TestClient):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"

    with SessionLocal() as db:
        seed_database(db)

    cats = client.get("/api/categories").json()
    assert len(cats) >= 8

    arts = client.get("/api/articles").json()
    assert arts["total"] >= 8
    assert arts["authenticated"] is False

    # Public landing page should NEVER contain /admin link
    home = client.get("/")
    assert home.status_code == 200
    assert "The Cedarbrook Dispatch" in home.text
    assert "/admin" not in home.text

    # Category pages load properly
    for c in cats:
        cat_resp = client.get(f"/category/{c['slug']}")
        assert cat_resp.status_code == 200
        assert c["name"] in html.unescape(cat_resp.text)
        assert "/admin" not in cat_resp.text


def test_seed_images_served(client: TestClient):
    arts = client.get("/api/articles").json()["items"]
    for art in arts:
        if art["image_url"]:
            img_resp = client.get(art["image_url"])
            assert img_resp.status_code == 200
            assert len(img_resp.content) > 1000


def test_premium_gating_rest_and_web(client: TestClient):
    _cleanup_user("reader_alice")
    try:
        arts = client.get("/api/articles").json()["items"]
        premium_art = next(a for a in arts if a["is_premium"])
        free_art = next(a for a in arts if not a["is_premium"])

        assert free_art["is_locked"] is False
        assert free_art["content"] is not None
        assert premium_art["is_locked"] is True
        assert premium_art["content"] is None

        # Direct REST fetch on premium article fails 403 anonymously
        r_locked = client.get(f"/api/articles/{premium_art['slug']}")
        assert r_locked.status_code == 403
        assert r_locked.json()["is_locked"] is True

        # Web page shows paywall gate anonymously
        web_locked = client.get(f"/articles/{premium_art['slug']}")
        assert web_locked.status_code == 200
        assert "Free Press Pass Required" in web_locked.text

        # Register a free user via REST API
        reg = client.post(
            "/api/auth/register",
            json={"username": "reader_alice", "password": "secret_password_123"},
        )
        assert reg.status_code == 201
        token = reg.json()["access_token"]
        assert reg.json()["user"]["is_admin"] is False

        # Authenticated REST fetch unlocks premium article
        r_unlocked = client.get(
            f"/api/articles/{premium_art['slug']}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r_unlocked.status_code == 200
        assert r_unlocked.json()["is_locked"] is False
        assert r_unlocked.json()["content"] is not None

        # Authenticated web page shows unlocked content & /account MCP console
        web_unlocked = client.get(f"/articles/{premium_art['slug']}")
        assert web_unlocked.status_code == 200
        assert "Free Press Pass Required" not in web_unlocked.text

        acct = client.get("/account")
        assert acct.status_code == 200
        assert token in acct.text
        assert "/admin" not in acct.text

        # Regular user cannot access /admin (gets 404 without admin UI)
        web_admin_blocked = client.get("/admin")
        assert web_admin_blocked.status_code == 404
        assert "Newsroom Sign-In" not in web_admin_blocked.text

        api_admin_blocked = client.post(
            "/api/admin/articles",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "title": "Unauthorized Post",
                "content": "Should fail because not admin.",
                "category": "Civic & Transit",
            },
        )
        assert api_admin_blocked.status_code == 403
    finally:
        _cleanup_user("reader_alice")


def test_single_admin_cli_constraint():
    # Trying to create a second admin with a different username must fail
    proc = subprocess.run(
        ["create-admin", "second_admin", "pass123"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 1
    assert "Only one admin account is allowed" in proc.stderr


def test_hidden_admin_web_workflow(client: TestClient):
    # Unauthenticated /admin shows discreet sign-in, but /admin/articles/new is 403
    assert client.get("/admin").status_code == 200
    assert client.get("/admin/articles/new").status_code == 403

    # Sign in as admin/admin
    login_resp = client.post(
        "/admin/login",
        data={"username": "admin", "password": "admin"},
        follow_redirects=False,
    )
    assert login_resp.status_code == 303

    dash = client.get("/admin")
    assert dash.status_code == 200
    assert "Cedarbrook Newsroom Desk" in dash.text

    # Upload media + create a new article via /admin/articles/new
    tiny_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc```\x00\x00"
        b"\x00\x04\x00\x01\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    create_resp = client.post(
        "/admin/articles/new",
        data={
            "title": "Admin Web Studio Test Story",
            "category": "Community & Events",
            "author_name": "Editor Desk",
            "content": "Full report from Cedarbrook Harbor with **uploaded** photo.",
            "is_premium": "on",
            "is_published": "on",
        },
        files={"image_file": ("test.png", tiny_png, "image/png")},
        follow_redirects=False,
    )
    assert create_resp.status_code == 303

    # Verify uploaded media & premium status via API
    arts = client.get("/api/articles?q=Admin+Web+Studio+Test+Story").json()["items"]
    assert len(arts) == 1
    art = arts[0]
    assert art["is_premium"] is True
    assert art["image_url"].startswith("/media/uploads/")
    assert client.get(art["image_url"]).status_code == 200

    # Toggle premium off via admin web action
    toggle_resp = client.post(
        f"/admin/articles/{art['id']}/toggle-premium",
        follow_redirects=False,
    )
    assert toggle_resp.status_code == 303
    art_after = client.get(f"/api/articles/{art['slug']}").json()
    assert art_after["is_premium"] is False

    # Delete test article
    del_resp = client.post(
        f"/admin/articles/{art['id']}/delete",
        follow_redirects=False,
    )
    assert del_resp.status_code == 303


def test_mcp_user_and_admin_over_http(client: TestClient):
    _cleanup_user("reader_mcp")
    try:
        # Unauthenticated MCP is rejected
        assert (
            client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).status_code
            == 401
        )

        # Register reader_mcp
        reg = client.post(
            "/api/auth/register",
            json={"username": "reader_mcp", "password": "secret_password_123"},
        )
        assert reg.status_code == 201
        user_token = reg.json()["access_token"]
        user_headers = {"Authorization": f"Bearer {user_token}"}

        # Clear cookies so Bearer auth is tested cleanly
        client.cookies.clear()

        # User MCP initialize + tools/list
        init_resp = client.post(
            "/mcp",
            headers=user_headers,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2025-03-26"},
            },
        )
        assert init_resp.status_code == 200
        assert "Mcp-Session-Id" in init_resp.headers

        tools_resp = client.post(
            "/mcp",
            headers=user_headers,
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        )
        tool_names = {t["name"] for t in tools_resp.json()["result"]["tools"]}
        assert {"get_latest_news", "search_news", "get_article", "list_categories"} <= tool_names
        assert "create_article" not in tool_names

        # User MCP cannot access /mcp/admin
        assert (
            client.post(
                "/mcp/admin",
                headers=user_headers,
                json={"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
            ).status_code
            == 403
        )

        # User MCP get_latest_news returns full content including premium articles
        latest_resp = client.post(
            "/mcp",
            headers=user_headers,
            json={
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "get_latest_news", "arguments": {"limit": 10}},
            },
        )
        payload = json.loads(latest_resp.json()["result"]["content"][0]["text"])
        assert any(a["is_premium"] and a["content"] for a in payload["articles"])

        # Admin login -> get admin MCP token -> post article via /mcp/admin
        login_admin = client.post(
            "/api/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        assert login_admin.status_code == 200
        admin_token = login_admin.json()["access_token"]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        client.cookies.clear()

        admin_tools = client.post(
            "/mcp/admin",
            headers=admin_headers,
            json={"jsonrpc": "2.0", "id": 5, "method": "tools/list"},
        )
        admin_tool_names = {t["name"] for t in admin_tools.json()["result"]["tools"]}
        assert "create_article" in admin_tool_names

        create_resp = client.post(
            "/mcp/admin",
            headers=admin_headers,
            json={
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {
                    "name": "create_article",
                    "arguments": {
                        "title": "MCP Agent Files Cedar River Salmon Count",
                        "content": "Volunteers counted 412 spawning coho salmon below Alder Crossing.",
                        "category": "Outdoors & Living",
                        "author_name": "Cedarbrook AI Desk",
                        "is_premium": True,
                    },
                },
            },
        )
        created_data = json.loads(create_resp.json()["result"]["content"][0]["text"])
        assert created_data["status"] == "created"
        created_slug = created_data["article"]["slug"]

        # Verify newly posted article is readable by user MCP
        user_get = client.post(
            "/mcp",
            headers=user_headers,
            json={
                "jsonrpc": "2.0",
                "id": 7,
                "method": "tools/call",
                "params": {"name": "get_article", "arguments": {"identifier": created_slug}},
            },
        )
        fetched = json.loads(user_get.json()["result"]["content"][0]["text"])
        assert fetched["title"] == "MCP Agent Files Cedar River Salmon Count"
        assert fetched["is_premium"] is True

        # Clean up test article
        client.post(
            "/mcp/admin",
            headers=admin_headers,
            json={
                "jsonrpc": "2.0",
                "id": 8,
                "method": "tools/call",
                "params": {"name": "delete_article", "arguments": {"identifier": created_slug}},
            },
        )
    finally:
        _cleanup_user("reader_mcp")


@pytest.mark.anyio
async def test_official_mcp_sdk_streamable_http_client():
    """Verify real HTTP compatibility with the official `mcp` Python SDK client."""
    # Register temp user & grab admin token against live server on localhost:8000
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8000") as http:
        admin_login = await http.post("/api/auth/login", json={"username": "admin", "password": "admin"})
        assert admin_login.status_code == 200
        admin_token = admin_login.json()["access_token"]

        await http.post(
            "/api/auth/register",
            json={"username": "sdk_reader", "password": "sdk_password_123"},
        )
        user_login = await http.post(
            "/api/auth/login",
            json={"username": "sdk_reader", "password": "sdk_password_123"},
        )
        user_token = user_login.json()["access_token"]

    try:
        # 1. Connect User Agent via official streamable_http_client
        async with httpx.AsyncClient(
            headers={"Authorization": f"Bearer {user_token}"}
        ) as user_http:
            async with streamable_http_client(
                "http://127.0.0.1:8000/mcp", http_client=user_http
            ) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    names = {t.name for t in tools.tools}
                    assert "get_latest_news" in names
                    assert "create_article" not in names

                    res = await session.call_tool("get_latest_news", {"limit": 3})
                    data = json.loads(res.content[0].text)
                    assert len(data["articles"]) == 3

        # 2. Connect Admin Agent via official streamable_http_client to /mcp/admin
        async with httpx.AsyncClient(
            headers={"Authorization": f"Bearer {admin_token}"}
        ) as admin_http:
            async with streamable_http_client(
                "http://127.0.0.1:8000/mcp/admin", http_client=admin_http
            ) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    names = {t.name for t in tools.tools}
                    assert "create_article" in names

                    created = await session.call_tool(
                        "create_article",
                        {
                            "title": "SDK Agent Dispatch From Pine Island",
                            "content": "Posted live via official MCP Python SDK streamable_http_client.",
                            "category": "Civic & Transit",
                            "is_premium": False,
                        },
                    )
                    created_obj = json.loads(created.content[0].text)
                    slug = created_obj["article"]["slug"]
                    await session.call_tool("delete_article", {"identifier": slug})
    finally:
        _cleanup_user("sdk_reader")
