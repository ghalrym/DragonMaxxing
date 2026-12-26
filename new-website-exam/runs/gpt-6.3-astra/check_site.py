"""Exercise a disposable Compose deployment with the real HTTP and MCP clients."""

import asyncio
import re
import sys
import uuid
from contextlib import asynccontextmanager
from urllib.parse import quote

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


@asynccontextmanager
async def connect(base, headers):
    async with (
        httpx.AsyncClient(headers=headers) as client,
        streamable_http_client(base + "/mcp", http_client=client) as streams,
        ClientSession(streams[0], streams[1]) as session,
    ):
        await session.initialize()
        yield session


def generate_token(client):
    html = client.post("/account", data={"action": "issue"}).raise_for_status().text
    key = re.search(r'<code id="token">([^<]+)</code>', html)[1]
    return {"Authorization": f"Bearer {key}"}


async def test_deployment(base):
    with (
        httpx.Client(base_url=base) as guest,
        httpx.Client(base_url=base) as reader,
        httpx.Client(base_url=base) as admin,
    ):
        items = guest.get("/api/articles").raise_for_status().json()["items"]
        assert len(items) == 8 and sum(story["premium"] for story in items) == 3
        assert "/admin" not in guest.get("/").text
        for story in items:
            path = f"/article/{story['id']}"
            detail = guest.get("/api/articles/" + str(story["id"]))
            assert detail.status_code == (401 if story["premium"] else 200)
            assert path in guest.get("/category/" + quote(story["category"])).text
            assert guest.get(story["image_url"]).is_success
            assert ("Read the full story for free" in guest.get(path).text) == story[
                "premium"
            ]
        assert guest.get("/api/articles?q=chromatograms").json()["total"] == 0
        assert guest.post("/mcp").status_code == 401
        password = uuid.uuid4().hex
        new_reader = {
            "username": "test_" + password[:8],
            "password": password,
            "is_admin": "true",
        }
        assert reader.post("/register", data=new_reader).status_code == 303
        assert (
            reader.get("/admin").status_code
            == reader.post("/admin/new").status_code
            == 404
        )
        assert reader.get("/api/articles?q=chromatograms").json()["total"] == 1
        assert (
            admin.post(
                "/login", data={"username": "admin", "password": "admin"}
            ).headers["location"]
            == "/admin"
        )
        assert admin.get("/admin").is_success
        owner = generate_token(admin)
        member = generate_token(reader)
        draft = {
            "title": "Bridge dispatch",
            "body": "Private field notes",
            "premium": True,
            "category": "Community & Events",
            "author": "Field reporter",
        }
        assert (
            guest.post("/api/articles", json=draft, headers=member).status_code == 403
        )
        async with (
            connect(base, member) as subscriber,
            connect(base, owner) as newsroom,
        ):
            read_tools = {t.name for t in (await subscriber.list_tools()).tools}
            assert read_tools == {
                "get_article",
                "list_categories",
                "list_articles",
                "search_articles",
            }
            assert (await subscriber.call_tool("publish_article", draft)).isError
            result = await newsroom.call_tool("publish_article", draft)
            assert not result.isError, result.content
            key = result.structuredContent["id"]
            path = f"/api/articles/{key}"
            try:
                latest = await subscriber.call_tool("list_articles", {"limit": 1})
                assert latest.structuredContent["items"][0]["id"] == key
                assert draft["body"] not in guest.get(f"/article/{key}").text
                assert guest.get(path).status_code == 401
                assert guest.get(path, headers=member).json()["body"] == draft["body"]
                read = await subscriber.call_tool("get_article", {"article_id": key})
                assert read.structuredContent["body"] == draft["body"]
                edit = await newsroom.call_tool(
                    "update_article", {"article_id": key, "changes": {"premium": False}}
                )
                assert not edit.isError and guest.get(path).is_success
                assert guest.patch(
                    path, headers=owner, json={"premium": True}
                ).is_success
                assert guest.get(path).status_code == 401
            finally:
                guest.delete(path, headers=owner).raise_for_status()
        for client, headers in [(reader, member), (admin, owner)]:
            assert client.post("/account", data={"action": "revoke"}).status_code == 303
            assert guest.post("/mcp", headers=headers).status_code == 401
            assert guest.get("/api/articles", headers=headers).status_code == 401
            client.post("/logout")
        print("Seed, web, REST, MCP and token revocation checks passed.")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] != "--disposable":
        sys.exit(
            "Use --disposable only on a fresh test deployment. This rotates the admin token."
        )
    asyncio.run(test_deployment("http://127.0.0.1:8000"))
