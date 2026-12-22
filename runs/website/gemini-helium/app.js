/* ==========================================================================
   DRAGONMAXING — EMBER INDEX
   Zero-dependency vanilla ES6 application.
   Works identically over file:// and http(s):// with graceful fallbacks.
   ========================================================================== */
(function () {
  "use strict";

  const DM = window.DRAGONMAXING_DATA;
  const H2 = window.HALITE2_DATA;
  if (!DM || !H2) {
    document.body.innerHTML = `<div style="padding:48px;font-family:monospace;color:#ff4a1c;">Failed to load benchmark data scripts.</div>`;
    return;
  }

  /* ------------------------------------------------------------------------
     Constants & Helpers
     ------------------------------------------------------------------------ */
  const LAB_COLORS = {
    google: "#ff6b42",
    openai: "#f3f1ec",
    anthropic: "#d99b66",
    moonshot: "#63ceca",
    xai: "#a78bfa",
    qwen: "#7aa2f7",
    amazon: "#f2b749",
    mistral: "#ff8c42",
    strata: "#94a3b8",
    meta: "#60a5fa",
    zhipu: "#34d399",
    human: "#c5ec98",
    halite: "#63ceca"
  };

  const LAB_LABELS = {
    google: "Google",
    openai: "OpenAI",
    anthropic: "Anthropic",
    moonshot: "Moonshot",
    xai: "xAI",
    qwen: "Qwen",
    amazon: "Amazon",
    mistral: "Mistral",
    strata: "Strata",
    meta: "Meta",
    zhipu: "Zhipu",
    human: "Human",
    halite: "Halite II"
  };

  const PLAYER_COLORS = ["#bd00db", "#63ceca", "#ffbe00", "#c5ec98"];

  const esc = (v) => String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));

  const labIcon = (lab, cls = "") => {
    const svg = (DM.logos && DM.logos[lab]) || "";
    if (!svg) return "";
    const color = LAB_COLORS[lab] || "var(--ink-secondary)";
    return `<span class="lab-icon ${cls}" style="color:${color}" aria-hidden="true">${svg}</span>`;
  };

  const fmtScore = (n, digits = 2) => {
    if (n == null || Number.isNaN(n)) return "—";
    const s = Number(n).toFixed(digits);
    return digits === 2 ? s.replace(/\.00$/, ".0") : s;
  };

  const fmtDragonScore = (n) => {
    if (n == null || Number.isNaN(n)) return "—";
    return Number.isInteger(n) ? `${n}.0` : String(Number(n.toFixed(2)));
  };

  const fmtClock = (sec) => {
    if (!Number.isFinite(sec) || sec < 0) return "0:00";
    const s = Math.floor(sec);
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  };

  const parseDurationSec = (str) => {
    if (!str || typeof str !== "string") return 0;
    const m = str.match(/(\d+):(\d+)/);
    return m ? Number(m[1]) * 60 + Number(m[2]) : 0;
  };

  const parseBuildTimeSec = (str) => {
    if (!str || typeof str !== "string") return Infinity;
    if (/1h\+/i.test(str)) return 3600 + 600;
    let total = 0;
    const h = str.match(/(\d+)\s*h/i);
    const m = str.match(/(\d+)\s*m/i);
    const s = str.match(/(\d+)\s*s/i);
    if (h) total += Number(h[1]) * 3600;
    if (m) total += Number(m[1]) * 60;
    if (s) total += Number(s[1]);
    return total > 0 ? total : Infinity;
  };

  const isContainFit = (fit) => Boolean(fit && String(fit).startsWith("contain"));

  const hashSeed = (str) => {
    let h = 2166136261;
    for (let i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return Math.abs(h);
  };

  /* ------------------------------------------------------------------------
     Normalize Datasets
     ------------------------------------------------------------------------ */
  const boycottedSet = new Set(DM.boycottedIds || []);
  const modelById = new Map(DM.models.map((m) => [m.id, m]));
  const extraBotMap = new Map((DM.haliteExtraBots || []).map((b) => [b.id, b]));
  const haliteById = new Map(H2.leaderboard.map((b, i) => [b.id, { ...b, rank: i + 1 }]));

  const hasAnyScoredWebsite = Object.values(DM.websites || {}).some(
    (w) => w && w.status === "scored" && typeof w.score === "number"
  );

  // Active models (strictly excluding boycottedIds)
  const activeModels = DM.models.filter((m) => !boycottedSet.has(m.id));
  const archivedModels = DM.models.filter((m) => boycottedSet.has(m.id));

  // Build unified model records
  const records = activeModels.map((m) => {
    const song = DM.songs && DM.songs[m.id] ? DM.songs[m.id] : null;
    const website = DM.websites && DM.websites[m.id] ? DM.websites[m.id] : null;
    const halite = haliteById.get(m.id) || null;

    const dragonScored = m.status === "scored" && typeof m.score === "number";
    const songScored = song && song.status === "scored" && typeof song.score === "number";
    const websiteScored = website && website.status === "scored" && typeof website.score === "number";

    const scoredVals = [];
    if (dragonScored) scoredVals.push(m.score);
    if (songScored) scoredVals.push(song.score);
    if (hasAnyScoredWebsite && websiteScored) scoredVals.push(website.score);

    const mean = scoredVals.length
      ? scoredVals.reduce((a, b) => a + b, 0) / scoredVals.length
      : null;

    return {
      id: m.id,
      name: m.name,
      lab: m.lab,
      dragon: m,
      dragonScore: dragonScored ? m.score : null,
      song,
      songScore: songScored ? song.score : null,
      website,
      websiteScore: websiteScored ? website.score : null,
      halite,
      haliteScore: halite ? halite.rank_score : null,
      scoredCount: scoredVals.length,
      mean
    };
  });

  const recordById = new Map(records.map((r) => [r.id, r]));

  // Sort active records by default overall ranking (mean desc, then dragon score desc)
  const overallRanked = [...records].sort((a, b) => {
    const am = a.mean ?? -1, bm = b.mean ?? -1;
    if (bm !== am) return bm - am;
    return (b.dragonScore ?? -1) - (a.dragonScore ?? -1);
  }).map((r, i) => ({ ...r, overallRank: i + 1 }));

  // Dragons sorted by score desc (active only)
  const dragonsRanked = [...activeModels].sort((a, b) => (b.score ?? -1) - (a.score ?? -1))
    .map((m, i) => ({ ...m, dragonRank: i + 1 }));

  const dragonMedianBuildSec = (() => {
    const secs = activeModels.map((m) => parseBuildTimeSec(m.time)).filter(Number.isFinite).sort((a, b) => a - b);
    return secs.length ? secs[Math.floor(secs.length / 2)] : 600;
  })();

  // Songs ranked (excluding boycotted)
  const songEntries = Object.entries(DM.songs || {})
    .filter(([id]) => !boycottedSet.has(id))
    .map(([id, s]) => {
      const m = modelById.get(id) || { id, name: id, lab: "strata" };
      return {
        id,
        model: m,
        ...s,
        durationSec: parseDurationSec(s.duration),
        playable: Boolean(s.audio)
      };
    })
    .sort((a, b) => {
      const as = typeof a.score === "number" ? a.score : -1;
      const bs = typeof b.score === "number" ? b.score : -1;
      if (bs !== as) return bs - as;
      return a.title.localeCompare(b.title);
    })
    .map((e, i) => ({ ...e, rank: i + 1 }));

  const songQueue = activeModels.filter((m) => !DM.songs || !DM.songs[m.id]);

  // Halite enriched bots
  const haliteBots = H2.leaderboard.map((b, i) => {
    const extra = extraBotMap.get(b.id);
    const model = modelById.get(b.id);
    const kind = extra ? (extra.lab === "human" ? "human" : "starter") : "llm";
    return {
      ...b,
      rank: i + 1,
      kind,
      displayName: extra ? extra.name : (model ? model.name : b.bot_name),
      lab: extra ? extra.lab : (model ? model.lab : "halite"),
      isBoycotted: boycottedSet.has(b.id)
    };
  });

  const haliteBotDisplay = new Map(haliteBots.map((b) => [b.id, b]));
  const topLLMBot = haliteBots.find((b) => b.kind === "llm" && !b.isBoycotted) || haliteBots[0];

  /* ------------------------------------------------------------------------
     Shared UI State
     ------------------------------------------------------------------------ */
  const state = {
    spotlightTab: "dragon",
    spotlightDragonIdx: 0,

    overallView: "table",
    overallFilter: "all",
    overallLab: "all",
    overallSearch: "",
    overallSort: "mean",
    overallSortDir: "desc",

    dragonView: "grid",
    dragonLab: "all",
    dragonSearch: "",
    dragonSort: "score-desc",

    lightboxList: [],
    lightboxIdx: 0,

    currentSongIdx: Math.max(0, songEntries.findIndex((s) => s.playable)),
    audioEngaged: false,
    autoAdvance: true,
    isPlaying: false,

    haliteSort: "rank_score",
    haliteSortDir: "desc",
    matchSearch: "",
    matchMode: "all",
    matchBot: "all",
    matchOutcome: "all",
    matchLimit: 30,
    activeMatchId: null,
    filteredMatches: [...H2.replays],
    replayCleanup: null,
    replayReqId: 0
  };

  /* ------------------------------------------------------------------------
     Branding Initialization
     ------------------------------------------------------------------------ */
  function initBranding() {
    const b = DM.branding;
    if (!b) return;
    const fav = document.getElementById("site-favicon");
    if (fav && b.favicon) fav.href = b.favicon;
    const logoSrc = b.logoTransparent || b.logo;
    const navLogo = document.getElementById("nav-logo");
    const footLogo = document.getElementById("footer-logo");
    if (navLogo && logoSrc) navLogo.src = logoSrc;
    if (footLogo && logoSrc) footLogo.src = logoSrc;
    const footUpd = document.getElementById("footer-updated");
    if (footUpd && H2.updated_at) footUpd.textContent = `Halite II run: ${H2.updated_at}`;
  }

  /* ------------------------------------------------------------------------
     Tooltip Helper (for interactive SVG charts)
     ------------------------------------------------------------------------ */
  const tooltipEl = document.getElementById("chart-tooltip");
  function showTooltip(evt, html) {
    if (!tooltipEl) return;
    tooltipEl.innerHTML = html;
    tooltipEl.style.left = `${Math.min(window.innerWidth - 130, Math.max(130, evt.clientX))}px`;
    tooltipEl.style.top = `${Math.max(80, evt.clientY - 10)}px`;
    tooltipEl.classList.add("visible");
  }
  function hideTooltip() {
    if (tooltipEl) tooltipEl.classList.remove("visible");
  }

  /* ------------------------------------------------------------------------
     Hero KPIs, Discipline Band & Interactive Champion Spotlight
     ------------------------------------------------------------------------ */
  function renderHeroMeta() {
    const kpisEl = document.getElementById("hero-kpis");
    const playableCount = songEntries.filter((s) => s.playable).length;
    const generatedWebsites = Object.keys(DM.websites || {}).filter((k) => !boycottedSet.has(k)).length;

    kpisEl.innerHTML = `
      <div class="kpi"><span class="kpi-val">${activeModels.length}</span><span class="kpi-label">Active Models</span></div>
      <div class="kpi"><span class="kpi-val">${playableCount}</span><span class="kpi-label">Audio Tracks</span></div>
      <div class="kpi"><span class="kpi-val">${H2.total_matches}</span><span class="kpi-label">Halite Matches</span></div>
      <div class="kpi"><span class="kpi-val">${generatedWebsites}</span><span class="kpi-label">Live Sites</span></div>
    `;

    const bandEl = document.getElementById("discipline-band");
    const topDragon = dragonsRanked[0];
    const topSong = songEntries.find((s) => s.playable) || songEntries[0];
    const topBot = topLLMBot;
    bandEl.innerHTML = `
      <a href="#dragons" class="discipline-tile">
        <div class="discipline-tile-top"><span>02 · 3D Dragon</span><span class="discipline-tile-dot" style="background:var(--c-dragon)"></span></div>
        <div class="discipline-tile-title">${activeModels.length} Procedural Renders</div>
        <div class="discipline-tile-meta">Leader: ${esc(topDragon ? `${topDragon.name} (${fmtDragonScore(topDragon.score)})` : "—")}</div>
      </a>
      <a href="#songs" class="discipline-tile">
        <div class="discipline-tile-top"><span>03 · 30s Song</span><span class="discipline-tile-dot" style="background:var(--c-song)"></span></div>
        <div class="discipline-tile-title">${playableCount} SCAMP Tracks</div>
        <div class="discipline-tile-meta">Leader: ${esc(topSong ? `${topSong.model.name} (${fmtDragonScore(topSong.score)})` : "—")}</div>
      </a>
      <a href="#halite" class="discipline-tile">
        <div class="discipline-tile-top"><span>04 · Halite II</span><span class="discipline-tile-dot" style="background:var(--c-halite)"></span></div>
        <div class="discipline-tile-title">${H2.leaderboard.length} Bots · ${H2.total_matches} Games</div>
        <div class="discipline-tile-meta">Top LLM: ${esc(topBot ? `${topBot.displayName} (${topBot.rank_score.toFixed(2)})` : "—")}</div>
      </a>
      <a href="#websites" class="discipline-tile">
        <div class="discipline-tile-top"><span>05 · Websites</span><span class="discipline-tile-dot" style="background:var(--c-website)"></span></div>
        <div class="discipline-tile-title">${generatedWebsites} Generated · ${activeModels.length - generatedWebsites} Queued</div>
        <div class="discipline-tile-meta">${hasAnyScoredWebsite ? "Included in Overall" : "Awaiting First Score"}</div>
      </a>
    `;

    const playHeroBtn = document.getElementById("hero-play-top-song");
    if (playHeroBtn && topSong) {
      playHeroBtn.addEventListener("click", () => {
        const idx = songEntries.findIndex((s) => s.id === topSong.id);
        if (idx >= 0) playTrackAtIndex(idx, true);
      });
    }
  }

  function renderSpotlight() {
    const el = document.getElementById("hero-spotlight");
    const top3Dragons = dragonsRanked.slice(0, 3);
    const activeDragon = top3Dragons[state.spotlightDragonIdx] || dragonsRanked[0];
    const topSong = songEntries.find((s) => s.playable) || songEntries[0];
    const topSongModel = topSong ? modelById.get(topSong.id) : null;
    const topBotModel = topLLMBot ? modelById.get(topLLMBot.id) : null;

    let badgeText = "#1 3D Dragon";
    let scoreText = `${fmtDragonScore(activeDragon.score)}`;
    let title = activeDragon.dragon;
    let modelName = activeDragon.name;
    let lab = activeDragon.lab;
    let img = activeDragon.img;
    let contain = isContainFit(activeDragon.fit);
    let summary = activeDragon.summary;
    let statHtml = `<span>Build <b>${esc(activeDragon.time || "—")}</b></span><span>Date <b>${esc(activeDragon.date || "—")}</b></span>`;
    let actionHtml = `<button type="button" class="btn btn-primary btn-sm" id="spot-action">Inspect Render →</button>`;

    if (state.spotlightTab === "song" && topSong) {
      badgeText = "#1 30s Song";
      scoreText = `${fmtDragonScore(topSong.score)}`;
      title = topSong.title;
      modelName = topSong.model.name;
      lab = topSong.model.lab;
      img = topSongModel ? topSongModel.img : activeDragon.img;
      contain = topSongModel ? isContainFit(topSongModel.fit) : false;
      summary = topSong.summary;
      statHtml = `<span>Duration <b>${esc(topSong.duration)}</b></span><span>Build <b>${esc(topSong.time || "—")}</b></span>`;
      actionHtml = `<button type="button" class="btn btn-primary btn-sm" id="spot-action">▶ Play Track</button>`;
    } else if (state.spotlightTab === "halite" && topLLMBot) {
      badgeText = "#1 LLM Bot";
      scoreText = topLLMBot.rank_score.toFixed(1);
      title = `${topLLMBot.bot_name} · ${topLLMBot.lang}`;
      modelName = topLLMBot.displayName;
      lab = topLLMBot.lab;
      img = topBotModel ? topBotModel.img : activeDragon.img;
      contain = topBotModel ? isContainFit(topBotModel.fit) : false;
      summary = `${topLLMBot.wins} wins in ${topLLMBot.games} matches (${topLLMBot.win_rate.toFixed(1)}% win rate), averaging ${topLLMBot.avg_ships.toFixed(1)} ships and ${Math.round(topLLMBot.avg_damage).toLocaleString()} damage per game.`;
      statHtml = `<span>Win Rate <b>${topLLMBot.win_rate.toFixed(1)}%</b></span><span>μ−3σ <b>${topLLMBot.rank_score.toFixed(2)}</b></span>`;
      actionHtml = `<button type="button" class="btn btn-primary btn-sm" id="spot-action">Watch Match →</button>`;
    }

    const thumbsHtml = state.spotlightTab === "dragon" ? `
      <div class="spotlight-thumbs">
        ${top3Dragons.map((d, i) => `
          <button type="button" class="spot-thumb ${i === state.spotlightDragonIdx ? "active" : ""}" data-spot-dragon="${i}">
            <img src="${esc(d.img)}" alt="${esc(d.dragon)}" loading="lazy" />
            <span class="spot-thumb-info">
              <span class="spot-thumb-rank">#0${i + 1} · ${fmtDragonScore(d.score)}</span>
              <span class="spot-thumb-label">${esc(d.name)}</span>
            </span>
          </button>
        `).join("")}
      </div>
    ` : "";

    el.innerHTML = `
      <div class="spotlight-tabs" role="tablist" aria-label="Champion spotlights">
        <button type="button" class="spotlight-tab ${state.spotlightTab === "dragon" ? "active" : ""}" data-spot-tab="dragon">3D Dragon</button>
        <button type="button" class="spotlight-tab ${state.spotlightTab === "song" ? "active" : ""}" data-spot-tab="song">30s Song</button>
        <button type="button" class="spotlight-tab ${state.spotlightTab === "halite" ? "active" : ""}" data-spot-tab="halite">Halite II</button>
      </div>
      <div class="spotlight-stage">
        <img class="spotlight-stage-bg" src="${esc(img)}" alt="" aria-hidden="true" />
        <img class="spotlight-stage-img ${contain ? "is-contain" : ""}" src="${esc(img)}" alt="${esc(title)}" />
        <div class="spotlight-scrim"></div>
        <div class="spotlight-badge"><span>★</span>${esc(badgeText)}</div>
        <div class="spotlight-score">${esc(scoreText)}</div>
        <div class="spotlight-overlay-meta">
          <div>
            <h2 class="spotlight-name">${esc(title)}</h2>
            <div class="spotlight-model">${labIcon(lab)}<span>${esc(modelName)}</span></div>
          </div>
        </div>
      </div>
      <div class="spotlight-body">
        <p class="spotlight-summary">${esc(summary)}</p>
        <div class="spotlight-footer">
          <div class="spotlight-stats">${statHtml}</div>
          ${actionHtml}
        </div>
      </div>
      ${thumbsHtml}
    `;

    el.querySelectorAll("[data-spot-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.spotlightTab = btn.dataset.spotTab;
        renderSpotlight();
      });
    });
    el.querySelectorAll("[data-spot-dragon]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.spotlightDragonIdx = Number(btn.dataset.spotDragon);
        renderSpotlight();
      });
    });
    const act = document.getElementById("spot-action");
    if (act) {
      act.addEventListener("click", () => {
        if (state.spotlightTab === "dragon") {
          openLightbox(top3Dragons, state.spotlightDragonIdx);
        } else if (state.spotlightTab === "song" && topSong) {
          const idx = songEntries.findIndex((s) => s.id === topSong.id);
          if (idx >= 0) playTrackAtIndex(idx, true);
          document.getElementById("songs").scrollIntoView({ behavior: "smooth" });
        } else if (state.spotlightTab === "halite" && topLLMBot) {
          document.getElementById("match-bot").value = topLLMBot.id;
          state.matchBot = topLLMBot.id;
          applyMatchFilters(true);
          document.getElementById("halite-arena").scrollIntoView({ behavior: "smooth" });
        }
      });
    }
  }

  /* ------------------------------------------------------------------------
     Lab Filter Strip Helper
     ------------------------------------------------------------------------ */
  function renderLabStrip(containerId, modelsList, currentLab, onPick) {
    const el = document.getElementById(containerId);
    const counts = new Map();
    modelsList.forEach((m) => counts.set(m.lab, (counts.get(m.lab) || 0) + 1));
    const labs = [...counts.entries()].sort((a, b) => b[1] - a[1]);

    el.innerHTML = `
      <button type="button" class="chip ${currentLab === "all" ? "active" : ""}" data-lab="all">
        All Labs <span class="mono" style="opacity:.65">${modelsList.length}</span>
      </button>
      ${labs.map(([lab, count]) => `
        <button type="button" class="chip ${currentLab === lab ? "active" : ""}" data-lab="${esc(lab)}">
          ${labIcon(lab)}
          <span>${esc(LAB_LABELS[lab] || lab)}</span>
          <span class="mono" style="opacity:.6">${count}</span>
        </button>
      `).join("")}
    `;

    el.querySelectorAll("[data-lab]").forEach((btn) => {
      btn.addEventListener("click", () => onPick(btn.dataset.lab));
    });
  }

  /* ------------------------------------------------------------------------
     01. OVERALL LEADERBOARD
     ------------------------------------------------------------------------ */
  function getFilteredOverall() {
    const q = state.overallSearch.trim().toLowerCase();
    let list = overallRanked.filter((r) => {
      if (state.overallFilter === "multi" && r.scoredCount < 2) return false;
      if (state.overallLab !== "all" && r.lab !== state.overallLab) return false;
      if (q && !`${r.name} ${r.lab} ${r.dragon.dragon}`.toLowerCase().includes(q)) return false;
      return true;
    });

    const dir = state.overallSortDir === "asc" ? 1 : -1;
    const keyVal = (r) => {
      switch (state.overallSort) {
        case "dragon": return r.dragonScore ?? -999;
        case "song": return r.songScore ?? -999;
        case "halite": return r.haliteScore ?? -999;
        case "website": return r.websiteScore ?? -999;
        default: return r.mean ?? -999;
      }
    };
    list.sort((a, b) => {
      const av = keyVal(a), bv = keyVal(b);
      if (av === bv) return (b.mean ?? -999) - (a.mean ?? -999);
      return (av - bv) * dir;
    });
    return list;
  }

  function renderOverallPodium() {
    const el = document.getElementById("overall-podium");
    const top3 = overallRanked.slice(0, 3);
    el.innerHTML = top3.map((r, i) => `
      <article class="podium-card rank-${i + 1}" data-open-dossier="${esc(r.id)}" tabindex="0" role="button" aria-label="Open dossier for ${esc(r.name)}">
        <div class="podium-thumb">
          <img class="${isContainFit(r.dragon.fit) ? "is-contain" : ""}" src="${esc(r.dragon.img)}" alt="${esc(r.dragon.dragon)}" loading="lazy" />
          <span class="podium-rank">#0${i + 1}</span>
        </div>
        <div class="podium-body">
          <div class="podium-top">
            <div style="min-width:0">
              <div class="podium-model">${esc(r.name)}</div>
              <div class="podium-lab">${labIcon(r.lab)}<span>${esc(LAB_LABELS[r.lab] || r.lab)}</span></div>
            </div>
            <div class="podium-score">${fmtScore(r.mean, 2)}</div>
          </div>
          <div class="podium-splits">
            <span>Dragon <b>${fmtDragonScore(r.dragonScore)}</b></span>
            <span>Song <b>${r.songScore != null ? fmtDragonScore(r.songScore) : "—"}</b></span>
            <span>Halite <b>${r.halite ? `#${r.halite.rank}` : "—"}</b></span>
          </div>
        </div>
      </article>
    `).join("");

    el.querySelectorAll("[data-open-dossier]").forEach((card) => {
      const open = () => openDossier(card.dataset.openDossier);
      card.addEventListener("click", open);
      card.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } });
    });
  }

  function renderOverallTable(list) {
    const wrap = document.getElementById("overall-table-wrap");
    if (!list.length) {
      wrap.innerHTML = `<div class="table-wrap"><div class="empty-state">No models match the active filters.</div></div>`;
      return;
    }

    const thSort = (key, label, num = true) => {
      const cls = [
        "sortable",
        num ? "num" : "",
        state.overallSort === key ? `sorted ${state.overallSortDir}` : ""
      ].filter(Boolean).join(" ");
      return `<th class="${cls}" data-osort="${key}">${label}</th>`;
    };

    wrap.innerHTML = `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Rank</th>
              <th>Model</th>
              ${thSort("mean", "Overall Mean")}
              ${thSort("dragon", "3D Dragon")}
              ${thSort("song", "30s Song")}
              ${thSort("website", "Website")}
              ${thSort("halite", `Halite II (<span class="math-sym">μ−3σ</span>)`)}
            </tr>
          </thead>
          <tbody>
            ${list.map((r) => {
              const rankCls = r.overallRank === 1 ? "top-1" : r.overallRank === 2 ? "top-2" : r.overallRank === 3 ? "top-3" : "";
              const dPct = r.dragonScore != null ? Math.min(100, (r.dragonScore / 10) * 100) : 0;
              const sPct = r.songScore != null ? Math.min(100, (r.songScore / 10) * 100) : 0;
              const wPct = r.websiteScore != null ? Math.min(100, (r.websiteScore / 10) * 100) : 0;
              const hPct = r.haliteScore != null ? Math.min(100, Math.max(4, ((r.haliteScore + 5) / 38) * 100)) : 0;
              return `
                <tr data-open-dossier="${esc(r.id)}">
                  <td class="rank-cell ${rankCls}">#${String(r.overallRank).padStart(2, "0")}</td>
                  <td>
                    <div class="model-cell">
                      <img class="model-mini-thumb" src="${esc(r.dragon.img)}" alt="" loading="lazy" />
                      <div class="model-name-block">
                        <div class="model-name">${labIcon(r.lab)}<span>${esc(r.name)}</span></div>
                        <div class="model-sub">${esc(r.dragon.dragon)} · ${r.scoredCount} scored</div>
                      </div>
                    </div>
                  </td>
                  <td class="num"><span class="overall-score-num">${fmtScore(r.mean, 2)}</span></td>
                  <td class="num">
                    <div class="score-pair">
                      <div class="score-bar-track"><div class="score-bar-fill" style="width:${dPct}%"></div></div>
                      <span>${fmtDragonScore(r.dragonScore)}</span>
                    </div>
                  </td>
                  <td class="num">
                    ${r.songScore != null ? `
                      <div class="score-pair">
                        <div class="score-bar-track"><div class="score-bar-fill song" style="width:${sPct}%"></div></div>
                        <span>${fmtDragonScore(r.songScore)}</span>
                      </div>
                    ` : `<span style="color:var(--ink-faint)">Queued</span>`}
                  </td>
                  <td class="num">
                    ${r.websiteScore != null ? `
                      <div class="score-pair">
                        <div class="score-bar-track"><div class="score-bar-fill website" style="width:${wPct}%"></div></div>
                        <span>${fmtDragonScore(r.websiteScore)}</span>
                      </div>
                    ` : (r.website ? `<span class="badge badge-violet">Ready</span>` : `<span style="color:var(--ink-faint)">—</span>`)}
                  </td>
                  <td class="num">
                    ${r.halite ? `
                      <div class="score-pair">
                        <div class="score-bar-track"><div class="score-bar-fill halite" style="width:${hPct}%"></div></div>
                        <span>${r.halite.rank_score.toFixed(1)}</span>
                      </div>
                    ` : `<span style="color:var(--ink-faint)">—</span>`}
                  </td>
                </tr>
              `;
            }).join("")}
          </tbody>
        </table>
      </div>
    `;

    wrap.querySelectorAll("[data-osort]").forEach((th) => {
      th.addEventListener("click", () => {
        const key = th.dataset.osort;
        if (state.overallSort === key) {
          state.overallSortDir = state.overallSortDir === "desc" ? "asc" : "desc";
        } else {
          state.overallSort = key;
          state.overallSortDir = "desc";
        }
        document.getElementById("overall-sort").value = key;
        renderOverall();
      });
    });

    wrap.querySelectorAll("[data-open-dossier]").forEach((tr) => {
      tr.addEventListener("click", () => openDossier(tr.dataset.openDossier));
    });
  }

  function renderOverallScatter(list) {
    const wrap = document.getElementById("overall-scatter-wrap");
    const pts = list.filter((r) => r.dragonScore != null && r.songScore != null);

    const W = 900, H = 430;
    const pad = { l: 58, r: 30, t: 30, b: 52 };
    const pw = W - pad.l - pad.r;
    const ph = H - pad.t - pad.b;
    const sx = (v) => pad.l + (v / 10) * pw;
    const sy = (v) => pad.t + (1 - v / 10) * ph;

    const labsPresent = [...new Set(pts.map((p) => p.lab))];
    const ticks = [0, 2, 4, 6, 8, 10];

    // Smart label placement with exact anchor overrides for dense clusters so zero text collides
    const labelPrefs = {
      "gemini-4-neon": { dx: -13, dy: 4, anchor: "end" },
      "claude-opus-5-5": { dx: 13, dy: -8, anchor: "start" },
      "gemini-helium": { dx: 13, dy: 10, anchor: "start" },
      "grok-4.7": { dx: 12, dy: 4, anchor: "start" },
      "kimi-k3.1-pro": { dx: -13, dy: 4, anchor: "end" },
      "gemini-4-carbon": { dx: -13, dy: 4, anchor: "end" },
      "gpt-6.2-sol": { dx: 12, dy: 12, anchor: "start" },
      "gpt-6-astra": { dx: -12, dy: -11, anchor: "end" },
      "gpt-6.2-astra": { dx: 12, dy: 4, anchor: "start" },
      "claude-sonnet-5-5": { dx: -12, dy: 4, anchor: "end" },
      "gpt-6.3-astra": { dx: -12, dy: 4, anchor: "end" },
      "gemini-4-hydrogen": { dx: -12, dy: 4, anchor: "end" },
      "us.amazon.ergo-1.0": { dx: 12, dy: 4, anchor: "start" },
      "muse-glimmer-1.5-30b-q4-k": { dx: 12, dy: 4, anchor: "start" },
      "gpt-6.1-sol": { dx: 12, dy: 4, anchor: "start" },
      "gpt-6.1-terra": { dx: 12, dy: 4, anchor: "start" },
      "qwen4-35b-a3b": { dx: 12, dy: 4, anchor: "start" },
      "kimi-k3": { dx: 12, dy: 4, anchor: "start" },
      "inkling-2-mini": { dx: 12, dy: -4, anchor: "start" }
    };

    wrap.innerHTML = `
      <div class="chart-panel-head">
        <div>
          <h3 class="chart-title">Cross-Discipline Map · 3D Dragon vs 30s Song</h3>
          <p class="chart-sub">${pts.length} models scored in both creative benchmarks. Larger rings mark Halite II entrants; click any dot for its full dossier.</p>
        </div>
        <div class="chart-legend">
          ${labsPresent.map((lab) => `
            <span class="legend-item"><span class="legend-swatch" style="background:${LAB_COLORS[lab] || "#fff"}"></span>${esc(LAB_LABELS[lab] || lab)}</span>
          `).join("")}
        </div>
      </div>
      <svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Scatter chart comparing 3D Dragon and 30s Song scores">
        <!-- Quadrant subtle shading -->
        <rect x="${sx(5)}" y="${sy(10)}" width="${pw / 2}" height="${ph / 2}" fill="rgba(255,74,28,0.05)" />
        <line x1="${sx(5)}" y1="${pad.t}" x2="${sx(5)}" y2="${H - pad.b}" stroke="rgba(243,241,236,0.14)" stroke-dasharray="4 4" />
        <line x1="${pad.l}" y1="${sy(5)}" x2="${W - pad.r}" y2="${sy(5)}" stroke="rgba(243,241,236,0.14)" stroke-dasharray="4 4" />
        <!-- Diagonal parity guide -->
        <line x1="${sx(0)}" y1="${sy(0)}" x2="${sx(10)}" y2="${sy(10)}" stroke="rgba(243,241,236,0.07)" stroke-dasharray="2 6" />
        <!-- Grid -->
        ${ticks.map((t) => `
          <line x1="${sx(t)}" y1="${pad.t}" x2="${sx(t)}" y2="${H - pad.b}" stroke="rgba(243,241,236,0.05)" />
          <line x1="${pad.l}" y1="${sy(t)}" x2="${W - pad.r}" y2="${sy(t)}" stroke="rgba(243,241,236,0.05)" />
          <text x="${sx(t)}" y="${H - pad.b + 20}" fill="#76716a" font-size="11" font-family="monospace" text-anchor="middle">${t}</text>
          <text x="${pad.l - 12}" y="${sy(t) + 4}" fill="#76716a" font-size="11" font-family="monospace" text-anchor="end">${t}</text>
        `).join("")}
        <!-- Quadrant labels -->
        <text x="${sx(9.8)}" y="${sy(5.28)}" fill="rgba(255,105,64,0.8)" font-size="10" font-family="monospace" font-weight="700" text-anchor="end">POLYMATHS</text>
        <text x="${sx(0.2)}" y="${sy(9.5)}" fill="rgba(242,183,73,0.65)" font-size="10" font-family="monospace" text-anchor="start">AUDIO SPECIALISTS</text>
        <text x="${sx(9.8)}" y="${sy(0.4)}" fill="rgba(243,241,236,0.45)" font-size="10" font-family="monospace" text-anchor="end">VISUAL SPECIALISTS</text>
        <!-- Axis titles -->
        <text x="${pad.l + pw / 2}" y="${H - 10}" fill="#b0aba2" font-size="11" font-family="monospace" text-anchor="middle" letter-spacing="1.2">3D DRAGON SCORE (0–10)</text>
        <text x="16" y="${pad.t + ph / 2}" fill="#b0aba2" font-size="11" font-family="monospace" text-anchor="middle" letter-spacing="1.2" transform="rotate(-90 16 ${pad.t + ph / 2})">30s SONG SCORE (0–10)</text>
        <!-- Points -->
        ${pts.map((p) => {
          const cx = sx(p.dragonScore);
          const cy = sy(p.songScore);
          const rad = p.halite ? 9.5 : 6.5;
          const col = LAB_COLORS[p.lab] || "#f3f1ec";
          const pref = labelPrefs[p.id] || {
            dx: p.dragonScore > 7.8 ? -12 : 12,
            dy: 4,
            anchor: p.dragonScore > 7.8 ? "end" : "start"
          };
          const shortName = p.name.replace(" (Q4_K)", "").replace("Amazon ", "");
          return `
            <g class="scatter-pt" data-id="${esc(p.id)}" style="cursor:pointer">
              <circle cx="${cx}" cy="${cy}" r="${rad + 4}" fill="${col}" fill-opacity="0.12" />
              <circle cx="${cx}" cy="${cy}" r="${rad}" fill="${col}" fill-opacity="0.88" stroke="#0a0a0d" stroke-width="2" />
              <text x="${cx + pref.dx}" y="${cy + pref.dy}" fill="#f3f1ec" font-size="10.2" font-family="sans-serif" font-weight="600" text-anchor="${pref.anchor}" opacity="0.9">${esc(shortName)}</text>
            </g>
          `;
        }).join("")}
      </svg>
    `;

    wrap.querySelectorAll(".scatter-pt").forEach((g) => {
      const rec = recordById.get(g.dataset.id);
      if (!rec) return;
      g.addEventListener("mousemove", (e) => {
        showTooltip(e, `
          <b>${esc(rec.name)}</b>
          <div class="tt-row"><span>Overall Mean</span><span>${fmtScore(rec.mean, 2)}</span></div>
          <div class="tt-row"><span>3D Dragon</span><span>${fmtDragonScore(rec.dragonScore)}</span></div>
          <div class="tt-row"><span>30s Song</span><span>${fmtDragonScore(rec.songScore)}</span></div>
          <div class="tt-row"><span>Halite II</span><span>${rec.halite ? `${rec.halite.rank_score.toFixed(2)} (#${rec.halite.rank})` : "—"}</span></div>
        `);
      });
      g.addEventListener("mouseleave", hideTooltip);
      g.addEventListener("click", () => openDossier(rec.id));
    });
  }

  function renderOverall() {
    const stat = document.getElementById("overall-stat");
    stat.innerHTML = `<span class="big">${overallRanked.length}</span><span class="lbl">Active Ranked Models</span>`;

    const list = getFilteredOverall();
    const tableWrap = document.getElementById("overall-table-wrap");
    const scatterWrap = document.getElementById("overall-scatter-wrap");

    if (state.overallView === "table") {
      tableWrap.style.display = "";
      scatterWrap.style.display = "none";
      renderOverallTable(list);
    } else {
      tableWrap.style.display = "none";
      scatterWrap.style.display = "";
      renderOverallScatter(list);
    }

    document.getElementById("overall-note").innerHTML = `
      <span>Showing ${list.length} of ${overallRanked.length} active models · ${archivedModels.length} excluded in <a href="#boycot-anthropic" style="text-decoration:underline">#boycot-anthropic</a></span>
      <span>${hasAnyScoredWebsite ? "Websites included in mean" : "Website Design excluded from mean until first scored entry"}</span>
    `;
  }

  /* ------------------------------------------------------------------------
     02. 3D DRAGON BENCHMARK
     ------------------------------------------------------------------------ */
  function renderDragonChart() {
    const wrap = document.getElementById("dragon-chart-wrap");
    const W = 960, H = 136;
    const pad = { l: 28, r: 14, t: 12, b: 28 };
    const pw = W - pad.l - pad.r;
    const ph = H - pad.t - pad.b;
    const n = dragonsRanked.length;
    const bw = Math.max(12, pw / n - 5);

    wrap.innerHTML = `
      <div class="chart-panel-head" style="margin-bottom:8px;">
        <div>
          <h3 class="chart-title">Score Profile Across ${n} Active Dragons</h3>
          <p class="chart-sub">Click any bar to inspect the full-resolution render in the lightbox.</p>
        </div>
        <div class="chart-legend">
          <span class="legend-item"><span class="legend-swatch" style="background:var(--accent)"></span>Top Tier (≥8.0)</span>
          <span class="legend-item"><span class="legend-swatch" style="background:#b0aba2"></span>Mid Tier</span>
          <span class="legend-item"><span class="legend-swatch" style="background:#56524c"></span>Entry Tier (&lt;3.0)</span>
        </div>
      </div>
      <svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Bar chart of 3D Dragon benchmark scores">
        ${[0, 5, 10].map((t) => {
          const y = pad.t + (1 - t / 10) * ph;
          return `
            <line x1="${pad.l}" y1="${y}" x2="${W - pad.r}" y2="${y}" stroke="rgba(243,241,236,0.06)" />
            <text x="${pad.l - 8}" y="${y + 3.5}" fill="#76716a" font-size="10" font-family="monospace" text-anchor="end">${t}</text>
          `;
        }).join("")}
        ${dragonsRanked.map((d, i) => {
          const x = pad.l + i * (pw / n) + 2;
          const h = Math.max(3, (d.score / 10) * ph);
          const y = pad.t + ph - h;
          const col = d.score >= 8 ? "#ff4a1c" : d.score >= 3 ? "#b0aba2" : "#56524c";
          return `
            <g class="dragon-bar-hit" data-didx="${i}" style="cursor:pointer">
              <rect x="${x}" y="${pad.t}" width="${bw}" height="${ph}" fill="transparent" />
              <rect x="${x}" y="${y}" width="${bw}" height="${h}" rx="2" fill="${col}" fill-opacity="0.92" />
              <text x="${x + bw / 2}" y="${H - 14}" fill="#76716a" font-size="9" font-family="monospace" text-anchor="middle">${i + 1}</text>
            </g>
          `;
        }).join("")}
      </svg>
    `;

    wrap.querySelectorAll(".dragon-bar-hit").forEach((g) => {
      const idx = Number(g.dataset.didx);
      const d = dragonsRanked[idx];
      g.addEventListener("mousemove", (e) => {
        showTooltip(e, `
          <b>#${idx + 1} · ${esc(d.dragon)}</b>
          <div class="tt-row"><span>Model</span><span>${esc(d.name)}</span></div>
          <div class="tt-row"><span>Score</span><span>${fmtDragonScore(d.score)} / 10</span></div>
          <div class="tt-row"><span>Build Time</span><span>${esc(d.time || "—")}</span></div>
        `);
      });
      g.addEventListener("mouseleave", hideTooltip);
      g.addEventListener("click", () => openLightbox(dragonsRanked, idx));
    });
  }

  function getFilteredDragons() {
    const q = state.dragonSearch.trim().toLowerCase();
    const list = dragonsRanked.filter((d) => {
      if (state.dragonLab !== "all" && d.lab !== state.dragonLab) return false;
      if (q && !`${d.name} ${d.dragon} ${d.summary}`.toLowerCase().includes(q)) return false;
      return true;
    });
    switch (state.dragonSort) {
      case "score-asc": list.sort((a, b) => a.score - b.score); break;
      case "time-asc": list.sort((a, b) => parseBuildTimeSec(a.time) - parseBuildTimeSec(b.time)); break;
      case "date-desc": list.sort((a, b) => (b.date || "").localeCompare(a.date || "") || b.score - a.score); break;
      default: list.sort((a, b) => b.score - a.score);
    }
    return list;
  }

  function renderDragons() {
    const stat = document.getElementById("dragon-stat");
    const avg = dragonsRanked.reduce((s, d) => s + d.score, 0) / dragonsRanked.length;
    stat.innerHTML = `<span class="big">${avg.toFixed(1)}</span><span class="lbl">Mean Score · ${dragonsRanked.length} Active</span>`;

    const list = getFilteredDragons();
    const container = document.getElementById("dragon-content");

    if (!list.length) {
      container.innerHTML = `<div class="empty-state">No dragons match your current filter.</div>`;
      return;
    }

    if (state.dragonView === "grid") {
      container.innerHTML = `
        <div class="dragon-grid">
          ${list.map((d, idx) => {
            const contain = isContainFit(d.fit);
            const pct = Math.min(100, (d.score / 10) * 100);
            return `
              <article class="dragon-card ${d.dragonRank <= 3 ? "rank-top" : ""}" data-dragon-idx="${idx}" tabindex="0" role="button" aria-label="Inspect ${esc(d.dragon)} by ${esc(d.name)}">
                <div class="dragon-media">
                  <img class="dragon-media-bg" src="${esc(d.img)}" alt="" aria-hidden="true" loading="lazy" />
                  <img class="dragon-media-img ${contain ? "is-contain" : ""}" src="${esc(d.img)}" alt="${esc(d.dragon)} rendered by ${esc(d.name)}" loading="lazy" />
                  <span class="dragon-rank-tag">#${String(d.dragonRank).padStart(2, "0")}</span>
                  <span class="dragon-score-tag">${fmtDragonScore(d.score)} <small>/10</small></span>
                </div>
                <div class="dragon-info">
                  <div class="dragon-title-row">
                    <h3 class="dragon-name">${esc(d.dragon)}</h3>
                    <div class="dragon-model-line">${labIcon(d.lab)}<span>${esc(d.name)}</span></div>
                  </div>
                  <p class="dragon-summary">${esc(d.summary)}</p>
                  <div class="dragon-foot">
                    <span>${esc(d.time || "—")} · ${esc(d.date || "—")}</span>
                    <div class="score-bar-track dragon-bar"><div class="score-bar-fill" style="width:${pct}%"></div></div>
                  </div>
                </div>
              </article>
            `;
          }).join("")}
        </div>
      `;
    } else {
      container.innerHTML = `
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Rank</th>
                <th>Dragon &amp; Model</th>
                <th>Summary</th>
                <th class="num">Build Time</th>
                <th class="num">Date</th>
                <th class="num">Score</th>
              </tr>
            </thead>
            <tbody>
              ${list.map((d, idx) => `
                <tr data-dragon-idx="${idx}">
                  <td class="rank-cell ${d.dragonRank <= 3 ? `top-${d.dragonRank}` : ""}">#${String(d.dragonRank).padStart(2, "0")}</td>
                  <td>
                    <div class="model-cell">
                      <img class="model-mini-thumb" src="${esc(d.img)}" alt="" loading="lazy" />
                      <div class="model-name-block">
                        <div class="model-name">${esc(d.dragon)}</div>
                        <div class="model-sub">${labIcon(d.lab)} ${esc(d.name)}</div>
                      </div>
                    </div>
                  </td>
                  <td style="max-width:340px;color:var(--ink-secondary);font-size:0.8rem;">${esc(d.summary)}</td>
                  <td class="num">${esc(d.time || "—")}</td>
                  <td class="num" style="color:var(--ink-muted)">${esc(d.date || "—")}</td>
                  <td class="num">
                    <div class="score-pair">
                      <div class="score-bar-track"><div class="score-bar-fill" style="width:${Math.min(100, d.score * 10)}%"></div></div>
                      <span class="overall-score-num">${fmtDragonScore(d.score)}</span>
                    </div>
                  </td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      `;
    }

    container.querySelectorAll("[data-dragon-idx]").forEach((el) => {
      const open = () => openLightbox(list, Number(el.dataset.dragonIdx));
      el.addEventListener("click", open);
      el.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } });
    });
  }

  /* ------------------------------------------------------------------------
     03. 30s SONG BENCHMARK — NATIVE AUDIO + SYNCED PROCEDURAL CANVAS VIZ
     (Avoids createMediaElementSource CORS silencing on file://!)
     ------------------------------------------------------------------------ */
  const audioEl = new Audio();
  audioEl.preload = "metadata";
  let vizRaf = 0;

  const vizCanvas = document.getElementById("song-viz");
  const vizCtx = vizCanvas ? vizCanvas.getContext("2d") : null;

  function drawVisualizerFrame() {
    if (!vizCtx || !vizCanvas) return;
    const W = vizCanvas.width;
    const H = vizCanvas.height;
    vizCtx.clearRect(0, 0, W, H);

    const track = songEntries[state.currentSongIdx];
    const seed = hashSeed(track ? track.id : "dragonmaxing");
    const t = audioEl.currentTime || 0;
    const dur = audioEl.duration || (track ? track.durationSec : 28) || 28;
    const prog = Math.min(1, Math.max(0, t / dur));
    const bars = 64;
    const gap = 3;
    const bw = (W - gap * (bars - 1) - 16) / bars;

    for (let i = 0; i < bars; i++) {
      const p = i / (bars - 1);
      // Deterministic musical envelope shape unique to each track
      const n1 = Math.sin(p * Math.PI * 3.1 + (seed % 7)) * 0.28 + 0.45;
      const n2 = Math.cos(i * 0.72 + (seed % 19)) * 0.2;
      const arch = Math.sin(p * Math.PI) * 0.35 + 0.2;
      const liveMod = state.isPlaying
        ? (0.62 + 0.38 * Math.sin(t * 7.2 + i * 0.55) * Math.cos(t * 3.4 - i * 0.3))
        : 0.78;
      const amp = Math.min(0.94, Math.max(0.12, (n1 + n2) * arch * liveMod + 0.14));
      const bh = amp * (H - 18);
      const x = 8 + i * (bw + gap);
      const y = (H - bh) / 2;

      const played = p <= prog;
      vizCtx.fillStyle = played
        ? (state.isPlaying ? "#f2b749" : "#d8a441")
        : "rgba(243, 241, 236, 0.16)";
      vizCtx.fillRect(x, y, bw, bh);
    }

    // Playhead cursor line
    if (prog > 0) {
      const px = 8 + prog * (W - 16);
      vizCtx.fillStyle = "#ff4a1c";
      vizCtx.fillRect(px - 1, 4, 2, H - 8);
    }

    if (state.isPlaying) {
      vizRaf = requestAnimationFrame(drawVisualizerFrame);
    }
  }

  function updateAudioUI() {
    const track = songEntries[state.currentSongIdx];
    const deckPlay = document.getElementById("deck-play");
    const vinylBtn = document.getElementById("deck-vinyl-btn");
    const vinylGlyph = document.getElementById("deck-vinyl-glyph");
    const miniPlay = document.getElementById("mini-play");
    const dock = document.getElementById("mini-dock");

    const sym = state.isPlaying ? "❚❚" : "▶";
    if (deckPlay) deckPlay.textContent = sym;
    if (vinylGlyph) vinylGlyph.textContent = sym;
    if (miniPlay) miniPlay.textContent = sym;
    if (vinylBtn) vinylBtn.classList.toggle("playing", state.isPlaying);
    if (dock) dock.classList.toggle("visible", state.audioEngaged && Boolean(track));

    if (track) {
      document.getElementById("deck-kicker").textContent = state.isPlaying
        ? `Now Playing · #${String(track.rank).padStart(2, "0")} · ${fmtDragonScore(track.score)}/10`
        : `Selected · #${String(track.rank).padStart(2, "0")} · ${fmtDragonScore(track.score)}/10`;
      document.getElementById("deck-title").textContent = track.title;
      document.getElementById("deck-artist").innerHTML = `${labIcon(track.model.lab)}<span>${esc(track.model.name)}</span><span class="mono" style="opacity:.6">· ${esc(track.duration)} · ${esc(track.time || "—")}</span>`;
      document.getElementById("mini-title").textContent = track.title;
      document.getElementById("mini-artist").textContent = `${track.model.name} · ${fmtDragonScore(track.score)}/10`;
    }

    const dur = audioEl.duration || (track ? track.durationSec : 0) || 0;
    const cur = audioEl.currentTime || 0;
    const pct = dur > 0 ? (cur / dur) * 100 : 0;
    document.getElementById("deck-scrub").value = String(pct);
    document.getElementById("mini-scrub").value = String(pct);
    document.getElementById("deck-time").textContent = `${fmtClock(cur)} / ${dur > 0 ? fmtClock(dur) : (track ? track.duration : "0:00")}`;
    document.getElementById("mini-time").textContent = fmtClock(cur);

    document.querySelectorAll(".track-row").forEach((row) => {
      const idx = Number(row.dataset.trackIdx);
      const isCur = idx === state.currentSongIdx;
      row.classList.toggle("playing", isCur && state.audioEngaged);
      const btn = row.querySelector(".track-play");
      if (btn && !btn.disabled) {
        btn.textContent = isCur && state.isPlaying ? "❚❚" : "▶";
      }
    });

    cancelAnimationFrame(vizRaf);
    drawVisualizerFrame();
  }

  function playTrackAtIndex(idx, forcePlay = true) {
    const track = songEntries[idx];
    if (!track || !track.playable) return;
    const sameTrack = state.currentSongIdx === idx && audioEl.src && audioEl.src.endsWith(track.audio.split("/").pop());

    if (sameTrack && forcePlay === "toggle") {
      if (audioEl.paused) {
        state.audioEngaged = true;
        audioEl.play().catch(() => {});
      } else {
        audioEl.pause();
      }
      return;
    }

    state.currentSongIdx = idx;
    state.audioEngaged = true;
    if (audioEl.getAttribute("src") !== track.audio) {
      audioEl.src = track.audio;
    }
    if (forcePlay) {
      audioEl.play().catch(() => {
        state.isPlaying = false;
        updateAudioUI();
      });
    } else {
      updateAudioUI();
    }
  }

  function stepTrack(delta) {
    const len = songEntries.length;
    for (let step = 1; step <= len; step++) {
      const idx = (state.currentSongIdx + delta * step + len) % len;
      if (songEntries[idx] && songEntries[idx].playable) {
        playTrackAtIndex(idx, true);
        return;
      }
    }
  }

  function initAudioEngine() {
    audioEl.addEventListener("play", () => { state.isPlaying = true; updateAudioUI(); });
    audioEl.addEventListener("pause", () => { state.isPlaying = false; updateAudioUI(); });
    audioEl.addEventListener("timeupdate", updateAudioUI);
    audioEl.addEventListener("loadedmetadata", updateAudioUI);
    audioEl.addEventListener("ended", () => {
      state.isPlaying = false;
      if (state.autoAdvance) stepTrack(1);
      else updateAudioUI();
    });
    audioEl.addEventListener("error", () => {
      state.isPlaying = false;
      updateAudioUI();
    });

    const toggleCurrent = () => playTrackAtIndex(state.currentSongIdx, "toggle");
    document.getElementById("deck-play").addEventListener("click", toggleCurrent);
    document.getElementById("deck-vinyl-btn").addEventListener("click", toggleCurrent);
    document.getElementById("mini-play").addEventListener("click", toggleCurrent);

    document.getElementById("deck-prev").addEventListener("click", () => stepTrack(-1));
    document.getElementById("mini-prev").addEventListener("click", () => stepTrack(-1));
    document.getElementById("deck-next").addEventListener("click", () => stepTrack(1));
    document.getElementById("mini-next").addEventListener("click", () => stepTrack(1));

    const handleScrub = (el) => {
      const dur = audioEl.duration;
      if (dur && Number.isFinite(dur)) {
        audioEl.currentTime = (Number(el.value) / 100) * dur;
        updateAudioUI();
      }
    };
    document.getElementById("deck-scrub").addEventListener("input", (e) => handleScrub(e.target));
    document.getElementById("mini-scrub").addEventListener("input", (e) => handleScrub(e.target));

    const autoBtn = document.getElementById("deck-auto");
    autoBtn.addEventListener("click", () => {
      state.autoAdvance = !state.autoAdvance;
      autoBtn.classList.toggle("active", state.autoAdvance);
    });

    const muteBtn = document.getElementById("deck-mute");
    muteBtn.addEventListener("click", () => {
      audioEl.muted = !audioEl.muted;
      muteBtn.textContent = audioEl.muted ? "🔇" : "🔊";
      muteBtn.classList.toggle("active", audioEl.muted);
    });

    document.getElementById("mini-close").addEventListener("click", () => {
      audioEl.pause();
      state.audioEngaged = false;
      updateAudioUI();
    });
  }

  function renderSongs() {
    const playable = songEntries.filter((s) => s.playable);
    document.getElementById("song-stat").innerHTML =
      `<span class="big">${playable.length}<span style="color:var(--ink-muted);font-size:0.6em"> / ${activeModels.length}</span></span><span class="lbl">Playable Tracks</span>`;

    const listEl = document.getElementById("song-tracklist");
    listEl.innerHTML = songEntries.map((s, idx) => {
      const pct = typeof s.score === "number" ? Math.min(100, (s.score / 10) * 100) : 0;
      const isDnf = !s.playable;
      return `
        <div class="track-row ${isDnf ? "is-dnf" : ""}" data-track-idx="${idx}">
          <span class="rank-cell ${s.rank <= 3 ? `top-${s.rank}` : ""}">#${String(s.rank).padStart(2, "0")}</span>
          <button type="button" class="track-play" ${isDnf ? "disabled title='No rendered audio (DNF)'" : ""} aria-label="Play ${esc(s.title)}">
            ${isDnf ? "—" : "▶"}
          </button>
          <div style="min-width:0">
            <div class="track-title">
              <span class="t-name">${esc(s.title)}</span>
              ${isDnf ? `<span class="badge badge-dnf">DNF</span>` : ""}
            </div>
            <div class="track-model">${labIcon(s.model.lab)}<span>${esc(s.model.name)}</span></div>
          </div>
          <div class="track-summary track-summary-col">${esc(s.summary)}</div>
          <div class="track-meta track-dur-col">${esc(s.duration)}</div>
          <div class="track-meta track-time-col" style="color:var(--ink-muted)">${esc(s.time || "—")}</div>
          <div class="score-pair">
            <div class="score-bar-track"><div class="score-bar-fill song" style="width:${pct}%"></div></div>
            <span class="overall-score-num">${fmtDragonScore(s.score)}</span>
          </div>
        </div>
      `;
    }).join("");

    listEl.querySelectorAll(".track-play:not(:disabled)").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const idx = Number(btn.closest(".track-row").dataset.trackIdx);
        playTrackAtIndex(idx, "toggle");
      });
    });

    listEl.querySelectorAll(".track-row:not(.is-dnf)").forEach((row) => {
      row.addEventListener("click", () => {
        const idx = Number(row.dataset.trackIdx);
        playTrackAtIndex(idx, "toggle");
      });
    });

    // Queue shelf
    const qEl = document.getElementById("song-queue-shelf");
    if (songQueue.length) {
      qEl.innerHTML = `
        <div class="queue-head">
          <span>Song Generation Queue · Needs to be Generated</span>
          <span>${songQueue.length} Models</span>
        </div>
        <div class="queue-grid">
          ${songQueue.map((m) => `
            <span class="queue-chip">${labIcon(m.lab)}<span>${esc(m.name)}</span><span class="q-state">Generate</span></span>
          `).join("")}
        </div>
      `;
    } else {
      qEl.style.display = "none";
    }

    updateAudioUI();
  }

  /* ------------------------------------------------------------------------
     04. HALITE II TOURNAMENT & LIVE REPLAY THEATER
     ------------------------------------------------------------------------ */
  function renderHaliteWhiskerChart() {
    const wrap = document.getElementById("halite-whisker-wrap");
    const bots = haliteBots;
    const minVal = -12, maxVal = 44;
    const W = 940, rowH = 22, pad = { l: 215, r: 46, t: 18, b: 28 };
    const H = pad.t + pad.b + bots.length * rowH;
    const pw = W - pad.l - pad.r;
    const sx = (v) => pad.l + ((v - minVal) / (maxVal - minVal)) * pw;
    const ticks = [-10, 0, 10, 20, 30, 40];

    wrap.innerHTML = `
      <div class="chart-panel-head" style="margin-bottom:10px;">
        <div>
          <h3 class="chart-title">TrueSkill Rating Intervals · <span class="math-sym">μ ± 3σ</span></h3>
          <p class="chart-sub">Dot marks conservative rank score (<span class="math-sym">μ − 3σ</span>); bar spans full 99.7% confidence band to <span class="math-sym">μ + 3σ</span>. Click any bot to filter its matches.</p>
        </div>
        <div class="chart-legend">
          <span class="legend-item"><span class="legend-swatch" style="background:var(--c-human)"></span>Human Baseline</span>
          <span class="legend-item"><span class="legend-swatch" style="background:var(--accent)"></span>LLM Bot</span>
          <span class="legend-item"><span class="legend-swatch" style="background:var(--c-starter)"></span>Starter Bot</span>
        </div>
      </div>
      <svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Halite II TrueSkill uncertainty interval chart">
        ${ticks.map((t) => `
          <line x1="${sx(t)}" y1="${pad.t}" x2="${sx(t)}" y2="${H - pad.b}" stroke="${t === 0 ? "rgba(243,241,236,0.2)" : "rgba(243,241,236,0.06)"}" />
          <text x="${sx(t)}" y="${H - 12}" fill="#76716a" font-size="10" font-family="monospace" text-anchor="middle">${t}</text>
        `).join("")}
        ${bots.map((b, i) => {
          const y = pad.t + i * rowH + rowH / 2;
          const lo = b.mu - 3 * b.sigma;
          const hi = b.mu + 3 * b.sigma;
          const col = b.kind === "human" ? "#c5ec98" : b.kind === "starter" ? "#7c7770" : "#ff4a1c";
          return `
            <g class="h-whisker-row" data-bot-id="${esc(b.id)}" style="cursor:pointer">
              <rect x="0" y="${y - rowH / 2}" width="${W}" height="${rowH}" fill="transparent" />
              <text x="${pad.l - 12}" y="${y + 4}" fill="${b.kind === "human" ? "#c5ec98" : "#f3f1ec"}" font-size="11" font-family="sans-serif" font-weight="${i < 4 ? 700 : 500}" text-anchor="end">
                #${b.rank} ${esc(b.displayName)}
              </text>
              <line x1="${sx(lo)}" y1="${y}" x2="${sx(hi)}" y2="${y}" stroke="${col}" stroke-width="3" stroke-opacity="0.34" stroke-linecap="round" />
              <line x1="${sx(b.mu)}" y1="${y - 6}" x2="${sx(b.mu)}" y2="${y + 6}" stroke="${col}" stroke-width="1.6" stroke-opacity="0.85" />
              <circle cx="${sx(b.rank_score)}" cy="${y}" r="4.5" fill="${col}" stroke="#0a0a0d" stroke-width="1.5" />
              <text x="${W - pad.r + 8}" y="${y + 3.5}" fill="#b0aba2" font-size="10" font-family="monospace">${b.rank_score.toFixed(1)}</text>
            </g>
          `;
        }).join("")}
      </svg>
    `;

    wrap.querySelectorAll(".h-whisker-row").forEach((g) => {
      const bot = haliteBotDisplay.get(g.dataset.botId);
      if (!bot) return;
      g.addEventListener("mousemove", (e) => {
        showTooltip(e, `
          <b>#${bot.rank} · ${esc(bot.displayName)} (${esc(bot.bot_name)})</b>
          <div class="tt-row"><span>μ − 3σ</span><span>${bot.rank_score.toFixed(2)}</span></div>
          <div class="tt-row"><span>μ ± σ</span><span>${bot.mu.toFixed(2)} ± ${bot.sigma.toFixed(2)}</span></div>
          <div class="tt-row"><span>Win Rate</span><span>${bot.wins}/${bot.games} (${bot.win_rate.toFixed(1)}%)</span></div>
          <div class="tt-row"><span>Avg Ships</span><span>${bot.avg_ships.toFixed(1)}</span></div>
        `);
      });
      g.addEventListener("mouseleave", hideTooltip);
      g.addEventListener("click", () => {
        document.getElementById("match-bot").value = bot.id;
        state.matchBot = bot.id;
        applyMatchFilters(true);
        document.getElementById("halite-arena").scrollIntoView({ behavior: "smooth" });
      });
    });
  }

  function renderHaliteTable() {
    document.getElementById("halite-stat").innerHTML =
      `<span class="big">${H2.total_matches}</span><span class="lbl">Matches · ${H2.leaderboard.length} Bots</span>`;

    const dir = state.haliteSortDir === "asc" ? 1 : -1;
    const sorted = [...haliteBots].sort((a, b) => (a[state.haliteSort] - b[state.haliteSort]) * dir);

    const thSort = (key, label, num = true) => {
      const cls = ["sortable", num ? "num" : "", state.haliteSort === key ? `sorted ${state.haliteSortDir}` : ""].filter(Boolean).join(" ");
      return `<th class="${cls}" data-hsort="${key}">${label}</th>`;
    };

    const wrap = document.getElementById("halite-table-wrap");
    wrap.innerHTML = `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Rank</th>
              <th>Bot &amp; Model</th>
              <th>Lang</th>
              ${thSort("rank_score", `TrueSkill <span class="math-sym">μ−3σ</span>`)}
              ${thSort("mu", `<span class="math-sym">μ ± σ</span>`)}
              ${thSort("win_rate", "Win Rate")}
              <th class="num">2P / 4P Wins</th>
              ${thSort("avg_rank", "Avg Rank")}
              ${thSort("avg_ships", "Avg Ships")}
              ${thSort("avg_damage", "Avg Damage")}
            </tr>
          </thead>
          <tbody>
            ${sorted.map((b) => {
              const barCls = b.kind === "human" ? "human" : b.kind === "starter" ? "starter" : "halite";
              const typeBadge = b.kind === "human"
                ? `<span class="badge badge-human">Human</span>`
                : b.kind === "starter"
                  ? `<span class="badge badge-starter">Starter</span>`
                  : "";
              return `
                <tr data-filter-bot="${esc(b.id)}">
                  <td class="rank-cell ${b.rank <= 3 ? `top-${b.rank}` : ""}">#${String(b.rank).padStart(2, "0")}</td>
                  <td>
                    <div class="model-name">${labIcon(b.lab)}<span>${esc(b.displayName)}</span>${typeBadge}</div>
                    <div class="model-sub">${esc(b.bot_name)} · ${b.games} games${b.errors ? ` · ${b.errors} err` : ""}</div>
                  </td>
                  <td><span class="badge badge-muted">${esc(b.lang)}</span></td>
                  <td class="num"><span class="overall-score-num" style="color:${b.kind === "human" ? "var(--c-human)" : "var(--ink-primary)"}">${b.rank_score.toFixed(2)}</span></td>
                  <td class="num" style="color:var(--ink-secondary)">${b.mu.toFixed(1)} ± ${b.sigma.toFixed(2)}</td>
                  <td class="num">
                    <div class="score-pair">
                      <div class="score-bar-track"><div class="score-bar-fill ${barCls}" style="width:${Math.min(100, b.win_rate)}%"></div></div>
                      <span>${b.win_rate.toFixed(1)}%</span>
                    </div>
                  </td>
                  <td class="num" style="color:var(--ink-secondary)">${b.wins_2p}/${b.games_2p} · ${b.wins_4p}/${b.games_4p}</td>
                  <td class="num">${b.avg_rank.toFixed(2)}</td>
                  <td class="num">${b.avg_ships.toFixed(1)}</td>
                  <td class="num">${Math.round(b.avg_damage).toLocaleString()}</td>
                </tr>
              `;
            }).join("")}
          </tbody>
        </table>
      </div>
    `;

    wrap.querySelectorAll("[data-hsort]").forEach((th) => {
      th.addEventListener("click", () => {
        const key = th.dataset.hsort;
        if (state.haliteSort === key) {
          state.haliteSortDir = state.haliteSortDir === "desc" ? "asc" : "desc";
        } else {
          state.haliteSort = key;
          state.haliteSortDir = key === "avg_rank" ? "asc" : "desc";
        }
        renderHaliteTable();
      });
    });

    wrap.querySelectorAll("[data-filter-bot]").forEach((tr) => {
      tr.addEventListener("click", () => {
        const id = tr.dataset.filterBot;
        document.getElementById("match-bot").value = id;
        state.matchBot = id;
        applyMatchFilters(true);
        document.getElementById("halite-arena").scrollIntoView({ behavior: "smooth" });
      });
    });
  }

  function populateMatchBotDropdown() {
    const sel = document.getElementById("match-bot");
    sel.innerHTML = `<option value="all">Bot: All ${haliteBots.length} Competitors</option>` +
      haliteBots.map((b) => `<option value="${esc(b.id)}">#${b.rank} ${esc(b.displayName)} (${esc(b.bot_name)})</option>`).join("");
  }

  function applyMatchFilters(autoSelectFirst = false) {
    const q = state.matchSearch.trim().toLowerCase();
    state.filteredMatches = H2.replays.filter((m) => {
      if (state.matchMode !== "all" && String(m.num_players) !== state.matchMode) return false;
      if (state.matchBot !== "all") {
        const p = m.players.find((pl) => pl.bot_id === state.matchBot);
        if (!p) return false;
        if (state.matchOutcome === "win" && m.winner !== state.matchBot) return false;
      } else if (state.matchOutcome === "win" && !m.winner) {
        return false;
      }
      if (q) {
        const hay = `${m.id} ${m.players.map((p) => `${p.bot_name} ${p.bot_id} ${(haliteBotDisplay.get(p.bot_id)?.displayName || "")}`).join(" ")}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    state.matchLimit = 30;
    renderMatchList();

    if (autoSelectFirst && state.filteredMatches.length) {
      loadReplay(state.filteredMatches[0].id);
    }
  }

  function renderMatchList() {
    const listEl = document.getElementById("match-list");
    const countEl = document.getElementById("match-count");
    const loadMoreBtn = document.getElementById("match-load-more");

    const total = state.filteredMatches.length;
    countEl.textContent = `${total} match${total === 1 ? "" : "es"}`;

    if (!total) {
      listEl.innerHTML = `<div class="empty-state">No matches match these filters.</div>`;
      loadMoreBtn.style.display = "none";
      return;
    }

    const slice = state.filteredMatches.slice(0, state.matchLimit);
    listEl.innerHTML = slice.map((m) => {
      const botsStr = m.players.map((p) => {
        const label = haliteBotDisplay.get(p.bot_id)?.displayName || p.bot_name;
        return p.bot_id === m.winner ? `<b>★ ${esc(label)}</b>` : esc(label);
      }).join(" · ");
      return `
        <button type="button" class="match-item ${m.id === state.activeMatchId ? "active" : ""}" data-match-id="${esc(m.id)}">
          <div class="match-item-top">
            <span class="match-item-id">${esc(m.id.toUpperCase())}</span>
            <span class="match-item-dims">${m.num_players}P · ${m.dims[0]}×${m.dims[1]} · ${m.turns}t</span>
          </div>
          <div class="match-item-bots">${botsStr}</div>
        </button>
      `;
    }).join("");

    listEl.querySelectorAll("[data-match-id]").forEach((btn) => {
      btn.addEventListener("click", () => loadReplay(btn.dataset.matchId));
    });

    loadMoreBtn.style.display = total > state.matchLimit ? "" : "none";
    loadMoreBtn.textContent = `Show More (${total - state.matchLimit} remaining)`;
  }

  async function loadReplay(matchId) {
    const match = H2.replays.find((r) => r.id === matchId);
    if (!match) return;
    state.activeMatchId = match.id;

    // Update header + player chips
    document.getElementById("replay-id").textContent = match.id.toUpperCase();
    document.getElementById("replay-mode").textContent = `${match.num_players}-Player`;
    document.getElementById("replay-meta").textContent = `${match.dims[0]}×${match.dims[1]} · ${match.turns} turns · ${match.size_kb} KB`;

    document.getElementById("replay-players").innerHTML = match.players.map((p, i) => {
      const disp = haliteBotDisplay.get(p.bot_id)?.displayName || p.bot_name;
      const col = PLAYER_COLORS[i % PLAYER_COLORS.length];
      const won = p.rank === 1;
      return `
        <span class="t-player-chip ${won ? "winner" : ""}">
          <i style="background:${col}"></i>
          <strong>#${p.rank} ${esc(disp)}</strong>
          <span class="tp-stats">${p.ships_produced} ships · ${p.damage.toLocaleString()} dmg</span>
        </span>
      `;
    }).join("");

    document.querySelectorAll(".match-item").forEach((el) => {
      el.classList.toggle("active", el.dataset.matchId === match.id);
    });

    // Safe cleanup of prior Halite viewer instance (guards rapid-click races)
    if (typeof state.replayCleanup === "function") {
      try { state.replayCleanup(); } catch (_) {}
      state.replayCleanup = null;
    }

    const reqId = ++state.replayReqId;
    const mountEl = document.getElementById("halite-viewer-mount");
    if (typeof window.mountHaliteViewer !== "function") {
      mountEl.innerHTML = `<div class="hlt-loading">Replay viewer script unavailable.</div>`;
      return;
    }

    const cleanup = await window.mountHaliteViewer(mountEl, match.file);
    if (reqId !== state.replayReqId) {
      if (typeof cleanup === "function") {
        try { cleanup(); } catch (_) {}
      }
      return;
    }
    state.replayCleanup = cleanup;
  }

  function stepReplay(delta) {
    const arr = state.filteredMatches.length ? state.filteredMatches : H2.replays;
    const idx = arr.findIndex((m) => m.id === state.activeMatchId);
    const nextIdx = (idx + delta + arr.length) % arr.length;
    loadReplay(arr[nextIdx].id);
  }

  function initHaliteControls() {
    populateMatchBotDropdown();

    document.getElementById("match-search").addEventListener("input", (e) => {
      state.matchSearch = e.target.value;
      applyMatchFilters(false);
    });
    document.getElementById("match-mode").addEventListener("change", (e) => {
      state.matchMode = e.target.value;
      applyMatchFilters(false);
    });
    document.getElementById("match-outcome").addEventListener("change", (e) => {
      state.matchOutcome = e.target.value;
      applyMatchFilters(false);
    });
    document.getElementById("match-bot").addEventListener("change", (e) => {
      state.matchBot = e.target.value;
      applyMatchFilters(false);
    });
    document.getElementById("match-load-more").addEventListener("click", () => {
      state.matchLimit += 40;
      renderMatchList();
    });

    document.getElementById("replay-prev-btn").addEventListener("click", () => stepReplay(-1));
    document.getElementById("replay-next-btn").addEventListener("click", () => stepReplay(1));
    document.getElementById("replay-random-btn").addEventListener("click", () => {
      const arr = state.filteredMatches.length ? state.filteredMatches : H2.replays;
      const pick = arr[Math.floor(Math.random() * arr.length)];
      if (pick) loadReplay(pick.id);
    });

    document.querySelectorAll("[data-preset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const p = btn.dataset.preset;
        if (p === "epic") {
          const m = H2.replays.find((r) => r.id === "m018") || H2.replays[0];
          loadReplay(m.id);
        } else if (p === "damage") {
          const m = H2.replays.reduce((best, r) =>
            r.players.reduce((s, x) => s + x.damage, 0) > best.players.reduce((s, x) => s + x.damage, 0) ? r : best
          , H2.replays[0]);
          loadReplay(m.id);
        } else if (p === "ships") {
          const m = H2.replays.reduce((best, r) =>
            r.players.reduce((s, x) => s + x.ships_produced, 0) > best.players.reduce((s, x) => s + x.ships_produced, 0) ? r : best
          , H2.replays[0]);
          loadReplay(m.id);
        } else if (p === "random") {
          const m = H2.replays[Math.floor(Math.random() * H2.replays.length)];
          loadReplay(m.id);
        }
      });
    });

    renderMatchList();
    // Auto-mount featured 4P clash (m018: Claude Opus vs GPT-6.3 Astra vs FakePsyho vs GPT-6.1 Terra)
    const defaultMatch = H2.replays.find((r) => r.id === "m018") || H2.replays[0];
    if (defaultMatch) loadReplay(defaultMatch.id);
  }

  /* ------------------------------------------------------------------------
     05. WEBSITE DESIGN BENCHMARK
     ------------------------------------------------------------------------ */
  function switchToSite(modelId, fallbackUrl) {
    if (window.parent && window.parent !== window) {
      window.parent.postMessage({ type: "dragonmaxing:switch-site", siteId: modelId }, "*");
    } else if (fallbackUrl) {
      window.location.href = fallbackUrl;
    }
  }

  function renderWebsites() {
    const entries = Object.entries(DM.websites || {})
      .filter(([id]) => !boycottedSet.has(id))
      .map(([id, w]) => {
        const model = modelById.get(id) || { id, name: id, lab: "strata" };
        return { id, model, ...w };
      })
      .sort((a, b) => {
        if (a.status === "scored" && b.status === "scored") return (b.score ?? -1) - (a.score ?? -1);
        if (a.status === "scored") return -1;
        if (b.status === "scored") return 1;
        return (b.date || "").localeCompare(a.date || "");
      });

    const isHeliumListed = entries.some((e) => e.id === "gemini-helium");
    const queued = activeModels.filter((m) => !DM.websites || !DM.websites[m.id]);

    document.getElementById("website-stat").innerHTML =
      `<span class="big">${entries.length}</span><span class="lbl">Generated · ${queued.length} Queued</span>`;

    const grid = document.getElementById("websites-grid");
    const cardsHtml = [];

    // Highlight this live site if not yet registered in benchmark-data.js
    if (!isHeliumListed) {
      const hm = modelById.get("gemini-helium") || { id: "gemini-helium", name: "Gemini Helium", lab: "google" };
      cardsHtml.push(`
        <article class="website-card current-view">
          <div class="website-preview">
            <div class="website-preview-placeholder">
              <img src="${esc(DM.branding.logoTransparent || DM.branding.logo)}" alt="DragonMaxing" />
              <span class="badge badge-accent">Currently Viewing · Ember Index</span>
            </div>
          </div>
          <div class="website-body">
            <div class="website-top">
              <div>
                <h3 class="website-title">Ember Index</h3>
                <div class="website-model">${labIcon(hm.lab)}<span>${esc(hm.name)}</span></div>
              </div>
              <span class="badge badge-accent">Live Now</span>
            </div>
            <p class="website-summary">
              A Swiss-editorial obsidian &amp; vermilion benchmark monograph featuring interactive SVG charts,
              a persistent audio console, uncropped dragon lightboxes, and a live 60 FPS Halite II war room.
            </p>
            <div class="website-foot">
              <span class="website-meta">Offline-ready · Zero CDN deps</span>
              <span class="badge badge-muted">Active Design</span>
            </div>
          </div>
        </article>
      `);
    }

    for (const e of entries) {
      const isScored = e.status === "scored" && typeof e.score === "number";
      const isCurrent = e.id === "gemini-helium";
      cardsHtml.push(`
        <article class="website-card ${isCurrent ? "current-view" : ""}">
          <div class="website-preview">
            ${e.preview
              ? `<img src="${esc(e.preview)}" alt="${esc(e.title)} website preview" loading="lazy" />`
              : `<div class="website-preview-placeholder"><img src="${esc(DM.branding.logoTransparent || DM.branding.logo)}" alt="" /><span class="badge badge-violet">${esc(e.title)}</span></div>`
            }
          </div>
          <div class="website-body">
            <div class="website-top">
              <div>
                <h3 class="website-title">${esc(e.title)}</h3>
                <div class="website-model">${labIcon(e.model.lab)}<span>${esc(e.model.name)}</span></div>
              </div>
              ${isScored
                ? `<span class="dragon-score-tag" style="position:static">${fmtDragonScore(e.score)} <small>/10</small></span>`
                : `<span class="badge badge-amber">Ready to Score</span>`}
            </div>
            <p class="website-summary">${esc(e.summary || "")}</p>
            <div class="website-foot">
              <span class="website-meta">${esc(e.time || "—")} · ${esc(e.date || "—")}</span>
              ${isCurrent
                ? `<span class="badge badge-accent">Active Design</span>`
                : `<button type="button" class="btn btn-primary btn-sm" data-switch-site="${esc(e.id)}" data-switch-url="${esc(e.url || "")}">Switch Design →</button>`}
            </div>
          </div>
        </article>
      `);
    }

    grid.innerHTML = cardsHtml.join("");
    grid.querySelectorAll("[data-switch-site]").forEach((btn) => {
      btn.addEventListener("click", () => switchToSite(btn.dataset.switchSite, btn.dataset.switchUrl));
    });

    const qEl = document.getElementById("websites-queue-shelf");
    if (queued.length) {
      qEl.innerHTML = `
        <div class="queue-head">
          <span>Website Design Queue · Needs to be Generated</span>
          <span>${queued.length} Models</span>
        </div>
        <div class="queue-grid">
          ${queued.map((m) => `
            <span class="queue-chip">${labIcon(m.lab)}<span>${esc(m.name)}</span><span class="q-state">${m.id === "gemini-helium" ? "This Page" : "Generate"}</span></span>
          `).join("")}
        </div>
      `;
    } else {
      qEl.style.display = "none";
    }
  }

  /* ------------------------------------------------------------------------
     06. EXCLUDED ARCHIVE (#boycot-anthropic)
     ------------------------------------------------------------------------ */
  function renderArchive() {
    document.getElementById("archive-stat").innerHTML =
      `<span class="big">${archivedModels.length}</span><span class="lbl">Archived Entries</span>`;
    document.getElementById("archive-ids-note").textContent =
      `IDs: ${DM.boycottedIds.join(", ")}`;

    const grid = document.getElementById("archive-grid");
    grid.innerHTML = archivedModels.map((m, idx) => `
      <article class="archive-card" data-arch-idx="${idx}" tabindex="0" role="button" aria-label="View archived render for ${esc(m.name)}">
        <div class="archive-img-wrap">
          <img class="${isContainFit(m.fit) ? "is-contain" : ""}" src="${esc(m.img)}" alt="${esc(m.dragon)}" loading="lazy" />
        </div>
        <div class="archive-body">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">
            <span class="badge badge-muted">Excluded</span>
            <span class="mono" style="font-size:0.74rem;color:var(--ink-muted)">${fmtDragonScore(m.score)} / 10</span>
          </div>
          <h3>${esc(m.dragon)}</h3>
          <div class="archive-meta">
            <span>${labIcon(m.lab)} ${esc(m.name)}</span>
            <span>· ${esc(m.time || "—")}</span>
            <span>· ${esc(m.date || "—")}</span>
          </div>
          <p class="archive-summary">${esc(m.summary)}</p>
        </div>
      </article>
    `).join("");

    grid.querySelectorAll("[data-arch-idx]").forEach((card) => {
      const open = () => openLightbox(archivedModels, Number(card.dataset.archIdx));
      card.addEventListener("click", open);
      card.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } });
    });
  }

  /* ------------------------------------------------------------------------
     Lightbox Modal (Dragons + Archive)
     ------------------------------------------------------------------------ */
  const lbModal = document.getElementById("lightbox-modal");

  function renderLightboxItem() {
    const d = state.lightboxList[state.lightboxIdx];
    if (!d) return;
    const img = document.getElementById("lb-img");
    img.src = d.img;
    img.alt = `${d.dragon} by ${d.name}`;

    const isArchived = boycottedSet.has(d.id);
    const buildSec = parseBuildTimeSec(d.time);
    const buildNote = Number.isFinite(buildSec)
      ? (buildSec <= dragonMedianBuildSec ? "Faster than median" : "Longer than median")
      : "—";

    document.getElementById("lb-meta").innerHTML = `
      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding-right:34px;">
        ${isArchived ? `<span class="badge badge-muted">Excluded Archive</span>` : `<span class="badge badge-accent">3D Dragon · #${String(d.dragonRank || "—").padStart(2, "0")}</span>`}
      </div>
      <div>
        <h2 style="margin:0;font-size:1.5rem;font-weight:800;letter-spacing:-0.025em;line-height:1.15;">${esc(d.dragon)}</h2>
        <div style="display:inline-flex;align-items:center;gap:7px;margin-top:6px;color:var(--ink-secondary);font-size:0.9rem;">
          ${labIcon(d.lab, "lg")}<span>${esc(d.name)}</span>
        </div>
      </div>
      <div class="lb-score-big">
        <strong>${fmtDragonScore(d.score)}</strong><span>/ 10</span>
      </div>
      <div class="score-bar-track"><div class="score-bar-fill" style="width:${Math.min(100, d.score * 10)}%"></div></div>
      <p style="margin:0;font-size:0.88rem;line-height:1.58;color:var(--ink-secondary);">${esc(d.summary)}</p>
      <div class="lb-stats-grid">
        <div class="stat-box"><div class="k">Build Time</div><div class="v">${esc(d.time || "—")}</div></div>
        <div class="stat-box"><div class="k">Date</div><div class="v">${esc(d.date || "—")}</div></div>
        <div class="stat-box"><div class="k">Pace</div><div class="v" style="font-size:0.78rem;">${esc(buildNote)}</div></div>
        <div class="stat-box"><div class="k">Item</div><div class="v">${state.lightboxIdx + 1} / ${state.lightboxList.length}</div></div>
      </div>
      ${!isArchived ? `<button type="button" class="btn btn-ghost btn-sm" id="lb-open-dossier" style="margin-top:auto;">Open Full Model Dossier →</button>` : ""}
    `;

    const dosBtn = document.getElementById("lb-open-dossier");
    if (dosBtn) {
      dosBtn.addEventListener("click", () => {
        closeLightbox();
        openDossier(d.id);
      });
    }
  }

  function openLightbox(list, idx) {
    state.lightboxList = list;
    state.lightboxIdx = Math.max(0, Math.min(list.length - 1, idx));
    renderLightboxItem();
    lbModal.classList.add("open");
    document.body.style.overflow = "hidden";
  }

  function closeLightbox() {
    lbModal.classList.remove("open");
    if (!dossierEl.classList.contains("open")) document.body.style.overflow = "";
  }

  function stepLightbox(delta) {
    if (!state.lightboxList.length) return;
    state.lightboxIdx = (state.lightboxIdx + delta + state.lightboxList.length) % state.lightboxList.length;
    renderLightboxItem();
  }

  /* ------------------------------------------------------------------------
     Model Dossier Slide-Over Drawer
     ------------------------------------------------------------------------ */
  const dossierEl = document.getElementById("dossier-drawer");

  function openDossier(modelId) {
    const rec = recordById.get(modelId);
    if (!rec) return;
    const rankObj = overallRanked.find((r) => r.id === modelId);
    const songIdx = songEntries.findIndex((s) => s.id === modelId);

    document.getElementById("dossier-content").innerHTML = `
      <div style="padding-right:38px;">
        <div style="display:inline-flex;align-items:center;gap:8px;margin-bottom:8px;">
          <span class="badge badge-accent">Overall #${rankObj ? String(rankObj.overallRank).padStart(2, "0") : "—"}</span>
          <span class="badge badge-muted">${esc(LAB_LABELS[rec.lab] || rec.lab)}</span>
        </div>
        <h2 style="margin:0;font-size:1.75rem;font-weight:800;letter-spacing:-0.03em;display:flex;align-items:center;gap:10px;">
          ${labIcon(rec.lab, "lg")}<span>${esc(rec.name)}</span>
        </h2>
        <div style="margin-top:8px;font-family:var(--font-mono);font-size:0.86rem;color:var(--ink-secondary);">
          Composite Mean: <strong style="color:var(--accent);font-size:1.1rem;">${fmtScore(rec.mean, 2)}</strong> / 10 (${rec.scoredCount} scored benchmarks)
        </div>
      </div>

      <div class="dossier-section">
        <div class="dossier-sec-head">
          <span>3D Dragon</span>
          <span style="color:var(--accent)">${fmtDragonScore(rec.dragonScore)} / 10</span>
        </div>
        <img class="dossier-dragon-img" src="${esc(rec.dragon.img)}" alt="${esc(rec.dragon.dragon)}" />
        <div style="font-weight:700;font-size:1rem;">${esc(rec.dragon.dragon)}</div>
        <p style="margin:0;font-size:0.82rem;color:var(--ink-secondary);line-height:1.5;">${esc(rec.dragon.summary)}</p>
        <div class="mono" style="font-size:0.72rem;color:var(--ink-muted);">Build: ${esc(rec.dragon.time || "—")} · Date: ${esc(rec.dragon.date || "—")}</div>
      </div>

      <div class="dossier-section">
        <div class="dossier-sec-head">
          <span>30s Song</span>
          <span style="color:var(--c-song)">${rec.songScore != null ? `${fmtDragonScore(rec.songScore)} / 10` : "Queued"}</span>
        </div>
        ${rec.song ? `
          <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;">
            <div>
              <div style="font-weight:700;">${esc(rec.song.title)}</div>
              <div class="mono" style="font-size:0.72rem;color:var(--ink-muted);">${esc(rec.song.duration)} · ${esc(rec.song.time || "—")}</div>
            </div>
            ${rec.song.audio
              ? `<button type="button" class="btn btn-primary btn-sm" id="dossier-play-song">▶ Play Track</button>`
              : `<span class="badge badge-dnf">DNF</span>`}
          </div>
          <p style="margin:0;font-size:0.82rem;color:var(--ink-secondary);line-height:1.5;">${esc(rec.song.summary)}</p>
        ` : `<p style="margin:0;font-size:0.82rem;color:var(--ink-muted);">No SCAMP composition generated yet.</p>`}
      </div>

      <div class="dossier-section">
        <div class="dossier-sec-head">
          <span>Halite II Tournament</span>
          <span style="color:var(--c-halite)">${rec.halite ? `#${rec.halite.rank} · ${rec.halite.rank_score.toFixed(2)}` : "Not Entered"}</span>
        </div>
        ${rec.halite ? `
          <div class="lb-stats-grid">
            <div class="stat-box"><div class="k">Bot Name</div><div class="v">${esc(rec.halite.bot_name)}</div></div>
            <div class="stat-box"><div class="k">Win Rate</div><div class="v">${rec.halite.win_rate.toFixed(1)}% (${rec.halite.wins}/${rec.halite.games})</div></div>
            <div class="stat-box"><div class="k">2P / 4P Wins</div><div class="v">${rec.halite.wins_2p}/${rec.halite.games_2p} · ${rec.halite.wins_4p}/${rec.halite.games_4p}</div></div>
            <div class="stat-box"><div class="k">Avg Damage</div><div class="v">${Math.round(rec.halite.avg_damage).toLocaleString()}</div></div>
          </div>
          <button type="button" class="btn btn-ghost btn-sm" id="dossier-watch-halite">Watch ${esc(rec.name)} Replays →</button>
        ` : `<p style="margin:0;font-size:0.82rem;color:var(--ink-muted);">This model has not been entered in the Halite II tournament.</p>`}
      </div>

      <div class="dossier-section">
        <div class="dossier-sec-head">
          <span>Website Design</span>
          <span style="color:var(--c-website)">${rec.website ? (rec.website.status === "scored" ? `${fmtDragonScore(rec.website.score)} / 10` : "Ready to Score") : (rec.id === "gemini-helium" ? "This Page" : "Queued")}</span>
        </div>
        ${rec.website ? `
          <div style="font-weight:700;">${esc(rec.website.title)}</div>
          <p style="margin:0;font-size:0.82rem;color:var(--ink-secondary);line-height:1.5;">${esc(rec.website.summary || "")}</p>
          ${rec.id !== "gemini-helium" ? `<button type="button" class="btn btn-ghost btn-sm" id="dossier-switch-site">Open Live Site →</button>` : ""}
        ` : `<p style="margin:0;font-size:0.82rem;color:var(--ink-muted);">${rec.id === "gemini-helium" ? "You are currently viewing Gemini Helium's design (Ember Index)." : "Awaiting Website Design generation."}</p>`}
      </div>
    `;

    const playBtn = document.getElementById("dossier-play-song");
    if (playBtn && songIdx >= 0) {
      playBtn.addEventListener("click", () => playTrackAtIndex(songIdx, true));
    }
    const watchBtn = document.getElementById("dossier-watch-halite");
    if (watchBtn && rec.halite) {
      watchBtn.addEventListener("click", () => {
        closeDossier();
        document.getElementById("match-bot").value = rec.id;
        state.matchBot = rec.id;
        applyMatchFilters(true);
        document.getElementById("halite-arena").scrollIntoView({ behavior: "smooth" });
      });
    }
    const swBtn = document.getElementById("dossier-switch-site");
    if (swBtn && rec.website) {
      swBtn.addEventListener("click", () => switchToSite(rec.id, rec.website.url));
    }

    dossierEl.classList.add("open");
    document.body.style.overflow = "hidden";
  }

  function closeDossier() {
    dossierEl.classList.remove("open");
    if (!lbModal.classList.contains("open")) document.body.style.overflow = "";
  }

  /* ------------------------------------------------------------------------
     Global Events, Scroll-Spy & Reveal Observer
     ------------------------------------------------------------------------ */
  function initUIEvents() {
    // Overall controls
    document.querySelectorAll("[data-overall-view]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.overallView = btn.dataset.overallView;
        document.querySelectorAll("[data-overall-view]").forEach((b) => b.classList.toggle("active", b === btn));
        renderOverall();
      });
    });
    document.querySelectorAll("[data-overall-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.overallFilter = btn.dataset.overallFilter;
        document.querySelectorAll("[data-overall-filter]").forEach((b) => b.classList.toggle("active", b === btn));
        renderOverall();
      });
    });
    document.getElementById("overall-search").addEventListener("input", (e) => {
      state.overallSearch = e.target.value;
      renderOverall();
    });
    document.getElementById("overall-sort").addEventListener("change", (e) => {
      state.overallSort = e.target.value;
      state.overallSortDir = "desc";
      renderOverall();
    });

    // Dragon controls
    document.querySelectorAll("[data-dragon-view]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.dragonView = btn.dataset.dragonView;
        document.querySelectorAll("[data-dragon-view]").forEach((b) => b.classList.toggle("active", b === btn));
        renderDragons();
      });
    });
    document.getElementById("dragon-search").addEventListener("input", (e) => {
      state.dragonSearch = e.target.value;
      renderDragons();
    });
    document.getElementById("dragon-sort").addEventListener("change", (e) => {
      state.dragonSort = e.target.value;
      renderDragons();
    });

    // Modal controls
    document.getElementById("lb-close").addEventListener("click", closeLightbox);
    document.getElementById("lb-prev").addEventListener("click", () => stepLightbox(-1));
    document.getElementById("lb-next").addEventListener("click", () => stepLightbox(1));
    lbModal.addEventListener("click", (e) => { if (e.target === lbModal) closeLightbox(); });

    document.getElementById("dossier-close").addEventListener("click", closeDossier);
    dossierEl.addEventListener("click", (e) => { if (e.target === dossierEl) closeDossier(); });

    // Keyboard shortcuts
    document.addEventListener("keydown", (e) => {
      if (lbModal.classList.contains("open")) {
        if (e.key === "Escape") closeLightbox();
        else if (e.key === "ArrowLeft") stepLightbox(-1);
        else if (e.key === "ArrowRight") stepLightbox(1);
      } else if (dossierEl.classList.contains("open")) {
        if (e.key === "Escape") closeDossier();
      }
    });

    // Scroll elevation + active nav spy
    const navEl = document.getElementById("site-nav");
    const sections = ["overall", "dragons", "songs", "halite", "websites", "boycot-anthropic"]
      .map((id) => document.getElementById(id)).filter(Boolean);
    const navAnchors = document.querySelectorAll("#nav-links a, #mobile-subnav a");

    const onScroll = () => {
      navEl.classList.toggle("scrolled", window.scrollY > 24);
      const y = window.scrollY + 140;
      let activeId = sections[0]?.id || "overall";
      for (const sec of sections) {
        if (sec.offsetTop <= y) activeId = sec.id;
      }
      navAnchors.forEach((a) => a.classList.toggle("active", a.getAttribute("href") === `#${activeId}`));
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();

    // Subtle reveal animation
    const reveals = document.querySelectorAll(".reveal");
    if ("IntersectionObserver" in window) {
      const io = new IntersectionObserver((entries) => {
        entries.forEach((en) => {
          if (en.isIntersecting) {
            en.target.classList.add("in");
            io.unobserve(en.target);
          }
        });
      }, { threshold: 0.06, rootMargin: "0px 0px -30px 0px" });
      reveals.forEach((el) => io.observe(el));
    } else {
      reveals.forEach((el) => el.classList.add("in"));
    }

    // Resize redraw for song canvas
    window.addEventListener("resize", () => drawVisualizerFrame());
  }

  /* ------------------------------------------------------------------------
     Boot
     ------------------------------------------------------------------------ */
  initBranding();
  renderHeroMeta();
  renderSpotlight();

  const setOverallLab = (lab) => {
    state.overallLab = lab;
    renderLabStrip("overall-lab-strip", activeModels, state.overallLab, setOverallLab);
    renderOverall();
  };
  renderLabStrip("overall-lab-strip", activeModels, state.overallLab, setOverallLab);
  renderOverallPodium();
  renderOverall();

  renderDragonChart();
  const setDragonLab = (lab) => {
    state.dragonLab = lab;
    renderLabStrip("dragon-lab-strip", activeModels, state.dragonLab, setDragonLab);
    renderDragons();
  };
  renderLabStrip("dragon-lab-strip", activeModels, state.dragonLab, setDragonLab);
  renderDragons();

  initAudioEngine();
  renderSongs();

  renderHaliteWhiskerChart();
  renderHaliteTable();
  initHaliteControls();

  renderWebsites();
  renderArchive();
  initUIEvents();
})();
