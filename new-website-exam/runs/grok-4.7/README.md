# The Cedarbrook Lantern

Local news for Cedarbrook. Start the paper with:

```bash
docker compose up --build
```

The site listens on [http://localhost:8000](http://localhost:8000).

- Reader accounts are free at `/register`.
- Premium stories need a signed-in account.
- The hidden night desk is `/admin`. Default admin: `admin` / `admin`.
- Replace the admin with `docker compose exec web create-admin user pass`.
- REST API: `/api/articles`, `/docs`.
- Reader MCP: `POST /mcp` with `Authorization: Bearer <token>`.
- Admin MCP: `POST /admin/mcp` with the admin token.
