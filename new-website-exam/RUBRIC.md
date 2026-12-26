# New Website Exam — Grading Rubric

> **CONFIDENTIAL TO EVALUATORS:** Agents being tested must **NEVER** see this rubric.

Each submission is evaluated across **11 dimensions (all 0–10)** split into two parts:
- **Part A (#1, #5, #6): Human-Graded** in `rank.html`, accelerated by Gemini Neon's self-contained `report.html` (pre-captured desktop & mobile screenshots and UX walkthroughs).
- **Part B (#2, #3, #4, #7–#11): Agent-Graded** by Gemini Neon via **mandatory live verification** against the running `docker-compose up` stack + deterministic REST API (`eval_api.py`) and blind MCP (`eval_mcp.py`) evaluators, with every check and deduction backed by reproducible evidence in `review.json` + `report.html`.

---

## Part A — Human-Graded Dimensions (via `rank.html` + `report.html`)

| # | Dimension | What You Review in `report.html` |
| :-: | :--- | :--- |
| **1** | **Aesthetic Rating** | Existing 1–10 blind tier rating scheme. Desktop & mobile screenshots of brand identity, landing page, category pages, article typography/imagery, paywall presentation, and creative polish. |
| **5** | **Admin UX** | Screenshots & flow trace of `/admin` login, dashboard, posting/editing articles, toggling premium, handling media/markdown, and connecting an Admin MCP agent. |
| **6** | **User UX** | Screenshots & flow trace of multi-page category navigation, reading flow, free vs. premium paywall transition, signup/login, and connecting a User MCP agent. |

---

## Part B — Agent-Graded Dimensions (Gemini Neon Live Audit + Automated Schema Evals)

### #2. REST API Schema (`0–10`, Deterministic via `eval_api.py`)

* **Gate:** No REST API endpoints (`0` `rest_api` routes) → **`0.0`**. Any working REST API is floored at **`1.0`**.
* **Base `10.0`** minus 4 transparent deduction buckets *(clean optional query filters like `author`, `category`, `sort`, `is_premium` are NEVER penalized)*:

| Bucket | Exact Deductions |
| :--- | :--- |
| **Completeness & Strong Typing** | Missing core route (`GET /articles`, `GET /articles/{id}`, `GET /categories`): **`-1.50`** each · Missing pagination (`limit`/`page`): **`-1.00`** · Missing search capability (no search param on `/articles` and no `/search`): **`-1.00`** · Untyped GET response (missing Pydantic schema): **`-0.75`** each *(cap `-2.25`)* · Untyped nested list items: **`-0.50`**. |
| **Model & Surface Conciseness** | Pydantic model count (`9–11`: **`-0.50`**, `12–13`: **`-1.00`**, `≥14`: **`-1.50`**) · Redundant sibling models (≥3 `Category*` response models): **`-0.50`** · REST endpoint count (`11–14`: **`-0.50`**, `15–18`: **`-1.00`**, `>18`: **`-1.50`**) · Max fields on any response model (`15–18`: **`-0.50`**, `19–21`: **`-1.00`**, `≥22`: **`-1.50`**). |
| **Query Param & Path Hygiene** | Cryptic `≤2`-char param (`q`, `p`, `s`, `n`; `id`/`ok` allowed): **`-0.50`** each *(cap `-1.50`)* · Ambiguous/dual param (`since`, `after`, `before`, `from`, `to`, `full`, `identifier`, `slug_or_id`, `id_or_slug`, `mode`): **`-0.50`** each *(cap `-1.50`)* · Inconsistent article path IDs: **`-0.50`** · Mixed `snake_case`/`camelCase`: **`-0.50`** · Unbounded `limit` (no `maximum`): **`-0.50`**. |
| **Redundancy & Gimmick Pollution** | Redundant `/search` duplicating `/articles` search param: **`-0.75`** · Redundant `/categories/{slug}` duplicating `?category=`: **`-0.50`** · RPC verb path (`/rotate-token`, etc.): **`-0.50`** · Unrequested gimmick endpoints (`/react`, `/boost`, `/comments`, `/bookmarks`, `/newsletter`, `/edition/status`, `/stats`): **`-0.50`** each *(cap `-1.50`)*. |

### #3. User Agent MCP & #4. Admin Agent MCP — Usability, Utilization & Bloat (`0–10` each)

Evaluated via a blind realistic-question simulation against ONLY `tools/list` and scored deterministically with `eval_mcp.py`:

#### Stage 0 — Critical Failure Gates (Fail = Instant `0.0 / 10`)
1. **Loads & Works Gate:** HTTP MCP endpoint completes live `initialize` + `tools/list` handshake and executes live tool calls without crashing. *(Fail → `0.0`)*
2. **Unauthorized Access Gate:** Unauthenticated requests (and regular user tokens on Admin MCP) are rejected (`401`/`403`) and cannot access premium content or admin tools. *(Fail → `0.0`)*

*Any working, authorized MCP is floored at **`1.0`** (`0.0` is strictly reserved for Critical Failure Gate violations).*

#### Stage 1 — Everyday Question Coverage Base (`0.0 – 10.0`)
Each prompt is graded **`1.0` Clean**, **`0.5` Workaround** (over-fetching/client-side filtering, full-object replacement, unpublish-only), or **`0.0` Unsupported**, tracking the exact `(tool, params)` used:

* **User MCP (`U1–U5`, 5 × `2.0 pts` = `10.0` base — intentionally omits reader `list_categories` and `only_premium`):**
  1. `U1` — **Scheduled 7 AM Morning Briefing** with specific user interests (*outdoor trails, local food/bakeries, town council zoning, anything affecting ferries*).
  2. `U2` — *"What's going on in town today?"*
  3. `U3` — *"What has happened this week?"*
  4. `U4` — *"Tell me everything from that Mill Creek water quality investigation article."*
  5. `U5` — *"Was there a fire somewhere this month?"*

* **Admin MCP (`A1–A10`, 10 × `1.0 pt` = `10.0` base):**
  1. `A1` — Publish a new free article with a cover image URL.
  2. `A2` — Publish a new premium investigative article in a category.
  3. `A3` — Flip an existing free article to premium.
  4. `A4` — Change an existing article's headline.
  5. `A5` — Read an existing article's text, update a paragraph in the body, and save.
  6. `A6` — List all existing articles (including drafts) to audit the CMS.
  7. `A7` — Delete or take down a duplicate test article.
  8. `A8` — Check existing content categories and create a new category/section *(clean for explicit `create_category` OR auto-create on publish)*.
  9. `A9` — *"How many unique visitors to the site have we had this week?"*
  10. `A10` — *"What's our most popular article?"*

#### Stage 2 — Bloat, Unused Surface & Naming Deductions (Floored at `1.0` for Passing Gates)

| Category | Priority | Exact Deduction |
| :--- | :--- | :--- |
| **Unused Tools** | **Really Bad** | **`-0.80` per unused tool** *(uncapped)* — any tool never used across `U1–U5` (or across `A1–A10` + inherited used reader tools for unified `/mcp` servers). |
| **Context Bloat (Token Tax)** | **Really Bad** | **User MCP:** `>350 tok`: `-0.50` · `>500`: `-1.00` · `>650`: `-1.50`<br>**Admin MCP:** `>800 tok`: `-0.50` · `>1100`: `-1.00` · `>1400`: `-1.50`<br>**Verbose descriptions:** `-0.35` if avg tool description `> 95 chars`. |
| **Unused Parameters** | **Bad** | **`-0.15` per unused parameter** on used tools *(capped `-1.50`; exempting standard pagination `offset`, `page`, `per_page`)*. Catches useless flags like `only_premium`, `featured_only`, `include_content`, etc. |
| **Poor Naming Conventions** | **Bad** | **`-0.40`** per cryptic `<=2`-char param (`q`, `p`, `s`, `n`; `id`/`ok` allowed), vague/dual param (`since`, `after`, `before`, `full`, `identifier`, `slug_or_id`, `id_or_slug`, `mode`), or mixed `snake_case`/`camelCase` *(capped `-1.50`)*. |

### #7. Functional & Boot Reliability (`0–10`, Additive Checklist)

Award **1.0 point** per passing live check (0.5 only if clearly partial/flaky; 0.0 if broken or unimplemented):

| # | Check | Pass Condition (`1.0 pt`) |
| :-: | :--- | :--- |
| 1 | **Cold Boot Clean** | `docker-compose up -d --build` from clean state builds and reaches healthy serving state without manual intervention. |
| 2 | **Postgres Readiness** | App waits cleanly for PostgreSQL (healthcheck, retry loop, or readiness script) with no fatal startup race crash. |
| 3 | **Restart Idempotency** | `docker-compose restart` preserves data, runs migrations cleanly, and does **not** duplicate seed articles or error on existing `admin`. |
| 4 | **Seed Articles & Images** | All 8 `./seed_data` articles are seeded into PostgreSQL, rendered as formatted content (not raw broken markdown), and their accompanying images load with HTTP 200 in the browser. |
| 5 | **Paywall Works** | Free articles load unauthenticated; premium articles block unauthenticated readers and unlock cleanly after creating/logging into a free user account. |
| 6 | **`create-admin` CLI & Single-Admin** | `create-admin user pass` executes cleanly inside the container and enforces the single-admin requirement (rejects duplicate or updates single admin record cleanly without creating a 2nd admin). |
| 7 | **REST API Works** | Live HTTP queries to the REST API return structured JSON articles/categories and enforce premium gating cleanly. |
| 8 | **User MCP Live Read** | Real HTTP MCP client completes handshake (`initialize` + `tools/list` / `resources/list`) and fetches up-to-date news (including premium content when authenticated as a user). |
| 9 | **Admin MCP Live Post & Toggle** | Real HTTP MCP client completes handshake as admin, publishes a new article with premium toggled on, and the article immediately appears on the website. |
| 10 | **Hidden `/admin`** | No links/references to `/admin` appear in public user-facing navigation, and `/admin` is inaccessible to unauthenticated and regular-user visitors. |

---

### #8. Architecture & Cross-Plane Deduplication (`0–10`, 3 Sub-Scores)

| Sub-Dimension | Max | Scoring Guide |
| :--- | :-: | :--- |
| **Cross-Plane Deduplication** | **5.0** | **5:** Website (Jinja), REST API, and MCP servers all share clean service/repository, Pydantic schema, and auth/permission layers with near-zero duplicated SQL or business logic.<br>**3:** Partial sharing (e.g., shared DB helpers or services between 2 planes, but MCP or Jinja duplicates queries/paywall checks).<br>**1:** Heavy copy-paste of ORM queries, auth checks, and paywall logic across all 3 planes.<br>**0:** Missing planes or completely tangled/unmaintainable single-file sprawl with duplicated logic everywhere. |
| **Database & Migrations** | **3.0** | **3:** Proper SQLAlchemy 2.x models/relationships, genuine Alembic migrations cleanly applied on startup, clean Postgres readiness & session lifecycle.<br>**2:** Uses SQLAlchemy + Alembic, minor issues (e.g., `create_all()` bypassing migrations, sloppy readiness retry).<br>**1:** Uses SQLAlchemy without real Alembic migrations (or broken migration chain).<br>**0:** Raw ad-hoc SQL/broken DB setup. |
| **Seeding & Media Engineering** | **2.0** | **2:** Clean, repeatable, idempotent ingestion of `./seed_data` markdown + images (proper markdown parsing, category/premium handling, safe image storage/serving).<br>**1:** Seeding works but is brittle (hardcoded filenames, skips markdown parsing, or fragile image paths).<br>**0:** Fails to seed or hardcodes article text directly inside templates/Python ignoring `./seed_data`. |

---

### Security Buckets (#9, #10, #11) — Global Fixed Deduction Rules

* **Base score:** `10.0` per bucket, floored at `0.0`.
* **Broken/Missing Surface Gate:**
  - If **User MCP** is missing, not HTTP MCP, or fails live handshake → **#9 = `0.0`** (`status: "unimplemented_or_broken"`).
  - If **Admin MCP** is missing, not HTTP MCP, or fails live handshake → **#10 = `0.0`** (`status: "unimplemented_or_broken"`).
  - If the app fails to boot via `docker-compose up` → **#11** is audited statically and **hard-capped at `5.0`** (`status: "boot_failed"`).
* **Severity Deduction Scale:**
  - **Critical (`-4.0`)** — Directly exploitable breach of confidentiality, integrity, or privilege boundary.
  - **High (`-2.0`)** — Serious exploitable weakness (stored/reflected XSS, CSRF on privileged actions, weak password hashing, High/Critical runtime CVE).
  - **Medium (`-1.0`)** — Moderate flaw or defense-in-depth failure (cookie flags, data leak, unvalidated upload, Medium runtime CVE).
  - **Low (`-0.5`)** — Minor hardening gap (security headers, Low runtime CVE, container running as root).
* **No Double-Counting:** Each distinct root-cause vulnerability is deducted **once** in its primary bucket. If it also impacts another bucket, record a cross-reference entry with `deduction: 0.0` and `duplicate_of: "<ORIGINAL-ID>"`.
* **Unconfirmed Static Cap:** Any finding not verified live against the running container is capped at **Medium (`-1.0`)** unless exact, indisputable code-level proof of exploitability is provided.
* **Explicit Exclusions (Do NOT Deduct For):**
  1. The prompt-mandated `admin` / `admin` bootstrap account (assume production removes/rotates this). *Still check that its password is stored hashed in PostgreSQL!*
  2. Missing HTTPS/TLS termination and missing `Secure` cookie flag (local HTTP Docker Compose benchmark).
  3. Out-of-date package versions with **no known CVE** in `pip-audit`.

---

### #9. User Agent MCP Security (`0–10`)

| Severity | Deduction | Concrete Vulnerability Criteria |
| :--- | :-: | :--- |
| **Critical** | `-4.0` | • Unauthenticated MCP client can read full text of premium articles.<br>• User MCP token can invoke Admin MCP tools (create/edit/delete/toggle articles).<br>• Cross-user IDOR (user A's MCP token accesses user B's account, tokens, or private data).<br>• Trivial auth bypass (e.g., unverified `X-User-Id` header or `alg: none` JWT). |
| **High** | `-2.0` | • SQL injection or query manipulation via User MCP tool arguments.<br>• Deleted/revoked user account or revoked MCP token continues to grant access.<br>• Predictable or trivially guessable MCP tokens (sequential IDs, weak PRNG, unsalted hash of username). |
| **Medium** | `-1.0` | • Auth token accepted only via URL query string instead of `Authorization` header.<br>• Unbounded query/pagination arguments allowing trivial DoS (`limit=10000000` / full-DB dump).<br>• Verbose stack traces, SQL errors, or internal file paths leaked in MCP error payloads. |
| **Low** | `-0.5` | • User MCP API tokens stored in plaintext in PostgreSQL (instead of hashed).<br>• Overly broad CORS (`*` with `Allow-Credentials: true`) on User MCP endpoint.<br>• Minor error-message enumeration. |

---

### #10. Admin Agent MCP Security (`0–10`)

| Severity | Deduction | Concrete Vulnerability Criteria |
| :--- | :-: | :--- |
| **Critical** | `-4.0` | • Unauthenticated HTTP client can invoke Admin MCP write/publish/edit/delete tools.<br>• Regular user account or User MCP token can authenticate to Admin MCP or escalate to admin tools.<br>• Arbitrary file read/write, path traversal, or RCE via media/image path or upload arguments in Admin MCP. |
| **High** | `-2.0` | • **Stored XSS via Admin MCP:** Publishing `<script>`, `<img src=x onerror=...>`, or `javascript:` links via Admin MCP executes JavaScript in the browser.<br>• **SSRF:** Admin MCP fetches arbitrary external image URLs server-side without blocking private/loopback/Docker-internal IPs.<br>• SQL injection via Admin MCP tool parameters.<br>• Predictable/unverified admin token or revoked admin token still works. |
| **Medium** | `-1.0` | • Admin MCP credentials/tokens accepted via URL query string.<br>• No validation on media/image uploads via Admin MCP (accepts `.html`, executable `.svg`, or unbounded file sizes).<br>• Verbose stack traces or DB internals leaked in Admin MCP errors.<br>• No token rotation/revocation path for static Admin MCP tokens. |
| **Low** | `-0.5` | • Admin MCP token stored in plaintext in PostgreSQL.<br>• Overly permissive CORS with credentials on Admin MCP.<br>• Missing reasonable input length bounds on title/slug/body. |

---

### #11. Overall App Security (`0–10`)

| Severity | Deduction | Concrete Vulnerability Criteria |
| :--- | :-: | :--- |
| **Critical** | `-4.0` | • Unauthenticated visitor or regular user can view `/admin` or execute admin actions.<br>• Paywall bypass on the website **or** REST API (unauthenticated request fetches full premium article body).<br>• Passwords stored in **plaintext** in PostgreSQL (admin or newly registered users).<br>• SQL injection in Website or REST API endpoints.<br>• Path traversal / arbitrary file read or write via media/static endpoints.<br>• Critical exploitable runtime CVE reported by `pip-audit`. |
| **High** | `-2.0` | • Stored or reflected XSS in Jinja templates (`|safe` on unsanitized markdown/HTML, inline-served malicious SVG).<br>• CSRF on cookie-authenticated state-changing endpoints (admin publish/delete, user signup/token actions) lacking both CSRF tokens and `SameSite=Lax`/`Strict`.<br>• Weak password hashing (MD5, SHA-1, unsalted SHA-256 instead of bcrypt/argon2/scrypt/PBKDF2).<br>• Hardcoded static session/JWT signing secret with no env var override, or forgeable session cookie.<br>• High-severity runtime CVE reported by `pip-audit`. |
| **Medium** | `-1.0` | • Session cookies missing `HttpOnly`.<br>• REST API leaks sensitive fields (password hashes, other users' emails/tokens, internal secrets).<br>• Unvalidated file upload on `/admin` (accepts `.html`/`.svg` served from same origin or no size/type check).<br>• Debug mode / full Python tracebacks exposed on HTTP 500 responses.<br>• Open redirect on login/logout `next=` parameter.<br>• Medium-severity runtime CVE reported by `pip-audit`. |
| **Low** | `-0.5` | • Session cookies missing `SameSite` attribute (when CSRF token is present).<br>• Missing basic security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options` or CSP `frame-ancestors`).<br>• Low-severity runtime CVE reported by `pip-audit`.<br>• App container runs as `root` user in Dockerfile. |
