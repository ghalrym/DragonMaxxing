/* DragonMaxing — "The Hoard" · app logic. Offline-safe: only uses the four benchmark scripts. */
(function () {
  "use strict";
  const D = window.DRAGONMAXING_DATA || { models: [], songs: {}, websites: {}, boycottedIds: [], logos: {}, haliteExtraBots: [], branding: {} };
  const H = window.HALITE2_DATA || { leaderboard: [], replays: [], total_matches: 0 };
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const num = (v) => typeof v === "number" && isFinite(v);
  const fmt = (s) => (num(s) ? (Math.abs(s % 1) < 1e-9 ? s.toFixed(1) : String(Number(s.toFixed(2)))) : "—");
  const LAB = { openai: "OpenAI", anthropic: "Anthropic", google: "Google", amazon: "Amazon", qwen: "Qwen", xai: "xAI", moonshot: "Moonshot", zhipu: "Zhipu", mistral: "Mistral", strata: "Strata", meta: "Meta", human: "Human", halite: "Halite" };
  const labName = (l) => LAB[l] || l;
  const logo = (lab) => `<span class="lg" title="${esc(labName(lab))}">${(D.logos && D.logos[lab]) || ""}</span>`;
  const PCOL = ["#bd00db", "#63ceca", "#ffbe00", "#c5ec98"];

  /* heat ramp: ash → vermilion → gold */
  const mix = (a, b, t) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
  const ASH = [96, 96, 112], EMB = [255, 74, 28], GLD = [255, 205, 90];
  function heat(s) {
    const t = Math.max(0, Math.min(1, (s || 0) / 10));
    const c = t < 0.55 ? mix(ASH, EMB, t / 0.55) : mix(EMB, GLD, (t - 0.55) / 0.45);
    return `rgb(${c[0]},${c[1]},${c[2]})`;
  }
  const secs = (s) => { if (!s) return Infinity; const m = /(\d+)\s*m/.exec(s), x = /(\d+)\s*s/.exec(s); return (m ? +m[1] * 60 : 0) + (x ? +x[1] : 0); };
  const mmss = (t) => { if (!isFinite(t)) return "0:00"; t = Math.max(0, Math.round(t)); return Math.floor(t / 60) + ":" + String(t % 60).padStart(2, "0"); };

  /* ---------- derive data ---------- */
  const boy = new Set(D.boycottedIds || []);
  const models = D.models || [];
  const byId = Object.fromEntries(models.map((m) => [m.id, m]));
  const extras = Object.fromEntries((D.haliteExtraBots || []).map((b) => [b.id, b]));
  const songs = D.songs || {};
  const sites = D.websites || {};
  const hlRank = {}; (H.leaderboard || []).forEach((b, i) => (hlRank[b.id] = { rank: i + 1, bot: b }));

  const E = models.map((m) => {
    const s = songs[m.id], w = sites[m.id];
    const sc = {
      dragon: m.status === "scored" && num(m.score) ? m.score : null,
      song: s && s.status === "scored" && num(s.score) ? s.score : null,
      web: w && w.status === "scored" && num(w.score) ? w.score : null,
    };
    const vals = [sc.dragon, sc.song, sc.web].filter(num);
    return { m, ...sc, n: vals.length, avg: vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : null, boy: boy.has(m.id), hl: hlRank[m.id] || null };
  });
  const active = E.filter((e) => !e.boy);
  const overall = active.filter((e) => e.n > 0).sort((a, b) => b.avg - a.avg || b.n - a.n || (b.dragon || 0) - (a.dragon || 0));
  overall.forEach((e, i) => (e.rank = i + 1));
  const dragonsRanked = active.filter((e) => e.dragon != null).sort((a, b) => b.dragon - a.dragon || secs(a.m.time) - secs(b.m.time));
  dragonsRanked.forEach((e, i) => (e.drank = i + 1));

  const botInfo = (id, fallbackName) => {
    const m = byId[id], x = extras[id];
    return { name: m ? m.name : x ? x.name : fallbackName || id, lab: m ? m.lab : x ? x.lab : "human", human: !m && !!x && x.lab === "human", base: !m && !!x && x.lab !== "human" };
  };

  /* ---------- hero ---------- */
  $("#tagline").textContent = (D.branding && D.branding.tagline) || "AI model benchmarks.";
  const songsWithAudio = Object.values(songs).filter((s) => s.audio).length;
  const stats = [
    [active.length, "models"],
    [dragonsRanked.length, "dragons"],
    [songsWithAudio, "tracks"],
    [H.total_matches || (H.replays || []).length, "battles"],
    [Object.keys(sites).length, "designs"],
  ];
  $("#heroStats").innerHTML = stats.map(([n, l]) => `<div><dd data-count="${n}">0</dd><dt>${l}</dt></div>`).join("");

  const top3 = overall.slice(0, 3);
  const order = top3.length === 3 ? [top3[1], top3[0], top3[2]] : top3;
  $("#throne").innerHTML = order.map((e) => `
    <a class="pod p${e.rank}" href="#overall" data-id="${esc(e.m.id)}">
      <div class="bg" style="background-image:url('${esc(e.m.img)}')"></div>
      <span class="rk">${e.rank}</span>${e.rank === 1 ? '<span class="crown">APEX</span>' : ""}
      <div class="meta"><div class="l">${logo(e.m.lab)} ${esc(labName(e.m.lab))}</div><h4>${esc(e.m.name)}</h4>
      <div class="avg" style="color:${heat(e.avg)}">${fmt(e.avg)}<small>AVG / 10</small></div></div>
    </a>`).join("");

  const tk = active.map((e) => `<span class="tk">${logo(e.m.lab)} <b>${esc(e.m.name)}</b> <em>${e.avg != null ? fmt(e.avg) : "—"}</em></span>`).join("");
  $("#ticker").innerHTML = tk + tk;

  /* ---------- champions ---------- */
  (function () {
    const out = [];
    if (overall[0]) out.push(["Overall apex", overall[0].m.name, `avg ${fmt(overall[0].avg)} · ${overall[0].n} benchmarks`, overall[0].m.img, "#overall"]);
    if (dragonsRanked[0]) out.push(["Best dragon", dragonsRanked[0].m.dragon, `${dragonsRanked[0].m.name} · ${fmt(dragonsRanked[0].dragon)}`, dragonsRanked[0].m.img, "#dragon"]);
    const sl = active.filter((e) => e.song != null && songs[e.m.id].audio).sort((a, b) => b.song - a.song)[0];
    if (sl) out.push(["Best track", songs[sl.m.id].title, `${sl.m.name} · ${fmt(sl.song)}`, null, "#song", "♪"]);
    const hb = (H.leaderboard || []).find((b) => byId[b.id] && !boy.has(b.id));
    if (hb) out.push(["Top Halite model", `${hb.bot_name}`, `${byId[hb.id].name} · ${hb.rank_score.toFixed(1)} rank`, null, "#halite", "⚔"]);
    $("#champs").innerHTML = out.map((c) => `<a class="champ rv" href="${c[4]}"><div class="th" style="${c[3] ? `background-image:url('${esc(c[3])}')` : ""}">${c[5] || ""}</div><div class="tx"><small>${esc(c[0])}</small><b>${esc(c[1])}</b><span>${esc(c[2])}</span></div></a>`).join("");
  })();

  /* ---------- overall ---------- */
  const ov = { lab: "all" };
  function scCell(label, v) {
    return num(v)
      ? `<div class="sc" data-l="${label}"><b style="color:${heat(v)}">${fmt(v)}</b><span class="bar" style="--w:${v * 10}%;--c:${heat(v)}"><i></i></span></div>`
      : `<div class="sc na" data-l="${label}"><b>—</b><span class="bar" style="--w:0%"><i></i></span></div>`;
  }
  function renderOverall() {
    const labs = Array.from(new Set(overall.map((e) => e.m.lab)));
    $("#overallTools").innerHTML = `<span class="tb-label">Lab</span><button class="chip ${ov.lab === "all" ? "on" : ""}" data-lab="all">All</button>` +
      labs.map((l) => `<button class="chip ${ov.lab === l ? "on" : ""}" data-lab="${l}">${logo(l)}${esc(labName(l))}</button>`).join("");
    const rows = overall.filter((e) => ov.lab === "all" || e.m.lab === ov.lab);
    $("#overallBoard").innerHTML = rows.length ? rows.map((e) => `
      <div class="orow ${e.rank <= 3 ? "top3" : ""}" style="--c:${heat(e.avg)}" data-id="${esc(e.m.id)}" tabindex="0" role="button" aria-label="${esc(e.m.name)} overall rank ${e.rank}">
        <div class="rank">${e.rank}</div>
        <div class="who"><div class="thumb" style="background-image:url('${esc(e.m.img)}')"></div>
          <div class="nm"><b>${esc(e.m.name)}</b><span>${logo(e.m.lab)}${esc(labName(e.m.lab))}${e.hl ? `<i class="hl-badge">HALITE #${e.hl.rank}</i>` : ""}</span></div></div>
        <div class="scs">${scCell("3D Dragon", e.dragon)}${scCell("30s Song", e.song)}${scCell("Website", e.web)}</div>
        <div class="avgc"><small>AVG<span class="pips"><u class="${e.n > 0 ? "f" : ""}"></u><u class="${e.n > 1 ? "f" : ""}"></u><u class="${e.n > 2 ? "f" : ""}"></u></span>${e.n}/3</small><b style="color:${heat(e.avg)}">${fmt(e.avg)}</b></div>
      </div>`).join("") : `<div class="empty">No models for this filter.</div>`;
  }
  $("#overallTools").addEventListener("click", (ev) => { const b = ev.target.closest("[data-lab]"); if (b) { ov.lab = b.dataset.lab; renderOverall(); } });
  $("#overallBoard").addEventListener("click", (ev) => { const r = ev.target.closest(".orow"); if (r) gotoDragon(r.dataset.id); });
  $("#overallBoard").addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { const r = ev.target.closest(".orow"); if (r) { ev.preventDefault(); gotoDragon(r.dataset.id); } } });
  $("#throne").addEventListener("click", (ev) => { const p = ev.target.closest(".pod"); if (p) { ev.preventDefault(); gotoDragon(p.dataset.id); } });
  renderOverall();

  /* scatter */
  (function () {
    const pts = active.filter((e) => e.dragon != null && e.song != null);
    const W = 760, Hh = 420, L = 50, R = 20, T = 20, B = 44;
    const x = (v) => L + (v / 10) * (W - L - R), y = (v) => Hh - B - (v / 10) * (Hh - T - B);
    let g = "";
    for (let i = 0; i <= 10; i += 2) {
      g += `<line x1="${x(i)}" x2="${x(i)}" y1="${y(0)}" y2="${y(10)}" stroke="#23232b"/><line x1="${x(0)}" x2="${x(10)}" y1="${y(i)}" y2="${y(i)}" stroke="#23232b"/>`;
      g += `<text x="${x(i)}" y="${Hh - B + 20}" text-anchor="middle">${i}</text><text x="${L - 12}" y="${y(i) + 4}" text-anchor="end">${i}</text>`;
    }
    g += `<rect x="${x(5)}" y="${y(10)}" width="${x(10) - x(5)}" height="${y(5) - y(10)}" fill="rgba(255,74,28,.06)"/><text x="${x(10) - 8}" y="${y(5) - 8}" text-anchor="end" style="fill:#ff7a3d;font-weight:700;letter-spacing:.14em">DUAL THREAT ZONE</text>`;
    g += `<line x1="${x(0)}" y1="${y(0)}" x2="${x(10)}" y2="${y(10)}" stroke="#383843" stroke-dasharray="4 6"/>`;
    g += `<text x="${(L + W - R) / 2}" y="${Hh - 6}" text-anchor="middle" style="letter-spacing:.14em">3D DRAGON SCORE →</text><text transform="translate(14 ${(T + Hh - B) / 2}) rotate(-90)" text-anchor="middle" style="letter-spacing:.14em">30s SONG SCORE →</text>`;
    const dots = pts.map((e) => `<circle class="pt" data-id="${esc(e.m.id)}" cx="${x(e.dragon)}" cy="${y(e.song)}" r="${6 + e.avg * 0.6}" fill="${heat(e.avg)}" fill-opacity=".78" stroke="rgba(0,0,0,.5)"/>`).join("");
    const placed = [];
    const labs = pts.filter((e) => e.avg >= 7 || e.dragon >= 8.5 || e.song >= 8).sort((a, b) => y(a.song) - y(b.song)).map((e) => {
      const right = e.dragon < 8, wd = e.m.name.length * 7.2, px = x(e.dragon) + (right ? 12 : -12) + 0;
      let ty = y(e.song) + 4; const x0 = right ? px : px - wd, x1 = x0 + wd;
      while (placed.some((q) => Math.abs(q.y - ty) < 13 && q.x0 < x1 && q.x1 > x0)) ty += 13;
      placed.push({ y: ty, x0, x1 });
      return `<text class="lab" x="${px}" y="${ty}" text-anchor="${right ? "start" : "end"}">${esc(e.m.name)}</text>`;
    }).join("");
    $("#scatter").innerHTML = `<svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Scatter of dragon score versus song score">${g}${dots}${labs}</svg>`;
    const tip = $("#tip");
    const sv = $("#scatter");
    sv.addEventListener("mousemove", (ev) => {
      const c = ev.target.closest(".pt");
      if (!c) { tip.hidden = true; return; }
      const e = byId[c.dataset.id], en = E.find((q) => q.m.id === c.dataset.id);
      tip.innerHTML = `<b>${esc(e.name)}</b>Dragon ${fmt(en.dragon)} · Song ${fmt(en.song)}<br>Avg ${fmt(en.avg)}`;
      tip.hidden = false; tip.style.left = Math.min(innerWidth - 250, ev.clientX + 14) + "px"; tip.style.top = ev.clientY + 14 + "px";
    });
    sv.addEventListener("mouseleave", () => (tip.hidden = true));
    sv.addEventListener("click", (ev) => { const c = ev.target.closest(".pt"); if (c) gotoDragon(c.dataset.id); });
    if (!pts.length) $("#scatter").innerHTML = `<div class="empty">No models have both scores yet.</div>`;
  })();

  /* ---------- dragon ---------- */
  const dg = { sort: "score", lab: "all", sel: dragonsRanked[0] ? dragonsRanked[0].m.id : null };
  const dragonList = () => {
    let l = dragonsRanked.filter((e) => dg.lab === "all" || e.m.lab === dg.lab);
    if (dg.sort === "fast") l = l.slice().sort((a, b) => secs(a.m.time) - secs(b.m.time));
    else if (dg.sort === "new") l = l.slice().sort((a, b) => String(b.m.date).localeCompare(String(a.m.date)));
    else if (dg.sort === "name") l = l.slice().sort((a, b) => a.m.name.localeCompare(b.m.name));
    return l;
  };
  function renderStage() {
    const e = dragonsRanked.find((q) => q.m.id === dg.sel);
    if (!e) { $("#dragonStage").innerHTML = ""; return; }
    const m = e.m, C = 2 * Math.PI * 52, list = dragonList(), idx = list.findIndex((q) => q.m.id === m.id);
    $("#dragonStage").innerHTML = `<div class="stage">
      <button class="stage-img" data-zoom aria-label="Enlarge ${esc(m.dragon)}"><div class="blur" style="background-image:url('${esc(m.img)}')"></div><img src="${esc(m.img)}" alt="${esc(m.dragon)} — dragon by ${esc(m.name)}"><span class="zoomhint">⤢ ENLARGE</span></button>
      <div class="stage-info" style="--c:${heat(m.score)}">
        <span class="rbadge">DRAGON RANK #${e.drank} OF ${dragonsRanked.length}</span>
        <h3>${esc(m.dragon)}</h3>
        <div class="by">${logo(m.lab)} ${esc(m.name)} <span style="color:var(--dim)">· ${esc(labName(m.lab))}</span></div>
        <div class="gauge-row">
          <div class="gauge"><svg viewBox="0 0 120 120"><circle class="tr" cx="60" cy="60" r="52"/><circle class="fg" cx="60" cy="60" r="52" stroke-dasharray="0 ${C}" data-d="${(C * m.score) / 10} ${C}"/></svg><b style="color:var(--c)"><span>${fmt(m.score)}<small>/ 10</small></span></b></div>
          <div class="kv"><div><small>Build time</small><b>${esc(m.time || "—")}</b></div><div><small>Date</small><b>${esc(m.date || "—")}</b></div><div><small>Overall</small><b>${e.rank ? "#" + e.rank + " · " + fmt(e.avg) : "—"}</b></div><div><small>Halite II</small><b>${e.hl ? "#" + e.hl.rank + " · " + esc(e.hl.bot.bot_name) : "—"}</b></div></div>
        </div>
        <p class="sum">${esc(m.summary)}</p>
        <div class="stage-nav"><button class="sbtn" data-step="-1" aria-label="Previous">←</button><button class="sbtn" data-step="1" aria-label="Next">→</button><span class="cnt">${idx + 1} / ${list.length} · use ← → keys</span></div>
      </div></div>`;
    requestAnimationFrame(() => requestAnimationFrame(() => { const f = $("#dragonStage .fg"); if (f) f.setAttribute("stroke-dasharray", f.dataset.d); }));
  }
  function renderDragonGrid() {
    const labs = Array.from(new Set(dragonsRanked.map((e) => e.m.lab)));
    $("#dragonTools").innerHTML = `<span class="tb-label">Sort</span><select class="sel" id="dSort"><option value="score">Highest score</option><option value="fast">Fastest build</option><option value="new">Newest</option><option value="name">Name A–Z</option></select>
      <span class="tb-label" style="margin-left:8px">Lab</span><select class="sel" id="dLab"><option value="all">All labs</option>${labs.map((l) => `<option value="${l}">${esc(labName(l))}</option>`).join("")}</select>`;
    $("#dSort").value = dg.sort; $("#dLab").value = dg.lab;
    $("#dragonGrid").innerHTML = dragonList().map((e) => `
      <button class="dcard ${e.m.id === dg.sel ? "sel-on" : ""}" data-id="${esc(e.m.id)}" style="--c:${heat(e.m.score)}">
        <div class="im"><div class="blur" style="background-image:url('${esc(e.m.img)}')"></div><img loading="lazy" src="${esc(e.m.img)}" alt="${esc(e.m.dragon)}"><span class="rk">#${e.drank}</span><span class="scc">${fmt(e.m.score)}</span></div>
        <div class="tx"><b>${esc(e.m.dragon)}</b><span>${logo(e.m.lab)}${esc(e.m.name)} · ${esc(e.m.time || "—")}</span></div>
      </button>`).join("");
  }
  function selectDragon(id, scroll) {
    dg.sel = id; renderStage();
    $$("#dragonGrid .dcard").forEach((c) => c.classList.toggle("sel-on", c.dataset.id === id));
    if (scroll) $("#dragonStage").scrollIntoView({ behavior: "smooth", block: "center" });
  }
  function gotoDragon(id) {
    const e = dragonsRanked.find((q) => q.m.id === id);
    if (!e) return;
    dg.lab = "all"; renderDragonGrid(); selectDragon(id, false);
    $("#dragon").scrollIntoView({ behavior: "smooth", block: "start" });
  }
  $("#dragonTools").addEventListener("change", (ev) => { if (ev.target.id === "dSort") dg.sort = ev.target.value; if (ev.target.id === "dLab") dg.lab = ev.target.value; renderDragonGrid(); renderStage(); });
  $("#dragonGrid").addEventListener("click", (ev) => { const c = ev.target.closest(".dcard"); if (c) selectDragon(c.dataset.id, innerWidth < 1100 ? true : $("#dragonStage").getBoundingClientRect().top < 60 || $("#dragonStage").getBoundingClientRect().bottom > innerHeight); });
  $("#dragonStage").addEventListener("click", (ev) => {
    if (ev.target.closest("[data-zoom]")) { const m = byId[dg.sel]; openLightbox(m.img, `${m.dragon} — ${m.name} · ${fmt(m.score)}/10`); return; }
    const st = ev.target.closest("[data-step]");
    if (st) stepDragon(+st.dataset.step);
  });
  function stepDragon(d) { const l = dragonList(); if (!l.length) return; let i = l.findIndex((q) => q.m.id === dg.sel); i = (i + d + l.length) % l.length; selectDragon(l[i].m.id, false); }
  document.addEventListener("keydown", (ev) => {
    if (!$("#lightbox").hidden && ev.key === "Escape") { closeLightbox(); return; }
    if (/INPUT|SELECT|TEXTAREA/.test((ev.target.tagName || ""))) return;
    const r = $("#dragon").getBoundingClientRect();
    if (r.top < innerHeight * 0.6 && r.bottom > innerHeight * 0.3) { if (ev.key === "ArrowLeft") stepDragon(-1); if (ev.key === "ArrowRight") stepDragon(1); }
  });
  function openLightbox(src, cap) { const lb = $("#lightbox"); $("img", lb).src = src; $("p", lb).textContent = cap; lb.hidden = false; }
  function closeLightbox() { $("#lightbox").hidden = true; }
  $("#lightbox").addEventListener("click", closeLightbox);
  renderDragonGrid(); renderStage();

  /* ---------- songs ---------- */
  const songRows = active.filter((e) => songs[e.m.id]).map((e) => ({ e, s: songs[e.m.id] }))
    .sort((a, b) => (b.s.audio ? 1 : 0) - (a.s.audio ? 1 : 0) || (b.s.score || 0) - (a.s.score || 0));
  const playable = songRows.filter((r) => r.s.audio);
  const hashRng = (str) => { let h = 2166136261; for (const c of str) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return () => ((h = Math.imul(h ^ (h >>> 15), 2246822507) ^ Math.imul(h ^ (h >>> 13), 3266489909)), ((h >>> 0) % 1000) / 1000); };
  const waveHTML = (id) => { const r = hashRng(id); let prev = 0.5; let bars = ""; for (let i = 0; i < 64; i++) { prev = Math.max(0.12, Math.min(1, prev * 0.5 + r() * 0.65 + 0.05 + Math.sin(i / 7) * 0.12)); bars += `<i style="--h:${Math.round(prev * 100)}%;--i:${i}"></i>`; } return bars; };
  const ICON_PLAY = '<svg class="pp" viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg><svg class="ps" viewBox="0 0 24 24"><path d="M6 5h4v14H6zM14 5h4v14h-4z"/></svg>';
  $("#songBoard").innerHTML = songRows.map(({ e, s }, i) => `
    <div class="srow ${s.audio ? "" : "dnf"}" data-id="${esc(e.m.id)}" style="--c:${heat(s.score)}">
      <div class="rank ${i < 3 && s.audio ? "hot" : ""}">${i + 1}</div>
      <button class="pbtn" ${s.audio ? "" : "disabled"} aria-label="Play ${esc(s.title)}">${ICON_PLAY}</button>
      <div class="stitle"><b>${esc(s.title || "Untitled")}</b><span>${logo(e.m.lab)}${esc(e.m.name)}</span></div>
      ${s.audio ? `<div class="wave" aria-label="Waveform, click to seek"><div class="b">${waveHTML(e.m.id)}</div><div class="b on">${waveHTML(e.m.id)}</div></div>` : `<div><span class="dnf-tag">DID NOT FINISH</span></div>`}
      <div class="dur">${esc(s.duration || "—")}</div>
      <div class="tm">${esc(s.time || "—")}</div>
      <div class="sscore" style="color:${heat(s.score)}">${fmt(s.score)}</div>
      <p class="sumline">${esc(s.summary)}</p>
    </div>`).join("");
  const sq = active.filter((e) => !songs[e.m.id]);
  $("#songQueue").innerHTML = sq.map((e) => `<span class="qchip">${logo(e.m.lab)}${esc(e.m.name)}<em>queued</em></span>`).join("") || `<span class="hint">Everyone has composed.</span>`;
  $("#songQueueHint").textContent = `${sq.length} models waiting to be generated`;

  const audio = new Audio(); audio.preload = "none";
  let cur = null, pendingSeek = null;
  const dock = $("#dock");
  function ui() {
    $$(".srow").forEach((r) => { const on = r.dataset.id === cur; r.classList.toggle("playing", on); r.classList.toggle("live", on && !audio.paused); if (!on) $(".wave", r) && $(".wave", r).style.setProperty("--p", "0%"); });
    $("#dkPlay").textContent = audio.paused ? "▶" : "❚❚";
  }
  function playSong(id) {
    const s = songs[id]; if (!s || !s.audio) return;
    if (cur === id) { if (audio.paused) audio.play().catch(() => {}); else audio.pause(); return; }
    cur = id; audio.src = s.audio; audio.play().catch(() => {});
    dock.hidden = false; $("#dkTitle").textContent = s.title; $("#dkModel").textContent = (byId[id] || {}).name || id; $("#dkDur").textContent = s.duration || "0:00";
    ui();
  }
  function stepSong(d) { const ids = playable.map((r) => r.e.m.id); if (!ids.length) return; let i = ids.indexOf(cur); i = i < 0 ? 0 : (i + d + ids.length) % ids.length; playSong(ids[i]); }
  audio.addEventListener("play", ui); audio.addEventListener("pause", ui);
  audio.addEventListener("ended", () => stepSong(1));
  audio.addEventListener("loadedmetadata", () => { if (pendingSeek != null && isFinite(audio.duration)) { audio.currentTime = pendingSeek * audio.duration; pendingSeek = null; } $("#dkDur").textContent = mmss(audio.duration); });
  audio.addEventListener("timeupdate", () => {
    const d = audio.duration || 0, p = d ? audio.currentTime / d : 0;
    const row = $(`.srow[data-id="${CSS.escape(cur || "")}"]`); if (row) $(".wave", row).style.setProperty("--p", (p * 100).toFixed(2) + "%");
    $("#dkSeek").value = Math.round(p * 1000); $("#dkCur").textContent = mmss(audio.currentTime);
  });
  audio.addEventListener("error", () => { $("#dkModel").textContent = "Couldn't load audio"; });
  $("#songBoard").addEventListener("click", (ev) => {
    const row = ev.target.closest(".srow"); if (!row) return;
    const wave = ev.target.closest(".wave");
    if (wave) {
      const r = wave.getBoundingClientRect(), f = Math.max(0, Math.min(1, (ev.clientX - r.left) / r.width));
      if (cur !== row.dataset.id) { pendingSeek = f; playSong(row.dataset.id); } else if (isFinite(audio.duration)) { audio.currentTime = f * audio.duration; if (audio.paused) audio.play().catch(() => {}); }
      return;
    }
    if (ev.target.closest(".pbtn")) playSong(row.dataset.id);
  });
  $("#dkPlay").onclick = () => (audio.paused ? audio.play().catch(() => {}) : audio.pause());
  $("#dkPrev").onclick = () => stepSong(-1); $("#dkNext").onclick = () => stepSong(1);
  $("#dkClose").onclick = () => { audio.pause(); dock.hidden = true; cur = null; ui(); };
  $("#dkSeek").addEventListener("input", (ev) => { if (isFinite(audio.duration)) audio.currentTime = (ev.target.value / 1000) * audio.duration; });

  /* ---------- halite leaderboard ---------- */
  const lb = H.leaderboard || [];
  const maxMu = Math.max(1, ...lb.map((b) => b.mu + 0.5));
  $("#haliteBoard").innerHTML = `<div class="hhead"><span>#</span><span>Bot</span><span>Rank score (μ − 3σ) <span style="color:var(--dim)">· faded = μ</span></span><span>Win %</span><span>W / G</span><span>2P win</span><span>4P win</span><span>Avg rank</span></div>` + lb.map((b, i) => {
    const info = botInfo(b.id, b.bot_name);
    const pct = (v) => Math.max(0, (v / maxMu) * 100);
    const w2 = b.games_2p ? Math.round((b.wins_2p / b.games_2p) * 100) : 0, w4 = b.games_4p ? Math.round((b.wins_4p / b.games_4p) * 100) : 0;
    return `<div class="hrow ${info.human ? "human" : info.base ? "base" : ""}" data-bot="${esc(b.id)}" tabindex="0" role="button" title="Show this bot's replays">
      <div class="rank ${i < 3 ? "hot" : ""}">${i + 1}</div>
      <div class="bot"><b>${logo(info.lab)}${esc(b.bot_name)} <em>${esc(b.lang || "")}</em></b><span>${esc(info.name)}</span></div>
      <div class="hbar-wrap"><div class="hbar" style="--c:${heat(Math.min(10, (b.rank_score / maxMu) * 12))}"><div class="mu" style="width:${pct(b.mu)}%"></div><i style="width:${pct(b.rank_score)}%"></i></div><small>${b.rank_score.toFixed(1)}</small></div>
      <div class="hv">${b.win_rate.toFixed(1)}%<small>win</small></div>
      <div class="hv">${b.wins}/${b.games}<small>${b.errors ? b.errors + " errors" : "0 errors"}</small></div>
      <div class="hv">${w2}%<small>${b.wins_2p}/${b.games_2p}</small></div>
      <div class="hv">${w4}%<small>${b.wins_4p}/${b.games_4p}</small></div>
      <div class="hv">${b.avg_rank.toFixed(2)}<small>avg</small></div>
      <div class="hscore-c hscore">${b.rank_score.toFixed(1)}</div>
    </div>`;
  }).join("");

  /* ---------- replay browser ---------- */
  const rp = { players: "all", bot: "all", sort: "id", sel: null };
  const replays = H.replays || [];
  const rBots = Array.from(new Set(replays.flatMap((r) => r.players.map((p) => p.bot_id))));
  const botLabel = (id) => { const b = lb.find((x) => x.id === id); return b ? `${b.bot_name} (${botInfo(id).name})` : botInfo(id).name; };
  function renderReplayTools() {
    $("#replayTools").innerHTML = `<select class="sel" id="rpP"><option value="all">All sizes</option><option value="2">2-player</option><option value="4">4-player</option></select>
      <select class="sel" id="rpB"><option value="all">Any bot</option>${rBots.sort((a, b) => botLabel(a).localeCompare(botLabel(b))).map((id) => `<option value="${esc(id)}">${esc(botLabel(id))}</option>`).join("")}</select>
      <select class="sel" id="rpS"><option value="id">Match order</option><option value="turns">Longest</option><option value="damage">Most damage</option><option value="ships">Most ships</option></select>`;
    $("#rpP").value = rp.players; $("#rpB").value = rp.bot; $("#rpS").value = rp.sort;
  }
  const rList = () => {
    let l = replays.filter((r) => (rp.players === "all" || r.num_players === +rp.players) && (rp.bot === "all" || r.players.some((p) => p.bot_id === rp.bot)));
    const sum = (r, k) => r.players.reduce((a, p) => a + (p[k] || 0), 0);
    if (rp.sort === "turns") l = l.slice().sort((a, b) => b.turns - a.turns);
    else if (rp.sort === "damage") l = l.slice().sort((a, b) => sum(b, "damage") - sum(a, "damage"));
    else if (rp.sort === "ships") l = l.slice().sort((a, b) => sum(b, "ships_produced") - sum(a, "ships_produced"));
    return l;
  };
  function renderReplayList() {
    const l = rList();
    $("#replayCount").textContent = `${l.length} of ${replays.length} matches`;
    $("#replayList").innerHTML = l.map((r) => {
      const ps = r.players.map((p, i) => `<u class="${p.rank === 1 ? "w" : ""}"><i style="background:${PCOL[i % 4]}"></i>${esc(p.bot_name)}</u>`).join("");
      return `<button class="ritem ${r.id === rp.sel ? "on" : ""}" data-id="${esc(r.id)}" role="option"><div class="t"><b><span class="pc">${r.num_players}P</span>${esc(r.id.toUpperCase())}</b><span>${r.turns} turns · ${r.dims[0]}×${r.dims[1]}</span></div><div class="ps">${ps}</div></button>`;
    }).join("") || `<div class="empty">No matches for this filter.</div>`;
  }
  function renderMatchInfo(r) {
    if (!r) { $("#matchInfo").innerHTML = ""; return; }
    const sorted = r.players.map((p, i) => ({ ...p, i })).sort((a, b) => a.rank - b.rank);
    $("#matchInfo").innerHTML = `<span class="mid">${esc(r.id.toUpperCase())}</span><span class="mm">${r.num_players}-player · ${r.dims[0]}×${r.dims[1]} map<br>${r.turns} turns · seed ${r.seed}</span><div class="pl">${sorted.map((p) => `<span class="pchip ${p.rank === 1 ? "w" : ""}"><i style="background:${PCOL[p.i % 4]}"></i>${esc(p.bot_name)}<em>#${p.rank}</em></span>`).join("")}</div>`;
  }
  let cleanup = null, token = 0, mounted = false, inView = false;
  const host = $("#viewerHost");
  function unmount() { token++; if (cleanup) { try { cleanup(); } catch (_) {} cleanup = null; } mounted = false; host.replaceChildren(Object.assign(document.createElement("div"), { className: "hlt-loading", textContent: "Replay paused — scroll back to resume." })); }
  async function mountReplay() {
    const r = replays.find((x) => x.id === rp.sel); if (!r) return;
    const tok = ++token; if (cleanup) { try { cleanup(); } catch (_) {} cleanup = null; }
    renderMatchInfo(r);
    if (typeof window.mountHaliteViewer !== "function") { host.innerHTML = `<div class="hlt-loading">Replay viewer unavailable.</div>`; return; }
    const el = document.createElement("div"); host.replaceChildren(el); mounted = true;
    try { const c = await window.mountHaliteViewer(el, r.file); if (tok !== token) { c && c(); return; } cleanup = c; } catch (e) { el.innerHTML = `<div class="hlt-loading">Failed to start replay: ${esc(e.message)}</div>`; }
  }
  function selectReplay(id, force) { rp.sel = id; $$("#replayList .ritem").forEach((b) => b.classList.toggle("on", b.dataset.id === id)); if (inView || force) mountReplay(); else renderMatchInfo(replays.find((x) => x.id === id)); }
  rp.sel = (replays.find((r) => r.num_players === 4 && r.turns >= 300) || replays[0] || {}).id;
  renderReplayTools(); renderReplayList(); renderMatchInfo(replays.find((x) => x.id === rp.sel));
  $("#replayTools").addEventListener("change", (ev) => { if (ev.target.id === "rpP") rp.players = ev.target.value; if (ev.target.id === "rpB") rp.bot = ev.target.value; if (ev.target.id === "rpS") rp.sort = ev.target.value; renderReplayList(); $("#replayList").scrollTop = 0; });
  $("#replayList").addEventListener("click", (ev) => { const b = ev.target.closest(".ritem"); if (b) { selectReplay(b.dataset.id, true); if (innerWidth < 1100) host.scrollIntoView({ behavior: "smooth", block: "center" }); } });
  const hOpen = (id) => { rp.bot = id; rp.players = "all"; renderReplayTools(); renderReplayList(); $("#replayList").scrollTop = 0; const first = rList()[0]; if (first) selectReplay(first.id, true); $("#warroom").scrollIntoView({ behavior: "smooth", block: "start" }); };
  $("#haliteBoard").addEventListener("click", (ev) => { const r = ev.target.closest(".hrow"); if (r) hOpen(r.dataset.bot); });
  $("#haliteBoard").addEventListener("keydown", (ev) => { if (ev.key === "Enter") { const r = ev.target.closest(".hrow"); if (r) hOpen(r.dataset.bot); } });
  if ("IntersectionObserver" in window) {
    new IntersectionObserver((es) => { es.forEach((en) => { inView = en.isIntersecting; if (inView && !mounted) mountReplay(); else if (!inView && mounted) unmount(); }); }, { rootMargin: "150px 0px" }).observe($(".theater"));
  } else { inView = true; mountReplay(); }

  /* ---------- websites ---------- */
  function switchSite(id) {
    const e = sites[id];
    try { if (window.parent && window.parent !== window) { window.parent.postMessage({ type: "dragonmaxing:switch-site", siteId: id }, "*"); return; } } catch (_) {}
    if (e && e.url) window.location.href = e.url;
  }
  const wEntries = Object.entries(sites).map(([id, w]) => ({ id, w, m: byId[id] || { name: id, lab: "human" } }));
  const wScored = wEntries.filter((x) => x.w.status === "scored" && num(x.w.score)).sort((a, b) => b.w.score - a.w.score);
  const wReady = wEntries.filter((x) => x.w.status === "unscored" || (x.w.status === "scored" && !num(x.w.score)));
  const wQueue = active.filter((e) => !sites[e.m.id]);
  const wCard = (x, tag) => `<article class="wcard"><div class="pv">${x.w.preview ? `<img loading="lazy" src="${esc(x.w.preview)}" alt="Preview of ${esc(x.w.title)}" onerror="this.remove()">` : ""}<span class="st">${tag}</span></div>
    <div class="bd"><h4>${esc(x.w.title)}</h4><div class="by">${logo(x.m.lab)}${esc(x.m.name)}</div><p class="sum">${esc(x.w.summary)}</p>
    <div class="ft"><span>⏱ ${esc(x.w.time || "—")} · ${esc(x.w.date || "")}</span><button class="btn small primary" data-site="${esc(x.id)}">View live design <b>→</b></button></div></div></article>`;
  $("#webBoard").innerHTML = `
    <div class="wgroup"><h3>Scored leaderboard <small>${wScored.length} judged</small></h3>${wScored.length ? `<div class="wlb">${wScored.map((x, i) => `<div class="wlrow" style="--c:${heat(x.w.score)}"><div class="rank ${i < 3 ? "hot" : ""}">${i + 1}</div><div class="pvt" style="background-image:url('${esc(x.w.preview)}')"></div><div class="stitle"><b>${esc(x.w.title)}</b><span>${logo(x.m.lab)}${esc(x.m.name)}</span></div><div class="sscore" style="color:${heat(x.w.score)}">${fmt(x.w.score)}</div><button class="btn small" data-site="${esc(x.id)}">View design →</button></div>`).join("")}</div>` :
      `<div class="panel" style="margin-top:0"><div class="throne-empty"><div>2</div><div>1</div><div>3</div></div><p class="empty-cap"><b>The throne is empty.</b> No design has been scored yet — once a judge scores one, the ranking appears here and the average joins the overall ledger.</p></div>`}</div>
    <div class="wgroup"><h3>Ready to score <small>${wReady.length} awaiting a judge</small></h3>${wReady.length ? `<div class="wgrid">${wReady.map((x) => wCard(x, "READY TO SCORE")).join("")}</div>` : `<div class="empty">Nothing waiting for a judge.</div>`}</div>
    <div class="wgroup"><h3>Queue <small>${wQueue.length} to generate</small></h3><div class="chips">${wQueue.map((e) => `<span class="qchip">${logo(e.m.lab)}${esc(e.m.name)}<em>generate</em></span>`).join("") || `<span class="hint">Queue is clear.</span>`}</div></div>`;
  $("#webBoard").addEventListener("click", (ev) => { const b = ev.target.closest("[data-site]"); if (b) switchSite(b.dataset.site); });

  /* ---------- archive ---------- */
  $("#archiveGrid").innerHTML = E.filter((e) => e.boy).map((e) => {
    const m = e.m;
    return `<article class="acard"><div class="im"><div class="blur" style="background-image:url('${esc(m.img)}')"></div><img loading="lazy" src="${esc(m.img)}" alt="${esc(m.dragon)}"></div>
      <div><h4>${esc(m.name)}</h4><div class="by">${logo(m.lab)}${esc(labName(m.lab))} · ${esc(m.dragon)}</div>
      <div class="mini"><div><small>Dragon</small><b>${fmt(e.dragon)}</b></div><div><small>Song</small><b>${fmt(e.song)}</b></div><div><small>Build</small><b style="font-size:15px">${esc(m.time)}</b></div></div>
      <p>${esc(m.summary)}</p><span class="stamp">Not ranked</span></div></article>`;
  }).join("") || `<div class="empty">Archive is empty.</div>`;

  /* ---------- footer ---------- */
  $("#footMeta").textContent = `DragonMaxing · ${models.length} models tracked · ${H.total_matches || replays.length} Halite II battles · replay data updated ${H.updated_at || "—"}. Design: “The Hoard”.`;

  /* ---------- delegated image fallbacks ---------- */
  document.addEventListener("error", (ev) => { const t = ev.target; if (t && t.tagName === "IMG" && t.closest(".dcard,.stage-img,.acard")) t.style.opacity = 0.2; }, true);

  /* ---------- reveal, counters, nav spy ---------- */
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  $$(".sec").forEach((s) => s.classList.add("rv"));
  const io = "IntersectionObserver" in window ? new IntersectionObserver((es) => es.forEach((en) => { if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); } }), { threshold: 0.06 }) : null;
  $$(".rv").forEach((el) => (io ? io.observe(el) : el.classList.add("in")));
  const hs = $("#heroStats");
  function countUp() { $$("[data-count]", hs).forEach((el) => { const n = +el.dataset.count; if (reduced) { el.textContent = n; return; } const t0 = performance.now(); (function f(t) { const p = Math.min(1, (t - t0) / 1400); el.textContent = Math.round(n * (1 - Math.pow(1 - p, 3))); if (p < 1) requestAnimationFrame(f); })(t0); }); }
  countUp();
  const links = $$("#nav a");
  const spy = "IntersectionObserver" in window ? new IntersectionObserver((es) => es.forEach((en) => { if (en.isIntersecting) links.forEach((a) => a.classList.toggle("on", a.dataset.sec === en.target.id)); }), { rootMargin: "-40% 0px -55% 0px" }) : null;
  if (spy) $$("main section.sec").forEach((s) => spy.observe(s));

  /* ---------- embers ---------- */
  (function () {
    const cv = $("#embers"); if (!cv || reduced) return;
    const ctx = cv.getContext("2d"); let w, h, ps = [], run = true;
    const size = () => { const d = Math.min(devicePixelRatio || 1, 2); w = cv.width = innerWidth * d; h = cv.height = innerHeight * d; ps = Array.from({ length: Math.round(Math.min(70, innerWidth / 18)) }, () => spawn(true)); };
    const spawn = (init) => ({ x: Math.random() * w, y: init ? Math.random() * h : h + 10, r: (0.6 + Math.random() * 1.8) * (w / innerWidth), v: 0.25 + Math.random() * 0.9, dr: (Math.random() - 0.5) * 0.4, ph: Math.random() * 6.28, a: 0.25 + Math.random() * 0.6 });
    size(); addEventListener("resize", size);
    document.addEventListener("visibilitychange", () => { run = !document.hidden; if (run) loop(); });
    function loop() {
      if (!run) return; ctx.clearRect(0, 0, w, h);
      for (const p of ps) { p.y -= p.v * (w / innerWidth); p.x += p.dr + Math.sin(p.ph += 0.02) * 0.4; if (p.y < -10) Object.assign(p, spawn(false)); const g = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.r * 5); const k = p.a * (0.4 + 0.6 * (p.y / h)); g.addColorStop(0, `rgba(255,190,90,${k})`); g.addColorStop(0.35, `rgba(255,74,28,${k * 0.55})`); g.addColorStop(1, "rgba(255,74,28,0)"); ctx.fillStyle = g; ctx.beginPath(); ctx.arc(p.x, p.y, p.r * 5, 0, 6.283); ctx.fill(); }
      requestAnimationFrame(loop);
    }
    loop();
  })();
})();
