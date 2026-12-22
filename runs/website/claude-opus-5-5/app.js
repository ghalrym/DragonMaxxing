/* =========================================================
   DragonMaxing — "The Ember Ledger"  ·  app.js
   Vanilla JS, no dependencies. Works on file:// and http(s)://
   ========================================================= */
(() => {
  "use strict";

  const D = window.DRAGONMAXING_DATA || { models: [], songs: {}, websites: {}, logos: {}, boycottedIds: [], haliteExtraBots: [], branding: {} };
  const H = window.HALITE2_DATA || { leaderboard: [], replays: [], total_matches: 0 };
  const SELF_ID = "claude-opus-5-5";
  const PLAYER_COLORS = ["#bd00db", "#63ceca", "#ffbe00", "#c5ec98"];
  const REDUCED = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------------- helpers ---------------- */
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const isNum = (v) => typeof v === "number" && isFinite(v);
  const pad = (n, w = 2) => String(n).padStart(w, "0");
  const fmtS = (v) => (!isNum(v) ? "—" : Number.isInteger(v * 10) ? v.toFixed(1) : String(Math.round(v * 100) / 100));
  const fmtC = (v) => (isNum(v) ? v.toFixed(2) : "—");
  const fmtK = (v) => (!isNum(v) ? "—" : v >= 1000 ? (v / 1000).toFixed(1) + "k" : String(Math.round(v)));

  const boycott = new Set(D.boycottedIds || []);
  const models = D.models || [];
  const songs = D.songs || {};
  const sites = D.websites || {};
  const modelById = new Map(models.map((m) => [m.id, m]));
  const extraById = new Map((D.haliteExtraBots || []).map((b) => [b.id, b]));
  const haliteLB = (H.leaderboard || []).filter((b) => !boycott.has(b.id));
  const haliteById = new Map(haliteLB.map((b, i) => [b.id, Object.assign({ pos: i + 1 }, b)]));
  const replays = H.replays || [];

  const LAB_NAMES = { openai: "OpenAI", anthropic: "Anthropic", google: "Google", amazon: "Amazon", qwen: "Qwen", xai: "xAI", moonshot: "Moonshot", zhipu: "Zhipu", mistral: "Mistral", strata: "Strata", meta: "Meta", human: "Human", halite: "Halite" };
  const LAB_COLORS = { openai: "#e8e4dc", anthropic: "#d97757", google: "#5b8def", amazon: "#ff9900", qwen: "#8b7cff", xai: "#9ea3aa", moonshot: "#2fd1b2", zhipu: "#4f7cff", mistral: "#ffb000", strata: "#c9a227", meta: "#3b9bff", human: "#63ceca", halite: "#888" };
  const labName = (l) => LAB_NAMES[l] || (l ? l[0].toUpperCase() + l.slice(1) : "—");
  const labColor = (l) => LAB_COLORS[l] || "#aaa";
  const nameOf = (id) => (modelById.get(id) || {}).name || (extraById.get(id) || {}).name || id;
  const labOf = (id) => (modelById.get(id) || {}).lab || (extraById.get(id) || {}).lab || "halite";
  const ico = (lab, cls = "") => `<span class="ico ${cls}" title="${esc(labName(lab))}" aria-hidden="true">${(D.logos || {})[lab] || ""}</span>`;

  // Heat scale: cold ash → ember → flame → white-hot gold
  const HEAT = [[0, [61, 58, 55]], [4, [138, 90, 51]], [7, [255, 74, 28]], [10, [255, 192, 77]]];
  function heatRGB(v) {
    if (!isNum(v)) return [70, 68, 64];
    v = Math.max(0, Math.min(10, v));
    for (let i = 1; i < HEAT.length; i++) {
      if (v <= HEAT[i][0]) {
        const [a, ca] = HEAT[i - 1], [b, cb] = HEAT[i];
        const t = (v - a) / (b - a);
        return ca.map((c, k) => Math.round(c + (cb[k] - c) * t));
      }
    }
    return HEAT[HEAT.length - 1][1];
  }
  const heat = (v) => `rgb(${heatRGB(v).join(",")})`;
  const heatInk = (v) => { const [r, g, b] = heatRGB(v); return (0.299 * r + 0.587 * g + 0.114 * b) / 255 > 0.5 ? "#111114" : "#fff"; };

  function parseTime(t) {
    if (!t) return Infinity;
    let s = 0;
    const h = /(\d+)\s*h/.exec(t), m = /(\d+)\s*m/.exec(t), sec = /(\d+)\s*s/.exec(t);
    if (h) s += +h[1] * 3600;
    if (m) s += +m[1] * 60;
    if (sec) s += +sec[1];
    if (/\+/.test(t)) s += 1;
    return s || Infinity;
  }
  function hash(str) { let h = 2166136261; for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }
  function rng(seed) { return () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  const fmtClock = (s) => (!isFinite(s) ? "0:00" : `${Math.floor(s / 60)}:${pad(Math.floor(s % 60))}`);
  const CROWN = `<svg class="crown" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 7l4.5 4L12 4l4.5 7L21 7l-2 12H5z"/></svg>`;
  const ICON_PLAY = `<svg viewBox="0 0 24 24"><path d="M7 4.5v15l13-7.5z"/></svg>`;
  const ICON_PAUSE = `<svg viewBox="0 0 24 24"><path d="M6 4.5h4.2v15H6zM13.8 4.5H18v15h-4.2z"/></svg>`;

  /* ---------------- scoring model ---------------- */
  const anySiteScored = Object.entries(sites).some(([id, s]) => !boycott.has(id) && s && s.status === "scored" && isNum(s.score));
  const BENCHES = [{ key: "dragon", label: "3D Dragon" }, { key: "song", label: "30s Song" }];
  if (anySiteScored) BENCHES.push({ key: "website", label: "Website" });

  function scoresFor(id) {
    const m = modelById.get(id), s = songs[id], w = sites[id];
    return {
      dragon: m && (!m.status || m.status === "scored") && isNum(m.score) ? m.score : null,
      song: s && s.status === "scored" && isNum(s.score) ? s.score : null,
      website: w && w.status === "scored" && isNum(w.score) ? w.score : null,
    };
  }

  const active = models.filter((m) => !boycott.has(m.id));
  const standings = active.map((m) => {
    const sc = scoresFor(m.id);
    const vals = BENCHES.map((b) => sc[b.key]).filter(isNum);
    const hal = haliteById.get(m.id);
    return { id: m.id, m, ...sc, covered: vals.length, composite: vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : null, halite: hal ? hal.rank_score : null, halitePos: hal ? hal.pos : null };
  }).filter((r) => r.composite != null);
  standings.sort((a, b) => b.composite - a.composite || b.covered - a.covered || (b.dragon || 0) - (a.dragon || 0));
  standings.forEach((r, i) => (r.rank = i + 1));
  const standingById = new Map(standings.map((r) => [r.id, r]));

  /* =========================================================
     HEADER / BRANDING
     ========================================================= */
  const B = D.branding || {};
  const logoSrc = B.logo || "../../../assets/branding/dragonmaxing-logo.png";
  $("#brandLogo").src = logoSrc;
  $("#footLogo").src = logoSrc;

  const topbar = $("#topbar");
  const onScroll = () => topbar.classList.toggle("is-scrolled", window.scrollY > 10);
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  /* =========================================================
     HERO
     ========================================================= */
  function renderHero() {
    const audioCount = Object.values(songs).filter((s) => s && s.audio).length;
    const stats = [
      [models.length, "Models entered"],
      [models.filter((m) => m.img).length, "Dragons forged"],
      [audioCount, "Songs composed"],
      [H.total_matches || replays.length, "Halite matches"],
      [Object.keys(sites).length, "Sites built"],
    ];
    $("#heroStats").innerHTML = stats.map(([n, l]) => `<div class="stat"><b data-count="${n}">${n}</b><span>${l}</span></div>`).join("");

    const c = standings[0];
    if (c) {
      const pills = BENCHES.map((b) => `<span class="champ__pill">${b.label} <b>${fmtS(c[b.key])}</b></span>`).join("") +
        (c.halitePos ? `<span class="champ__pill">Halite <b>#${c.halitePos}</b></span>` : "");
      $("#champCard").innerHTML = `
        ${c.m.img ? `<img class="champ__img" src="${esc(c.m.img)}" alt="${esc(c.m.dragon)} by ${esc(c.m.name)}">` : ""}
        <div class="champ__top">
          <span class="champ__badge">${CROWN} Reigning champion</span>
          <div class="champ__composite"><b>${fmtC(c.composite)}</b><span>Composite</span></div>
        </div>
        <div class="champ__bot">
          <div class="champ__lab">${ico(c.m.lab)} ${esc(labName(c.m.lab))} · “${esc(c.m.dragon)}”</div>
          <div class="champ__name">${esc(c.m.name)}</div>
          <div class="champ__scores">${pills}</div>
        </div>`;
      $("#champCard").tabIndex = 0;
      $("#champCard").setAttribute("role", "button");
      $("#champCard").addEventListener("click", () => openDossier(c.id));
      $("#champCard").addEventListener("keydown", (e) => { if (e.key === "Enter") openDossier(c.id); });
    }

    // count-up
    if (!REDUCED) {
      $$("#heroStats b[data-count]").forEach((el) => {
        const n = +el.dataset.count; const t0 = performance.now(); const dur = 1300;
        const step = (t) => { const p = Math.min(1, (t - t0) / dur); el.textContent = Math.round(n * (1 - Math.pow(1 - p, 3))); if (p < 1) requestAnimationFrame(step); };
        requestAnimationFrame(step);
      });
    }

    // ticker
    const items = standings.map((r) => `<span class="ticker__item">${ico(r.m.lab)}<b>${esc(r.m.name)}</b> ${BENCHES.map((b) => `${b.label.replace("3D ", "").replace("30s ", "")} <em>${fmtS(r[b.key])}</em>`).join(" · ")}</span>`).join("");
    $("#ticker").innerHTML = items + items;
  }

  /* Ember particles */
  function embers() {
    const cv = $("#embers");
    if (!cv || REDUCED) return;
    const ctx = cv.getContext("2d");
    let W = 0, Hh = 0, dpr = 1, parts = [], visible = true, raf = 0;
    const resize = () => {
      dpr = Math.min(2, window.devicePixelRatio || 1);
      W = cv.clientWidth; Hh = cv.clientHeight;
      cv.width = W * dpr; cv.height = Hh * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const n = Math.round(Math.min(110, W / 13));
      parts = Array.from({ length: n }, () => spawn(true));
    };
    const spawn = (init) => ({
      x: Math.random() * W,
      y: init ? Math.random() * Hh : Hh + 10,
      r: Math.random() * 1.8 + 0.4,
      vy: Math.random() * 0.6 + 0.25,
      vx: (Math.random() - 0.5) * 0.25,
      ph: Math.random() * Math.PI * 2,
      life: Math.random() * 0.5 + 0.5,
      hue: Math.random() < 0.8 ? 14 + Math.random() * 18 : 38,
    });
    const tick = (t) => {
      if (!visible) { raf = 0; return; }
      ctx.clearRect(0, 0, W, Hh);
      ctx.globalCompositeOperation = "lighter";
      for (const p of parts) {
        p.y -= p.vy; p.x += p.vx + Math.sin(t / 900 + p.ph) * 0.25;
        const k = Math.max(0, Math.min(1, p.y / Hh));
        const a = k * p.life * (0.55 + 0.45 * Math.sin(t / 220 + p.ph));
        if (p.y < -10) Object.assign(p, spawn(false));
        const g = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.r * 6);
        g.addColorStop(0, `hsla(${p.hue},100%,62%,${a})`);
        g.addColorStop(1, `hsla(${p.hue},100%,50%,0)`);
        ctx.fillStyle = g;
        ctx.beginPath(); ctx.arc(p.x, p.y, p.r * 6, 0, Math.PI * 2); ctx.fill();
      }
      raf = requestAnimationFrame(tick);
    };
    resize();
    window.addEventListener("resize", () => { clearTimeout(resize._t); resize._t = setTimeout(resize, 150); });
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible && !raf) raf = requestAnimationFrame(tick); }).observe(cv);
    }
    raf = requestAnimationFrame(tick);
  }

  /* =========================================================
     01 · OVERALL
     ========================================================= */
  const overallState = { sort: "composite" };
  const sbar = (v) => `<div class="sbar ${isNum(v) ? "" : "sbar--na"}"><div class="sbar__track">${isNum(v) ? `<i class="sbar__fill" style="width:${v * 10}%;background:${heat(v)}"></i>` : ""}</div><span class="sbar__val">${fmtS(v)}</span></div>`;

  function renderOverall() {
    const benchTxt = BENCHES.map((b) => b.label).join(" + ");
    $("#overallDesc").innerHTML = `The composite is the mean of every scored 0–10 benchmark a model has entered (${esc(benchTxt)}). ${anySiteScored ? "" : "Website Design joins the composite the moment the first site is judged. "}Halite II TrueSkill is shown for reference. Click any row to open the model's dossier.`;

    const table = $("#overallTable");
    table.classList.add("lb--overall");
    const cols = [
      { key: "rank", label: "#", cls: "" },
      { key: "name", label: "Model", cls: "" },
      ...BENCHES.map((b) => ({ key: b.key, label: b.label, cls: "sortable" })),
      { key: "halite", label: "Halite TS", cls: "sortable num col-halite" },
      { key: "composite", label: "Composite", cls: "sortable num" },
    ];
    table.tHead.innerHTML = `<tr>${cols.map((c) => `<th class="${c.cls} ${overallState.sort === c.key ? "is-sorted" : ""}" data-key="${c.key}" ${c.cls.includes("sortable") ? 'tabindex="0" role="button"' : ""}>${c.label}</th>`).join("")}</tr>`;

    const rows = standings.slice();
    const k = overallState.sort;
    if (k !== "composite") rows.sort((a, b) => (isNum(b[k]) ? b[k] : -99) - (isNum(a[k]) ? a[k] : -99) || a.rank - b.rank);

    table.tBodies[0].innerHTML = rows.map((r) => `
      <tr class="clickable ${r.rank === 1 ? "is-top" : ""}" data-id="${esc(r.id)}" tabindex="0">
        <td class="rank rank--${r.rank}">${pad(r.rank)}</td>
        <td><div class="who">${ico(r.m.lab, "ico--lg")}<div><div class="who__name">${esc(r.m.name)}${r.id === SELF_ID ? ' <span class="tag tag--you">site author</span>' : ""}</div><span class="who__sub">${esc(labName(r.m.lab))}<span class="cover" title="${r.covered} of ${BENCHES.length} benchmarks">${BENCHES.map((b) => `<i class="${isNum(r[b.key]) ? "on" : ""}"></i>`).join("")}</span></span></div></div></td>
        ${BENCHES.map((b) => `<td>${sbar(r[b.key])}</td>`).join("")}
        <td class="num col-halite">${isNum(r.halite) ? `<span class="ts-small">${r.halite.toFixed(2)}</span> <span class="tag">#${r.halitePos}</span>` : '<span class="ts-small" style="color:var(--dim)">—</span>'}</td>
        <td class="num"><span class="composite" style="color:${heat(r.composite)}">${fmtC(r.composite)}</span></td>
      </tr>`).join("");
  }

  function bindOverall() {
    const table = $("#overallTable");
    const sortBy = (th) => { if (!th || !th.classList.contains("sortable")) return; overallState.sort = th.dataset.key; renderOverall(); };
    table.tHead.addEventListener("click", (e) => sortBy(e.target.closest("th")));
    table.tHead.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); sortBy(e.target.closest("th")); } });
    table.tBodies[0].addEventListener("click", (e) => { const tr = e.target.closest("tr[data-id]"); if (tr) openDossier(tr.dataset.id); });
    table.tBodies[0].addEventListener("keydown", (e) => { const tr = e.target.closest("tr[data-id]"); if (tr && e.key === "Enter") openDossier(tr.dataset.id); });
  }

  function renderScatter() {
    const pts = standings.filter((r) => isNum(r.dragon) && isNum(r.song));
    const S = 360, P = 36, span = S - P * 1.6;
    const X = (v) => P + (v / 10) * span;
    const yv = (v) => S - P - (v / 10) * span;
    let g = `<svg viewBox="0 0 ${S} ${S}" role="img" aria-label="Scatter plot of Dragon score versus Song score">`;
    g += `<rect class="zone" x="${X(7)}" y="${yv(10)}" width="${X(10) - X(7)}" height="${yv(7) - yv(10)}" rx="4"/>`;
    g += `<text class="zone-label" x="${X(10)}" y="${yv(7) + 11}" text-anchor="end">↑ Renaissance corner</text>`;
    g += `<g class="grid">`;
    for (let i = 0; i <= 10; i += 2) g += `<line x1="${X(i)}" y1="${yv(0)}" x2="${X(i)}" y2="${yv(10)}"/><line x1="${X(0)}" y1="${yv(i)}" x2="${X(10)}" y2="${yv(i)}"/>`;
    g += `</g><g class="axis">`;
    for (let i = 0; i <= 10; i += 2) g += `<text x="${X(i)}" y="${yv(0) + 14}" text-anchor="middle">${i}</text><text x="${X(0) - 8}" y="${yv(i) + 3}" text-anchor="end">${i}</text>`;
    g += `</g><text class="axlabel" x="${X(5)}" y="${S - 4}" text-anchor="middle">3D Dragon →</text>`;
    g += `<text class="axlabel" transform="translate(9 ${yv(5)}) rotate(-90)" text-anchor="middle">30s Song →</text>`;
    g += `<line x1="${X(0)}" y1="${yv(0)}" x2="${X(10)}" y2="${yv(10)}" stroke="rgba(255,74,28,.18)" stroke-dasharray="3 4"/>`;
    const labelled = new Set(standings.slice(0, 3).map((r) => r.id));
    const placed = [];
    pts.slice().sort((a, b) => a.rank - b.rank).forEach((r) => {
      const x = X(r.dragon), y = yv(r.song);
      let label = "";
      if (labelled.has(r.id)) {
        const right = x > S * 0.62;
        let ly = y + 3;
        for (const dy of [0, -11, 11, -22, 22, -33, 33]) {
          const cand = y + 3 + dy;
          if (!placed.some((p) => Math.abs(p.y - cand) < 10 && Math.abs(p.x - x) < 110)) { ly = cand; break; }
        }
        placed.push({ x, y: ly });
        label = `<text x="${x + (right ? -9 : 9)}" y="${ly}" text-anchor="${right ? "end" : "start"}">${esc(r.m.name)}</text>`;
      }
      g += `<g class="pt" data-id="${esc(r.id)}" tabindex="0"><circle cx="${x}" cy="${y}" r="${labelled.has(r.id) ? 6 : 4.6}" fill="${labColor(r.m.lab)}"/>${label}</g>`;
    });
    g += `</svg>`;
    const wrap = $("#scatter");
    wrap.innerHTML = g;
    const labs = [...new Set(pts.map((r) => r.m.lab))];
    $("#scatterLegend").innerHTML = labs.map((l) => `<span><i style="background:${labColor(l)}"></i>${esc(labName(l))}</span>`).join("");
    wrap.addEventListener("mousemove", (e) => {
      const p = e.target.closest(".pt");
      if (!p) return hideTip();
      const r = standingById.get(p.dataset.id);
      showTip(e, `<b>${esc(r.m.name)}</b><span>Dragon ${fmtS(r.dragon)} · Song ${fmtS(r.song)}</span>`);
    });
    wrap.addEventListener("mouseleave", hideTip);
    wrap.addEventListener("click", (e) => { const p = e.target.closest(".pt"); if (p) openDossier(p.dataset.id); });
    wrap.addEventListener("keydown", (e) => { const p = e.target.closest(".pt"); if (p && e.key === "Enter") openDossier(p.dataset.id); });
  }

  function renderLabs() {
    const by = {};
    standings.forEach((r) => { (by[r.m.lab] = by[r.m.lab] || []).push(r.composite); });
    const rows = Object.entries(by).map(([lab, v]) => ({ lab, n: v.length, mean: v.reduce((a, b) => a + b, 0) / v.length })).sort((a, b) => b.mean - a.mean);
    $("#labBars").innerHTML = rows.map((r) => `
      <div class="labrow">${ico(r.lab)}<span class="labrow__name">${esc(labName(r.lab))} <span class="labrow__n">×${r.n}</span></span>
        <div class="sbar__track"><i class="sbar__fill" style="width:${r.mean * 10}%;background:${heat(r.mean)}"></i></div>
        <span class="sbar__val">${r.mean.toFixed(2)}</span></div>`).join("");
  }

  /* Tooltip */
  const tip = $("#tip");
  function showTip(e, html) {
    tip.innerHTML = html; tip.hidden = false;
    const w = tip.offsetWidth, h = tip.offsetHeight;
    let x = e.clientX + 14, y = e.clientY - h - 12;
    if (x + w > window.innerWidth - 8) x = e.clientX - w - 14;
    if (y < 8) y = e.clientY + 16;
    tip.style.left = x + "px"; tip.style.top = y + "px";
  }
  function hideTip() { tip.hidden = true; }

  /* =========================================================
     02 · DRAGONS
     ========================================================= */
  const dragons = active.filter((m) => m.img);
  const dragonRank = new Map(dragons.slice().sort((a, b) => (b.score || 0) - (a.score || 0)).map((m, i) => [m.id, i + 1]));
  const dState = { sort: "score", lab: null, current: null, list: [] };

  function dragonList() {
    let l = dragons.filter((m) => !dState.lab || m.lab === dState.lab);
    if (dState.sort === "score") l.sort((a, b) => (b.score || 0) - (a.score || 0));
    else if (dState.sort === "date") l.sort((a, b) => String(b.date).localeCompare(String(a.date)) || (b.score || 0) - (a.score || 0));
    else l.sort((a, b) => parseTime(a.time) - parseTime(b.time));
    return l;
  }

  function renderDragonLabs() {
    const labs = [...new Set(dragons.map((m) => m.lab))].sort((a, b) => labName(a).localeCompare(labName(b)));
    $("#dragonLabs").innerHTML = `<button class="chip ${!dState.lab ? "is-on" : ""}" data-lab="">All labs</button>` +
      labs.map((l) => `<button class="chip ${dState.lab === l ? "is-on" : ""}" data-lab="${esc(l)}">${(D.logos || {})[l] || ""}${esc(labName(l))}</button>`).join("");
  }

  function renderDragonGrid() {
    dState.list = dragonList();
    if (!dState.current || !dState.list.find((m) => m.id === dState.current)) dState.current = dState.list[0] && dState.list[0].id;
    $("#dragonGrid").innerHTML = dState.list.map((m) => {
      const contain = !!m.fit;
      const rk = dragonRank.get(m.id);
      return `<button class="dcard ${m.id === dState.current ? "is-current" : ""}" data-id="${esc(m.id)}" aria-label="${esc(m.dragon)} by ${esc(m.name)}, score ${fmtS(m.score)}">
        <div class="dcard__media">
          ${contain ? `<img class="bgblur" src="${esc(m.img)}" alt="" loading="lazy">` : ""}
          <img class="${contain ? "contain" : ""}" src="${esc(m.img)}" alt="" loading="lazy">
          <span class="dcard__rank ${rk <= 3 ? "rank--" + rk : ""}">#${rk}</span>
          <span class="dcard__score" style="background:${heat(m.score)};color:${heatInk(m.score)}">${fmtS(m.score)}</span>
        </div>
        <div class="dcard__body">
          <div class="dcard__dragon">${esc(m.dragon)}</div>
          <div class="dcard__by">${ico(m.lab)}<span>${esc(m.name)}</span><span class="dcard__time">${esc(m.time || "—")}</span></div>
        </div>
      </button>`;
    }).join("");
    renderStage();
  }

  function dial(v, size = 108) {
    const R = 46, C = 2 * Math.PI * R;
    const off = C * (1 - (isNum(v) ? v : 0) / 10);
    return `<div class="dial" style="width:${size}px;height:${size}px"><svg viewBox="0 0 108 108"><circle class="dial__bg" cx="54" cy="54" r="${R}"/><circle class="dial__fg" cx="54" cy="54" r="${R}" stroke="${heat(v)}" stroke-dasharray="${C}" stroke-dashoffset="${off}"/></svg><div class="dial__val"><div><b>${fmtS(v)}</b><span>/ 10</span></div></div></div>`;
  }

  function renderStage() {
    const m = modelById.get(dState.current);
    const stage = $("#stage");
    if (!m) { stage.innerHTML = `<div class="empty">No dragons match this filter.</div>`; return; }
    const idx = dState.list.findIndex((x) => x.id === m.id);
    const rk = dragonRank.get(m.id);
    const existing = $(".stage__img", stage);
    if (existing) {
      // smooth swap
      existing.classList.add("is-swap");
      const blur = $(".stage__blur", stage);
      const img = new Image();
      img.onload = img.onerror = () => { existing.src = m.img; blur.src = m.img; existing.alt = `${m.dragon} by ${m.name}`; requestAnimationFrame(() => existing.classList.remove("is-swap")); };
      img.src = m.img;
      $(".stage__info", stage).outerHTML = stageInfo(m, rk, idx);
    } else {
      stage.innerHTML = `
        <div class="stage__media" id="stageMedia" role="button" tabindex="0" aria-label="Open full-size render">
          <img class="stage__blur" src="${esc(m.img)}" alt="">
          <img class="stage__img" src="${esc(m.img)}" alt="${esc(m.dragon)} by ${esc(m.name)}">
          <span class="stage__zoom">⤢ Full view</span>
        </div>
        ${stageInfo(m, rk, idx)}`;
    }
  }

  function stageInfo(m, rk, idx) {
    return `<div class="stage__info">
      <div class="stage__head">
        <div>
          <div class="stage__rank">Rank ${pad(rk)} of ${dragons.length} · 3D Dragon</div>
          <h3 class="stage__dragon">${esc(m.dragon)}</h3>
        </div>
        ${dial(m.score)}
      </div>
      <div class="stage__by">${ico(m.lab, "ico--lg")} ${esc(m.name)} <span class="muted" style="font-weight:500">· ${esc(labName(m.lab))}</span></div>
      <p class="stage__summary">${esc(m.summary)}</p>
      <div class="stage__facts">
        <div class="fact"><span>Build time</span><b>${esc(m.time || "—")}</b></div>
        <div class="fact"><span>Rendered</span><b>${esc((m.date || "").slice(5) || "—")}</b></div>
        <div class="fact"><span>Viewing</span><b>${idx + 1}/${dState.list.length}</b></div>
      </div>
      <div class="stage__nav">
        <button class="btn btn--ghost" data-step="-1" aria-label="Previous dragon">← Prev</button>
        <button class="btn btn--ghost" data-step="1" aria-label="Next dragon">Next →</button>
        <button class="btn" data-dossier="${esc(m.id)}" style="margin-left:auto">Dossier</button>
      </div>
    </div>`;
  }

  function stepDragon(d) {
    const l = dState.list; if (!l.length) return;
    const i = l.findIndex((x) => x.id === dState.current);
    setDragon(l[(i + d + l.length) % l.length].id);
  }
  function setDragon(id) {
    dState.current = id;
    $$(".dcard", $("#dragonGrid")).forEach((c) => c.classList.toggle("is-current", c.dataset.id === id));
    renderStage();
  }

  function bindDragons() {
    $("#dragonSort").addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      dState.sort = b.dataset.sort;
      $$("#dragonSort button").forEach((x) => x.classList.toggle("is-on", x === b));
      dState.current = null; renderDragonGrid();
    });
    $("#dragonLabs").addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      dState.lab = b.dataset.lab || null; dState.current = null;
      renderDragonLabs(); renderDragonGrid();
    });
    $("#dragonGrid").addEventListener("click", (e) => {
      const c = e.target.closest(".dcard"); if (!c) return;
      setDragon(c.dataset.id);
      const st = $("#stage").getBoundingClientRect();
      if (st.top < 0 || st.top > window.innerHeight * 0.5) $("#stage").scrollIntoView({ behavior: REDUCED ? "auto" : "smooth", block: "start" });
    });
    $("#stage").addEventListener("click", (e) => {
      const s = e.target.closest("[data-step]"); if (s) return stepDragon(+s.dataset.step);
      const d = e.target.closest("[data-dossier]"); if (d) return openDossier(d.dataset.dossier);
      if (e.target.closest(".stage__media")) openLightbox();
    });
    $("#stage").addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.closest(".stage__media")) openLightbox(); });
  }

  /* Lightbox */
  const lb = $("#lightbox");
  let lbReturn = null;
  function openLightbox() {
    lbReturn = document.activeElement;
    lb.hidden = false; document.body.style.overflow = "hidden";
    renderLightbox();
    $(".lightbox__x", lb).focus();
  }
  function renderLightbox() {
    const m = modelById.get(dState.current); if (!m) return;
    $("#lbImg").src = m.img; $("#lbImg").alt = `${m.dragon} by ${m.name}`;
    $("#lbCap").innerHTML = `<b>${esc(m.dragon)}</b><span>${esc(m.name)} · score ${fmtS(m.score)} · ${esc(m.time || "—")} build — ← → to browse</span>`;
  }
  function closeLightbox() { lb.hidden = true; document.body.style.overflow = ""; if (lbReturn) lbReturn.focus(); }
  lb.addEventListener("click", (e) => { if (e.target.closest("[data-close]") || e.target === lb) closeLightbox(); });
  $("#lbPrev").addEventListener("click", () => { stepDragon(-1); renderLightbox(); });
  $("#lbNext").addEventListener("click", () => { stepDragon(1); renderLightbox(); });

  /* =========================================================
     03 · SONGS
     ========================================================= */
  const songList = active.filter((m) => songs[m.id]).map((m) => ({ m, s: songs[m.id] }))
    .sort((a, b) => (b.s.audio ? 1 : 0) - (a.s.audio ? 1 : 0) || (b.s.score || 0) - (a.s.score || 0));
  const WAVE_N = 64;
  const waveCache = new Map();
  function waveBars(id) {
    if (waveCache.has(id)) return waveCache.get(id);
    const r = rng(hash(id));
    const bars = [];
    let prev = 0.4;
    for (let i = 0; i < WAVE_N; i++) {
      const t = i / (WAVE_N - 1);
      const env = Math.sin(Math.PI * Math.min(1, t * 1.08)) * 0.75 + 0.25;
      const swell = 0.6 + 0.4 * Math.sin(t * Math.PI * (2 + r() * 3) + r() * 6);
      prev = prev * 0.45 + r() * 0.55;
      bars.push(Math.max(0.08, Math.min(1, env * swell * (0.35 + prev * 0.8))));
    }
    waveCache.set(id, bars);
    return bars;
  }

  function renderSongs() {
    const playable = songList.filter((x) => x.s.audio).length;
    $("#songCount").textContent = `${playable} tracks · ${songList.length - playable} DNF · ~${Math.round(songList.reduce((a, x) => { const p = /(\d+):(\d+)/.exec(x.s.duration || ""); return a + (p ? +p[1] * 60 + +p[2] : 0); }, 0) / 60)} min programme`;
    $("#tracks").innerHTML = songList.map((x, i) => {
      const dnf = !x.s.audio;
      return `<li class="track ${dnf ? "is-dnf" : ""}" data-id="${esc(x.m.id)}">
        <span class="track__rank ${i < 3 && !dnf ? "rank--" + (i + 1) : ""}">${dnf ? "—" : pad(i + 1)}</span>
        <button class="pbtn" ${dnf ? "disabled" : ""} aria-label="${dnf ? "No audio (did not finish)" : "Play " + esc(x.s.title)}">${ICON_PLAY}</button>
        <div class="track__info">
          <div class="track__title">${esc(x.s.title)}</div>
          <div class="track__by">${ico(x.m.lab)}<span>${esc(x.m.name)}</span><span class="muted">· ${esc(x.s.time || "—")}</span></div>
        </div>
        <div class="wave ${dnf ? "wave--dnf" : ""}" aria-hidden="true">${waveBars(x.m.id).map((h) => `<i style="height:${Math.round(h * 100)}%"></i>`).join("")}</div>
        <span class="track__dur">${esc(x.s.duration || "")}</span>
        <span class="track__score" style="color:${heat(x.s.score)}">${dnf ? "DNF" : fmtS(x.s.score)}</span>
        <p class="track__sum">${esc(x.s.summary)}</p>
      </li>`;
    }).join("");

    const queued = active.filter((m) => !songs[m.id]);
    $("#songQueue").innerHTML = queued.length
      ? queued.map((m) => `<li>${ico(m.lab)}<span>${esc(m.name)}</span><span class="st">generate</span></li>`).join("")
      : `<li class="empty">Every active model has composed.</li>`;
  }

  /* Audio engine (single shared element — no Web Audio, so file:// stays happy) */
  const audio = new Audio();
  audio.preload = "none";
  const player = { id: null, queue: false };
  const np = $("#np");

  function playSong(id, opts = {}) {
    const s = songs[id]; if (!s || !s.audio) return;
    if (player.id === id && !opts.restart) { togglePlay(); return; }
    player.id = id;
    player.queue = !!opts.queue;
    audio.src = s.audio;
    audio.currentTime = 0;
    const p = audio.play(); if (p && p.catch) p.catch(() => syncUI());
    const m = modelById.get(id);
    $("#npTitle").textContent = s.title;
    $("#npSub").textContent = `${m ? m.name : id} · ${s.duration || ""}${player.queue ? " · playing the charts" : ""}`;
    np.hidden = false;
    syncUI();
  }
  function togglePlay() {
    if (!player.id) return;
    if (audio.paused) { const p = audio.play(); if (p && p.catch) p.catch(() => {}); } else audio.pause();
  }
  function syncUI() {
    const playing = !audio.paused && !audio.ended;
    $$(".track").forEach((t) => {
      const on = t.dataset.id === player.id;
      t.classList.toggle("is-playing", on && playing);
      const b = $(".pbtn", t); if (b && !b.disabled) b.innerHTML = on && playing ? ICON_PAUSE : ICON_PLAY;
      if (!on) $$(".wave i.on", t).forEach((i) => i.classList.remove("on"));
    });
    $("#npToggle").innerHTML = playing ? ICON_PAUSE : ICON_PLAY;
    $$("[data-play]").forEach((b) => { b.innerHTML = (b.dataset.play === player.id && playing ? ICON_PAUSE + "Pause" : ICON_PLAY + "Play"); });
  }
  function progress() {
    const d = audio.duration, t = audio.currentTime;
    const p = isFinite(d) && d > 0 ? t / d : 0;
    $("#npFill").style.width = p * 100 + "%";
    $("#npTime").textContent = fmtClock(t);
    const tr = $(`.track[data-id="${CSS.escape(player.id || "")}"]`);
    if (tr) { const lit = Math.round(p * WAVE_N); $$(".wave i", tr).forEach((b, i) => b.classList.toggle("on", i < lit)); }
  }
  ["play", "pause", "ended"].forEach((ev) => audio.addEventListener(ev, syncUI));
  audio.addEventListener("timeupdate", progress);
  audio.addEventListener("ended", () => {
    if (!player.queue) return;
    const l = songList.filter((x) => x.s.audio);
    const i = l.findIndex((x) => x.m.id === player.id);
    if (i >= 0 && i < l.length - 1) playSong(l[i + 1].m.id, { queue: true, restart: true });
  });

  function seekTo(frac) {
    const go = () => { if (isFinite(audio.duration)) audio.currentTime = frac * audio.duration; };
    if (isFinite(audio.duration) && audio.readyState >= 1) go(); else audio.addEventListener("loadedmetadata", go, { once: true });
  }

  function bindSongs() {
    $("#tracks").addEventListener("click", (e) => {
      const tr = e.target.closest(".track"); if (!tr || tr.classList.contains("is-dnf")) return;
      const id = tr.dataset.id;
      const wave = e.target.closest(".wave");
      if (wave) {
        const r = wave.getBoundingClientRect();
        const f = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width));
        if (player.id !== id) playSong(id);
        else if (audio.paused) togglePlay();
        seekTo(f);
        return;
      }
      if (e.target.closest(".pbtn")) playSong(id);
    });
    $("#playAll").addEventListener("click", () => { const f = songList.find((x) => x.s.audio); if (f) playSong(f.m.id, { queue: true, restart: true }); });
    $("#npToggle").addEventListener("click", togglePlay);
    $("#npClose").addEventListener("click", () => { audio.pause(); player.id = null; np.hidden = true; syncUI(); $$(".wave i.on").forEach((i) => i.classList.remove("on")); });
    $("#npBar").addEventListener("click", (e) => { const r = e.currentTarget.getBoundingClientRect(); seekTo((e.clientX - r.left) / r.width); });
  }

  /* =========================================================
     04 · HALITE
     ========================================================= */
  function ownerCell(id, compact) {
    if (modelById.has(id)) { const m = modelById.get(id); return `${ico(m.lab)}<span>${esc(m.name)}</span>`; }
    const x = extraById.get(id);
    if (x && x.lab === "human") return `${ico("human")}<span>${esc(x.name)}</span>${compact ? "" : ' <span class="tag tag--human">human</span>'}`;
    if (x) return `${ico(x.lab)}<span>${esc(x.name)}</span>${compact ? "" : ' <span class="tag tag--base">baseline</span>'}`;
    return `<span>${esc(id)}</span>`;
  }
  const shortName = (id) => { const n = nameOf(id); return n.replace(/\s*\((#2 World|2026 Bot|2017 Bot)\)/, (s, a) => (a === "#2 World" ? "" : " '" + a.slice(2, 4))).replace("Halite II ", ""); };

  function renderHaliteTable() {
    $("#haliteDesc").textContent = `${H.total_matches || replays.length} matches on the official 2017 Two Sigma engine — ${replays.filter((r) => r.num_players === 2).length} duels and ${replays.filter((r) => r.num_players === 4).length} four-way brawls. Model bots fight human legends and the starter bot; ranking is conservative TrueSkill. Click a bot to filter its replays.`;
    const lo = Math.min(...haliteLB.map((b) => b.mu - 3 * b.sigma)), hi = Math.max(...haliteLB.map((b) => b.mu + 3 * b.sigma));
    const span = hi - lo || 1;
    const P = (v) => ((v - lo) / span) * 100;
    const t = $("#haliteTable");
    t.tHead.innerHTML = `<tr><th>#</th><th>Bot</th><th>Commander</th><th class="num">TrueSkill</th><th>μ ± 3σ</th><th class="num">Win rate</th><th class="num col-split">1v1 · FFA</th><th class="num">Avg place</th><th class="num col-ships">Ships</th><th class="num col-dmg">Damage</th></tr>`;
    t.tBodies[0].innerHTML = haliteLB.map((b, i) => {
      const x = extraById.get(b.id);
      const cls = x ? (x.lab === "human" ? "is-human" : "is-base") : "";
      return `<tr class="clickable ${cls}" data-bot="${esc(b.id)}" tabindex="0" title="Show ${esc(b.bot_name)} replays">
        <td class="rank rank--${i + 1}">${pad(i + 1)}</td>
        <td><b>${esc(b.bot_name)}</b> <span class="tag">${esc(b.lang || "")}</span></td>
        <td><div class="who" style="min-width:170px">${ownerCell(b.id)}</div></td>
        <td class="num"><span class="ts" style="color:${b.rank_score > 0 ? heat(Math.min(10, b.rank_score / 3.2)) : "var(--dim)"}">${b.rank_score.toFixed(2)}</span></td>
        <td><div class="ci" title="μ ${b.mu} · σ ${b.sigma}"><div class="ci__axis"></div><div class="ci__range" style="left:${P(b.mu - 3 * b.sigma)}%;width:${P(b.mu + 3 * b.sigma) - P(b.mu - 3 * b.sigma)}%"></div><div class="ci__mu" style="left:${P(b.mu)}%"></div><div class="ci__rs" style="left:${P(b.rank_score)}%"></div></div></td>
        <td class="num wr">${b.win_rate.toFixed(1)}%<small>${b.wins}/${b.games}</small></td>
        <td class="num wr col-split">${b.wins_2p}/${b.games_2p} · ${b.wins_4p}/${b.games_4p}</td>
        <td class="num wr">${b.avg_rank.toFixed(2)}</td>
        <td class="num wr col-ships">${fmtK(b.avg_ships)}</td>
        <td class="num wr col-dmg">${fmtK(b.avg_damage)}</td>
      </tr>`;
    }).join("");
    t.tBodies[0].addEventListener("click", (e) => { const tr = e.target.closest("tr[data-bot]"); if (tr) filterBot(tr.dataset.bot); });
    t.tBodies[0].addEventListener("keydown", (e) => { const tr = e.target.closest("tr[data-bot]"); if (tr && e.key === "Enter") filterBot(tr.dataset.bot); });
  }

  const rState = { mode: "all", bot: "", sort: "id", pair: null, current: null, limit: 90, list: [] };

  function filteredReplays() {
    let l = replays.filter((r) => {
      if (rState.mode !== "all" && r.num_players !== +rState.mode) return false;
      if (rState.bot && !r.players.some((p) => p.bot_id === rState.bot)) return false;
      if (rState.pair && !(r.num_players === 2 && rState.pair.every((id) => r.players.some((p) => p.bot_id === id)))) return false;
      return true;
    });
    if (rState.sort === "long") l = l.slice().sort((a, b) => b.turns - a.turns);
    else if (rState.sort === "short") l = l.slice().sort((a, b) => a.turns - b.turns);
    return l;
  }
  const matchNo = (r) => (/(\d+)/.exec(r.id) || [0, r.id])[1];

  function renderReplayList() {
    rState.list = filteredReplays();
    const shown = rState.list.slice(0, rState.limit);
    const ul = $("#replayList");
    ul.innerHTML = shown.map((r) => {
      const ps = r.players.map((p, i) => ({ ...p, col: PLAYER_COLORS[i % 4] })).sort((a, b) => a.rank - b.rank);
      return `<li class="ritem ${rState.current === r.id ? "is-on" : ""}" data-id="${esc(r.id)}" tabindex="0">
        <div class="ritem__id"><b>${esc(matchNo(r))}</b>${r.num_players === 2 ? "1v1" : "FFA"}</div>
        <div>
          <div class="ritem__players">${ps.map((p) => `<span class="${p.rank === 1 ? "win" : ""}"><i style="background:${p.col}"></i>${p.rank === 1 ? CROWN : ""}${esc(shortName(p.bot_id))}</span>`).join("")}</div>
          <div class="ritem__meta">${r.dims[0]}×${r.dims[1]} · ${r.turns} turns</div>
        </div>
      </li>`;
    }).join("") + (rState.list.length > shown.length ? `<li><button class="btn btn--ghost rlist__more" id="moreReplays">Show ${Math.min(90, rState.list.length - shown.length)} more of ${rState.list.length - shown.length}</button></li>` : "")
      + (rState.list.length ? "" : `<li class="empty">No matches for this filter.</li>`);
    const note = $("#h2hNote");
    if (rState.pair) {
      const [a, b] = rState.pair;
      note.hidden = false;
      note.innerHTML = `<span>Rivalry: <b>${esc(shortName(a))}</b> vs <b>${esc(shortName(b))}</b> · ${rState.list.length} duels</span><button id="clearPair">Clear ×</button>`;
    } else note.hidden = true;
  }

  function renderBotSelect() {
    $("#replayBot").innerHTML = `<option value="">All bots</option>` + haliteLB.map((b) => `<option value="${esc(b.id)}">${esc(b.bot_name)} — ${esc(nameOf(b.id))}</option>`).join("");
  }

  let viewerCleanup = null, mountToken = 0;
  async function selectReplay(id, opts = {}) {
    const r = replays.find((x) => x.id === id); if (!r) return;
    rState.current = id;
    $$(".ritem").forEach((li) => li.classList.toggle("is-on", li.dataset.id === id));
    if (opts.scrollList) { const li = $(`.ritem[data-id="${CSS.escape(id)}"]`); if (li) li.scrollIntoView({ block: "nearest" }); }
    const winner = r.players.find((p) => p.rank === 1);
    $("#replayTitle").textContent = `Match ${matchNo(r)} · ${r.num_players === 2 ? "1v1 duel" : "4-player free-for-all"}`;
    $("#replaySub").innerHTML = `${r.dims[0]}×${r.dims[1]} map · ${r.turns} turns · winner <b style="color:var(--text)">${esc(winner ? nameOf(winner.bot_id) : "—")}</b>`;
    $("#replayResult").innerHTML = `<table><thead><tr><th>Place</th><th>Bot</th><th class="col-cmd">Commander</th><th class="num">Ships built</th><th class="num">Damage</th></tr></thead><tbody>${r.players.map((p, i) => ({ ...p, col: PLAYER_COLORS[i % 4] })).sort((a, b) => a.rank - b.rank).map((p) => `<tr><td class="mono">${p.rank === 1 ? CROWN + " 1st" : ["", "", "2nd", "3rd", "4th"][p.rank] || p.rank}</td><td><span class="swatch" style="background:${p.col}"></span>${esc(p.bot_name)}</td><td class="col-cmd"><div class="who" style="min-width:0">${ownerCell(p.bot_id, true)}</div></td><td class="num">${fmtK(p.ships_produced)}</td><td class="num">${fmtK(p.damage)}</td></tr>`).join("")}</tbody></table>`;

    const token = ++mountToken;
    if (viewerCleanup) { try { viewerCleanup(); } catch (_) {} viewerCleanup = null; }
    const container = $("#viewer");
    container.innerHTML = "";
    const host = document.createElement("div");
    container.appendChild(host);
    if (typeof window.mountHaliteViewer !== "function") { host.innerHTML = `<div class="hlt-loading">Replay viewer unavailable.</div>`; return; }
    try {
      const cleanup = await window.mountHaliteViewer(host, r.file);
      if (token !== mountToken) { try { cleanup(); } catch (_) {} host.remove(); return; }
      viewerCleanup = cleanup;
    } catch (e) {
      if (token === mountToken) host.innerHTML = `<div class="hlt-loading">Failed to load replay.</div>`;
    }
  }

  function stepReplay(d) {
    const l = rState.list; if (!l.length) return;
    const i = l.findIndex((r) => r.id === rState.current);
    const n = l[(i + d + l.length) % l.length];
    ensureVisible(n.id);
    selectReplay(n.id, { scrollList: true });
  }
  function ensureVisible(id) {
    const i = rState.list.findIndex((r) => r.id === id);
    if (i >= rState.limit) { rState.limit = i + 20; renderReplayList(); }
  }

  function filterBot(id) {
    rState.bot = id; rState.pair = null; rState.limit = 90;
    $("#replayBot").value = id;
    renderReplayList();
    if (rState.list[0]) selectReplay(rState.list[0].id);
    $(".war").scrollIntoView({ behavior: REDUCED ? "auto" : "smooth", block: "start" });
  }

  function bindHalite() {
    $("#replayMode").addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      rState.mode = b.dataset.mode; rState.limit = 90;
      if (rState.mode === "4") rState.pair = null;
      $$("#replayMode button").forEach((x) => x.classList.toggle("is-on", x === b));
      renderReplayList();
    });
    $("#replayBot").addEventListener("change", (e) => { rState.bot = e.target.value; rState.limit = 90; renderReplayList(); });
    $("#replaySort").addEventListener("change", (e) => { rState.sort = e.target.value; renderReplayList(); });
    $("#replayList").addEventListener("click", (e) => {
      if (e.target.closest("#moreReplays")) { rState.limit += 90; renderReplayList(); return; }
      const li = e.target.closest(".ritem"); if (li) selectReplay(li.dataset.id);
    });
    $("#replayList").addEventListener("keydown", (e) => { const li = e.target.closest(".ritem"); if (li && e.key === "Enter") selectReplay(li.dataset.id); });
    $("#h2hNote").addEventListener("click", (e) => { if (e.target.closest("#clearPair")) { rState.pair = null; renderReplayList(); } });
    $("#replayPrev").addEventListener("click", () => stepReplay(-1));
    $("#replayNext").addEventListener("click", () => stepReplay(1));
    $("#replayRand").addEventListener("click", () => { const l = rState.list; if (!l.length) return; const r = l[Math.floor(Math.random() * l.length)]; ensureVisible(r.id); selectReplay(r.id, { scrollList: true }); });

    // Lazy-mount the first replay when the theatre scrolls into view
    const initial = (() => {
      const score = (r) => r.players.reduce((a, p) => a + ((haliteById.get(p.bot_id) || {}).rank_score || 0), 0);
      const quads = replays.filter((r) => r.num_players === 4 && r.turns >= 150);
      return (quads.length ? quads : replays).slice().sort((a, b) => score(b) - score(a))[0];
    })();
    if (!initial) return;
    let mounted = false;
    const go = () => { if (mounted) return; mounted = true; if (!rState.current) { ensureVisible(initial.id); selectReplay(initial.id, { scrollList: false }); } };
    if ("IntersectionObserver" in window) {
      const io = new IntersectionObserver((ents) => { if (ents.some((e) => e.isIntersecting)) { io.disconnect(); go(); } }, { rootMargin: "300px 0px" });
      io.observe($("#viewer"));
    } else go();
  }

  function renderH2H() {
    const bots = haliteLB.map((b) => b.id);
    const rec = {};
    bots.forEach((a) => { rec[a] = {}; bots.forEach((b) => (rec[a][b] = { w: 0, g: 0 })); });
    replays.forEach((r) => {
      if (r.num_players !== 2) return;
      const [p, q] = r.players;
      if (!rec[p.bot_id] || !rec[q.bot_id]) return;
      rec[p.bot_id][q.bot_id].g++; rec[q.bot_id][p.bot_id].g++;
      if (p.rank === 1) rec[p.bot_id][q.bot_id].w++; else rec[q.bot_id][p.bot_id].w++;
    });
    const grid = $("#h2h");
    grid.style.gridTemplateColumns = `minmax(150px,auto) repeat(${bots.length}, minmax(34px, 1fr))`;
    let html = `<div></div>` + bots.map((b) => `<div class="h2h__col">${esc(shortName(b))}</div>`).join("");
    bots.forEach((a) => {
      html += `<div class="h2h__row">${ico(labOf(a))}${esc(shortName(a))}</div>`;
      bots.forEach((b) => {
        if (a === b) { html += `<div class="h2h__cell h2h__cell--self"></div>`; return; }
        const { w, g } = rec[a][b];
        if (!g) { html += `<div class="h2h__cell h2h__cell--none">·</div>`; return; }
        const p = w / g;
        const bg = p >= 0.5 ? `rgba(255,74,28,${(0.18 + (p - 0.5) * 1.5).toFixed(2)})` : `rgba(99,140,170,${(0.12 + (0.5 - p) * 0.7).toFixed(2)})`;
        html += `<button class="h2h__cell" style="background:${bg}" data-a="${esc(a)}" data-b="${esc(b)}" data-w="${w}" data-g="${g}" aria-label="${esc(shortName(a))} vs ${esc(shortName(b))}: ${w} of ${g}">${Math.round(p * 100)}</button>`;
      });
    });
    grid.innerHTML = html;
    grid.addEventListener("mousemove", (e) => {
      const c = e.target.closest("button.h2h__cell"); if (!c) return hideTip();
      showTip(e, `<b>${esc(shortName(c.dataset.a))} vs ${esc(shortName(c.dataset.b))}</b><span>${c.dataset.w}–${c.dataset.g - c.dataset.w} in ${c.dataset.g} duel${c.dataset.g > 1 ? "s" : ""}</span>`);
    });
    grid.addEventListener("mouseleave", hideTip);
    grid.addEventListener("click", (e) => {
      const c = e.target.closest("button.h2h__cell"); if (!c) return;
      rState.pair = [c.dataset.a, c.dataset.b]; rState.mode = "2"; rState.bot = ""; rState.limit = 90;
      $("#replayBot").value = "";
      $$("#replayMode button").forEach((x) => x.classList.toggle("is-on", x.dataset.mode === "2"));
      renderReplayList();
      if (rState.list[0]) selectReplay(rState.list[0].id);
      $(".war").scrollIntoView({ behavior: REDUCED ? "auto" : "smooth", block: "start" });
    });
  }

  /* =========================================================
     05 · WEBSITES
     ========================================================= */
  const inFrame = (() => { try { return window.self !== window.top; } catch (_) { return true; } })();
  function switchSite(id) {
    const entry = sites[id];
    if (inFrame) window.parent.postMessage({ type: "dragonmaxing:switch-site", siteId: id }, "*");
    else if (entry && entry.url) window.location.href = entry.url;
  }

  function siteCard(id, w) {
    const m = modelById.get(id) || { name: nameOf(id), lab: labOf(id) };
    const self = id === SELF_ID;
    const st = w.status === "scored" ? "scored" : w.status === "unscored" ? "unscored" : "generate";
    const stLabel = { scored: "Judged", unscored: "Ready to score", generate: "Queued" }[st];
    const path = (w.url || "").replace(/^.*?(runs\/website\/)/, "$1");
    return `<article class="site ${self ? "is-self" : ""}">
      <div class="site__chrome"><i></i><i></i><i></i><span>${esc(path || "dragonmaxing/" + id)}</span></div>
      <div class="site__shot">${w.preview ? `<img src="${esc(w.preview)}" alt="Preview of ${esc(w.title || m.name)} website" loading="lazy">` : `<div class="site__ph"><img src="${esc(B.favicon || "")}" alt=""></div>`}</div>
      <div class="site__body">
        <div class="site__top"><h4 class="site__title">${esc(w.title || "Untitled")}</h4><span class="status status--${st}">${stLabel}</span></div>
        <div class="dcard__by">${ico(m.lab)}<span>${esc(m.name)}</span>${w.time ? `<span class="dcard__time">built in ${esc(w.time)}</span>` : ""}</div>
        <p class="site__sum">${esc(w.summary || "")}</p>
        <div class="site__foot">
          ${st === "scored" ? `<span class="site__score" style="color:${heat(w.score)}">${fmtS(w.score)}<span class="muted" style="font-size:13px"> /10</span></span>` : `<span class="muted mono" style="font-size:12px">${st === "unscored" ? "Awaiting the judges" : ""}</span>`}
          ${self ? `<span class="tag tag--you">You are here</span>` : w.url ? `<button class="btn btn--hot" data-switch="${esc(id)}">Enter site →</button>` : ""}
        </div>
      </div>
    </article>`;
  }

  function renderSites() {
    const entries = Object.entries(sites).filter(([id]) => !boycott.has(id));
    const scored = entries.filter(([, w]) => w.status === "scored" && isNum(w.score)).sort((a, b) => b[1].score - a[1].score);
    const ready = entries.filter(([, w]) => w.status === "unscored" || (w.status === "scored" && !isNum(w.score)));
    const queued = active.filter((m) => !sites[m.id] || (sites[m.id].status !== "scored" && sites[m.id].status !== "unscored"));
    const listed = new Set([...scored, ...ready].map(([id]) => id));
    let html = "";
    html += `<div class="sgroup"><div class="sgroup__head"><h3>Judged</h3><span>${scored.length} scored</span></div>${scored.length ? `<div class="sgrid">${scored.map(([id, w]) => siteCard(id, w)).join("")}</div>` : `<div class="sempty">No site has been judged yet — the panel convenes once the field is in. Composite standings will absorb the first score automatically.</div>`}</div>`;
    html += `<div class="sgroup"><div class="sgroup__head"><h3>Ready to score</h3><span>${ready.length} submitted</span></div>${ready.length ? `<div class="sgrid">${ready.map(([id, w]) => siteCard(id, w)).join("")}</div>` : `<div class="sempty">Nothing waiting on the judges right now.</div>`}</div>`;
    const q = queued.filter((m) => !listed.has(m.id));
    html += `<div class="sgroup"><div class="sgroup__head"><h3>In the queue</h3><span>${q.length} yet to generate</span></div><div class="squeue">${q.map((m) => `<div class="squeue__item ${m.id === SELF_ID ? "is-self" : ""}">${ico(m.lab)}<span>${esc(m.name)}</span>${m.id === SELF_ID ? '<span class="status status--unscored" title="This is the site you are viewing">You are here</span>' : '<span class="status status--generate">Generate</span>'}</div>`).join("")}</div></div>`;
    $("#siteBoard").innerHTML = html;
    $("#siteBoard").addEventListener("click", (e) => { const b = e.target.closest("[data-switch]"); if (b) switchSite(b.dataset.switch); });
  }

  /* =========================================================
     VAULT
     ========================================================= */
  function renderVault() {
    const ids = (D.boycottedIds || []).filter((id) => modelById.has(id) || songs[id] || sites[id]);
    $("#vault").innerHTML = ids.map((id) => {
      const m = modelById.get(id) || { name: nameOf(id), lab: labOf(id) };
      const s = songs[id], w = sites[id];
      const hal = (H.leaderboard || []).find((b) => b.id === id);
      return `<article class="vcard" data-id="${esc(id)}">
        <div class="vcard__img">${m.img ? `<img src="${esc(m.img)}" alt="${esc(m.dragon || "")} by ${esc(m.name)}" loading="lazy">` : ""}</div>
        <div class="vcard__body">
          <div class="vcard__name">${ico(m.lab)}${esc(m.name)}</div>
          ${m.dragon ? `<div class="vcard__dragon">“${esc(m.dragon)}”</div>` : ""}
          <div class="vcard__rows">
            <div><span>3D Dragon</span>${isNum(m.score) ? `<s>${fmtS(m.score)}</s>` : "—"}</div>
            <div><span>30s Song</span>${s ? (isNum(s.score) ? `<s>${fmtS(s.score)}</s>` : "—") : "not entered"}</div>
            <div><span>Website</span>${w ? (isNum(w.score) ? `<s>${fmtS(w.score)}</s>` : esc(w.status || "—")) : "not entered"}</div>
            <div><span>Halite II</span>${hal ? `<s>${hal.rank_score.toFixed(2)}</s>` : "not entered"}</div>
          </div>
          <span class="vcard__stamp">Unranked · archived</span>
        </div>
      </article>`;
    }).join("") || `<div class="sempty">The vault is empty.</div>`;
    $("#vault").addEventListener("click", (e) => { const c = e.target.closest(".vcard"); if (c) openDossier(c.dataset.id); });
  }

  /* =========================================================
     DOSSIER DRAWER
     ========================================================= */
  const drawer = $("#drawer");
  let drawerReturn = null;
  function openDossier(id) {
    const m = modelById.get(id); if (!m) return;
    const r = standingById.get(id);
    const s = songs[id], w = sites[id];
    const hal = (H.leaderboard || []).find((b) => b.id === id);
    const halPos = haliteById.get(id);
    const archived = boycott.has(id);
    let html = `<div class="dos__hero">${m.img ? `<img src="${esc(m.img)}" alt="${esc(m.dragon)} by ${esc(m.name)}">` : ""}</div>
      <div class="dos__body">
        <div class="dos__lab">${ico(m.lab, "ico--lg")} ${esc(labName(m.lab))}${archived ? ' <span class="tag">archived</span>' : ""}</div>
        <h3 class="dos__name" id="dossierName">${esc(m.name)}</h3>
        ${archived ? `<div class="dos__comp" style="background:rgba(243,241,236,.04);border-color:var(--line)"><span>No longer covered · excluded from leaderboard rankings.</span></div>`
          : r ? `<div class="dos__comp"><b class="dos__num" style="color:${heat(r.composite)}">${fmtC(r.composite)}</b><span>Composite · ranked <b>#${r.rank}</b> of ${standings.length} across ${r.covered} benchmark${r.covered > 1 ? "s" : ""}</span></div>` : ""}
        <div class="dos__block">
          <h4>3D Dragon <em>${fmtS(m.score)}</em></h4>
          <div class="t">${esc(m.dragon || "—")}</div>
          <p>${esc(m.summary || "")}</p>
          <div class="dos__kv"><div><span>Rank</span><b>${dragonRank.has(id) ? "#" + dragonRank.get(id) : "—"}</b></div><div><span>Build</span><b>${esc(m.time || "—")}</b></div><div><span>Date</span><b>${esc((m.date || "—").slice(5))}</b></div></div>
        </div>
        <div class="dos__block">
          <h4>30s Song <em>${s ? (s.audio ? fmtS(s.score) : "DNF") : "—"}</em></h4>
          ${s ? `<div class="dos__row"><span class="t">${esc(s.title)}</span>${s.audio ? `<button class="btn btn--hot" data-play="${esc(id)}">${ICON_PLAY}Play</button>` : ""}<span class="muted mono" style="font-size:12px">${esc(s.duration || "")}</span></div><p>${esc(s.summary || "")}</p>` : `<p>Not yet composed — in the queue.</p>`}
        </div>
        <div class="dos__block">
          <h4>Halite II <em>${hal ? hal.rank_score.toFixed(2) : "—"}</em></h4>
          ${hal ? `<div class="t">${esc(hal.bot_name)} <span class="tag">${esc(hal.lang || "")}</span></div><div class="dos__kv"><div><span>Rank</span><b>${halPos ? "#" + halPos.pos : "—"}</b></div><div><span>Win rate</span><b>${hal.win_rate.toFixed(1)}%</b></div><div><span>Games</span><b>${hal.games}</b></div></div><div class="dos__row" style="margin-top:12px"><button class="btn" data-halite="${esc(id)}">Watch its replays →</button></div>` : `<p>No tournament entry.</p>`}
        </div>
        <div class="dos__block">
          <h4>Website Design <em>${w && isNum(w.score) ? fmtS(w.score) : "—"}</em></h4>
          ${w ? `<div class="t">${esc(w.title || "")}</div><p>${esc(w.summary || "")}</p>${id !== SELF_ID && w.url ? `<div class="dos__row" style="margin-top:12px"><button class="btn btn--hot" data-switch="${esc(id)}">Enter site →</button></div>` : ""}` : `<p>${id === SELF_ID ? "You're looking at it." : "Not yet generated — in the queue."}</p>`}
        </div>
      </div>`;
    $("#dossier").innerHTML = html;
    drawerReturn = document.activeElement;
    drawer.hidden = false;
    document.body.style.overflow = "hidden";
    $(".drawer__panel", drawer).scrollTop = 0;
    syncUI();
    $(".drawer__x", drawer).focus();
  }
  function closeDossier() { drawer.hidden = true; document.body.style.overflow = ""; if (drawerReturn && drawerReturn.focus) drawerReturn.focus(); }
  drawer.addEventListener("click", (e) => {
    if (e.target.closest("[data-close]")) return closeDossier();
    const p = e.target.closest("[data-play]"); if (p) return playSong(p.dataset.play);
    const h = e.target.closest("[data-halite]"); if (h) { closeDossier(); return filterBot(h.dataset.halite); }
    const s = e.target.closest("[data-switch]"); if (s) return switchSite(s.dataset.switch);
  });

  /* Global keys */
  document.addEventListener("keydown", (e) => {
    if (!lb.hidden) {
      if (e.key === "Escape") closeLightbox();
      else if (e.key === "ArrowLeft") { stepDragon(-1); renderLightbox(); }
      else if (e.key === "ArrowRight") { stepDragon(1); renderLightbox(); }
      return;
    }
    if (!drawer.hidden && e.key === "Escape") closeDossier();
  });

  /* =========================================================
     NAV + REVEAL
     ========================================================= */
  function bindNav() {
    const links = $$("[data-nav]");
    if (!("IntersectionObserver" in window)) return;
    const io = new IntersectionObserver((ents) => {
      ents.forEach((e) => { if (e.isIntersecting) links.forEach((a) => a.classList.toggle("is-active", a.dataset.nav === e.target.id)); });
    }, { rootMargin: "-40% 0px -55% 0px" });
    $$("[data-section]").forEach((s) => io.observe(s));
  }
  function bindReveal() {
    const els = $$(".shead, .overall__table, .scatter, .labs, .stage, .recital, .war, .h2h, .sgroup, .vault, #haliteTable");
    if (REDUCED || !("IntersectionObserver" in window)) return;
    els.forEach((el) => el.classList.add("reveal"));
    const io = new IntersectionObserver((ents) => {
      ents.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("is-in"); io.unobserve(e.target); } });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.01 });
    els.forEach((el) => io.observe(el));
  }

  /* ---------------- footer ---------------- */
  function renderFoot() {
    const dates = [...models.map((m) => m.date), ...Object.values(songs).map((s) => s.date), ...Object.values(sites).map((s) => s.date)].filter(Boolean).sort();
    $("#footMeta").textContent = `Data through ${dates[dates.length - 1] || "—"} · Halite II snapshot ${H.updated_at || "—"} · ${standings.length} ranked · ${boycott.size} archived`;
  }

  /* ---------------- boot ---------------- */
  function safe(fn, name) { try { fn(); } catch (e) { console.warn(`[DragonMaxing] ${name} failed:`, e); } }
  safe(renderHero, "hero");
  safe(embers, "embers");
  safe(renderOverall, "overall"); safe(bindOverall, "overall-bind");
  safe(renderScatter, "scatter"); safe(renderLabs, "labs");
  safe(renderDragonLabs, "dragon-labs"); safe(renderDragonGrid, "dragons"); safe(bindDragons, "dragons-bind");
  safe(renderSongs, "songs"); safe(bindSongs, "songs-bind");
  safe(renderHaliteTable, "halite"); safe(renderBotSelect, "halite-bots"); safe(renderReplayList, "replays"); safe(bindHalite, "halite-bind"); safe(renderH2H, "h2h");
  safe(renderSites, "sites"); safe(renderVault, "vault"); safe(renderFoot, "foot");
  safe(bindNav, "nav"); safe(bindReveal, "reveal");
})();
