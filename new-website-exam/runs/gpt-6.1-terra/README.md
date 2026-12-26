# The Cedar Current

Run `docker compose up --build` and visit http://localhost:8000. The first startup creates the admin account `admin` / `admin`; use `/login` and then visit `/admin`. Change the default credentials before exposing the site publicly. Set `SECRET_KEY` to a random private value. PostgreSQL data persists in the `news_data` volume.

To create the single admin on a fresh database, run `docker compose run --rm web ./create-admin USER PASSWORD` after migrations. Startup only creates the default admin when no admin exists. The seed command is idempotent.

Create a free account and generate a bearer token at `/account`. Configure a Streamable HTTP MCP client with URL `http://localhost:8000/mcp` and header `Authorization: Bearer TOKEN`. Tools list and read stories; the admin also gets a publishing tool. Tokens are shown once and rotating a token invalidates the old one.

REST documentation is at `/docs`. `GET /api/articles` lists article metadata, optionally filtered by `category`; `GET /api/articles/{slug}` returns the full story (member stories require a session or bearer token). `POST /api/articles` accepts the documented JSON schema and requires an admin token.
