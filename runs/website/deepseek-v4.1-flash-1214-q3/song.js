(function () {
  'use strict';
  const DM = window.DM;
  if (!DM) return;
  const state = DM.state;
  const esc = DM.esc;

  const ICON_PLAY = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M7 4.5v15l13-7.5z"/></svg>';
  const ICON_PAUSE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M6 4h4.2v16H6zM13.8 4H18v16h-4.2z"/></svg>';

  DM.songList = DM.activeMetrics
    .filter((x) => x.songObj)
    .sort((a, b) => {
      const as = a.song == null ? -1 : a.song;
      const bs = b.song == null ? -1 : b.song;
      return (bs - as) || String(a.model.name).localeCompare(String(b.model.name));
    });
  DM.playableList = DM.songList.filter((x) => x.songObj.audio);

  const audio = document.getElementById('audio');
  const consoleEl = document.getElementById('songConsole');
  const playlistEl = document.getElementById('playlist');
  const dock = document.getElementById('audioDock');

  function bars(seedText) {
    let h = 2166136261;
    for (let i = 0; i < seedText.length; i++) { h ^= seedText.charCodeAt(i); h = Math.imul(h, 16777619); }
    let out = '';
    for (let i = 0; i < 14; i++) {
      h = Math.imul(h ^ (h >>> 13), 1274126177) + i;
      const pct = 26 + (Math.abs(h) % 68);
      out += '<i style="--h:' + pct + '%;--d:' + (i * 0.055).toFixed(2) + 's"></i>';
    }
    return out;
  }

  function renderPlaylist() {
    if (!playlistEl) return;
    const list = DM.songList;
    const playable = DM.playableList;
    const dnf = list.filter((x) => !x.songObj.audio).length;
    playlistEl.innerHTML = '<div class="pl-head"><span>Playlist · ' + DM.pad2(playable.length) + ' playable' + (dnf ? ' · ' + dnf + ' DNF' : '') + '</span><span>Score</span></div>' +
      list.map((it) => {
        const s = it.songObj;
        const m = it.model;
        const pi = playable.findIndex((x) => x.id === it.id);
        const hasAudio = pi >= 0 && !!s.audio;
        return '<button type="button" class="pl-row' + (hasAudio ? '' : ' dnf') + '" data-playable="' + pi + '" data-key="' + esc(it.id) + '"' + (hasAudio ? '' : ' disabled') + ' aria-label="' + esc(s.title || m.name) + (hasAudio ? ' — play' : ' — did not finish') + '">' +
          '<span class="pl-idx">' + DM.pad2(playable.indexOf(it) >= 0 ? pi + 1 : 0 || 0) + '</span>' +
          '<span class="pl-play">' + (hasAudio ? ICON_PLAY : '×') + '</span>' +
          '<span class="pl-title">' + esc(s.title || 'Untitled track') + '<small>' + esc(m.name) + '</small></span>' +
          '<span class="pl-wave" aria-hidden="true">' + bars(it.id + (s.title || '')) + '</span>' +
          '<span class="pl-dur">' + esc(s.duration || 'DNF') + '</span>' +
          '<span class="pl-score" style="color:' + DM.heatColor(it.song) + '">' + DM.scoreText(it.song) + '</span>' +
        '</button>';
      }).join('');
  }

  function renderQueue() {
    const box = document.getElementById('songQueue');
    if (!box) return;
    const pending = DM.activeModels.filter((m) => !DM.getSong(m.id));
    box.innerHTML = '<div class="queue-head"><span class="mono-kicker">Awaiting composition</span><span class="mono-dim">' + DM.pad2(pending.length) + ' models · no track submitted yet</span></div>' +
      '<div class="queue-list">' + pending.map((m) =>
        '<span class="queue-chip' + (String(m.id).toLowerCase() === DM.CURRENT_ID.toLowerCase() ? ' current' : '') + '">' +
        '<span class="q-dot"></span><b>' + esc(m.name) + '</b><span>· ' + esc(m.lab) + '</span><em>queued</em></span>'
      ).join('') + '</div>';
  }

  function updatePlaylistActive() {
    if (!playlistEl) return;
    DM.$$('.pl-row', playlistEl).forEach((row) => {
      const active = row.dataset.key === state.songKey;
      row.classList.toggle('active', active);
      if (row.classList.contains('dnf')) return;
      const pp = DM.$('.pl-play', row);
      if (pp) pp.innerHTML = active && state.playing ? ICON_PAUSE : ICON_PLAY;
    });
    if (consoleEl) consoleEl.classList.toggle('playing', state.playing);
    if (playlistEl) playlistEl.classList.toggle('playing', state.playing);
  }

  function updateControls() {
    const playing = !!(audio && !audio.paused && !audio.ended);
    state.playing = playing;
    const t = document.getElementById('consoleToggle');
    if (t) t.innerHTML = playing ? ICON_PAUSE : ICON_PLAY;
    const dt = document.getElementById('dockToggle');
    if (dt) dt.innerHTML = playing ? ICON_PAUSE : ICON_PLAY;
    updatePlaylistActive();
  }

  function updateProgress() {
    if (!audio) return;
    const dur = Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : 0;
    const cur = Math.min(audio.currentTime || 0, dur || 1e9);
    const ratio = dur ? (cur / dur) * 100 : 0;
    const range = document.getElementById('consoleRange');
    const dr = document.getElementById('dockRange');
    if (range) {
      if (dur) { range.max = String(dur); range.value = String(cur); } else { range.max = '100'; range.value = String(ratio); }
    }
    if (dr) {
      if (dur) { dr.max = String(dur); dr.value = String(cur); } else { dr.max = '100'; dr.value = String(ratio); }
    }
    const curText = DM.fmtTime(cur);
    const durText = dur ? DM.fmtTime(dur) : (DM.playableList[state.songIndex] && DM.playableList[state.songIndex].songObj.duration) || '0:00';
    const c = document.getElementById('consoleCur'); if (c) c.textContent = curText;
    const cd = document.getElementById('consoleDur'); if (cd) cd.textContent = durText;
    const dt = document.getElementById('dockTime'); if (dt) dt.textContent = curText + ' / ' + durText;
  }

  function setSong(index, autoplay) {
    const list = DM.playableList;
    if (!list.length || !audio) return;
    const i = ((index % list.length) + list.length) % list.length;
    const it = list[i];
    const m = it.model;
    const s = it.songObj;
    state.songIndex = i;
    state.songKey = it.id;

    const setText = (id, text) => { const el = document.getElementById(id); if (el) el.textContent = text; };
    setText('consoleKicker', '30s Song · track ' + DM.pad2(i + 1) + ' / ' + DM.pad2(list.length));
    setText('consoleTitle', s.title || 'Untitled track');
    setText('consoleModel', m.name + ' · ' + m.lab);
    setText('consoleSummary', s.summary || '');
    setText('dockTitle', s.title || 'Untitled track');
    setText('dockModel', m.name + ' · ' + m.lab);

    const ring = document.getElementById('consoleRing');
    if (ring) ring.innerHTML = DM.scoreRing(it.song, 84);
    const cs = document.getElementById('consoleScore');
    if (cs) { cs.textContent = DM.scoreText(it.song); cs.style.color = DM.heatColor(it.song); }

    audio.src = DM.assetUrl(s.audio);
    audio.currentTime = 0;
    updateProgress();
    updatePlaylistActive();
    updateControls();

    if (autoplay) {
      if (dock) dock.classList.add('show');
      const p = audio.play();
      if (p && typeof p.catch === 'function') p.catch(() => { updateControls(); });
    }
  }

  function togglePlay() {
    if (!audio || !DM.playableList.length) return;
    if (!audio.getAttribute('src')) { setSong(state.songIndex, true); return; }
    if (audio.paused) {
      if (dock) dock.classList.add('show');
      const p = audio.play();
      if (p && typeof p.catch === 'function') p.catch(() => { updateControls(); });
    } else {
      audio.pause();
    }
  }

  function seek(value) {
    if (!audio) return;
    const v = Number(value);
    if (Number.isFinite(v)) audio.currentTime = v;
  }

  DM.songPlayById = (id) => {
    const idx = DM.playableList.findIndex((x) => x.id.toLowerCase() === String(id || '').toLowerCase());
    if (idx < 0) return;
    setSong(idx, true);
    const sec = document.getElementById('song');
    if (sec) {
      const behavior = (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) ? 'auto' : 'smooth';
      sec.scrollIntoView({ behavior: behavior, block: 'start' });
    }
  };

  if (audio) {
    audio.addEventListener('play', () => { if (dock) dock.classList.add('show'); updateControls(); });
    audio.addEventListener('pause', updateControls);
    audio.addEventListener('ended', () => { updateControls(); setSong(state.songIndex + 1, true); });
    audio.addEventListener('timeupdate', updateProgress);
    audio.addEventListener('loadedmetadata', updateProgress);
    audio.addEventListener('durationchange', updateProgress);
    audio.addEventListener('error', () => { updateControls(); });
  }

  if (consoleEl) {
    consoleEl.addEventListener('click', (e) => {
      if (e.target.closest('#consoleToggle')) { togglePlay(); return; }
      if (e.target.closest('#consolePrev')) { setSong(state.songIndex - 1, true); return; }
      if (e.target.closest('#consoleNext')) { setSong(state.songIndex + 1, true); return; }
    });
  }
  const cr = document.getElementById('consoleRange');
  if (cr) cr.addEventListener('input', () => seek(cr.value));
  const dr = document.getElementById('dockRange');
  if (dr) dr.addEventListener('input', () => seek(dr.value));
  const dt = document.getElementById('dockToggle');
  if (dt) dt.addEventListener('click', togglePlay);
  const dc = document.getElementById('dockClose');
  if (dc) dc.addEventListener('click', () => {
    if (dock) dock.classList.remove('show');
  });
  if (playlistEl) {
    playlistEl.addEventListener('click', (e) => {
      const row = e.target.closest('.pl-row');
      if (!row || row.disabled) return;
      const pi = Number(row.dataset.playable);
      if (!Number.isFinite(pi) || pi < 0) return;
      setSong(pi, true);
    });
  }

  DM.renderSong = () => {
    renderPlaylist();
    renderQueue();
    if (DM.playableList.length) setSong(0, false);
  };
})();
