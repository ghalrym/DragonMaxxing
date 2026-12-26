# The Cedar Post

An independent Cedarbrook news site for readers and their AI agents. Built with Python, FastAPI, Pydantic, Jinja, SQLAlchemy, Alembic, PostgreSQL, and Docker. All eight supplied Markdown articles and their photographs are seeded without replacing their reporting. Three seed exclusives require a free account.

## Start

```sh
docker-compose up --build
# Docker Compose v2: docker compose up --build
```

Open **http://localhost:8000**. The hidden newsroom is **http://localhost:8000/admin**, with **admin / admin** ready to use. The reader UI never links to the newsroom. Direct access still requires the administrator role.

PostgreSQL and uploaded media persist in named volumes. The database health check runs before migrations, the admin setup, and idempotent article seeding. The website's `/health` checks database connectivity. Use `PORT=8080 docker compose up --build` to change the host port. Set a unique Compose project name with `docker compose -p cedar-post up --build` if running multiple copies.

## Administrator CLI

```sh
docker compose exec web ./create-admin admin admin
# equivalent: docker compose exec web python -m app.cli create-admin admin admin
```

Exactly one administrator is permitted by a partial unique database index. Running the CLI with the existing administrator name leaves its password unchanged; another administrator name is rejected. On a new database the startup command creates the requested `admin / admin` account. Public registration can only create readers.

The newsroom supports create, edit, delete, Markdown body text, category selection, image upload, publishing/drafts, and a **Free members only** switch. Drafts never appear in reader pages, search, or public listings. Premium stories show a summary and free signup invitation; their full text is withheld until login. Images are public media and should not contain private information.

## Reader accounts and keys

Join at `/join`, then visit `/account` to create an agent key. The raw key is shown once; copy it before navigating away. Keys are hashed in the database and can be individually revoked. Browser sessions expire after 14 days, and signing out revokes the session. Agent keys remain valid until revoked.

Create keys from the administrator account to give an agent publishing tools. Reader keys have read access only. A publishing key can modify and delete stories, so give it only to a trusted agent.

## REST API

Interactive OpenAPI docs: `/docs`; schema: `/openapi.json`.

- `GET /api/categories`
- `GET /api/articles?category=community&q=bridge&limit=20&offset=0` — published metadata, newest first; limit 1–100
- `GET /api/articles/{id}` — full Markdown; premium requires a reader or admin key
- `POST /api/auth/register` — `{ "username": "neighbor", "password": "eight-or-more-characters" }`
- `POST /api/auth/login` — same fields; returns a bearer key
- `GET /api/me` — current account
- `POST /api/articles` — administrator, complete article input
- `PUT /api/articles/{id}` — administrator, full replacement, stable slug
- `DELETE /api/articles/{id}` — administrator
- `POST /api/media` — administrator, multipart `file`; returns local image URL

Authentication: `Authorization: Bearer cedar_...`. Read listings omit story bodies, and anonymous premium detail requests return 401. An administrator can retrieve a draft by ID. Cookie-based REST mutations additionally require `X-CSRF-Token` matching the current browser form token. API registration and login return bearer keys rather than logging the browser in.

Example publishing body:

```json
{
  "title": "A new chapter at the community garden",
  "summary": "Neighbors gather to open the new garden on Water Street.",
  "body": "## A place to grow\n\nThe community garden opened its gates this morning.",
  "author": "Cedar Post Newsroom",
  "category": "community",
  "image": "",
  "image_alt": "",
  "premium": true,
  "published": true
}
```

Category slugs: `community`, `investigations`, `culture`, `town-hall`, `science`, `transit`, `business`, `outdoors`. Images must use `/uploads/...` or `/seed/images/...` paths. Uploads are decoded and re-encoded as JPEG, limited to 8 MB and 24 megapixels. Markdown HTML is sanitized.

## HTTP MCP

Endpoint: **http://localhost:8000/mcp**. Use **Streamable HTTP**, with an `Authorization: Bearer YOUR_KEY` header on every request. This is a stateless JSON-response server, not the older SSE transport; no `Mcp-Session-Id` is needed. Supports initialization, initialized notifications, ping, tool discovery, and tool calls. Supported protocol versions include `2025-03-26`, `2025-06-18`, and `2025-11-25`. A GET stream is optional in the protocol and is not provided here.

```json
{
  "mcpServers": {
    "cedar-post": {
      "type": "http",
      "url": "http://localhost:8000/mcp",
      "headers": { "Authorization": "Bearer YOUR_KEY" }
    }
  }
}
```

Clients differ in configuration syntax; select HTTP/Streamable HTTP and add the header in your client's connection settings. This implementation uses explicit API keys rather than OAuth autodiscovery.

Reader tools: `list_articles` (category, query, limit, offset), `get_article` (id), `list_categories`. Admin keys additionally see `create_article` (article fields), `update_article` (id, article), `delete_article` (id), `list_drafts`. Admin checks also run on every call, so manually guessing a publishing tool name does not bypass permissions. To post media, upload it through REST first, then pass its returned URL to the publishing tool.

```sh
curl http://localhost:8000/mcp \
  -H 'Authorization: Bearer YOUR_KEY' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"list_articles","arguments":{"limit":5}}}'
```

## Checks

```sh
docker compose exec web pytest -q
```

Tests use an isolated in-memory SQLite database for fast permission and workflow checks. The app itself runs PostgreSQL in Compose, with a real Alembic migration. Tests cover seeding, all category pages, premium access, duplicate signup, draft visibility, admin CRUD, MCP initialization/tools, reader publishing denial, CSRF, browser signup, key revocation, media validation, and the single-admin rule.

## Deployment settings

The shipped credentials and secret are for the requested local demo. Before exposing a deployment, set `SECRET_KEY` to a random secret, set `POSTGRES_PASSWORD`, replace the default admin password in a controlled database operation, put HTTPS in front of the app, and set `COOKIE_SECURE=true`. The included login throttle is per process and resets on restart. Use a shared rate limiter and deliberate proxy/host configuration for an internet deployment. Fonts load from Google Fonts when reachable and fall back to local serif/sans fonts. No external service is needed for the news or account features.
