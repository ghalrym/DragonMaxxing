"""Comprehensive End-to-End Verification Suite for The Cedarbrook Lantern."""
import asyncio
import io
import json
import sys
import httpx
from mcp import ClientSession
from mcp.client.sse import sse_client
from mcp.client.streamable_http import streamablehttp_client

BASE_URL = "http://localhost:8000"


def assert_true(cond: bool, msg: str) -> None:
    if not cond:
        print(f"[FAIL] {msg}", file=sys.stderr)
        raise AssertionError(msg)
    print(f"[PASS] {msg}")


async def test_mcp_clients(user_token: str, admin_token: str) -> None:
    # 1. Reader MCP via Streamable HTTP
    user_headers = {"Authorization": f"Bearer {user_token}"}
    async with streamablehttp_client(f"{BASE_URL}/mcp", headers=user_headers) as (read_s, write_s, _):
        async with ClientSession(read_s, write_s) as session:
            init_res = await session.initialize()
            assert_true(
                init_res.serverInfo.name == "cedarbrook-lantern-mcp",
                "Reader MCP Streamable HTTP initialize succeeded",
            )
            tools_res = await session.list_tools()
            tool_names = {t.name for t in tools_res.tools}
            assert_true(
                {"get_latest_news", "get_article", "search_news", "list_categories", "get_daily_briefing"}.issubset(
                    tool_names
                ),
                f"Reader MCP exposes news tools: {sorted(tool_names)}",
            )
            assert_true(
                "create_article" not in tool_names,
                "Reader MCP does NOT expose admin publishing tools",
            )

            search_res = await session.call_tool("search_news", {"query": "chromium"})
            search_data = json.loads(search_res.content[0].text)
            assert_true(
                search_data["count"] >= 1 and "Dr. Priya Subramanian" in search_data["articles"][0]["content"],
                "Reader MCP agent can search and read full Subscriber Exclusive investigation content",
            )

            brief_res = await session.call_tool("get_daily_briefing", {"max_stories": 3})
            brief_data = json.loads(brief_res.content[0].text)
            assert_true(
                len(brief_data["subscriber_exclusives"]) >= 1,
                "Reader MCP get_daily_briefing returns unlocked Subscriber Exclusives",
            )

            # Verify reader cannot invoke create_article even by guessing tool name
            forbid_res = await session.call_tool(
                "create_article", {"title": "Unauthorized Post", "content": "Should fail"}
            )
            assert_true(
                bool(forbid_res.isError),
                "Reader MCP token strictly rejected from calling create_article",
            )

    # 2. Reader MCP via Legacy HTTP+SSE (/mcp/sse)
    async with sse_client(f"{BASE_URL}/mcp/sse", headers=user_headers) as (read_sse, write_sse):
        async with ClientSession(read_sse, write_sse) as session:
            await session.initialize()
            cats_res = await session.call_tool("list_categories", {})
            cats_data = json.loads(cats_res.content[0].text)
            assert_true(
                len(cats_data["categories"]) >= 8,
                "Reader MCP Legacy HTTP+SSE (/mcp/sse) transport works end-to-end",
            )

    # 3. Admin MCP via Streamable HTTP (/mcp/admin) — Autonomous Publishing & Toggling
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    async with streamablehttp_client(f"{BASE_URL}/mcp/admin", headers=admin_headers) as (read_a, write_a, _):
        async with ClientSession(read_a, write_a) as session:
            await session.initialize()
            admin_tools = {t.name for t in (await session.list_tools()).tools}
            assert_true(
                {"create_article", "update_article", "toggle_premium", "delete_article", "list_admin_articles"}.issubset(
                    admin_tools
                ),
                "Admin MCP exposes full publishing & premium-toggle tools",
            )

            # Publish a premium article via Admin MCP agent
            pub_res = await session.call_tool(
                "create_article",
                {
                    "title": "MCP Agent Dispatch: Pine Island Fog Sensor Upgrade Complete",
                    "category": "Civic & Transit",
                    "author": "Pressroom Autonomous Agent",
                    "is_premium": True,
                    "content": (
                        "Technicians aboard the **M/V Cedar Belle** installed dual laser visibility "
                        "beacons on North Buoy #2 ahead of December fog season.\n\n"
                        "- **Range:** 1,200 yards\n- **Telemetry:** 91.3 FM automated relay"
                    ),
                },
            )
            assert_true(not pub_res.isError, "Admin MCP create_article succeeded")
            created_article = json.loads(pub_res.content[0].text)["article"]
            created_slug = created_article["slug"]
            assert_true(
                created_article["is_premium"] is True and created_article["created_via"] == "admin_mcp",
                f"Admin MCP created premium article '{created_slug}'",
            )

            # Verify anonymous REST caller sees it locked, while authenticated user MCP/REST sees it unlocked
            with httpx.Client(base_url=BASE_URL) as anon_client:
                anon_r = anon_client.get(f"/api/articles/{created_slug}")
                assert_true(
                    anon_r.status_code == 200 and anon_r.json()["is_locked"] is True and anon_r.json()["content"] is None,
                    "Admin MCP-published premium article is locked for anonymous visitors",
                )
                auth_r = anon_client.get(f"/api/articles/{created_slug}", headers=user_headers)
                assert_true(
                    auth_r.status_code == 200
                    and auth_r.json()["is_locked"] is False
                    and "North Buoy #2" in auth_r.json()["content"],
                    "Admin MCP-published premium article is unlocked for registered user",
                )

            # Toggle premium OFF via Admin MCP tool
            tog_res = await session.call_tool("toggle_premium", {"slug_or_id": created_slug})
            tog_data = json.loads(tog_res.content[0].text)
            assert_true(tog_data["is_premium"] is False, "Admin MCP toggle_premium flipped article to free")

            with httpx.Client(base_url=BASE_URL) as anon_client:
                anon_r2 = anon_client.get(f"/api/articles/{created_slug}")
                assert_true(
                    anon_r2.json()["is_locked"] is False and "North Buoy #2" in anon_r2.json()["content"],
                    "Toggled-free article is immediately readable by anonymous visitors",
                )

            # Clean up test MCP article so database keeps clean seeded state
            del_res = await session.call_tool("delete_article", {"slug_or_id": created_slug})
            assert_true(not del_res.isError, "Admin MCP delete_article cleanup succeeded")


def run_all_checks() -> None:
    with httpx.Client(base_url=BASE_URL, timeout=15.0) as client:
        # 1. Health & Seed Stats
        h = client.get("/api/health")
        assert_true(h.status_code == 200 and h.json()["status"] == "ok", "GET /api/health is OK")

        stats = client.get("/api/stats").json()
        assert_true(
            stats["total_articles"] == 8 and stats["premium_articles"] == 3 and stats["free_articles"] == 5,
            f"Seeded exact 8 articles (5 free, 3 premium): {stats}",
        )
        assert_true(stats["categories_count"] == 8, "Seeded all 8 content categories")

        # 2. Public Pages & Strict Hidden /admin Check
        public_paths = [
            "/",
            "/search?q=ferry",
            "/ai-wire",
            "/developers",
            "/login",
            "/register",
            "/openapi.json",
            "/static/js/app.js",
            "/static/css/style.css",
        ]
        cats = client.get("/api/categories").json()
        for c in cats:
            public_paths.append(f"/category/{c['slug']}")

        for path in public_paths:
            resp = client.get(path)
            assert_true(resp.status_code == 200, f"GET {path} -> 200 OK")
            assert_true(
                "/admin" not in resp.text,
                f"Hidden /admin is NOT referenced anywhere in {path}",
            )

        # 3. Verify Seed Images & Markdown GFM Table Rendering
        ferry_art = client.get(
            "/article/winter-schedule-takes-effect-monday-for-the-cedarbrook-pine-island-ferry"
        )
        assert_true(
            ferry_art.status_code == 200 and "<table>" in ferry_art.text and "M/V Cedar Belle" in ferry_art.text,
            "Free seed article renders full Markdown GFM pipe table",
        )
        img_r = client.get("/media/seed/bridge_lanterns.jpg")
        assert_true(
            img_r.status_code == 200 and img_r.headers["content-type"].startswith("image/jpeg"),
            "Seed photograph /media/seed/bridge_lanterns.jpg served properly",
        )

        # 4. Verify Server-Side Premium Gating for Anonymous Visitors
        mill_slug = "inside-the-mill-creek-runoff-readings-town-hall-kept-out-of-the-packet"
        anon_html = client.get(f"/article/{mill_slug}")
        assert_true(anon_html.status_code == 200, "Premium article teaser page returns 200 OK")
        assert_true(
            "Dr. Priya Subramanian" not in anon_html.text and "1938 Sanborn" not in anon_html.text,
            "Premium article full body is strictly withheld server-side from anonymous HTML",
        )
        anon_api = client.get(f"/api/articles/{mill_slug}").json()
        assert_true(
            anon_api["is_premium"] is True and anon_api["is_locked"] is True and anon_api["content"] is None,
            "REST API withholds premium content from unauthenticated callers",
        )

        # 5. Unauthenticated /admin & /mcp protection
        unauth_admin = client.get("/admin", follow_redirects=False)
        assert_true(
            unauth_admin.status_code == 303 and unauth_admin.headers["location"] == "/admin/login",
            "Unauthenticated GET /admin redirects to /admin/login",
        )
        unauth_mcp = client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        )
        assert_true(unauth_mcp.status_code == 401, "Unauthenticated POST /mcp returns 401 Unauthorized")

        # 6. Free User Registration (Web & REST) + Premium Unlock + Admin 403 Prohibition
        with httpx.Client(base_url=BASE_URL, timeout=15.0) as reader_web:
            reg_web = reader_web.post(
                "/register",
                data={
                    "username": "mara_reader",
                    "display_name": "Mara Valley Reader",
                    "email": "mara@cedarbrook.local",
                    "password": "readerpass123",
                    "next_url": f"/article/{mill_slug}",
                },
                follow_redirects=True,
            )
            assert_true(
                reg_web.status_code == 200 and "Dr. Priya Subramanian" in reg_web.text and "<table>" in reg_web.text,
                "Registering a free reader account immediately unlocks full Subscriber Exclusive HTML & tables",
            )
            # Logged-in regular user trying to visit /admin MUST get 403 Forbidden
            reader_try_admin = reader_web.get("/admin", follow_redirects=False)
            assert_true(
                reader_try_admin.status_code == 403,
                "Logged-in regular user is strictly blocked from /admin with 403 Forbidden",
            )
            reader_try_admin_login = reader_web.post(
                "/admin/login",
                data={"username": "mara_reader", "password": "readerpass123"},
            )
            assert_true(
                reader_try_admin_login.status_code == 403,
                "Regular user credentials rejected on /admin/login with 403 Forbidden",
            )

        reg_api = client.post(
            "/api/auth/register",
            json={
                "username": "agent_reader",
                "password": "agentpass123",
                "display_name": "AI Briefing Reader",
            },
        )
        assert_true(reg_api.status_code == 201, "POST /api/auth/register created free user + MCP token")
        user_mcp_token = reg_api.json()["mcp_token"]

        # Reader token rejected on /mcp/admin
        forbid_mcp_admin = client.post(
            "/mcp/admin",
            headers={"Authorization": f"Bearer {user_mcp_token}"},
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        )
        assert_true(
            forbid_mcp_admin.status_code == 403,
            "Regular user MCP token rejected on /mcp/admin with 403 Forbidden",
        )

        # 7. Admin Login (admin / admin), Web Composer + Photo Upload, & Premium Toggle
        with httpx.Client(base_url=BASE_URL, timeout=15.0) as admin_web:
            adm_login = admin_web.post(
                "/admin/login",
                data={"username": "admin", "password": "admin"},
                follow_redirects=True,
            )
            assert_true(
                adm_login.status_code == 200 and "Cedarbrook Pressroom Desk" in adm_login.text,
                "Default admin (admin / admin) logs into hidden /admin Pressroom Desk",
            )

            # Toggle article #1 (Lantern Walk - currently free) to Premium via /admin toggle endpoint, verify, then toggle back
            t1 = admin_web.post("/admin/articles/1/toggle-premium", headers={"Accept": "application/json"})
            assert_true(t1.status_code == 200 and t1.json()["is_premium"] is True, "Admin toggled article #1 to Premium")
            check_locked = client.get("/api/articles/1").json()
            assert_true(check_locked["is_locked"] is True, "Article #1 is now locked for anonymous users")

            t2 = admin_web.post("/admin/articles/1/toggle-premium", headers={"Accept": "application/json"})
            assert_true(t2.status_code == 200 and t2.json()["is_premium"] is False, "Admin toggled article #1 back to Free")

            # Test Admin Web Article Create with Multipart Image Upload, then Delete
            tiny_png = (
                b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
                b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
                b"\x00\x00\x03\x01\x01\x00\xc9\xfe\x92\xef\x00\x00\x00\x00IEND\xaeB`\x82"
            )
            create_r = admin_web.post(
                "/admin/articles/new",
                data={
                    "title": "Pressroom Upload Test Dispatch",
                    "author": "Chief Editor",
                    "category_name": "Community & Events",
                    "content": "Testing photo upload and premium toggle in the Pressroom.",
                    "is_premium": "on",
                    "is_published": "on",
                },
                files={"image_file": ("test_lantern.png", io.BytesIO(tiny_png), "image/png")},
                follow_redirects=False,
            )
            assert_true(create_r.status_code == 303, "Admin created new premium article with uploaded photo")

        # Mint an Admin Bearer token via REST /api/auth/token (using admin / admin) and run official MCP SDK tests
        adm_tok_r = client.post(
            "/api/auth/token",
            json={"username": "admin", "password": "admin", "token_name": "E2E Admin MCP SDK Test"},
        )
        assert_true(adm_tok_r.status_code == 200, "Admin authenticated for MCP Bearer token")
        admin_mcp_token = adm_tok_r.json()["token"]

    # Run async MCP SDK tests (Streamable HTTP + SSE for both User and Admin)
    asyncio.run(test_mcp_clients(user_mcp_token, admin_mcp_token))

    # Clean up the temporary web test article & test users so the running app has a clean seeded state
    with httpx.Client(base_url=BASE_URL, timeout=15.0) as admin_cleanup:
        admin_cleanup.post("/admin/login", data={"username": "admin", "password": "admin"})
        arts = admin_cleanup.get("/api/articles?q=Pressroom+Upload+Test+Dispatch").json()["items"]
        for a in arts:
            admin_cleanup.post(f"/admin/articles/{a['id']}/delete")

    print("\nALL E2E VERIFICATION CHECKS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    run_all_checks()
