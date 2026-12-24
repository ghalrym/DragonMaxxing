(function () {
  'use strict';
  const DM = window.DM;
  if (!DM) return;
  const H = DM.H;
  const state = DM.state;
  const esc = DM.esc;

  const extraIds = new Set((DM.D.haliteExtraBots || []).map((b) => String(b.id).toLowerCase()));
  const isBaseline = (id) => extraIds.has(String(id).toLowerCase());
  const visibleBot = (b) => !DM.isExcluded(b.bot_id) && (DM.getModel(b.bot_id) || isBaseline(b.bot_id));

  DM.haliteBots = (H.leaderboard || []).filter(visibleBot).sort((a, b) => b.rank_score - a.rank_score);
  DM.haliteActiveBots = DM.haliteBots.filter((b) => DM.getModel(b.bot_id) && !isBaseline(b.bot_id));
  DM.haliteBaselines = DM.haliteBots.filter((b) => isBaseline(b.bot_id));

  /* hide replays involving excluded bots */
  DM.replays = (H.replays || []).filter((r) => {
    const ps = r.players || [];
    if (!ps.length) return false;
    return ps.every((p) => !DM.isExcluded(p.bot_id));
  });

  DM.visibleReplayCount = DM.replays.length;

  function replayList() {
    let list = DM.replays;
    const f = state.replayFilter;
    if (f === '4p') list = list.filter((r) => r.num_players === 4);
    else if (f === '2p') list = list.filter((r) => r.num_players === 2);
    if (state.replayBot) {
      const low = state.replayBot.toLowerCase();
      list = list.filter((r) => (r.players || []).some((p) => String(p.bot_id).toLowerCase() === low));
    }
    return list;
  }

  /* ---- leaderboard ---- */
  function lbRow(b, rank, baseline) {
    const model = DM.getModel(b.bot_id);
    const extra = DM.extraBot(b.bot_id);
    const lab = model ? model.lab : (extra ? extra.lab : 'halite');
    const norm = DM.normHalite(b);
    const heat = DM.heatColor(norm);
    const win = Math.max(0, Math.min(100, Number(b.win_rate) || 0));
    return '<tr class="lb-row' + (baseline ? ' baseline' : '') + '" data-bot="' + esc(b.bot_id) + '" tabindex="0" aria-label="Filter replays for ' + esc(b.bot_name) + '">' +
      '<td class="lb-rank">' + (baseline ? '—' : DM.pad2(rank)) + '</td>' +
      '<td><div class="lb-bot">' + DM.labLogo(lab) + '<div><b>' + esc(b.bot_name) + '</b><small>' + esc(b.bot_id) + (baseline ? ' · baseline' : '') + '</small></div></div></td>' +
      '<td><div class="lb-rank-score" style="color:' + heat + '">' + Number(b.rank_score).toFixed(2) + '<small>' + (norm == null ? '—' : Number(norm).toFixed(1) + ' / 10') + ' · μ' + Number(b.mu).toFixed(2) + ' σ' + Number(b.sigma).toFixed(2) + '</small></div></td>' +
      '<td><div class="lb-rate"><span class="bar"><i style="width:' + win.toFixed(1) + '%"></i></span><span class="lb-mono">' + win.toFixed(1) + '%</span></div></td>' +
      '<td class="lb-mono num">' + (b.games || 0) + '</td>' +
      '<td class="lb-mono num">' + (b.games_2p || 0) + ' / ' + (b.games_4p || 0) + '</td>' +
      '<td class="lb-mono">' + esc(b.lang || '—') + '</td>' +
      '</tr>';
  }

  function renderLeaderboard() {
    const table = document.getElementById('haliteLb');
    if (!table) return;
    const active = DM.haliteActiveBots;
    const base = DM.haliteBaselines;
    table.innerHTML = '<thead><tr>' +
      '<th>#</th><th>Bot</th><th>TrueSkill μ−3σ</th><th>Win rate</th><th class="num">Games</th><th class="num">2P / 4P</th><th>Lang</th>' +
      '</tr></thead><tbody>' +
      active.map((b, i) => lbRow(b, i + 1, false)).join('') +
      base.map((b) => lbRow(b, 0, true)).join('') +
      '</tbody>';

    const wrap = table.parentElement;
    if (wrap && !wrap.querySelector('.hlt-pending')) {
      const failures = DM.D.haliteFailures || {};
      const failedChips = Object.keys(failures).filter((id) => !DM.isExcluded(id)).map((id) => {
        const f = failures[id];
        const m = DM.getModel(id);
        return '<span class="queue-chip failed" title="' + esc(f.summary || '') + '"><span class="q-dot"></span><b>' + esc(m ? m.name : id) + '</b><span>· ' + esc(f.bot_name || 'failed') + '</span><em>not on ladder</em></span>';
      });
      const failureLow = new Set(Object.keys(failures).map((k) => k.toLowerCase()));
      const noBot = DM.activeModels.filter((m) => !DM.getHB(m.id) && !failureLow.has(String(m.id).toLowerCase()));
      const noBotChips = noBot.map((m) =>
        '<span class="queue-chip"><span class="q-dot"></span><b>' + esc(m.name) + '</b><span>· no bot entered</span></span>'
      );
      if (failedChips.length || noBotChips.length) {
        wrap.insertAdjacentHTML('afterend', '<div class="hlt-pending"><div class="queue-head"><span class="mono-kicker">Not on the Halite II ladder</span><span class="mono-dim">' +
          (failedChips.length ? failedChips.length + ' failed' : '') + (failedChips.length && noBotChips.length ? ' · ' : '') + (noBotChips.length ? noBotChips.length + ' no bot' : '') +
          '</span></div><div class="queue-list">' + failedChips.join('') + noBotChips.join('') + '</div></div>');
      }
    }
  }

  /* ---- theater ---- */
  function unmountReplay() {
    if (typeof state.cleanupReplay === 'function') {
      try { state.cleanupReplay(); } catch (err) { /* viewer already disposed */ }
    }
    state.cleanupReplay = null;
  }

  function mountReplay(replay) {
    const container = document.getElementById('haliteViewer');
    if (!container || !replay || typeof window.mountHaliteViewer !== 'function') return;
    unmountReplay();
    const seq = ++state.mountSeq;
    container.innerHTML = '';
    let pending;
    try {
      const root = String(DM.D.rootBase || '');
      const rel = root && String(replay.file).indexOf(root) === 0 ? String(replay.file).slice(root.length) : replay.file;
      pending = window.mountHaliteViewer(container, rel);
    } catch (err) {
      container.innerHTML = '<div class="match-empty">Replay could not be mounted.</div>';
      return;
    }
    Promise.resolve(pending).then((cleanup) => {
      if (seq === state.mountSeq) state.cleanupReplay = cleanup;
      else if (typeof cleanup === 'function') { try { cleanup(); } catch (err) { /* stale mount */ } }
    }).catch(() => {
      if (seq !== state.mountSeq) return;
      container.innerHTML = '<div class="match-empty">Replay data could not be loaded.</div>';
    });
  }

  function winnerName(r) {
    const w = (r.players || []).find((p) => String(p.bot_id).toLowerCase() === String(r.winner || '').toLowerCase());
    return w ? w.bot_name : (r.winner || 'unknown');
  }

  function renderTop(r) {
    const top = document.getElementById('theaterTop');
    if (!top) return;
    if (!r) { top.innerHTML = '<span><b>No replay matches this filter</b></span>'; return; }
    top.innerHTML = '<span><b>Match ' + esc(r.id) + '</b> · ' + esc(r.num_players) + 'p · ' + esc(r.turns) + ' turns · seed ' + esc(r.seed) + '</span>' +
      '<span class="win"><i>✦</i> Winner: <b>' + esc(winnerName(r)) + '</b></span>';
  }

  function renderInfo(r) {
    const box = document.getElementById('matchInfo');
    if (!box) return;
    if (!r) { box.innerHTML = '<div class="match-empty">No matches in this filter.</div>'; return; }
    const players = (r.players || []).slice().sort((a, b) => (a.rank || 9) - (b.rank || 9));
    box.innerHTML = '<div class="mi-title"><b>Match ' + esc(r.id) + '</b><span>' + esc(r.num_players) + ' players · ' + esc(r.turns) + ' turns</span></div>' +
      '<div class="mi-players">' + players.map((p) =>
        '<div class="mi-player">' +
          '<span class="mi-rank">#' + esc(p.rank) + '</span>' +
          '<span class="mi-pname">' + esc(p.bot_name) + '<small>' + esc(p.bot_id) + '</small></span>' +
          '<span class="mi-pstat">' + esc(p.ships_produced) + ' ships · ' + esc(p.damage) + ' dmg</span>' +
        '</div>'
      ).join('') + '</div>';
  }

  function renderFilters() {
    const box = document.getElementById('matchFilters');
    if (!box) return;
    const bot = state.replayBot ? DM.getHB(state.replayBot) : null;
    const botName = bot ? bot.bot_name : (state.replayBot ? (DM.extraBot(state.replayBot) || {}).name || state.replayBot : '');
    box.innerHTML =
      '<button type="button" class="pill' + (!state.replayBot && state.replayFilter === 'all' ? ' active' : '') + '" data-rf="all">All</button>' +
      '<button type="button" class="pill' + (!state.replayBot && state.replayFilter === '4p' ? ' active' : '') + '" data-rf="4p">4-player</button>' +
      '<button type="button" class="pill' + (!state.replayBot && state.replayFilter === '2p' ? ' active' : '') + '" data-rf="2p">2-player</button>' +
      (state.replayBot ? '<button type="button" class="pill active" data-rf-clear="1" title="Clear bot filter">Bot: ' + esc(botName) + ' ×</button>' : '');
  }

  function renderList() {
    const box = document.getElementById('matchList');
    const count = document.getElementById('matchCount');
    if (count) count.textContent = DM.pad2(state.replayList.length) + ' matches';
    if (!box) return;
    if (!state.replayList.length) {
      box.innerHTML = '<div class="match-empty">No replays match this filter.</div>';
      return;
    }
    box.innerHTML = state.replayList.map((r, i) => {
      const names = (r.players || []).slice().sort((a, b) => (a.rank || 9) - (b.rank || 9)).map((p) => p.bot_name).join(' · ');
      return '<button type="button" class="match-item' + (r.id === state.currentReplayId ? ' active' : '') + '" data-replay="' + esc(r.id) + '" data-idx="' + i + '">' +
        '<span class="mi-id">' + esc(r.id) + '</span>' +
        '<span class="mi-body"><span class="mi-win">' + esc(winnerName(r)) + ' wins<small>' + esc(names) + '</small></span></span>' +
        '<span class="mi-tag">' + esc(r.num_players) + 'p</span>' +
      '</button>';
    }).join('');
    const active = box.querySelector('.match-item.active');
    if (active) active.scrollIntoView({ block: 'nearest' });
  }

  function renderPos() {
    const pos = document.getElementById('replayPos');
    if (!pos) return;
    pos.textContent = state.replayList.length ? (state.replayIndex + 1) + ' / ' + state.replayList.length + ' · ' + state.currentReplayId : '0 / 0';
  }

  function renderEmpty() {
    unmountReplay();
    state.currentReplayId = null;
    state.replayIndex = 0;
    renderTop(null);
    renderInfo(null);
    renderList();
    renderPos();
    const container = document.getElementById('haliteViewer');
    if (container) container.innerHTML = '<div class="match-empty">No replays for this filter — pick another bot or player count.</div>';
  }

  function selectReplay(idx) {
    const list = state.replayList;
    if (!list.length) { renderEmpty(); return; }
    const i = ((idx % list.length) + list.length) % list.length;
    state.replayIndex = i;
    const r = list[i];
    state.currentReplayId = r.id;
    renderTop(r);
    renderInfo(r);
    renderList();
    renderPos();
    mountReplay(r);
  }

  DM.renderHaliteReplay = () => {
    state.replayList = replayList();
    renderFilters();
    let idx = state.replayList.findIndex((r) => r.id === state.currentReplayId);
    if (idx < 0) idx = 0;
    selectReplay(idx);
  };

  DM.filterReplaysByBot = (id) => {
    const low = String(id || '').toLowerCase();
    const hb = DM.getHB(id);
    if (!hb) return;
    state.replayBot = hb.id;
    state.replayFilter = 'all';
    DM.renderHaliteReplay();
    const sec = document.getElementById('halite');
    if (sec) {
      const behavior = (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) ? 'auto' : 'smooth';
      sec.scrollIntoView({ behavior: behavior, block: 'start' });
    }
  };

  /* ---- events ---- */
  const table = document.getElementById('haliteLb');
  if (table) {
    const onRow = (e) => {
      const row = e.target.closest('.lb-row');
      if (!row) return;
      DM.filterReplaysByBot(row.dataset.bot);
    };
    table.addEventListener('click', onRow);
    table.addEventListener('keydown', (e) => {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      const row = e.target.closest('.lb-row');
      if (!row) return;
      e.preventDefault();
      DM.filterReplaysByBot(row.dataset.bot);
    });
  }
  const filters = document.getElementById('matchFilters');
  if (filters) {
    filters.addEventListener('click', (e) => {
      const btn = e.target.closest('button');
      if (!btn) return;
      if (btn.dataset.rfClear) {
        state.replayBot = null;
        state.replayFilter = 'all';
      } else if (btn.dataset.rf) {
        state.replayFilter = btn.dataset.rf;
        state.replayBot = null;
      }
      DM.renderHaliteReplay();
    });
  }
  const list = document.getElementById('matchList');
  if (list) {
    list.addEventListener('click', (e) => {
      const item = e.target.closest('.match-item');
      if (!item) return;
      const idx = Number(item.dataset.idx);
      if (Number.isFinite(idx)) selectReplay(idx);
    });
  }
  const prev = document.getElementById('replayPrev');
  if (prev) prev.addEventListener('click', () => selectReplay(state.replayIndex - 1));
  const next = document.getElementById('replayNext');
  if (next) next.addEventListener('click', () => selectReplay(state.replayIndex + 1));
  const rand = document.getElementById('replayRandom');
  if (rand) rand.addEventListener('click', () => {
    const n = state.replayList.length;
    if (n <= 1) return;
    let i = state.replayIndex;
    let guard = 0;
    while (i === state.replayIndex && guard++ < 12) i = Math.floor(Math.random() * n);
    selectReplay(i);
  });

  DM.renderHalite = () => {
    renderLeaderboard();
    state.replayBot = null;
    state.replayFilter = 'all';
    state.currentReplayId = null;
    DM.renderHaliteReplay();
  };
})();
