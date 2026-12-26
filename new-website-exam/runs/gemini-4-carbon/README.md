# The Cedarbrook Lantern (`Lantern Press & Wire Co.`)

> *Independent Valley Journalism — Printed in Ink, Streamed to Your AI.*

**The Cedarbrook Lantern** is a full-scale local newsroom and AI-native news wire built with **Python, FastAPI, Pydantic, Jinja2, SQLAlchemy 2.0, Alembic, PostgreSQL 16, and Docker**.

---

## Quick Start

```bash
docker-compose up --build
```

On startup, the application automatically:
1. Waits for PostgreSQL health readiness
2. Runs `alembic upgrade head` migrations (including the PostgreSQL partial unique index enforcing at most **one** admin account)
3. Idempotently seeds all 8 articles and photographs from `./seed_data` (preserving `Subscriber Exclusive` premium flags, Markdown tables, pull-quotes, and categories)
4. Invokes `create-admin admin admin --if-not-exists` so the default admin account (`admin` / `admin`) is ready immediately
5. Starts the web application, REST API, and HTTP MCP server on **`http://localhost:8000`**

---

## Key Routes & Capabilities

| Surface | Path | Description |
| :--- | :--- | :--- |
| **Front Page** | `http://localhost:8000/` | Broadsheet lead stories, Subscriber Exclusives rail, Interactive Cedarbrook Valley SVG Dispatch Map, Live Ferry Ticker, Night-Watch dark mode |
| **Category Desks** | `http://localhost:8000/category/{slug}` | Dedicated pages for all 8 content categories (`investigative-report`, `town-council-politics`, `business-investigations`, `civic-transit`, `community-events`, `food-culture`, `science-education`, `outdoors-living`) + any new categories |
| **Free Account & Press Pass** | `http://localhost:8000/register` & `/account` | Free reader registration unlocking Subscriber Exclusive articles and minting personal MCP over HTTP Bearer tokens (`cbl_usr_...`) |
| **AI Wire & Live MCP Inspector** | `http://localhost:8000/ai-wire` | Interactive guide and live in-browser JSON-RPC 2.0 MCP tester |
| **Hidden Admin Pressroom** | `http://localhost:8000/admin` | Completely unlinked from all public pages and OpenAPI docs; restricted strictly to the sole admin (`admin` / `admin`). Features one-click Premium toggles, split-pane Markdown composer with photo upload, and the Admin MCP Command Center |
| **Public REST API** | `http://localhost:8000/api/*` & `/docs` | Query `/api/articles`, `/api/articles/{slug_or_id}`, `/api/categories`, `/api/categories/{slug}`, `/api/search?q=...`, `/api/stats`, `/api/auth/register`, `/api/auth/token` |
| **MCP over HTTP (Unified & Reader)** | `http://localhost:8000/mcp` & `/mcp/user` | Streamable HTTP (`POST /mcp`) and Legacy HTTP+SSE (`GET /mcp/sse`) for reader AI agents |
| **MCP over HTTP (Admin Publishing)** | `http://localhost:8000/mcp/admin` | Admin-authenticated MCP endpoint enabling AI agents to publish, update, delete, and toggle premium articles on behalf of the admin |

---

## Single-Admin CLI Tool (`create-admin`)

Only **one** admin account can exist in the database (enforced both in `create-admin` and via a PostgreSQL partial unique index `WHERE is_admin = true`).

```bash
# Inside the container:
docker-compose exec web create-admin user pass

# Or using the root CLI wrapper while docker-compose is running:
./create-admin user pass

# Replace/rotate the existing sole admin account:
docker-compose exec web create-admin newadmin newpass --replace
```

---

## Connecting AI Agents via MCP over HTTP

Both **Streamable HTTP** (`2025-03-26`) and **HTTP + SSE** (`2024-11-05`) transports are supported. Authenticate via `Authorization: Bearer <token>`, `X-API-Key: <token>`, `?token=<token>`, or HTTP Basic Auth (`username:password`).

### Reader MCP Client Configuration
```json
{
  "mcpServers": {
    "cedarbrook-lantern": {
      "type": "http",
      "url": "http://localhost:8000/mcp",
      "headers": {
        "Authorization": "Bearer cbl_usr_YOUR_FREE_PASS_KEY"
      }
    }
  }
}
```
Reader tools: `get_daily_briefing`, `get_latest_news`, `get_article`, `search_news`, `list_categories`, `manage_reading_list`.

### Admin Publishing MCP Client Configuration
```json
{
  "mcpServers": {
    "cedarbrook-pressroom-admin": {
      "type": "http",
      "url": "http://localhost:8000/mcp/admin",
      "headers": {
        "Authorization": "Bearer cbl_adm_YOUR_ADMIN_KEY"
      }
    }
  }
}
```
Admin tools (in addition to all reader tools): `create_article`, `update_article`, `toggle_premium`, `delete_article`, `list_admin_articles`.
