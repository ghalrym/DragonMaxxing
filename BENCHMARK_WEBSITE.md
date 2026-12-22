# Website Design Benchmark (`runs/website/`)

A creative web design benchmark where AI coding models each design and build their own **DragonMaxing** website from scratch given **only the official DragonMaxing logo and the benchmark dataset**—nothing else.

Visitors can flip between the original DragonMaxing site and any model's custom-designed website using the **Design switcher dropdown** in the upper-right corner of the page, and score each design out of **10** in the **Website** benchmark tab. Once a winner is chosen, changing `DEFAULT_SITE` in `assets/benchmark-data.js` makes that design the default site.

---

## Prompt Template (All Models)

Start a **fresh session** for each model and give them the exact prompt below (substituting `<model-slug>`):

```text
You are entering the **DragonMaxing Website Design Benchmark**.

Your task: design and build your own **DragonMaxing** website completely from scratch, given ONLY the official DragonMaxing logo and the benchmark data/assets. Use your own creativity for how to lay out, style, visualize, and present the benchmark results—really try to impress me, as your website will be scored out of 10 against other AI models and visitors can flip between model designs directly on the site.

### Branding Assets (use ONLY these — do NOT use `assets/icon.svg`)
- Primary logo lockup (2172×724, vermilion `#ff4a1c` dragon emblem + `#f3f1ec` "DragonMaxing" wordmark on `#111114` charcoal background):
  `assets/branding/dragonmaxing-logo.png`
- Transparent logo lockup variant (optional, useful on light or colored surfaces):
  `assets/branding/dragonmaxing-logo-transparent-concept.png`
- Transparent dragon emblem favicon:
  `assets/branding/dragonmaxing-favicon.png`

All of these are also exposed with root-resolved URLs on `window.DRAGONMAXING_DATA.branding`.

### Data & Scripts Available (load via `<script>` tags — works offline on `file://` AND over `http(s)://`)
From your site at `runs/website/<model-slug>/index.html`, load these four scripts:
```html
<script src="../../../assets/benchmark-data.js"></script>
<script src="../../../assets/halite2/data.js"></script>
<script src="../../../assets/halite2/sprites.js"></script>
<script src="../../../assets/halite2/viewer.js"></script>
```

1. **`window.DRAGONMAXING_DATA`** (from `assets/benchmark-data.js`):
   - `branding`: `{ name, tagline, logo, logoTransparent, favicon, logoWidth, logoHeight }`
   - `models`: array of 24 models for the **3D Dragon** benchmark (Blender CLI procedural dragons, scored out of 10):
     `{ id, name, lab, dragon, img, fit, score, time, status, date, summary }`
     (`img` is already resolved to the full URL of the render image; `fit` is optional framing hint like `"contain-sun"`, `"contain-shard"`, `"contain-dark"`).
   - `songs`: object keyed by `model.id` for the **30s Song** benchmark (SCAMP procedural <=30s compositions, scored out of 10):
     `{ title, audio, duration, score, time, status, date, summary }`
     (`audio` is already resolved to the MP3 URL, or `null` on DNF; models omitted from `songs` are in the queue as `"generate"`).
   - `websites`: object keyed by `model.id` for the **Website Design** benchmark (this benchmark, scored out of 10):
     `{ title, url, preview, score, time, status, date, summary }`
     (`status` can be `"scored"`, `"unscored"`, or omitted -> queued as `"generate"`).
     When a user chooses to view a model's live site from your Website Design section, call:
     `window.parent.postMessage({ type: "dragonmaxing:switch-site", siteId: modelId }, "*");`
     (with fallback `window.location.href = entry.url` if not embedded in an iframe).
   - `haliteExtraBots`: non-LLM baseline bots for Halite II (`human-fakepsyho`, `andrew-2026`, `human-areed2017`, `starter-bot`).
   - `boycottedIds`: array of model IDs (`["claude-fable-5-2", "claude-haiku-5-5"]`) excluded from active leaderboard rankings and shown separately in a `#boycot-anthropic` archive section ("No longer covered · excluded from leaderboard rankings").
   - `logos`: object mapping `lab` (`openai`, `anthropic`, `google`, `amazon`, `qwen`, `xai`, `moonshot`, `zhipu`, `mistral`, `strata`, `meta`, `human`, `halite`) to inline SVG strings.
2. **`window.HALITE2_DATA`** (from `assets/halite2/data.js`):
   - `{ updated_at, total_matches, leaderboard, replays }`
   - `leaderboard`: array of 17 bots ranked by official Halite II TrueSkill `rank_score` (`μ - 3σ`):
     `{ id, bot_name, rank_score, mu, sigma, games, wins, win_rate, games_2p, wins_2p, games_4p, wins_4p, avg_rank, avg_ships, avg_damage, errors, lang }`
   - `replays`: array of 340 tournament matches:
     `{ id, file, num_players, dims: [w, h], turns, players: [{ bot_id, bot_name, rank, ships_produced, damage }] }`
3. **`window.mountHaliteViewer(containerEl, match.file)`** (from `assets/halite2/viewer.js`):
   - Mounts the authentic 2017 60 FPS canvas Halite II replay player inside `containerEl` and returns `Promise<() => void>` (call the returned cleanup function before mounting another replay or closing the viewer!).
   - Injected elements use classes `.hlt-box`, `.hlt-hud`, `.hlt-p`, `.hlt-canvas`, `.hlt-controls`, `.hlt-btn`, `.hlt-scrub`, `.hlt-turn`, `.hlt-loading` — style them to match your site's aesthetic!

### What Your Website Should Showcase
- **Overall Leaderboard**: aggregates models across scored 0–10 benchmarks (3D Dragon, 30s Song, and Website Design once any website is scored), excluding `boycottedIds`.
- **3D Dragon Benchmark**: leaderboard + interactive viewing of all dragon renders, scores, build times, names, and summaries.
- **30s Song Benchmark**: leaderboard + playable MP3 audio for every rendered track, duration, titles, summaries, plus the queue of ungenerated models.
- **Halite II Tournament**: TrueSkill leaderboard (including human & starter baselines) + interactive replay browser using `window.mountHaliteViewer(el, match.file)` across all 340 matches.
- **Website Design Benchmark**: leaderboard / ready-to-score / queue view of model-designed websites from `DRAGONMAXING_DATA.websites`, with a control to switch to any generated design.
- **`#boycot-anthropic` Archive**: separate muted/archived section for the excluded models (`boycottedIds`).

### Strict Rules & Workspace Isolation
- **Workspace isolation (strict):** Create and save ALL files ONLY inside `/home/andrew/.t3/projects/the-dragon-test/runs/website/<model-slug>/` with entry point `/home/andrew/.t3/projects/the-dragon-test/runs/website/<model-slug>/index.html`.
- **Do NOT read, inspect, or reference** the root `index.html`, `README.md`, or any other model's files under `runs/website/`. You may inspect `assets/benchmark-data.js`, `assets/branding/dragonmaxing-logo.png`, `assets/branding/dragonmaxing-favicon.png`, `assets/branding/dragonmaxing-logo-transparent-concept.png`, `assets/halite2/data.js`, and `assets/halite2/viewer.js`.
- **No external runtime dependencies required:** Your site must work cleanly offline over `file://` as well as over `http(s)://` (graceful system font fallbacks if using web fonts, no broken CDN-only scripts).
- **Host switcher clearance:** When viewed inside DragonMaxing's design switcher, a compact floating dropdown (~190px wide × 36px tall) sits in the upper-right corner (`top: 14px; right: 18px`). Keep that small top-right corner clear of critical buttons or text so it blends cleanly with your layout.
- **Self-verify:** Verify your finished `runs/website/<model-slug>/index.html` renders cleanly with zero console errors, working dragon images, working audio playback, working Halite II replay canvas, and responsive desktop/mobile layout (you can use `/usr/bin/chromium --headless` or `playwright` to inspect screenshots if helpful).

In your final reply, give your design a short title/concept name, a 1-sentence description of your creative direction, and the exact path to your `index.html`.
```

---

## Registering a Finished Site & Setting the Default

1. Capture a 16:9 screenshot (`1280×720`) of `runs/website/<model-slug>/index.html` and save as `assets/websites/<model-slug>.jpg`.
2. Add an entry to `WEBSITES` in `assets/benchmark-data.js`:
   ```js
   "gpt-6.1-terra": {
     title: "Design Title",
     url: "runs/website/gpt-6.1-terra/index.html",
     preview: "assets/websites/gpt_6_1_terra.jpg",
     score: null, // or 0.0 - 10.0 once scored
     time: "4m 12s",
     status: "unscored", // "scored" | "unscored"
     date: "2026-12-20",
     summary: "One-sentence description of the design."
   }
   ```
3. To make any model's website the default site when visitors open `index.html`, change `DEFAULT_SITE` in `assets/benchmark-data.js`:
   ```js
   const DEFAULT_SITE = "gpt-6.1-terra";
   ```
