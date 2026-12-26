"""End-to-end integration tests for The Cedarbrook Lantern running via docker-compose."""

import html
import json
import subprocess
import sys

import httpx

BASE_URL = "http://localhost:8000"


def assert_eq(actual, expected, msg=""):
    if actual != expected:
        raise AssertionError(f"{msg}: expected {expected!r}, got {actual!r}")


def run_all_tests():
    with httpx.Client(base_url=BASE_URL, follow_redirects=False, timeout=15.0) as client:
        # 1. Health check & Seed Data Verification
        r = client.get("/api/v1/health")
        assert_eq(r.status_code, 200, "Health endpoint")

        r = client.get("/api/v1/categories")
        assert_eq(r.status_code, 200, "REST categories")
        categories = r.json()
        assert len(categories) == 8, f"Expected 8 seeded categories, got {len(categories)}"

        r = client.get("/api/v1/articles")
        assert_eq(r.status_code, 200, "REST articles")
        articles = r.json()
        assert len(articles) == 8, f"Expected 8 seeded articles, got {len(articles)}"

        premium_articles = [a for a in articles if a["is_premium"]]
        free_articles = [a for a in articles if not a["is_premium"]]
        assert len(premium_articles) == 3, f"Expected 3 premium seed articles, got {len(premium_articles)}"
        assert len(free_articles) == 5, f"Expected 5 free seed articles, got {len(free_articles)}"

        # 2. Public Website Landing Page & Hidden Admin Verification
        r = client.get("/")
        assert_eq(r.status_code, 200, "Homepage")
        assert "The Cedarbrook Lantern" in r.text
        assert "/admin" not in r.text, "Public homepage MUST NOT contain any /admin links or mentions!"

        # Check every category page loads & serves images
        for cat in categories:
            cr = client.get(f"/category/{cat['slug']}")
            assert_eq(cr.status_code, 200, f"Category page {cat['slug']}")
            assert html.escape(cat["name"]) in cr.text
            assert "/admin" not in cr.text, f"Category page {cat['slug']} leaked /admin!"

        # Check images are served
        for art in articles:
            if art["image_url"]:
                ir = client.get(art["image_url"])
                assert_eq(ir.status_code, 200, f"Image {art['image_url']}")

        # 3. Anonymous Premium Gating (Web + REST API)
        prem_slug = premium_articles[0]["slug"]
        free_slug = free_articles[0]["slug"]

        r = client.get(f"/articles/{free_slug}")
        assert_eq(r.status_code, 200, "Free article web page")
        assert "Unlock the Rest of This Story" not in r.text

        r = client.get(f"/articles/{prem_slug}")
        assert_eq(r.status_code, 200, "Premium article web page (anonymous)")
        assert "Unlock the Rest of This Story" in r.text, "Premium article should show free account gate"

        r = client.get(f"/api/v1/articles/{prem_slug}")
        assert_eq(r.status_code, 200, "Premium article REST (anonymous)")
        prem_anon_data = r.json()
        assert_eq(prem_anon_data["is_locked"], True, "REST premium should be locked anonymously")
        assert_eq(prem_anon_data["content"], None, "REST premium content must be null anonymously")

        # 4. Hidden /admin access control (unauthenticated -> 302 to /admin/login)
        r = client.get("/admin")
        assert_eq(r.status_code, 302, "Unauthenticated /admin must redirect to login")
        assert_eq(r.headers["location"], "/admin/login")

        # 5. Free User Account Registration + Unlocking Premium + Reader MCP over HTTP
        r = client.post(
            "/api/v1/auth/register",
            json={
                "username": "test_reader_e2e",
                "password": "readerpass123",
                "email": "reader@cedarbrook.test",
                "display_name": "Cedar Reader",
            },
        )
        assert_eq(r.status_code, 201, "Register free reader")
        reg_data = r.json()
        reader_mcp_key = reg_data["mcp_api_key"]
        reader_jwt = reg_data["access_token"]
        assert reader_mcp_key.startswith("cb_usr_"), "Reader MCP key format"

        # Authenticated reader can read full premium article via REST
        r = client.get(
            f"/api/v1/articles/{prem_slug}",
            headers={"Authorization": f"Bearer {reader_mcp_key}"},
        )
        assert_eq(r.status_code, 200, "Premium article REST (authenticated reader)")
        prem_auth_data = r.json()
        assert_eq(prem_auth_data["is_locked"], False)
        assert prem_auth_data["content"] and len(prem_auth_data["content"]) > 100

        # Regular user CANNOT access /admin (gets 403 Forbidden!)
        r = client.get("/admin", headers={"Authorization": f"Bearer {reader_jwt}"})
        assert_eq(r.status_code, 403, "Regular user must get 403 on /admin")

        # Unauthenticated MCP rejected with 401
        r = client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        )
        assert_eq(r.status_code, 401, "Unauthenticated /mcp must return 401")

        # Reader MCP: initialize -> notifications/initialized -> tools/list -> get_latest_news -> resources/read
        reader_headers = {
            "Authorization": f"Bearer {reader_mcp_key}",
            "Accept": "application/json, text/event-stream",
        }
        r = client.post(
            "/mcp",
            headers=reader_headers,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "e2e-reader-agent", "version": "1.0"},
                },
            },
        )
        assert_eq(r.status_code, 200, "Reader MCP initialize")
        session_id = r.headers.get("Mcp-Session-Id")
        assert session_id, "Mcp-Session-Id header must be returned on initialize"
        reader_headers["Mcp-Session-Id"] = session_id

        r = client.post(
            "/mcp",
            headers=reader_headers,
            json={"jsonrpc": "2.0", "method": "notifications/initialized"},
        )
        assert_eq(r.status_code, 202, "MCP notifications/initialized must return 202")

        r = client.post(
            "/mcp",
            headers=reader_headers,
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        )
        assert_eq(r.status_code, 200, "Reader MCP tools/list")
        reader_tools = [t["name"] for t in r.json()["result"]["tools"]]
        assert "get_latest_news" in reader_tools
        assert "create_article" not in reader_tools, "Reader must NOT see admin tools!"

        # Reader calling get_latest_news gets full premium content
        r = client.post(
            "/mcp",
            headers=reader_headers,
            json={
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "get_latest_news",
                    "arguments": {"limit": 5, "only_premium": True},
                },
            },
        )
        assert_eq(r.status_code, 200, "Reader MCP get_latest_news")
        tool_payload = json.loads(r.json()["result"]["content"][0]["text"])
        assert_eq(tool_payload["count"], 3, "Reader should receive all 3 premium articles")
        assert tool_payload["articles"][0]["content"], "Reader MCP must include full premium body"

        # Reader trying to call admin tool directly gets JSON-RPC error -32003
        r = client.post(
            "/mcp",
            headers=reader_headers,
            json={
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "create_article",
                    "arguments": {
                        "title": "Unauthorized Post",
                        "content": "Should be blocked",
                        "category": "community-events",
                    },
                },
            },
        )
        assert_eq(r.status_code, 200)
        assert_eq(r.json()["error"]["code"], -32003, "Reader must be forbidden from admin MCP tool")

        # Reader blocked on /mcp/admin with 403
        r = client.post(
            "/mcp/admin",
            headers=reader_headers,
            json={"jsonrpc": "2.0", "id": 5, "method": "tools/list", "params": {}},
        )
        assert_eq(r.status_code, 403, "Reader must get 403 on /mcp/admin")

        # 6. Admin Login (admin/admin) + Admin Web Desk + Admin MCP Publishing Agent
        r = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "admin"},
        )
        assert_eq(r.status_code, 200, "Admin login via REST (admin/admin)")
        admin_jwt = r.json()["access_token"]
        assert_eq(r.json()["user"]["is_admin"], True)

        # Generate an Admin MCP API key
        r = client.post(
            "/api/v1/auth/tokens",
            headers={"Authorization": f"Bearer {admin_jwt}"},
            json={"name": "E2E Editorial Publisher Agent"},
        )
        assert_eq(r.status_code, 201, "Create Admin MCP key")
        admin_mcp_key = r.json()["token"]
        assert admin_mcp_key.startswith("cb_adm_"), "Admin MCP key format"

        # Verify Admin Web Dashboard renders with admin auth
        r = client.get("/admin", headers={"Authorization": f"Bearer {admin_jwt}"})
        assert_eq(r.status_code, 200, "Admin dashboard renders for admin")
        assert "Newsroom Command Desk" in r.text

        # Admin MCP: list tools (must include create_article, toggle_article_premium, delete_article)
        admin_headers = {
            "Authorization": f"Bearer {admin_mcp_key}",
            "Accept": "application/json, text/event-stream",
        }
        r = client.post(
            "/mcp",
            headers=admin_headers,
            json={"jsonrpc": "2.0", "id": 10, "method": "tools/list", "params": {}},
        )
        assert_eq(r.status_code, 200, "Admin MCP tools/list")
        admin_tools = [t["name"] for t in r.json()["result"]["tools"]]
        assert "create_article" in admin_tools
        assert "toggle_article_premium" in admin_tools
        assert "delete_article" in admin_tools

        # Admin MCP Agent publishes a new Premium article on behalf of the admin!
        r = client.post(
            "/mcp",
            headers=admin_headers,
            json={
                "jsonrpc": "2.0",
                "id": 11,
                "method": "tools/call",
                "params": {
                    "name": "create_article",
                    "arguments": {
                        "title": "Autonomous Weather Buoy Deployed Off Pine Island",
                        "content": (
                            "A solar-powered telemetry buoy began transmitting live river current "
                            "and fog readings to Cedarbrook Harbor this morning.\n\n"
                            "## Early Findings\n\nSkippers report smoother crossings during dusk tides."
                        ),
                        "category": "Civic & Transit",
                        "author": "Cedarbrook Wire Bot",
                        "is_premium": True,
                    },
                },
            },
        )
        assert_eq(r.status_code, 200, "Admin MCP create_article")
        created_payload = json.loads(r.json()["result"]["content"][0]["text"])
        assert_eq(created_payload["status"], "published")
        new_slug = created_payload["article"]["slug"]
        assert_eq(created_payload["article"]["is_premium"], True)

        # Verify the newly published MCP article is live on the website AND gated for anonymous users!
        r = client.get(f"/articles/{new_slug}")
        assert_eq(r.status_code, 200, "Newly published MCP article live on web")
        assert "Autonomous Weather Buoy Deployed Off Pine Island" in r.text
        assert "Unlock the Rest of This Story" in r.text

        # Admin toggles premium OFF via MCP
        r = client.post(
            "/mcp/admin",
            headers=admin_headers,
            json={
                "jsonrpc": "2.0",
                "id": 12,
                "method": "tools/call",
                "params": {
                    "name": "toggle_article_premium",
                    "arguments": {"slug_or_id": new_slug, "is_premium": False},
                },
            },
        )
        assert_eq(r.status_code, 200, "Admin MCP toggle_article_premium")
        toggled = json.loads(r.json()["result"]["content"][0]["text"])
        assert_eq(toggled["is_premium"], False)

        # Now anonymous visitors can read the full article!
        r = client.get(f"/articles/{new_slug}")
        assert_eq(r.status_code, 200)
        assert "Unlock the Rest of This Story" not in r.text
        assert "Skippers report smoother crossings" in r.text

        # Clean up the test article via Admin MCP delete_article
        r = client.post(
            "/mcp",
            headers=admin_headers,
            json={
                "jsonrpc": "2.0",
                "id": 13,
                "method": "tools/call",
                "params": {
                    "name": "delete_article",
                    "arguments": {"slug_or_id": new_slug},
                },
            },
        )
        assert_eq(r.status_code, 200, "Admin MCP delete_article")
        assert_eq(json.loads(r.json()["result"]["content"][0]["text"])["status"], "deleted")

        # 7. Verify CLI single-admin enforcement via docker-compose exec
        proc = subprocess.run(
            ["docker-compose", "exec", "-T", "web", "create-admin", "secondadmin", "secret123"],
            capture_output=True,
            text=True,
        )
        assert proc.returncode != 0, "create-admin MUST refuse creating a second admin!"
        assert "Only one admin account is allowed" in proc.stderr

    print("ALL END-TO-END TESTS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    try:
        run_all_tests()
    except Exception as exc:
        print(f"TEST FAILED: {exc}", file=sys.stderr)
        raise
