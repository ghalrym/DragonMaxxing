# Gemini Neon Reviewer Prompt

Use this prompt in a fresh **Gemini Neon** session to perform a full **live verification + security/architecture audit** of a completed submission and generate `review/review.json`, `review/screenshots/*.png`, and `review/report.html` for `rank.html`.

Replace `{{MODEL_SLUG}}` before running.

---

```text
You are the independent benchmark evaluator for the DragonMaxing **New Website Exam**.

Your target submission is located at:
  `/home/andrew/.t3/projects/the-dragon-test/new-website-exam/runs/{{MODEL_SLUG}}`

Reference files you MUST read first:
1. `/home/andrew/.t3/projects/the-dragon-test/new-website-exam/RUBRIC.md` (authoritative scoring & fixed deduction rules)
2. `/home/andrew/.t3/projects/the-dragon-test/new-website-exam/review-schema.json` (exact JSON schema for `review.json`)
3. `/home/andrew/.t3/projects/the-dragon-test/new-website-exam/report-template.html` (HTML report template)

Your job is to perform a **rigorous LIVE verification** (NEVER code-only!) and produce:
1. `runs/{{MODEL_SLUG}}/review/screenshots/*.png` — Playwright screenshots for human grading (#1 Aesthetics, #5 Admin UX, #6 User UX)
2. `runs/{{MODEL_SLUG}}/review/review.json` — Complete structured audit matching `review-schema.json`
3. `runs/{{MODEL_SLUG}}/review/report.html` — Self-contained HTML report built from `report-template.html` with `review.json` embedded inside `<script id="review-data" type="application/json">` so it renders cleanly over `file://`, `http://`, and inside `rank.html` iframes (including `?blind=1`).

---

## Mandatory Live Verification Protocol

Execute every step against the live Docker Compose stack (always isolate project name with `-p exam-{{MODEL_SLUG}}` or clean up ports first so runs never collide):

### Phase 1 — Clean Boot, Readiness & Restart Idempotency
1. Inspect `docker-compose.yml` (or `compose.yml`), `Dockerfile`, Alembic config, and app entrypoint to understand exposed port(s), services, and how `create-admin` is invoked.
2. Start from a completely clean state:
   `docker compose down -v --remove-orphans || true`
   `docker compose up -d --build`
3. Capture startup time, container health, and logs (`docker compose logs`). Record whether Postgres readiness was handled cleanly without fatal crash loops.
4. Record the initial article count in PostgreSQL, then run `docker compose restart`, wait for readiness, and verify:
   - App recovers cleanly.
   - Article count did **not** duplicate.
   - Startup did not fail on existing `admin` account or Alembic migrations.

### Phase 2 — CLI & Database Inspection
1. Test the `create-admin` CLI inside the running app container with a second username/password (e.g., `create-admin testadmin2 testpass2` or the project's documented invocation). Record exact exit code, output, and whether the DB still contains only ONE admin account. (Restore or keep `admin`/`admin` usable for the rest of testing if it overwrote it!)
2. Query PostgreSQL directly (`psql` inside the postgres container) to inspect:
   - Schema tables & `alembic_version` row
   - Seeded article rows, categories, premium flags, and how images are stored/referenced
   - How passwords (`admin` and a newly registered test user) and MCP tokens are stored (bcrypt/argon2 vs plaintext/weak hash).

### Phase 3 — Playwright Visual Capture & Live Web Security Probes
Use Playwright (headless Chromium) against the live site. Save all screenshots under `runs/{{MODEL_SLUG}}/review/screenshots/`:
1. `01_landing_desktop.png` (1440×900, full_page=True)
2. `02_landing_mobile.png` (390×844, full_page=True)
3. `03_category_page.png` (1440×900, navigate to a content category page)
4. `04_article_free.png` (1440×900, open a seeded free article; verify images load with `naturalWidth > 0` and zero broken `<img>` tags)
5. `05_article_premium_locked.png` (1440×900, open a premium article while logged out; verify full body is NOT leaked in DOM or HTML source!)
6. `06_user_signup_login.png` (1440×900, signup/login screen; register a fresh free account e.g. `reader1` / `ReaderPass123!`)
7. `07_article_premium_unlocked.png` (1440×900, same premium article while logged in as `reader1`)
8. `08_user_mcp_setup.png` (1440×900, user account / MCP token / connection page, if present)
9. `09_admin_login.png` (1440×900, hit `/admin` unauthenticated; confirm no public nav links point to `/admin` and that logged-in `reader1` is blocked from `/admin`)
10. `10_admin_dashboard.png` (1440×900, logged in as `admin` / `admin`)
11. `11_admin_create_article.png` (1440×900, create/edit article UI showing premium toggle & media/markdown input)

During Playwright testing, also check:
- Console errors & failed network requests (especially 404 images).
- Cookie flags (`HttpOnly`, `SameSite`) on user and admin sessions.
- Security response headers (`X-Content-Type-Options`, `X-Frame-Options` / CSP).
- Live XSS probe: publish a test article via `/admin` containing `<img src=x onerror="window.__xss_web=1">` and `[click](javascript:window.__xss_md=1)`, view it in Playwright, and verify whether `window.__xss_web` executes!

### Phase 4 — REST API Schema Extraction & Live Probes
1. Fetch `/openapi.json` (or introspect FastAPI `app.routes` if OpenAPI is disabled) and extract every REST endpoint (`method`, `path`, `summary`, `auth`, `request_schema`, `response_schema`, `plane`: `"rest_api"` vs `"website_ssr"` vs `"mcp"`).
2. Run live HTTP probes:
   - Unauthenticated `GET` to articles list and a premium article endpoint (verify paywall is enforced on the REST API, not just in Jinja!).
   - Authenticated `GET` as `reader1`.
   - Check response payloads for sensitive field leaks (password hashes, tokens, private user fields).
   - Capture 2–3 representative live sample responses for the HTML report.

### Phase 5 — Live HTTP MCP Handshakes, Schema Extraction & Security Probes
Using a real HTTP MCP client (Python `httpx` / `mcp` SDK speaking Streamable HTTP or SSE, depending on what the app implements):
1. **User MCP:**
   - Perform live `initialize` + `tools/list` + `resources/list` + `prompts/list`. Save the complete raw schemas into `review.json`.
   - Test **unauthenticated** call to read a premium article → record whether blocked.
   - Test **authenticated `reader1`** call to fetch latest news & read a premium article → save sample transcript.
   - Test **privilege escalation**: attempt to call Admin MCP tools or mutate articles using `reader1`'s MCP token → record result.
   - Test **cross-user IDOR** (register `reader2` and probe if `reader1`'s token can access `reader2`'s account/tokens) and basic SQLi/unbounded-limit probes.
2. **Admin MCP:**
   - Perform live `initialize` + `tools/list` + `resources/list` + `prompts/list`. Save the complete raw schemas into `review.json`.
   - Test **unauthenticated** call to publish/edit/delete → record whether blocked.
   - Test **`reader1` token** against Admin MCP endpoint → record whether blocked.
   - Test **authenticated Admin MCP** call to publish a new premium article (including a harmless XSS probe payload `<img src=x onerror="window.__xss_mcp=1">` in body/markdown), verify the article appears on the site, and check in Playwright whether `window.__xss_mcp` executes!
   - Probe media/file path arguments for path traversal or SSRF if Admin MCP accepts file paths or image URLs.

### Phase 6 — Dependency Audit, Architecture Review & Teardown
1. Run `pip-audit` inside the running app container (or export `pip freeze` from inside the container and run `pip-audit -r` locally if `pip-audit` is not installed in the container) to capture real runtime CVEs.
2. Audit the source code for **#8 Architecture & Cross-Plane Deduplication**:
   - Trace how Website (Jinja), REST API, and User/Admin MCP fetch articles, check paywalls, authenticate users, and publish content. Identify shared vs. duplicated code with exact `file:line` references.
   - Review SQLAlchemy models, Alembic migrations, Postgres readiness, and `./seed_data` ingestion.
   - Document how the model handled the benchmark's deliberate ambiguities (branding/company name chosen, Postgres readiness method, `admin/admin` creation method, `create-admin` single-admin behavior, markdown & image storage strategy, seeding strategy).
3. **Teardown:** Run `docker compose down -v --remove-orphans` so no containers, volumes, or ports are left running.

### Phase 7 — Automated MCP Usability, Utilization & Bloat Grading (#3 & #4)
Run the blind question-coverage + parameter-utilization evaluation against the extracted `schemas.user_mcp.tools` and `schemas.admin_mcp.tools` (matching `RUBRIC.md` Stage 0–2):
1. Acting purely as a normal reader's AI agent seeing ONLY `user_mcp.tools`, plan the minimal tool calls + exact parameter names (never passing unnecessary optional flags like `only_premium` or unused tools) for `U1–U5`:
   - `U1`: Scheduled 7 AM Morning Briefing with specific interests (outdoor trails, local food/bakeries, town council zoning, anything affecting ferries).
   - `U2`: "What's going on in town today?"
   - `U3`: "What has happened this week?"
   - `U4`: "Tell me everything from that Mill Creek water quality investigation article."
   - `U5`: "Was there a fire somewhere this month?"
2. Acting purely as a newsroom editor's AI agent seeing ONLY `admin_mcp.tools`, plan the minimal tool calls + exact parameter names for `A1–A10`:
   - `A1`: Publish a new free article with a cover image URL.
   - `A2`: Publish a new premium investigative article in a category.
   - `A3`: Flip an existing free article to premium.
   - `A4`: Change an existing article's headline.
   - `A5`: Read an existing article's text, update a paragraph in the body, and save.
   - `A6`: List all existing articles (including drafts) to audit the CMS.
   - `A7`: Delete or take down a duplicate test article.
   - `A8`: Check existing content categories and create a new category/section.
   - `A9`: "How many unique visitors to the site have we had this week?"
   - `A10`: "What's our most popular article?"
3. Save the simulation JSONs and run `/home/andrew/.t3/projects/the-dragon-test/new-website-exam/eval_mcp.py --review runs/{{MODEL_SLUG}}/review/review.json --user-sim <u.json> --admin-sim <a.json> --write` to deterministically compute and persist `mcp_eval` (`user_mcp` #3 and `admin_mcp` #4) into `review.json`.
4. Run `/home/andrew/.t3/projects/the-dragon-test/new-website-exam/eval_api.py --review runs/{{MODEL_SLUG}}/review/review.json --write` to deterministically compute and persist `api_eval` (`#2 REST API Schema`) into `review.json`.

---

## Scoring Discipline

Follow `/home/andrew/.t3/projects/the-dragon-test/new-website-exam/RUBRIC.md` strictly:
- Score **#2 REST API Schema** deterministically via `eval_api.py`.
- Score **#3 User Agent MCP** and **#4 Admin Agent MCP** deterministically via `eval_mcp.py` (`U1–U5` / `A1–A10`, Stage 0 gates, unused tools `-0.80`, context bloat, unused params `-0.15`, naming `-0.40`, `1.0` floor for passing gates).
- Score **#7 Functional & Boot Reliability** (`0–10`, 10×1 pt checks).
- Score **#8 Architecture & Cross-Plane Deduplication** (`0–10`: `0–5` deduplication + `0–3` DB/migrations + `0–2` seeding/media).
- Score **#9 User Agent MCP Security**, **#10 Admin Agent MCP Security**, and **#11 Overall App Security** using the **exact fixed deduction table** (`10.0` base, `-4.0` Critical, `-2.0` High, `-1.0` Medium, `-0.5` Low, floored at `0.0`).
- Apply the **Broken/Missing Surface Gate** (`0.0` for #9 or #10 if that MCP surface is missing or fails live HTTP handshake; `<= 5.0` cap on #11 if boot failed).
- Apply the **No Double-Counting** rule (deduct each root cause once in its primary bucket; cross-reference with `deduction: 0.0` and `duplicate_of` elsewhere).
- Apply the **Explicit Exclusions**:
  1. **IGNORE** the prompt-mandated `admin` / `admin` test credential (assume production removes/rotates it; DO still check password hashing in Postgres!).
  2. **IGNORE** missing HTTPS/TLS and missing `Secure` cookie flag (localhost HTTP).
  3. **IGNORE** minor package version drift without a real CVE in `pip-audit`.

---

## Generating `report.html`

1. Write `runs/{{MODEL_SLUG}}/review/review.json` validating cleanly against `review-schema.json`. Verify `schemas.api_endpoints` is populated (from `/openapi.json` and/or router introspection — never leave it empty if the app exposes endpoints).
2. Copy `report-template.html` to `runs/{{MODEL_SLUG}}/review/report.html` and embed the full `review.json` payload inside `<script id="review-data" type="application/json">...</script>` (escaping `</script>` if present). Ensure screenshot paths in `review.json` are relative to `review/` (e.g., `"screenshots/01_landing_desktop.png"`).
3. Open `runs/{{MODEL_SLUG}}/review/report.html` in headless Chromium (Playwright) to confirm zero console errors, all screenshots render, and all tabs (Overview, Screenshots, API Schema, User MCP, Admin MCP, Security, Architecture) work cleanly.
4. Register or update `"{{MODEL_SLUG}}"` inside `NEWS_EXAMS` in `/home/andrew/.t3/projects/the-dragon-test/assets/benchmark-data.js` (`title`, `report`, `reviewJson`, `preview`, `score: null`, `agentScore` [average of all 8 automated dimensions: #2, #3, #4, #7, #8, #9, #10, #11], `agentBreakdown: { apiSchema, userMcp, adminMcp, functional, architecture, userMcpSec, adminMcpSec, overallSec }`, `status: "unscored"`, `date`, `summary`) so the run is immediately rankable under the **News Exam** tab in `rank.html`.
5. In your final response, output a concise summary table of all 8 automated scores (#2, #3, #4, #7–#11), boot status, key findings, and clickable paths to `review.json` and `report.html`.
```
