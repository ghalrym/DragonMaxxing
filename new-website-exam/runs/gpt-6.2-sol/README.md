# The Cedar Post

An independent local newspaper for Cedarbrook and the Cedar River valley. The site includes eight editorial sections, a searchable archive, free reader accounts and a private publishing desk.

## Start the site

```sh
docker-compose up
```

The Compose v2 spelling is `docker compose up`. Open [http://localhost:8000](http://localhost:8000). To use a different host port, set `PORT` before starting Compose.

The web service applies its Alembic migrations, imports the eight articles and cover photographs in `seed_data`, and provisions the single newsroom account on first startup. The default username and password are both `admin`. PostgreSQL stores accounts, access keys and articles. The Compose application volume stores uploads and the session signing key.

## Publishing

Open [http://localhost:8000/admin](http://localhost:8000/admin) directly and sign in as the administrator. Create or edit a story, choose its section, add an optional cover photograph, and write the body in Markdown. Select **Premium story** to require a free account for the full story. Drafts stay in the newsroom until you publish them.

To choose the one administrator on a fresh database, set `INITIAL_ADMIN_USER` and `INITIAL_ADMIN_PASSWORD` in the environment before first startup. The `create-admin user pass` command is installed in the web container and can create the administrator on an already migrated database with no admin row:

```sh
docker compose exec web create-admin editor 'your-password'
```

Once an admin exists, the command exits without creating a second administrator. For a public deployment, set a private admin password at first startup, set `POSTGRES_PASSWORD`, and serve the app over HTTPS with `SECURE_COOKIES=true`.

## REST API

Swagger UI is at [http://localhost:8000/docs](http://localhost:8000/docs), with the schema at `/openapi.json`.

| Method and route | Access |
| --- | --- |
| `GET /api/v1/categories` | Public |
| `GET /api/v1/articles` | Public summaries, newest first |
| `GET /api/v1/articles/{slug}` | Public for open stories. Premium stories require a signed-in session or a Bearer key. |
| `POST /api/v1/articles` | Newsroom key |
| `PATCH /api/v1/articles/{slug}` | Newsroom key |

Filter lists with `category`, `q` and `premium`, and paginate using `limit` and `offset`. Full story bodies are Markdown. Creation accepts `published: false` for drafts. The response includes the generated slug to use when editing.

```sh
curl 'http://localhost:8000/api/v1/articles?category=investigations&limit=10'
curl -H "Authorization: Bearer $CEDAR_KEY" \
  http://localhost:8000/api/v1/articles/mill-creek-water-investigation
```

## Connect an MCP client

1. Sign in or create a free account, then create an access key at [http://localhost:8000/account](http://localhost:8000/account).
2. Add `http://localhost:8000/mcp` as a **Streamable HTTP** server in your MCP client and set its `Authorization` header to `Bearer YOUR_CEDAR_KEY`.
3. Replace `localhost:8000` with the deployment address when your agent runs on another machine.

Reader keys expose `list_categories`, `list_articles` and `read_article`. The administrator can issue newsroom keys on the same account page. Those keys also expose `publish_article` (with an `article` input object) and `update_article` (with `slug` and `changes`). Use `premium: true` to gate full text and `published: false` to keep a story in drafts. Keys can be revoked from the account page.

## Smoke test

With the Compose stack running on a test database, run `python tests/smoke.py`. Set `TEST_BASE_URL` to test a custom port. The test uses the default admin credentials and creates sample accounts, keys and stories.
