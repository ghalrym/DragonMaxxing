(function () {
  "use strict";

  const D = window.DRAGONMAXING_DATA || {};
  const H = window.HALITE2_DATA || { leaderboard: [], replays: [] };
  const models = Array.isArray(D.models) ? D.models : [];
  const songs = D.songs || {};
  const websites = D.websites || {};
  const logos = D.logos || {};
  const boycotted = new Set(D.boycottedIds || []);
  const branding = D.branding || {};

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const esc = (v) => String(v == null ? "" : v)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");

  const LAB_NAMES = {
    openai: "OpenAI", anthropic: "Anthropic", google: "Google", amazon: "Amazon",
    qwen: "Qwen", xai: "xAI", moonshot: "Moonshot AI", zhipu: "Zhipu",
    mistral: "Mistral", strata: "Strata", meta: "Meta", human: "Human", halite: "Baseline"
  };
  const labName = (lab) => LAB_NAMES[lab] || (lab ? lab.toUpperCase() : "INDEPENDENT");
  const logoHtml = (lab, cls = "lab-logo") => logos[lab]
    ? `<span class="${cls}" aria-hidden="true">${logos[lab]}</span>` : "";
  const fmtScore = (n) => (typeof n === "number" && isFinite(n)) ? String(Number(n.toFixed(2))) : "—";
  const fmtTime = (sec) => {
    if (!isFinite(sec) || sec < 0) return "0:00";
    const s = Math.floor(sec);
    return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
  };
  const gaugeHtml = (score) => {
    const pct = score == null ? 0 : Math.max(0, Math.min(100, score * 10));
    return `<div class="mini-gauge"><i style="width:${pct}%"></i></div>`;
  };
  const scorePill = (score) => score == null
    ? `<span class="score-none">—</span>`
    : `<span class="score-pill ${score >= 8 ? "high" : ""}">${fmtScore(score)}</span>`;

  const ICON_PLAY = '<svg viewBox="0 0 24 24" width="15" height="15" fill="currentColor" aria-hidden="true"><path d="M8 5.5v13l11-6.5z"/></svg>';
  const ICON_PLAY_SM = '<svg viewBox="0 0 24 24" width="12" height="12" fill="currentColor" aria-hidden="true"><path d="M8 5.5v13l11-6.5z"/></svg>';
  const ICON_PAUSE = '<svg viewBox="0 0 24 24" width="15" height="15" fill="currentColor" aria-hidden="true"><path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z"/></svg>';
  const ICON_PAUSE_LG = '<svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor" aria-hidden="true"><path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z"/></svg>';
  const ICON_PLAY_LG = '<svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor" aria-hidden="true"><path d="M8 5.5v13l11-6.5z"/></svg>';

  function parseTimeSeconds(t) {
    if (!t || typeof t !== "string") return Infinity;
    if (t.indexOf("h") !== -1) {
      const h = parseFloat(t) || 1;
      return h * 3600;
    }
    const m = t.match(/(\d+)\s*m/);
    const s = t.match(/(\d+)\s*s/);
    if (m || s) return (m ? Number(m[1]) * 60 : 0) + (s ? Number(s[1]) : 0);
    const n = parseFloat(t);
    return isNaN(n) ? Infinity : n;
  }

  const modelsById = new Map(models.map((m) => [m.id, m]));
  const extraBotLab = {};
  (D.haliteExtraBots || []).forEach((b) => { extraBotLab[b.id] = b.lab; });
  function labForBot(id) {
    if (modelsById.has(id)) return modelsById.get(id).lab;
    if (extraBotLab[id]) return extraBotLab[id];
    if (id && id.startsWith("human-")) return "human";
    if (id === "starter-bot") return "halite";
    return "openai";
  }

  function getScores(m) {
    const dScore = (m && m.status === "scored" && typeof m.score === "number") ? m.score : null;
    const s = songs[m.id];
    const sScore = (s && s.status === "scored" && typeof s.score === "number") ? s.score : null;
    const w = websites[m.id];
    const wScore = (w && w.status === "scored" && typeof w.score === "number") ? w.score : null;
    return { dScore, sScore, wScore };
  }

  const activeModels = models.filter((m) => !boycotted.has(m.id));
  const overallEntries = activeModels.map((m) => {
    const sc = getScores(m);
    const vals = [sc.dScore, sc.sScore, sc.wScore].filter((v) => v !== null);
    const overall = vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : null;
    return { model: m, ...sc, overall, events: vals.length };
  });
  overallEntries.sort((a, b) => (b.overall ?? -1) - (a.overall ?? -1) || (b.dScore ?? -1) - (a.dScore ?? -1));
  overallEntries.forEach((e, i) => { e.overallRank = i + 1; });

  const entryById = new Map(overallEntries.map((e) => [e.model.id, e]));
  const activeDragons = overallEntries
    .map((e) => e.model)
    .filter((m) => m.status === "scored" && typeof m.score === "number");
  const dragonsByScore = activeDragons.slice().sort((a, b) => b.score - a.score || a.name.localeCompare(b.name));
  const dragonScoreRank = new Map(dragonsByScore.map((m, i) => [m.id, i + 1]));

  const hltByBot = new Map((H.leaderboard || []).map((r) => [r.id, r]));

  let toastTimer = null;
  function toast(msg) {
    const t = $("#toast");
    t.textContent = msg;
    t.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove("show"), 2800);
  }

  /* ---------------- Hero & Branding ---------------- */
  $("#brand-mark").src = branding.favicon || $("#brand-mark").src;
  $("#platter-emblem").src = branding.favicon || $("#platter-emblem").src;
  $("#footer-logo").src = branding.logo || $("#footer-logo").src;
  $("#footer-tagline").textContent = branding.tagline || "";
  $("#footer-meta").innerHTML =
    `EMBER ATLAS · KIMI-K3.2-FLASH EDITION<br>HALITE SNAPSHOT: ${esc(H.updated_at || "—")}<br>` +
    `BOYCOTTED IDS EXCLUDED FROM ACTIVE RANKINGS`;

  const topDragons = dragonsByScore.slice(0, 6);
  let heroIdx = 0;
  let heroLayerA = true;
  const bgA = $("#hero-bg-a"), bgB = $("#hero-bg-b");

  function setHeroDragon(idx) {
    if (!topDragons.length) return;
    heroIdx = (idx + topDragons.length) % topDragons.length;
    const m = topDragons[heroIdx];
    const showImg = heroLayerA ? bgB : bgA;
    const hideImg = heroLayerA ? bgA : bgB;
    showImg.src = m.img;
    showImg.alt = m.dragon;
    const swap = () => {
      showImg.classList.add("active");
      hideImg.classList.remove("active");
      heroLayerA = !heroLayerA;
    };
    if (showImg.complete && showImg.naturalWidth) swap();
    else showImg.onload = swap;
    $("#hero-specimen-controls").innerHTML = `
      <span>BACKDROP SPECIMEN ${heroIdx + 1}/${topDragons.length} · <b style="color:var(--bone)">${esc(m.dragon)}</b> (${fmtScore(m.score)})</span>
      <span style="display:flex;gap:6px">
        <button type="button" class="spec-btn" id="hero-spec-prev" aria-label="Previous hero dragon">←</button>
        <button type="button" class="spec-btn" id="hero-spec-next" aria-label="Next hero dragon">→</button>
      </span>`;
    $("#hero-spec-prev").onclick = () => setHeroDragon(heroIdx - 1);
    $("#hero-spec-next").onclick = () => setHeroDragon(heroIdx + 1);
  }
  if (topDragons.length) {
    bgA.src = topDragons[0].img;
    bgA.alt = topDragons[0].dragon;
    setHeroDragon(0);
  }

  const champ = overallEntries[0];
  if (champ) {
    const m = champ.model;
    $("#champion-card").innerHTML = `
      <div class="champ-top mono"><span>REIGNING CHAMPION · OVERALL #1</span><span class="champ-score">${champ.overall.toFixed(2)}</span></div>
      <div class="champ-main">
        <img class="champ-thumb" src="${esc(m.img)}" alt="${esc(m.dragon)}">
        <div>
          <h3 class="champ-name">${esc(m.name)}</h3>
          <div class="champ-lab">${logoHtml(m.lab)}<span>${esc(labName(m.lab))}</span></div>
        </div>
      </div>
      <div class="champ-breakdown">
        <div><span class="champ-cell-label">DRAGON</span><span class="champ-cell-val">${fmtScore(champ.dScore)}</span></div>
        <div><span class="champ-cell-label">SONG</span><span class="champ-cell-val">${fmtScore(champ.sScore)}</span></div>
        <div><span class="champ-cell-label">WEBSITE</span><span class="champ-cell-val">${fmtScore(champ.wScore)}</span></div>
      </div>
      <div class="champ-foot">
        <span class="mono" style="font-size:11px;color:var(--muted)">AVERAGED OVER ${champ.events}/3 EVENTS</span>
        <button type="button" class="champ-link" id="champ-dossier-btn">OPEN DOSSIER →</button>
      </div>`;
    $("#champ-dossier-btn").addEventListener("click", () => {
      expandDossier(m.id, true);
      $("#overall").scrollIntoView({ behavior: "smooth" });
    });
  }

  const scoredSongCount = Object.keys(songs).filter((k) => !boycotted.has(k) && songs[k].audio).length;
  const siteCount = Object.keys(websites).length;
  $("#hero-stats").innerHTML = `
    <div><span class="hero-stat-val">${overallEntries.length}</span><span class="hero-stat-label">ACTIVE MODELS RANKED</span></div>
    <div><span class="hero-stat-val">${activeDragons.length}</span><span class="hero-stat-label">DRAGONS FORGED</span></div>
    <div><span class="hero-stat-val">${scoredSongCount}</span><span class="hero-stat-label">SONGS PRESSED</span></div>
    <div><span class="hero-stat-val">${(H.total_matches || (H.replays || []).length).toLocaleString()}</span><span class="hero-stat-label">HALITE II BATTLES</span></div>`;
  $("#hero-date").textContent = `HALITE UPDATED ${esc((H.updated_at || "").slice(0, 10) || "2026")}`;

  // Marquee
  const marqueeItems = dragonsByScore.slice(0, 8).map((m, i) =>
    `<span><b>#${i + 1} ${esc(m.dragon.toUpperCase())}</b> ${esc(m.name)} · ${fmtScore(m.score)}/10</span>`
  ).join("");
  $("#marquee-track").innerHTML = marqueeItems + marqueeItems;

  /* ---------------- 01 Overall Leaderboard ---------------- */
  let overallSort = "overall";
  let overallLab = "all";
  let overallSearch = "";
  let expandedRowId = null;

  const labFilterEl = $("#overall-lab-filter");
  const labsPresent = Array.from(new Set(activeModels.map((m) => m.lab))).sort((a, b) => labName(a).localeCompare(labName(b)));
  labsPresent.forEach((lab) => {
    const o = document.createElement("option");
    o.value = lab;
    o.textContent = labName(lab);
    labFilterEl.appendChild(o);
  });

  $$("#overall-toolbar [data-sort]").forEach((btn) => {
    btn.addEventListener("click", () => {
      overallSort = btn.dataset.sort;
      $$("#overall-toolbar [data-sort]").forEach((b) => b.classList.toggle("active", b === btn));
      renderOverallTable();
    });
  });
  labFilterEl.addEventListener("change", () => { overallLab = labFilterEl.value; renderOverallTable(); });
  $("#overall-search").addEventListener("input", (e) => { overallSearch = e.target.value.trim().toLowerCase(); renderOverallTable(); });

  function renderPodium() {
    const top3 = overallEntries.slice(0, 3);
    $("#podium").innerHTML = top3.map((e, i) => `
      <button type="button" class="podium-card ${i === 0 ? "first" : ""}" data-podium-id="${esc(e.model.id)}">
        <span class="podium-ghost-num">0${i + 1}</span>
        <span class="podium-rank">OVERALL RANK 0${i + 1}</span>
        <div class="podium-identity">
          <img class="podium-thumb" src="${esc(e.model.img)}" alt="${esc(e.model.dragon)}" loading="lazy">
          <div>
            <h3 class="podium-name">${esc(e.model.name)}</h3>
            <div class="podium-lab">${logoHtml(e.model.lab)}<span>${esc(labName(e.model.lab))}</span></div>
          </div>
        </div>
        <div>
          <div class="podium-score-row">
            <span class="podium-score">${e.overall != null ? e.overall.toFixed(2) : "—"}<small>/10</small></span>
            <span class="podium-ev">${e.events}/3 events</span>
          </div>
          <div class="podium-bars">
            <div>${gaugeHtml(e.dScore)}<div class="podium-bar-label"><span>DRG</span><span>${fmtScore(e.dScore)}</span></div></div>
            <div>${gaugeHtml(e.sScore)}<div class="podium-bar-label"><span>SNG</span><span>${fmtScore(e.sScore)}</span></div></div>
            <div>${gaugeHtml(e.wScore)}<div class="podium-bar-label"><span>WEB</span><span>${fmtScore(e.wScore)}</span></div></div>
          </div>
        </div>
      </button>`).join("");
    $$("#podium [data-podium-id]").forEach((el) => {
      el.addEventListener("click", () => {
        expandDossier(el.dataset.podiumId, true);
        $("#overall").scrollIntoView({ behavior: "smooth" });
      });
    });
  }

  function renderOverallTable() {
    const key = overallSort === "dragon" ? "dScore" : overallSort === "song" ? "sScore" : overallSort === "website" ? "wScore" : "overall";
    let list = overallEntries.filter((e) => {
      if (overallLab !== "all" && e.model.lab !== overallLab) return false;
      if (overallSearch) {
        const hay = (e.model.name + " " + labName(e.model.lab) + " " + e.model.dragon).toLowerCase();
        if (!hay.includes(overallSearch)) return false;
      }
      return true;
    });
    list = list.slice().sort((a, b) => (b[key] ?? -999) - (a[key] ?? -999) || (b.overall ?? 0) - (a.overall ?? 0));

    const tbody = $("#overall-tbody");
    $("#overall-empty").hidden = list.length > 0;
    tbody.innerHTML = list.map((e, idx) => {
      const isOpen = expandedRowId === e.model.id;
      return `
      <tr class="lb-row ${isOpen ? "expanded" : ""}" data-row-id="${esc(e.model.id)}" tabindex="0" aria-expanded="${isOpen}">
        <td><span class="rk-badge ${idx < 3 ? "top" : ""}">${String(idx + 1).padStart(2, "0")}</span></td>
        <td>
          <div class="m-cell">
            <span class="m-logo">${logoHtml(e.model.lab)}</span>
            <div>
              <div class="m-name">${esc(e.model.name)}</div>
              <div class="m-lab-sub">${esc(labName(e.model.lab))} · ${esc(e.model.dragon)}</div>
            </div>
          </div>
        </td>
        <td class="comp-cell"><span class="comp-score">${e.overall != null ? e.overall.toFixed(2) : "—"}</span>${gaugeHtml(e.overall)}</td>
        <td class="num">${scorePill(e.dScore)}</td>
        <td class="num">${scorePill(e.sScore)}</td>
        <td class="num">${scorePill(e.wScore)}</td>
        <td class="num hide-sm"><span class="ev-count">${e.events}/3</span></td>
        <td class="th-chevron"><span class="row-chev">›</span></td>
      </tr>
      ${isOpen ? `<tr class="dossier-row"><td colspan="8">${dossierHtml(e)}</td></tr>` : ""}`;
    }).join("");

    $$(".lb-row", tbody).forEach((tr) => {
      const toggle = () => toggleDossier(tr.dataset.rowId);
      tr.addEventListener("click", (ev) => {
        if (ev.target.closest("button, a, input")) return;
        toggle();
      });
      tr.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); toggle(); }
      });
    });
    bindDossierActions(tbody);
  }

  function dossierHtml(e) {
    const m = e.model;
    const s = songs[m.id];
    const w = websites[m.id];
    const hlt = hltByBot.get(m.id);
    return `<div class="dossier">
      <div class="dossier-card">
        <div class="dossier-card-head"><span>3D DRAGON · ${fmtScore(e.dScore)}</span><span>${esc(m.time || "")}</span></div>
        <img class="dossier-thumb" src="${esc(m.img)}" alt="${esc(m.dragon)}" loading="lazy">
        <div class="dossier-title">${esc(m.dragon)}</div>
        <div class="dossier-actions">
          ${e.dScore != null ? `<button type="button" class="btn btn-small btn-ghost" data-jump-dragon="${esc(m.id)}">Open on stage ↗</button>` : `<span class="dossier-meta">Not entered</span>`}
        </div>
      </div>
      <div class="dossier-card">
        <div class="dossier-card-head"><span>30s SONG · ${s ? fmtScore(e.sScore) : "—"}</span><span>${s ? esc(s.duration) : ""}</span></div>
        <div class="dossier-title">${s ? esc(s.title) : "In the roost — uncomposed"}</div>
        <div class="dossier-meta">${s ? esc(s.summary) : "This model has not yet submitted a SCAMP miniature."}</div>
        <div class="dossier-actions">
          ${s && s.audio ? `<button type="button" class="btn btn-small btn-verm" data-play-song="${esc(m.id)}">${ICON_PLAY_SM} Play miniature</button>` : `<span class="dossier-meta">${s && s.status === "scored" ? "DNF · no audio" : "Queued"}</span>`}
        </div>
      </div>
      <div class="dossier-card">
        <div class="dossier-card-head"><span>WEBSITE · ${w ? fmtScore(e.wScore) : "—"}</span><span>${w && w.time ? esc(w.time) : ""}</span></div>
        ${w && w.preview ? `<img class="dossier-thumb" src="${esc(w.preview)}" alt="${esc(w.title)}" loading="lazy">` : `<div class="dossier-thumb" style="display:flex;align-items:center;justify-content:center;color:var(--dim);font-family:var(--mono);font-size:11px">NO SITE SUBMITTED</div>`}
        <div class="dossier-title">${w ? esc(w.title) : "Not yet in the Hall of Mirrors"}</div>
        <div class="dossier-actions">
          ${w && w.url && w.status !== "generate" ? `<button type="button" class="btn btn-small btn-verm" data-visit-site="${esc(m.id)}">Switch to this site ↗</button>` : `<span class="dossier-meta">Awaiting design</span>`}
        </div>
      </div>
      <div class="dossier-links-bar">
        <span class="dossier-halite">HALITE II TRUESKILL: ${hlt ? `<b>${esc(hlt.bot_name)}</b> · ${hlt.rank_score.toFixed(2)} rating · ${hlt.win_rate}% win rate (${hlt.games} games)` : "No rated Halite bot in this snapshot"}</span>
        <button type="button" class="btn btn-small btn-ghost" data-open-modal-dossier="${esc(m.id)}">Open detail plate</button>
      </div>
    </div>`;
  }

  function toggleDossier(id) {
    expandedRowId = expandedRowId === id ? null : id;
    renderOverallTable();
  }
  function expandDossier(id, force) {
    expandedRowId = force ? id : (expandedRowId === id ? null : id);
    if (overallLab !== "all" || overallSearch || overallSort !== "overall") {
      overallLab = "all"; overallSearch = ""; overallSort = "overall";
      labFilterEl.value = "all"; $("#overall-search").value = "";
      $$("#overall-toolbar [data-sort]").forEach((b) => b.classList.toggle("active", b.dataset.sort === "overall"));
    }
    renderOverallTable();
  }

  function bindDossierActions(root) {
    $$("[data-jump-dragon]", root).forEach((b) => b.addEventListener("click", (ev) => {
      ev.stopPropagation();
      jumpToDragon(b.dataset.jumpDragon);
    }));
    $$("[data-play-song]", root).forEach((b) => b.addEventListener("click", (ev) => {
      ev.stopPropagation();
      playTrack(b.dataset.playSong, true);
      $("#songs").scrollIntoView({ behavior: "smooth" });
    }));
    $$("[data-visit-site]", root).forEach((b) => b.addEventListener("click", (ev) => {
      ev.stopPropagation();
      const id = b.dataset.visitSite;
      switchSite(id, websites[id].url);
    }));
    $$("[data-open-modal-dossier]", root).forEach((b) => b.addEventListener("click", (ev) => {
      ev.stopPropagation();
      openDossierModal(b.dataset.openModalDossier);
    }));
  }

  function openDossierModal(id) {
    const e = entryById.get(id);
    if (!e) return;
    openModal(`<div class="dossier-modal-wrap" style="padding:28px 28px 24px">
      <div class="mono" style="color:var(--verm);font-size:11px;letter-spacing:0.15em;margin-bottom:10px">MODEL DOSSIER · COMPOSITE ${e.overall != null ? e.overall.toFixed(2) : "—"} (${e.events}/3 EVENTS)</div>
      <div style="display:flex;align-items:center;gap:10px;margin-bottom:18px">${logoHtml(e.model.lab)}<h3 style="margin:0;font-size:28px;letter-spacing:-0.03em">${esc(e.model.name)}</h3><span class="mono" style="color:var(--muted);font-size:12px">${esc(labName(e.model.lab))}</span></div>
      ${dossierHtml(e)}
    </div>`);
    bindDossierActions($("#modal-body"));
  }

  /* Constellation scatter (Dragon x Song) */
  function renderConstellation() {
    const pts = overallEntries.filter((e) => e.dScore != null && e.sScore != null);
    const W = 650, Hh = 320, L = 44, R = 22, T = 26, B = 38;
    const pw = W - L - R, ph = Hh - T - B;
    const sx = (v) => L + (v / 10) * pw;
    const sy = (v) => T + ph - (v / 10) * ph;
    const gridVals = [0, 2.5, 5, 7.5, 10];
    let svg = `<svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Dragon score versus Song score scatter plot">`;
    gridVals.forEach((v) => {
      svg += `<line x1="${sx(v)}" y1="${T}" x2="${sx(v)}" y2="${T + ph}" stroke="rgba(243,241,236,0.08)" stroke-width="1"/>`;
      svg += `<line x1="${L}" y1="${sy(v)}" x2="${L + pw}" y2="${sy(v)}" stroke="rgba(243,241,236,0.08)" stroke-width="1"/>`;
      svg += `<text x="${L - 9}" y="${sy(v) + 3.5}" text-anchor="end" fill="#6e675d" font-size="9.5" font-family="monospace">${v}</text>`;
      svg += `<text x="${sx(v)}" y="${T + ph + 16}" text-anchor="middle" fill="#6e675d" font-size="9.5" font-family="monospace">${v}</text>`;
    });
    svg += `<line x1="${sx(0)}" y1="${sy(0)}" x2="${sx(10)}" y2="${sy(10)}" stroke="rgba(255,74,28,0.18)" stroke-dasharray="4 5"/>`;
    svg += `<text x="${L + pw}" y="${T + ph + 32}" text-anchor="end" fill="#9c9488" font-size="10" font-family="monospace">3D DRAGON SCORE →</text>`;
    svg += `<text x="${L - 34}" y="${T - 10}" fill="#9c9488" font-size="10" font-family="monospace">SONG ↑</text>`;
    svg += `<text x="${L + 6}" y="${sy(9.75)}" fill="rgba(255,74,28,0.5)" font-size="9.5" font-family="monospace" text-anchor="start">POLYMATH CORNER</text>`;

    const sorted = pts.slice().sort((a, b) => b.overall - a.overall);
    let pointsSvg = "";
    const placedBoxes = [{ x1: L, x2: L + 112, y1: sy(9.75) - 12, y2: sy(9.75) + 5 }];
    const labelCandidates = [];
    sorted.forEach((e) => {
      const r = 4.5 + (e.overall || 0) * 0.32;
      const cx = sx(e.dScore), cy = sy(e.sScore);
      const shortName = e.model.name.replace(/^Claude /, "").replace(/^Gemini /, "Gem-").replace(/^GPT-/, "");
      pointsSvg += `<g data-cid="${esc(e.model.id)}" class="c-point" style="cursor:pointer">
        <title>${esc(e.model.name)} — Dragon ${fmtScore(e.dScore)}, Song ${fmtScore(e.sScore)}, Composite ${e.overall.toFixed(2)}</title>
        <circle cx="${cx}" cy="${cy}" r="${(r + 4).toFixed(1)}" fill="transparent"/>
        <circle cx="${cx}" cy="${cy}" r="${r.toFixed(1)}" fill="${e.wScore != null ? "rgba(255,74,28,0.72)" : "rgba(243,241,236,0.24)"}" stroke="${e.wScore != null ? "#ff4a1c" : "#cfc9bf"}" stroke-width="1.2"/>
      </g>`;
      if (e.dScore >= 8.4 || e.sScore >= 8.4) labelCandidates.push({ cx, cy, text: shortName, r });
    });
    labelCandidates.forEach((c) => {
      const anchor = c.cx > L + pw - 115 ? "end" : "start";
      const tx = anchor === "end" ? c.cx - (c.r + 5) : c.cx + (c.r + 5);
      const w = c.text.length * 5.6;
      const box = anchor === "end"
        ? { x1: tx - w, x2: tx + 2, y1: c.cy - 8, y2: c.cy + 6 }
        : { x1: tx - 2, x2: tx + w, y1: c.cy - 8, y2: c.cy + 6 };
      const hit = placedBoxes.some((b) => !(box.x2 < b.x1 || box.x1 > b.x2 || box.y2 < b.y1 || box.y1 > b.y2));
      if (!hit) {
        placedBoxes.push(box);
        svg += `<text x="${tx}" y="${c.cy + 3}" text-anchor="${anchor}" fill="#cfc9bf" font-size="9" font-family="monospace" pointer-events="none">${esc(c.text)}</text>`;
      }
    });
    svg += pointsSvg + `</svg>`;
    const wrap = $("#constellation-wrap");
    wrap.innerHTML = svg + `<div class="mono" style="display:flex;gap:18px;flex-wrap:wrap;padding:0 6px 8px;font-size:9.5px;color:var(--dim)"><span><i style="display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--verm);margin-right:6px"></i>HAS WEBSITE ENTRY</span><span><i style="display:inline-block;width:8px;height:8px;border-radius:50%;background:rgba(243,241,236,0.35);margin-right:6px"></i>DRAGON + SONG ONLY</span><span>${pts.length} DUAL-SCORED MODELS</span></div>`;
    $$("[data-cid]", wrap).forEach((g) => {
      g.addEventListener("click", () => openDossierModal(g.dataset.cid));
    });
  }

  /* Records */
  function renderRecords() {
    const dragonTop = dragonsByScore[0];
    const fastest = activeDragons.slice().sort((a, b) => parseTimeSeconds(a.time) - parseTimeSeconds(b.time))[0];
    const songTop = Object.entries(songs)
      .filter(([id, s]) => !boycotted.has(id) && s.status === "scored" && s.audio)
      .map(([id, s]) => ({ m: modelsById.get(id), s }))
      .sort((a, b) => b.s.score - a.s.score)[0];
    const hltTop = H.leaderboard && H.leaderboard[0];
    const items = [];
    if (dragonTop) items.push({
      k: "BESTIARY APEX", t: dragonTop.dragon, sub: `${dragonTop.name} · judged highest form`, v: fmtScore(dragonTop.score)
    });
    if (fastest) items.push({
      k: "FASTEST FORGE", t: fastest.dragon, sub: `${fastest.name} · Blender CLI end-to-end`, v: esc(fastest.time)
    });
    if (songTop) items.push({
      k: "PHONOGRAPH RECORD", t: songTop.s.title, sub: `${songTop.m ? songTop.m.name : ""} · highest composition score`, v: fmtScore(songTop.s.score)
    });
    if (hltTop) items.push({
      k: "ORBITAL SOVEREIGN", t: hltTop.bot_name + " · " + (hltTop.id === "human-fakepsyho" ? "Human #2 World" : hltTop.id), sub: `${hltTop.win_rate}% win rate over ${hltTop.games} matches · TrueSkill`, v: hltTop.rank_score.toFixed(1)
    });
    $("#records-list").innerHTML = items.map((r) => `
      <div class="record-item">
        <div><span class="record-kicker">${esc(r.k)}</span><span class="record-title">${esc(r.t)}</span><span class="record-sub">${esc(r.sub)}</span></div>
        <span class="record-val">${r.v}</span>
      </div>`).join("");
  }

  /* ---------------- 02 Bestiary ---------------- */
  let dragonSortMode = "score";
  let selectedDragonId = dragonsByScore[0] ? dragonsByScore[0].id : null;
  let dragonOrder = dragonsByScore.slice();

  function computeDragonOrder() {
    dragonOrder = activeDragons.slice().sort((a, b) => {
      if (dragonSortMode === "time") return parseTimeSeconds(a.time) - parseTimeSeconds(b.time) || b.score - a.score;
      return b.score - a.score || parseTimeSeconds(a.time) - parseTimeSeconds(b.time);
    });
  }

  $$("[data-dragonsort]").forEach((btn) => {
    btn.addEventListener("click", () => {
      dragonSortMode = btn.dataset.dragonsort;
      $$("[data-dragonsort]").forEach((b) => b.classList.toggle("active", b === btn));
      computeDragonOrder();
      renderDragonStage();
      renderDragonRegistry();
    });
  });

  function renderDragonStage() {
    const m = modelsById.get(selectedDragonId) || dragonOrder[0];
    if (!m) return;
    selectedDragonId = m.id;
    const rk = dragonScoreRank.get(m.id);
    $("#stage-specimen-tag").textContent = `NO. ${String(rk).padStart(2, "0")} · RANK #${rk}/${activeDragons.length}`;
    $("#stage-framing-tag").textContent = m.fit ? `FIT · ${m.fit.toUpperCase()}` : "BLENDER RENDER · /10";
    const amb = $("#stage-ambient"), img = $("#stage-img");
    amb.src = m.img;
    img.src = m.img;
    img.alt = `${m.dragon} by ${m.name}`;
    $("#stage-score-plate").innerHTML = `<span class="s-num">${fmtScore(m.score)}</span><span class="s-sub">OUT OF 10</span>`;
    $("#dragon-caption").innerHTML = `
      <div class="cap-rank-line"><span>SCORE RANK #${rk} OF ${activeDragons.length}</span><span>JUDGED ${esc(m.date || "")}</span></div>
      <h3 class="cap-title">${esc(m.dragon)}</h3>
      <div class="cap-model">${logoHtml(m.lab)}<span>${esc(m.name)}</span><span class="mono" style="color:var(--dim);font-size:11px">(${esc(labName(m.lab))})</span></div>
      <p class="cap-summary">${esc(m.summary)}</p>
      <div class="cap-telemetry">
        <div><span class="cap-tel-label">BUILD TIME</span><span class="cap-tel-val">${esc(m.time || "—")}</span></div>
        <div><span class="cap-tel-label">SCORE</span><span class="cap-tel-val" style="color:var(--verm)">${fmtScore(m.score)} / 10</span></div>
        <div><span class="cap-tel-label">LABORATORY</span><span class="cap-tel-val">${esc(labName(m.lab))}</span></div>
        <div><span class="cap-tel-label">RANK</span><span class="cap-tel-val">#${rk} / ${activeDragons.length}</span></div>
      </div>`;
  }

  function renderDragonRegistry() {
    $("#dragon-count-label").textContent = `${dragonOrder.length} SPECIMENS`;
    $("#dragon-registry").innerHTML = dragonOrder.map((m, i) => `
      <button type="button" class="reg-row ${m.id === selectedDragonId ? "active" : ""}" data-did="${esc(m.id)}">
        <span class="reg-rk">${String(i + 1).padStart(2, "0")}</span>
        <img class="reg-thumb" src="${esc(m.img)}" alt="" loading="lazy">
        <span>
          <span class="reg-title">${esc(m.dragon)}</span>
          <span class="reg-sub">${esc(m.name)} · ${esc(m.time || "")}</span>
        </span>
        <span class="reg-score">${fmtScore(m.score)}</span>
      </button>`).join("");
    $$("#dragon-registry [data-did]").forEach((row) => {
      row.addEventListener("click", () => selectDragon(row.dataset.did, true));
    });
  }

  function selectDragon(id, scrollStage) {
    selectedDragonId = id;
    renderDragonStage();
    $$("#dragon-registry .reg-row").forEach((r) => r.classList.toggle("active", r.dataset.did === id));
    if (scrollStage && window.innerWidth < 1020) {
      $("#dragon-stage-frame").scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }

  function stepDragon(dir) {
    const idx = dragonOrder.findIndex((m) => m.id === selectedDragonId);
    const next = dragonOrder[(idx + dir + dragonOrder.length) % dragonOrder.length];
    if (next) selectDragon(next.id, false);
  }
  function jumpToDragon(id) {
    if (!modelsById.has(id)) return;
    selectDragon(id, false);
    const row = $(`#dragon-registry .reg-row[data-did="${CSS.escape(id)}"]`);
    if (row) row.scrollIntoView({ block: "nearest" });
    $("#dragons").scrollIntoView({ behavior: "smooth" });
  }

  $("#dragon-prev").addEventListener("click", () => stepDragon(-1));
  $("#dragon-next").addEventListener("click", () => stepDragon(1));

  function openDragonLightbox() {
    const m = modelsById.get(selectedDragonId);
    if (!m) return;
    openModal(`
      <img class="lightbox-img" src="${esc(m.img)}" alt="${esc(m.dragon)}">
      <div class="lightbox-foot">
        <div>
          <h3>${esc(m.dragon)} <span style="color:var(--verm);font-family:var(--mono);margin-left:8px">${fmtScore(m.score)}/10</span></h3>
          <p>${esc(m.name)} · ${esc(labName(m.lab))} · Build ${esc(m.time || "—")} · ${esc(m.summary)}</p>
        </div>
        <div class="lightbox-actions">
          <button type="button" class="btn btn-small btn-ghost" id="lb-prev">← Prev</button>
          <button type="button" class="btn btn-small btn-ghost" id="lb-next">Next →</button>
        </div>
      </div>`);
    $("#lb-prev").onclick = () => { stepDragon(-1); openDragonLightbox(); };
    $("#lb-next").onclick = () => { stepDragon(1); openDragonLightbox(); };
  }
  $("#dragon-stage-btn").addEventListener("click", openDragonLightbox);

  /* ---------------- 03 Phonograph ---------------- */
  const audio = $("#audio-el");
  const scoredSongEntries = [];
  const unscoredSongEntries = [];
  Object.keys(songs).forEach((id) => {
    if (boycotted.has(id)) return;
    const s = songs[id];
    if (s.status === "generate") return;
    const m = modelsById.get(id);
    if (!m) return;
    if (s.status === "scored") scoredSongEntries.push({ id, m, s });
    else unscoredSongEntries.push({ id, m, s });
  });
  scoredSongEntries.sort((a, b) => (b.s.score ?? 0) - (a.s.score ?? 0));
  const songEntries = scoredSongEntries.concat(unscoredSongEntries);
  const playableSongs = songEntries.filter((x) => x.s.audio);

  $("#song-rendered-count").textContent = `(${playableSongs.length} PLAYABLE)`;
  let currentTrackId = playableSongs.length ? playableSongs[0].id : null;
  let isSeeking = false;

  function songRowHtml(x, rankLabel) {
    const isCur = x.id === currentTrackId;
    const hasAudio = !!x.s.audio;
    const playingThis = isCur && !audio.paused;
    const isUnscored = x.s.status !== "scored";
    return `
      <div class="song-row ${isCur ? "playing" : ""} ${hasAudio ? "" : "dnf"}" data-sid="${esc(x.id)}" role="button" tabindex="0" aria-label="${esc(x.s.title)}">
        <button type="button" class="song-play-btn" ${hasAudio ? "" : "disabled"} aria-hidden="true" tabindex="-1">
          ${playingThis ? `<span class="eq"><i></i><i></i><i></i></span>` : (hasAudio ? ICON_PLAY : "—")}
        </button>
        <span class="song-rk">${rankLabel}</span>
        <div>
          <div class="song-title">${esc(x.s.title)} ${!hasAudio ? `<span class="dnf-badge">DNF · FAILED</span>` : ""} ${isUnscored ? `<span class="dnf-badge" style="color:var(--verm);border-color:var(--verm-line);background:var(--verm-soft)">NEW · UNSCORED</span>` : ""}</div>
          <div class="song-model">${esc(x.m.name)} · ${esc(labName(x.m.lab))} · Forge ${esc(x.s.time || "—")}</div>
          <div class="song-summary">${esc(x.s.summary)}</div>
        </div>
        <div class="song-right">
          ${scorePill(x.s.score)}
          <span class="song-dur">${esc(x.s.duration || "—")}</span>
        </div>
      </div>`;
  }

  function bindSongRows(root) {
    $$(".song-row", root).forEach((row) => {
      const act = () => {
        const id = row.dataset.sid;
        if (id === currentTrackId) toggleAudio();
        else playTrack(id, true);
      };
      row.addEventListener("click", act);
      row.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); act(); }
      });
    });
  }

  function renderSongList() {
    $("#song-list").innerHTML = scoredSongEntries.map((x, i) => songRowHtml(x, String(i + 1).padStart(2, "0"))).join("");
    bindSongRows($("#song-list"));
    const freshBlock = $("#fresh-press-block");
    if (unscoredSongEntries.length) {
      freshBlock.hidden = false;
      $("#fresh-press-count").textContent = `${unscoredSongEntries.length} UNJUDGED`;
      $("#fresh-press-list").innerHTML = unscoredSongEntries.map((x) => songRowHtml(x, "NEW")).join("");
      bindSongRows($("#fresh-press-list"));
    } else freshBlock.hidden = true;
  }

  function renderConsoleInfo() {
    const x = songEntries.find((it) => it.id === currentTrackId);
    if (!x) return;
    const scoreLabel = typeof x.s.score === "number" ? `SCORE ${fmtScore(x.s.score)}/10` : "UNSCORED";
    $("#console-info").innerHTML = `
      <div class="ci-kicker"><span>${esc(x.m.name.toUpperCase())}</span><span>${scoreLabel}</span></div>
      <h3 class="ci-title">${esc(x.s.title)}</h3>
      <div class="ci-model">Duration ${esc(x.s.duration)} · Composed in ${esc(x.s.time || "—")} · SCAMP procedural score</div>
      <p class="ci-summary">${esc(x.s.summary)}</p>`;
  }

  function updatePlayUI() {
    const playing = !audio.paused && !audio.ended && currentTrackId;
    $("#audio-play").innerHTML = playing ? ICON_PAUSE_LG : ICON_PLAY_LG;
    $("#platter").classList.toggle("spinning", !!playing);
    $("#console-status").textContent = playing ? "NOW PLAYING" : (audio.currentTime > 0 ? "PAUSED" : "READY");
    $("#console-status").classList.toggle("playing", !!playing);
    $("#mini-toggle").innerHTML = playing ? ICON_PAUSE : ICON_PLAY;
    $("#mini-sub").textContent = playing ? "NOW PLAYING · PHONOGRAPH" : "PAUSED · PHONOGRAPH";
    renderSongList();
    updateMiniPlayer();
  }

  function playTrack(id, autoplay) {
    const x = songEntries.find((it) => it.id === id && it.s.audio);
    if (!x) return;
    const changed = currentTrackId !== id || audio.getAttribute("data-loaded-id") !== id;
    currentTrackId = id;
    if (changed) {
      audio.src = x.s.audio;
      audio.setAttribute("data-loaded-id", id);
      $("#platter-ring-fill").style.strokeDashoffset = "716.28";
    }
    renderConsoleInfo();
    updateMiniPlayer();
    if (autoplay) {
      const p = audio.play();
      if (p && p.catch) p.catch(() => toast("Press play to start audio playback."));
    }
  }

  function toggleAudio() {
    if (!currentTrackId) return;
    if (audio.getAttribute("data-loaded-id") !== currentTrackId || !audio.src) {
      playTrack(currentTrackId, true);
      return;
    }
    if (audio.paused) {
      audio.play().catch(() => toast("Audio playback unavailable in this browser context."));
    } else audio.pause();
  }

  function stepSong(dir) {
    if (!playableSongs.length) return;
    const idx = playableSongs.findIndex((x) => x.id === currentTrackId);
    const next = playableSongs[(idx + dir + playableSongs.length) % playableSongs.length];
    playTrack(next.id, true);
  }

  $("#audio-play").addEventListener("click", toggleAudio);
  $("#audio-prev").addEventListener("click", () => stepSong(-1));
  $("#audio-next").addEventListener("click", () => stepSong(1));

  audio.addEventListener("play", updatePlayUI);
  audio.addEventListener("pause", updatePlayUI);
  audio.addEventListener("ended", () => { updatePlayUI(); stepSong(1); });
  audio.addEventListener("loadedmetadata", () => {
    const dur = isFinite(audio.duration) ? audio.duration : 0;
    $("#audio-total").textContent = dur ? fmtTime(dur) : (songEntries.find((x) => x.id === currentTrackId)?.s.duration || "0:00");
  });
  audio.addEventListener("timeupdate", () => {
    const dur = audio.duration || 0;
    if (!isSeeking && dur) $("#audio-seek").value = String(Math.round((audio.currentTime / dur) * 1000));
    $("#audio-current").textContent = fmtTime(audio.currentTime);
    const frac = dur ? Math.min(1, audio.currentTime / dur) : 0;
    $("#platter-ring-fill").style.strokeDashoffset = String(716.28 * (1 - frac));
  });
  audio.addEventListener("error", () => {
    if (audio.getAttribute("src")) toast("Audio failed to load in this browser context.");
  });

  $("#audio-seek").addEventListener("input", () => {
    isSeeking = true;
    if (audio.duration) $("#audio-current").textContent = fmtTime((Number($("#audio-seek").value) / 1000) * audio.duration);
  });
  $("#audio-seek").addEventListener("change", () => {
    if (audio.duration) audio.currentTime = (Number($("#audio-seek").value) / 1000) * audio.duration;
    isSeeking = false;
  });

  // Initial console selection (don't autoplay on load)
  if (currentTrackId) {
    const x = songEntries.find((it) => it.id === currentTrackId);
    audio.src = x.s.audio;
    audio.setAttribute("data-loaded-id", currentTrackId);
    renderConsoleInfo();
    renderSongList();
  }

  // Queue chips (models with no song or status generate)
  const songQueueModels = activeModels.filter((m) => !songs[m.id] || songs[m.id].status === "generate");
  $("#song-queue-count").textContent = `${songQueueModels.length} IN QUEUE`;
  $("#song-queue").innerHTML = songQueueModels.map((m) => `
    <div class="queue-chip">${logoHtml(m.lab)}<span>${esc(m.name)}</span><span class="q-tag">QUEUED</span></div>`).join("");

  // Visualizer canvas (synthetic spectrum synced to playback clock; safe offline, no CORS audio graph)
  const viz = $("#viz-canvas");
  const vctx = viz.getContext("2d");
  const N_BARS = 52;
  const heights = new Float32Array(N_BARS).fill(0.08);
  function drawViz(nowMs) {
    const w = viz.width, h = viz.height;
    vctx.clearRect(0, 0, w, h);
    const playing = !audio.paused && !audio.ended && currentTrackId;
    const t = audio.currentTime || (nowMs / 1000);
    const gap = 3;
    const bw = (w - gap * (N_BARS - 1)) / N_BARS;
    for (let i = 0; i < N_BARS; i++) {
      const f = i / N_BARS;
      let target = 0.06;
      if (playing) {
        const lowWeight = Math.pow(1 - f * 0.78, 1.5);
        const wave = 0.5 + 0.5 * Math.sin(t * (5.5 - f * 3) + i * 0.63) * Math.cos(t * 3.1 + i * 1.7);
        const beat = 0.6 + 0.4 * Math.abs(Math.sin(t * Math.PI * 2.4));
        target = Math.max(0.06, Math.min(1, lowWeight * (0.35 + 0.85 * wave) * beat));
      }
      heights[i] += (target - heights[i]) * (playing ? 0.32 : 0.12);
      const bh = Math.max(2, heights[i] * (h - 4));
      const x = i * (bw + gap);
      const grad = vctx.createLinearGradient(0, h, 0, h - bh);
      grad.addColorStop(0, "rgba(255,74,28,0.45)");
      grad.addColorStop(1, playing ? "#ff4a1c" : "rgba(243,241,236,0.3)");
      vctx.fillStyle = grad;
      vctx.fillRect(x, h - bh, bw, bh);
    }
    requestAnimationFrame(drawViz);
  }
  requestAnimationFrame(drawViz);

  // Mini player
  let songConsoleVisible = true;
  const consoleObserver = new IntersectionObserver((entries) => {
    songConsoleVisible = entries[0].isIntersecting;
    updateMiniPlayer();
  }, { threshold: 0.05 });
  consoleObserver.observe($("#audio-console"));

  function updateMiniPlayer() {
    const x = songEntries.find((it) => it.id === currentTrackId);
    const show = x && !songConsoleVisible && audio.currentTime > 0;
    $("#mini-player").hidden = !show;
    if (x && show) {
      $("#mini-title").textContent = `${x.s.title} — ${x.m.name}`;
    }
  }
  $("#mini-toggle").addEventListener("click", toggleAudio);
  $("#mini-next").addEventListener("click", () => stepSong(1));
  $("#mini-goto").addEventListener("click", () => $("#songs").scrollIntoView({ behavior: "smooth" }));

  /* ---------------- 04 Halite II ---------------- */
  const HALITE_COLORS = ["#bd00db", "#63ceca", "#ffbe00", "#c5ec98"];
  const hltBoardRows = H.leaderboard || [];
  $("#halite-bot-count").textContent = `${hltBoardRows.length} RATED BOTS`;
  $("#halite-legend").innerHTML =
    `<span><b style="color:var(--bone)">LIVE VIEWER SLOT COLORS:</b></span>` +
    HALITE_COLORS.map((c, i) => `<span><i style="background:${c}"></i>P${i + 1}</span>`).join("") +
    `<span style="color:var(--dim)">μ − 3σ CONSERVATIVE TRUE SKILL</span>`;

  let selectedBotId = "all";
  let pCountFilter = "all";
  let replaySearch = "";
  let visibleMatches = 30;
  let filteredMatches = [];
  let currentMatchId = null;
  let cleanupViewer = null;
  let mountSeq = 0;
  let viewerStarted = false;

  function renderHltBoard() {
    $("#hlt-lb-tbody").innerHTML = hltBoardRows.map((r, i) => {
      const lab = labForBot(r.id);
      const isHuman = lab === "human";
      const isBase = r.id === "starter-bot";
      const badge = isBase ? `<span class="bot-badge base">BASE</span>` : isHuman ? `<span class="bot-badge human">HUMAN</span>` : `<span class="m-logo" style="width:22px;height:22px;padding:3px">${logoHtml(lab)}</span>`;
      return `
      <tr data-bid="${esc(r.id)}" class="${selectedBotId === r.id ? "selected" : ""}">
        <td class="mono" style="color:${i < 3 ? "var(--verm)" : "var(--muted)"};font-weight:700">${i + 1}</td>
        <td>
          <div class="bot-cell">${badge}
            <div><div class="bot-name">${esc(r.bot_name)}</div><div class="bot-id">${esc(r.id)} · ${esc(r.lang || "")}</div></div>
          </div>
        </td>
        <td class="num"><span class="ts-val">${r.rank_score.toFixed(2)}</span><span class="ts-sigma">μ ${r.mu.toFixed(1)} · σ ${r.sigma.toFixed(2)}</span></td>
        <td class="num"><span class="wr-val">${r.win_rate}%</span><div class="wr-bar"><i style="width:${r.win_rate}%"></i></div></td>
        <td class="num hide-sm"><span class="mono" style="font-size:12px;color:var(--muted)">${r.games}</span></td>
      </tr>`;
    }).join("");
    $$("#hlt-lb-tbody tr").forEach((tr) => {
      tr.addEventListener("click", () => {
        const bid = tr.dataset.bid;
        selectedBotId = selectedBotId === bid ? "all" : bid;
        $("#replay-bot-filter").value = selectedBotId;
        visibleMatches = 30;
        renderHltBoard();
        renderReplayList();
      });
    });

    const ratedIds = new Set(hltBoardRows.map((r) => r.id));
    const unratedExtras = (D.haliteExtraBots || []).filter((b) => !ratedIds.has(b.id));
    const extraNote = unratedExtras.length ? ` Unrated roster: ${unratedExtras.map((b) => b.name).join(", ")}.` : "";
    $("#hlt-footnote").textContent = `Includes human & starter baselines. 2P/4P splits in leaderboard data.${extraNote}`;
  }

  const botSelect = $("#replay-bot-filter");
  const botIdsInReplays = Array.from(new Set(hltBoardRows.map((r) => r.id).concat(
    (H.replays || []).flatMap((m) => m.players.map((p) => p.bot_id))
  ))).sort((a, b) => {
    const na = (hltBoardRows.find((r) => r.id === a) || {}).bot_name || a;
    const nb = (hltBoardRows.find((r) => r.id === b) || {}).bot_name || b;
    return na.localeCompare(nb);
  });
  botIdsInReplays.forEach((bid) => {
    const r = hltBoardRows.find((x) => x.id === bid);
    const opt = document.createElement("option");
    opt.value = bid;
    opt.textContent = r ? `${r.bot_name} (${bid})` : bid;
    botSelect.appendChild(opt);
  });

  function applyReplayFilters() {
    filteredMatches = (H.replays || []).filter((m) => {
      if (pCountFilter !== "all" && String(m.num_players) !== pCountFilter) return false;
      if (selectedBotId !== "all" && !m.players.some((p) => p.bot_id === selectedBotId)) return false;
      if (replaySearch && !(m.id + " " + m.file + " " + String(m.seed || "")).toLowerCase().includes(replaySearch)) return false;
      return true;
    });
  }

  function renderReplayList() {
    applyReplayFilters();
    const slice = filteredMatches.slice(0, visibleMatches);
    const botLabel = selectedBotId === "all" ? "ALL COMMANDERS" : selectedBotId.toUpperCase();
    $("#replay-count-row").textContent = `SHOWING ${Math.min(visibleMatches, filteredMatches.length)} OF ${filteredMatches.length} MATCHES · FILTER: ${botLabel} · ${pCountFilter === "all" ? "2P + 4P" : pCountFilter + "P ONLY"}`;
    $("#replay-list").innerHTML = slice.length ? slice.map((m) => {
      const winP = m.players.find((p) => p.rank === 1 || p.bot_id === m.winner) || m.players[0];
      return `
      <button type="button" class="replay-item ${m.id === currentMatchId ? "active" : ""}" data-mid="${esc(m.id)}">
        <div class="ri-top"><span><b>${esc(m.id.toUpperCase())}</b> · ${m.num_players}P · ${m.dims[0]}×${m.dims[1]} · ${m.turns} turns</span><span class="ri-win">WINNER: ${esc(winP ? winP.bot_name : "—")}</span></div>
        <div class="ri-players">${m.players.map((p, i) => `<span class="ri-chip ${p.bot_id === m.winner || p.rank === 1 ? "winner" : ""}" title="${esc(p.bot_id)} — rank ${p.rank}, ${p.ships_produced} ships, ${p.damage} dmg"><i style="background:${HALITE_COLORS[i % 4]}"></i>${esc(p.bot_name)}</span>`).join("")}</div>
      </button>`;
    }).join("") : `<div class="empty-state">No matches match these filters.</div>`;

    $$("#replay-list [data-mid]").forEach((el) => {
      el.addEventListener("click", () => {
        const m = (H.replays || []).find((x) => x.id === el.dataset.mid);
        if (m) loadMatch(m);
      });
    });
    $("#replay-more").hidden = filteredMatches.length <= visibleMatches;
  }

  $("#replay-more").addEventListener("click", () => {
    visibleMatches += 30;
    renderReplayList();
  });

  botSelect.addEventListener("change", () => {
    selectedBotId = botSelect.value;
    visibleMatches = 30;
    renderHltBoard();
    renderReplayList();
  });
  $$("[data-pcount]").forEach((btn) => {
    btn.addEventListener("click", () => {
      pCountFilter = btn.dataset.pcount;
      $$("[data-pcount]").forEach((b) => b.classList.toggle("active", b === btn));
      visibleMatches = 30;
      renderReplayList();
    });
  });
  $("#replay-search").addEventListener("input", (e) => {
    replaySearch = e.target.value.trim().toLowerCase();
    visibleMatches = 30;
    renderReplayList();
  });

  function renderMatchHeader(m) {
    const winP = m.players.find((p) => p.bot_id === m.winner || p.rank === 1) || m.players[0];
    $("#match-kicker").textContent = `${m.id.toUpperCase()} · ${m.num_players}-PLAYER ARENA`;
    $("#match-name").textContent = winP ? `${winP.bot_name} prevails` : "Battle in orbit";
    const idx = filteredMatches.findIndex((x) => x.id === m.id);
    $("#match-meta").innerHTML = `
      <span>MAP <b>${m.dims[0]}×${m.dims[1]}</b></span>
      <span>TURNS <b>${m.turns}</b></span>
      <span>POSITION <b>${idx >= 0 ? (idx + 1) + "/" + filteredMatches.length : "—"}</b></span>
      ${m.seed ? `<span>SEED <b>${esc(String(m.seed))}</b></span>` : ""}
      ${m.players.map((p, i) => `<span><i style="display:inline-block;width:7px;height:7px;border-radius:50%;background:${HALITE_COLORS[i % 4]};margin-right:4px"></i>${esc(p.bot_name)}</span>`).join("")}`;
  }

  function loadMatch(m) {
    if (!window.mountHaliteViewer) {
      toast("Replay viewer script unavailable.");
      return;
    }
    viewerStarted = true;
    currentMatchId = m.id;
    renderMatchHeader(m);
    renderReplayList();
    const seq = ++mountSeq;
    if (cleanupViewer) {
      try { cleanupViewer(); } catch (_) { /* noop */ }
      cleanupViewer = null;
    }
    const host = $("#halite-viewer");
    host.innerHTML = "";
    const slot = document.createElement("div");
    host.appendChild(slot);
    window.mountHaliteViewer(slot, m.file).then((cleanup) => {
      if (seq !== mountSeq) {
        if (cleanup) try { cleanup(); } catch (_) { /* noop */ }
      } else {
        cleanupViewer = cleanup;
      }
    }).catch(() => {
      if (seq === mountSeq) slot.innerHTML = `<div class="hlt-loading">Replay failed to mount.</div>`;
    });
  }

  function stepMatch(dir) {
    applyReplayFilters();
    if (!filteredMatches.length) return;
    let idx = filteredMatches.findIndex((m) => m.id === currentMatchId);
    idx = idx === -1 ? 0 : (idx + dir + filteredMatches.length) % filteredMatches.length;
    loadMatch(filteredMatches[idx]);
    const el = $(`#replay-list [data-mid="${CSS.escape(filteredMatches[idx].id)}"]`);
    if (el) el.scrollIntoView({ block: "nearest" });
  }
  $("#match-prev").addEventListener("click", () => stepMatch(-1));
  $("#match-next").addEventListener("click", () => stepMatch(1));

  renderHltBoard();
  applyReplayFilters();
  const initialMatch = filteredMatches.length
    ? (filteredMatches.find((m) => m.id === (H.replays[0] && H.replays[0].id)) || filteredMatches[0])
    : null;
  if (initialMatch) {
    currentMatchId = initialMatch.id;
    renderMatchHeader(initialMatch);
  }
  renderReplayList();

  const haliteObserver = new IntersectionObserver((entries) => {
    if (entries[0].isIntersecting && !viewerStarted && initialMatch) {
      haliteObserver.disconnect();
      loadMatch(initialMatch);
    }
  }, { rootMargin: "800px 0px" });
  haliteObserver.observe($("#halite"));

  /* ---------------- 05 Websites ---------------- */
  function switchSite(id, url) {
    if (window.parent && window.parent !== window) {
      window.parent.postMessage({ type: "dragonmaxing:switch-site", siteId: id }, "*");
      toast("Requesting host switcher to load this design…");
    } else {
      window.location.href = url;
    }
  }

  function renderWebsites() {
    const entries = [];
    activeModels.forEach((m) => {
      const w = websites[m.id];
      if (!w) {
        entries.push({ m, w: null, kind: "queue" });
      } else if (w.status === "scored" && typeof w.score === "number") {
        entries.push({ m, w, kind: "scored" });
      } else if (w.status === "unscored") {
        entries.push({ m, w, kind: "unscored" });
      } else {
        entries.push({ m, w, kind: "queue" });
      }
    });
    const scored = entries.filter((e) => e.kind === "scored").sort((a, b) => b.w.score - a.w.score);
    const unscored = entries.filter((e) => e.kind === "unscored");
    const queued = entries.filter((e) => e.kind === "queue");

    const avgScore = scored.length ? scored.reduce((a, e) => a + e.w.score, 0) / scored.length : 0;
    $("#websites-summary").innerHTML = `
      <span class="ws-stat-chip"><b>${scored.length}</b> SCORED DESIGNS</span>
      <span class="ws-stat-chip"><b>${avgScore.toFixed(2)}</b> MEAN DESIGN SCORE</span>
      <span class="ws-stat-chip"><b>${unscored.length}</b> READY TO SCORE</span>
      <span class="ws-stat-chip"><b>${queued.length}</b> IN QUEUE</span>`;

    const cardHtml = (x, rk) => {
      const { m, w } = x;
      return `
      <article class="site-card">
        <button type="button" class="site-thumb-btn" data-preview-site="${esc(m.id)}" aria-label="Preview ${esc(w.title)}">
          ${w.preview ? `<img src="${esc(w.preview)}" alt="${esc(w.title)} screenshot" loading="lazy">` : ""}
          ${w.status === "scored" ? `<span class="site-score-badge">${fmtScore(w.score)}</span>` : `<span class="site-score-badge unscored">UNSCORED</span>`}
          <div class="site-thumb-overlay"><span>NO. ${String(rk).padStart(2, "0")} · CLICK TO INSPECT PLATE</span><span>⤢</span></div>
        </button>
        <div class="site-body">
          <div class="site-model-row">${logoHtml(m.lab)}<span>${esc(m.name)}</span><span style="color:var(--dim)">· ${esc(w.time || "")}</span></div>
          <h3 class="site-design-title">${esc(w.title || m.name)}</h3>
          <p class="site-summary">${esc(w.summary || "")}</p>
          <div class="site-actions">
            <button type="button" class="btn btn-ghost" data-preview-site="${esc(m.id)}">Preview</button>
            ${w.url ? `<button type="button" class="btn btn-verm" data-switch-site="${esc(m.id)}">Visit Site ↗</button>` : ""}
          </div>
        </div>
      </article>`;
    };

    $("#site-grid").innerHTML = scored.map((x, i) => cardHtml(x, i + 1)).join("");

    let pendingHtml = "";
    if (unscored.length) {
      pendingHtml += `<div class="site-grid" style="margin-bottom:26px">${unscored.map((x) => cardHtml(x, 0)).join("")}</div>`;
    }
    $("#website-queue").innerHTML = queued.map((x) => `
      <div class="site-queue-card">
        <span class="m-logo" style="width:28px;height:28px;padding:5px">${logoHtml(x.m.lab)}</span>
        <div><div class="sqc-name">${esc(x.m.name)}</div><div class="sqc-tag">IN QUEUE · GENERATE</div></div>
      </div>`).join("") || `<div class="mono" style="color:var(--dim);font-size:11px">All active models have submitted designs.</div>`;
    $("#website-queue-count").textContent = `${unscored.length} UNSCORED · ${queued.length} QUEUED`;

    const bindCards = (root) => {
      $$("[data-preview-site]", root).forEach((b) => b.addEventListener("click", () => openSitePreview(b.dataset.previewSite)));
      $$("[data-switch-site]", root).forEach((b) => b.addEventListener("click", () => {
        const id = b.dataset.switchSite;
        switchSite(id, websites[id].url);
      }));
    };
    bindCards($("#site-grid"));
    bindCards($("#website-pending-block"));
  }

  function openSitePreview(id) {
    const m = modelsById.get(id);
    const w = websites[id];
    if (!m || !w) return;
    openModal(`
      <img class="lightbox-img" src="${esc(w.preview || m.img)}" alt="${esc(w.title || m.name)} preview">
      <div class="lightbox-foot">
        <div style="max-width:640px">
          <h3>${esc(w.title || m.name)} <span style="color:var(--verm);font-family:var(--mono);margin-left:8px">${w.status === "scored" ? fmtScore(w.score) + "/10" : "UNSCORED"}</span></h3>
          <p>${esc(m.name)} · ${esc(w.time || "")} · ${esc(w.summary || "")}</p>
        </div>
        <div class="lightbox-actions">
          ${w.url ? `<button type="button" class="btn btn-verm" id="modal-visit-site">Switch to this design ↗</button>` : ""}
        </div>
      </div>`);
    if ($("#modal-visit-site")) {
      $("#modal-visit-site").addEventListener("click", () => switchSite(id, w.url));
    }
  }
  renderWebsites();

  /* ---------------- Archive ---------------- */
  function renderArchive() {
    $("#archive-grid").innerHTML = (D.boycottedIds || []).map((id) => {
      const m = modelsById.get(id);
      if (!m) return "";
      const s = songs[id];
      return `<article class="archive-card">
        <div class="archive-thumb-wrap">
          <img src="${esc(m.img)}" alt="${esc(m.dragon)}" loading="lazy">
          <span class="arch-tag">GRAYSCALE ARCHIVE PLATE</span>
        </div>
        <div>
          <div class="arch-score-line"><span class="arch-score-num">${fmtScore(m.score)}</span><span class="arch-score-note">ARCHIVED DRAGON SCORE<br>EXCLUDED FROM RANKINGS</span></div>
          <h3 class="arch-name">${esc(m.name)}</h3>
          <div class="arch-dragon">${esc(m.dragon)} · Build ${esc(m.time || "—")} · ${esc(m.date || "")}</div>
          <p class="arch-summary">${esc(m.summary)}${s ? ` Archived song: “${esc(s.title)}” (score ${fmtScore(s.score)}).` : ""}</p>
        </div>
      </article>`;
    }).join("");
  }
  renderArchive();

  renderPodium();
  renderOverallTable();
  renderConstellation();
  renderRecords();
  computeDragonOrder();
  renderDragonStage();
  renderDragonRegistry();

  /* ---------------- Modal, keyboard, scrollspy, reveal ---------------- */
  const modal = $("#modal");
  let modalPrevFocus = null;
  function openModal(html) {
    modalPrevFocus = document.activeElement;
    $("#modal-body").innerHTML = html;
    modal.hidden = false;
    document.body.style.overflow = "hidden";
    $("#modal-close").focus();
  }
  function closeModal() {
    modal.hidden = true;
    document.body.style.overflow = "";
    $("#modal-body").innerHTML = "";
    if (modalPrevFocus && modalPrevFocus.focus) modalPrevFocus.focus();
  }
  $("#modal-close").addEventListener("click", closeModal);
  modal.addEventListener("click", (e) => { if (e.target === modal) closeModal(); });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !modal.hidden) { closeModal(); return; }
    const tag = (e.target && e.target.tagName) || "";
    if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
    if (!modal.hidden) {
      if (e.key === "ArrowLeft" && $("#lb-prev")) { $("#lb-prev").click(); }
      if (e.key === "ArrowRight" && $("#lb-next")) { $("#lb-next").click(); }
      return;
    }
    const rect = $("#dragons").getBoundingClientRect();
    if (rect.top < window.innerHeight * 0.5 && rect.bottom > window.innerHeight * 0.5) {
      if (e.key === "ArrowLeft") { e.preventDefault(); stepDragon(-1); }
      if (e.key === "ArrowRight") { e.preventDefault(); stepDragon(1); }
    }
  });

  const sections = ["overall", "dragons", "songs", "halite", "websites", "boycot-anthropic"];
  let scrollTicking = false;
  function onScroll() {
    if (scrollTicking) return;
    scrollTicking = true;
    requestAnimationFrame(() => {
      scrollTicking = false;
      const docH = document.documentElement.scrollHeight - window.innerHeight;
      $("#scroll-progress").style.width = (docH > 0 ? (window.scrollY / docH) * 100 : 0) + "%";
      let active = "";
      for (const id of sections) {
        const el = document.getElementById(id);
        if (el && el.getBoundingClientRect().top <= 150) active = id;
      }
      $$("[data-nav]").forEach((a) => a.classList.toggle("active", a.dataset.nav === active));
    });
  }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  const revealObserver = new IntersectionObserver((entries) => {
    entries.forEach((en) => {
      if (en.isIntersecting) {
        en.target.classList.add("in");
        revealObserver.unobserve(en.target);
      }
    });
  }, { threshold: 0.06 });
  $$(".reveal").forEach((el) => revealObserver.observe(el));

  window.addEventListener("beforeunload", () => {
    if (cleanupViewer) try { cleanupViewer(); } catch (_) { /* noop */ }
  });
})();
