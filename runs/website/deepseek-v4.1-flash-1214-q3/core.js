(function () {
  'use strict';

  const D = window.DRAGONMAXING_DATA;
  const H = window.HALITE2_DATA;
  const B = (D && D.branding) || {};

  if (!D || !H) {
    const m = document.getElementById('main');
    if (m) m.innerHTML = '<div class="noscript">Benchmark data could not be loaded.</div>';
    return;
  }

  const DM = (window.DM = window.DM || {});
  DM.D = D;
  DM.H = H;
  DM.B = B;

  DM.state = {
    sort: 'overall',
    featured: 0,
    dragonIndex: 0,
    songIndex: 0,
    songKey: null,
    playing: false,
    replayIndex: 0,
    replayList: [],
    currentReplayId: null,
    replayFilter: 'all',
    replayBot: null,
    mountSeq: 0,
    cleanupReplay: null,
    drawerModel: null
  };

  DM.$ = (sel, root) => (root || document).querySelector(sel);
  DM.$$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));
  DM.esc = (v) => String(v == null ? '' : v).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  DM.pad2 = (n) => String(n).padStart(2, '0');
  DM.escAttr = DM.esc;

  DM.scoreText = (score) => {
    if (score == null || Number.isNaN(Number(score))) return '—';
    return Number(score).toFixed(2).replace(/\.?0+$/, '');
  };

  DM.fmtTime = (sec) => {
    if (!Number.isFinite(sec) || sec < 0) return '0:00';
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    return m + ':' + String(s).padStart(2, '0');
  };

  DM.heatColor = (score) => {
    if (score == null || Number.isNaN(Number(score))) return '#8a8178';
    const t = Math.max(0, Math.min(10, Number(score))) / 10;
    const stops = [
      [0.0, [126, 112, 102]],
      [0.45, [190, 78, 48]],
      [0.68, [255, 74, 28]],
      [0.86, [255, 138, 76]],
      [1.0, [255, 208, 138]]
    ];
    let a = stops[0], b = stops[stops.length - 1];
    for (let i = 0; i < stops.length - 1; i++) {
      if (t >= stops[i][0] && t <= stops[i + 1][0]) { a = stops[i]; b = stops[i + 1]; break; }
    }
    const f = (t - a[0]) / Math.max(0.0001, b[0] - a[0]);
    const c = a[1].map((v, i) => Math.round(v + (b[1][i] - v) * f));
    return 'rgb(' + c[0] + ',' + c[1] + ',' + c[2] + ')';
  };

  DM.scoreRing = (score, size) => {
    const s = size || 96;
    const r = s / 2 - 6;
    const c = 2 * Math.PI * r;
    const p = score == null ? 0 : Math.max(0, Math.min(10, Number(score))) / 10;
    const heat = DM.heatColor(score);
    return '<svg class="ring" width="' + s + '" height="' + s + '" viewBox="0 0 ' + s + ' ' + s + '" style="--heat:' + heat + '" aria-hidden="true">' +
      '<circle cx="' + s / 2 + '" cy="' + s / 2 + '" r="' + r + '" fill="none" stroke="rgba(243,241,236,.13)" stroke-width="3"/>' +
      '<circle cx="' + s / 2 + '" cy="' + s / 2 + '" r="' + r + '" fill="none" stroke="var(--heat)" stroke-width="3" stroke-linecap="round" stroke-dasharray="' + c + '" stroke-dashoffset="' + (c * (1 - p)) + '" transform="rotate(-90 ' + s / 2 + ' ' + s / 2 + ')"/>' +
      '</svg>';
  };

  DM.labLogo = (lab, extra) => {
    const key = String(lab || '').toLowerCase();
    const svg = D.logos && D.logos[key];
    if (svg) return '<span class="lab-logo ' + (extra || '') + '" aria-hidden="true">' + svg + '</span>';
    const mono = String(lab || '?').slice(0, 2).toUpperCase();
    return '<span class="lab-logo mono ' + (extra || '') + '" aria-hidden="true">' + DM.esc(mono) + '</span>';
  };

  const excludedSet = new Set();
  (D.excludedIds || []).forEach((id) => excludedSet.add(String(id).toLowerCase()));
  (D.boycottedIds || []).forEach((id) => excludedSet.add(String(id).toLowerCase()));
  DM.excludedIds = Array.from(new Set((D.excludedIds || []).concat(D.boycottedIds || [])));
  DM.isExcluded = (id) => excludedSet.has(String(id).toLowerCase());
  DM.excludedSet = excludedSet;

  const modelByLower = new Map();
  (D.models || []).forEach((m) => modelByLower.set(String(m.id).toLowerCase(), m));
  DM.getModel = (id) => {
    if (id && typeof id === 'object') return id;
    return modelByLower.get(String(id || '').toLowerCase()) || null;
  };

  const keyedLookup = (obj) => (id) => {
    if (!obj) return null;
    if (Object.prototype.hasOwnProperty.call(obj, id)) return obj[id];
    const low = String(id || '').toLowerCase();
    const key = Object.keys(obj).find((k) => k.toLowerCase() === low);
    return key ? obj[key] : null;
  };
  DM.getSong = keyedLookup(D.songs || {});
  DM.getWebsite = keyedLookup(D.websites || {});
  DM.getOpenSource = keyedLookup(D.openSource || {});

  /* Rewrite file:/// asset paths so the site also works when served over http(s). */
  DM.assetUrl = (url) => {
    if (!url) return '';
    const localBase = new URL('../../../', window.location.href).href;
    const root = String(D.rootBase || '');
    if (root && String(url).indexOf(root) === 0) return localBase + String(url).slice(root.length);
    if (/^assets\//.test(url)) return localBase + String(url).slice('assets/'.length);
    return url;
  };

  const hbByLower = new Map();
  (H.leaderboard || []).forEach((b) => hbByLower.set(String(b.id).toLowerCase(), b));
  DM.getHB = (id) => hbByLower.get(String(id || '').toLowerCase()) || null;
  DM.extraBot = (id) => (D.haliteExtraBots || []).find((b) => String(b.id).toLowerCase() === String(id).toLowerCase()) || null;

  DM.normHalite = (b) => {
    if (!b) return null;
    if (typeof D.haliteScoreOutOf10 === 'function') {
      const v = D.haliteScoreOutOf10(b.rank_score, H.leaderboard);
      return typeof v === 'number' && Number.isFinite(v) ? v : null;
    }
    const top = (H.leaderboard || []).find((x) => x.id === 'human-fakepsyho');
    const bot = (H.leaderboard || []).find((x) => x.id === 'starter-bot');
    if (!top || !bot) return null;
    return Math.max(0, Math.min(10, ((b.rank_score - bot.rank_score) / (top.rank_score - bot.rank_score)) * 10));
  };

  DM.DISC_KEYS = ['dragon', 'song', 'halite', 'website', 'openSource'];
  DM.DISC_LABELS = { dragon: 'Dragon', song: 'Song', halite: 'Halite II', website: 'Website', openSource: 'Open Source' };
  DM.DISC_SHORT = { dragon: 'D', song: 'S', halite: 'H', website: 'W', openSource: 'O' };
  DM.WEIGHT_FOR = { dragon: 'dragon', song: 'song', halite: 'halite2', website: 'website', openSource: 'openSource' };
  DM.WEIGHTS = D.overallWeights || { dragon: 3, song: 2, halite2: 2, website: 2, openSource: 1 };

  DM.metricsFor = (modelOrId) => {
    const m = modelOrId && typeof modelOrId === 'object' ? modelOrId : DM.getModel(modelOrId);
    const id = m ? m.id : String(modelOrId || '');
    const songObj = DM.getSong(id);
    const webObj = DM.getWebsite(id);
    const osObj = DM.getOpenSource(id);
    const hb = DM.getHB(id);
    const vals = {
      dragon: m && typeof m.score === 'number' ? m.score : null,
      song: songObj && typeof songObj.score === 'number' ? songObj.score : null,
      halite: hb ? DM.normHalite(hb) : null,
      website: webObj && typeof webObj.score === 'number' ? webObj.score : null,
      openSource: osObj && typeof osObj.score === 'number' ? osObj.score : null
    };
    let num = 0, den = 0, count = 0;
    DM.DISC_KEYS.forEach((k) => {
      const v = vals[k];
      if (v != null && Number.isFinite(Number(v))) {
        const w = Number(DM.WEIGHTS[DM.WEIGHT_FOR[k]] || 0);
        num += Number(v) * w; den += w; count++;
      }
    });
    return {
      id, model: m, dragon: vals.dragon, song: vals.song, halite: vals.halite,
      website: vals.website, openSource: vals.openSource,
      overall: den > 0 ? num / den : null, count,
      songObj, webObj, osObj, hb
    };
  };

  DM.activeModels = (D.models || []).filter((m) => !DM.isExcluded(m.id));
  DM.activeMetrics = DM.activeModels.map((m) => DM.metricsFor(m));
  DM.CURRENT_ID = 'deepseek-v4.1-flash-1214-q3';

  DM.rankOverall = () => DM.activeMetrics
    .filter((x) => x.overall != null)
    .sort((a, b) => (b.overall - a.overall) || (b.count - a.count) || String(a.id).localeCompare(String(b.id)));

  DM.rankForSort = (sort) => {
    const key = sort || 'overall';
    return DM.activeMetrics
      .filter((x) => x.overall != null)
      .sort((a, b) => {
        const av = key === 'overall' ? a.overall : a[key];
        const bv = key === 'overall' ? b.overall : b[key];
        if (av == null && bv == null) return (b.overall - a.overall);
        if (av == null) return 1;
        if (bv == null) return -1;
        return (Number(bv) - Number(av)) || (b.overall - a.overall);
      });
  };

  /* hero featured plate */
  DM.featureList = DM.activeMetrics
    .filter((x) => x.model && x.model.img && x.dragon != null)
    .sort((a, b) => b.dragon - a.dragon)
    .slice(0, 5);

  let featureTimer = null;
  const reduceMotion = () => window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function armFeatureTimer() {
    if (featureTimer) clearInterval(featureTimer);
    featureTimer = null;
    if (!DM.featureList.length || reduceMotion()) return;
    featureTimer = setInterval(() => {
      DM.state.featured = (DM.state.featured + 1) % DM.featureList.length;
      DM.setFeatured(DM.state.featured);
    }, 7000);
  }

  DM.setFeatured = (idx) => {
    const list = DM.featureList;
    if (!list.length) return;
    const i = ((idx % list.length) + list.length) % list.length;
    DM.state.featured = i;
    const it = list[i];
    const img = document.getElementById('featuredImg');
    const kicker = document.getElementById('featuredModel');
    const name = document.getElementById('featuredDragon');
    const no = document.getElementById('featuredNo');
    const ring = document.getElementById('featuredRing');
    if (!img || !it.model) return;
    const src = DM.assetUrl(it.model.img);
    const apply = () => {
      img.src = src;
      img.alt = it.model.dragon || it.model.name;
      kicker.textContent = it.model.name + ' · ' + it.model.lab;
      name.textContent = it.model.dragon;
      no.textContent = 'PLATE ' + DM.pad2(i + 1) + ' / ' + DM.pad2(list.length);
      ring.innerHTML = DM.scoreRing(it.dragon, 88);
      DM.$$('#featuredDots button').forEach((b, n) => b.classList.toggle('active', n === i));
    };
    if (img.getAttribute('src') === src) { apply(); return; }
    img.classList.add('fading');
    const pre = new Image();
    let done = false;
    const finish = () => {
      if (done) return; done = true;
      apply();
      requestAnimationFrame(() => img.classList.remove('fading'));
    };
    pre.onload = finish;
    pre.onerror = finish;
    pre.src = src;
    if (pre.complete && pre.naturalWidth) setTimeout(finish, 0);
    setTimeout(finish, 900);
  };

  function initFeatured() {
    const dots = document.getElementById('featuredDots');
    if (dots) {
      dots.innerHTML = DM.featureList.map((it, i) =>
        '<button type="button" data-idx="' + i + '" aria-label="Show plate ' + (i + 1) + ': ' + DM.esc(it.model.dragon) + '">' +
        DM.pad2(i + 1) + ' · ' + DM.esc(it.model.name) + '</button>'
      ).join('');
      dots.addEventListener('click', (e) => {
        const b = e.target.closest('button[data-idx]');
        if (!b) return;
        DM.setFeatured(Number(b.dataset.idx));
        armFeatureTimer();
      });
    }
    DM.setFeatured(0);
    const plate = document.querySelector('.hero-plate');
    if (plate) {
      plate.addEventListener('mouseenter', () => { if (featureTimer) clearInterval(featureTimer); featureTimer = null; });
      plate.addEventListener('mouseleave', armFeatureTimer);
    }
    armFeatureTimer();
  }

  /* hero stat band */
  function initStats() {
    const band = document.getElementById('statBand');
    if (!band) return;
    const ranked = DM.rankOverall();
    const topDragon = DM.activeMetrics.filter((x) => x.dragon != null).sort((a, b) => b.dragon - a.dragon)[0];
    const playable = DM.activeMetrics.filter((x) => x.songObj && x.songObj.audio).length;
    const sites = DM.activeMetrics.filter((x) => x.webObj && typeof x.webObj.score === 'number').length;
    const replays = (H.replays || []).filter((r) => (r.players || []).every((p) => !DM.isExcluded(p.bot_id))).length || 0;
    const items = [
      { n: ranked.length, l: 'Active models ranked', hot: false },
      { n: topDragon ? DM.scoreText(topDragon.dragon) : '—', l: 'Top 3D dragon score', hot: true },
      { n: playable, l: 'Playable 30s tracks', hot: false },
      { n: sites, l: 'Scored website designs', hot: false },
      { n: replays, l: 'Halite II replays', hot: false }
    ];
    band.innerHTML = items.map((s) =>
      '<div class="stat"><b class="' + (s.hot ? 'hot' : '') + '">' + DM.esc(s.n) + '</b><span>' + DM.esc(s.l) + '</span></div>'
    ).join('');
  }

  /* 01 · overall ladder */
  const SORT_LABELS = { overall: 'Overall', dragon: 'Dragon', song: 'Song', halite: 'Halite II', website: 'Website', openSource: 'Open Source' };

  function discBar(key, value) {
    const w = value == null ? 0 : Math.max(0, Math.min(10, Number(value))) * 10;
    return '<span class="ld" title="' + DM.DISC_LABELS[key] + ': ' + DM.scoreText(value) + '">' +
      '<span class="ld-top"><span>' + DM.DISC_SHORT[key] + '</span><b>' + DM.scoreText(value) + '</b></span>' +
      '<span class="ld-bar"><i style="--w:' + w + '%;--heat:' + DM.heatColor(value) + '"></i></span>' +
      '</span>';
  }

  function podiumCard(it, rank) {
    const m = it.model;
    const discs = DM.DISC_KEYS.map((k) =>
      '<span class="pc-disc" title="' + DM.DISC_LABELS[k] + '"><i>' + DM.DISC_SHORT[k] + '</i><b>' + DM.scoreText(it[k]) + '</b></span>'
    ).join('');
    return '<button type="button" class="podium-card reveal" data-model="' + DM.esc(m.id) + '">' +
      '<span class="pc-rank">' + DM.pad2(rank) + '</span>' +
      DM.labLogo(m.lab) +
      '<div class="pc-kicker">' + DM.esc(m.lab) + ' · ' + it.count + '/5 disciplines</div>' +
      '<h3 class="pc-name">' + DM.esc(m.name) + '</h3>' +
      '<div class="pc-score" style="color:' + DM.heatColor(it.overall) + '">' + DM.scoreText(it.overall) + '<small>/ 10 overall</small></div>' +
      '<div class="pc-discs">' + discs + '</div>' +
      '</button>';
  }

  function ladderRow(it, rank) {
    const m = it.model;
    const heat = DM.heatColor(it.overall);
    const w = it.overall == null ? 0 : Math.max(0, Math.min(10, it.overall)) * 10;
    const discs = DM.DISC_KEYS.map((k) => discBar(k, it[k])).join('');
    return '<button type="button" class="ladder-row reveal" data-model="' + DM.esc(m.id) + '" style="--heat:' + heat + '">' +
      '<span class="lr-rank">' + DM.pad2(rank) + '</span>' +
      '<span class="lr-model">' + DM.labLogo(m.lab) +
        '<span><b>' + DM.esc(m.name) + '</b><small>' + DM.esc(m.lab) + ' · ' + DM.esc(m.dragon || 'no dragon') + '</small></span>' +
      '</span>' +
      '<span class="lr-discs">' + discs + '</span>' +
      '<span class="lr-score"><b>' + DM.scoreText(it.overall) + '</b>' +
        '<span class="bar"><i style="--w:' + w + '%"></i></span>' +
        '<small>' + it.count + '/5 scored</small>' +
      '</span>' +
      '</button>';
  }

  function renderLadderControls() {
    const box = document.getElementById('ladderControls');
    if (!box) return;
    const keys = ['overall'].concat(DM.DISC_KEYS);
    box.innerHTML = '<div class="pills" role="group" aria-label="Sort the ladder">' +
      keys.map((k) => '<button type="button" class="pill' + (DM.state.sort === k ? ' active' : '') + '" data-sort="' + k + '">' + SORT_LABELS[k] + '</button>').join('') +
      '</div><div class="controls-note">Ranked active models only · missing trials skipped</div>';
  }

  DM.renderLadder = () => {
    renderLadderControls();
    const sorted = DM.rankForSort(DM.state.sort);
    const podium = document.getElementById('podium');
    const list = document.getElementById('ladderList');
    const pending = document.getElementById('ladderPending');
    if (podium) podium.innerHTML = sorted.slice(0, 3).map((it, i) => podiumCard(it, i + 1)).join('');
    if (list) list.innerHTML = sorted.slice(3).map((it, i) => ladderRow(it, i + 4)).join('');

    const unranked = DM.activeMetrics.filter((x) => x.overall == null);
    if (pending) {
      pending.innerHTML = unranked.length ? '<div class="pending-strip reveal"><span><b>' + DM.esc(unranked[0].model.name) + '</b> is still in review — awaiting its first scored discipline' +
        (unranked[0].id.toLowerCase() === DM.CURRENT_ID.toLowerCase() ? '<span class="tag gold">this page</span>' : '') + '</span>' +
        '<span>not yet on the ladder</span></div>' : '';
    }
    DM.initReveals();
  };

  document.addEventListener('click', (e) => {
    const sortBtn = e.target.closest('[data-sort]');
    if (sortBtn) {
      DM.state.sort = sortBtn.dataset.sort;
      DM.renderLadder();
      return;
    }
    const modelBtn = e.target.closest('#ladder [data-model], #dragon [data-model]');
    if (modelBtn) {
      DM.openDossier(modelBtn.dataset.model);
    }
  });

  /* dossier drawer */
  function dsSection(label, score, valHtml, sum, actions) {
    return '<section class="ds-sec">' +
      '<div class="ds-sec-head"><span class="ds-label">' + label + '</span>' +
      (score != null ? '<span class="ds-score-badge" style="color:' + DM.heatColor(score) + '">' + DM.scoreText(score) + '</span>' : '') +
      '</div>' + valHtml +
      (sum ? '<p class="ds-sum">' + DM.esc(sum) + '</p>' : '') +
      (actions || '') + '</section>';
  }

  DM.openDossier = (modelId) => {
    const mm = DM.metricsFor(modelId);
    const m = mm.model;
    const drawer = document.getElementById('dossier');
    const backdrop = document.getElementById('drawerBackdrop');
    const inner = document.getElementById('dossierInner');
    if (!m || !drawer || !inner) return;
    DM.state.drawerModel = m.id;

    const ranked = DM.rankOverall();
    const pos = ranked.findIndex((x) => x.id === m.id);
    const rankLabel = pos >= 0 ? 'Rank ' + DM.pad2(pos + 1) + ' / ' + DM.pad2(ranked.length) : 'Unranked · in review';
    const ring = DM.scoreRing(mm.overall, 86);

    let html = '<div class="ds-head"><div>' +
      '<div class="ds-rank">Dossier · ' + rankLabel + '</div>' +
      '<h3 class="ds-name">' + DM.esc(m.name) + '</h3>' +
      '<div class="ds-lab">' + DM.labLogo(m.lab) + '<span>' + DM.esc(m.lab) + (m.dragon ? ' · ' + DM.esc(m.dragon) : '') + '</span></div>' +
      '</div><button type="button" class="ds-close" data-action="close" aria-label="Close dossier">×</button></div>';

    html += '<div class="ds-overall">' + ring + '<div>' +
      '<div class="ds-score-big" style="color:' + DM.heatColor(mm.overall) + '">' + DM.scoreText(mm.overall) + '</div>' +
      '<div class="ds-score-label">Weighted overall · ' + mm.count + '/5 disciplines</div>' +
      '</div></div>';

    /* dragon */
    if (mm.dragon != null || m.img || m.dragon) {
      let val = '<div class="ds-val">' + DM.esc(m.dragon || 'No dragon named') +
        (m.time ? '<span class="ds-sub">' + DM.esc(m.time) + '</span>' : '') + '</div>';
      if (m.img) val += '<div class="ds-img"><img src="' + DM.esc(DM.assetUrl(m.img)) + '" alt="' + DM.esc(m.dragon || m.name) + '" loading="lazy"></div>';
      const acts = '<div class="ds-actions"><button type="button" class="small-btn accent" data-action="dragon">Open in bestiary ↗</button></div>';
      html += dsSection('3D Dragon', mm.dragon, val, m.summary, acts);
    }

    /* song */
    if (mm.songObj) {
      const s = mm.songObj;
      const val = '<div class="ds-val">' + DM.esc(s.title || 'Untitled track') +
        (s.duration ? '<span class="ds-sub">' + DM.esc(s.duration) + '</span>' : '') + '</div>';
      let acts = '';
      if (s.audio) acts = '<div class="ds-actions"><button type="button" class="small-btn accent" data-action="song">Play track ▶</button></div>';
      html += dsSection('30s Song', mm.song, val, s.summary, acts);
    }

    /* halite */
    if (mm.hb) {
      const b = mm.hb;
      const val = '<div class="ds-val">' + DM.esc(b.bot_name) +
        '<span class="ds-sub">TrueSkill ' + Number(b.rank_score).toFixed(2) + '</span></div>';
      const sum = Number(b.win_rate).toFixed(1) + '% win rate across ' + b.games + ' games · avg rank ' + Number(b.avg_rank).toFixed(2) +
        ' · ' + b.lang + ' · ' + b.errors + ' errors';
      const acts = '<div class="ds-actions"><button type="button" class="small-btn accent" data-action="halite">Filter replays ◉</button></div>';
      html += dsSection('Halite II', mm.halite, val, sum, acts);
    }

    /* website */
    if (mm.webObj) {
      const w = mm.webObj;
      const val = '<div class="ds-val">' + DM.esc(w.title || 'Untitled design') +
        (w.time ? '<span class="ds-sub">' + DM.esc(w.time) + '</span>' : '') + '</div>';
      const acts = '<div class="ds-actions"><button type="button" class="small-btn accent" data-action="website">Open this design ↗</button></div>';
      html += dsSection('Website Design', mm.website, val, w.summary, acts);
    }

    /* open source */
    if (mm.osObj) {
      const o = mm.osObj;
      const val = '<div class="ds-val">' + DM.esc(o.tier || o.status || 'Open-source entry') + '</div>';
      html += dsSection('Open Source', mm.openSource, val, o.summary, '');
    }

    inner.innerHTML = html;
    drawer.classList.add('open');
    drawer.setAttribute('aria-hidden', 'false');
    if (backdrop) backdrop.classList.add('open');
    drawer.scrollTop = 0;
    document.body.style.overflow = 'hidden';
  };

  DM.closeDossier = () => {
    const drawer = document.getElementById('dossier');
    const backdrop = document.getElementById('drawerBackdrop');
    if (drawer) { drawer.classList.remove('open'); drawer.setAttribute('aria-hidden', 'true'); }
    if (backdrop) backdrop.classList.remove('open');
    document.body.style.overflow = '';
    DM.state.drawerModel = null;
  };

  const dossierInner = document.getElementById('dossierInner');
  if (dossierInner) {
    dossierInner.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-action]');
      if (!btn) return;
      const action = btn.dataset.action;
      const id = DM.state.drawerModel;
      if (action === 'close') { DM.closeDossier(); return; }
      if (action === 'dragon' && DM.dragonSelectById) { DM.closeDossier(); DM.dragonSelectById(id); return; }
      if (action === 'song' && DM.songPlayById) { DM.closeDossier(); DM.songPlayById(id); return; }
      if (action === 'halite' && DM.filterReplaysByBot) { DM.closeDossier(); DM.filterReplaysByBot(id); return; }
      if (action === 'website' && DM.switchSite) {
        const w = DM.getWebsite(id);
        DM.switchSite(id, w && w.url);
      }
    });
  }
  const drawerBackdrop = document.getElementById('drawerBackdrop');
  if (drawerBackdrop) drawerBackdrop.addEventListener('click', DM.closeDossier);
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && DM.state.drawerModel) DM.closeDossier();
  });

  /* reveal on scroll */
  let revealObserver = null;
  DM.initReveals = () => {
    const els = DM.$$('.reveal:not(.in)');
    if (!els.length) return;
    if (reduceMotion() || !('IntersectionObserver' in window)) {
      els.forEach((el) => el.classList.add('in'));
      return;
    }
    if (!revealObserver) {
      revealObserver = new IntersectionObserver((entries) => {
        entries.forEach((en) => {
          if (en.isIntersecting) {
            en.target.classList.add('in');
            revealObserver.unobserve(en.target);
          }
        });
      }, { threshold: 0.06, rootMargin: '0px 0px -6% 0px' });
    }
    els.forEach((el) => {
      if (el.dataset.rv) return;
      el.dataset.rv = '1';
      revealObserver.observe(el);
    });
  };

  /* active nav link */
  DM.initNav = () => {
    const links = DM.$$('#tabs a');
    const ids = ['overview', 'ladder', 'dragon', 'song', 'halite', 'website', 'archive', 'method'];
    const mapId = (id) => (id === 'method' ? 'archive' : id);
    let ticking = false;
    const update = () => {
      ticking = false;
      const y = (window.scrollY || window.pageYOffset || 0) + 170;
      let current = 'overview';
      ids.forEach((id) => {
        const el = document.getElementById(id);
        if (el && el.offsetTop <= y) current = id;
      });
      const active = mapId(current);
      links.forEach((a) => a.classList.toggle('active', a.dataset.sec === active));
    };
    const onScroll = () => {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(update);
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll);
    links.forEach((a) => a.addEventListener('click', () => {
      links.forEach((b) => b.classList.toggle('active', b === a));
    }));
    update();
  };

  /* hero embers */
  DM.initEmbers = () => {
    const canvas = document.getElementById('embers');
    if (!canvas || reduceMotion()) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const hero = document.getElementById('overview');
    let w = 0, h = 0, dpr = 1, raf = 0, running = false, last = 0;
    let parts = [];
    const COLORS = ['255,74,28', '255,138,76', '255,207,143', '214,92,48'];
    function resize() {
      const r = canvas.getBoundingClientRect();
      w = Math.max(1, r.width); h = Math.max(1, r.height);
      dpr = Math.min(2, window.devicePixelRatio || 1);
      canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const count = Math.max(20, Math.min(70, Math.round(w / 24)));
      parts = [];
      for (let i = 0; i < count; i++) parts.push(makeParticle(true));
    }
    function makeParticle(initial) {
      return {
        x: Math.random() * w,
        y: initial ? Math.random() * h : h + 8,
        r: 0.7 + Math.random() * 2.1,
        vy: 0.18 + Math.random() * 0.55,
        vx: (Math.random() - 0.5) * 0.24,
        a: 0.16 + Math.random() * 0.46,
        ph: Math.random() * Math.PI * 2,
        sp: 0.4 + Math.random() * 0.9,
        c: COLORS[Math.floor(Math.random() * COLORS.length)]
      };
    }
    function tick(now) {
      if (!running) return;
      const dt = Math.min(2.2, last ? (now - last) / 16.67 : 1);
      last = now;
      ctx.clearRect(0, 0, w, h);
      for (let i = 0; i < parts.length; i++) {
        const p = parts[i];
        p.y -= p.vy * dt;
        p.x += (p.vx + Math.sin(now * 0.0006 + p.ph) * 0.22) * dt;
        if (p.y < -12) { parts[i] = makeParticle(false); continue; }
        const flick = 0.55 + 0.45 * Math.sin(now * 0.0017 * p.sp + p.ph);
        ctx.beginPath();
        ctx.fillStyle = 'rgba(' + p.c + ',' + (p.a * flick).toFixed(3) + ')';
        ctx.shadowBlur = p.r * 5;
        ctx.shadowColor = 'rgba(' + p.c + ',.7)';
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.shadowBlur = 0;
      raf = requestAnimationFrame(tick);
    }
    function start() {
      if (running) return;
      running = true; last = 0;
      raf = requestAnimationFrame(tick);
    }
    function stop() {
      running = false;
      if (raf) cancelAnimationFrame(raf);
      raf = 0;
    }
    resize();
    window.addEventListener('resize', () => {
      const was = running; stop(); resize(); if (was) start();
    });
    if ('IntersectionObserver' in window && hero) {
      new IntersectionObserver((entries) => {
        entries.forEach((en) => { if (en.isIntersecting) start(); else stop(); });
      }, { threshold: 0.02 }).observe(hero);
    } else {
      start();
    }
    if (!document.hidden) start();
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) stop(); else start();
    });
  };

  DM.initCore = () => {
    if (B.logoTransparent) {
      const bl = document.getElementById('brandLogo');
      if (bl) bl.src = DM.assetUrl(B.logoTransparent);
    }
    if (B.logo) {
      const fl = document.getElementById('footLogo');
      if (fl) fl.src = DM.assetUrl(B.logo);
    }
    if (B.favicon) {
      const fav = document.getElementById('faviconLink');
      if (fav) fav.href = DM.assetUrl(B.favicon);
      const em = document.getElementById('consoleEmblem');
      if (em) em.src = DM.assetUrl(B.favicon);
    }
    initFeatured();
    initStats();
    DM.initEmbers();
  };
})();
