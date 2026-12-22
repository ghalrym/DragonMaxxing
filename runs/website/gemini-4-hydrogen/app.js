(function () {
  "use strict";

  const DATA = window.DRAGONMAXING_DATA || {};
  const HALITE = window.HALITE2_DATA || { leaderboard: [], replays: [], total_matches: 0 };

  const MODELS = Array.isArray(DATA.models) ? DATA.models : [];
  const SONGS = DATA.songs || {};
  const WEBSITES = DATA.websites || {};
  const EXTRA_BOTS = Array.isArray(DATA.haliteExtraBots) ? DATA.haliteExtraBots : [];
  const BOYCOTTED_SET = new Set(Array.isArray(DATA.boycottedIds) ? DATA.boycottedIds : []);
  const LOGOS = DATA.logos || {};
  const BRANDING = DATA.branding || {};

  const LAB_LABELS = {
    google: "Google",
    openai: "OpenAI",
    anthropic: "Anthropic",
    qwen: "Qwen",
    moonshot: "Moonshot",
    xai: "xAI",
    amazon: "Amazon",
    meta: "Meta",
    mistral: "Mistral",
    strata: "Strata",
    zhipu: "Zhipu",
    human: "Human",
    halite: "Halite II"
  };

  const LAB_COLORS = {
    google: "#4de2d8",
    openai: "#44d68c",
    anthropic: "#ff8c5a",
    qwen: "#a97dff",
    moonshot: "#6ba4ff",
    xai: "#f3f1ec",
    amazon: "#f5b942",
    meta: "#58a6ff",
    mistral: "#ff5c38",
    strata: "#9e9b95",
    human: "#d48cff",
    halite: "#7a8599"
  };

  const ACTIVE_MODELS = MODELS.filter((m) => !BOYCOTTED_SET.has(m.id));
  const ARCHIVED_MODELS = MODELS.filter((m) => BOYCOTTED_SET.has(m.id));
  const MODEL_MAP = new Map(MODELS.map((m) => [m.id, m]));
  const EXTRA_BOT_MAP = new Map(EXTRA_BOTS.map((b) => [b.id, b]));
  const HALITE_MAP = new Map((HALITE.leaderboard || []).map((b, idx) => [b.id, { ...b, rank: idx + 1 }]));

  // Application State
  const state = {
    labFilter: "all",
    overallSearch: "",
    overallSort: "avg",
    overallView: "table",
    dragonSort: "score-desc",
    dragonView: "gallery",
    compareIds: [],
    songSort: "score-desc",
    haliteView: "split",
    replayBot: "all",
    replayMode: "all",
    replaySearch: "",
    replayPage: 1,
    replayPageSize: 12,
    activeMatchId: null,
    lightboxList: [],
    lightboxIndex: -1,
    currentTrackId: null,
    playlistQueue: [],
    isPlaying: false
  };

  // Audio player state
  const audioEl = new Audio();
  audioEl.preload = "metadata";
  let haliteCleanup = null;
  let haliteMountSeq = 0;

  // =========================================================================
  // Utilities
  // =========================================================================
  function esc(str) {
    if (str == null) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtScore(val) {
    if (typeof val !== "number" || Number.isNaN(val)) return "—";
    return Number.isInteger(val) ? val.toFixed(1) : String(Math.round(val * 100) / 100);
  }

  function fmtTimeSec(sec) {
    if (!Number.isFinite(sec) || sec < 0) return "0:00";
    const s = Math.floor(sec);
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  }

  function parseDurationSeconds(str) {
    if (!str || typeof str !== "string") return Number.POSITIVE_INFINITY;
    const s = str.trim().toLowerCase();
    if (s === "1h+") return 3601;
    let total = 0;
    const h = s.match(/(\d+)\s*h/);
    const m = s.match(/(\d+)\s*m/);
    const sec = s.match(/(\d+)\s*s/);
    if (h) total += Number(h[1]) * 3600;
    if (m) total += Number(m[1]) * 60;
    if (sec) total += Number(sec[1]);
    return total > 0 ? total : Number.POSITIVE_INFINITY;
  }

  function labLogo(lab) {
    return LOGOS[lab] || "";
  }

  function getEntityMeta(id) {
    if (MODEL_MAP.has(id)) {
      const m = MODEL_MAP.get(id);
      return { id: m.id, name: m.name, lab: m.lab, isHuman: false };
    }
    if (EXTRA_BOT_MAP.has(id)) {
      const b = EXTRA_BOT_MAP.get(id);
      return { id: b.id, name: b.name, lab: b.lab || "human", isHuman: true };
    }
    return { id, name: id, lab: "halite", isHuman: false };
  }

  function computeCompositeRows() {
    return ACTIVE_MODELS.map((m) => {
      const dragonScore = m.status === "scored" && typeof m.score === "number" ? m.score : null;
      const song = SONGS[m.id] || null;
      const songScore = song && song.status === "scored" && typeof song.score === "number" ? song.score : null;
      const web = WEBSITES[m.id] || null;
      const webScore = web && web.status === "scored" && typeof web.score === "number" ? web.score : null;
      const halite = HALITE_MAP.get(m.id) || null;

      const scoredVals = [dragonScore, songScore, webScore].filter((v) => v !== null);
      const totalPts = scoredVals.reduce((acc, v) => acc + v, 0);
      const avg = scoredVals.length > 0 ? totalPts / scoredVals.length : 0;

      return {
        model: m,
        dragonScore,
        song,
        songScore,
        web,
        webScore,
        halite,
        haliteScore: halite ? halite.rank_score : null,
        scoredCount: scoredVals.length,
        totalPts,
        avg
      };
    });
  }

  // =========================================================================
  // Branding & Hero Initialization
  // =========================================================================
  function applyBranding() {
    if (BRANDING.favicon) {
      const fav = document.getElementById("dm-favicon");
      if (fav) fav.href = BRANDING.favicon;
    }
    if (BRANDING.logoTransparent) {
      const hLogo = document.getElementById("brand-logo-header");
      if (hLogo) hLogo.src = BRANDING.logoTransparent;
    }
    if (BRANDING.logo) {
      const fLogo = document.getElementById("brand-logo-footer");
      if (fLogo) fLogo.src = BRANDING.logo;
    }
    const tagEl = document.getElementById("footer-tagline");
    if (tagEl && BRANDING.tagline) tagEl.textContent = BRANDING.tagline;

    const upd = document.getElementById("hero-updated");
    if (upd && HALITE.updated_at) {
      upd.textContent = `SYNCED ${HALITE.updated_at.slice(0, 10)}`;
    }
  }

  function renderHeroAndFilters() {
    const scoredSongs = ACTIVE_MODELS.filter((m) => SONGS[m.id] && SONGS[m.id].status === "scored");
    const strip = document.getElementById("hero-telemetry-strip");
    strip.innerHTML = `
      <a href="#overall" class="telem-stat">
        <div class="telem-val">${ACTIVE_MODELS.length}</div>
        <div class="telem-lbl">Active Models</div>
      </a>
      <a href="#dragon" class="telem-stat">
        <div class="telem-val">${ACTIVE_MODELS.length}</div>
        <div class="telem-lbl">3D Dragons</div>
      </a>
      <a href="#song" class="telem-stat">
        <div class="telem-val">${scoredSongs.length}</div>
        <div class="telem-lbl">30s Compositions</div>
      </a>
      <a href="#halite" class="telem-stat">
        <div class="telem-val">${HALITE.total_matches || 0}</div>
        <div class="telem-lbl">Halite II Matches</div>
      </a>
    `;

    // Lab filter chips
    const labs = Array.from(new Set(ACTIVE_MODELS.map((m) => m.lab)));
    const chipsWrap = document.getElementById("global-lab-chips");
    chipsWrap.innerHTML = [
      `<button type="button" class="lab-chip ${state.labFilter === "all" ? "active" : ""}" data-lab="all">All Labs</button>`,
      ...labs.map((lab) => `
        <button type="button" class="lab-chip ${state.labFilter === lab ? "active" : ""}" data-lab="${esc(lab)}">
          <span class="lab-ico">${labLogo(lab)}</span>
          <span>${esc(LAB_LABELS[lab] || lab)}</span>
        </button>
      `)
    ].join("");

    // Apex Leaders 2x2 Spotlight
    const compositeTop = computeCompositeRows().sort((a, b) => b.avg - a.avg || b.totalPts - a.totalPts)[0];
    const dragonTop = [...ACTIVE_MODELS].sort((a, b) => (b.score || 0) - (a.score || 0))[0];
    const songTopEntry = Object.entries(SONGS)
      .filter(([id, s]) => !BOYCOTTED_SET.has(id) && s.status === "scored" && s.audio)
      .sort((a, b) => (b[1].score || 0) - (a[1].score || 0))[0];
    const songTopModel = songTopEntry ? MODEL_MAP.get(songTopEntry[0]) : null;
    const haliteTopAI = (HALITE.leaderboard || []).find((b) => MODEL_MAP.has(b.id) && !BOYCOTTED_SET.has(b.id));
    const haliteTopMeta = haliteTopAI ? getEntityMeta(haliteTopAI.id) : null;

    const apexGrid = document.getElementById("apex-grid");
    apexGrid.innerHTML = `
      ${compositeTop ? `
      <div class="apex-card" data-apex-dossier="${esc(compositeTop.model.id)}">
        <div class="apex-card-top">
          <span class="apex-tag">#1 Composite</span>
          <span class="apex-score">${fmtScore(compositeTop.avg)}<span class="mono-dim">/10</span></span>
        </div>
        <div class="apex-model">
          <span class="lab-badge" style="width:20px;height:20px">${labLogo(compositeTop.model.lab)}</span>
          <span>${esc(compositeTop.model.name)}</span>
        </div>
        <div class="apex-sub">Dragon ${fmtScore(compositeTop.dragonScore)} · Song ${fmtScore(compositeTop.songScore)}</div>
        <div class="apex-cta">Inspect Dossier →</div>
      </div>` : ""}

      ${dragonTop ? `
      <div class="apex-card" data-apex-dragon="${esc(dragonTop.id)}">
        <div class="apex-card-top">
          <span class="apex-tag">#1 3D Dragon</span>
          <span class="apex-score">${fmtScore(dragonTop.score)}<span class="mono-dim">/10</span></span>
        </div>
        <img class="apex-thumb" src="${esc(dragonTop.img)}" alt="${esc(dragonTop.dragon)}">
        <div class="apex-model">${esc(dragonTop.name)}</div>
        <div class="apex-sub">${esc(dragonTop.dragon)}</div>
      </div>` : ""}

      ${songTopEntry && songTopModel ? `
      <div class="apex-card" data-apex-song="${esc(songTopEntry[0])}">
        <div class="apex-card-top">
          <span class="apex-tag">#1 30s Song</span>
          <span class="apex-score">${fmtScore(songTopEntry[1].score)}<span class="mono-dim">/10</span></span>
        </div>
        <div class="apex-model">
          <span class="lab-badge" style="width:20px;height:20px">${labLogo(songTopModel.lab)}</span>
          <span>${esc(songTopModel.name)}</span>
        </div>
        <div class="apex-sub">♪ ${esc(songTopEntry[1].title)} (${esc(songTopEntry[1].duration)})</div>
        <div class="apex-cta">▶ Play Track</div>
      </div>` : ""}

      ${haliteTopAI && haliteTopMeta ? `
      <div class="apex-card" data-apex-halite="${esc(haliteTopAI.id)}">
        <div class="apex-card-top">
          <span class="apex-tag">#1 Halite II AI</span>
          <span class="apex-score">${haliteTopAI.rank_score.toFixed(2)}</span>
        </div>
        <div class="apex-model">
          <span class="lab-badge" style="width:20px;height:20px">${labLogo(haliteTopMeta.lab)}</span>
          <span>${esc(haliteTopMeta.name)}</span>
        </div>
        <div class="apex-sub">${esc(haliteTopAI.bot_name)} · ${haliteTopAI.win_rate.toFixed(1)}% WR · ${Math.round(haliteTopAI.avg_damage).toLocaleString()} dmg</div>
        <div class="apex-cta">Watch Replays →</div>
      </div>` : ""}
    `;
  }

  // =========================================================================
  // Section 01: Overall Leaderboard & 2D Matrix Scatter
  // =========================================================================
  function renderOverall() {
    let rows = computeCompositeRows();
    if (state.labFilter !== "all") {
      rows = rows.filter((r) => r.model.lab === state.labFilter);
    }
    const q = state.overallSearch.trim().toLowerCase();
    if (q) {
      rows = rows.filter(
        (r) =>
          r.model.name.toLowerCase().includes(q) ||
          r.model.dragon.toLowerCase().includes(q) ||
          (LAB_LABELS[r.model.lab] || r.model.lab).toLowerCase().includes(q)
      );
    }

    rows.sort((a, b) => {
      switch (state.overallSort) {
        case "total":
          return b.totalPts - a.totalPts || b.avg - a.avg;
        case "dragon":
          return (b.dragonScore ?? -1) - (a.dragonScore ?? -1);
        case "song":
          return (b.songScore ?? -1) - (a.songScore ?? -1);
        case "halite":
          return (b.haliteScore ?? -99) - (a.haliteScore ?? -99);
        case "name":
          return a.model.name.localeCompare(b.model.name);
        case "avg":
        default:
          return b.avg - a.avg || b.totalPts - a.totalPts || (b.haliteScore ?? -99) - (a.haliteScore ?? -99);
      }
    });

    const tbody = document.getElementById("overall-tbody");
    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;padding:28px;color:var(--text-muted)">No active models match your filter.</td></tr>`;
    } else {
      tbody.innerHTML = rows
        .map((r, idx) => {
          const rank = idx + 1;
          const rankCls = rank <= 3 ? `rank-badge rank-${rank}` : "rank-badge";
          const dragonPct = r.dragonScore !== null ? Math.min(100, r.dragonScore * 10) : 0;
          const songPct = r.songScore !== null ? Math.min(100, r.songScore * 10) : 0;

          let songCell;
          if (r.songScore !== null) {
            const isDnf = r.song && r.song.duration === "DNF";
            songCell = `
              <div class="score-cell-wrap">
                <span class="score-num">${fmtScore(r.songScore)} ${isDnf ? '<span class="status-tag tag-dnf">DNF</span>' : ""}</span>
                <div class="score-bar-track"><div class="score-bar-fill score-bar-cyan" style="width:${songPct}%"></div></div>
              </div>`;
          } else {
            songCell = `<span class="status-tag tag-queue">Queued</span>`;
          }

          let webCell;
          if (r.webScore !== null) {
            webCell = `<span class="score-num">${fmtScore(r.webScore)}</span>`;
          } else if (r.web) {
            webCell = `<span class="status-tag tag-ready">Ready</span>`;
          } else {
            webCell = `<span class="status-tag tag-queue">Queued</span>`;
          }

          const haliteCell = r.halite
            ? `<span class="score-num" style="color:var(--emerald)">${r.halite.rank_score.toFixed(2)}</span><div class="mono-dim">#${r.halite.rank} · ${r.halite.win_rate.toFixed(0)}% WR</div>`
            : `<span class="mono-dim">—</span>`;

          return `
            <tr class="clickable-row" data-dossier-id="${esc(r.model.id)}">
              <td class="col-rank"><span class="${rankCls}">${rank}</span></td>
              <td>
                <div class="model-cell">
                  <span class="lab-badge">${labLogo(r.model.lab)}</span>
                  <div>
                    <div class="model-name-main">${esc(r.model.name)}</div>
                    <div class="model-name-sub">${esc(LAB_LABELS[r.model.lab] || r.model.lab)} · ${esc(r.model.dragon)}</div>
                  </div>
                </div>
              </td>
              <td class="num">
                <div class="score-cell-wrap">
                  <span class="score-num">${fmtScore(r.dragonScore)}</span>
                  <div class="score-bar-track"><div class="score-bar-fill" style="width:${dragonPct}%"></div></div>
                </div>
              </td>
              <td class="num">${songCell}</td>
              <td class="num">${webCell}</td>
              <td class="num">${haliteCell}</td>
              <td class="num">
                <span class="composite-pill">${fmtScore(r.avg)}</span>
                <div class="mono-dim" style="margin-top:3px">${r.scoredCount}/3 trials</div>
              </td>
            </tr>
          `;
        })
        .join("");
    }

    renderScatterPlot(rows);
  }

  function renderScatterPlot(rows) {
    const wrap = document.getElementById("overall-scatter-wrap");
    const legend = document.getElementById("matrix-legend");

    const labsPresent = Array.from(new Set(rows.map((r) => r.model.lab)));
    legend.innerHTML = labsPresent
      .map((lab) => `<span class="legend-item"><span class="legend-dot" style="background:${LAB_COLORS[lab] || "#999"}"></span>${esc(LAB_LABELS[lab] || lab)}</span>`)
      .join("");

    const W = 940;
    const H = 430;
    const padL = 56;
    const padR = 130;
    const padT = 26;
    const padB = 46;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const xAt = (s) => padL + (s / 10) * plotW;
    const yAt = (s) => padT + plotH - (s / 10) * plotH;

    const gridLines = [0, 2, 4, 6, 8, 10]
      .map((v) => {
        const x = xAt(v);
        const y = yAt(v);
        return `
          <line x1="${x}" y1="${padT}" x2="${x}" y2="${padT + plotH}" stroke="rgba(243,241,236,0.07)" />
          <line x1="${padL}" y1="${y}" x2="${padL + plotW}" y2="${y}" stroke="rgba(243,241,236,0.07)" />
          <text x="${x}" y="${padT + plotH + 18}" fill="#6f6c66" font-size="11" font-family="monospace" text-anchor="middle">${v}</text>
          <text x="${padL - 10}" y="${y + 4}" fill="#6f6c66" font-size="11" font-family="monospace" text-anchor="end">${v}</text>
        `;
      })
      .join("");

    // Diagonal parity guide
    const diag = `<line x1="${xAt(0)}" y1="${yAt(0)}" x2="${xAt(10)}" y2="${yAt(10)}" stroke="rgba(255,74,28,0.2)" stroke-dasharray="4 4"/>`;

    // Separate points with song score vs dragon-only
    let noSongIdx = 0;
    const points = rows
      .map((r) => {
        const dx = r.dragonScore ?? 0;
        const hasSong = r.songScore !== null;
        const cx = hasSong ? xAt(dx) : padL + plotW + 46 + (noSongIdx % 2) * 34;
        const cy = hasSong ? yAt(r.songScore) : padT + 26 + Math.floor(noSongIdx++ / 2) * 32;
        const col = LAB_COLORS[r.model.lab] || "#f3f1ec";
        const rad = r.halite ? 8 : 6.5;
        return `
          <g class="scatter-pt" data-model-id="${esc(r.model.id)}" style="cursor:pointer">
            <circle cx="${cx}" cy="${cy}" r="${rad + 4}" fill="${col}" fill-opacity="0.14"/>
            <circle cx="${cx}" cy="${cy}" r="${rad}" fill="${col}" stroke="#0a0a0d" stroke-width="1.5"/>
            <text x="${cx}" y="${cy - rad - 5}" fill="#d6d3cc" font-size="10" font-family="sans-serif" text-anchor="middle">${esc(r.model.name.replace(/^(Claude|Gemini|GPT|Amazon|Mistral)\s+/i, ""))}</text>
          </g>
        `;
      })
      .join("");

    wrap.innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" width="100%" style="min-width:680px;display:block">
        ${gridLines}
        ${diag}
        <rect x="${padL + plotW + 16}" y="${padT}" width="${padR - 24}" height="${plotH}" rx="8" fill="rgba(255,255,255,0.02)" stroke="rgba(255,255,255,0.07)" stroke-dasharray="3 3"/>
        <text x="${padL + plotW + (padR - 8) / 2}" y="${padT + 14}" fill="#6f6c66" font-size="10" font-family="monospace" text-anchor="middle">NO SONG YET</text>
        <text x="${padL + plotW / 2}" y="${H - 6}" fill="#a6a29a" font-size="11.5" font-family="monospace" text-anchor="middle">3D DRAGON SCORE (0–10)</text>
        <text x="16" y="${padT + plotH / 2}" fill="#a6a29a" font-size="11.5" font-family="monospace" text-anchor="middle" transform="rotate(-90 16 ${padT + plotH / 2})">30S SONG SCORE (0–10)</text>
        ${points}
      </svg>
      <div id="scatter-tooltip" class="chart-tooltip hidden"></div>
    `;

    const tip = wrap.querySelector("#scatter-tooltip");
    wrap.querySelectorAll(".scatter-pt").forEach((g) => {
      const id = g.getAttribute("data-model-id");
      const row = rows.find((x) => x.model.id === id);
      if (!row) return;
      g.addEventListener("mouseenter", () => {
        tip.innerHTML = `
          <div style="font-weight:700;margin-bottom:4px">${esc(row.model.name)}</div>
          <div style="color:var(--text-muted)">3D Dragon: <b>${fmtScore(row.dragonScore)}/10</b></div>
          <div style="color:var(--text-muted)">30s Song: <b>${row.songScore !== null ? fmtScore(row.songScore) + "/10" : "Queued"}</b></div>
          <div style="color:var(--text-muted)">Halite II: <b>${row.halite ? row.halite.rank_score.toFixed(2) : "—"}</b></div>
        `;
        tip.classList.remove("hidden");
      });
      g.addEventListener("mousemove", (e) => {
        const rect = wrap.getBoundingClientRect();
        tip.style.left = `${Math.min(rect.width - 200, Math.max(8, e.clientX - rect.left + 14))}px`;
        tip.style.top = `${Math.max(8, e.clientY - rect.top - 48)}px`;
      });
      g.addEventListener("mouseleave", () => tip.classList.add("hidden"));
      g.addEventListener("click", () => openDossierModal(id));
    });
  }

  // =========================================================================
  // Section 02: 3D Dragon Benchmark
  // =========================================================================
  function getFilteredSortedDragons() {
    let list = [...ACTIVE_MODELS];
    if (state.labFilter !== "all") {
      list = list.filter((m) => m.lab === state.labFilter);
    }
    list.sort((a, b) => {
      switch (state.dragonSort) {
        case "score-asc":
          return (a.score || 0) - (b.score || 0);
        case "time-asc":
          return parseDurationSeconds(a.time) - parseDurationSeconds(b.time);
        case "time-desc": {
          const ta = parseDurationSeconds(a.time);
          const tb = parseDurationSeconds(b.time);
          if (!Number.isFinite(ta) && !Number.isFinite(tb)) return 0;
          if (!Number.isFinite(ta)) return 1;
          if (!Number.isFinite(tb)) return -1;
          return tb - ta;
        }
        case "date-desc":
          return String(b.date).localeCompare(String(a.date)) || (b.score || 0) - (a.score || 0);
        case "score-desc":
        default:
          return (b.score || 0) - (a.score || 0) || parseDurationSeconds(a.time) - parseDurationSeconds(b.time);
      }
    });
    return list;
  }

  function renderDragons() {
    const list = getFilteredSortedDragons();
    state.lightboxList = list;

    // Global rank map by score desc across active models
    const rankOrder = [...ACTIVE_MODELS].sort((a, b) => (b.score || 0) - (a.score || 0));
    const rankById = new Map(rankOrder.map((m, i) => [m.id, i + 1]));

    const galleryEl = document.getElementById("dragon-gallery-grid");
    const tableWrap = document.getElementById("dragon-table-wrap");
    const compareTray = document.getElementById("dragon-compare-tray");

    document.getElementById("compare-count").textContent = String(state.compareIds.length);
    if (state.dragonView === "compare" || state.compareIds.length > 0) {
      compareTray.classList.toggle("hidden", state.dragonView !== "compare" && state.compareIds.length === 0);
    } else {
      compareTray.classList.add("hidden");
    }

    galleryEl.classList.toggle("hidden", state.dragonView === "table");
    tableWrap.classList.toggle("hidden", state.dragonView !== "table");

    // Gallery cards
    galleryEl.innerHTML = list
      .map((m, idx) => {
        const rk = rankById.get(m.id) || idx + 1;
        const fitCls = m.fit ? ` ${esc(m.fit)}` : "";
        const isCmp = state.compareIds.includes(m.id);
        return `
          <article class="dragon-card">
            <div class="dragon-frame${fitCls}" data-lightbox-idx="${idx}" title="Click to inspect full render">
              <img src="${esc(m.img)}" alt="${esc(m.dragon)} by ${esc(m.name)}">
              <span class="dragon-rank-pill">#${rk}</span>
              <span class="dragon-score-pill">${fmtScore(m.score)}<span class="mono-dim">/10</span></span>
            </div>
            <div class="dragon-body">
              <div class="dragon-model-row">
                <span class="dragon-model-tag">${labLogo(m.lab)} <span>${esc(m.name)}</span></span>
                <span class="dragon-time">${esc(m.time || "—")}</span>
              </div>
              <h3 class="dragon-title">${esc(m.dragon)}</h3>
              <p class="dragon-summary">${esc(m.summary)}</p>
              <div class="dragon-actions">
                <button type="button" class="compare-toggle ${isCmp ? "selected" : ""}" data-compare-id="${esc(m.id)}">
                  ${isCmp ? "✓ In Compare" : "+ Compare"}
                </button>
                <button type="button" class="btn-ghost-sm" data-dossier-id="${esc(m.id)}">Dossier →</button>
              </div>
            </div>
          </article>
        `;
      })
      .join("");

    // Compare tray
    const cmpGrid = document.getElementById("dragon-compare-grid");
    if (state.compareIds.length === 0) {
      cmpGrid.innerHTML = `<div class="mono-dim" style="padding:14px">Pick up to 3 dragons using the “+ Compare” buttons below.</div>`;
    } else {
      cmpGrid.innerHTML = state.compareIds
        .map((id) => {
          const m = MODEL_MAP.get(id);
          if (!m) return "";
          const fitStyle = m.fit ? "object-fit:contain" : "object-fit:cover";
          return `
            <div class="compare-slot">
              <img src="${esc(m.img)}" alt="${esc(m.dragon)}" style="${fitStyle}">
              <div class="compare-slot-body">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px">
                  <strong>${esc(m.name)}</strong>
                  <span class="dragon-score-pill" style="position:static">${fmtScore(m.score)}/10</span>
                </div>
                <div style="font-size:13px;font-weight:600;margin-bottom:4px">${esc(m.dragon)}</div>
                <div class="mono-dim" style="margin-bottom:6px">Build: ${esc(m.time || "—")} · ${esc(m.date)}</div>
                <p style="margin:0;font-size:12px;color:var(--text-muted)">${esc(m.summary)}</p>
              </div>
            </div>
          `;
        })
        .join("");
    }

    // Table view
    const tbody = document.getElementById("dragon-tbody");
    tbody.innerHTML = list
      .map((m, idx) => {
        const rk = rankById.get(m.id) || idx + 1;
        return `
          <tr class="clickable-row" data-lightbox-idx="${idx}">
            <td class="col-rank"><span class="rank-badge ${rk <= 3 ? "rank-" + rk : ""}">${rk}</span></td>
            <td>
              <div class="model-cell">
                <span class="lab-badge">${labLogo(m.lab)}</span>
                <div>
                  <div class="model-name-main">${esc(m.name)}</div>
                  <div class="model-name-sub">${esc(LAB_LABELS[m.lab] || m.lab)}</div>
                </div>
              </div>
            </td>
            <td><strong>${esc(m.dragon)}</strong></td>
            <td class="num mono-time">${esc(m.time || "—")}</td>
            <td class="num mono-dim">${esc(m.date)}</td>
            <td class="num"><span class="score-num">${fmtScore(m.score)}</span></td>
          </tr>
        `;
      })
      .join("");
  }

  // =========================================================================
  // Section 03: 30s Song Benchmark & Audio Deck
  // =========================================================================
  function getSongEntries() {
    let entries = Object.entries(SONGS)
      .filter(([id]) => !BOYCOTTED_SET.has(id) && MODEL_MAP.has(id))
      .map(([id, song]) => ({ id, model: MODEL_MAP.get(id), ...song }));

    if (state.labFilter !== "all") {
      entries = entries.filter((e) => e.model.lab === state.labFilter);
    }

    entries.sort((a, b) => {
      switch (state.songSort) {
        case "score-asc":
          return (a.score || 0) - (b.score || 0);
        case "time-asc":
          return parseDurationSeconds(a.time) - parseDurationSeconds(b.time);
        case "title":
          return a.title.localeCompare(b.title);
        case "score-desc":
        default:
          return (b.score || 0) - (a.score || 0) || parseDurationSeconds(a.time) - parseDurationSeconds(b.time);
      }
    });
    return entries;
  }

  function renderSongs() {
    const entries = getSongEntries();
    state.playlistQueue = entries.filter((e) => Boolean(e.audio)).map((e) => e.id);

    const grid = document.getElementById("song-grid");
    grid.innerHTML = entries
      .map((e) => {
        const isPlay = state.currentTrackId === e.id && state.isPlaying;
        const isDnf = !e.audio || e.duration === "DNF";
        return `
          <article class="song-card ${isPlay ? "is-playing" : ""} ${isDnf ? "is-dnf" : ""}" data-song-card="${esc(e.id)}">
            <div class="song-top">
              <button type="button" class="song-play-trigger" data-play-song="${esc(e.id)}" ${isDnf ? "disabled" : ""} aria-label="${isPlay ? "Pause" : "Play"} ${esc(e.title)}">
                ${isDnf ? "✕" : isPlay ? "❚❚" : "▶"}
              </button>
              <div class="song-title-block">
                <div class="song-title">${esc(e.title)}</div>
                <div class="song-artist">${labLogo(e.model.lab)} <span>${esc(e.model.name)}</span></div>
              </div>
              <div class="song-score-badge">${fmtScore(e.score)}<span class="mono-dim">/10</span></div>
            </div>
            <p class="song-summary">${esc(e.summary)}</p>
            <div class="song-foot">
              <span>${isDnf ? '<span class="status-tag tag-dnf">DNF</span>' : `♪ ${esc(e.duration)}`}</span>
              <span>Compose: ${esc(e.time)}</span>
              <span>${esc(e.date)}</span>
            </div>
          </article>
        `;
      })
      .join("");

    // Queued models (active models not in SONGS)
    const queued = ACTIVE_MODELS.filter((m) => !SONGS[m.id]);
    document.getElementById("song-queue-count").textContent = String(queued.length);
    document.getElementById("song-queue-chips").innerHTML = queued
      .map(
        (m) => `
        <span class="queue-chip">
          ${labLogo(m.lab)}
          <span>${esc(m.name)}</span>
          <span class="status-tag tag-queue">generate</span>
        </span>
      `
      )
      .join("");
  }

  function playSongById(id) {
    const song = SONGS[id];
    const model = MODEL_MAP.get(id);
    if (!song || !song.audio || !model) return;

    if (state.currentTrackId === id) {
      if (audioEl.paused) {
        audioEl.play().catch(() => {});
      } else {
        audioEl.pause();
      }
      return;
    }

    state.currentTrackId = id;
    audioEl.src = song.audio;
    audioEl.currentTime = 0;
    audioEl.play().catch(() => {});
    updateDeckMeta();
    renderSongs();
  }

  function updateDeckMeta() {
    const id = state.currentTrackId;
    const song = id ? SONGS[id] : null;
    const model = id ? MODEL_MAP.get(id) : null;
    const titleEl = document.getElementById("deck-title");
    const subEl = document.getElementById("deck-sub");
    const playBtn = document.getElementById("deck-play");
    const miniPlay = document.getElementById("mini-play-btn");

    if (song && model) {
      titleEl.textContent = song.title;
      subEl.textContent = `${model.name} · Score ${fmtScore(song.score)}/10 · ${song.duration}`;
      document.getElementById("mini-title").textContent = song.title;
      document.getElementById("mini-artist").textContent = `${model.name} · ${fmtScore(song.score)}/10`;
    }
    const sym = state.isPlaying ? "❚❚" : "▶";
    playBtn.textContent = sym;
    miniPlay.textContent = sym;
  }

  function stepPlaylist(dir) {
    const q = state.playlistQueue;
    if (!q.length) return;
    if (!state.currentTrackId) {
      playSongById(q[0]);
      return;
    }
    const idx = q.indexOf(state.currentTrackId);
    const nextIdx = (idx + dir + q.length) % q.length;
    playSongById(q[nextIdx]);
  }

  // Harmonic spectrum canvas (offline-safe & synced to playback state)
  function startDeckVisualizer() {
    const canvas = document.getElementById("deck-canvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const bars = 48;
    let phase = 0;

    function tick() {
      phase += state.isPlaying ? 0.095 : 0.018;
      const w = canvas.width;
      const h = canvas.height;
      ctx.clearRect(0, 0, w, h);

      const barW = w / bars;
      const progress = audioEl.duration > 0 ? audioEl.currentTime / audioEl.duration : 0;

      for (let i = 0; i < bars; i++) {
        const norm = i / bars;
        const amp = state.isPlaying
          ? 0.25 + 0.65 * Math.abs(Math.sin(phase + i * 0.42) * Math.cos(phase * 0.65 - i * 0.19))
          : 0.08 + 0.08 * Math.sin(phase + i * 0.35);
        const bh = Math.max(3, amp * (h - 10));
        const x = i * barW + 1.5;
        const y = (h - bh) / 2;

        ctx.fillStyle = norm <= progress ? "#ff4a1c" : state.isPlaying ? "rgba(243,241,236,0.34)" : "rgba(243,241,236,0.14)";
        ctx.fillRect(x, y, Math.max(2, barW - 3), bh);
      }
      requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  }

  // =========================================================================
  // Section 04: Halite II Tournament & 340-Match Replay Theater
  // =========================================================================
  function renderHaliteLeaderboard() {
    const bots = (HALITE.leaderboard || []).filter((b) => !BOYCOTTED_SET.has(b.id));
    const tbody = document.getElementById("halite-tbody");
    tbody.innerHTML = bots
      .map((b, idx) => {
        const rank = idx + 1;
        const meta = getEntityMeta(b.id);
        const isSel = state.replayBot === b.id;
        return `
          <tr class="clickable-row ${isSel ? "selected-row" : ""}" data-halite-bot="${esc(b.id)}">
            <td class="col-rank"><span class="rank-badge ${rank <= 3 ? "rank-" + rank : ""}">${rank}</span></td>
            <td>
              <div class="model-cell" style="min-width:165px">
                <span class="lab-badge">${labLogo(meta.lab)}</span>
                <div>
                  <div class="model-name-main">
                    ${esc(meta.name)}
                    ${meta.isHuman ? '<span class="status-tag tag-human" style="margin-left:4px">Baseline</span>' : ""}
                  </div>
                  <div class="model-name-sub">${esc(b.bot_name)} · ${esc(b.lang)}</div>
                </div>
              </div>
            </td>
            <td class="num">
              <span class="score-num">${b.rank_score.toFixed(2)}</span>
              <div class="mono-dim">${b.mu.toFixed(1)}±${b.sigma.toFixed(2)}</div>
            </td>
            <td class="num">
              <span class="score-num">${b.win_rate.toFixed(1)}%</span>
              <div class="mono-dim">${b.wins}/${b.games}</div>
            </td>
            <td class="num mono-time">${b.wins_2p}/${b.games_2p} · ${b.wins_4p}/${b.games_4p}</td>
            <td class="num mono-time">${Math.round(b.avg_damage).toLocaleString()}</td>
          </tr>
        `;
      })
      .join("");

    // Populate replay bot filter dropdown
    const sel = document.getElementById("replay-bot-filter");
    const prevVal = state.replayBot;
    sel.innerHTML = [
      `<option value="all">All Bots (${(HALITE.replays || []).length} matches)</option>`,
      ...bots.map((b) => {
        const meta = getEntityMeta(b.id);
        return `<option value="${esc(b.id)}">${esc(meta.name)} (${esc(b.bot_name)})</option>`;
      })
    ].join("");
    sel.value = prevVal;

    renderHaliteTrueSkillSVG(bots);
  }

  function renderHaliteTrueSkillSVG(bots) {
    const wrap = document.getElementById("halite-trueskill-svg");
    const W = 940;
    const rowH = 27;
    const padL = 210;
    const padR = 44;
    const padT = 26;
    const padB = 34;
    const H = padT + padB + bots.length * rowH;

    const minX = -12;
    const maxX = 45;
    const xAt = (v) => padL + ((v - minX) / (maxX - minX)) * (W - padL - padR);

    const ticks = [-10, 0, 10, 20, 30, 40]
      .map((v) => {
        const x = xAt(v);
        return `
          <line x1="${x}" y1="${padT}" x2="${x}" y2="${H - padB}" stroke="${v === 0 ? "rgba(255,255,255,0.2)" : "rgba(255,255,255,0.06)"}"/>
          <text x="${x}" y="${H - 10}" fill="#6f6c66" font-size="11" font-family="monospace" text-anchor="middle">${v}</text>
        `;
      })
      .join("");

    const rowsSvg = bots
      .map((b, i) => {
        const y = padT + i * rowH + rowH / 2;
        const meta = getEntityMeta(b.id);
        const lo = b.mu - 3 * b.sigma;
        const hi = b.mu + 3 * b.sigma;
        const col = meta.isHuman ? "#a97dff" : "#ff4a1c";
        return `
          <g>
            <text x="${padL - 12}" y="${y + 4}" fill="#d6d3cc" font-size="11.5" font-family="sans-serif" text-anchor="end">${i + 1}. ${esc(meta.name)}</text>
            <line x1="${xAt(lo)}" y1="${y}" x2="${xAt(hi)}" y2="${y}" stroke="${col}" stroke-width="3" stroke-opacity="0.45"/>
            <line x1="${xAt(lo)}" y1="${y - 6}" x2="${xAt(lo)}" y2="${y + 6}" stroke="#4de2d8" stroke-width="2"/>
            <circle cx="${xAt(b.mu)}" cy="${y}" r="4" fill="${col}"/>
            <text x="${xAt(hi) + 8}" y="${y + 4}" fill="#a6a29a" font-size="10.5" font-family="monospace">${b.rank_score.toFixed(2)}</text>
          </g>
        `;
      })
      .join("");

    wrap.innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" width="100%" style="min-width:660px;display:block">
        ${ticks}
        ${rowsSvg}
      </svg>
    `;
  }

  function getFilteredReplays() {
    let list = HALITE.replays || [];
    if (state.replayBot !== "all") {
      list = list.filter((m) => m.players.some((p) => p.bot_id === state.replayBot));
    }
    if (state.replayMode !== "all") {
      const np = Number(state.replayMode);
      list = list.filter((m) => m.num_players === np);
    }
    const q = state.replaySearch.trim().toLowerCase();
    if (q) {
      list = list.filter(
        (m) =>
          m.id.toLowerCase().includes(q) ||
          String(m.seed).includes(q) ||
          m.players.some((p) => p.bot_name.toLowerCase().includes(q) || getEntityMeta(p.bot_id).name.toLowerCase().includes(q))
      );
    }
    return list;
  }

  function renderReplayBrowser() {
    const filtered = getFilteredReplays();
    const totalPages = Math.max(1, Math.ceil(filtered.length / state.replayPageSize));
    if (state.replayPage > totalPages) state.replayPage = totalPages;

    const start = (state.replayPage - 1) * state.replayPageSize;
    const pageItems = filtered.slice(start, start + state.replayPageSize);

    document.getElementById("replay-count-badge").textContent = `${filtered.length} matches`;
    document.getElementById("replay-page-info").textContent = `Page ${state.replayPage} / ${totalPages}`;
    document.getElementById("replay-prev-page").disabled = state.replayPage <= 1;
    document.getElementById("replay-next-page").disabled = state.replayPage >= totalPages;

    const listEl = document.getElementById("replay-list");
    if (!pageItems.length) {
      listEl.innerHTML = `<div class="mono-dim" style="padding:18px;text-align:center">No matches found for this filter.</div>`;
      return;
    }

    listEl.innerHTML = pageItems
      .map((m) => {
        const isActive = m.id === state.activeMatchId;
        const sortedP = [...m.players].sort((a, b) => a.rank - b.rank);
        const playersSummary = sortedP
          .map((p) => `${p.rank === 1 ? "★ " : ""}${getEntityMeta(p.bot_id).name}`)
          .join(" vs ");
        return `
          <button type="button" class="replay-item ${isActive ? "active" : ""}" data-match-id="${esc(m.id)}">
            <div class="replay-item-left">
              <div class="replay-item-id">
                <span class="text-ember">${esc(m.id.toUpperCase())}</span>
                <span class="status-tag tag-queue">${m.num_players}P</span>
                <span>${m.dims[0]}×${m.dims[1]}</span>
              </div>
              <div class="replay-item-players">${esc(playersSummary)}</div>
            </div>
            <div class="replay-item-meta">${m.turns} turns</div>
          </button>
        `;
      })
      .join("");
  }

  async function selectReplayMatch(matchId) {
    const match = (HALITE.replays || []).find((m) => m.id === matchId);
    if (!match) return;
    state.activeMatchId = match.id;
    renderReplayBrowser();

    const titleEl = document.getElementById("replay-active-title");
    titleEl.textContent = `${match.id.toUpperCase()} · ${match.num_players}P (${match.dims[0]}×${match.dims[1]}) · ${match.turns} turns`;

    const rosterEl = document.getElementById("replay-active-roster");
    const sortedPlayers = [...match.players].sort((a, b) => a.rank - b.rank);
    rosterEl.innerHTML = sortedPlayers
      .map((p) => {
        const meta = getEntityMeta(p.bot_id);
        return `
          <div class="roster-pill">
            <div class="roster-pill-head">
              <span>#${p.rank} ${esc(meta.name)}</span>
              <span class="mono-dim">${esc(p.bot_name)}</span>
            </div>
            <div class="roster-pill-stats">${p.ships_produced} ships · ${p.damage.toLocaleString()} dmg</div>
          </div>
        `;
      })
      .join("");

    // Clean up previous viewer instance safely
    if (haliteCleanup) {
      haliteCleanup();
      haliteCleanup = null;
    }

    const seq = ++haliteMountSeq;
    const mountEl = document.getElementById("halite-viewer-mount");
    if (typeof window.mountHaliteViewer === "function") {
      const cleanup = await window.mountHaliteViewer(mountEl, match.file);
      if (seq !== haliteMountSeq) {
        // Another match was selected while loading; clean up immediately
        if (typeof cleanup === "function") cleanup();
        return;
      }
      haliteCleanup = typeof cleanup === "function" ? cleanup : null;
    } else {
      mountEl.innerHTML = `<div class="hlt-loading">Halite II viewer script unavailable.</div>`;
    }
  }

  // =========================================================================
  // Section 05: Website Design Benchmark
  // =========================================================================
  function launchWebsiteDesign(modelId, fallbackUrl) {
    if (window.parent && window.parent !== window) {
      window.parent.postMessage({ type: "dragonmaxing:switch-site", siteId: modelId }, "*");
    } else if (fallbackUrl) {
      window.location.href = fallbackUrl;
    }
  }

  function renderWebsites() {
    const entries = Object.entries(WEBSITES).filter(([id]) => !BOYCOTTED_SET.has(id));
    const grid = document.getElementById("websites-grid");

    grid.innerHTML = entries
      .map(([id, w]) => {
        const model = MODEL_MAP.get(id) || { id, name: id, lab: "strata" };
        const isScored = w.status === "scored" && typeof w.score === "number";
        const badge = isScored
          ? `<span class="status-tag tag-scored">Scored · ${fmtScore(w.score)}/10</span>`
          : `<span class="status-tag tag-ready">Ready to Score</span>`;

        return `
          <article class="website-card">
            <div class="website-preview-box">
              ${
                w.preview
                  ? `<img src="${esc(w.preview)}" alt="${esc(w.title)} preview">`
                  : `<div class="website-fallback-art"><span>${esc(w.title)}</span><span class="mono-dim">${esc(model.name)}</span></div>`
              }
            </div>
            <div class="website-body">
              <div class="website-head">
                <div>
                  <div class="dragon-model-tag" style="margin-bottom:4px">${labLogo(model.lab)} <span>${esc(model.name)}</span></div>
                  <h3 class="website-title">${esc(w.title)}</h3>
                </div>
                ${badge}
              </div>
              <p class="song-summary">${esc(w.summary)}</p>
              <div class="website-actions">
                <span class="mono-dim">Built in ${esc(w.time || "—")} · ${esc(w.date || "")}</span>
                <button type="button" class="btn-primary-sm" data-launch-site="${esc(id)}" data-site-url="${esc(w.url || "")}">
                  Launch Design →
                </button>
              </div>
            </div>
          </article>
        `;
      })
      .join("");

    // Queued models
    const queued = ACTIVE_MODELS.filter((m) => !WEBSITES[m.id]);
    document.getElementById("website-queue-count").textContent = String(queued.length);
    document.getElementById("website-queue-chips").innerHTML = queued
      .map(
        (m) => `
        <span class="queue-chip">
          ${labLogo(m.lab)}
          <span>${esc(m.name)}</span>
          <span class="status-tag tag-queue">generate</span>
        </span>
      `
      )
      .join("");
  }

  // =========================================================================
  // Section 06: #boycot-anthropic Archive
  // =========================================================================
  function renderArchive() {
    const grid = document.getElementById("archive-grid");
    grid.innerHTML = ARCHIVED_MODELS.map((m) => {
      const fitStyle = m.fit ? "object-fit:contain" : "object-fit:cover";
      return `
        <article class="archive-card">
          <img class="archive-thumb" src="${esc(m.img)}" alt="${esc(m.dragon)}" style="${fitStyle}">
          <div class="archive-body">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
              <strong style="font-size:14px">${esc(m.name)}</strong>
              <span class="mono-dim">${fmtScore(m.score)}/10</span>
            </div>
            <div style="font-size:13px;color:var(--text-muted)">${esc(m.dragon)} · ${esc(m.time || "—")}</div>
            <div class="mono-dim" style="font-size:11px;margin-top:2px">${esc(m.summary)}</div>
          </div>
        </article>
      `;
    }).join("");
  }

  // =========================================================================
  // Modals: Dragon Lightbox & Unified Model Dossier
  // =========================================================================
  function openLightbox(idx) {
    const list = state.lightboxList;
    if (!list.length || idx < 0 || idx >= list.length) return;
    state.lightboxIndex = idx;
    const m = list[idx];

    document.getElementById("modal-dragon-img").src = m.img;
    document.getElementById("modal-dragon-img").alt = `${m.dragon} by ${m.name}`;
    document.getElementById("modal-dragon-model").innerHTML = `${labLogo(m.lab)} <span>${esc(m.name)} · ${esc(LAB_LABELS[m.lab] || m.lab)}</span>`;
    document.getElementById("modal-dragon-title").textContent = m.dragon;
    document.getElementById("modal-dragon-summary").textContent = m.summary;
    document.getElementById("modal-dragon-metrics").innerHTML = `
      <div class="metric-box"><div class="metric-box-val">${fmtScore(m.score)}/10</div><div class="metric-box-lbl">Score</div></div>
      <div class="metric-box"><div class="metric-box-val">${esc(m.time || "—")}</div><div class="metric-box-lbl">Build Time</div></div>
      <div class="metric-box"><div class="metric-box-val">${esc(m.date)}</div><div class="metric-box-lbl">Date</div></div>
    `;
    document.getElementById("modal-open-dossier").setAttribute("data-dossier-id", m.id);
    document.getElementById("dragon-modal").classList.remove("hidden");
  }

  function closeLightbox() {
    document.getElementById("dragon-modal").classList.add("hidden");
    state.lightboxIndex = -1;
  }

  function openDossierModal(modelId) {
    const m = MODEL_MAP.get(modelId);
    if (!m) return;
    const song = SONGS[modelId];
    const web = WEBSITES[modelId];
    const halite = HALITE_MAP.get(modelId);

    const content = document.getElementById("dossier-content");
    content.innerHTML = `
      <div style="display:flex;align-items:center;gap:12px">
        <span class="lab-badge" style="width:36px;height:36px">${labLogo(m.lab)}</span>
        <div>
          <div class="mono-label">${esc(LAB_LABELS[m.lab] || m.lab)}</div>
          <h3 id="dossier-title" style="margin:2px 0 0;font-size:24px">${esc(m.name)}</h3>
        </div>
      </div>

      <div class="dossier-grid">
        <div class="dossier-box">
          <div class="mono-label text-ember" style="margin-bottom:8px">3D DRAGON</div>
          <img src="${esc(m.img)}" alt="${esc(m.dragon)}" style="width:100%;height:160px;object-fit:${m.fit ? "contain" : "cover"};border-radius:6px;background:#070709;margin-bottom:8px">
          <div style="display:flex;justify-content:space-between;font-weight:700">
            <span>${esc(m.dragon)}</span>
            <span class="mono-time">${fmtScore(m.score)}/10</span>
          </div>
          <p style="font-size:12px;color:var(--text-muted);margin:6px 0 0">${esc(m.summary)}</p>
        </div>

        <div class="dossier-box" style="display:flex;flex-direction:column;gap:10px">
          <div>
            <div class="mono-label text-ember" style="margin-bottom:4px">30S SONG</div>
            ${
              song
                ? `<div style="display:flex;justify-content:space-between;font-weight:650"><span>${esc(song.title)}</span><span class="mono-time">${fmtScore(song.score)}/10</span></div>
                   <p style="font-size:12px;color:var(--text-muted);margin:4px 0 8px">${esc(song.summary)}</p>
                   ${song.audio ? `<button type="button" class="btn-primary-sm" data-play-song="${esc(modelId)}">▶ Play Track (${esc(song.duration)})</button>` : `<span class="status-tag tag-dnf">DNF</span>`}`
                : `<div class="mono-dim">In generation queue</div>`
            }
          </div>

          <div style="border-top:1px solid var(--border);padding-top:10px">
            <div class="mono-label text-ember" style="margin-bottom:4px">HALITE II TOURNAMENT</div>
            ${
              halite
                ? `<div style="display:flex;justify-content:space-between;font-weight:650"><span>#${halite.rank} · ${esc(halite.bot_name)} (${esc(halite.lang)})</span><span class="mono-time">${halite.rank_score.toFixed(2)}</span></div>
                   <div class="mono-dim" style="margin:4px 0 8px">${halite.wins}/${halite.games} wins (${halite.win_rate.toFixed(1)}%) · ${Math.round(halite.avg_damage).toLocaleString()} avg dmg</div>
                   <button type="button" class="btn-ghost-sm" data-jump-halite="${esc(modelId)}">Filter Replays →</button>`
                : `<div class="mono-dim">Not entered in Halite II tournament</div>`
            }
          </div>

          <div style="border-top:1px solid var(--border);padding-top:10px">
            <div class="mono-label text-ember" style="margin-bottom:4px">WEBSITE DESIGN</div>
            ${
              web
                ? `<div style="display:flex;justify-content:space-between;align-items:center">
                     <span><strong>${esc(web.title)}</strong></span>
                     <button type="button" class="btn-ghost-sm" data-launch-site="${esc(modelId)}" data-site-url="${esc(web.url || "")}">Launch →</button>
                   </div>`
                : `<div class="mono-dim">Needs to be generated</div>`
            }
          </div>
        </div>
      </div>
    `;
    document.getElementById("dossier-modal").classList.remove("hidden");
  }

  function closeDossierModal() {
    document.getElementById("dossier-modal").classList.add("hidden");
  }

  // =========================================================================
  // Events & Scroll Spy
  // =========================================================================
  function bindEvents() {
    // Lab filter chips
    document.getElementById("global-lab-chips").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-lab]");
      if (!btn) return;
      state.labFilter = btn.getAttribute("data-lab");
      renderHeroAndFilters();
      renderOverall();
      renderDragons();
      renderSongs();
    });

    // Overall controls
    document.getElementById("overall-search").addEventListener("input", (e) => {
      state.overallSearch = e.target.value;
      renderOverall();
    });
    document.getElementById("overall-sort").addEventListener("change", (e) => {
      state.overallSort = e.target.value;
      renderOverall();
    });
    document.querySelectorAll("[data-overall-view]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.overallView = btn.getAttribute("data-overall-view");
        document.querySelectorAll("[data-overall-view]").forEach((b) => b.classList.toggle("active", b === btn));
        document.getElementById("overall-table-wrap").classList.toggle("hidden", state.overallView !== "table");
        document.getElementById("overall-matrix-wrap").classList.toggle("hidden", state.overallView !== "matrix");
      });
    });

    // Dragon controls
    document.getElementById("dragon-sort").addEventListener("change", (e) => {
      state.dragonSort = e.target.value;
      renderDragons();
    });
    document.querySelectorAll("[data-dragon-view]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.dragonView = btn.getAttribute("data-dragon-view");
        document.querySelectorAll("[data-dragon-view]").forEach((b) => b.classList.toggle("active", b === btn));
        renderDragons();
      });
    });
    document.getElementById("compare-clear-btn").addEventListener("click", () => {
      state.compareIds = [];
      renderDragons();
    });

    // Song controls
    document.getElementById("song-sort").addEventListener("change", (e) => {
      state.songSort = e.target.value;
      renderSongs();
    });
    document.getElementById("song-play-top-btn").addEventListener("click", () => {
      state.songSort = "score-desc";
      document.getElementById("song-sort").value = "score-desc";
      renderSongs();
      if (state.playlistQueue.length) playSongById(state.playlistQueue[0]);
    });
    document.getElementById("deck-play").addEventListener("click", () => {
      if (!state.currentTrackId && state.playlistQueue.length) {
        playSongById(state.playlistQueue[0]);
      } else if (state.currentTrackId) {
        playSongById(state.currentTrackId);
      }
    });
    document.getElementById("mini-play-btn").addEventListener("click", () => {
      if (state.currentTrackId) playSongById(state.currentTrackId);
    });
    document.getElementById("mini-jump-btn").addEventListener("click", () => {
      document.getElementById("song").scrollIntoView({ behavior: "smooth" });
    });
    document.getElementById("deck-prev").addEventListener("click", () => stepPlaylist(-1));
    document.getElementById("deck-next").addEventListener("click", () => stepPlaylist(1));

    const scrub = document.getElementById("deck-scrub");
    scrub.addEventListener("input", () => {
      if (audioEl.duration > 0) {
        audioEl.currentTime = (Number(scrub.value) / 1000) * audioEl.duration;
      }
    });

    audioEl.addEventListener("play", () => {
      state.isPlaying = true;
      updateDeckMeta();
      renderSongs();
      document.getElementById("mini-player").classList.remove("hidden");
    });
    audioEl.addEventListener("pause", () => {
      state.isPlaying = false;
      updateDeckMeta();
      renderSongs();
    });
    audioEl.addEventListener("ended", () => stepPlaylist(1));
    audioEl.addEventListener("timeupdate", () => {
      const cur = audioEl.currentTime || 0;
      const dur = audioEl.duration || 0;
      document.getElementById("deck-cur").textContent = fmtTimeSec(cur);
      document.getElementById("deck-dur").textContent = fmtTimeSec(dur);
      const pct = dur > 0 ? Math.round((cur / dur) * 1000) : 0;
      scrub.value = String(pct);
      document.getElementById("mini-progress-fill").style.width = `${pct / 10}%`;
    });
    audioEl.addEventListener("loadedmetadata", () => {
      document.getElementById("deck-dur").textContent = fmtTimeSec(audioEl.duration || 0);
    });

    // Halite view toggle & filters
    document.querySelectorAll("[data-halite-view]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.haliteView = btn.getAttribute("data-halite-view");
        document.querySelectorAll("[data-halite-view]").forEach((b) => b.classList.toggle("active", b === btn));
        document.getElementById("halite-trueskill-panel").classList.toggle("hidden", state.haliteView !== "trueskill");
      });
    });

    document.getElementById("halite-tbody").addEventListener("click", (e) => {
      const tr = e.target.closest("[data-halite-bot]");
      if (!tr) return;
      const botId = tr.getAttribute("data-halite-bot");
      state.replayBot = state.replayBot === botId ? "all" : botId;
      state.replayPage = 1;
      renderHaliteLeaderboard();
      renderReplayBrowser();
      const filtered = getFilteredReplays();
      if (filtered.length && !filtered.some((m) => m.id === state.activeMatchId)) {
        selectReplayMatch(filtered[0].id);
      }
    });

    document.getElementById("replay-bot-filter").addEventListener("change", (e) => {
      state.replayBot = e.target.value;
      state.replayPage = 1;
      renderHaliteLeaderboard();
      renderReplayBrowser();
    });
    document.getElementById("replay-mode-filter").addEventListener("change", (e) => {
      state.replayMode = e.target.value;
      state.replayPage = 1;
      renderReplayBrowser();
    });
    document.getElementById("replay-search").addEventListener("input", (e) => {
      state.replaySearch = e.target.value;
      state.replayPage = 1;
      renderReplayBrowser();
    });
    document.getElementById("replay-prev-page").addEventListener("click", () => {
      if (state.replayPage > 1) {
        state.replayPage--;
        renderReplayBrowser();
      }
    });
    document.getElementById("replay-next-page").addEventListener("click", () => {
      const totalPages = Math.max(1, Math.ceil(getFilteredReplays().length / state.replayPageSize));
      if (state.replayPage < totalPages) {
        state.replayPage++;
        renderReplayBrowser();
      }
    });
    document.getElementById("replay-random-btn").addEventListener("click", () => {
      const pool = getFilteredReplays();
      if (!pool.length) return;
      const pick = pool[Math.floor(Math.random() * pool.length)];
      selectReplayMatch(pick.id);
    });
    document.getElementById("replay-list").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-match-id]");
      if (!btn) return;
      selectReplayMatch(btn.getAttribute("data-match-id"));
    });

    // Global delegated clicks (cards, tables, modals, site switches)
    document.addEventListener("click", (e) => {
      const cmpBtn = e.target.closest("[data-compare-id]");
      if (cmpBtn) {
        const id = cmpBtn.getAttribute("data-compare-id");
        const idx = state.compareIds.indexOf(id);
        if (idx >= 0) {
          state.compareIds.splice(idx, 1);
        } else {
          if (state.compareIds.length >= 3) state.compareIds.shift();
          state.compareIds.push(id);
        }
        renderDragons();
        return;
      }

      const lbEl = e.target.closest("[data-lightbox-idx]");
      if (lbEl) {
        openLightbox(Number(lbEl.getAttribute("data-lightbox-idx")));
        return;
      }

      const playEl = e.target.closest("[data-play-song]");
      if (playEl) {
        playSongById(playEl.getAttribute("data-play-song"));
        return;
      }

      const dosEl = e.target.closest("[data-dossier-id]");
      if (dosEl) {
        closeLightbox();
        openDossierModal(dosEl.getAttribute("data-dossier-id"));
        return;
      }

      const launchEl = e.target.closest("[data-launch-site]");
      if (launchEl) {
        launchWebsiteDesign(launchEl.getAttribute("data-launch-site"), launchEl.getAttribute("data-site-url"));
        return;
      }

      const apexD = e.target.closest("[data-apex-dossier]");
      if (apexD) {
        openDossierModal(apexD.getAttribute("data-apex-dossier"));
        return;
      }

      const apexDr = e.target.closest("[data-apex-dragon]");
      if (apexDr) {
        const id = apexDr.getAttribute("data-apex-dragon");
        const idx = state.lightboxList.findIndex((x) => x.id === id);
        if (idx >= 0) openLightbox(idx);
        else document.getElementById("dragon").scrollIntoView({ behavior: "smooth" });
        return;
      }

      const apexSong = e.target.closest("[data-apex-song]");
      if (apexSong) {
        playSongById(apexSong.getAttribute("data-apex-song"));
        document.getElementById("song").scrollIntoView({ behavior: "smooth" });
        return;
      }

      const apexHal = e.target.closest("[data-apex-halite]");
      if (apexHal) {
        const botId = apexHal.getAttribute("data-apex-halite");
        state.replayBot = botId;
        state.replayPage = 1;
        renderHaliteLeaderboard();
        renderReplayBrowser();
        const filtered = getFilteredReplays();
        if (filtered.length) selectReplayMatch(filtered[0].id);
        document.getElementById("halite").scrollIntoView({ behavior: "smooth" });
        return;
      }

      const jumpHal = e.target.closest("[data-jump-halite]");
      if (jumpHal) {
        const botId = jumpHal.getAttribute("data-jump-halite");
        closeDossierModal();
        state.replayBot = botId;
        state.replayPage = 1;
        renderHaliteLeaderboard();
        renderReplayBrowser();
        const filtered = getFilteredReplays();
        if (filtered.length) selectReplayMatch(filtered[0].id);
        document.getElementById("halite").scrollIntoView({ behavior: "smooth" });
        return;
      }
    });

    // Modal close & keyboard controls
    document.getElementById("dragon-modal-close").addEventListener("click", closeLightbox);
    document.getElementById("dragon-modal").addEventListener("click", (e) => {
      if (e.target.id === "dragon-modal") closeLightbox();
    });
    document.getElementById("modal-dragon-prev").addEventListener("click", () => {
      if (!state.lightboxList.length) return;
      openLightbox((state.lightboxIndex - 1 + state.lightboxList.length) % state.lightboxList.length);
    });
    document.getElementById("modal-dragon-next").addEventListener("click", () => {
      if (!state.lightboxList.length) return;
      openLightbox((state.lightboxIndex + 1) % state.lightboxList.length);
    });

    document.getElementById("dossier-close").addEventListener("click", closeDossierModal);
    document.getElementById("dossier-modal").addEventListener("click", (e) => {
      if (e.target.id === "dossier-modal") closeDossierModal();
    });

    document.addEventListener("keydown", (e) => {
      const lbOpen = !document.getElementById("dragon-modal").classList.contains("hidden");
      const dosOpen = !document.getElementById("dossier-modal").classList.contains("hidden");
      if (e.key === "Escape") {
        if (lbOpen) closeLightbox();
        if (dosOpen) closeDossierModal();
      } else if (lbOpen && e.key === "ArrowLeft") {
        openLightbox((state.lightboxIndex - 1 + state.lightboxList.length) % state.lightboxList.length);
      } else if (lbOpen && e.key === "ArrowRight") {
        openLightbox((state.lightboxIndex + 1) % state.lightboxList.length);
      }
    });

    // Scroll spy for nav pills
    const sections = ["overall", "dragon", "song", "halite", "websites", "boycot-anthropic"]
      .map((id) => document.getElementById(id))
      .filter(Boolean);
    const navPills = Array.from(document.querySelectorAll(".nav-pill"));

    const obs = new IntersectionObserver(
      (entries) => {
        for (const ent of entries) {
          if (ent.isIntersecting) {
            const id = ent.target.id;
            navPills.forEach((p) => p.classList.toggle("active", p.getAttribute("data-section") === id));
          }
        }
      },
      { rootMargin: "-28% 0px -60% 0px" }
    );
    sections.forEach((sec) => obs.observe(sec));
  }

  // =========================================================================
  // Boot
  // =========================================================================
  function init() {
    applyBranding();
    renderHeroAndFilters();
    renderOverall();
    renderDragons();
    renderSongs();
    renderHaliteLeaderboard();
    renderReplayBrowser();
    renderWebsites();
    renderArchive();
    bindEvents();
    startDeckVisualizer();

    // Load initial Halite II replay (a vibrant 4-player match)
    const replays = HALITE.replays || [];
    if (replays.length) {
      const featured = replays.find((r) => r.num_players === 4) || replays[0];
      selectReplayMatch(featured.id);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
