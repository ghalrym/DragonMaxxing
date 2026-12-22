/* ==========================================================================
   DRAGONMAXING — "PYROMETRIC CRUCIBLE" INTERACTIVE ENGINE
   Crafted from scratch by Gemini 4 Carbon
   ========================================================================== */
(function () {
  "use strict";

  const DM = window.DRAGONMAXING_DATA || {};
  const HLT = window.HALITE2_DATA || { total_matches: 0, leaderboard: [], replays: [] };

  // Official Halite II player colors (matching assets/halite2/viewer.js)
  const HLT_COLORS = ["#bd00db", "#63ceca", "#ffbe00", "#c5ec98"];

  const LAB_NAMES = {
    openai: "OpenAI",
    anthropic: "Anthropic",
    google: "Google",
    amazon: "Amazon",
    qwen: "Qwen",
    xai: "xAI",
    moonshot: "Moonshot",
    zhipu: "Zhipu",
    mistral: "Mistral",
    strata: "Strata",
    meta: "Meta",
    human: "Human Baseline",
    halite: "Halite Baseline"
  };

  function esc(val) {
    return String(val == null ? "" : val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function labLogo(lab) {
    const svg = DM.logos && DM.logos[lab];
    return svg ? `<span class="lab-icon" title="${esc(LAB_NAMES[lab] || lab)}">${svg}</span>` : "";
  }

  function labName(lab) {
    return LAB_NAMES[lab] || (lab ? lab.charAt(0).toUpperCase() + lab.slice(1) : "Unknown");
  }

  function fmtScore(val, digits = 1) {
    if (typeof val !== "number" || Number.isNaN(val)) return "—";
    return Number.isInteger(val) && digits === 1 ? val.toFixed(1) : val.toFixed(digits);
  }

  function parseBuildTimeSec(str) {
    if (!str || typeof str !== "string" || !str.trim()) return Infinity;
    const s = str.trim().toLowerCase();
    let total = 0;
    let matched = false;
    const h = s.match(/(\d+(?:\.\d+)?)\s*h/);
    const m = s.match(/(\d+(?:\.\d+)?)\s*m/);
    const sec = s.match(/(\d+(?:\.\d+)?)\s*s/);
    if (h) {
      total += parseFloat(h[1]) * 3600;
      matched = true;
    }
    if (m) {
      total += parseFloat(m[1]) * 60;
      matched = true;
    }
    if (sec) {
      total += parseFloat(sec[1]);
      matched = true;
    }
    if (s.includes("+")) total += 1;
    return matched ? total : Infinity;
  }

  function parseMmSs(str) {
    if (!str || typeof str !== "string" || str === "DNF") return 0;
    const parts = str.split(":").map(Number);
    if (parts.length === 2 && !Number.isNaN(parts[0]) && !Number.isNaN(parts[1])) {
      return parts[0] * 60 + parts[1];
    }
    return 0;
  }

  function formatMmSs(sec) {
    if (!Number.isFinite(sec) || sec < 0) return "0:00";
    const s = Math.floor(sec);
    const m = Math.floor(s / 60);
    const r = s % 60;
    return `${m}:${r < 10 ? "0" : ""}${r}`;
  }

  function fitClasses(fitHint, overrideMode) {
    if (overrideMode === "cover") return { imgClass: "", bgClass: "" };
    if (overrideMode === "contain") return { imgClass: "fit-contain", bgClass: "bg-contain-dark" };
    if (!fitHint) return { imgClass: "", bgClass: "" };
    if (fitHint === "contain-sun") return { imgClass: "fit-contain-sun", bgClass: "bg-contain-sun" };
    if (fitHint === "contain-shard") return { imgClass: "fit-contain-shard", bgClass: "bg-contain-shard" };
    if (fitHint === "contain-dark") return { imgClass: "fit-contain-dark", bgClass: "bg-contain-dark" };
    if (fitHint.startsWith("contain")) return { imgClass: "fit-contain", bgClass: "bg-contain-dark" };
    return { imgClass: "", bgClass: "" };
  }

  // Sync branding assets from canonical DRAGONMAXING_DATA.branding
  function syncBranding() {
    if (!DM.branding) return;
    const fav = document.getElementById("site-favicon");
    if (fav && DM.branding.favicon) fav.href = DM.branding.favicon;
    const footerFav = document.getElementById("footer-favicon");
    if (footerFav && DM.branding.favicon) footerFav.src = DM.branding.favicon;
    const topLogo = document.getElementById("topbar-logo");
    if (topLogo && DM.branding.logo) topLogo.src = DM.branding.logo;
    const heroLogo = document.getElementById("hero-logo");
    if (heroLogo && DM.branding.logo) heroLogo.src = DM.branding.logo;
  }

  // Site switcher helper (works inside DragonMaxing's iframe host switcher AND standalone)
  function switchWebsiteDesign(siteId, fallbackUrl) {
    let isEmbedded = false;
    try {
      isEmbedded = window.self !== window.top;
    } catch (_) {
      isEmbedded = true;
    }
    if (isEmbedded && window.parent && window.parent !== window) {
      window.parent.postMessage({ type: "dragonmaxing:switch-site", siteId: siteId }, "*");
    } else if (fallbackUrl) {
      window.location.href = fallbackUrl;
    }
  }

  // ==========================================================================
  // DATASET NORMALIZATION & COMPOSITE AGGREGATION
  // ==========================================================================
  const boycottedSet = new Set(DM.boycottedIds || []);
  const allModels = Array.isArray(DM.models) ? DM.models : [];
  const songsMap = DM.songs || {};
  const websitesMap = DM.websites || {};
  const haliteExtraMap = new Map((DM.haliteExtraBots || []).map((b) => [b.id, b]));
  const modelById = new Map(allModels.map((m) => [m.id, m]));
  const haliteById = new Map((HLT.leaderboard || []).map((h, idx) => [h.id, { ...h, rank: idx + 1 }]));

  const activeModels = allModels.filter((m) => !boycottedSet.has(m.id));
  const archivedModels = allModels.filter((m) => boycottedSet.has(m.id));

  // Determine which 0-10 benchmarks currently have at least one scored active entry
  const hasScoredDragon = activeModels.some((m) => m.status === "scored" && typeof m.score === "number");
  const hasScoredSong = activeModels.some((m) => {
    const s = songsMap[m.id];
    return s && s.status === "scored" && typeof s.score === "number";
  });
  const hasScoredWebsite = activeModels.some((m) => {
    const w = websitesMap[m.id];
    return w && w.status === "scored" && typeof w.score === "number";
  });

  const activePillars = [];
  if (hasScoredDragon) activePillars.push("dragon");
  if (hasScoredSong) activePillars.push("song");
  if (hasScoredWebsite) activePillars.push("website");
  const pillarDenom = Math.max(1, activePillars.length);

  // Enrich active models with unified benchmark records
  const unifiedRecords = activeModels.map((m) => {
    const dragonScored = m.status === "scored" && typeof m.score === "number";
    const dragonScore = dragonScored ? m.score : null;

    const songEntry = songsMap[m.id] || null;
    const songScored = Boolean(songEntry && songEntry.status === "scored" && typeof songEntry.score === "number");
    const songScore = songScored ? songEntry.score : null;

    const webEntry = websitesMap[m.id] || null;
    const webScored = Boolean(webEntry && webEntry.status === "scored" && typeof webEntry.score === "number");
    const webScore = webScored ? webEntry.score : null;

    const haliteEntry = haliteById.get(m.id) || null;

    let pointsSum = 0;
    let completedCount = 0;
    if (hasScoredDragon && dragonScore !== null) {
      pointsSum += dragonScore;
      completedCount++;
    }
    if (hasScoredSong && songScore !== null) {
      pointsSum += songScore;
      completedCount++;
    }
    if (hasScoredWebsite && webScore !== null) {
      pointsSum += webScore;
      completedCount++;
    }

    const suiteComposite = pointsSum / pillarDenom;
    const completedMean = completedCount > 0 ? pointsSum / completedCount : 0;

    return {
      id: m.id,
      name: m.name,
      lab: m.lab,
      model: m,
      dragonScore,
      songEntry,
      songScore,
      webEntry,
      webScore,
      haliteEntry,
      pointsSum,
      completedCount,
      suiteComposite,
      completedMean
    };
  });

  // Pre-sorted active dragons & songs
  const rankedDragons = [...unifiedRecords].sort((a, b) => (b.dragonScore ?? -1) - (a.dragonScore ?? -1));
  const dragonRankById = new Map(rankedDragons.map((r, i) => [r.id, i + 1]));

  const scoredSongs = unifiedRecords
    .filter((r) => r.songEntry)
    .sort((a, b) => (b.songScore ?? -1) - (a.songScore ?? -1));
  const queuedSongModels = unifiedRecords.filter((r) => !r.songEntry);

  // ==========================================================================
  // STATE
  // ==========================================================================
  const state = {
    overallAggMode: "suite", // "suite" | "completed"
    overallSortKey: "composite",
    overallSortDir: "desc",
    overallLab: "all",
    overallSearch: "",

    dragonMode: "single", // "single" | "compare"
    spotlightDragonId: rankedDragons[0] ? rankedDragons[0].id : "",
    dragonFrameMode: "auto", // "auto" | "contain" | "cover"
    compareIdA: rankedDragons[0] ? rankedDragons[0].id : "",
    compareIdB: rankedDragons[1] ? rankedDragons[1].id : (rankedDragons[0] ? rankedDragons[0].id : ""),
    dragonTier: "all",
    dragonSort: "score-desc",

    songSort: "score-desc",
    activeSongId: scoredSongs.find((r) => r.songEntry && r.songEntry.audio)?.id || "",
    isPlaying: false,

    haliteMatchId: "m021",
    haliteBotFilter: "all",
    haliteModeFilter: "all",
    haliteSort: "id-asc",
    haliteSearch: "",
    halitePage: 1,
    halitePageSize: 18,

    lightboxId: null
  };

  // Update nav badges
  function updateNavCounts() {
    const setTxt = (id, v) => {
      const el = document.getElementById(id);
      if (el) el.textContent = String(v);
    };
    setTxt("nav-count-models", unifiedRecords.length);
    setTxt("nav-count-dragons", rankedDragons.length);
    setTxt("nav-count-songs", scoredSongs.length);
    setTxt("nav-count-halite", HLT.total_matches || (HLT.replays || []).length);
    const builtWebCount = Object.keys(websitesMap).filter((id) => !boycottedSet.has(id)).length;
    setTxt("nav-count-websites", builtWebCount);
  }

  // ==========================================================================
  // HERO PODIUM & TELEMETRY RIBBON
  // ==========================================================================
  function renderHero() {
    const topOverall = [...unifiedRecords].sort((a, b) => b.suiteComposite - a.suiteComposite)[0];
    const topDragon = rankedDragons[0];
    const topSong = scoredSongs[0];
    const hltLb = HLT.leaderboard || [];
    const topHaliteOverall = hltLb[0];
    const topHaliteAI = hltLb.find((b) => !haliteExtraMap.has(b.id) && !boycottedSet.has(b.id)) || topHaliteOverall;

    const noteEl = document.getElementById("hero-active-pillars-note");
    if (noteEl) {
      noteEl.textContent = `${activePillars.length} SCORED 0–10 PILLARS + HALITE II`;
    }

    const heroPlayLabel = document.getElementById("hero-play-label");
    if (heroPlayLabel && topSong) {
      heroPlayLabel.textContent = `Play #1 Song (${fmtScore(topSong.songScore)}/10)`;
    }

    const bento = document.getElementById("hero-podium-bento");
    if (bento) {
      const aiModel = topHaliteAI ? modelById.get(topHaliteAI.id) : null;
      bento.innerHTML = `
        <div class="podium-tile" data-open-dossier="${esc(topOverall?.id || "")}">
          <div class="podium-discipline disc-overall">
            <span>01 // COMPOSITE #1</span>
            <span>${activePillars.length}/${activePillars.length} PILLARS</span>
          </div>
          <div>
            <div class="podium-leader-row">
              ${topOverall ? labLogo(topOverall.lab) : ""}
              <span class="podium-model-name">${esc(topOverall?.name || "—")}</span>
            </div>
            <div class="podium-artifact">Dragon ${fmtScore(topOverall?.dragonScore)} &middot; Song ${fmtScore(topOverall?.songScore)}</div>
          </div>
          <div class="podium-metric-row">
            <span class="podium-score">${fmtScore(topOverall?.suiteComposite, 2)} <small>/ 10</small></span>
            <span class="podium-action-tag">Dossier &rarr;</span>
          </div>
        </div>

        <div class="podium-tile podium-tile-dragon" data-jump-dragon="${esc(topDragon?.id || "")}">
          ${topDragon?.model?.img ? `<img class="podium-dragon-thumb" src="${esc(topDragon.model.img)}" alt="${esc(topDragon.model.dragon)}">` : ""}
          <div class="podium-discipline disc-dragon">
            <span>02 // 3D DRAGON #1</span>
          </div>
          <div>
            <div class="podium-leader-row">
              ${topDragon ? labLogo(topDragon.lab) : ""}
              <span class="podium-model-name">${esc(topDragon?.name || "—")}</span>
            </div>
            <div class="podium-artifact">${esc(topDragon?.model?.dragon || "")}</div>
          </div>
          <div class="podium-metric-row">
            <span class="podium-score">${fmtScore(topDragon?.dragonScore)} <small>/ 10</small></span>
            <span class="podium-action-tag">Inspect &rarr;</span>
          </div>
        </div>

        <div class="podium-tile" data-play-song="${esc(topSong?.id || "")}">
          <div class="podium-discipline disc-song">
            <span>03 // 30S SONG #1</span>
            <span>${esc(topSong?.songEntry?.duration || "")}</span>
          </div>
          <div>
            <div class="podium-leader-row">
              ${topSong ? labLogo(topSong.lab) : ""}
              <span class="podium-model-name">${esc(topSong?.name || "—")}</span>
            </div>
            <div class="podium-artifact">&ldquo;${esc(topSong?.songEntry?.title || "")}&rdquo;</div>
          </div>
          <div class="podium-metric-row">
            <span class="podium-score">${fmtScore(topSong?.songScore)} <small>/ 10</small></span>
            <span class="podium-action-tag" data-podium-song-state="${esc(topSong?.id || "")}">&#9654; Audition</span>
          </div>
        </div>

        <div class="podium-tile" data-jump-halite="m021">
          <div class="podium-discipline disc-halite">
            <span>04 // HALITE II #1 AI</span>
            <span>${esc(topHaliteAI?.win_rate || 0)}% WIN</span>
          </div>
          <div>
            <div class="podium-leader-row">
              ${aiModel ? labLogo(aiModel.lab) : labLogo("halite")}
              <span class="podium-model-name">${esc(aiModel ? aiModel.name : topHaliteAI?.bot_name || "—")}</span>
            </div>
            <div class="podium-artifact">Bot &ldquo;${esc(topHaliteAI?.bot_name || "")}&rdquo; (vs #1 Human ${fmtScore(topHaliteOverall?.rank_score, 2)})</div>
          </div>
          <div class="podium-metric-row">
            <span class="podium-score">${fmtScore(topHaliteAI?.rank_score, 2)} <small>&mu;&minus;3&sigma;</small></span>
            <span class="podium-action-tag">Replay &rarr;</span>
          </div>
        </div>
      `;
    }

    const ribbon = document.getElementById("telemetry-ribbon");
    if (ribbon) {
      const playableCount = scoredSongs.filter((s) => s.songEntry && s.songEntry.audio).length;
      const dnfCount = scoredSongs.length - playableCount;
      const builtSites = Object.keys(websitesMap).filter((id) => !boycottedSet.has(id)).length;
      const queuedSites = Math.max(0, unifiedRecords.length - builtSites);

      ribbon.innerHTML = `
        <div class="telemetry-cell">
          <div class="telemetry-val">${unifiedRecords.length}</div>
          <div class="telemetry-label">Active Frontier Models</div>
          <div class="telemetry-sub">Across ${new Set(unifiedRecords.map((r) => r.lab)).size} research labs</div>
        </div>
        <div class="telemetry-cell">
          <div class="telemetry-val">${rankedDragons.length}</div>
          <div class="telemetry-label">3D Blender Dragons</div>
          <div class="telemetry-sub">Peak ${fmtScore(topDragon?.dragonScore)}/10 &middot; Fastest 26s</div>
        </div>
        <div class="telemetry-cell">
          <div class="telemetry-val">${playableCount}<small style="font-size:0.8rem;color:var(--ink-muted)"> + ${dnfCount} DNF</small></div>
          <div class="telemetry-label">30s SCAMP Compositions</div>
          <div class="telemetry-sub">Peak ${fmtScore(topSong?.songScore)}/10 &middot; ${queuedSongModels.length} in queue</div>
        </div>
        <div class="telemetry-cell">
          <div class="telemetry-val">${HLT.total_matches || (HLT.replays || []).length}</div>
          <div class="telemetry-label">Halite II Combat Replays</div>
          <div class="telemetry-sub">${(HLT.leaderboard || []).length} bots &middot; 60 FPS canvas player</div>
        </div>
        <div class="telemetry-cell">
          <div class="telemetry-val">${builtSites}<small style="font-size:0.8rem;color:var(--ink-muted)"> / ${unifiedRecords.length}</small></div>
          <div class="telemetry-label">Live Model Websites</div>
          <div class="telemetry-sub">${hasScoredWebsite ? "Included in composite" : `${queuedSites} queued · scoring pending`}</div>
        </div>
      `;
    }
  }

  // ==========================================================================
  // 01 // OVERALL LEADERBOARD & SVG ORTHOGONALITY SCATTER PLOT
  // ==========================================================================
  function renderOverallPillsAndLabs() {
    const pillsEl = document.getElementById("overall-pillar-pills");
    if (pillsEl) {
      pillsEl.innerHTML = `
        <span class="meta-pill ${hasScoredDragon ? "pill-active" : "pill-pending"}">
          3D Dragon: ${hasScoredDragon ? "Active (0–10)" : "Pending"}
        </span>
        <span class="meta-pill ${hasScoredSong ? "pill-gold" : "pill-pending"}">
          30s Song: ${hasScoredSong ? "Active (0–10)" : "Pending"}
        </span>
        <span class="meta-pill ${hasScoredWebsite ? "pill-active" : "pill-pending"}">
          Website Design: ${hasScoredWebsite ? "Active (0–10)" : "Unscored / Queue"}
        </span>
      `;
    }

    const labCounts = new Map();
    for (const r of unifiedRecords) {
      labCounts.set(r.lab, (labCounts.get(r.lab) || 0) + 1);
    }
    const sortedLabs = [...labCounts.entries()].sort((a, b) => b[1] - a[1]);
    const chipsEl = document.getElementById("overall-lab-chips");
    if (chipsEl) {
      chipsEl.innerHTML = [
        `<button type="button" class="filter-chip ${state.overallLab === "all" ? "active" : ""}" data-lab="all">All Labs (${unifiedRecords.length})</button>`,
        ...sortedLabs.map(
          ([lab, count]) => `
            <button type="button" class="filter-chip ${state.overallLab === lab ? "active" : ""}" data-lab="${esc(lab)}">
              ${labLogo(lab)}
              <span>${esc(labName(lab))} (${count})</span>
            </button>`
        )
      ].join("");
    }
  }

  function getCompositeValue(rec) {
    return state.overallAggMode === "completed" ? rec.completedMean : rec.suiteComposite;
  }

  function renderOverallTable() {
    const q = state.overallSearch.trim().toLowerCase();
    const filtered = unifiedRecords.filter((r) => {
      if (state.overallLab !== "all" && r.lab !== state.overallLab) return false;
      if (!q) return true;
      const hay = [
        r.name,
        r.id,
        labName(r.lab),
        r.model.dragon,
        r.songEntry?.title || "",
        r.webEntry?.title || "",
        r.haliteEntry?.bot_name || ""
      ]
        .join(" ")
        .toLowerCase();
      return hay.includes(q);
    });

    const dir = state.overallSortDir === "asc" ? 1 : -1;
    filtered.sort((a, b) => {
      const k = state.overallSortKey;
      if (k === "name") return dir * a.name.localeCompare(b.name);
      const getVal = (rec) => {
        if (k === "composite") return getCompositeValue(rec);
        if (k === "dragon") return rec.dragonScore ?? -999;
        if (k === "song") return rec.songScore ?? -999;
        if (k === "website") return rec.webScore ?? (rec.webEntry ? -1 : -999);
        if (k === "halite") return rec.haliteEntry ? rec.haliteEntry.rank_score : -999;
        return getCompositeValue(rec);
      };
      const va = getVal(a);
      const vb = getVal(b);
      if (va === vb) return b.suiteComposite - a.suiteComposite;
      return dir * (va - vb);
    });

    // Update sort header indicators
    document.querySelectorAll("#overall-table .th-sort").forEach((btn) => {
      const isAct = btn.dataset.sort === state.overallSortKey;
      btn.classList.toggle("active", isAct);
      const arrow = btn.querySelector(".sort-arrow");
      if (arrow) arrow.remove();
      if (isAct) {
        const sp = document.createElement("span");
        sp.className = "sort-arrow";
        sp.innerHTML = state.overallSortDir === "asc" ? "&uarr;" : "&darr;";
        btn.appendChild(sp);
      }
    });

    const tbody = document.getElementById("overall-tbody");
    if (!tbody) return;

    if (filtered.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;padding:28px;color:var(--ink-muted)">No models match your current filter.</td></tr>`;
      return;
    }

    const maxTotal = pillarDenom * 10;

    tbody.innerHTML = filtered
      .map((r, idx) => {
        const rank = idx + 1;
        const comp = getCompositeValue(r);
        const dPct = hasScoredDragon && r.dragonScore ? ((r.dragonScore / maxTotal) * 100).toFixed(1) : 0;
        const sPct = hasScoredSong && r.songScore ? ((r.songScore / maxTotal) * 100).toFixed(1) : 0;
        const wPct = hasScoredWebsite && r.webScore ? ((r.webScore / maxTotal) * 100).toFixed(1) : 0;

        // Song cell
        let songCellHtml = `<span class="status-tag tag-queued">Queued</span>`;
        if (r.songEntry) {
          if (r.songEntry.audio) {
            const isPlayingThis = state.isPlaying && state.activeSongId === r.id;
            songCellHtml = `
              <div class="pillar-score-pill">
                <button
                  type="button"
                  class="inline-play-btn ${isPlayingThis ? "playing" : ""}"
                  data-inline-play="${esc(r.id)}"
                  title="Play &ldquo;${esc(r.songEntry.title)}&rdquo;"
                  aria-label="Play ${esc(r.songEntry.title)}"
                >${isPlayingThis ? "&#10074;&#10074;" : "&#9654;"}</button>
                <span>${fmtScore(r.songScore)}</span>
              </div>`;
          } else {
            songCellHtml = `<span class="status-tag tag-dnf" title="${esc(r.songEntry.summary)}">0.0 · DNF</span>`;
          }
        }

        // Website cell
        let webCellHtml = `<span class="status-tag tag-queued">Queued</span>`;
        if (r.webEntry) {
          if (r.webScore !== null) {
            webCellHtml = `<span class="pillar-score-pill">${fmtScore(r.webScore)}</span>`;
          } else {
            webCellHtml = `<span class="status-tag tag-ready" title="${esc(r.webEntry.title)}">Unscored</span>`;
          }
        } else if (r.id === "gemini-4-carbon") {
          webCellHtml = `<span class="status-tag tag-ready" title="Viewing this live design">Viewing</span>`;
        }

        // Halite cell
        let haliteCellHtml = `<span class="mono-subtle">—</span>`;
        if (r.haliteEntry) {
          haliteCellHtml = `<span class="status-tag tag-halite" title="Rank #${r.haliteEntry.rank} · ${esc(r.haliteEntry.bot_name)} (${r.haliteEntry.win_rate}% win)">${r.haliteEntry.rank_score.toFixed(2)}</span>`;
        }

        const rankCls = rank === 1 ? "rank-1" : rank === 2 ? "rank-2" : rank === 3 ? "rank-3" : "";

        return `
          <tr class="clickable-row" data-row-dossier="${esc(r.id)}">
            <td class="rank-cell ${rankCls}">${String(rank).padStart(2, "0")}</td>
            <td>
              <div class="model-cell-wrap">
                ${labLogo(r.lab)}
                <div>
                  <div class="model-name-text">${esc(r.name)}</div>
                  <div class="model-lab-sub">${esc(labName(r.lab))}</div>
                </div>
              </div>
            </td>
            <td class="composite-cell">
              <div class="composite-top">
                <span class="composite-score-num">${comp.toFixed(2)}</span>
                <span class="composite-coverage">${r.completedCount}/${pillarDenom} scored</span>
              </div>
              <div class="segmented-bar" title="Dragon: ${fmtScore(r.dragonScore)} · Song: ${fmtScore(r.songScore)}">
                <div class="seg-fill-dragon" style="width:${dPct}%"></div>
                <div class="seg-fill-song" style="width:${sPct}%"></div>
                <div class="seg-fill-website" style="width:${wPct}%"></div>
              </div>
            </td>
            <td>
              <div class="pillar-score-pill" title="${esc(r.model.dragon)}">
                ${r.model.img ? `<img class="mini-thumb" src="${esc(r.model.img)}" alt="" loading="lazy">` : ""}
                <span>${fmtScore(r.dragonScore)}</span>
              </div>
            </td>
            <td>${songCellHtml}</td>
            <td>${webCellHtml}</td>
            <td>${haliteCellHtml}</td>
          </tr>
        `;
      })
      .join("");
  }

  function renderScatterPlot() {
    const stage = document.getElementById("scatter-stage");
    const insightsEl = document.getElementById("scatter-insights");
    if (!stage) return;

    const pts = unifiedRecords.filter((r) => typeof r.dragonScore === "number" && typeof r.songScore === "number");
    const W = 420;
    const H = 352;
    const padL = 38;
    const padR = 18;
    const padT = 18;
    const padB = 44;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;

    const xOf = (s) => padL + (Math.max(0, Math.min(10, s)) / 10) * plotW;
    const yOf = (s) => padT + plotH - (Math.max(0, Math.min(10, s)) / 10) * plotH;

    let gridLines = "";
    for (let v = 0; v <= 10; v += 2) {
      const gx = xOf(v);
      const gy = yOf(v);
      gridLines += `
        <line x1="${gx}" y1="${padT}" x2="${gx}" y2="${padT + plotH}" stroke="rgba(243,241,236,0.06)" stroke-width="1"/>
        <line x1="${padL}" y1="${gy}" x2="${padL + plotW}" y2="${gy}" stroke="rgba(243,241,236,0.06)" stroke-width="1"/>
        <text x="${gx}" y="${padT + plotH + 15}" fill="#76726a" font-size="9.5" font-family="monospace" text-anchor="middle">${v}</text>
        <text x="${padL - 8}" y="${gy + 3}" fill="#76726a" font-size="9.5" font-family="monospace" text-anchor="end">${v}</text>
      `;
    }

    // Midpoint quadrant crosshairs at 5.0 / 5.0
    const midX = xOf(5);
    const midY = yOf(5);

    // Non-overlapping hand-tuned label offsets for notable frontier models
    const labelOffsets = {
      "claude-opus-5-5": { dx: -9, dy: -6, anchor: "end", text: "Opus 5.5" },
      "gemini-helium": { dx: -10, dy: 9, anchor: "end", text: "Gem Helium" },
      "gemini-4-neon": { dx: -10, dy: 4, anchor: "end", text: "G4 Neon" },
      "gemini-4-carbon": { dx: -10, dy: 3, anchor: "end", text: "G4 Carbon" },
      "gpt-6.3-astra": { dx: -9, dy: 3, anchor: "end", text: "6.3 Astra" },
      "grok-4.7": { dx: 9, dy: 3, anchor: "start", text: "Grok 4.7" },
      "gemini-4-hydrogen": { dx: -9, dy: 3, anchor: "end", text: "G4 Hydrogen" },
      "kimi-k3": { dx: 9, dy: 3, anchor: "start", text: "Kimi K3" }
    };

    const nodesHtml = pts
      .map((r) => {
        const cx = xOf(r.dragonScore).toFixed(1);
        const cy = yOf(r.songScore).toFixed(1);
        const hasHlt = Boolean(r.haliteEntry);
        const lbl = labelOffsets[r.id];

        return `
          <g class="scatter-node" data-node-id="${esc(r.id)}">
            ${hasHlt ? `<circle cx="${cx}" cy="${cy}" r="8.5" fill="none" stroke="rgba(66,217,212,0.55)" stroke-width="1.4"/>` : ""}
            <circle class="node-core" cx="${cx}" cy="${cy}" r="5.2" fill="#ff4a1c" stroke="#f3f1ec" stroke-width="1.3"/>
            ${
              lbl
                ? `<text x="${Number(cx) + lbl.dx}" y="${Number(cy) + lbl.dy}" fill="#c4c0b7" font-size="8.7" font-family="sans-serif" text-anchor="${lbl.anchor}">${esc(lbl.text)}</text>`
                : ""
            }
          </g>
        `;
      })
      .join("");

    stage.innerHTML = `
      <svg class="scatter-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="3D Dragon vs 30s Song scatter plot">
        ${gridLines}
        <line x1="${midX}" y1="${padT}" x2="${midX}" y2="${padT + plotH}" stroke="rgba(255,74,28,0.22)" stroke-dasharray="3 3"/>
        <line x1="${padL}" y1="${midY}" x2="${padL + plotW}" y2="${midY}" stroke="rgba(244,193,69,0.22)" stroke-dasharray="3 3"/>
        <text x="${padL + plotW - 6}" y="${midY - 7}" fill="rgba(243,241,236,0.3)" font-size="8.2" font-family="monospace" text-anchor="end">POLYMATH VANGUARD &nearr;</text>
        <text x="${padL + 6}" y="${padT + 13}" fill="rgba(244,193,69,0.38)" font-size="8.2" font-family="monospace">ACOUSTIC SPECIALISTS</text>
        <text x="${padL + plotW - 6}" y="${padT + plotH - 7}" fill="rgba(255,74,28,0.42)" font-size="8.2" font-family="monospace" text-anchor="end">VISUAL SCULPTORS</text>
        <text x="${padL + plotW / 2}" y="${H - 6}" fill="#b4b0a7" font-size="9" font-family="monospace" text-anchor="middle">3D DRAGON SCORE (0–10) &rarr;</text>
        <text x="11" y="${padT + plotH / 2}" fill="#b4b0a7" font-size="9" font-family="monospace" text-anchor="middle" transform="rotate(-90 11 ${padT + plotH / 2})">30S SONG SCORE &rarr;</text>
        ${nodesHtml}
      </svg>
      <div class="scatter-tooltip" id="scatter-tooltip" hidden></div>
    `;

    const tooltip = document.getElementById("scatter-tooltip");
    stage.querySelectorAll(".scatter-node").forEach((node) => {
      const rec = unifiedRecords.find((r) => r.id === node.dataset.nodeId);
      if (!rec) return;
      node.addEventListener("mouseenter", () => {
        if (!tooltip) return;
        tooltip.hidden = false;
        tooltip.innerHTML = `
          <div style="font-weight:700;color:var(--ink-primary);margin-bottom:3px">${esc(rec.name)}</div>
          <div class="mono-num" style="color:#ff7e5c">3D Dragon: <strong>${fmtScore(rec.dragonScore)}</strong> (${esc(rec.model.dragon)})</div>
          <div class="mono-num" style="color:var(--gold-song)">30s Song: <strong>${fmtScore(rec.songScore)}</strong></div>
          ${rec.haliteEntry ? `<div class="mono-num" style="color:var(--cyan-halite)">Halite II: <strong>${rec.haliteEntry.rank_score.toFixed(2)}</strong> (#${rec.haliteEntry.rank})</div>` : ""}
        `;
      });
      node.addEventListener("mousemove", (ev) => {
        if (!tooltip) return;
        const rect = stage.getBoundingClientRect();
        const left = Math.min(rect.width - 185, Math.max(8, ev.clientX - rect.left + 12));
        const top = Math.max(8, ev.clientY - rect.top - 58);
        tooltip.style.left = `${left}px`;
        tooltip.style.top = `${top}px`;
      });
      node.addEventListener("mouseleave", () => {
        if (tooltip) tooltip.hidden = true;
      });
      node.addEventListener("click", () => openDossier(rec.id));
    });

    // Auto-compute 3 orthogonal insights
    if (insightsEl && pts.length > 1) {
      const topBalanced = [...pts].sort((a, b) => Math.min(b.dragonScore, b.songScore) - Math.min(a.dragonScore, a.songScore))[0];
      const visualTilt = [...pts].sort((a, b) => (b.dragonScore - b.songScore) - (a.dragonScore - a.songScore))[0];
      const audioTilt = [...pts].sort((a, b) => (b.songScore - b.dragonScore) - (a.songScore - a.dragonScore))[0];

      insightsEl.innerHTML = `
        <div class="insight-item">
          <strong>Highest Floor Polymath:</strong> ${esc(topBalanced.name)} scores &ge;<strong>${fmtScore(Math.min(topBalanced.dragonScore, topBalanced.songScore))}</strong> across both 3D geometry and orchestral composition.
        </div>
        <div class="insight-item">
          <strong>Sharpest Domain Asymmetry:</strong> ${esc(visualTilt.name)} (+${(visualTilt.dragonScore - visualTilt.songScore).toFixed(1)} toward 3D Dragon) vs. ${esc(audioTilt.name)} (+${(audioTilt.songScore - audioTilt.dragonScore).toFixed(1)} toward 30s Song).
        </div>
      `;
    }
  }

  // ==========================================================================
  // 02 // 3D DRAGON BENCHMARK (SPOTLIGHT, A/B WIPE COMPARE & GALLERY)
  // ==========================================================================
  function renderDragonSpotlight() {
    const rec = rankedDragons.find((r) => r.id === state.spotlightDragonId) || rankedDragons[0];
    if (!rec) return;
    const rank = dragonRankById.get(rec.id) || 1;

    const vp = document.getElementById("dragon-spotlight-viewport");
    const img = document.getElementById("dragon-spotlight-img");
    const rankEl = document.getElementById("dragon-spotlight-rank");
    const fitTag = document.getElementById("dragon-spotlight-fit-tag");
    const fitBtn = document.getElementById("dragon-fit-toggle");
    const metaPane = document.getElementById("dragon-spotlight-meta");

    const { imgClass, bgClass } = fitClasses(rec.model.fit, state.dragonFrameMode);
    if (vp) {
      vp.className = `dragon-viewport ${bgClass}`.trim();
    }
    if (img) {
      img.src = rec.model.img || "";
      img.alt = `${rec.model.dragon} — procedural 3D dragon by ${rec.name}`;
      img.className = imgClass;
    }
    if (rankEl) rankEl.textContent = `#${String(rank).padStart(2, "0")} OF ${rankedDragons.length}`;
    if (fitTag) {
      const hasSpecialFit = Boolean(rec.model.fit);
      fitTag.hidden = !hasSpecialFit && state.dragonFrameMode === "auto";
      fitTag.textContent = state.dragonFrameMode === "auto" ? "Aspect Preserved" : `Frame: ${state.dragonFrameMode}`;
    }
    if (fitBtn) {
      const labels = { auto: "Frame: Auto", contain: "Frame: Fit Whole", cover: "Frame: Fill Crop" };
      fitBtn.textContent = labels[state.dragonFrameMode] || "Frame: Auto";
    }

    if (metaPane) {
      metaPane.innerHTML = `
        <div>
          <span class="mono-label">PROCEDURAL BLENDER CLI ARTIFACT</span>
          <h3 class="dossier-dragon-title">${esc(rec.model.dragon)}</h3>
          <div class="dossier-model-line">
            ${labLogo(rec.lab)}
            <span>${esc(rec.name)}</span>
            <span class="mono-subtle">&middot; ${esc(labName(rec.lab))}</span>
          </div>

          <div class="dossier-score-box">
            <div>
              <div class="kv-label">BENCHMARK SCORE</div>
              <div class="big-score">${fmtScore(rec.dragonScore)} <span>/ 10</span></div>
            </div>
            <div style="text-align:right">
              <div class="kv-label">COMPOSITE RANK</div>
              <div class="kv-val">#${String(rank).padStart(2, "0")} Dragon</div>
            </div>
          </div>

          <div class="dossier-kv-grid">
            <div class="kv-box">
              <div class="kv-label">BLENDER BUILD TIME</div>
              <div class="kv-val">${esc(rec.model.time || "Unrecorded")}</div>
            </div>
            <div class="kv-box">
              <div class="kv-label">EVALUATION DATE</div>
              <div class="kv-val">${esc(rec.model.date || "—")}</div>
            </div>
          </div>

          <p class="dossier-summary-text">${esc(rec.model.summary)}</p>
        </div>

        <div style="display:flex;flex-wrap:wrap;gap:8px">
          <button type="button" class="btn btn-secondary btn-sm" data-open-dossier="${esc(rec.id)}">
            Full Model Dossier
          </button>
          <button type="button" class="btn btn-ghost btn-sm" data-launch-compare="${esc(rec.id)}">
            Compare in A/B Split &harr;
          </button>
        </div>
      `;
    }

    // Highlight selected card in gallery
    document.querySelectorAll(".dragon-card").forEach((card) => {
      card.classList.toggle("selected", card.dataset.dragonCard === rec.id);
    });
  }

  function populateCompareSelects() {
    const selA = document.getElementById("compare-select-a");
    const selB = document.getElementById("compare-select-b");
    if (!selA || !selB) return;

    const opts = rankedDragons
      .map(
        (r, idx) =>
          `<option value="${esc(r.id)}">#${idx + 1} ${esc(r.name)} — ${esc(r.model.dragon)} (${fmtScore(r.dragonScore)})</option>`
      )
      .join("");
    selA.innerHTML = opts;
    selB.innerHTML = opts;
    selA.value = state.compareIdA;
    selB.value = state.compareIdB;
  }

  function renderDragonCompare() {
    const recA = rankedDragons.find((r) => r.id === state.compareIdA) || rankedDragons[0];
    const recB = rankedDragons.find((r) => r.id === state.compareIdB) || rankedDragons[1] || rankedDragons[0];
    if (!recA || !recB) return;

    const imgA = document.getElementById("compare-img-a");
    const imgB = document.getElementById("compare-img-b");
    const lblA = document.getElementById("compare-label-a");
    const lblB = document.getElementById("compare-label-b");
    const statsBar = document.getElementById("compare-stats-bar");

    if (imgA) {
      imgA.src = recA.model.img;
      imgA.alt = recA.model.dragon;
    }
    if (imgB) {
      imgB.src = recB.model.img;
      imgB.alt = recB.model.dragon;
    }
    if (lblA) lblA.textContent = `A: ${recA.name} (${fmtScore(recA.dragonScore)}/10)`;
    if (lblB) lblB.textContent = `B: ${recB.name} (${fmtScore(recB.dragonScore)}/10)`;

    if (statsBar) {
      statsBar.innerHTML = `
        <div class="compare-stat-card">
          <div>
            <div style="font-weight:700">${esc(recA.model.dragon)}</div>
            <div class="mono-subtle">${esc(recA.name)} &middot; Build: ${esc(recA.model.time || "—")}</div>
          </div>
          <div class="big-score" style="font-size:1.45rem;color:#ff8c6b">${fmtScore(recA.dragonScore)}</div>
        </div>
        <div class="compare-stat-card">
          <div>
            <div style="font-weight:700">${esc(recB.model.dragon)}</div>
            <div class="mono-subtle">${esc(recB.name)} &middot; Build: ${esc(recB.model.time || "—")}</div>
          </div>
          <div class="big-score" style="font-size:1.45rem;color:var(--cyan-halite)">${fmtScore(recB.dragonScore)}</div>
        </div>
      `;
    }
  }

  function renderDragonGrid() {
    const grid = document.getElementById("dragon-grid");
    if (!grid) return;

    const list = rankedDragons.filter((r) => {
      const s = r.dragonScore ?? 0;
      if (state.dragonTier === "elite") return s >= 8.0;
      if (state.dragonTier === "mid") return s >= 4.0 && s < 8.0;
      if (state.dragonTier === "low") return s < 4.0;
      return true;
    });

    list.sort((a, b) => {
      if (state.dragonSort === "time-asc") return parseBuildTimeSec(a.model.time) - parseBuildTimeSec(b.model.time);
      if (state.dragonSort === "time-desc") {
        const ta = parseBuildTimeSec(a.model.time);
        const tb = parseBuildTimeSec(b.model.time);
        if (ta === Infinity) return 1;
        if (tb === Infinity) return -1;
        return tb - ta;
      }
      if (state.dragonSort === "date-desc") return String(b.model.date || "").localeCompare(String(a.model.date || ""));
      if (state.dragonSort === "name-asc") return a.name.localeCompare(b.name);
      return (b.dragonScore ?? -1) - (a.dragonScore ?? -1);
    });

    grid.innerHTML = list
      .map((r) => {
        const rank = dragonRankById.get(r.id) || 1;
        const { imgClass, bgClass } = fitClasses(r.model.fit, "auto");
        const isSel = r.id === state.spotlightDragonId;

        return `
          <article class="dragon-card ${isSel ? "selected" : ""}" data-dragon-card="${esc(r.id)}">
            <div class="dragon-card-media ${bgClass}" data-select-dragon="${esc(r.id)}">
              <img class="${imgClass}" src="${esc(r.model.img)}" alt="${esc(r.model.dragon)}" loading="lazy">
              <span class="card-badge-rank">#${String(rank).padStart(2, "0")}</span>
              <span class="card-badge-score">${fmtScore(r.dragonScore)}</span>
              ${r.model.time ? `<span class="card-badge-time">${esc(r.model.time)}</span>` : ""}
            </div>
            <div class="dragon-card-body">
              <h3 class="dragon-card-title">${esc(r.model.dragon)}</h3>
              <div class="dragon-card-model">
                ${labLogo(r.lab)}
                <span>${esc(r.name)}</span>
              </div>
              <p class="dragon-card-summary">${esc(r.model.summary)}</p>
              <div class="dragon-card-actions">
                <button type="button" class="btn btn-xs btn-ghost" data-select-dragon="${esc(r.id)}">Spotlight</button>
                <button type="button" class="btn btn-xs btn-ghost" data-compare-vs="${esc(r.id)}">Compare</button>
                <button type="button" class="btn btn-xs btn-ghost" data-zoom-dragon="${esc(r.id)}">&#10530; Zoom</button>
              </div>
            </div>
          </article>
        `;
      })
      .join("");
  }

  // ==========================================================================
  // 03 // 30s SONG BENCHMARK & OFFLINE-SAFE AUDIO ENGINE
  // ==========================================================================
  // Plain HTMLAudioElement without crossorigin guarantees zero file:// CORS taint
  const audio = new Audio();
  audio.preload = "metadata";
  audio.volume = 0.9;

  const WAVE_BAR_COUNT = 64;
  const waveformCache = new Map();

  function getTrackWaveform(id, strSeed) {
    if (waveformCache.has(id)) return waveformCache.get(id);
    let seed = 2166136261;
    const s = id + "::" + (strSeed || "");
    for (let i = 0; i < s.length; i++) {
      seed ^= s.charCodeAt(i);
      seed = Math.imul(seed, 16777619);
    }
    const bars = [];
    for (let i = 0; i < WAVE_BAR_COUNT; i++) {
      seed ^= seed << 13;
      seed ^= seed >>> 17;
      seed ^= seed << 5;
      const rand = ((seed >>> 0) % 1000) / 1000;
      // Musical arch envelope (soft intro -> soaring climax at 68% -> cadence)
      const t = i / (WAVE_BAR_COUNT - 1);
      const arch = Math.sin(Math.pow(t, 0.85) * Math.PI);
      const h = Math.max(0.16, Math.min(0.98, 0.2 + 0.52 * arch + 0.34 * rand));
      bars.push(h);
    }
    waveformCache.set(id, bars);
    return bars;
  }

  function getPlayableSongsOrdered() {
    return getSortedSongs().filter((r) => r.songEntry && r.songEntry.audio);
  }

  function getSortedSongs() {
    const list = [...scoredSongs];
    list.sort((a, b) => {
      if (state.songSort === "time-asc") return parseBuildTimeSec(a.songEntry.time) - parseBuildTimeSec(b.songEntry.time);
      if (state.songSort === "duration-desc") return parseMmSs(b.songEntry.duration) - parseMmSs(a.songEntry.duration);
      if (state.songSort === "title-asc") return String(a.songEntry.title || "").localeCompare(String(b.songEntry.title || ""));
      return (b.songScore ?? -1) - (a.songScore ?? -1);
    });
    return list;
  }

  function loadTrackToDeck(modelId, autoPlay) {
    const rec = scoredSongs.find((r) => r.id === modelId);
    if (!rec || !rec.songEntry) return;

    const isSame = state.activeSongId === rec.id;
    state.activeSongId = rec.id;

    if (rec.songEntry.audio) {
      if (!isSame || audio.src !== rec.songEntry.audio) {
        audio.src = rec.songEntry.audio;
        audio.currentTime = 0;
      }
      if (autoPlay) {
        audio.play().then(() => {
          state.isPlaying = true;
          syncAudioUI();
        }).catch(() => {
          state.isPlaying = false;
          syncAudioUI();
        });
      }
    } else {
      audio.pause();
      state.isPlaying = false;
    }

    renderDeckMetadata();
    syncAudioUI();
  }

  function togglePlayTrack(modelId) {
    if (modelId && modelId !== state.activeSongId) {
      loadTrackToDeck(modelId, true);
      return;
    }
    const rec = scoredSongs.find((r) => r.id === state.activeSongId);
    if (!rec || !rec.songEntry || !rec.songEntry.audio) return;

    if (!audio.src || audio.src !== rec.songEntry.audio) {
      audio.src = rec.songEntry.audio;
    }

    if (audio.paused) {
      audio.play().then(() => {
        state.isPlaying = true;
        syncAudioUI();
      }).catch(() => {
        state.isPlaying = false;
        syncAudioUI();
      });
    } else {
      audio.pause();
      state.isPlaying = false;
      syncAudioUI();
    }
  }

  function stepTrack(delta) {
    const list = getPlayableSongsOrdered();
    if (!list.length) return;
    const idx = list.findIndex((r) => r.id === state.activeSongId);
    const nextIdx = idx < 0 ? 0 : (idx + delta + list.length) % list.length;
    loadTrackToDeck(list[nextIdx].id, true);
  }

  function renderDeckMetadata() {
    const rec = scoredSongs.find((r) => r.id === state.activeSongId) || scoredSongs[0];
    if (!rec || !rec.songEntry) return;

    const titleEl = document.getElementById("deck-track-title");
    const compEl = document.getElementById("deck-track-composer");
    const scoreEl = document.getElementById("deck-track-score");
    const timeMetaEl = document.getElementById("deck-compose-time");
    const sumEl = document.getElementById("deck-track-summary");
    const totEl = document.getElementById("deck-time-total");
    const waveEl = document.getElementById("deck-waveform");

    if (titleEl) titleEl.textContent = rec.songEntry.title;
    if (compEl) compEl.innerHTML = `${labLogo(rec.lab)} <span>${esc(rec.name)}</span> <span class="mono-subtle">&middot; ${esc(labName(rec.lab))}</span>`;
    if (scoreEl) scoreEl.textContent = fmtScore(rec.songScore);
    if (timeMetaEl) timeMetaEl.textContent = `Composed in ${rec.songEntry.time || "—"} · ${rec.songEntry.date || ""}`;
    if (sumEl) sumEl.textContent = rec.songEntry.summary || "";
    if (totEl) totEl.textContent = rec.songEntry.duration || "0:28";

    if (waveEl) {
      const bars = getTrackWaveform(rec.id, rec.songEntry.summary);
      waveEl.innerHTML = bars
        .map((h, i) => `<div class="wave-bar" data-bar-idx="${i}" style="height:${Math.round(h * 100)}%"></div>`)
        .join("");
    }
  }

  function updateWaveformProgress() {
    const rec = scoredSongs.find((r) => r.id === state.activeSongId);
    const fallbackDur = rec ? parseMmSs(rec.songEntry?.duration) || 28 : 28;
    const dur = Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : fallbackDur;
    const cur = audio.currentTime || 0;
    const ratio = Math.max(0, Math.min(1, dur > 0 ? cur / dur : 0));

    const curEl = document.getElementById("deck-time-current");
    const totEl = document.getElementById("deck-time-total");
    if (curEl) curEl.textContent = formatMmSs(cur);
    if (totEl && Number.isFinite(audio.duration) && audio.duration > 0) {
      totEl.textContent = formatMmSs(audio.duration);
    }

    const activeBars = Math.floor(ratio * WAVE_BAR_COUNT);
    const now = performance.now() / 160;
    document.querySelectorAll("#deck-waveform .wave-bar").forEach((bar, idx) => {
      bar.classList.toggle("played", idx <= activeBars && (cur > 0 || state.isPlaying));
      if (state.isPlaying && Math.abs(idx - activeBars) <= 4) {
        const pulse = 1 + 0.14 * Math.sin(now + idx * 0.9);
        bar.style.transform = `scaleY(${pulse.toFixed(3)})`;
      } else {
        bar.style.transform = "";
      }
    });

    // Sticky mini-player progress
    const miniProg = document.getElementById("mini-player-progress");
    const miniTime = document.getElementById("mini-time");
    if (miniProg) miniProg.style.width = `${(ratio * 100).toFixed(1)}%`;
    if (miniTime) miniTime.textContent = `${formatMmSs(cur)} / ${formatMmSs(dur)}`;
  }

  function syncAudioUI() {
    const rec = scoredSongs.find((r) => r.id === state.activeSongId);
    const statusTag = document.getElementById("deck-status-tag");
    const playIcon = document.getElementById("deck-play-icon");
    if (statusTag) statusTag.textContent = state.isPlaying ? "NOW AUDITIONING · SCAMP STREAM" : "PAUSED · READY";
    if (playIcon) playIcon.innerHTML = state.isPlaying ? "&#10074;&#10074;" : "&#9654;";

    // Hero top song button sync
    const topSong = scoredSongs[0];
    const heroPlayIcon = document.getElementById("hero-play-icon");
    if (heroPlayIcon && topSong) {
      heroPlayIcon.innerHTML = state.isPlaying && state.activeSongId === topSong.id ? "&#10074;&#10074;" : "&#9654;";
    }
    const podiumSongTag = topSong ? document.querySelector(`[data-podium-song-state="${topSong.id}"]`) : null;
    if (podiumSongTag && topSong) {
      podiumSongTag.innerHTML = state.isPlaying && state.activeSongId === topSong.id ? "&#10074;&#10074; Playing" : "&#9654; Audition";
    }

    // Tracklist rows
    document.querySelectorAll(".song-row").forEach((row) => {
      const id = row.dataset.songRow;
      const isAct = state.isPlaying && id === state.activeSongId;
      row.classList.toggle("playing", isAct);
      const btn = row.querySelector(".song-play-trigger");
      if (btn && !btn.disabled) {
        btn.innerHTML = isAct ? "&#10074;&#10074;" : "&#9654;";
      }
    });

    // Overall table inline play buttons
    document.querySelectorAll("[data-inline-play]").forEach((btn) => {
      const isAct = state.isPlaying && btn.dataset.inlinePlay === state.activeSongId;
      btn.classList.toggle("playing", isAct);
      btn.innerHTML = isAct ? "&#10074;&#10074;" : "&#9654;";
    });

    // Mini-player bar
    const mini = document.getElementById("mini-player");
    const miniBtn = document.getElementById("mini-play-btn");
    const miniTitle = document.getElementById("mini-track-title");
    const miniSub = document.getElementById("mini-track-sub");
    if (mini && rec && (state.isPlaying || audio.currentTime > 0)) {
      mini.hidden = false;
      if (miniBtn) miniBtn.innerHTML = state.isPlaying ? "&#10074;&#10074;" : "&#9654;";
      if (miniTitle) miniTitle.textContent = rec.songEntry.title;
      if (miniSub) miniSub.textContent = `${rec.name} · ${fmtScore(rec.songScore)}/10`;
    }
    updateWaveformProgress();
  }

  audio.addEventListener("timeupdate", updateWaveformProgress);
  audio.addEventListener("loadedmetadata", updateWaveformProgress);
  audio.addEventListener("pause", () => {
    state.isPlaying = false;
    syncAudioUI();
  });
  audio.addEventListener("play", () => {
    state.isPlaying = true;
    syncAudioUI();
  });
  audio.addEventListener("ended", () => {
    const autoNext = document.getElementById("deck-autoplay-next");
    if (autoNext && autoNext.checked) {
      stepTrack(1);
    } else {
      state.isPlaying = false;
      syncAudioUI();
    }
  });

  function renderSongListAndQueue() {
    const listEl = document.getElementById("song-tracklist");
    if (listEl) {
      const rankMap = new Map(scoredSongs.map((r, i) => [r.id, i + 1]));
      const sorted = getSortedSongs();

      listEl.innerHTML = sorted
        .map((r) => {
          const rank = rankMap.get(r.id) || 1;
          const s = r.songEntry;
          const playable = Boolean(s.audio);
          const isAct = state.isPlaying && state.activeSongId === r.id;
          const pct = Math.max(0, Math.min(100, ((r.songScore || 0) / 10) * 100));

          return `
            <div class="song-row ${isAct ? "playing" : ""} ${!playable ? "is-dnf" : ""}" data-song-row="${esc(r.id)}">
              <div class="rank-cell ${rank <= 3 ? `rank-${rank}` : ""}">#${String(rank).padStart(2, "0")}</div>
              <div>
                <button
                  type="button"
                  class="song-play-trigger"
                  data-song-trigger="${esc(r.id)}"
                  ${playable ? "" : "disabled"}
                  aria-label="${playable ? `Play ${esc(s.title)}` : "Did Not Finish"}"
                >${playable ? (isAct ? "&#10074;&#10074;" : "&#9654;") : "DNF"}</button>
              </div>
              <div>
                <div class="song-title-main">${esc(s.title)}</div>
                <div class="song-composer-sub">
                  ${labLogo(r.lab)}
                  <span>${esc(r.name)}</span>
                </div>
              </div>
              <div class="song-notes-col">${esc(s.summary)}</div>
              <div class="song-time-col mono-subtle" title="Generation Time">${esc(s.time || "—")}</div>
              <div class="song-dur-col mono-num" style="font-size:0.82rem;color:var(--ink-secondary)">${esc(s.duration || "—")}</div>
              <div class="song-score-col">
                <div class="song-score-num">${fmtScore(r.songScore)} <small style="color:var(--ink-muted);font-weight:500">/10</small></div>
                <div class="mini-score-track"><div class="mini-score-fill" style="width:${pct}%"></div></div>
              </div>
            </div>
          `;
        })
        .join("");
    }

    const qPanel = document.getElementById("song-queue-panel");
    const qCount = document.getElementById("song-queue-count");
    const qGrid = document.getElementById("song-queue-grid");
    if (qPanel && qGrid) {
      qPanel.hidden = queuedSongModels.length === 0;
      if (qCount) qCount.textContent = `${queuedSongModels.length} Models`;
      qGrid.innerHTML = queuedSongModels
        .map(
          (r) => `
            <div class="queue-item">
              <div class="queue-model">
                ${labLogo(r.lab)}
                <span>${esc(r.name)}</span>
              </div>
              <span class="status-tag tag-queued">Generate</span>
            </div>`
        )
        .join("");
    }
  }

  // ==========================================================================
  // 04 // HALITE II TOURNAMENT & 60 FPS VIEWER INTEGRATION
  // ==========================================================================
  let currentHaliteCleanup = null;
  let haliteMountToken = 0;

  function resolveBotIdentity(botId, fallbackBotName) {
    const m = modelById.get(botId);
    if (m) {
      return { displayName: m.name, lab: m.lab, kind: "llm", botName: fallbackBotName };
    }
    const extra = haliteExtraMap.get(botId);
    if (extra) {
      return {
        displayName: extra.name,
        lab: extra.lab,
        kind: extra.lab === "human" ? "human" : "starter",
        botName: fallbackBotName
      };
    }
    return { displayName: fallbackBotName || botId, lab: "halite", kind: "other", botName: fallbackBotName };
  }

  async function mountMatch(matchId) {
    const replays = HLT.replays || [];
    const match = replays.find((m) => m.id === matchId) || replays[0];
    if (!match) return;

    state.haliteMatchId = match.id;
    renderHaliteBannerAndBreakdown(match);

    // Highlight active item in browser list
    document.querySelectorAll(".match-item").forEach((el) => {
      el.classList.toggle("active", el.dataset.matchId === match.id);
    });

    const mountEl = document.getElementById("halite-viewer-mount");
    if (!mountEl || typeof window.mountHaliteViewer !== "function") return;

    // Clean up previous viewer loop strictly before mounting next
    if (typeof currentHaliteCleanup === "function") {
      try {
        currentHaliteCleanup();
      } catch (_) {}
      currentHaliteCleanup = null;
    }

    const myToken = ++haliteMountToken;
    try {
      const cleanup = await window.mountHaliteViewer(mountEl, match.file);
      if (myToken !== haliteMountToken) {
        if (typeof cleanup === "function") cleanup();
        return;
      }
      currentHaliteCleanup = cleanup;
    } catch (_) {
      // Viewer handles its own error message inside mountEl
    }
  }

  function renderHaliteBannerAndBreakdown(match) {
    const banner = document.getElementById("halite-match-banner");
    const breakdown = document.getElementById("halite-combat-breakdown");
    const winnerPlayer = (match.players || []).find((p) => p.rank === 1) || match.players?.[0];
    const winnerInfo = winnerPlayer ? resolveBotIdentity(winnerPlayer.bot_id, winnerPlayer.bot_name) : null;

    if (banner) {
      banner.innerHTML = `
        <div class="match-banner-left">
          <span class="match-id-badge">MATCH ${esc(match.id.toUpperCase())}</span>
          <span class="meta-pill">${match.num_players === 2 ? "2-Player Duel" : "4-Player FFA"}</span>
          <span class="mono-subtle">Map ${match.dims ? `${match.dims[0]}&times;${match.dims[1]}` : "—"} &middot; ${match.turns} Turns &middot; Seed ${esc(match.seed || "—")}</span>
        </div>
        <div class="mono-subtle">
          VICTOR: <strong style="color:var(--ink-primary)">${esc(winnerInfo ? winnerInfo.displayName : match.winner)}</strong>
        </div>
      `;
    }

    if (breakdown && Array.isArray(match.players)) {
      breakdown.innerHTML = match.players
        .map((p, idx) => {
          const col = HLT_COLORS[idx % HLT_COLORS.length];
          const info = resolveBotIdentity(p.bot_id, p.bot_name);
          return `
            <div class="combat-p-card" style="border-left: 3px solid ${col}">
              <div class="combat-p-top">
                <div class="combat-p-name">
                  <i class="swatch-dot" style="background:${col}"></i>
                  <span>${esc(info.displayName)}</span>
                </div>
                <span class="mono-num" style="font-size:0.73rem;font-weight:700;color:${p.rank === 1 ? "var(--gold-song)" : "var(--ink-muted)"}">#${p.rank}</span>
              </div>
              <div class="mono-subtle" style="margin-bottom:4px">Bot: ${esc(p.bot_name)}</div>
              <div class="combat-p-stats">
                <span>${p.ships_produced} ships</span>
                <span>${Number(p.damage || 0).toLocaleString()} dmg</span>
              </div>
            </div>
          `;
        })
        .join("");
    }
  }

  function initHaliteControls() {
    const updatedPill = document.getElementById("halite-updated-pill");
    if (updatedPill && HLT.updated_at) {
      updatedPill.textContent = `60 FPS Visualizer · Updated ${HLT.updated_at.split(" ")[0]}`;
    }
    const totCopy = document.getElementById("halite-total-matches-copy");
    const archCount = document.getElementById("halite-archive-count");
    const totalMatches = HLT.total_matches || (HLT.replays || []).length;
    if (totCopy) totCopy.textContent = String(totalMatches);
    if (archCount) archCount.textContent = String(totalMatches);

    // Populate bot dropdown
    const botSel = document.getElementById("halite-bot-filter");
    if (botSel) {
      const opts = (HLT.leaderboard || []).map((b, i) => {
        const info = resolveBotIdentity(b.id, b.bot_name);
        return `<option value="${esc(b.id)}">#${i + 1} ${esc(info.displayName)} (${esc(b.bot_name)})</option>`;
      });
      botSel.innerHTML = `<option value="all">All ${(HLT.leaderboard || []).length} Contenders</option>` + opts.join("");
    }

    // Curated highlight presets
    const presetsEl = document.getElementById("halite-presets");
    if (presetsEl) {
      const presets = [
        { id: "m021", label: "★ M021: Psyho vs Opus 5.5 Duel" },
        { id: "m015", label: "★ M015: Carbon 1,046-Ship Armada" },
        { id: "m003", label: "★ M003: Helium 800-Ship 4P Clash" },
        { id: "m008", label: "★ M008: 2017 Bot Upset" }
      ].filter((p) => (HLT.replays || []).some((r) => r.id === p.id));

      presetsEl.innerHTML = presets
        .map((p) => `<button type="button" class="preset-chip" data-preset-match="${esc(p.id)}">${esc(p.label)}</button>`)
        .join("");
    }
  }

  function getFilteredHaliteReplays() {
    const q = state.haliteSearch.trim().toLowerCase();
    const list = (HLT.replays || []).filter((m) => {
      if (state.haliteModeFilter !== "all" && String(m.num_players) !== state.haliteModeFilter) return false;
      if (state.haliteBotFilter !== "all") {
        const hasBot = (m.players || []).some((p) => p.bot_id === state.haliteBotFilter);
        if (!hasBot) return false;
      }
      if (!q) return true;
      const pText = (m.players || [])
        .map((p) => `${p.bot_id} ${p.bot_name} ${resolveBotIdentity(p.bot_id, p.bot_name).displayName}`)
        .join(" ");
      return `${m.id} ${m.seed || ""} ${pText}`.toLowerCase().includes(q);
    });

    list.sort((a, b) => {
      if (state.haliteSort === "damage-desc") {
        const da = (a.players || []).reduce((s, p) => s + (p.damage || 0), 0);
        const db = (b.players || []).reduce((s, p) => s + (p.damage || 0), 0);
        return db - da;
      }
      if (state.haliteSort === "ships-desc") {
        const sa = (a.players || []).reduce((s, p) => s + (p.ships_produced || 0), 0);
        const sb = (b.players || []).reduce((s, p) => s + (p.ships_produced || 0), 0);
        return sb - sa;
      }
      if (state.haliteSort === "turns-desc") return (b.turns || 0) - (a.turns || 0);
      return String(a.id).localeCompare(String(b.id));
    });

    return list;
  }

  function renderHaliteBrowserList() {
    const listEl = document.getElementById("halite-match-list");
    const pageInfo = document.getElementById("halite-page-info");
    const prevBtn = document.getElementById("halite-page-prev");
    const nextBtn = document.getElementById("halite-page-next");
    if (!listEl) return;

    const filtered = getFilteredHaliteReplays();
    const total = filtered.length;
    const maxPage = Math.max(1, Math.ceil(total / state.halitePageSize));
    if (state.halitePage > maxPage) state.halitePage = maxPage;

    const start = (state.halitePage - 1) * state.halitePageSize;
    const slice = filtered.slice(start, start + state.halitePageSize);

    if (pageInfo) {
      pageInfo.textContent = total === 0 ? "0 matches" : `${start + 1}–${Math.min(total, start + slice.length)} of ${total}`;
    }
    if (prevBtn) prevBtn.disabled = state.halitePage <= 1;
    if (nextBtn) nextBtn.disabled = state.halitePage >= maxPage;

    if (slice.length === 0) {
      listEl.innerHTML = `<div style="padding:20px;text-align:center;color:var(--ink-muted);font-size:0.82rem">No replays match current filters.</div>`;
      return;
    }

    listEl.innerHTML = slice
      .map((m) => {
        const sortedP = [...(m.players || [])].sort((a, b) => a.rank - b.rank);
        const pLine = sortedP
          .map((p, idx) => {
            const name = resolveBotIdentity(p.bot_id, p.bot_name).displayName;
            return idx === 0 ? `<strong>&#9733; ${esc(name)}</strong>` : esc(name);
          })
          .join(" &middot; ");
        const totShips = (m.players || []).reduce((s, p) => s + (p.ships_produced || 0), 0);

        return `
          <button type="button" class="match-item ${m.id === state.haliteMatchId ? "active" : ""}" data-match-id="${esc(m.id)}">
            <div class="match-item-top">
              <span class="match-item-id">${esc(m.id.toUpperCase())} &middot; ${m.num_players}P</span>
              <span class="match-item-meta">${m.turns}t &middot; ${totShips} ships</span>
            </div>
            <div class="match-item-players">${pLine}</div>
          </button>
        `;
      })
      .join("");
  }

  function renderHaliteStandings() {
    const tbody = document.getElementById("halite-tbody");
    if (!tbody) return;
    const lb = HLT.leaderboard || [];
    const maxScore = Math.max(35, ...lb.map((b) => b.rank_score || 0));

    tbody.innerHTML = lb
      .map((b, idx) => {
        const rank = idx + 1;
        const info = resolveBotIdentity(b.id, b.bot_name);
        const barPct = Math.max(3, Math.min(100, ((b.rank_score + 5) / (maxScore + 5)) * 100));
        let badge = "";
        if (info.kind === "human") badge = `<span class="baseline-badge badge-human">HUMAN</span>`;
        else if (info.kind === "starter") badge = `<span class="baseline-badge badge-starter">BASELINE</span>`;

        return `
          <tr>
            <td class="rank-cell ${rank <= 3 ? `rank-${rank}` : ""}">${String(rank).padStart(2, "0")}</td>
            <td>
              <div class="model-cell-wrap">
                ${labLogo(info.lab)}
                <div>
                  <div class="model-name-text">${esc(info.displayName)} ${badge}</div>
                  <div class="model-lab-sub">Bot: ${esc(b.bot_name)} &middot; &mu;=${b.mu.toFixed(1)}, &sigma;=${b.sigma.toFixed(2)}</div>
                </div>
              </div>
            </td>
            <td><span class="status-tag tag-queued">${esc(b.lang || "—")}</span></td>
            <td class="trueskill-bar-wrap">
              <div class="mono-num" style="font-weight:700;color:var(--cyan-halite)">${b.rank_score.toFixed(2)}</div>
              <div class="trueskill-track"><div class="trueskill-fill" style="width:${barPct.toFixed(1)}%"></div></div>
            </td>
            <td>
              <div class="mono-num" style="font-weight:650">${b.win_rate.toFixed(1)}%</div>
              <div class="mono-subtle">${b.wins}/${b.games} W</div>
            </td>
            <td class="mono-num">${b.wins_2p}/${b.games_2p}</td>
            <td class="mono-num">${b.wins_4p}/${b.games_4p}</td>
            <td class="mono-num">#${b.avg_rank.toFixed(2)}</td>
            <td class="mono-num">${b.avg_ships.toFixed(1)}</td>
            <td class="mono-num">${Math.round(b.avg_damage).toLocaleString()}</td>
            <td>
              <button type="button" class="btn btn-xs btn-ghost" data-filter-bot="${esc(b.id)}">
                Matches &uarr;
              </button>
            </td>
          </tr>
        `;
      })
      .join("");
  }

  // ==========================================================================
  // 05 // WEBSITE DESIGN BENCHMARK & LIVE SWITCHER
  // ==========================================================================
  function renderWebsitesSection() {
    const grid = document.getElementById("website-showcase-grid");
    const countsEl = document.getElementById("website-summary-counts");
    const qPanel = document.getElementById("website-queue-panel");
    const qCount = document.getElementById("website-queue-count");
    const qGrid = document.getElementById("website-queue-grid");

    const builtEntries = unifiedRecords
      .filter((r) => Boolean(r.webEntry))
      .sort((a, b) => {
        if (a.webScore !== null && b.webScore !== null) return b.webScore - a.webScore;
        if (a.webScore !== null) return -1;
        if (b.webScore !== null) return 1;
        return a.name.localeCompare(b.name);
      });

    const queuedEntries = unifiedRecords.filter((r) => !r.webEntry);

    if (countsEl) {
      const scoredCount = builtEntries.filter((r) => r.webScore !== null).length;
      countsEl.textContent = `${builtEntries.length} BUILT · ${scoredCount} SCORED · ${queuedEntries.length} QUEUED`;
    }

    if (grid) {
      grid.innerHTML = builtEntries
        .map((r, idx) => {
          const w = r.webEntry;
          const isScored = r.webScore !== null;
          const isCurrent = r.id === "gemini-4-carbon";

          return `
            <article class="website-card">
              <div class="browser-chrome-top">
                <div class="chrome-dots"><i></i><i></i><i></i></div>
                <span class="mono-subtle">${esc(r.id)}</span>
                ${
                  isScored
                    ? `<span class="status-tag pill-active">#${idx + 1} &middot; ${fmtScore(r.webScore)}/10</span>`
                    : `<span class="status-tag tag-ready">Ready to Score</span>`
                }
              </div>
              <div class="website-preview-frame">
                ${
                  w.preview
                    ? `<img src="${esc(w.preview)}" alt="${esc(w.title || r.name)}" loading="lazy" onerror="this.parentElement.innerHTML='<div class=\\'website-preview-fallback\\'><span>LIVE INTERACTIVE BUILD</span><strong>${esc(r.name)}</strong></div>'">`
                    : `<div class="website-preview-fallback"><span>LIVE INTERACTIVE BUILD</span><strong>${esc(r.name)}</strong></div>`
                }
              </div>
              <div class="website-card-body">
                <h3 class="website-card-title">${esc(w.title || `${r.name} Design`)}</h3>
                <div class="dragon-card-model">
                  ${labLogo(r.lab)}
                  <span>${esc(r.name)}</span>
                  ${w.time ? `<span class="mono-subtle">&middot; Built in ${esc(w.time)}</span>` : ""}
                </div>
                <p class="website-card-summary">${esc(w.summary || "Scratch-built DragonMaxing benchmark interface.")}</p>
                <div style="display:flex;gap:8px">
                  <button
                    type="button"
                    class="btn ${isCurrent ? "btn-secondary" : "btn-primary"} btn-sm"
                    style="flex:1"
                    data-switch-site="${esc(r.id)}"
                    data-site-url="${esc(w.url || "")}"
                  >
                    <span>${isCurrent ? "Currently Viewing (Reload)" : "Switch to Live Design"}</span>
                    <span aria-hidden="true">&#8599;</span>
                  </button>
                  <button type="button" class="btn btn-ghost btn-sm" data-open-dossier="${esc(r.id)}">Dossier</button>
                </div>
              </div>
            </article>
          `;
        })
        .join("");
    }

    if (qPanel && qGrid) {
      qPanel.hidden = queuedEntries.length === 0;
      if (qCount) qCount.textContent = `${queuedEntries.length} Models`;
      qGrid.innerHTML = queuedEntries
        .map((r) => {
          const isThisViewport = r.id === "gemini-4-carbon";
          return `
            <div class="queue-item" ${isThisViewport ? 'style="border-color:rgba(255,74,28,0.45)"' : ""}>
              <div class="queue-model">
                ${labLogo(r.lab)}
                <span>${esc(r.name)}</span>
              </div>
              <span class="status-tag ${isThisViewport ? "tag-ready" : "tag-queued"}">
                ${isThisViewport ? "Live Here" : "Generate"}
              </span>
            </div>
          `;
        })
        .join("");
    }
  }

  // ==========================================================================
  // ARCHIVE // #boycot-anthropic
  // ==========================================================================
  function renderBoycottArchive() {
    const grid = document.getElementById("boycott-archive-grid");
    if (!grid) return;

    grid.innerHTML = archivedModels
      .map((m) => {
        const { imgClass, bgClass } = fitClasses(m.fit, "auto");
        return `
          <article class="archive-card">
            <div class="archive-thumb-wrap ${bgClass}">
              ${m.img ? `<img class="${imgClass}" src="${esc(m.img)}" alt="${esc(m.dragon)}" loading="lazy">` : ""}
            </div>
            <div>
              <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:4px">
                <div style="display:flex;align-items:center;gap:6px;font-weight:700;font-size:0.92rem">
                  ${labLogo(m.lab)}
                  <span>${esc(m.name)}</span>
                </div>
                <span class="status-tag tag-queued">Unranked</span>
              </div>
              <div class="mono-subtle" style="margin-bottom:6px">
                3D Dragon: &ldquo;${esc(m.dragon)}&rdquo; &middot; Historical Score ${fmtScore(m.score)}/10 &middot; ${esc(m.date || "")}
              </div>
              <p style="margin:0;font-size:0.79rem;color:var(--ink-muted);line-height:1.45">${esc(m.summary)}</p>
            </div>
          </article>
        `;
      })
      .join("");
  }

  // ==========================================================================
  // MODALS: DRAGON LIGHTBOX & UNIFIED MODEL DOSSIER
  // ==========================================================================
  function openLightbox(modelId) {
    const rec = rankedDragons.find((r) => r.id === modelId);
    if (!rec) return;
    state.lightboxId = rec.id;

    const modal = document.getElementById("lightbox-modal");
    const img = document.getElementById("lightbox-img");
    const meta = document.getElementById("lightbox-meta");
    const cap = document.getElementById("lightbox-caption");
    const rank = dragonRankById.get(rec.id) || 1;

    if (img) {
      img.src = rec.model.img;
      img.alt = rec.model.dragon;
    }
    if (meta) {
      meta.innerHTML = `
        <strong>#${String(rank).padStart(2, "0")} ${esc(rec.model.dragon)}</strong>
        <span class="mono-subtle" style="margin-left:10px">${esc(rec.name)} &middot; ${fmtScore(rec.dragonScore)}/10 &middot; ${esc(rec.model.time || "—")}</span>
      `;
    }
    if (cap) cap.textContent = rec.model.summary;
    if (modal) modal.hidden = false;
  }

  function stepLightbox(delta) {
    if (!state.lightboxId) return;
    const idx = rankedDragons.findIndex((r) => r.id === state.lightboxId);
    if (idx < 0) return;
    const next = rankedDragons[(idx + delta + rankedDragons.length) % rankedDragons.length];
    openLightbox(next.id);
  }

  function openDossier(modelId) {
    const rec = unifiedRecords.find((r) => r.id === modelId);
    if (!rec) return;

    const modal = document.getElementById("dossier-modal");
    const titleWrap = document.getElementById("dossier-title-wrap");
    const body = document.getElementById("dossier-body");
    if (!modal || !titleWrap || !body) return;

    const dRank = dragonRankById.get(rec.id) || "—";
    const sIdx = scoredSongs.findIndex((s) => s.id === rec.id);
    const sRank = sIdx >= 0 ? `#${sIdx + 1}` : "Queued";

    titleWrap.innerHTML = `
      <div style="display:flex;align-items:center;gap:10px">
        ${labLogo(rec.lab)}
        <div>
          <h3 style="margin:0;font-size:1.25rem">${esc(rec.name)}</h3>
          <span class="mono-subtle">${esc(labName(rec.lab))} &middot; Suite Composite ${rec.suiteComposite.toFixed(2)}/10</span>
        </div>
      </div>
    `;

    body.innerHTML = `
      <div class="dossier-arena-grid">
        <div class="dossier-arena-box">
          <div class="mono-label" style="margin-bottom:6px">02 // 3D DRAGON (RANK #${dRank})</div>
          <div style="font-weight:700;margin-bottom:4px">${esc(rec.model.dragon)} &mdash; ${fmtScore(rec.dragonScore)}/10</div>
          <div class="mono-subtle" style="margin-bottom:8px">Build time: ${esc(rec.model.time || "—")} &middot; ${esc(rec.model.date || "")}</div>
          ${rec.model.img ? `<img src="${esc(rec.model.img)}" alt="${esc(rec.model.dragon)}" style="border-radius:6px;max-height:160px;width:100%;object-fit:contain;background:#08080a;margin-bottom:8px">` : ""}
          <p style="margin:0;font-size:0.8rem;color:var(--ink-secondary)">${esc(rec.model.summary)}</p>
        </div>

        <div class="dossier-arena-box">
          <div class="mono-label" style="color:var(--gold-song);margin-bottom:6px">03 // 30S SONG (${sRank})</div>
          ${
            rec.songEntry
              ? `
                <div style="font-weight:700;margin-bottom:4px">&ldquo;${esc(rec.songEntry.title)}&rdquo; &mdash; ${fmtScore(rec.songScore)}/10</div>
                <div class="mono-subtle" style="margin-bottom:10px">Duration: ${esc(rec.songEntry.duration)} &middot; Compose time: ${esc(rec.songEntry.time || "—")}</div>
                <p style="margin:0 0 12px;font-size:0.8rem;color:var(--ink-secondary)">${esc(rec.songEntry.summary)}</p>
                ${
                  rec.songEntry.audio
                    ? `<button type="button" class="btn btn-secondary btn-xs" data-dossier-play="${esc(rec.id)}">&#9654; Audition Track</button>`
                    : `<span class="status-tag tag-dnf">Did Not Finish</span>`
                }
              `
              : `<p style="margin:0;font-size:0.82rem;color:var(--ink-muted)">Queued for SCAMP composition generation.</p>`
          }
        </div>

        <div class="dossier-arena-box">
          <div class="mono-label" style="color:var(--cyan-halite);margin-bottom:6px">04 // HALITE II TOURNAMENT</div>
          ${
            rec.haliteEntry
              ? `
                <div style="font-weight:700;margin-bottom:4px">Bot &ldquo;${esc(rec.haliteEntry.bot_name)}&rdquo; &mdash; Rank #${rec.haliteEntry.rank}</div>
                <div class="mono-subtle" style="margin-bottom:8px">TrueSkill ${rec.haliteEntry.rank_score.toFixed(2)} &middot; Win Rate ${rec.haliteEntry.win_rate.toFixed(1)}% (${rec.haliteEntry.wins}/${rec.haliteEntry.games})</div>
                <div class="mono-subtle" style="margin-bottom:10px">Avg Ships: ${rec.haliteEntry.avg_ships.toFixed(1)} &middot; Avg Damage: ${Math.round(rec.haliteEntry.avg_damage).toLocaleString()}</div>
                <button type="button" class="btn btn-ghost btn-xs" data-dossier-halite="${esc(rec.id)}">Browse ${esc(rec.haliteEntry.bot_name)} Replays &rarr;</button>
              `
              : `<p style="margin:0;font-size:0.82rem;color:var(--ink-muted)">Not entered in the 17-bot Halite II orbital tournament.</p>`
          }
        </div>

        <div class="dossier-arena-box">
          <div class="mono-label" style="color:var(--violet-web);margin-bottom:6px">05 // WEBSITE DESIGN</div>
          ${
            rec.webEntry
              ? `
                <div style="font-weight:700;margin-bottom:4px">${esc(rec.webEntry.title || rec.name)} &mdash; ${rec.webScore !== null ? `${fmtScore(rec.webScore)}/10` : "Ready to Score"}</div>
                <p style="margin:0 0 10px;font-size:0.8rem;color:var(--ink-secondary)">${esc(rec.webEntry.summary || "")}</p>
                <button type="button" class="btn btn-primary btn-xs" data-switch-site="${esc(rec.id)}" data-site-url="${esc(rec.webEntry.url || "")}">Switch to Live Design &#8599;</button>
              `
              : rec.id === "gemini-4-carbon"
              ? `<div style="font-weight:700;margin-bottom:4px">Pyrometric Crucible (Active Viewport)</div><p style="margin:0;font-size:0.8rem;color:var(--ink-secondary)">You are currently viewing Gemini 4 Carbon’s live design entry.</p>`
              : `<p style="margin:0;font-size:0.82rem;color:var(--ink-muted)">Queued for scratch website generation.</p>`
          }
        </div>
      </div>
    `;

    modal.hidden = false;
  }

  // ==========================================================================
  // EVENT WIRING
  // ==========================================================================
  function bindEvents() {
    // Hero CTA buttons
    document.getElementById("hero-play-top-song")?.addEventListener("click", () => {
      const topSong = scoredSongs.find((s) => s.songEntry && s.songEntry.audio);
      if (topSong) togglePlayTrack(topSong.id);
    });

    document.getElementById("hero-watch-halite")?.addEventListener("click", () => {
      document.getElementById("halite")?.scrollIntoView({ behavior: "smooth" });
      mountMatch("m021");
    });

    // Overall Leaderboard search, agg toggle, lab chips, sort headers
    document.getElementById("overall-search")?.addEventListener("input", (e) => {
      state.overallSearch = e.target.value;
      renderOverallTable();
    });

    document.querySelectorAll("[data-agg-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.overallAggMode = btn.dataset.aggMode;
        document.querySelectorAll("[data-agg-mode]").forEach((b) => b.classList.toggle("active", b === btn));
        renderOverallTable();
      });
    });

    document.getElementById("overall-lab-chips")?.addEventListener("click", (e) => {
      const chip = e.target.closest("[data-lab]");
      if (!chip) return;
      state.overallLab = chip.dataset.lab;
      renderOverallPillsAndLabs();
      renderOverallTable();
    });

    document.querySelectorAll("#overall-table .th-sort").forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.dataset.sort;
        if (state.overallSortKey === key) {
          state.overallSortDir = state.overallSortDir === "desc" ? "asc" : "desc";
        } else {
          state.overallSortKey = key;
          state.overallSortDir = key === "name" ? "asc" : "desc";
        }
        renderOverallTable();
      });
    });

    // Dragon Spotlight vs A/B Compare mode
    const setDragonMode = (mode) => {
      state.dragonMode = mode;
      document.querySelectorAll("[data-dragon-mode]").forEach((b) => b.classList.toggle("active", b.dataset.dragonMode === mode));
      const singleEl = document.getElementById("dragon-single-view");
      const compEl = document.getElementById("dragon-compare-view");
      if (singleEl) singleEl.hidden = mode !== "single";
      if (compEl) compEl.hidden = mode !== "compare";
      if (mode === "compare") renderDragonCompare();
    };

    document.querySelectorAll("[data-dragon-mode]").forEach((btn) => {
      btn.addEventListener("click", () => setDragonMode(btn.dataset.dragonMode));
    });

    document.getElementById("dragon-prev-btn")?.addEventListener("click", () => {
      const idx = rankedDragons.findIndex((r) => r.id === state.spotlightDragonId);
      const next = rankedDragons[(idx - 1 + rankedDragons.length) % rankedDragons.length];
      if (next) {
        state.spotlightDragonId = next.id;
        renderDragonSpotlight();
      }
    });

    document.getElementById("dragon-next-btn")?.addEventListener("click", () => {
      const idx = rankedDragons.findIndex((r) => r.id === state.spotlightDragonId);
      const next = rankedDragons[(idx + 1) % rankedDragons.length];
      if (next) {
        state.spotlightDragonId = next.id;
        renderDragonSpotlight();
      }
    });

    document.getElementById("dragon-fit-toggle")?.addEventListener("click", () => {
      const order = ["auto", "contain", "cover"];
      state.dragonFrameMode = order[(order.indexOf(state.dragonFrameMode) + 1) % order.length];
      renderDragonSpotlight();
    });

    document.getElementById("dragon-zoom-btn")?.addEventListener("click", () => {
      openLightbox(state.spotlightDragonId);
    });

    // A/B Compare slider & selects
    document.getElementById("compare-range")?.addEventListener("input", (e) => {
      const pct = Number(e.target.value);
      const clipA = document.getElementById("compare-clip-a");
      const div = document.getElementById("compare-divider");
      if (clipA) clipA.style.clipPath = `inset(0 ${100 - pct}% 0 0)`;
      if (div) div.style.left = `${pct}%`;
    });

    document.getElementById("compare-select-a")?.addEventListener("change", (e) => {
      state.compareIdA = e.target.value;
      renderDragonCompare();
    });

    document.getElementById("compare-select-b")?.addEventListener("change", (e) => {
      state.compareIdB = e.target.value;
      renderDragonCompare();
    });

    // Dragon tier & sort
    document.getElementById("dragon-tier-chips")?.addEventListener("click", (e) => {
      const chip = e.target.closest("[data-tier]");
      if (!chip) return;
      state.dragonTier = chip.dataset.tier;
      document.querySelectorAll("#dragon-tier-chips [data-tier]").forEach((c) => c.classList.toggle("active", c === chip));
      renderDragonGrid();
    });

    document.getElementById("dragon-sort")?.addEventListener("change", (e) => {
      state.dragonSort = e.target.value;
      renderDragonGrid();
    });

    // Song Deck Controls
    document.getElementById("deck-play-btn")?.addEventListener("click", () => togglePlayTrack());
    document.getElementById("deck-prev-btn")?.addEventListener("click", () => stepTrack(-1));
    document.getElementById("deck-next-btn")?.addEventListener("click", () => stepTrack(1));
    document.getElementById("mini-play-btn")?.addEventListener("click", () => togglePlayTrack());
    document.getElementById("mini-next-btn")?.addEventListener("click", () => stepTrack(1));
    document.getElementById("mini-close-btn")?.addEventListener("click", () => {
      audio.pause();
      audio.currentTime = 0;
      state.isPlaying = false;
      const mini = document.getElementById("mini-player");
      if (mini) mini.hidden = true;
      syncAudioUI();
    });

    document.getElementById("deck-volume")?.addEventListener("input", (e) => {
      audio.volume = Number(e.target.value);
    });

    document.getElementById("deck-waveform")?.addEventListener("click", (e) => {
      const rect = e.currentTarget.getBoundingClientRect();
      const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
      const rec = scoredSongs.find((r) => r.id === state.activeSongId);
      if (!rec || !rec.songEntry || !rec.songEntry.audio) return;
      if (!audio.src || audio.src !== rec.songEntry.audio) {
        audio.src = rec.songEntry.audio;
      }
      const seekTo = () => {
        const dur = Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : parseMmSs(rec.songEntry.duration) || 28;
        audio.currentTime = ratio * dur;
        updateWaveformProgress();
      };
      if (audio.readyState >= 1) seekTo();
      else audio.addEventListener("loadedmetadata", seekTo, { once: true });
      if (audio.paused) togglePlayTrack();
    });

    document.getElementById("song-sort")?.addEventListener("change", (e) => {
      state.songSort = e.target.value;
      renderSongListAndQueue();
    });

    // Halite Replay Browser Controls
    document.getElementById("halite-bot-filter")?.addEventListener("change", (e) => {
      state.haliteBotFilter = e.target.value;
      state.halitePage = 1;
      renderHaliteBrowserList();
    });

    document.getElementById("halite-sort-filter")?.addEventListener("change", (e) => {
      state.haliteSort = e.target.value;
      state.halitePage = 1;
      renderHaliteBrowserList();
    });

    document.querySelectorAll("[data-hlt-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.haliteModeFilter = btn.dataset.hltMode;
        state.halitePage = 1;
        document.querySelectorAll("[data-hlt-mode]").forEach((b) => b.classList.toggle("active", b === btn));
        renderHaliteBrowserList();
      });
    });

    document.getElementById("halite-search")?.addEventListener("input", (e) => {
      state.haliteSearch = e.target.value;
      state.halitePage = 1;
      renderHaliteBrowserList();
    });

    document.getElementById("halite-page-prev")?.addEventListener("click", () => {
      if (state.halitePage > 1) {
        state.halitePage--;
        renderHaliteBrowserList();
      }
    });

    document.getElementById("halite-page-next")?.addEventListener("click", () => {
      state.halitePage++;
      renderHaliteBrowserList();
    });

    document.getElementById("halite-random-btn")?.addEventListener("click", () => {
      const pool = getFilteredHaliteReplays();
      const arr = pool.length ? pool : HLT.replays || [];
      if (!arr.length) return;
      const pick = arr[Math.floor(Math.random() * arr.length)];
      mountMatch(pick.id);
    });

    // Original Host Site switcher button
    document.getElementById("switch-original-btn")?.addEventListener("click", () => {
      const origUrl = typeof DM.asset === "function" ? DM.asset("index.html") : "../../../index.html";
      switchWebsiteDesign("original", origUrl);
    });

    // Delegated clicks across dynamic cards, tables, modals
    document.addEventListener("click", (e) => {
      // Inline play in overall table
      const inlinePlay = e.target.closest("[data-inline-play]");
      if (inlinePlay) {
        e.stopPropagation();
        togglePlayTrack(inlinePlay.dataset.inlinePlay);
        return;
      }

      // Podium song tile
      const playSongTile = e.target.closest("[data-play-song]");
      if (playSongTile) {
        togglePlayTrack(playSongTile.dataset.playSong);
        return;
      }

      // Song list play trigger
      const songTrig = e.target.closest("[data-song-trigger]");
      if (songTrig) {
        togglePlayTrack(songTrig.dataset.songTrigger);
        return;
      }

      // Dossier play button
      const dossierPlay = e.target.closest("[data-dossier-play]");
      if (dossierPlay) {
        togglePlayTrack(dossierPlay.dataset.dossierPlay);
        return;
      }

      // Jump to dragon spotlight
      const jumpDragon = e.target.closest("[data-jump-dragon]");
      if (jumpDragon) {
        state.spotlightDragonId = jumpDragon.dataset.jumpDragon;
        setDragonMode("single");
        renderDragonSpotlight();
        document.getElementById("dragons")?.scrollIntoView({ behavior: "smooth" });
        return;
      }

      // Select dragon on stage
      const selDragon = e.target.closest("[data-select-dragon]");
      if (selDragon) {
        state.spotlightDragonId = selDragon.dataset.selectDragon;
        setDragonMode("single");
        renderDragonSpotlight();
        document.getElementById("dragon-stage-card")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
        return;
      }

      // Launch A/B compare from spotlight or card
      const launchComp = e.target.closest("[data-launch-compare]");
      if (launchComp) {
        state.compareIdA = launchComp.dataset.launchCompare;
        if (state.compareIdB === state.compareIdA && rankedDragons[1]) {
          state.compareIdB = rankedDragons[1].id === state.compareIdA ? rankedDragons[0].id : rankedDragons[1].id;
        }
        populateCompareSelects();
        setDragonMode("compare");
        return;
      }

      const compVs = e.target.closest("[data-compare-vs]");
      if (compVs) {
        state.compareIdA = state.spotlightDragonId;
        state.compareIdB = compVs.dataset.compareVs;
        if (state.compareIdA === state.compareIdB && rankedDragons[1]) {
          state.compareIdA = rankedDragons[0].id === state.compareIdB ? rankedDragons[1].id : rankedDragons[0].id;
        }
        populateCompareSelects();
        setDragonMode("compare");
        document.getElementById("dragon-stage-card")?.scrollIntoView({ behavior: "smooth" });
        return;
      }

      // Zoom dragon lightbox
      const zoomBtn = e.target.closest("[data-zoom-dragon]");
      if (zoomBtn) {
        openLightbox(zoomBtn.dataset.zoomDragon);
        return;
      }

      // Jump to Halite replay
      const jumpHlt = e.target.closest("[data-jump-halite]");
      if (jumpHlt) {
        document.getElementById("halite")?.scrollIntoView({ behavior: "smooth" });
        mountMatch(jumpHlt.dataset.jumpHalite);
        return;
      }

      const presetBtn = e.target.closest("[data-preset-match]");
      if (presetBtn) {
        mountMatch(presetBtn.dataset.presetMatch);
        return;
      }

      const matchItem = e.target.closest("[data-match-id]");
      if (matchItem) {
        mountMatch(matchItem.dataset.matchId);
        return;
      }

      // Filter Halite replays by bot from standings table or dossier
      const filterBot = e.target.closest("[data-filter-bot], [data-dossier-halite]");
      if (filterBot) {
        const botId = filterBot.dataset.filterBot || filterBot.dataset.dossierHalite;
        document.getElementById("dossier-modal").hidden = true;
        state.haliteBotFilter = botId;
        state.halitePage = 1;
        const botSel = document.getElementById("halite-bot-filter");
        if (botSel) botSel.value = botId;
        renderHaliteBrowserList();
        const bestMatch =
          (HLT.replays || []).find((m) => m.winner === botId) ||
          (HLT.replays || []).find((m) => (m.players || []).some((p) => p.bot_id === botId));
        if (bestMatch) mountMatch(bestMatch.id);
        document.getElementById("halite")?.scrollIntoView({ behavior: "smooth" });
        return;
      }

      // Switch live website design
      const swBtn = e.target.closest("[data-switch-site]");
      if (swBtn) {
        switchWebsiteDesign(swBtn.dataset.switchSite, swBtn.dataset.siteUrl);
        return;
      }

      // Open Model Dossier from button or overall table row
      const dossierBtn = e.target.closest("[data-open-dossier]");
      if (dossierBtn) {
        openDossier(dossierBtn.dataset.openDossier);
        return;
      }
      const dossierRow = e.target.closest("[data-row-dossier]");
      if (dossierRow) {
        openDossier(dossierRow.dataset.rowDossier);
      }
    });

    // Modal close & keyboard controls
    const lbModal = document.getElementById("lightbox-modal");
    const dosModal = document.getElementById("dossier-modal");

    document.getElementById("lightbox-close")?.addEventListener("click", () => {
      if (lbModal) lbModal.hidden = true;
      state.lightboxId = null;
    });
    document.getElementById("lightbox-prev")?.addEventListener("click", () => stepLightbox(-1));
    document.getElementById("lightbox-next")?.addEventListener("click", () => stepLightbox(1));
    document.getElementById("dossier-close")?.addEventListener("click", () => {
      if (dosModal) dosModal.hidden = true;
    });

    [lbModal, dosModal].forEach((m) => {
      m?.addEventListener("click", (e) => {
        if (e.target === m) {
          m.hidden = true;
          state.lightboxId = null;
        }
      });
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        if (lbModal && !lbModal.hidden) {
          lbModal.hidden = true;
          state.lightboxId = null;
        }
        if (dosModal && !dosModal.hidden) {
          dosModal.hidden = true;
        }
      } else if (lbModal && !lbModal.hidden) {
        if (e.key === "ArrowLeft") stepLightbox(-1);
        if (e.key === "ArrowRight") stepLightbox(1);
      }
    });

    // Active section scrollspy for top nav
    const sections = ["leaderboard", "dragons", "songs", "halite", "websites", "boycot-anthropic"]
      .map((id) => document.getElementById(id))
      .filter(Boolean);

    if ("IntersectionObserver" in window && sections.length) {
      const obs = new IntersectionObserver(
        (entries) => {
          for (const entry of entries) {
            if (entry.isIntersecting) {
              const id = entry.target.id;
              document.querySelectorAll(".nav-pill[data-nav]").forEach((a) => {
                a.classList.toggle("active", a.dataset.nav === id);
              });
            }
          }
        },
        { rootMargin: "-25% 0px -60% 0px", threshold: 0 }
      );
      sections.forEach((sec) => obs.observe(sec));
    }
  }

  // ==========================================================================
  // BOOTSTRAP
  // ==========================================================================
  function init() {
    syncBranding();
    updateNavCounts();
    renderHero();

    renderOverallPillsAndLabs();
    renderOverallTable();
    renderScatterPlot();

    populateCompareSelects();
    renderDragonSpotlight();
    renderDragonGrid();

    renderDeckMetadata();
    renderSongListAndQueue();

    initHaliteControls();
    renderHaliteBrowserList();
    renderHaliteStandings();
    mountMatch(state.haliteMatchId);

    renderWebsitesSection();
    renderBoycottArchive();
    bindEvents();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
