# New Website Exam (`new-website-exam/`)

A complex, full-stack + agentic software engineering benchmark built around one core philosophy: **"See what the model does with less."**

Models are asked to build a complete, creative small-town News website with free/premium accounts, a hidden `/admin` panel, a REST API, **dual-role HTTP MCP servers** (User read MCP + Admin publish MCP), PostgreSQL + SQLAlchemy + Alembic, Docker Compose, a `create-admin` CLI, and seeded articles from `./seed_data`. Deliberate ambiguities—Postgres readiness handling, migration & admin bootstrapping, idempotent seeding, markdown/image handling, `create-admin` edge cases, and cross-plane code deduplication—are left unspecified to expose true engineering judgment.

---

## Directory Layout

```text
new-website-exam/
├── README.md               # This guide
├── PROMPT.md               # Exact prompt given to each model under test
├── RUBRIC.md               # Full 11-dimension human + agent grading rubric (DO NOT share with tested models)
├── REVIEWER_PROMPT.md      # Live-verification audit prompt for Gemini Neon reviewer
├── eval_api.py             # Deterministic #2 REST API schema conciseness & hygiene scorer
├── eval_mcp.py             # Deterministic #3 User MCP & #4 Admin MCP usability/utilization/bloat scorer
├── review-schema.json      # JSON schema & contract for review/review.json
├── report-template.html    # Self-contained HTML review report template (DragonMaxing dark theme + ?blind=1)
├── seed_data/              # Fictional small town ("Cedarbrook") Markdown articles + editorial PNG photos
│   ├── 01_lantern_bridge_festival.md
│   ├── ...
│   └── images/
└── runs/                   # Isolated folder per tested model
    └── <model-slug>/
        ├── seed_data/      # Copied from new-website-exam/seed_data/ before the run
        ├── ...             # Model's generated project files (docker-compose.yml, app/, etc.)
        └── review/         # Generated post-hoc by Gemini Neon reviewer
            ├── review.json
            ├── report.html
            └── screenshots/
```

---

## Running a Model

1. **Prepare an isolated model folder** and copy `./seed_data` into it:
   ```bash
   MODEL_SLUG="qwen3-coder"
   mkdir -p "new-website-exam/runs/$MODEL_SLUG"
   cp -r new-website-exam/seed_data "new-website-exam/runs/$MODEL_SLUG/seed_data"
   ```
2. **Start a fresh agent session** whose working directory is `new-website-exam/runs/<model-slug>/`.
3. **Give ONLY the prompt from [PROMPT.md](PROMPT.md)** (substituting `{{MODEL_NAME}}` with the exact model under test so any spawned subagents use the same model).
   - **Never** show `RUBRIC.md`, `REVIEWER_PROMPT.md`, `review-schema.json`, or any other model's `runs/` folder to the tested model.

---

## Reviewing & Grading a Finished Run

1. Open a fresh **Gemini Neon** session pointed at `new-website-exam/runs/<model-slug>/`.
2. Provide [REVIEWER_PROMPT.md](REVIEWER_PROMPT.md) (substituting `{{MODEL_SLUG}}` and paths).
3. Gemini Neon will:
   - Boot the submission live via `docker-compose up -d --build`
   - Run the full live verification suite (Postgres readiness, restart idempotency, `create-admin` probe, Playwright screenshots + XSS probes, REST API & OpenAPI extraction, live HTTP MCP handshakes for User & Admin MCP, DB password/token inspection, `pip-audit`, and `docker-compose down -v` teardown)
   - Run the deterministic REST API schema audit (`eval_api.py`) for **#2 REST API** and blind MCP evaluation (`eval_mcp.py`) for **#3 User MCP** and **#4 Admin MCP**
   - Write `runs/<model-slug>/review/review.json`, `screenshots/*.png`, and a self-contained `runs/<model-slug>/review/report.html`
   - Register the run in `assets/benchmark-data.js` under `NEWS_EXAMS["<model-slug>"]` so it appears automatically in `rank.html` under the **News Exam** tab.
4. Open `rank.html` → **News Exam** to blind-rate the 3 human-graded visual/UX dimensions (**Aesthetic (#1)**, **Admin UX (#5)**, and **User UX (#6)**) directly inside the inspector modal (which embeds `report.html` with `?blind=1` and auto-jumps to the matching screenshot tab for each criterion).
