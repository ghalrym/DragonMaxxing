(function () {
  const D = window.DRAGONMAXING_DATA;
  const H = window.HALITE2_DATA;
  if (!D || !H) return;

  const boycott = new Set(D.boycottedIds || []);
  const modelsById = new Map(D.models.map((m) => [m.id, m]));
  const extraBots = new Map((D.haliteExtraBots || []).map((b) => [b.id, b]));

  const $ = (sel, root) => (root || document).querySelector(sel);
  const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtScore(n) {
    if (n == null || Number.isNaN(n)) return "—";
    return Number(n).toFixed(n % 1 === 0 ? 0 : 1);
  }

  function labIcon(lab) {
    const svg = D.logos && D.logos[lab];
    return svg ? `<span class="lab" aria-hidden="true">${svg}</span>` : "";
  }

  function containClass(fit) {
    return fit && String(fit).indexOf("contain") === 0 ? " contain" : "";
  }

  function activeModels() {
    return D.models.filter((m) => !boycott.has(m.id));
  }

  function songOf(id) {
    return D.songs[id] || null;
  }

  function websiteOf(id) {
    return D.websites[id] || null;
  }

  function scoredSong(id) {
    const s = songOf(id);
    return s && s.status === "scored" && typeof s.score === "number" ? s : null;
  }

  function scoredWebsite(id) {
    const w = websiteOf(id);
    return w && w.status === "scored" && typeof w.score === "number" ? w : null;
  }

  function overallRows() {
    return activeModels()
      .map((m) => {
        const parts = [];
        if (typeof m.score === "number") parts.push(m.score);
        const song = scoredSong(m.id);
        if (song) parts.push(song.score);
        const site = scoredWebsite(m.id);
        if (site) parts.push(site.score);
        const mean = parts.length ? parts.reduce((a, b) => a + b, 0) / parts.length : null;
        return { model: m, song, site, mean, events: parts.length };
      })
      .sort((a, b) => {
        if (b.mean !== a.mean) return (b.mean || 0) - (a.mean || 0);
        return (b.model.score || 0) - (a.model.score || 0);
      });
  }

  function dragonRows() {
    return activeModels()
      .slice()
      .sort((a, b) => (b.score || 0) - (a.score || 0));
  }

  function songRows() {
    return activeModels()
      .filter((m) => scoredSong(m.id))
      .map((m) => ({ model: m, song: scoredSong(m.id) }))
      .sort((a, b) => b.song.score - a.song.score);
  }

  function botLabel(id) {
    const model = modelsById.get(id);
    if (model) return model.name;
    const extra = extraBots.get(id);
    if (extra) return extra.name;
    const row = H.leaderboard.find((b) => b.id === id);
    return row ? row.bot_name : id;
  }

  function botLab(id) {
    const model = modelsById.get(id);
    if (model) return model.lab;
    const extra = extraBots.get(id);
    return extra ? extra.lab : "halite";
  }

  function setBrand() {
    const img = $("#brand-logo");
    img.src = D.branding.logo;
    img.alt = D.branding.name;
    document.title = D.branding.name;
  }

  function renderOverall() {
    const rows = overallRows();
    const podium = $("#podium");
    podium.innerHTML = rows.slice(0, 3).map((row, i) => {
      const m = row.model;
      return `<button type="button" class="podium-card${i === 0 ? " lead" : ""}" data-jump="dragons" data-id="${esc(m.id)}">
        <div class="podium-art${containClass(m.fit)}"><img src="${esc(m.img)}" alt="${esc(m.dragon)}"></div>
        <div class="podium-body">
          <div class="podium-rank">${i + 1}</div>
          <div class="podium-name">${esc(m.name)}</div>
          <div class="model-sub">${esc(m.dragon)}</div>
          <div class="podium-score">${fmtScore(row.mean)}</div>
        </div>
      </button>`;
    }).join("");

    $("#overall-table tbody").innerHTML = rows.map((row, i) => {
      const m = row.model;
      const songScore = row.song ? fmtScore(row.song.score) : (songOf(m.id) ? "DNF" : "—");
      const siteScore = row.site ? fmtScore(row.site.score) : (websiteOf(m.id) ? "unscored" : "—");
      const pct = row.mean == null ? 0 : Math.max(0, Math.min(100, (row.mean / 10) * 100));
      return `<tr data-jump="dragons" data-id="${esc(m.id)}">
        <td class="num">${i + 1}</td>
        <td><div class="model-cell">${labIcon(m.lab)}<div><div class="model-name">${esc(m.name)}</div><div class="model-sub">${esc(m.lab)}</div></div></div></td>
        <td class="num">${fmtScore(m.score)}</td>
        <td class="num">${songScore}</td>
        <td class="num hide-sm">${siteScore}</td>
        <td class="num">${fmtScore(row.mean)}</td>
        <td class="hide-sm"><div class="scale" aria-hidden="true"><i style="width:${pct}%"></i></div></td>
      </tr>`;
    }).join("");
  }

  let selectedDragon = null;

  function renderDragonStage(model) {
    selectedDragon = model;
    const stage = $("#dragon-stage");
    if (!model) {
      stage.innerHTML = "";
      return;
    }
    stage.innerHTML = `
      <div class="stage-art${containClass(model.fit)}" data-lightbox="${esc(model.id)}">
        <img src="${esc(model.img)}" alt="${esc(model.dragon)}">
      </div>
      <div class="stage-body">
        <div class="stage-score">${fmtScore(model.score)}</div>
        <div class="stage-title">${esc(model.dragon)}</div>
        <div class="model-cell">${labIcon(model.lab)}<div><div class="model-name">${esc(model.name)}</div><div class="model-sub">${esc(model.time || "—")} · ${esc(model.date || "")}</div></div></div>
        <p class="stage-sum">${esc(model.summary || "")}</p>
      </div>`;
    $$("#dragon-table tbody tr").forEach((tr) => {
      tr.classList.toggle("is-selected", tr.dataset.id === model.id);
    });
    $$("#dragon-grid .card").forEach((card) => {
      card.classList.toggle("is-selected", card.dataset.id === model.id);
    });
  }

  function renderDragons() {
    const rows = dragonRows();
    $("#dragon-table tbody").innerHTML = rows.map((m, i) => `
      <tr data-id="${esc(m.id)}">
        <td class="num">${i + 1}</td>
        <td><div class="model-cell">${labIcon(m.lab)}<div class="model-name">${esc(m.name)}</div></div></td>
        <td class="dragon-name">${esc(m.dragon)}</td>
        <td class="num">${fmtScore(m.score)}</td>
        <td class="num">${esc(m.time || "—")}</td>
      </tr>`).join("");

    $("#dragon-grid").innerHTML = rows.map((m) => `
      <button type="button" class="card" data-id="${esc(m.id)}">
        <div class="card-art${containClass(m.fit)}"><img src="${esc(m.img)}" alt="${esc(m.dragon)}" loading="lazy"></div>
        <div class="card-body">
          <span class="card-score">${fmtScore(m.score)}</span>
          <div class="model-name">${esc(m.dragon)}</div>
          <div class="model-sub">${esc(m.name)}</div>
        </div>
      </button>`).join("");

    renderDragonStage(rows[0] || null);
  }

  const audio = $("#song-audio");
  let currentSongId = null;

  function formatClock(sec) {
    if (!isFinite(sec) || sec < 0) return "0:00";
    const s = Math.floor(sec);
    const m = Math.floor(s / 60);
    const r = s % 60;
    return m + ":" + String(r).padStart(2, "0");
  }

  function updatePlayerUi() {
    const playing = !audio.paused && !audio.ended;
    $("#song-toggle").textContent = playing ? "Pause" : "Play";
    $("#song-toggle").setAttribute("aria-label", playing ? "Pause" : "Play");
    const dur = audio.duration || 0;
    const cur = audio.currentTime || 0;
    $("#song-seek").value = dur ? String(Math.round((cur / dur) * 1000)) : "0";
    $("#song-time").textContent = formatClock(cur) + " / " + formatClock(dur);
  }

  function playSong(id) {
    const song = songOf(id);
    const model = modelsById.get(id);
    if (!song || !song.audio) return;
    currentSongId = id;
    $("#song-player").hidden = false;
    $("#song-now-title").textContent = song.title;
    $("#song-now-model").textContent = model ? model.name : id;
    if (audio.src !== song.audio) {
      audio.src = song.audio;
    }
    audio.play().catch(() => {});
    $$("#song-table tbody tr").forEach((tr) => {
      tr.classList.toggle("is-selected", tr.dataset.id === id);
    });
    updatePlayerUi();
  }

  function renderSongs() {
    const rows = songRows();
    $("#song-table tbody").innerHTML = rows.map((row, i) => {
      const m = row.model;
      const s = row.song;
      const canPlay = Boolean(s.audio);
      return `<tr data-id="${esc(m.id)}">
        <td class="num">${i + 1}</td>
        <td><div class="model-cell">${labIcon(m.lab)}<div class="model-name">${esc(m.name)}</div></div></td>
        <td>${esc(s.title)}</td>
        <td class="num">${fmtScore(s.score)}</td>
        <td class="num hide-sm">${esc(s.duration || "—")}</td>
        <td class="num hide-sm">${esc(s.time || "—")}</td>
        <td>${canPlay ? `<button type="button" class="ghost-btn" data-play="${esc(m.id)}">Play</button>` : `<span class="faint">DNF</span>`}</td>
      </tr>`;
    }).join("");

    const queued = activeModels().filter((m) => !songOf(m.id));
    $("#song-queue").innerHTML = queued.map((m) => `
      <li>${labIcon(m.lab)}<div><div class="model-name">${esc(m.name)}</div><div class="model-sub">generate</div></div></li>
    `).join("") || `<li class="muted">None</li>`;
  }

  function renderHaliteBoard() {
    $("#halite-table tbody").innerHTML = H.leaderboard.map((bot, i) => `
      <tr data-bot="${esc(bot.id)}">
        <td class="num">${i + 1}</td>
        <td><div class="model-cell">${labIcon(botLab(bot.id))}<div><div class="model-name">${esc(bot.bot_name)}</div><div class="model-sub">${esc(botLabel(bot.id))}</div></div></div></td>
        <td class="num">${bot.rank_score.toFixed(2)}</td>
        <td class="num">${bot.mu.toFixed(2)}</td>
        <td class="num">${bot.sigma.toFixed(2)}</td>
        <td class="num">${bot.win_rate.toFixed(1)}</td>
        <td class="num">${bot.wins_2p}/${bot.games_2p}</td>
        <td class="num">${bot.wins_4p}/${bot.games_4p}</td>
        <td class="num">${bot.games}</td>
        <td>${esc(bot.lang)}</td>
      </tr>`).join("");

    const select = $("#replay-bot");
    select.innerHTML = `<option value="">All bots</option>` + H.leaderboard.map((bot) =>
      `<option value="${esc(bot.id)}">${esc(bot.bot_name)}</option>`
    ).join("");
  }

  let cleanupViewer = null;
  let currentReplayId = null;
  let mountToken = 0;

  function filteredReplays() {
    const bot = $("#replay-bot").value;
    const players = $("#replay-players").value;
    return H.replays.filter((match) => {
      if (players && String(match.num_players) !== players) return false;
      if (bot && !match.players.some((p) => p.bot_id === bot)) return false;
      return true;
    });
  }

  function renderReplayList() {
    const matches = filteredReplays();
    $("#replay-count").textContent = matches.length + " matches";
    $("#replay-list").innerHTML = matches.map((match) => {
      const winner = match.players.find((p) => p.rank === 1);
      return `<button type="button" class="replay-item${match.id === currentReplayId ? " is-selected" : ""}" data-replay="${esc(match.id)}" role="option">
        <strong>${esc(match.id)} · ${match.num_players}p · ${match.dims[0]}×${match.dims[1]}</strong>
        <span>${esc(winner ? winner.bot_name : "—")} · ${match.turns} turns</span>
      </button>`;
    }).join("");
  }

  async function stopViewer() {
    if (cleanupViewer) {
      try { cleanupViewer(); } catch (_) {}
      cleanupViewer = null;
    }
    $("#halite-viewer").innerHTML = "";
  }

  async function openReplay(id) {
    const match = H.replays.find((r) => r.id === id);
    if (!match) return;
    currentReplayId = id;
    renderReplayList();
    const lines = match.players
      .slice()
      .sort((a, b) => a.rank - b.rank)
      .map((p) => `${p.rank}. ${p.bot_name} · ${p.ships_produced} ships · ${p.damage} dmg`)
      .join(" · ");
    $("#replay-meta").textContent = `${match.id} · ${match.num_players} players · ${match.turns} turns · ${lines}`;
    const token = ++mountToken;
    await stopViewer();
    if (token !== mountToken) return;
    const cleanup = await window.mountHaliteViewer($("#halite-viewer"), match.file);
    if (token !== mountToken) {
      cleanup();
      return;
    }
    cleanupViewer = cleanup;
  }

  function switchSite(modelId) {
    const entry = websiteOf(modelId);
    if (window.parent && window.parent !== window) {
      window.parent.postMessage({ type: "dragonmaxing:switch-site", siteId: modelId }, "*");
      return;
    }
    if (entry && entry.url) window.location.href = entry.url;
  }

  function renderWebsites() {
    const ready = activeModels()
      .map((m) => ({ model: m, site: websiteOf(m.id) }))
      .filter((row) => row.site);
    $("#website-ready").innerHTML = ready.map((row) => {
      const m = row.model;
      const s = row.site;
      const status = s.status === "scored" ? fmtScore(s.score) : (s.status || "unscored");
      return `<article class="site-card">
        <div class="site-preview">${s.preview ? `<img src="${esc(s.preview)}" alt="${esc(s.title)}">` : ""}</div>
        <div class="site-body">
          <div class="model-cell">${labIcon(m.lab)}<div class="model-name">${esc(m.name)}</div></div>
          <div class="site-title">${esc(s.title)}</div>
          <p class="site-sum">${esc(s.summary || "")}</p>
          <div class="site-actions">
            <span class="badge">${esc(status)}</span>
            <span class="badge">${esc(s.time || "—")}</span>
            <button type="button" class="site-btn" data-site="${esc(m.id)}">View design</button>
          </div>
        </div>
      </article>`;
    }).join("") || `<p class="muted">None ready</p>`;

    const queued = activeModels().filter((m) => !websiteOf(m.id));
    $("#website-queue").innerHTML = queued.map((m) => `
      <li>${labIcon(m.lab)}<div><div class="model-name">${esc(m.name)}</div><div class="model-sub">generate</div></div></li>
    `).join("") || `<li class="muted">None</li>`;
  }

  function renderArchive() {
    const archived = D.models.filter((m) => boycott.has(m.id));
    $("#archive-list").innerHTML = archived.map((m) => {
      const song = songOf(m.id);
      const site = websiteOf(m.id);
      return `<article class="archive-card">
        <img src="${esc(m.img)}" alt="${esc(m.dragon)}">
        <div class="archive-body">
          <div class="model-cell">${labIcon(m.lab)}<div class="model-name">${esc(m.name)}</div></div>
          <div class="stage-title">${esc(m.dragon)} · ${fmtScore(m.score)}</div>
          <p class="stage-sum">${esc(m.summary || "")}</p>
          <p class="model-sub">Song: ${song ? esc(song.title) + " · " + fmtScore(song.score) : "generate"} · Website: ${site ? esc(site.title) : "generate"}</p>
        </div>
      </article>`;
    }).join("");
  }

  function openLightbox(model) {
    const box = $("#lightbox");
    $("#lightbox-img").src = model.img;
    $("#lightbox-img").alt = model.dragon;
    $("#lightbox-cap").textContent = model.dragon + " · " + model.name + " · " + fmtScore(model.score);
    box.hidden = false;
  }

  function closeLightbox() {
    $("#lightbox").hidden = true;
    $("#lightbox-img").src = "";
  }

  function setActiveNav(id) {
    const hash = id || (location.hash || "#overall").slice(1);
    $$(".nav a").forEach((a) => {
      a.classList.toggle("is-active", a.getAttribute("href") === "#" + hash);
    });
  }

  function spyNav() {
    const ids = ["overall", "dragons", "songs", "halite", "websites", "boycot-anthropic"];
    let current = ids[0];
    for (const id of ids) {
      const el = document.getElementById(id);
      if (el && el.getBoundingClientRect().top <= 200) current = id;
    }
    setActiveNav(current);
  }

  function bind() {
    document.addEventListener("click", (ev) => {
      const jump = ev.target.closest("[data-jump]");
      if (jump) {
        const model = modelsById.get(jump.dataset.id);
        if (model) renderDragonStage(model);
        location.hash = jump.dataset.jump;
        return;
      }

      const dragonRow = ev.target.closest("#dragon-table tbody tr, #dragon-grid .card");
      if (dragonRow) {
        const model = modelsById.get(dragonRow.dataset.id);
        if (model) renderDragonStage(model);
        return;
      }

      const stageArt = ev.target.closest("[data-lightbox]");
      if (stageArt && selectedDragon) {
        openLightbox(selectedDragon);
        return;
      }

      const playBtn = ev.target.closest("[data-play]");
      if (playBtn) {
        ev.stopPropagation();
        playSong(playBtn.dataset.play);
        return;
      }

      const songRow = ev.target.closest("#song-table tbody tr");
      if (songRow) {
        playSong(songRow.dataset.id);
        return;
      }

      const replayBtn = ev.target.closest("[data-replay]");
      if (replayBtn) {
        openReplay(replayBtn.dataset.replay);
        return;
      }

      const siteBtn = ev.target.closest("[data-site]");
      if (siteBtn) {
        switchSite(siteBtn.dataset.site);
        return;
      }

      const haliteRow = ev.target.closest("#halite-table tbody tr");
      if (haliteRow) {
        $("#replay-bot").value = haliteRow.dataset.bot;
        renderReplayList();
        const first = filteredReplays()[0];
        if (first) openReplay(first.id);
      }
    });

    $("#song-toggle").addEventListener("click", () => {
      if (!audio.src) return;
      if (audio.paused) audio.play().catch(() => {});
      else audio.pause();
    });
    $("#song-seek").addEventListener("input", () => {
      if (!audio.duration) return;
      audio.currentTime = (Number($("#song-seek").value) / 1000) * audio.duration;
    });
    audio.addEventListener("timeupdate", updatePlayerUi);
    audio.addEventListener("play", updatePlayerUi);
    audio.addEventListener("pause", updatePlayerUi);
    audio.addEventListener("ended", updatePlayerUi);
    audio.addEventListener("loadedmetadata", updatePlayerUi);

    $("#replay-bot").addEventListener("change", () => {
      renderReplayList();
    });
    $("#replay-players").addEventListener("change", () => {
      renderReplayList();
    });

    $("#lightbox-close").addEventListener("click", closeLightbox);
    $("#lightbox").addEventListener("click", (ev) => {
      if (ev.target.id === "lightbox") closeLightbox();
    });
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") closeLightbox();
    });

    window.addEventListener("hashchange", () => setActiveNav());
    window.addEventListener("scroll", spyNav, { passive: true });
  }

  function init() {
    setBrand();
    renderOverall();
    renderDragons();
    renderSongs();
    renderHaliteBoard();
    renderReplayList();
    renderWebsites();
    renderArchive();
    bind();
    setActiveNav();
    const first = H.replays[0];
    if (first) openReplay(first.id);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
