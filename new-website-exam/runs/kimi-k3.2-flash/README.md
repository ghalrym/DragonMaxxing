# The Cedarbrook Signal

*The valley, in frequency.* A full-stack, AI-agent-ready local news platform for the fictional river town of **Cedarbrook**.

Built with **Python, FastAPI, Pydantic, Jinja2, SQLAlchemy, Alembic, PostgreSQL, and Docker**, with native **MCP over HTTP (Streamable HTTP)** relays for both readers and the newsroom admin.

## Quick start

```bash
docker-compose up
# (or: docker compose up --build -d)
```

Open **http://localhost:8000**.

On startup the `web` container automatically:
1. Waits for PostgreSQL and runs `alembic upgrade head`.
2. Runs `create-admin admin admin` (configurable via `ADMIN_USERNAME` / `ADMIN_PASSWORD`) so the default admin account is always ready.
3. Seeds all 8 articles and 8 images from `./seed_data` idempotently (existing articles are never overwritten on restart).
4. Starts Uvicorn on port `8000`.

## Accounts & URLs

| Role | URL / Credentials | What they can do |
|---|---|---|
| Public reader | `http://localhost:8000/` | Read 5 public articles, browse 8 category channels, search, boost, RSS, REST API, anonymous user MCP |
| Member (free) | `/register` → `/account` | Unlock all **Subscriber Exclusive** premium articles, get personal Bearer API tokens, connect AI agents to MCP that can read premium news, comment |
| Admin (sole account) | **`http://localhost:8000/admin`** · user `admin` · pass `admin` | Newsroom CMS: create/edit/delete posts with media upload, toggle premium per article (one-click switch or form checkbox), publish/draft, connect admin agent via MCP over HTTP |

`/admin` is intentionally **not linked anywhere** in the public UI, sitemap, or OpenAPI schema.

## Admin CLI (`create-admin`)

Only **one admin account** ever exists in the `admins` table.

- Inside Docker (works from any working directory):
  ```bash
  docker compose exec web create-admin <username> <password>
  # e.g.:
  docker compose exec web create-admin admin admin
  ```
- Locally (with Python deps installed and `DATABASE_URL` pointing at the Postgres instance):
  ```bash
  DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/cedarbrook ./create-admin admin admin
  ```
  (or `python -m app.cli create-admin <user> <pass>`)

Running `create-admin` creates the admin if none exists, or updates the single admin's username/password in place (and removes any extra rows if present). It also ensures a primary admin API token exists.

## Premium model

- Articles flagged `is_premium = true` (seeded for the 3 `Subscriber Exclusive` stories: Mill Creek runoff, Old Depot vote, North Ridge timber deal) require a logged-in member or a valid member/admin Bearer token to view the full body.
- Anonymous visitors see a styled preview teaser and unlock card (full text is never sent to the client).
- Anonymous REST `GET /api/articles/{slug}` for a premium slug returns `403` with a structured JSON explanation. List endpoints return public metadata and teaser excerpts.
- Members' MCP agents using a member `Authorization: Bearer cbs_u_...` header receive full premium article bodies automatically.

## MCP over HTTP (Streamable HTTP)

Both endpoints speak standard MCP JSON-RPC 2.0 over Streamable HTTP (stateless, `application/json` or SSE responses), and work with Claude Code, Cursor, MCP Inspector, and the official `mcp` Python/TypeScript SDK clients.

### 1. Reader / Member Agent Relay — `POST /mcp`
- Public read tools without auth: `get_latest_news`, `list_articles`, `search_articles`, `list_categories`, and `get_article` (premium returns locked teaser + instructions).
- Authenticate with header `Authorization: Bearer <member_token>` (from `/account`) to unlock premium content inside `get_article`.

Example client config (Claude Code / Cursor):
```json
{
  "mcpServers": {
    "cedarbrook-signal": {
      "type": "http",
      "url": "http://localhost:8000/mcp",
      "headers": {
        "Authorization": "Bearer cbs_u_PASTE_MEMBER_TOKEN"
      }
    }
  }
}
```

### 2. Admin Press Desk Agent Relay — `POST /admin/mcp`
- Requires an admin Bearer token (`Authorization: Bearer cbs_a_...`, shown with a one-click copy box on `/admin`).
- Tools: `create_article` (supports `is_premium`, `image_url`, or base64 image via `image_base64`), `update_article`, `toggle_premium` (flip or set explicitly), `delete_article`, `list_all_articles`, `get_article`, `list_categories`, `get_newsroom_stats`.
- Non-admin tokens calling admin tools receive an MCP tool error (`isError: true`).

Claude Code CLI one-liner:
```bash
claude mcp add --transport http cedarbrook-press http://localhost:8000/admin/mcp \
  --header "Authorization: Bearer <ADMIN_TOKEN>"
```

## REST API

Interactive docs: **http://localhost:8000/docs** · Guide + live browser MCP tester: **http://localhost:8000/developers**

Public endpoints:
- `GET /api/health`
- `GET /api/categories`
- `GET /api/articles?category=<slug>&q=<search>&premium=<true|false>&limit=&offset=&since=<iso>&full=true`
- `GET /api/articles/{slug}` (use `Authorization: Bearer <token>` for premium)
- `GET /api/articles/{slug}/comments`
- `POST /api/articles/{slug}/comments` (member auth)
- `POST /api/articles/{slug}/boost`
- `GET /api/me`

Admin write endpoints (admin session cookie or `Authorization: Bearer <admin_token>`):
- `POST /api/articles` (201, JSON `title`, `body_markdown`, `category`, `is_premium`, `image_url` or `image_base64`, etc.)
- `PATCH /api/articles/{slug}` or `PUT /api/articles/{slug}` (toggle `is_premium`, edit body, media, etc.)
- `DELETE /api/articles/{slug}`

## Other touches
- RSS 2.0 at `/rss.xml`, sitemap at `/sitemap.xml`, `/developers` page with a **live in-browser MCP JSON-RPC terminal**.
- "Paper" and "Night Watch" dark themes, live wire ticker, signal-boost animations with lantern sparks, local browser Field Kit bookmarks, comment threads, newsletter signup stored in Postgres, live Markdown preview in the admin editor.

## Database migrations
Alembic configuration lives in `alembic/` and `alembic.ini`. Initial schema is `0001_initial.py`. To run migrations manually inside the container:
```bash
docker compose exec web alembic upgrade head
docker compose exec web alembic current
```
