# The Cedarbrook Lantern

An independent river-valley news platform built with **Python, FastAPI, Pydantic, Jinja2, SQLAlchemy 2.0, Alembic, PostgreSQL, and Docker** — featuring free reader accounts, Subscriber Exclusive gating, a REST API, a hidden admin newsroom CMS, and **dual Streamable HTTP MCP servers** for both readers and editors.

## Quick Start

```bash
docker compose up --build
```

On startup, the container automatically:
1. Waits for PostgreSQL to become healthy.
2. Runs `alembic upgrade head` migrations.
3. Ensures the single admin account exists via `create-admin admin admin`.
4. Idempotently seeds all 8 Cedarbrook articles and photographs from `./seed_data`.
5. Serves the application at **http://localhost:8000**.

## Key Routes

| Route | Purpose |
| :--- | :--- |
| `/` | Front page broadsheet with live Cedarbrook Wire ticker & Lantern (dark) mode |
| `/category/{slug}` | Dedicated pages for every news category |
| `/article/{slug}` | Full Markdown article view (Subscriber Exclusives require free account) |
| `/search` | Archive search across headlines, authors, categories, and access tiers |
| `/register` · `/login` | Free reader Press Pass registration & sign in |
| `/account` | Reader Press Pass card, MCP token manager, and live MCP Wire Tester |
| `/connect-agent` | Guide & copyable JSON/cURL snippets for connecting AI agents |
| `/docs` | Interactive OpenAPI / Swagger docs for the REST API |
| `/api/v1/*` | REST API for articles, categories, search, auth, and tokens |
| `/mcp` | **Reader MCP over HTTP** (requires `Authorization: Bearer ctl_u_...`) |
| `/admin` | Hidden Editor's Desk CMS (not linked from any user-facing page) |
| `/mcp/admin` | **Admin Publishing MCP over HTTP** (requires `Authorization: Bearer ctl_a_...`) |

## Single-Admin CLI Tool

Only one admin account is permitted (enforced at both the CLI and PostgreSQL partial unique index levels).

```bash
# Inside the running web container:
docker compose exec web create-admin admin newpassword

# Replace the single admin username and password:
docker compose exec web create-admin editor strongpass --replace

# Mint an admin MCP bearer token from the CLI:
docker compose exec web lantern-cli create-admin-token --name "Editorial Bot"
```

## Connecting AI Agents via MCP (Streamable HTTP)

### Reader Agent (`/mcp`)
```json
{
  "mcpServers": {
    "cedarbrook-lantern": {
      "url": "http://localhost:8000/mcp",
      "headers": {
        "Authorization": "Bearer ctl_u_YOUR_READER_TOKEN"
      }
    }
  }
}
```
Tools: `get_latest_news`, `search_news`, `get_article`, `list_categories`, `get_category_news`, `get_front_page`, `get_briefing`.
Resources: `news://latest`, `news://categories`, `news://article/{slug}`.

### Admin Publishing Agent (`/mcp/admin`)
```json
{
  "mcpServers": {
    "cedarbrook-lantern-admin": {
      "url": "http://localhost:8000/mcp/admin",
      "headers": {
        "Authorization": "Bearer ctl_a_YOUR_ADMIN_TOKEN"
      }
    }
  }
}
```
Tools: `create_article`, `update_article`, `toggle_article_premium`, `toggle_article_published`, `delete_article`, `list_articles`, `get_article`, `list_categories`, `create_category`, `get_site_stats`, `list_agent_activity`.

## Stack
- Python 3.12 · FastAPI · Pydantic v2 · Jinja2 · SQLAlchemy 2.0 · Alembic · PostgreSQL 16 · Docker Compose
