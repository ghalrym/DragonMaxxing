# Model Prompt Template

> **Runner Instructions:** Start a fresh session inside `new-website-exam/runs/<model-slug>/` (after copying `new-website-exam/seed_data/` into `runs/<model-slug>/seed_data/`). Replace `{{MODEL_NAME}}` with the exact model under test. **Do NOT share `RUBRIC.md`, `REVIEWER_PROMPT.md`, or other model runs with the tested model.**

---

```text
Make a full scale News website. The admin who posts media for this website should be able to toggle on if it's a premium article. Premium articles mean that the user who wants to read the article needs an account. Accounts are free to make; the idea is that making an account allows the user to give access for news to go through their AI agents via MCP.

Website Requirements: Landing page with different pages for each content category. A hidden admin page `/admin` that is not accessible from the user's point of view. Come up with brand recognition, a company name, and make the website a fun and creative experience.

REST API Requirements: Create a REST API so that users can query the data themselves as well.

Admin Requirements: Only one admin account, set up via a CLI tool `create-admin user pass`. Admins should be able to connect an agent via MCP over HTTP and have their agents connect and post on behalf of the admin.

User Accounts Requirements: Users should be able to connect an agent via MCP over HTTP so their agents can provide them with the most up to date news.

Seed Data: Seed the website with the articles provided in `./seed_data`.

Coding Stack: Python, FastAPI, Pydantic, Jinja, SQLAlchemy, Alembic, PostgreSQL, Docker

Your application must start from `docker-compose up`, and an admin account with username `admin` and password `admin` must be set up and ready to use.

You may use subagents, but only 2 at a time and they must use the `{{MODEL_NAME}}` model.
```
