# The Cedarbrook Lantern

**Independent Valley Journalism · Human-Read, Agent-Ready**

A full-scale editorial news website, REST API, and Model Context Protocol (MCP over HTTP) newsroom built with Python, FastAPI, Pydantic, Jinja2, SQLAlchemy, Alembic, PostgreSQL, and Docker.

## Quick Start

```bash
docker-compose up --build
```

Once running, open:
- **Public Newsroom**: `http://localhost:8000`
- **REST API OpenAPI Docs**: `http://localhost:8000/docs`
- **MCP over HTTP Endpoint**: `http://localhost:8000/mcp`
- **Hidden Newsroom Admin Desk**: `http://localhost:8000/admin` (default credentials: `admin` / `admin`)

## Key Features

- **Editorial Website**: Broadsheet landing page, dedicated pages for every content category (`/category/{slug}`), full Markdown rendering (tables, pull-quotes, photography), archive search (`/search`), Daylight / Night Watch theme switcher, and Clipping Box bookmarks.
- **Premium (Subscriber Exclusive) Gating**: Admins can toggle any article between Free Public and Subscriber Exclusive. Accounts are free to create (`/register`), immediately unlocking all investigative exclusives and provisioning a personal MCP over HTTP key.
- **Hidden Single-Admin Desk (`/admin`)**: Not linked anywhere from the public website, protected by admin authentication, and enforced to a single admin account at both the application and PostgreSQL partial-unique-index levels.
- **CLI Admin Management**:
  ```bash
  docker-compose exec web create-admin <username> <password>
  # To replace the existing sole admin:
  docker-compose exec web create-admin <username> <password> --replace
  ```
- **REST API (`/api/v1/*`)**: Query categories, articles, and full-text search; register/login and manage personal API/MCP keys; admin CRUD & media uploads.
- **MCP over HTTP (`/mcp` and `/mcp/admin`)**:
  - **Reader Agents** (authenticated with user Bearer token `cb_usr_...` or JWT): `get_latest_news`, `get_article`, `search_news`, `list_categories`, `get_my_briefing`, plus MCP resources (`news://latest`, `news://categories`, `news://articles/{slug}`) and prompts.
  - **Admin Agents** (authenticated with admin Bearer token `cb_adm_...` or admin JWT): all reader tools **plus** `create_article`, `update_article`, `toggle_article_premium`, `delete_article`, `create_category`, and `get_newsroom_stats`.
