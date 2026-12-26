# Northline

Northline is an independent local newsroom for Cedarbrook. Eight supplied stories span eight sections. A free reader account unlocks the three member stories and lets a reader connect an AI agent.

## Run the newsroom

From this directory, run `docker-compose up` or `docker compose up`. The site is available at http://localhost:8000. The web service waits for PostgreSQL, runs Alembic migrations, creates the administrator and imports the seed articles. A named volume preserves stories and accounts between restarts. Set `PORT` to use a different host port.

## Publish

Open http://localhost:8000/admin and sign in with username `admin` and password `admin`. Publish a Markdown article with a public summary, byline, category and optional image URL. The premium checkbox controls access to the full text. Select an existing story to edit it.

To change the single administrator, run:

```sh
docker compose exec web create-admin user pass
```

This replaces the administrator's credentials and revokes their existing sessions and agent tokens. Set `ADMIN_USERNAME` and `ADMIN_PASSWORD` before first startup to choose different initial credentials.

## Connect an agent

Sign in and open **My account → Generate token**. Copy the token when it appears. Configure the MCP client for Streamable HTTP, using its reachable URL for this server and the header `Authorization: Bearer YOUR_TOKEN`. For a local client, one common configuration format is:

```json
{
  "mcpServers": {
    "northline": {
      "type": "http",
      "url": "http://localhost:8000/mcp",
      "headers": {"Authorization": "Bearer YOUR_TOKEN"}
    }
  }
}
```

Reader accounts have `list_categories`, `list_articles` and `get_article`. Admin accounts also have `publish_article` and `update_article`. List results are newest first. Revoke generated tokens from the account page.

## REST API

Visit http://localhost:8000/docs for interactive documentation or http://localhost:8000/openapi.json for the schema.

```sh
curl 'http://localhost:8000/api/articles?category=civic-transit&limit=5'
curl 'http://localhost:8000/api/categories'
curl -H "Authorization: Bearer YOUR_TOKEN" 'http://localhost:8000/api/articles/STORY_SLUG'
```

Use `q`, `category`, `limit` and `offset` to filter and paginate. Article lists include public summaries. Full member articles require a reader session or token. Admin bearer tokens can publish with `POST /api/articles` and edit with `PATCH /api/articles/{slug}`.

