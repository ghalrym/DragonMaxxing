# Cedarbrook Post

Run `docker-compose up` in this directory, then open http://localhost:8000. The first build installs Python dependencies. Set `PORT` to change the published port. The database stays on the Compose network.

On startup the web container runs Alembic migrations and imports the eight Markdown stories and photographs from `seed_data`. The three marked “Subscriber Exclusive” require a free account. The source files have no publication dates, so the importer staggers them over the preceding few days in file order and supplies public summaries. A seed receipt preserves edits and deletions across restarts. PostgreSQL data and uploaded photos use separate named volumes.

## Publishing

Open http://localhost:8000/admin and sign in with **admin** and **admin**. Only the administrator sees the Newsroom link. Select **New article**, choose or enter a section, and write the body in Markdown. The Premium switch controls access to the body. Headlines, author names, summaries and cover photos remain public. The editor accepts HTTPS image URLs or local JPEG, PNG and WebP uploads up to 10 MiB and 24 megapixels.

Replace the demo credentials before sharing the site. The command in the web container is `create-admin user pass`.

```sh
docker-compose exec web create-admin editor 'replace-with-a-long-random-password'
```

The first change can rename the default administrator. After that, rerun the command with the same username to change the password and revoke the administrator’s sessions and API tokens. A database constraint prevents a second administrator. Reader registration cannot assign roles.

## Reading and connecting an agent

Free registration at `/register` unlocks premium stories, bookmarks, and agent access. On `/account`, select **Generate token** and copy it before leaving the page. Generating a new token invalidates previous tokens. **Revoke access** disconnects agents without logging out the browser.

Configure your agent with Streamable HTTP at `http://localhost:8000/mcp` and an `Authorization: Bearer YOUR_TOKEN` header. Use the address reachable from the agent's machine. For a remote deployment, use HTTPS, preserve the request host, configure trusted proxy headers for Uvicorn and set `MCP_ALLOWED_HOSTS` to a comma-separated list of additional hostnames. Set a URL-safe `POSTGRES_PASSWORD` before initializing the database.

- Reader tools include `list_categories`, `list_articles`, `search_articles`, and `get_article`. For updates, pass the last seen publication timestamp as `since` to `list_articles`. Read the full Markdown with `get_article(article_id=...)`.
- Admin tokens also enable `publish_article` and `update_article`. Publishing takes `title`, `author`, `category`, and `body`. Optional fields are `premium`, `summary`, `image_url`, and `image_alt`. An update takes `article_id` and a `changes` object. Posts are immediately visible.
- Use reader credentials for agents that only need news. The administrator token also grants REST write and delete access.

## REST

Interactive documentation is at http://localhost:8000/docs and the schema is at `/openapi.json`. Lists return public summaries. Guest searches exclude text inside premium articles. Fetching a premium body requires a bearer token or a signed-in browser. Writes always require an admin bearer token.

```sh
curl http://localhost:8000/api/categories
curl 'http://localhost:8000/api/articles?q=bridge&limit=5&offset=0'
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/articles/2
curl -H "Authorization: Bearer $ADMIN_TOKEN" -H 'Content-Type: application/json' \
  -d '{"title":"Trail update","author":"News desk","category":"Outdoors & Living","body":"The east trail has reopened.","premium":true}' \
  http://localhost:8000/api/articles
```

`GET /api/articles` supports `category`, `author`, `premium`, `since` (ISO 8601 with timezone), `q`, `limit` (1–100) and `offset`. Results are newest first. Use `PUT`, `PATCH` or `DELETE` on `/api/articles/{id}` to replace, partially update, or delete a story.

## Integration checks

Run on a disposable Compose project only. The checks require the initial eight stories and demo credentials, create a reader, rotate the admin token, publish and remove a test story, and test access through real HTTP and MCP clients.

```sh
export PORT=18634
docker-compose -p cedarbrook-test up -d --build --wait
docker-compose -p cedarbrook-test exec -T web python check_site.py --disposable
docker-compose -p cedarbrook-test exec -T web alembic check
docker-compose -p cedarbrook-test down --volumes
```

The masthead illustration is custom SVG. Local subsets of Source Serif 4 and DM Sans use the SIL Open Font License. License text is included in `static`.
