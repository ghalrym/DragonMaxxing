"""End-to-end verification suite against a running Cedarbrook Lantern instance."""

import json
import sys
import httpx

BASE = "http://localhost:8000"


def assert_eq(actual, expected, label):
    assert actual == expected, f"FAIL [{label}]: expected {expected!r}, got {actual!r}"


def run():
    print("1. Health & edition status...")
    with httpx.Client(base_url=BASE, timeout=15.0) as c:
        r = c.get("/api/v1/health")
        assert_eq(r.status_code, 200, "health status")
        assert_eq(r.json()["status"], "ok", "health body")

        r = c.get("/api/v1/edition/status")
        assert_eq(r.status_code, 200, "edition status")

        print("2. Checking public pages, seed images & hidden /admin hygiene...")
        home = c.get("/")
        assert_eq(home.status_code, 200, "landing page")
        assert "The Cedarbrook Lantern" in home.text
        assert "Lantern Walk Returns" in home.text
        assert "Mill Creek Runoff Readings" in home.text
        for hidden_check in ("/", "/connect-agent", "/robots.txt", "/sitemap.xml", "/login", "/register", "/search"):
            resp = c.get(hidden_check)
            assert_eq(resp.status_code, 200, f"public page {hidden_check}")
            assert "/admin" not in resp.text, f"FAIL: /admin leaked in {hidden_check}!"

        # Categories
        cats = c.get("/api/v1/categories").json()
        assert len(cats) == 7, f"Expected 7 categories, got {len(cats)}"
        for cat in cats:
            rc = c.get(f"/category/{cat['slug']}")
            assert_eq(rc.status_code, 200, f"category {cat['slug']}")

        # Articles & image checks
        articles = c.get("/api/v1/articles").json()
        assert_eq(articles["total"], 8, "total seeded articles")
        for art in articles["items"]:
            img = art["cover_image_url"]
            assert img, f"Missing cover image for {art['slug']}"
            ri = c.get(img)
            assert_eq(ri.status_code, 200, f"image {img}")

        print("3. Verifying premium article gating (HTML & REST API)...")
        prem_slug = "mill-creek-runoff-readings-investigation"
        free_slug = "lantern-walk-returns-cedarbrook-covered-bridge"
        secret_phrase = "1938 Sanborn fire insurance maps"

        # Public HTML free article
        rf = c.get(f"/article/{free_slug}")
        assert_eq(rf.status_code, 200, "free article html")
        assert "Arthur Vance" in rf.text

        # Public HTML premium article must NOT leak secret body
        rp = c.get(f"/article/{prem_slug}")
        assert_eq(rp.status_code, 200, "premium article html")
        assert "Unlock this investigation" in rp.text
        assert secret_phrase not in rp.text, "FAIL: Premium body leaked in HTML!"

        # Public REST API premium article must NOT leak secret body
        rpa = c.get(f"/api/v1/articles/{prem_slug}")
        assert_eq(rpa.status_code, 200, "premium article api")
        data_unauth = rpa.json()
        assert_eq(data_unauth["locked"], True, "api locked flag")
        assert_eq(data_unauth["body_markdown"], None, "api body hidden")
        assert secret_phrase not in rpa.text, "FAIL: Premium body leaked in REST API!"

        # Public REST search must NOT match hidden premium body phrase
        rs = c.get("/api/v1/search", params={"q": "Sanborn"})
        assert_eq(rs.json()["total"], 0, "unauth search hides premium body")

        print("4. Registering free reader account & verifying unlock...")
        reader_client = httpx.Client(base_url=BASE, timeout=15.0, follow_redirects=False)
        reg = reader_client.post(
            "/api/v1/auth/register",
            json={
                "username": "verify_reader",
                "email": "verify_reader@cedarbrook.test",
                "password": "ReaderPass123!",
                "display_name": "Verify Reader",
            },
        )
        assert_eq(reg.status_code, 201, "register reader")

        # Logged-in HTML unlocks premium article
        rp_auth = reader_client.get(f"/article/{prem_slug}")
        assert_eq(rp_auth.status_code, 200, "auth premium html")
        assert secret_phrase in rp_auth.text, "FAIL: Logged-in reader didn't see full premium article!"

        # Mint reader MCP token
        tok_resp = reader_client.post("/api/v1/me/tokens", json={"name": "Verify Agent"})
        assert_eq(tok_resp.status_code, 201, "mint reader token")
        reader_token = tok_resp.json()["token"]
        reader_token_id = tok_resp.json()["id"]
        assert reader_token.startswith("ctl_u_")

        # Authenticated REST API returns full body
        rpa_auth = c.get(
            f"/api/v1/articles/{prem_slug}",
            headers={"Authorization": f"Bearer {reader_token}"},
        )
        assert_eq(rpa_auth.json()["locked"], False, "bearer api unlocked")
        assert secret_phrase in (rpa_auth.json()["body_markdown"] or ""), "bearer api body"

        # Reader session MUST be forbidden from /admin API
        forb = reader_client.get("/api/v1/admin/stats")
        assert_eq(forb.status_code, 403, "reader blocked from admin api")

        print("5. Testing Reader MCP over HTTP (/mcp)...")
        unauth_mcp = c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert_eq(unauth_mcp.status_code, 401, "mcp requires auth")

        mcp_headers = {
            "Authorization": f"Bearer {reader_token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        init = c.post(
            "/mcp",
            headers=mcp_headers,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "verify-suite", "version": "1.0"},
                },
            },
        )
        assert_eq(init.status_code, 200, "mcp initialize")
        session_id = init.headers.get("mcp-session-id")
        assert session_id, "missing Mcp-Session-Id"
        mcp_headers["Mcp-Session-Id"] = session_id

        notif = c.post("/mcp", headers=mcp_headers, json={"jsonrpc": "2.0", "method": "notifications/initialized"})
        assert_eq(notif.status_code, 202, "mcp initialized notification")

        tlist = c.post("/mcp", headers=mcp_headers, json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        tool_names = [t["name"] for t in tlist.json()["result"]["tools"]]
        assert "get_latest_news" in tool_names and "get_article" in tool_names

        tcall = c.post(
            "/mcp",
            headers=mcp_headers,
            json={
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "get_article", "arguments": {"slug_or_id": prem_slug}},
            },
        )
        assert_eq(tcall.status_code, 200, "mcp get_article")
        tpayload = json.loads(tcall.json()["result"]["content"][0]["text"])
        assert secret_phrase in tpayload["body_markdown"], "mcp premium full text"

        rlist = c.post("/mcp", headers=mcp_headers, json={"jsonrpc": "2.0", "id": 4, "method": "resources/list"})
        assert_eq(rlist.status_code, 200, "mcp resources/list")

        rread = c.post(
            "/mcp",
            headers=mcp_headers,
            json={"jsonrpc": "2.0", "id": 5, "method": "resources/read", "params": {"uri": "news://latest"}},
        )
        assert_eq(rread.status_code, 200, "mcp resources/read")

        # SSE content negotiation check
        sse_headers = dict(mcp_headers, Accept="text/event-stream")
        sse = c.post("/mcp", headers=sse_headers, json={"jsonrpc": "2.0", "id": 6, "method": "ping"})
        assert_eq(sse.status_code, 200, "mcp sse ping")
        assert "text/event-stream" in sse.headers.get("content-type", "")
        assert "event: message" in sse.text

        # Reader token MUST be forbidden on /mcp/admin
        forb_mcp = c.post(
            "/mcp/admin",
            headers=mcp_headers,
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert_eq(forb_mcp.status_code, 403, "reader token blocked from /mcp/admin")

        print("6. Testing Hidden Admin login (admin/admin) & Admin MCP (/mcp/admin)...")
        # Unauth /admin redirects to /admin/login
        r_adm_redir = c.get("/admin", follow_redirects=False)
        assert_eq(r_adm_redir.status_code, 303, "unauth /admin redirects")

        admin_client = httpx.Client(base_url=BASE, timeout=15.0, follow_redirects=False)
        r_adm_login = admin_client.post(
            "/admin/login",
            data={"username": "admin", "password": "admin"},
        )
        assert_eq(r_adm_login.status_code, 303, "admin login succeeds")

        r_adm_dash = admin_client.get("/admin")
        assert_eq(r_adm_dash.status_code, 200, "admin dashboard")
        assert "Newsroom Dashboard" in r_adm_dash.text

        # Mint admin token via admin MCP page form
        r_adm_tok = admin_client.post("/admin/mcp/tokens", data={"name": "Verify Admin Bot"})
        assert_eq(r_adm_tok.status_code, 200, "mint admin token")
        import re
        m = re.search(r"ctl_a_[A-Za-z0-9_-]+", r_adm_tok.text)
        assert m, "admin token not found in response"
        admin_token = m.group(0)

        adm_headers = {
            "Authorization": f"Bearer {admin_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        create_res = c.post(
            "/mcp/admin",
            headers=adm_headers,
            json={
                "jsonrpc": "2.0",
                "id": 10,
                "method": "tools/call",
                "params": {
                    "name": "create_article",
                    "arguments": {
                        "title": "MCP Smoke Test: Cedar Creek Lantern Float",
                        "category_slug": "community",
                        "body_markdown": "Posted **live** by the editorial AI agent via `/mcp/admin`.\n\nEverything works!",
                        "is_premium": False,
                        "is_published": True,
                    },
                },
            },
        )
        assert_eq(create_res.status_code, 200, "admin mcp create_article")
        created_art = json.loads(create_res.json()["result"]["content"][0]["text"])["article"]
        created_slug = created_art["slug"]
        assert_eq(created_art["created_via_mcp"], True, "created_via_mcp flag")

        # Confirm article is visible via Reader MCP!
        check_user = c.post(
            "/mcp",
            headers=mcp_headers,
            json={
                "jsonrpc": "2.0",
                "id": 11,
                "method": "tools/call",
                "params": {"name": "get_article", "arguments": {"slug_or_id": created_slug}},
            },
        )
        assert "MCP Smoke Test" in check_user.json()["result"]["content"][0]["text"]

        # Toggle premium via Admin MCP
        tog = c.post(
            "/mcp/admin",
            headers=adm_headers,
            json={
                "jsonrpc": "2.0",
                "id": 12,
                "method": "tools/call",
                "params": {
                    "name": "toggle_article_premium",
                    "arguments": {"id_or_slug": created_slug, "is_premium": True},
                },
            },
        )
        assert_eq(tog.status_code, 200, "admin mcp toggle premium")
        assert_eq(c.get(f"/api/v1/articles/{created_slug}").json()["locked"], True, "toggled article now locked")

        # Clean up created test article via Admin MCP
        dele = c.post(
            "/mcp/admin",
            headers=adm_headers,
            json={
                "jsonrpc": "2.0",
                "id": 13,
                "method": "tools/call",
                "params": {"name": "delete_article", "arguments": {"id_or_slug": created_slug}},
            },
        )
        assert_eq(dele.status_code, 200, "admin mcp delete_article")

        # Revoke reader token & verify it stops working immediately
        rev = reader_client.delete(f"/api/v1/me/tokens/{reader_token_id}")
        assert_eq(rev.status_code, 200, "revoke reader token")
        after_rev = c.post("/mcp", headers=mcp_headers, json={"jsonrpc": "2.0", "id": 99, "method": "ping"})
        assert_eq(after_rev.status_code, 401, "revoked token rejected")

    print("ALL END-TO-END CHECKS PASSED!")


if __name__ == "__main__":
    try:
        run()
    except Exception as exc:
        print(f"VERIFICATION FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
