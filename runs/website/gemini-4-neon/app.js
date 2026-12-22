/* ==========================================================================
   DragonMaxing — THE PYRE INDEX
   Interactive Benchmark Application (Zero External Dependencies)
   Works offline on file:// and over http(s)://
   ========================================================================== */
(function () {
  "use strict";

  const DATA = window.DRAGONMAXING_DATA;
  const HALITE = window.HALITE2_DATA;

  if (!DATA || !Array.isArray(DATA.models)) {
    console.error("DRAGONMAXING_DATA missing.");
    return;
  }

  const SELF_SITE_ID = "gemini-4-neon";
  const PLAY_SVG = '<svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>';
  const PAUSE_SVG = '<svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor"><path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z"/></svg>';
  const HALITE_COLORS = ["#bd00db", "#63ceca", "#ffbe00", "#c5ec98"];

  const LAB_LABELS = {
    google: "Google",
    openai: "OpenAI",
    anthropic: "Anthropic",
    moonshot: "Moonshot",
    qwen: "Qwen",
    xai: "xAI",
    amazon: "Amazon",
    mistral: "Mistral",
    meta: "Meta",
    strata: "Strata",
    zhipu: "Zhipu",
    human: "Human",
    halite: "Halite"
  };

  const LAB_COLORS = {
    google: "#ff5a36",
    openai: "#57c7c2",
    anthropic: "#e6a93c",
    moonshot: "#c5a8ff",
    qwen: "#7ba7ff",
    xai: "#f3f1ec",
    amazon: "#f59e42",
    mistral: "#ff8c5a",
    meta: "#69b7ff",
    strata: "#a8b0be",
    zhipu: "#8bd4a8"
  };

  // --------------------------------------------------------------------------
  // Helpers & Data Indexing
  // --------------------------------------------------------------------------
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtScore(val, digits) {
    if (typeof val !== "number" || Number.isNaN(val)) return "—";
    if (typeof digits === "number") return val.toFixed(digits);
    return Number.isInteger(Math.round(val * 100) / 10) ? val.toFixed(1) : val.toFixed(2);
  }

  function parseTimeSec(str) {
    if (!str) return Infinity;
    const s = String(str).trim().toLowerCase();
    if (s.includes("+")) {
      const m = s.match(/(\d+)h/);
      return m ? Number(m[1]) * 3600 + 600 : 7200;
    }
    let total = 0;
    const h = s.match(/(\d+)\s*h/);
    const m = s.match(/(\d+)\s*m/);
    const sec = s.match(/(\d+)\s*s/);
    if (h) total += Number(h[1]) * 3600;
    if (m) total += Number(m[1]) * 60;
    if (sec) total += Number(sec[1]);
    return total > 0 ? total : Infinity;
  }

  function fmtClock(sec) {
    if (!Number.isFinite(sec) || sec < 0) return "0:00";
    const whole = Math.floor(sec);
    const m = Math.floor(whole / 60);
    const s = whole % 60;
    return `${m}:${String(s).padStart(2, "0")}`;
  }

  function labIconHtml(lab, extraClass = "") {
    const svg = (DATA.logos && DATA.logos[lab]) || "";
    return `<span class="lab-icon ${extraClass}" title="${esc(LAB_LABELS[lab] || lab)}">${svg}</span>`;
  }

  function isContainFit(fit) {
    return Boolean(fit && String(fit).startsWith("contain"));
  }

  // Build canonical indexes
  const boycottedSet = new Set(DATA.boycottedIds || []);
  const modelMap = new Map(DATA.models.map((m) => [m.id, m]));
  const extraBotMap = new Map((DATA.haliteExtraBots || []).map((b) => [b.id, b]));
  const activeModels = DATA.models.filter((m) => !boycottedSet.has(m.id));
  const boycottedModels = DATA.models.filter((m) => boycottedSet.has(m.id));

  const haliteLeaderboard = (HALITE && Array.isArray(HALITE.leaderboard)) ? HALITE.leaderboard : [];
  const haliteReplays = (HALITE && Array.isArray(HALITE.replays)) ? HALITE.replays : [];
  const haliteRankMap = new Map();
  haliteLeaderboard.forEach((b, i) => {
    haliteRankMap.set(b.id, { ...b, rank: i + 1 });
  });

  function resolveBotInfo(id, fallbackName) {
    const m = modelMap.get(id);
    if (m) return { id, name: m.name, lab: m.lab, isBaseline: false };
    const extra = extraBotMap.get(id);
    if (extra) return { id, name: extra.name, lab: extra.lab, isBaseline: true };
    return { id, name: fallbackName || id, lab: "halite", isBaseline: true };
  }

  // Determine whether any active website is scored (only then included in composite)
  const websitesMap = DATA.websites || {};
  const hasScoredWebsite = activeModels.some((m) => {
    const w = websitesMap[m.id];
    return w && w.status === "scored" && typeof w.score === "number";
  });

  // Compute unified active records for Overall Leaderboard
  const songsMap = DATA.songs || {};
  const compositeRecords = activeModels.map((m) => {
    const dragonScore = (m.status === "scored" && typeof m.score === "number") ? m.score : null;
    const song = songsMap[m.id] || null;
    const songScore = (song && song.status === "scored" && typeof song.score === "number") ? song.score : null;
    const website = websitesMap[m.id] || null;
    const webScore = (hasScoredWebsite && website && website.status === "scored" && typeof website.score === "number")
      ? website.score
      : null;

    const scores = [dragonScore, songScore, ...(hasScoredWebsite ? [webScore] : [])].filter((v) => v !== null);
    const totalPossible = hasScoredWebsite ? 3 : 2;
    const composite = scores.length ? scores.reduce((a, b) => a + b, 0) / scores.length : null;
    const halite = haliteRankMap.get(m.id) || null;

    return {
      model: m,
      dragonScore,
      song,
      songScore,
      website,
      webScore,
      composite,
      completedCount: scores.length,
      totalPossible,
      halite
    };
  });

  // Assign overall composite ranks (strictly by composite descending, tie-break by completedCount then dragonScore)
  const rankedOverall = [...compositeRecords].sort((a, b) => {
    const ac = a.composite == null ? -1 : a.composite;
    const bc = b.composite == null ? -1 : b.composite;
    if (bc !== ac) return bc - ac;
    if (b.completedCount !== a.completedCount) return b.completedCount - a.completedCount;
    return (b.dragonScore ?? -1) - (a.dragonScore ?? -1);
  });
  const overallRankMap = new Map(rankedOverall.map((r, i) => [r.model.id, i + 1]));

  // Ranked dragons (active only)
  const rankedDragons = [...activeModels].sort((a, b) => (b.score ?? -1) - (a.score ?? -1));
  const dragonRankMap = new Map(rankedDragons.map((m, i) => [m.id, i + 1]));

  // Ranked songs (active models present in SONGS)
  const scoredSongs = activeModels
    .filter((m) => songsMap[m.id])
    .map((m) => ({ model: m, song: songsMap[m.id] }))
    .sort((a, b) => (b.song.score ?? -1) - (a.song.score ?? -1));
  const songQueueModels = activeModels.filter((m) => !songsMap[m.id]);

  // --------------------------------------------------------------------------
  // Branding Sync (ensures root-resolved URLs from DRAGONMAXING_DATA.branding)
  // --------------------------------------------------------------------------
  if (DATA.branding) {
    const logoEl = $("#brand-logo");
    if (logoEl && (DATA.branding.logoTransparent || DATA.branding.logo)) {
      logoEl.src = DATA.branding.logoTransparent || DATA.branding.logo;
    }
    const fav = $('link[rel="icon"]');
    if (fav && DATA.branding.favicon) fav.href = DATA.branding.favicon;
    const footerEmblem = $(".footer-emblem");
    if (footerEmblem && DATA.branding.favicon) footerEmblem.src = DATA.branding.favicon;
  }

  // --------------------------------------------------------------------------
  // Navigation: Mobile Drawer & Scrollspy
  // --------------------------------------------------------------------------
  const mobileToggle = $("#mobile-nav-toggle");
  const mobileDrawer = $("#mobile-drawer");
  if (mobileToggle && mobileDrawer) {
    mobileToggle.addEventListener("click", () => {
      const open = mobileDrawer.hasAttribute("hidden");
      if (open) mobileDrawer.removeAttribute("hidden");
      else mobileDrawer.setAttribute("hidden", "");
      mobileToggle.setAttribute("aria-expanded", String(open));
    });
    $$(".mobile-nav-link", mobileDrawer).forEach((link) => {
      link.addEventListener("click", () => {
        mobileDrawer.setAttribute("hidden", "");
        mobileToggle.setAttribute("aria-expanded", "false");
      });
    });
  }

  const navLinks = $$(".main-nav .nav-link");
  const observedSections = navLinks
    .map((a) => document.getElementById(a.dataset.section))
    .filter(Boolean);

  if ("IntersectionObserver" in window && observedSections.length) {
    const spy = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((e) => e.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
        if (!visible) return;
        navLinks.forEach((a) => {
          a.classList.toggle("active", a.dataset.section === visible.target.id);
        });
      },
      { rootMargin: "-20% 0px -60% 0px", threshold: [0.05, 0.25, 0.5] }
    );
    observedSections.forEach((sec) => spy.observe(sec));
  }

  // --------------------------------------------------------------------------
  // HERO: KPIs, Reigning Champions, and Top-5 Interactive Dragon Stage
  // --------------------------------------------------------------------------
  function renderHero() {
    const playableSongs = scoredSongs.filter((s) => Boolean(s.song.audio));
    const builtWebsitesCount = activeModels.filter((m) => Boolean(websitesMap[m.id])).length;

    $("#hero-kpis").innerHTML = `
      <div class="kpi-tile">
        <div class="kpi-val">${activeModels.length}</div>
        <div class="kpi-lbl">Active Models</div>
      </div>
      <div class="kpi-tile">
        <div class="kpi-val">${playableSongs.length}</div>
        <div class="kpi-lbl">SCAMP Tracks</div>
      </div>
      <div class="kpi-tile">
        <div class="kpi-val">${HALITE ? HALITE.total_matches : 0}</div>
        <div class="kpi-lbl">Halite Matches</div>
      </div>
      <div class="kpi-tile">
        <div class="kpi-val">${builtWebsitesCount}</div>
        <div class="kpi-lbl">Live Websites</div>
      </div>
    `;

    const topOverall = rankedOverall[0];
    const topDragon = rankedDragons[0];
    const topSong = scoredSongs[0];
    const topHaliteAI = haliteLeaderboard.find((b) => !resolveBotInfo(b.id, b.bot_name).isBaseline) || haliteLeaderboard[0];
    const topHaliteAIInfo = topHaliteAI ? resolveBotInfo(topHaliteAI.id, topHaliteAI.bot_name) : null;

    $("#hero-champions").innerHTML = `
      <button type="button" class="champ-card" data-champ="overall">
        <div class="champ-left">
          <div class="champ-event c-overall">OVERALL #1</div>
          <div class="champ-model">${labIconHtml(topOverall.model.lab)}<span>${esc(topOverall.model.name)}</span></div>
          <div class="champ-sub">${topOverall.completedCount}/${topOverall.totalPossible} events composite</div>
        </div>
        <div class="champ-score">${fmtScore(topOverall.composite, 2)}</div>
      </button>

      <button type="button" class="champ-card" data-champ="dragon">
        <div class="champ-left">
          <div class="champ-event c-dragon">3D DRAGON #1</div>
          <div class="champ-model">${labIconHtml(topDragon.lab)}<span>${esc(topDragon.name)}</span></div>
          <div class="champ-sub">${esc(topDragon.dragon)}</div>
        </div>
        <div class="champ-score">${fmtScore(topDragon.score)}</div>
      </button>

      <button type="button" class="champ-card" data-champ="song">
        <div class="champ-left">
          <div class="champ-event c-song">30s SONG #1 · ▶ PLAY</div>
          <div class="champ-model">${labIconHtml(topSong.model.lab)}<span>${esc(topSong.model.name)}</span></div>
          <div class="champ-sub">${esc(topSong.song.title)} (${esc(topSong.song.duration)})</div>
        </div>
        <div class="champ-score">${fmtScore(topSong.song.score)}</div>
      </button>

      <button type="button" class="champ-card" data-champ="halite">
        <div class="champ-left">
          <div class="champ-event c-halite">HALITE II TOP AI</div>
          <div class="champ-model">${topHaliteAIInfo ? labIconHtml(topHaliteAIInfo.lab) : ""}<span>${esc(topHaliteAIInfo ? topHaliteAIInfo.name : "—")}</span></div>
          <div class="champ-sub">${topHaliteAI ? `${esc(topHaliteAI.bot_name)} · ${topHaliteAI.win_rate}% win rate` : ""}</div>
        </div>
        <div class="champ-score">${topHaliteAI ? topHaliteAI.rank_score.toFixed(1) : "—"}</div>
      </button>
    `;

    $$(".champ-card").forEach((card) => {
      card.addEventListener("click", () => {
        const type = card.dataset.champ;
        if (type === "overall") openDossier(topOverall.model.id);
        else if (type === "dragon") openLightbox(rankedDragons, 0);
        else if (type === "song") {
          playTrackById(topSong.model.id, true);
          $("#songs").scrollIntoView({ behavior: "smooth" });
        } else if (type === "halite" && topHaliteAI) {
          selectHaliteBotFilter(topHaliteAI.id);
          $("#halite").scrollIntoView({ behavior: "smooth" });
        }
      });
    });

    // Featured top-5 dragon stage
    const topFive = rankedDragons.slice(0, 5);
    let stageIdx = 0;

    function updateStage(idx) {
      stageIdx = (idx + topFive.length) % topFive.length;
      const m = topFive[stageIdx];
      const contain = isContainFit(m.fit);
      const vp = $("#stage-viewport");
      vp.classList.toggle("is-contain", contain);
      $("#stage-bg-blur").src = m.img;
      $("#stage-img").src = m.img;
      $("#stage-img").alt = `${m.dragon} by ${m.name}`;
      $("#stage-rank-tag").textContent = `RANK #${stageIdx + 1} · 3D DRAGON`;
      $("#stage-dragon-name").textContent = m.dragon;
      $("#stage-model-row").innerHTML = `${labIconHtml(m.lab)}<span>${esc(m.name)}</span> · <span>${esc(m.date || "")}</span>`;
      $("#stage-score-num").textContent = `${fmtScore(m.score)} / 10`;
      $("#stage-time-meta").textContent = m.time ? `Build ${m.time}` : "Blender CLI";
      $("#stage-summary").textContent = m.summary || "";

      $$(".stage-dot", $("#stage-dots")).forEach((dot, di) => {
        dot.classList.toggle("active", di === stageIdx);
        dot.setAttribute("aria-selected", String(di === stageIdx));
      });
    }

    $("#stage-dots").innerHTML = topFive
      .map((m, i) => `<button type="button" class="stage-dot ${i === 0 ? "active" : ""}" role="tab" aria-label="Show #${i + 1} ${esc(m.dragon)}" data-idx="${i}"></button>`)
      .join("");

    $$(".stage-dot", $("#stage-dots")).forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        updateStage(Number(btn.dataset.idx));
      });
    });

    const openCurrentStage = () => openLightbox(rankedDragons, stageIdx);
    $("#stage-viewport").addEventListener("click", openCurrentStage);
    $("#stage-inspect-btn").addEventListener("click", (e) => {
      e.stopPropagation();
      openCurrentStage();
    });

    updateStage(0);
  }

  // --------------------------------------------------------------------------
  // SECTION 01: OVERALL LEADERBOARD, INTERACTIVE SCATTER PLOT, LAB STANDINGS
  // --------------------------------------------------------------------------
  const overallState = {
    suite: "all",
    lab: "all",
    sort: "composite"
  };

  function populateLabDropdowns() {
    const labs = Array.from(new Set(activeModels.map((m) => m.lab))).sort((a, b) =>
      (LAB_LABELS[a] || a).localeCompare(LAB_LABELS[b] || b)
    );
    const opts = '<option value="all">All Labs</option>' + labs
      .map((l) => `<option value="${esc(l)}">${esc(LAB_LABELS[l] || l)}</option>`)
      .join("");
    $("#overall-lab-filter").innerHTML = opts;
    $("#dragon-lab-filter").innerHTML = opts;

    if (hasScoredWebsite) {
      $("#overall-web-th").hidden = false;
      const opt = document.createElement("option");
      opt.value = "website";
      opt.textContent = "Sort: Website ↓";
      $("#overall-sort").insertBefore(opt, $("#overall-sort").children[3]);
    }
  }

  function renderOverallTable() {
    let rows = compositeRecords.filter((r) => {
      if (overallState.suite === "full" && r.completedCount < r.totalPossible) return false;
      if (overallState.lab !== "all" && r.model.lab !== overallState.lab) return false;
      return true;
    });

    rows.sort((a, b) => {
      if (overallState.sort === "dragon") return (b.dragonScore ?? -1) - (a.dragonScore ?? -1);
      if (overallState.sort === "song") return (b.songScore ?? -1) - (a.songScore ?? -1);
      if (overallState.sort === "website") return (b.webScore ?? -1) - (a.webScore ?? -1);
      if (overallState.sort === "halite") return (b.halite ? b.halite.rank_score : -999) - (a.halite ? a.halite.rank_score : -999);
      if (overallState.sort === "name") return a.model.name.localeCompare(b.model.name);
      const ac = a.composite ?? -1;
      const bc = b.composite ?? -1;
      if (bc !== ac) return bc - ac;
      return b.completedCount - a.completedCount;
    });

    const tbody = $("#overall-tbody");
    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="${hasScoredWebsite ? 7 : 6}" class="empty-state">No models match this filter.</td></tr>`;
      return;
    }

    tbody.innerHTML = rows.map((r, idx) => {
      const rank = overallState.sort === "composite" && overallState.lab === "all" && overallState.suite === "all"
        ? overallRankMap.get(r.model.id)
        : idx + 1;
      const rankClass = rank <= 3 ? `r${rank}` : "";

      const barCell = (val, cls, queuedLabel) => {
        if (val == null) {
          return `<div class="score-bar-cell"><div class="score-inline muted"><span>${queuedLabel}</span></div></div>`;
        }
        const pct = Math.max(2, Math.min(100, val * 10));
        return `
          <div class="score-bar-cell">
            <div class="score-inline"><span>${fmtScore(val)}</span></div>
            <div class="bar-track"><div class="bar-fill ${cls}" style="width:${pct}%"></div></div>
          </div>`;
      };

      const songLabel = r.song && r.song.audio === null ? "DNF" : "Queued";
      const haliteCell = r.halite
        ? `<span class="halite-mini-pill">${r.halite.rank_score.toFixed(1)} <span class="halite-mini-rank">#${r.halite.rank}</span></span>`
        : `<span style="color:var(--ink-3);font-family:var(--font-mono);font-size:12px">—</span>`;

      return `
        <tr class="clickable" data-model-id="${esc(r.model.id)}" title="Open ${esc(r.model.name)} dossier">
          <td class="col-rank"><span class="rank-num ${rankClass}">${rank}</span></td>
          <td>
            <div class="model-cell">
              <img class="model-thumb" src="${esc(r.model.img)}" alt="" loading="lazy">
              <div class="model-name-wrap">
                <div class="model-name-line">${labIconHtml(r.model.lab)}<span>${esc(r.model.name)}</span></div>
                <div class="model-sub-line">${esc(r.model.dragon)}</div>
              </div>
            </div>
          </td>
          <td>${barCell(r.dragonScore, "dragon", "—")}</td>
          <td>${barCell(r.songScore, "song", songLabel)}</td>
          ${hasScoredWebsite ? `<td>${barCell(r.webScore, "website", "Queued")}</td>` : ""}
          <td>${haliteCell}</td>
          <td class="composite-cell">
            <span class="composite-score">${fmtScore(r.composite, 2)}</span>
            <span class="composite-events">${r.completedCount}/${r.totalPossible} scored</span>
          </td>
        </tr>`;
    }).join("");

    $$("tr.clickable", tbody).forEach((tr) => {
      tr.addEventListener("click", () => openDossier(tr.dataset.modelId));
    });
  }

  function renderScatterPlot() {
    const svg = $("#scatter-svg");
    const tooltip = $("#scatter-tooltip");
    const wrap = $("#scatter-wrap");

    const W = 420;
    const H = 350;
    const pad = { top: 20, right: 24, bottom: 44, left: 44 };
    const plotW = W - pad.left - pad.right;
    const plotH = H - pad.top - pad.bottom;
    const xPos = (v) => pad.left + (v / 10) * plotW;
    const yPos = (v) => pad.top + plotH - (v / 10) * plotH;

    const points = compositeRecords.filter((r) => r.dragonScore !== null && r.songScore !== null);

    let out = "";
    // Subtle gridlines
    for (let v = 0; v <= 10; v += 2) {
      const x = xPos(v);
      const y = yPos(v);
      out += `<line x1="${x}" y1="${pad.top}" x2="${x}" y2="${pad.top + plotH}" stroke="rgba(243,241,236,0.07)" stroke-width="1"/>`;
      out += `<line x1="${pad.left}" y1="${y}" x2="${pad.left + plotW}" y2="${y}" stroke="rgba(243,241,236,0.07)" stroke-width="1"/>`;
      out += `<text x="${x}" y="${pad.top + plotH + 17}" fill="#76726a" font-size="10" font-family="monospace" text-anchor="middle">${v}</text>`;
      out += `<text x="${pad.left - 10}" y="${y + 3}" fill="#76726a" font-size="10" font-family="monospace" text-anchor="end">${v}</text>`;
    }

    // Iso-average diagonal lines: (x + y)/2 = avg => y = 2*avg - x
    [6, 8, 9].forEach((avg) => {
      const x1 = Math.max(0, 2 * avg - 10);
      const y1 = Math.min(10, 2 * avg - x1);
      const x2 = Math.min(10, 2 * avg);
      const y2 = Math.max(0, 2 * avg - x2);
      out += `<line x1="${xPos(x1)}" y1="${yPos(y1)}" x2="${xPos(x2)}" y2="${yPos(y2)}" stroke="rgba(255,74,28,0.26)" stroke-dasharray="4 4" stroke-width="1"/>`;
      out += `<text x="${xPos(x1) + 4}" y="${yPos(y1) + 12}" fill="rgba(255,74,28,0.65)" font-size="9.5" font-family="monospace">${avg.toFixed(1)} avg</text>`;
    });

    // Axis titles
    out += `<text x="${pad.left + plotW / 2}" y="${H - 8}" fill="#b5b1a7" font-size="10.5" font-family="monospace" text-anchor="middle">3D DRAGON SCORE (0–10)</text>`;
    out += `<text x="14" y="${pad.top + plotH / 2}" fill="#b5b1a7" font-size="10.5" font-family="monospace" text-anchor="middle" transform="rotate(-90 14 ${pad.top + plotH / 2})">30s SONG SCORE (0–10)</text>`;

    // Data points
    const topIds = new Set(rankedOverall.slice(0, 5).map((r) => r.model.id));
    points.forEach((r) => {
      const cx = xPos(r.dragonScore);
      const cy = yPos(r.songScore);
      const col = LAB_COLORS[r.model.lab] || "#f3f1ec";
      const isTop = topIds.has(r.model.id);
      const rad = isTop ? 6.5 : 5;
      out += `
        <g class="scatter-point" data-id="${esc(r.model.id)}" tabindex="0" role="button" aria-label="${esc(r.model.name)}: Dragon ${fmtScore(r.dragonScore)}, Song ${fmtScore(r.songScore)}">
          ${isTop ? `<circle cx="${cx}" cy="${cy}" r="11" fill="${col}" opacity="0.16"/>` : ""}
          <circle cx="${cx}" cy="${cy}" r="${rad}" fill="${col}" stroke="#111114" stroke-width="1.6"/>
        </g>`;
    });

    // Clean short labels for top 4 non-overlapping leaders
    const labelOffsets = {
      "gemini-helium": { dx: -8, dy: -11, anchor: "end" },
      "claude-opus-5-5": { dx: 8, dy: 14, anchor: "start" },
      "gemini-4-neon": { dx: -8, dy: -10, anchor: "end" },
      "gemini-4-carbon": { dx: -4, dy: 16, anchor: "end" },
      "gpt-6.3-astra": { dx: -6, dy: -10, anchor: "end" }
    };
    points.forEach((r) => {
      const off = labelOffsets[r.model.id];
      if (!off) return;
      const cx = xPos(r.dragonScore);
      const cy = yPos(r.songScore);
      const shortName = r.model.name.replace("Claude ", "").replace("Gemini ", "G ");
      out += `<text x="${cx + off.dx}" y="${cy + off.dy}" fill="#f3f1ec" font-size="9.5" font-family="monospace" text-anchor="${off.anchor}" pointer-events="none">${esc(shortName)}</text>`;
    });

    svg.innerHTML = out;

    const recMap = new Map(points.map((r) => [r.model.id, r]));
    $$(".scatter-point", svg).forEach((g) => {
      const rec = recMap.get(g.dataset.id);
      if (!rec) return;

      const showTip = (ev) => {
        tooltip.innerHTML = `
          <div class="tt-name">${esc(rec.model.name)}</div>
          <div class="tt-row"><span>3D Dragon</span><b>${fmtScore(rec.dragonScore)}</b></div>
          <div class="tt-row"><span>30s Song</span><b>${fmtScore(rec.songScore)}</b></div>
          <div class="tt-row"><span>Composite</span><b>${fmtScore(rec.composite, 2)}</b></div>
        `;
        tooltip.hidden = false;
        const rect = wrap.getBoundingClientRect();
        const pt = g.getBoundingClientRect();
        const left = Math.min(rect.width - 180, Math.max(8, pt.left - rect.left + 12));
        const top = Math.max(8, pt.top - rect.top - 74);
        tooltip.style.left = `${left}px`;
        tooltip.style.top = `${top}px`;
      };

      g.addEventListener("mouseenter", showTip);
      g.addEventListener("focus", showTip);
      g.addEventListener("mouseleave", () => { tooltip.hidden = true; });
      g.addEventListener("blur", () => { tooltip.hidden = true; });
      g.addEventListener("click", () => openDossier(rec.model.id));
      g.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          openDossier(rec.model.id);
        }
      });
    });
  }

  function renderLabStandings() {
    const groups = new Map();
    compositeRecords.forEach((r) => {
      if (r.composite == null) return;
      const g = groups.get(r.model.lab) || { lab: r.model.lab, sum: 0, count: 0 };
      g.sum += r.composite;
      g.count += 1;
      groups.set(r.model.lab, g);
    });
    const sorted = Array.from(groups.values())
      .map((g) => ({ lab: g.lab, avg: g.sum / g.count, count: g.count }))
      .sort((a, b) => b.avg - a.avg);

    $("#lab-bars").innerHTML = sorted.map((g) => {
      const pct = Math.max(3, Math.min(100, g.avg * 10));
      const col = LAB_COLORS[g.lab] || "var(--vermilion)";
      return `
        <div class="lab-bar-row">
          <div class="lab-bar-name">${labIconHtml(g.lab)}<span>${esc(LAB_LABELS[g.lab] || g.lab)} (${g.count})</span></div>
          <div class="bar-track"><div class="bar-fill" style="width:${pct}%;background:${col}"></div></div>
          <div class="lab-bar-val">${g.avg.toFixed(2)}</div>
        </div>`;
    }).join("");
  }

  // --------------------------------------------------------------------------
  // SECTION 02: 3D DRAGON GALLERY, LEDGER, LIGHTBOX & COMPARATOR
  // --------------------------------------------------------------------------
  const dragonState = {
    search: "",
    lab: "all",
    sort: "score",
    view: "grid",
    compareIds: []
  };

  function getFilteredDragons() {
    const q = dragonState.search.trim().toLowerCase();
    let list = activeModels.filter((m) => {
      if (dragonState.lab !== "all" && m.lab !== dragonState.lab) return false;
      if (q) {
        const hay = `${m.name} ${m.dragon} ${m.summary} ${LAB_LABELS[m.lab] || m.lab}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    list.sort((a, b) => {
      if (dragonState.sort === "time-asc") return parseTimeSec(a.time) - parseTimeSec(b.time);
      if (dragonState.sort === "time-desc") {
        const at = parseTimeSec(a.time);
        const bt = parseTimeSec(b.time);
        return (bt === Infinity ? -1 : bt) - (at === Infinity ? -1 : at);
      }
      if (dragonState.sort === "date") return String(b.date || "").localeCompare(String(a.date || "")) || (b.score - a.score);
      return (b.score ?? -1) - (a.score ?? -1);
    });
    return list;
  }

  function renderCompareTray() {
    const tray = $("#compare-tray");
    const ids = dragonState.compareIds;
    if (!ids.length) {
      tray.hidden = true;
      return;
    }
    tray.hidden = false;
    $("#compare-tray-status").textContent = ids.length === 2
      ? "2 dragons ready for side-by-side inspection"
      : "1 selected — pick 1 more dragon to compare";
    $("#open-compare-btn").disabled = ids.length < 2;

    $("#compare-tray-slots").innerHTML = ids.map((id) => {
      const m = modelMap.get(id);
      if (!m) return "";
      return `
        <span class="compare-chip">
          <img src="${esc(m.img)}" alt="">
          <span><b>${esc(m.dragon)}</b> · ${esc(m.name)} (${fmtScore(m.score)})</span>
          <button type="button" data-remove-compare="${esc(id)}" aria-label="Remove ${esc(m.dragon)}">✕</button>
        </span>`;
    }).join("");

    $$("[data-remove-compare]", tray).forEach((btn) => {
      btn.addEventListener("click", () => toggleCompare(btn.dataset.removeCompare));
    });
  }

  function toggleCompare(id) {
    const idx = dragonState.compareIds.indexOf(id);
    if (idx >= 0) {
      dragonState.compareIds.splice(idx, 1);
    } else {
      if (dragonState.compareIds.length >= 2) dragonState.compareIds.shift();
      dragonState.compareIds.push(id);
    }
    renderCompareTray();
    renderDragons();
  }

  function renderDragons() {
    const list = getFilteredDragons();
    const grid = $("#dragon-grid");
    const ledger = $("#dragon-ledger");

    if (dragonState.view === "grid") {
      grid.hidden = false;
      ledger.hidden = true;

      if (!list.length) {
        grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1">No 3D dragons match your search.</div>`;
        return;
      }

      grid.innerHTML = list.map((m, idx) => {
        const rank = dragonRankMap.get(m.id);
        const contain = isContainFit(m.fit);
        const inCompare = dragonState.compareIds.includes(m.id);
        return `
          <article class="dragon-card ${inCompare ? "selected-compare" : ""}">
            <div class="dragon-media ${contain ? "fit-contain" : ""}" data-open-lb="${idx}">
              ${contain ? `<img class="dragon-bg-blur" src="${esc(m.img)}" alt="" aria-hidden="true" loading="lazy">` : ""}
              <img class="dragon-render" src="${esc(m.img)}" alt="${esc(m.dragon)} by ${esc(m.name)}" loading="lazy">
              <span class="dragon-rank-pill ${rank === 1 ? "top1" : ""}">#${rank}</span>
              <span class="dragon-score-pill">${fmtScore(m.score)}</span>
            </div>
            <div class="dragon-body">
              <h3 class="dragon-title">${esc(m.dragon)}</h3>
              <div class="dragon-model-meta">
                <span class="dragon-model-id">${labIconHtml(m.lab)}<span>${esc(m.name)}</span></span>
                <span class="dragon-time">${esc(m.time || "—")}</span>
              </div>
              <p class="dragon-summary">${esc(m.summary || "")}</p>
              <div class="dragon-card-foot">
                <button type="button" class="card-action-btn ${inCompare ? "active" : ""}" data-compare-id="${esc(m.id)}">
                  ${inCompare ? "✓ Comparing" : "+ Compare"}
                </button>
                <button type="button" class="card-action-btn" data-open-dossier="${esc(m.id)}">Dossier →</button>
              </div>
            </div>
          </article>`;
      }).join("");

      $$("[data-open-lb]", grid).forEach((el) => {
        el.addEventListener("click", () => openLightbox(list, Number(el.dataset.openLb)));
      });
      $$("[data-compare-id]", grid).forEach((btn) => {
        btn.addEventListener("click", () => toggleCompare(btn.dataset.compareId));
      });
      $$("[data-open-dossier]", grid).forEach((btn) => {
        btn.addEventListener("click", () => openDossier(btn.dataset.openDossier));
      });
    } else {
      grid.hidden = true;
      ledger.hidden = false;

      if (!list.length) {
        ledger.innerHTML = `<div class="empty-state">No 3D dragons match your search.</div>`;
        return;
      }

      ledger.innerHTML = `
        <div class="table-scroll">
          <table class="data-table">
            <thead>
              <tr>
                <th class="col-rank">#</th>
                <th>Dragon &amp; Model</th>
                <th>Summary</th>
                <th class="num">Build Time</th>
                <th class="num">Date</th>
                <th class="num">Score</th>
              </tr>
            </thead>
            <tbody>
              ${list.map((m, idx) => {
                const rank = dragonRankMap.get(m.id);
                return `
                  <tr class="clickable" data-open-lb="${idx}">
                    <td class="col-rank"><span class="rank-num ${rank <= 3 ? `r${rank}` : ""}">${rank}</span></td>
                    <td>
                      <div class="model-cell">
                        <img class="model-thumb" src="${esc(m.img)}" alt="" loading="lazy">
                        <div>
                          <div class="model-name-line">${labIconHtml(m.lab)}<span>${esc(m.name)}</span></div>
                          <div class="model-sub-line">${esc(m.dragon)}</div>
                        </div>
                      </div>
                    </td>
                    <td style="max-width:440px;color:var(--ink-2);font-size:12.5px">${esc(m.summary || "")}</td>
                    <td class="num" style="font-family:var(--font-mono);font-size:12px;color:var(--ink-3)">${esc(m.time || "—")}</td>
                    <td class="num" style="font-family:var(--font-mono);font-size:12px;color:var(--ink-3)">${esc(m.date || "—")}</td>
                    <td class="num" style="font-family:var(--font-mono);font-size:15px;font-weight:700;color:var(--vermilion)">${fmtScore(m.score)}</td>
                  </tr>`;
              }).join("")}
            </tbody>
          </table>
        </div>`;

      $$("[data-open-lb]", ledger).forEach((row) => {
        row.addEventListener("click", () => openLightbox(list, Number(row.dataset.openLb)));
      });
    }
  }

  // Lightbox Modal
  let lbList = [];
  let lbIdx = 0;

  function renderLightbox() {
    const m = lbList[lbIdx];
    if (!m) return;
    const isBoycotted = boycottedSet.has(m.id);
    const rank = dragonRankMap.get(m.id);
    $("#lb-img").src = m.img;
    $("#lb-img").alt = `${m.dragon} by ${m.name}`;
    $("#lb-eyebrow").textContent = isBoycotted ? "ARCHIVED ENTRY · EXCLUDED" : `RANK #${rank} · 3D DRAGON`;
    $("#lb-dragon-name").textContent = m.dragon;
    $("#lb-model-badge").innerHTML = `${labIconHtml(m.lab, "lg")}<span>${esc(m.name)}</span>`;
    $("#lb-stats").innerHTML = `
      <div class="lb-stat-box">
        <div class="lb-stat-val" style="color:${isBoycotted ? "var(--ink-2)" : "var(--vermilion)"}">${fmtScore(m.score)}</div>
        <div class="lb-stat-lbl">Score / 10</div>
      </div>
      <div class="lb-stat-box">
        <div class="lb-stat-val">${esc(m.time || "—")}</div>
        <div class="lb-stat-lbl">Build Time</div>
      </div>
      <div class="lb-stat-box">
        <div class="lb-stat-val" style="font-size:12.5px">${esc(m.date || "—")}</div>
        <div class="lb-stat-lbl">Date</div>
      </div>
    `;
    $("#lb-summary").textContent = m.summary || "";

    const actions = $("#lb-actions");
    if (isBoycotted) {
      actions.innerHTML = `<div style="font-size:12px;color:var(--ink-3)">Excluded from active leaderboard rankings (#boycot-anthropic).</div>`;
    } else {
      const hasSong = songsMap[m.id] && songsMap[m.id].audio;
      actions.innerHTML = `
        ${hasSong ? `<button type="button" class="btn-primary" id="lb-play-song">▶ Play 30s Song (${esc(songsMap[m.id].title)})</button>` : ""}
        <button type="button" class="btn-ghost" id="lb-open-dossier">Open Full Model Dossier</button>
      `;
      const playBtn = $("#lb-play-song", actions);
      if (playBtn) {
        playBtn.addEventListener("click", () => {
          closeLightbox();
          playTrackById(m.id, true);
        });
      }
      $("#lb-open-dossier", actions).addEventListener("click", () => {
        closeLightbox();
        openDossier(m.id);
      });
    }

    $("#lb-prev").hidden = lbList.length <= 1;
    $("#lb-next").hidden = lbList.length <= 1;
  }

  function openLightbox(list, idx) {
    lbList = list;
    lbIdx = idx;
    renderLightbox();
    $("#lightbox-modal").hidden = false;
  }

  function closeLightbox() {
    $("#lightbox-modal").hidden = true;
  }

  $("#lb-close").addEventListener("click", closeLightbox);
  $("#lb-prev").addEventListener("click", () => {
    lbIdx = (lbIdx - 1 + lbList.length) % lbList.length;
    renderLightbox();
  });
  $("#lb-next").addEventListener("click", () => {
    lbIdx = (lbIdx + 1) % lbList.length;
    renderLightbox();
  });
  $("#lightbox-modal").addEventListener("click", (e) => {
    if (e.target === $("#lightbox-modal")) closeLightbox();
  });

  // Side-by-Side Compare Modal
  function openCompareModal() {
    if (dragonState.compareIds.length < 2) return;
    const items = dragonState.compareIds.map((id) => modelMap.get(id)).filter(Boolean);
    $("#compare-columns").innerHTML = items.map((m) => `
      <div class="compare-col">
        <div class="compare-img-box"><img src="${esc(m.img)}" alt="${esc(m.dragon)}"></div>
        <div style="display:flex;align-items:baseline;justify-content:space-between;gap:12px;margin-bottom:6px">
          <h4 style="margin:0;font-family:var(--font-serif);font-size:21px">${esc(m.dragon)}</h4>
          <span style="font-family:var(--font-mono);font-size:20px;font-weight:700;color:var(--vermilion)">${fmtScore(m.score)} / 10</span>
        </div>
        <div style="display:flex;align-items:center;gap:8px;font-size:13px;color:var(--ink-2);margin-bottom:10px">
          ${labIconHtml(m.lab)} <b>${esc(m.name)}</b> · Rank #${dragonRankMap.get(m.id)} · Build ${esc(m.time || "—")}
        </div>
        <p style="margin:0;font-size:13.5px;line-height:1.55;color:var(--ink-2)">${esc(m.summary || "")}</p>
      </div>
    `).join("");
    $("#compare-modal").hidden = false;
  }

  $("#open-compare-btn").addEventListener("click", openCompareModal);
  $("#clear-compare-btn").addEventListener("click", () => {
    dragonState.compareIds = [];
    renderCompareTray();
    renderDragons();
  });
  $("#compare-close").addEventListener("click", () => { $("#compare-modal").hidden = true; });
  $("#compare-modal").addEventListener("click", (e) => {
    if (e.target === $("#compare-modal")) $("#compare-modal").hidden = true;
  });

  // --------------------------------------------------------------------------
  // SECTION 03: 30s SONG LISTENING ROOM & STUDIO AUDIO ENGINE
  // --------------------------------------------------------------------------
  const audioEl = new Audio();
  audioEl.preload = "metadata";
  audioEl.volume = 0.85;

  const songState = {
    sort: "score",
    currentId: scoredSongs.find((s) => s.song.audio)?.model.id || null,
    isPlaying: false,
    autoplay: true,
    songsSectionVisible: true
  };

  function getSortedSongs() {
    const list = [...scoredSongs];
    list.sort((a, b) => {
      if (songState.sort === "time-asc") return parseTimeSec(a.song.time) - parseTimeSec(b.song.time);
      if (songState.sort === "title") return a.song.title.localeCompare(b.song.title);
      return (b.song.score ?? -1) - (a.song.score ?? -1);
    });
    return list;
  }

  function getPlayableQueue() {
    return getSortedSongs().filter((s) => Boolean(s.song.audio));
  }

  function syncDeckMetadata() {
    const m = modelMap.get(songState.currentId);
    const s = m ? songsMap[m.id] : null;
    if (!m || !s) return;

    $("#deck-title").textContent = s.title;
    $("#deck-score").textContent = `${fmtScore(s.score)} / 10`;
    $("#deck-artist").innerHTML = `${labIconHtml(m.lab)}<span>${esc(m.name)}</span>`;
    $("#deck-summary").textContent = s.summary || "";
    $("#deck-build-time").textContent = `Build: ${s.time || "—"}`;
    $("#deck-date").textContent = `Date: ${s.date || "—"}`;
    $("#deck-dur-time").textContent = s.duration || "0:00";

    $("#mini-title").textContent = s.title;
    $("#mini-sub").textContent = `${m.name} · ${fmtScore(s.score)}/10`;
  }

  function syncPlayButtons() {
    const icon = songState.isPlaying ? PAUSE_SVG : PLAY_SVG;
    $("#deck-play-icon").outerHTML = icon.replace("<svg ", '<svg id="deck-play-icon" ');
    $("#mini-play-icon").outerHTML = icon.replace("<svg ", '<svg id="mini-play-icon" ');
    updateMiniPlayerVisibility();
    renderSongList();
  }

  function updateMiniPlayerVisibility() {
    const mini = $("#mini-player");
    const shouldShow = songState.isPlaying && !songState.songsSectionVisible && Boolean(songState.currentId);
    mini.hidden = !shouldShow;
  }

  function playTrackById(modelId, autoStart = true) {
    const s = songsMap[modelId];
    if (!s || !s.audio) return;

    const isSame = songState.currentId === modelId && audioEl.src === s.audio;
    songState.currentId = modelId;
    syncDeckMetadata();

    if (!isSame) {
      audioEl.src = s.audio;
      audioEl.currentTime = 0;
      $("#deck-scrubber").value = "0";
      $("#deck-cur-time").textContent = "0:00";
      $("#mini-progress-fill").style.width = "0%";
    }

    if (autoStart) {
      const p = audioEl.play();
      if (p && typeof p.catch === "function") {
        p.catch(() => {
          songState.isPlaying = false;
          syncPlayButtons();
        });
      }
    }
    renderSongList();
  }

  function togglePlayCurrent() {
    if (!songState.currentId) return;
    const s = songsMap[songState.currentId];
    if (!s || !s.audio) return;
    if (audioEl.src !== s.audio) {
      playTrackById(songState.currentId, true);
      return;
    }
    if (audioEl.paused) {
      const p = audioEl.play();
      if (p && typeof p.catch === "function") p.catch(() => {});
    } else {
      audioEl.pause();
    }
  }

  function stepTrack(delta) {
    const q = getPlayableQueue();
    if (!q.length) return;
    const cur = q.findIndex((item) => item.model.id === songState.currentId);
    const nextIdx = cur < 0 ? 0 : (cur + delta + q.length) % q.length;
    playTrackById(q[nextIdx].model.id, true);
  }

  audioEl.addEventListener("play", () => {
    songState.isPlaying = true;
    syncPlayButtons();
  });

  audioEl.addEventListener("pause", () => {
    songState.isPlaying = false;
    syncPlayButtons();
  });

  audioEl.addEventListener("timeupdate", () => {
    const dur = audioEl.duration;
    const cur = audioEl.currentTime;
    $("#deck-cur-time").textContent = fmtClock(cur);
    if (Number.isFinite(dur) && dur > 0) {
      $("#deck-dur-time").textContent = fmtClock(dur);
      const ratio = Math.min(1, Math.max(0, cur / dur));
      $("#deck-scrubber").value = String(Math.round(ratio * 1000));
      $("#mini-progress-fill").style.width = `${(ratio * 100).toFixed(1)}%`;
    }
  });

  audioEl.addEventListener("loadedmetadata", () => {
    if (Number.isFinite(audioEl.duration) && audioEl.duration > 0) {
      $("#deck-dur-time").textContent = fmtClock(audioEl.duration);
    }
  });

  audioEl.addEventListener("ended", () => {
    songState.isPlaying = false;
    if (songState.autoplay) {
      stepTrack(1);
    } else {
      syncPlayButtons();
    }
  });

  $("#deck-play").addEventListener("click", togglePlayCurrent);
  $("#deck-prev").addEventListener("click", () => stepTrack(-1));
  $("#deck-next").addEventListener("click", () => stepTrack(1));
  $("#deck-scrubber").addEventListener("input", (e) => {
    if (Number.isFinite(audioEl.duration) && audioEl.duration > 0) {
      audioEl.currentTime = (Number(e.target.value) / 1000) * audioEl.duration;
    }
  });
  $("#deck-volume").addEventListener("input", (e) => {
    audioEl.volume = Number(e.target.value);
  });
  $("#song-autoplay").addEventListener("change", (e) => {
    songState.autoplay = e.target.checked;
  });

  $("#mini-play-btn").addEventListener("click", togglePlayCurrent);
  $("#mini-next-btn").addEventListener("click", () => stepTrack(1));
  $("#mini-close-btn").addEventListener("click", () => {
    audioEl.pause();
    $("#mini-player").hidden = true;
  });

  if ("IntersectionObserver" in window) {
    const songObs = new IntersectionObserver(
      (entries) => {
        songState.songsSectionVisible = entries[0].isIntersecting;
        updateMiniPlayerVisibility();
      },
      { threshold: 0.05 }
    );
    songObs.observe($("#songs"));
  }

  // Deterministic Harmonic Studio Visualizer (works cleanly offline on file:// without CORS muting)
  function startVisualizer() {
    const canvas = $("#audio-viz-canvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const BARS = 56;
    const levels = new Float32Array(BARS).fill(0.08);

    function hashSeed(str) {
      let h = 2166136261;
      for (let i = 0; i < str.length; i++) {
        h ^= str.charCodeAt(i);
        h = Math.imul(h, 16777619);
      }
      return (h >>> 0) % 1000;
    }

    function frame(now) {
      const w = canvas.width;
      const h = canvas.height;
      ctx.clearRect(0, 0, w, h);

      // Subtle studio guide lines
      ctx.strokeStyle = "rgba(243,241,236,0.05)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(0, h * 0.5);
      ctx.lineTo(w, h * 0.5);
      ctx.stroke();

      const seed = hashSeed(songState.currentId || "default");
      const dur = Number.isFinite(audioEl.duration) && audioEl.duration > 0 ? audioEl.duration : 28;
      const t = songState.isPlaying ? audioEl.currentTime : now * 0.00035;
      const progress = Number.isFinite(audioEl.duration) && audioEl.duration > 0
        ? audioEl.currentTime / audioEl.duration
        : 0;

      const padX = 14;
      const gap = 3;
      const barW = (w - padX * 2 - gap * (BARS - 1)) / BARS;

      for (let i = 0; i < BARS; i++) {
        const norm = i / (BARS - 1);
        let target;
        if (songState.isPlaying) {
          // Musical envelope across the 30s composition + harmonic motion
          const arch = 0.45 + 0.55 * Math.sin(Math.min(1, t / dur) * Math.PI);
          const bass = Math.exp(-norm * 3.2) * (0.55 + 0.45 * Math.sin(t * 4.2 + seed));
          const mid = Math.exp(-Math.pow((norm - 0.42) * 3.8, 2)) * (0.5 + 0.5 * Math.sin(t * 6.8 + i * 0.45 + seed));
          const treble = Math.exp(-Math.pow((norm - 0.8) * 4.5, 2)) * (0.4 + 0.6 * Math.abs(Math.sin(t * 9.5 + i * 0.8)));
          target = Math.min(0.95, (0.14 + (bass * 0.65 + mid * 0.72 + treble * 0.42) * arch));
        } else {
          // Calm sculpted idle waveform unique to the selected track
          target = 0.1 + 0.24 * Math.abs(Math.sin(norm * 8.5 + seed * 0.1) * Math.cos(norm * 3.1 + seed));
        }
        levels[i] += (target - levels[i]) * (songState.isPlaying ? 0.22 : 0.08);

        const bh = Math.max(4, levels[i] * (h - 24));
        const x = padX + i * (barW + gap);
        const y = (h - bh) / 2;

        const played = norm <= progress;
        if (songState.isPlaying && played) {
          ctx.fillStyle = "#ff4a1c";
        } else if (songState.isPlaying) {
          ctx.fillStyle = "rgba(230, 169, 60, 0.78)";
        } else {
          ctx.fillStyle = played ? "rgba(255, 74, 28, 0.7)" : "rgba(243, 241, 236, 0.22)";
        }

        ctx.beginPath();
        ctx.roundRect ? ctx.roundRect(x, y, barW, bh, 2) : ctx.fillRect(x, y, barW, bh);
        ctx.fill();
      }
      requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }

  function renderSongList() {
    const list = getSortedSongs();
    const scoreRankMap = new Map(scoredSongs.map((item, i) => [item.model.id, i + 1]));

    $("#song-list").innerHTML = list.map(({ model, song }) => {
      const rank = scoreRankMap.get(model.id);
      const isActive = songState.currentId === model.id;
      const isPlayingNow = isActive && songState.isPlaying;
      const isDnf = !song.audio;

      return `
        <div class="song-row ${isActive ? "active-track" : ""} ${isDnf ? "dnf-track" : ""}" data-song-id="${esc(model.id)}">
          <div><span class="rank-num ${rank <= 3 ? `r${rank}` : ""}">${rank}</span></div>
          <div>
            <button type="button" class="song-play-btn" data-play-song="${esc(model.id)}" ${isDnf ? "disabled" : ""} aria-label="${isPlayingNow ? "Pause" : "Play"} ${esc(song.title)}">
              ${isDnf ? "✕" : (isPlayingNow ? PAUSE_SVG : PLAY_SVG)}
            </button>
          </div>
          <div class="song-title-cell">
            <div class="song-title">
              <span>${esc(song.title)}</span>
              ${isPlayingNow ? '<span class="eq-bars" aria-hidden="true"><i></i><i></i><i></i></span>' : ""}
            </div>
            <div class="song-artist">${labIconHtml(model.lab)}<span>${esc(model.name)}</span></div>
          </div>
          <div class="song-notes">${esc(song.summary || "")}</div>
          <div class="song-meta-col">
            <div>${esc(song.duration || "—")}</div>
            <div>Build ${esc(song.time || "—")}</div>
          </div>
          <div class="song-score-col">
            <div class="song-score-val ${isDnf ? "dnf" : ""}">${isDnf ? "DNF · 0.0" : fmtScore(song.score)}</div>
          </div>
        </div>`;
    }).join("");

    $$("[data-play-song]", $("#song-list")).forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.dataset.playSong;
        if (songState.currentId === id && audioEl.src === songsMap[id].audio) {
          togglePlayCurrent();
        } else {
          playTrackById(id, true);
        }
      });
    });

    if (songQueueModels.length) {
      $("#song-queue-block").hidden = false;
      $("#song-queue-count").textContent = `${songQueueModels.length} models queued`;
      $("#song-queue-grid").innerHTML = songQueueModels.map((m) => `
        <span class="queue-chip">
          ${labIconHtml(m.lab)}
          <span>${esc(m.name)}</span>
          <span class="queue-tag">Queued</span>
        </span>
      `).join("");
    }
  }

  // --------------------------------------------------------------------------
  // SECTION 04: HALITE II TOURNAMENT, TRUESKILL WHISKERS & 340-MATCH REPLAYS
  // --------------------------------------------------------------------------
  const haliteState = {
    botFilter: "all",
    modeFilter: "all",
    winsOnly: false,
    search: "",
    page: 1,
    perPage: 20,
    activeMatchId: null
  };

  let activeHaliteCleanup = null;
  let haliteLoadSeq = 0;

  async function mountMatch(match) {
    if (!match || typeof window.mountHaliteViewer !== "function") return;
    haliteState.activeMatchId = match.id;
    const seq = ++haliteLoadSeq;

    // Clean up previous viewer RAF loop cleanly
    if (typeof activeHaliteCleanup === "function") {
      try { activeHaliteCleanup(); } catch (_) {}
      activeHaliteCleanup = null;
    }

    const winnerObj = match.players.find((p) => p.rank === 1) || match.players[0];
    const winnerInfo = resolveBotInfo(winnerObj.bot_id, winnerObj.bot_name);

    $("#theater-match-kicker").textContent = `MATCH ${match.id.toUpperCase()} · ${match.num_players}-PLAYER · 60 FPS LIVE CANVAS`;
    $("#theater-match-title").textContent = `${winnerInfo.name} (${winnerObj.bot_name}) wins in ${match.turns} turns`;
    $("#theater-badges").innerHTML = `
      <span class="t-badge cyan">${match.num_players}P</span>
      <span class="t-badge">${match.dims[0]}×${match.dims[1]}</span>
      <span class="t-badge">${match.turns} turns</span>
    `;

    // Participant telemetry strip (ordered by rank)
    const sortedPlayers = [...match.players].sort((a, b) => a.rank - b.rank);
    $("#match-players-strip").innerHTML = sortedPlayers.map((p) => {
      const info = resolveBotInfo(p.bot_id, p.bot_name);
      const pIdx = match.players.indexOf(p);
      const dotCol = HALITE_COLORS[pIdx % HALITE_COLORS.length];
      return `
        <div class="mp-card ${p.rank === 1 ? "winner" : ""}">
          <div class="mp-top">
            <span class="mp-rank" style="display:inline-flex;align-items:center;gap:5px">
              <i style="width:7px;height:7px;border-radius:50%;background:${dotCol};display:inline-block"></i>
              #${p.rank}${p.rank === 1 ? " WINNER" : ""}
            </span>
            <span class="mp-stats">${p.ships_produced} ships</span>
          </div>
          <div class="mp-name">${esc(info.name)}</div>
          <div class="mp-stats">${esc(p.bot_name)} · ${Math.round(p.damage).toLocaleString()} dmg</div>
        </div>`;
    }).join("");

    renderReplayList();

    const host = $("#halite-viewer-host");
    const cleanup = await window.mountHaliteViewer(host, match.file);
    if (seq !== haliteLoadSeq) {
      // A newer match was selected while this one loaded; immediately dispose!
      if (typeof cleanup === "function") cleanup();
      return;
    }
    activeHaliteCleanup = cleanup;
  }

  function getFilteredReplays() {
    const q = haliteState.search.trim().toLowerCase();
    return haliteReplays.filter((m) => {
      if (haliteState.modeFilter !== "all" && String(m.num_players) !== haliteState.modeFilter) return false;
      if (haliteState.botFilter !== "all") {
        const hasBot = m.players.some((p) => p.bot_id === haliteState.botFilter);
        if (!hasBot) return false;
        if (haliteState.winsOnly && m.winner !== haliteState.botFilter) return false;
      }
      if (q) {
        const playersStr = m.players.map((p) => {
          const info = resolveBotInfo(p.bot_id, p.bot_name);
          return `${p.bot_id} ${p.bot_name} ${info.name}`;
        }).join(" ");
        const hay = `${m.id} ${m.num_players}p ${playersStr}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }

  function renderReplayList() {
    const filtered = getFilteredReplays();
    const totalPages = Math.max(1, Math.ceil(filtered.length / haliteState.perPage));
    if (haliteState.page > totalPages) haliteState.page = totalPages;

    const start = (haliteState.page - 1) * haliteState.perPage;
    const slice = filtered.slice(start, start + haliteState.perPage);

    $("#replay-filtered-count").textContent = `${filtered.length}`;
    $("#replay-page-info").textContent = `Page ${haliteState.page} / ${totalPages}`;
    $("#replay-prev-page").disabled = haliteState.page <= 1;
    $("#replay-next-page").disabled = haliteState.page >= totalPages;

    const listEl = $("#replay-list");
    if (!slice.length) {
      listEl.innerHTML = `<div class="empty-state">No matches match these filters.</div>`;
      return;
    }

    listEl.innerHTML = slice.map((m) => {
      const active = m.id === haliteState.activeMatchId;
      const playersHtml = m.players.map((p) => {
        const info = resolveBotInfo(p.bot_id, p.bot_name);
        const label = info.name.replace("Halite II ", "").replace(" (#2 World)", "");
        return p.rank === 1
          ? `<span class="ri-winner">★ ${esc(label)}</span>`
          : `<span>${esc(label)}</span>`;
      }).join('<span style="opacity:0.35">·</span>');

      return `
        <button type="button" class="replay-item ${active ? "active" : ""}" data-match-id="${esc(m.id)}">
          <div class="ri-top">
            <span class="ri-id">${esc(m.id.toUpperCase())} · ${m.num_players}P</span>
            <span class="ri-meta">${m.turns}t · ${m.dims[0]}×${m.dims[1]}</span>
          </div>
          <div class="ri-players">${playersHtml}</div>
        </button>`;
    }).join("");

    $$(".replay-item", listEl).forEach((btn) => {
      btn.addEventListener("click", () => {
        const match = haliteReplays.find((r) => r.id === btn.dataset.matchId);
        if (match) mountMatch(match);
      });
    });
  }

  function selectHaliteBotFilter(botId) {
    haliteState.botFilter = haliteState.botFilter === botId ? "all" : botId;
    haliteState.page = 1;
    $("#replay-bot-filter").value = haliteState.botFilter;
    $("#replay-wins-wrap").hidden = haliteState.botFilter === "all";
    if (haliteState.botFilter === "all") {
      haliteState.winsOnly = false;
      $("#replay-wins-only").checked = false;
    }
    renderHaliteLeaderboard();
    renderReplayList();
    const filtered = getFilteredReplays();
    if (filtered.length && !filtered.some((m) => m.id === haliteState.activeMatchId)) {
      mountMatch(filtered[0]);
    }
  }

  function renderHaliteLeaderboard() {
    const tbody = $("#halite-tbody");
    if (!haliteLeaderboard.length) {
      tbody.innerHTML = `<tr><td colspan="11" class="empty-state">No Halite II data loaded.</td></tr>`;
      return;
    }

    // Scale TrueSkill whiskers across [-10, 44]
    const minScale = -12;
    const maxScale = 44;
    const toPct = (v) => Math.max(0, Math.min(100, ((v - minScale) / (maxScale - minScale)) * 100));

    tbody.innerHTML = haliteLeaderboard.map((b, i) => {
      const rank = i + 1;
      const info = resolveBotInfo(b.id, b.bot_name);
      const low = b.mu - 3 * b.sigma;
      const high = b.mu + 3 * b.sigma;
      const leftPct = toPct(low);
      const widthPct = Math.max(2, toPct(high) - leftPct);
      const muPct = toPct(b.mu);
      const isSelected = haliteState.botFilter === b.id;

      return `
        <tr class="clickable ${isSelected ? "halite-row-selected" : ""}" data-halite-bot="${esc(b.id)}" title="Filter 340 replays by ${esc(info.name)}">
          <td class="col-rank"><span class="rank-num ${rank <= 3 ? `r${rank}` : ""}">${rank}</span></td>
          <td>
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
              ${labIconHtml(info.lab)}
              <div>
                <div style="font-weight:600;color:var(--ink);display:flex;align-items:center;gap:6px">
                  <span>${esc(info.name)}</span>
                  ${info.isBaseline ? '<span class="bot-type-tag">Baseline</span>' : ""}
                </div>
                <div style="font-size:11.5px;color:var(--ink-3)">Bot: ${esc(b.bot_name)}</div>
              </div>
            </div>
          </td>
          <td>
            <span class="ts-score-val ${info.isBaseline ? "baseline" : ""}">${b.rank_score.toFixed(2)}</span>
            <span class="ts-mu-sub">μ ${b.mu.toFixed(1)} · σ ${b.sigma.toFixed(2)}</span>
          </td>
          <td>
            <div class="whisker-wrap" title="μ - 3σ = ${low.toFixed(2)}, μ = ${b.mu.toFixed(2)}, μ + 3σ = ${high.toFixed(2)}">
              <div class="whisker-axis">
                <div class="whisker-range ${info.isBaseline ? "baseline" : ""}" style="left:${leftPct.toFixed(1)}%;width:${widthPct.toFixed(1)}%"></div>
                <div class="whisker-mu" style="left:${muPct.toFixed(1)}%"></div>
              </div>
            </div>
          </td>
          <td class="num" style="font-family:var(--font-mono);font-weight:600">${b.win_rate.toFixed(1)}%</td>
          <td class="num" style="font-family:var(--font-mono);color:var(--ink-2)">${b.wins_2p}/${b.games_2p}</td>
          <td class="num" style="font-family:var(--font-mono);color:var(--ink-2)">${b.wins_4p}/${b.games_4p}</td>
          <td class="num" style="font-family:var(--font-mono);color:var(--ink-2)">${b.avg_rank.toFixed(2)}</td>
          <td class="num" style="font-family:var(--font-mono);color:var(--ink-2)">${b.avg_ships.toFixed(0)}</td>
          <td class="num" style="font-family:var(--font-mono);color:var(--ink-2)">${Math.round(b.avg_damage).toLocaleString()}</td>
          <td class="num" style="font-family:var(--font-mono);font-size:11.5px;color:var(--ink-3)">${esc(b.lang)}</td>
        </tr>`;
    }).join("");

    $$("[data-halite-bot]", tbody).forEach((tr) => {
      tr.addEventListener("click", () => selectHaliteBotFilter(tr.dataset.haliteBot));
    });
  }

  function initHaliteSection() {
    $("#replay-total-num").textContent = String(haliteReplays.length);
    const botSelect = $("#replay-bot-filter");
    botSelect.innerHTML = '<option value="all">All Competitors (17)</option>' + haliteLeaderboard.map((b, i) => {
      const info = resolveBotInfo(b.id, b.bot_name);
      return `<option value="${esc(b.id)}">#${i + 1} ${esc(info.name)} (${esc(b.bot_name)})</option>`;
    }).join("");

    renderHaliteLeaderboard();
    renderReplayList();

    // Auto-mount a dramatic marquee match (Opus vs Psyho or #1 4P clash)
    const featured = haliteReplays.find((m) => m.id === "m002") || haliteReplays[0];
    if (featured) mountMatch(featured);
  }

  // --------------------------------------------------------------------------
  // SECTION 05: WEBSITE DESIGN BENCHMARK
  // --------------------------------------------------------------------------
  function switchToSite(modelId, entry) {
    if (window.parent && window.parent !== window) {
      window.parent.postMessage({ type: "dragonmaxing:switch-site", siteId: modelId }, "*");
    } else if (entry && entry.url) {
      window.location.href = entry.url;
    }
  }

  function renderWebsitesSection() {
    const built = [];
    const queued = [];

    activeModels.forEach((m) => {
      const entry = websitesMap[m.id];
      if (entry && (entry.status === "scored" || entry.status === "unscored" || entry.url)) {
        built.push({ model: m, entry });
      } else {
        queued.push(m);
      }
    });

    // Also include any website key not in activeModels (just in case)
    Object.keys(websitesMap).forEach((id) => {
      if (!activeModels.some((m) => m.id === id) && !boycottedSet.has(id)) {
        built.push({ model: { id, name: id, lab: "halite" }, entry: websitesMap[id] });
      }
    });

    built.sort((a, b) => {
      const as = typeof a.entry.score === "number" ? a.entry.score : -1;
      const bs = typeof b.entry.score === "number" ? b.entry.score : -1;
      if (bs !== as) return bs - as;
      return String(b.entry.date || "").localeCompare(String(a.entry.date || ""));
    });

    const scoredCount = built.filter((x) => x.entry.status === "scored" && typeof x.entry.score === "number").length;
    $("#website-summary-pill").textContent = `${built.length} Built · ${scoredCount} Scored · ${queued.length} Queued`;

    const showcase = $("#website-showcase");
    if (!built.length) {
      showcase.innerHTML = `<div class="empty-state">No model websites have been registered yet.</div>`;
    } else {
      showcase.innerHTML = built.map(({ model, entry }) => {
        const isScored = entry.status === "scored" && typeof entry.score === "number";
        const isSelf = model.id === SELF_SITE_ID;
        return `
          <article class="web-card">
            <div class="web-preview-wrap">
              ${entry.preview
                ? `<img class="web-preview-img" src="${esc(entry.preview)}" alt="${esc(entry.title || model.name)} preview" loading="lazy">`
                : `<div class="web-preview-fallback">${labIconHtml(model.lab, "lg")}<span>${esc(entry.title || model.name)}</span></div>`}
              ${isSelf ? '<span class="web-status-badge current">CURRENTLY VIEWING</span>' : ""}
              <span class="web-status-badge ${isScored ? "" : "unscored"}">${isScored ? `${fmtScore(entry.score)} / 10` : "READY TO SCORE"}</span>
            </div>
            <div class="web-body">
              <h3 class="web-title">${esc(entry.title || `${model.name} Design`)}</h3>
              <div class="web-meta">
                <span style="display:inline-flex;align-items:center;gap:6px;font-weight:600">${labIconHtml(model.lab)}<span>${esc(model.name)}</span></span>
                <span style="font-family:var(--font-mono);font-size:11.5px;color:var(--ink-3)">${esc(entry.time || "—")} · ${esc(entry.date || "")}</span>
              </div>
              <p class="web-summary">${esc(entry.summary || "Custom DragonMaxing benchmark showcase built from scratch.")}</p>
              <div class="web-actions">
                <button type="button" class="btn-primary" data-switch-site="${esc(model.id)}">
                  ${isSelf ? "Reload This Design ↻" : "Launch Live Design ↗"}
                </button>
                <button type="button" class="btn-ghost btn-sm" data-web-dossier="${esc(model.id)}">Model Dossier</button>
              </div>
            </div>
          </article>`;
      }).join("");

      // Graceful preview fallback if a preview image is not yet generated
      $$(".web-preview-img", showcase).forEach((img) => {
        img.addEventListener("error", () => {
          const wrap = img.parentElement;
          const fb = document.createElement("div");
          fb.className = "web-preview-fallback";
          fb.textContent = "Preview capture pending";
          img.replaceWith(fb);
        });
      });

      $$("[data-switch-site]", showcase).forEach((btn) => {
        btn.addEventListener("click", () => {
          const id = btn.dataset.switchSite;
          switchToSite(id, websitesMap[id]);
        });
      });

      $$("[data-web-dossier]", showcase).forEach((btn) => {
        btn.addEventListener("click", () => openDossier(btn.dataset.webDossier));
      });
    }

    if (queued.length) {
      $("#website-queue-block").hidden = false;
      $("#website-queue-count").textContent = `${queued.length} models queued`;
      $("#website-queue-grid").innerHTML = queued.map((m) => `
        <span class="queue-chip">
          ${labIconHtml(m.lab)}
          <span>${esc(m.name)}</span>
          <span class="queue-tag">Generate</span>
        </span>
      `).join("");
    }
  }

  // --------------------------------------------------------------------------
  // SECTION 06: #boycot-anthropic ARCHIVE
  // --------------------------------------------------------------------------
  function renderBoycottedArchive() {
    const grid = $("#archive-grid");
    if (!boycottedModels.length) {
      $("#boycot-anthropic").hidden = true;
      return;
    }

    grid.innerHTML = boycottedModels.map((m, idx) => {
      const contain = isContainFit(m.fit);
      return `
        <article class="archive-card" data-archive-idx="${idx}" title="Inspect archived render">
          <div class="archive-media ${contain ? "fit-contain" : ""}">
            ${contain ? `<img class="dragon-bg-blur" src="${esc(m.img)}" alt="" aria-hidden="true" loading="lazy">` : ""}
            <img class="archive-render" src="${esc(m.img)}" alt="${esc(m.dragon)} by ${esc(m.name)}" loading="lazy">
          </div>
          <div class="archive-body">
            <div>
              <div class="archive-top">
                <div class="archive-dragon">${esc(m.dragon)}</div>
                <div class="archive-score">${fmtScore(m.score)} / 10</div>
              </div>
              <div class="archive-model">${labIconHtml(m.lab)}<span>${esc(m.name)}</span> · <span>${esc(m.time || "—")}</span></div>
            </div>
            <p class="archive-summary">${esc(m.summary || "")}</p>
          </div>
        </article>`;
    }).join("");

    $$("[data-archive-idx]", grid).forEach((card) => {
      card.addEventListener("click", () => openLightbox(boycottedModels, Number(card.dataset.archiveIdx)));
    });
  }

  // --------------------------------------------------------------------------
  // UNIFIED MODEL DOSSIER MODAL
  // --------------------------------------------------------------------------
  function openDossier(modelId) {
    const rec = compositeRecords.find((r) => r.model.id === modelId);
    if (!rec) return;
    const { model, song, website, halite, composite, completedCount, totalPossible } = rec;
    const overallRank = overallRankMap.get(model.id);

    $("#dossier-lab-icon").innerHTML = labIconHtml(model.lab, "lg");
    $("#dossier-kicker").textContent = `OVERALL #${overallRank} · ${LAB_LABELS[model.lab] || model.lab} · COMPOSITE ${fmtScore(composite, 2)} (${completedCount}/${totalPossible})`;
    $("#dossier-title").textContent = model.name;

    const contain = isContainFit(model.fit);

    $("#dossier-body").innerHTML = `
      <div class="dossier-hero-render ${contain ? "fit-contain" : ""}">
        <img src="${esc(model.img)}" alt="${esc(model.dragon)}">
        <div>
          <div class="panel-kicker">3D DRAGON · RANK #${dragonRankMap.get(model.id)} · ${fmtScore(model.score)} / 10</div>
          <h4 style="margin:2px 0 6px;font-family:var(--font-serif);font-size:21px">${esc(model.dragon)}</h4>
          <p style="margin:0 0 10px;font-size:13px;color:var(--ink-2)">${esc(model.summary || "")}</p>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn-ghost btn-sm" id="dos-inspect-dragon">Fullscreen Render</button>
            <span style="font-family:var(--font-mono);font-size:11.5px;color:var(--ink-3);align-self:center">Build ${esc(model.time || "—")} · ${esc(model.date || "")}</span>
          </div>
        </div>
      </div>

      <div class="dossier-grid">
        <div class="dossier-card">
          <div class="dossier-card-head">
            <span class="panel-kicker" style="color:var(--amber)">30s SONG BENCHMARK</span>
            <span class="dossier-score" style="color:var(--amber)">${song ? (song.audio ? `${fmtScore(song.score)} / 10` : "DNF · 0.0") : "Queued"}</span>
          </div>
          ${song ? `
            <div style="font-family:var(--font-serif);font-size:17px;margin-bottom:4px">${esc(song.title)}</div>
            <p style="margin:0 0 12px;font-size:12.5px;color:var(--ink-2)">${esc(song.summary || "")}</p>
            ${song.audio ? `<button type="button" class="btn-primary btn-sm" id="dos-play-song">▶ Audition Track (${esc(song.duration)})</button>` : ""}
          ` : `<p style="margin:0;font-size:13px;color:var(--ink-3)">Awaiting SCAMP 30s composition run.</p>`}
        </div>

        <div class="dossier-card">
          <div class="dossier-card-head">
            <span class="panel-kicker" style="color:var(--cyan)">HALITE II TOURNAMENT</span>
            <span class="dossier-score" style="color:var(--cyan)">${halite ? `${halite.rank_score.toFixed(2)} (#${halite.rank})` : "Not Entered"}</span>
          </div>
          ${halite ? `
            <div style="font-weight:600;margin-bottom:4px">Bot: ${esc(halite.bot_name)} (${esc(halite.lang)})</div>
            <div style="font-family:var(--font-mono);font-size:12px;color:var(--ink-2);margin-bottom:12px">
              Win ${halite.win_rate.toFixed(1)}% · 2P ${halite.wins_2p}/${halite.games_2p} · 4P ${halite.wins_4p}/${halite.games_4p}<br>
              μ ${halite.mu.toFixed(2)} ± ${(halite.sigma * 3).toFixed(2)} · Avg ${halite.avg_ships.toFixed(0)} ships
            </div>
            <button type="button" class="btn-ghost btn-sm" id="dos-watch-halite">Watch ${esc(halite.bot_name)} Replays →</button>
          ` : `<p style="margin:0;font-size:13px;color:var(--ink-3)">No bot entered in the 340-match Halite II tournament.</p>`}
        </div>
      </div>

      <div class="dossier-card">
        <div class="dossier-card-head">
          <span class="panel-kicker" style="color:var(--violet)">WEBSITE DESIGN BENCHMARK</span>
          <span class="dossier-score" style="color:var(--violet)">${website ? (website.status === "scored" && typeof website.score === "number" ? `${fmtScore(website.score)} / 10` : "Ready to Score") : "Queued"}</span>
        </div>
        ${website ? `
          <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
            <div>
              <div style="font-family:var(--font-serif);font-size:17px">${esc(website.title || model.name)}</div>
              <p style="margin:4px 0 0;font-size:12.5px;color:var(--ink-2)">${esc(website.summary || "")}</p>
            </div>
            <button type="button" class="btn-primary btn-sm" id="dos-launch-web">Launch Live Design ↗</button>
          </div>
        ` : `<p style="margin:0;font-size:13px;color:var(--ink-3)">Model is in the website generation queue.</p>`}
      </div>
    `;

    $("#dos-inspect-dragon").addEventListener("click", () => {
      $("#dossier-modal").hidden = true;
      const idx = rankedDragons.findIndex((d) => d.id === model.id);
      if (idx >= 0) openLightbox(rankedDragons, idx);
    });

    const playBtn = $("#dos-play-song");
    if (playBtn) {
      playBtn.addEventListener("click", () => {
        playTrackById(model.id, true);
      });
    }

    const watchBtn = $("#dos-watch-halite");
    if (watchBtn && halite) {
      watchBtn.addEventListener("click", () => {
        $("#dossier-modal").hidden = true;
        haliteState.botFilter = "all";
        selectHaliteBotFilter(halite.id);
        $("#halite").scrollIntoView({ behavior: "smooth" });
      });
    }

    const webBtn = $("#dos-launch-web");
    if (webBtn && website) {
      webBtn.addEventListener("click", () => switchToSite(model.id, website));
    }

    $("#dossier-modal").hidden = false;
  }

  $("#dossier-close").addEventListener("click", () => { $("#dossier-modal").hidden = true; });
  $("#dossier-modal").addEventListener("click", (e) => {
    if (e.target === $("#dossier-modal")) $("#dossier-modal").hidden = true;
  });

  // --------------------------------------------------------------------------
  // WIRE ALL CONTROLS & KEYBOARD SHORTCUTS
  // --------------------------------------------------------------------------
  // Section 01 controls
  $$("#overall-suite-filter .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      $$("#overall-suite-filter .seg-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      overallState.suite = btn.dataset.suite;
      renderOverallTable();
    });
  });
  $("#overall-lab-filter").addEventListener("change", (e) => {
    overallState.lab = e.target.value;
    renderOverallTable();
  });
  $("#overall-sort").addEventListener("change", (e) => {
    overallState.sort = e.target.value;
    renderOverallTable();
  });

  // Section 02 controls
  $("#dragon-search").addEventListener("input", (e) => {
    dragonState.search = e.target.value;
    renderDragons();
  });
  $("#dragon-lab-filter").addEventListener("change", (e) => {
    dragonState.lab = e.target.value;
    renderDragons();
  });
  $("#dragon-sort").addEventListener("change", (e) => {
    dragonState.sort = e.target.value;
    renderDragons();
  });
  $$("#dragon-view-toggle .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      $$("#dragon-view-toggle .seg-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      dragonState.view = btn.dataset.view;
      renderDragons();
    });
  });

  // Section 03 controls
  $("#song-sort").addEventListener("change", (e) => {
    songState.sort = e.target.value;
    renderSongList();
  });

  // Section 04 controls
  $("#replay-bot-filter").addEventListener("change", (e) => {
    haliteState.botFilter = e.target.value;
    haliteState.page = 1;
    $("#replay-wins-wrap").hidden = haliteState.botFilter === "all";
    if (haliteState.botFilter === "all") {
      haliteState.winsOnly = false;
      $("#replay-wins-only").checked = false;
    }
    renderHaliteLeaderboard();
    renderReplayList();
  });
  $$("#replay-mode-filter .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      $$("#replay-mode-filter .seg-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      haliteState.modeFilter = btn.dataset.mode;
      haliteState.page = 1;
      renderReplayList();
    });
  });
  $("#replay-wins-only").addEventListener("change", (e) => {
    haliteState.winsOnly = e.target.checked;
    haliteState.page = 1;
    renderReplayList();
  });
  $("#replay-search").addEventListener("input", (e) => {
    haliteState.search = e.target.value;
    haliteState.page = 1;
    renderReplayList();
  });
  $("#replay-prev-page").addEventListener("click", () => {
    if (haliteState.page > 1) {
      haliteState.page--;
      renderReplayList();
    }
  });
  $("#replay-next-page").addEventListener("click", () => {
    haliteState.page++;
    renderReplayList();
  });

  $$("#halite-quick-picks .pill-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const preset = btn.dataset.preset;
      let target = null;
      if (preset === "top4p") {
        target = haliteReplays.find((m) => m.id === "m002") || haliteReplays.find((m) => m.num_players === 4);
      } else if (preset === "opus-psyho") {
        target = haliteReplays.find((m) => m.id === "m021") || haliteReplays.find((m) => m.players.some((p) => p.bot_id === "human-fakepsyho"));
      } else if (preset === "random" && haliteReplays.length) {
        target = haliteReplays[Math.floor(Math.random() * haliteReplays.length)];
      }
      if (target) mountMatch(target);
    });
  });

  // Global keyboard shortcuts
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeLightbox();
      $("#compare-modal").hidden = true;
      $("#dossier-modal").hidden = true;
      return;
    }
    if (!$("#lightbox-modal").hidden) {
      if (e.key === "ArrowLeft") {
        lbIdx = (lbIdx - 1 + lbList.length) % lbList.length;
        renderLightbox();
      } else if (e.key === "ArrowRight") {
        lbIdx = (lbIdx + 1) % lbList.length;
        renderLightbox();
      }
    }
  });

  // --------------------------------------------------------------------------
  // INITIALIZE ALL SECTIONS
  // --------------------------------------------------------------------------
  populateLabDropdowns();
  renderHero();
  renderOverallTable();
  renderScatterPlot();
  renderLabStandings();
  renderDragons();
  syncDeckMetadata();
  renderSongList();
  startVisualizer();
  initHaliteSection();
  renderWebsitesSection();
  renderBoycottedArchive();
})();
