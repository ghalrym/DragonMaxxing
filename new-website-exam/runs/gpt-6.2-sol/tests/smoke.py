"""Exercise the website, REST API and MCP against a running Compose instance."""

import html
import json
import os
import re
import uuid
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener


BASE = os.environ.get("TEST_BASE_URL", "http://localhost:8000").rstrip("/")
PREMIUM = "mill-creek-water-investigation"
PROTECTED_TEXT = "Halvorsen Tannery spillway"


class Client:
    def __init__(self):
        self.opener = build_opener(HTTPCookieProcessor(CookieJar()))

    def request(self, path, *, method="GET", form=None, payload=None, key=None, status=200,
                headers=None, cover=None):
        headers = dict(headers or {})
        data = None
        if cover:
            boundary = f"cedar-{uuid.uuid4().hex}"
            sections = [
                f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
                for name, value in form.items()
            ]
            sections.append(
                f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="cover.jpg"\r\n'
                'Content-Type: image/jpeg\r\n\r\n'.encode()
            )
            sections.extend([cover.read_bytes(), f"\r\n--{boundary}--\r\n".encode()])
            data = b"".join(sections)
            headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        elif form is not None:
            data = urlencode(form).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        if payload is not None:
            data = json.dumps(payload).encode()
            headers["Content-Type"] = "application/json"
        if key:
            headers["Authorization"] = f"Bearer {key}"
        request = Request(f"{BASE}{path}", data, headers, method=method)
        try:
            response = self.opener.open(request, timeout=10)
        except HTTPError as exc:
            response = exc
        with response:
            assert response.status == status, (method, path, response.status, response.read())
            result = response.read()
            return result if response.headers.get_content_maintype() == "image" else result.decode()

    def submit(self, path, page, **fields):
        return self.request(path, method="POST", form={"csrf": csrf(page), **fields})

    def mint(self, account_page, label):
        content = self.submit("/account/keys", account_page, label=label)
        return re.search(r'id="new-key">(cedar_[^<]+)', content).group(1), content


def csrf(source):
    return html.unescape(re.search(r'name="csrf" value="([^"]+)"', source).group(1))


def rpc(client, key, method, params=None, *, notification=False, status=200):
    body = {"jsonrpc": "2.0", "method": method, "params": params or {}}
    if not notification:
        body["id"] = 1
    response = client.request(
        "/mcp", method="POST", payload=body, key=key, status=status,
        headers={"Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-11-25"},
    )
    return json.loads(response) if response else None


def run():
    suffix = uuid.uuid4().hex[:10]
    public, reader, admin = Client(), Client(), Client()

    home = public.request("/")
    assert "The Front Page" in home and "Lantern Walk Returns" in home
    assert 'href="/admin"' not in home
    assert len(json.loads(public.request("/api/v1/categories"))) == 8
    assert PROTECTED_TEXT not in public.request(f"/articles/{PREMIUM}")
    result = json.loads(public.request("/api/v1/articles?category=investigations&premium=true&limit=1"))
    assert result["items"][0]["slug"] == PREMIUM and "body" not in result["items"][0]
    assert "story for “runoff”" in public.request("/search?q=runoff")
    assert "Investigative Report" in public.request("/category/investigations")
    assert PROTECTED_TEXT not in public.request(f"/api/v1/articles/{PREMIUM}", status=403)
    assert "Public Stargazing Schedule" in public.request("/articles/high-school-observatory")

    signup = reader.request(f"/signup?next=/articles/{PREMIUM}")
    opened = reader.submit("/signup", signup, username=f"reader-{suffix}", password="sample-reader-password",
                           next=f"/articles/{PREMIUM}")
    assert PROTECTED_TEXT in opened and "<table>" in opened
    assert "Page not found" in reader.request("/admin", status=404)
    reader_key, reader_keys = reader.mint(reader.request("/account"), f"Reader Test {suffix}")
    assert PROTECTED_TEXT in public.request(f"/api/v1/articles/{PREMIUM}", key=reader_key)

    initialize = {
        "protocolVersion": "2025-11-25", "capabilities": {},
        "clientInfo": {"name": "cedar-smoke", "version": "1.0"},
    }
    rpc(public, None, "initialize", initialize, status=401)
    assert "serverInfo" in rpc(public, reader_key, "initialize", initialize)["result"]
    rpc(public, reader_key, "notifications/initialized", notification=True, status=202)
    reader_tools = rpc(public, reader_key, "tools/list")["result"]["tools"]
    assert {tool["name"] for tool in reader_tools} == {"list_articles", "read_article", "list_categories"}
    story = rpc(public, reader_key, "tools/call",
                {"name": "read_article", "arguments": {"slug": PREMIUM}})["result"]
    assert PROTECTED_TEXT in story["structuredContent"]["body"]

    dashboard = admin.submit("/login", admin.request("/admin"),
                             username="admin", password="admin", next="/admin")
    assert "Newsroom." in dashboard
    assert "New story." in admin.request("/admin/new")
    admin_key, _ = admin.mint(admin.request("/account"), f"Newsroom Test {suffix}")
    assert "serverInfo" in rpc(public, admin_key, "initialize", initialize)["result"]
    assert len(rpc(public, admin_key, "tools/list")["result"]["tools"]) == 5

    fields = {
        "title": f"Smoke test story {suffix}",
        "byline": "The Newsroom",
        "summary": "A harmless sample story for the publishing smoke test.",
        "body": "Full text of the test story.",
        "category_slug": "community",
        "premium": True,
    }
    public.request("/api/v1/articles", method="POST", payload=fields, key=reader_key, status=403)
    draft = json.loads(public.request("/api/v1/articles", method="POST",
                                      payload={**fields, "published": False},
                                      key=admin_key, status=201))
    slug = draft["slug"]
    assert draft["published_at"] is None
    public.request(f"/articles/{slug}", status=404)
    edited = admin.request(f"/admin/edit/{slug}")
    assert "Smoke test story" in edited and 'name="premium" checked' in edited
    changes = {"slug": slug, "changes": {"published": True}}
    published = rpc(public, admin_key, "tools/call",
                    {"name": "update_article", "arguments": changes})["result"]["structuredContent"]
    assert published["published_at"] and published["premium"]
    assert "Full text of the test story." not in public.request(f"/articles/{slug}")
    assert "Full text of the test story." in reader.request(f"/articles/{slug}")
    agent_story = rpc(public, admin_key, "tools/call", {
        "name": "publish_article", "arguments": {"article": {**fields, "title": f"Agent post {suffix}"}},
    })["result"]["structuredContent"]
    assert agent_story["published_at"] and agent_story["premium"]
    assert json.loads(public.request("/api/v1/articles?limit=1"))["items"][0]["slug"] == agent_story["slug"]

    admin.request(
        "/admin/new", method="POST",
        cover=Path(__file__).resolve().parent.parent / "seed_data/images/bridge_lanterns.jpg",
        form={
            "csrf": csrf(admin.request("/admin/new")), "title": f"Editor draft {suffix}",
            "summary": "Summary", "body": "Draft Markdown", "byline": "Test",
            "category_slug": "business", "image_url": "", "image_alt": "Test cover",
            "premium": "on", "action": "draft",
        },
    )
    assert f"Editor draft {suffix}" in admin.request("/admin?state=drafts")
    editor_slug = f"editor-draft-{suffix}"
    public.request(f"/articles/{editor_slug}", status=404)
    draft_editor = admin.request(f"/admin/edit/{editor_slug}")
    image_path = re.search(r'(/media/uploads/[a-f0-9]+.jpg)', draft_editor).group(1)
    assert public.request(image_path).startswith(b"\xff\xd8")

    revoke = re.search(r'action="(/account/keys/\d+/revoke)"', reader_keys).group(1)
    reader.submit(revoke, reader_keys)
    rpc(public, reader_key, "tools/list", status=401)
    print("Passed website, premium access, reader/admin MCP, REST and publishing checks.")


if __name__ == "__main__":
    run()
