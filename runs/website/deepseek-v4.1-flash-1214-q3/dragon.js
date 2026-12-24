(function () {
  'use strict';
  const DM = window.DM;
  if (!DM) return;
  const state = DM.state;
  const esc = DM.esc;

  DM.dragonList = DM.activeMetrics
    .filter((x) => x.model && x.model.img)
    .sort((a, b) => {
      const ad = a.dragon == null ? -1 : a.dragon;
      const bd = b.dragon == null ? -1 : b.dragon;
      return (bd - ad) || String(a.model.name).localeCompare(String(b.model.name));
    });

  function renderStage() {
    const box = document.getElementById('dragonStage');
    const list = DM.dragonList;
    if (!box || !list.length) return;
    const i = ((state.dragonIndex % list.length) + list.length) % list.length;
    state.dragonIndex = i;
    const it = list[i];
    const m = it.model;
    const scored = list.filter((x) => x.dragon != null).length;
    const heat = DM.heatColor(it.dragon);
    const status = String(m.status || (it.dragon == null ? 'unscored' : 'scored'));
    box.innerHTML =
      '<div class="stage-plate">' +
        '<div class="dragon-frame">' +
          '<span class="corner c1"></span><span class="corner c2"></span><span class="corner c3"></span><span class="corner c4"></span>' +
          '<span class="plate-no">PLATE ' + DM.pad2(i + 1) + ' / ' + DM.pad2(list.length) + '</span>' +
          '<span class="plate-vert">3D Dragon · render</span>' +
          '<img src="' + esc(DM.assetUrl(m.img)) + '" alt="' + esc(m.dragon || m.name) + '" loading="lazy">' +
        '</div>' +
        '<div class="stage-caption"><span><b>' + esc(m.name) + '</b> · ' + esc(m.lab) + '</span><span>' + esc(scored) + ' scored plates</span></div>' +
      '</div>' +
      '<div class="dd">' +
        '<div class="dd-top">' + DM.labLogo(m.lab, 'lg') + '<span class="dd-kicker">' + esc(m.name) + ' · ' + esc(m.lab) + '</span></div>' +
        '<h3 class="dd-name">' + esc(m.dragon || 'Untitled dragon') + '</h3>' +
        '<div class="dd-score-row">' +
          DM.scoreRing(it.dragon, 108) +
          '<div>' +
            '<div class="dd-score" style="color:' + heat + '">' + DM.scoreText(it.dragon) + '<small>/ 10</small></div>' +
            '<div class="dd-kicker">Judge score · 3D Dragon</div>' +
          '</div>' +
        '</div>' +
        '<div class="dd-meta-grid">' +
          '<div class="dd-meta"><span>Generation time</span><b>' + esc(m.time || '—') + '</b></div>' +
          '<div class="dd-meta"><span>Date</span><b>' + esc(m.date || '—') + '</b></div>' +
          '<div class="dd-meta"><span>Status</span><b>' + esc(status) + '</b></div>' +
        '</div>' +
        (m.summary ? '<p class="dd-summary">' + esc(m.summary) + '</p>' : '') +
        '<div class="dd-controls">' +
          '<button type="button" class="small-btn" data-step="-1">◀ Prev plate</button>' +
          '<button type="button" class="small-btn" data-step="1">Next plate ▶</button>' +
          '<button type="button" class="small-btn accent" data-model="' + esc(m.id) + '">Full dossier ↗</button>' +
          '<span class="dd-count">Plate ' + DM.pad2(i + 1) + ' / ' + DM.pad2(list.length) + '</span>' +
        '</div>' +
      '</div>';
    DM.initReveals();
  }

  function updateSelected() {
    DM.$$('#dragonGrid .d-card').forEach((c) => {
      c.classList.toggle('selected', Number(c.dataset.idx) === state.dragonIndex);
    });
  }

  function renderGallery() {
    const grid = document.getElementById('dragonGrid');
    const count = document.getElementById('dragonCount');
    const list = DM.dragonList;
    if (!grid) return;
    if (count) {
      const scored = list.filter((x) => x.dragon != null).length;
      count.textContent = DM.pad2(scored) + ' scored · ' + DM.pad2(list.length) + ' plates · click to inspect';
    }
    grid.innerHTML = list.map((it, i) => {
      const m = it.model;
      const w = it.dragon == null ? 0 : Math.max(0, Math.min(10, it.dragon)) * 10;
      return '<button type="button" class="d-card reveal' + (i === state.dragonIndex ? ' selected' : '') + '" data-idx="' + i + '" style="--heat:' + DM.heatColor(it.dragon) + '" title="' + esc(m.name) + ' — ' + esc(m.dragon || 'unscored') + '">' +
        '<span class="dc-img"><img src="' + esc(DM.assetUrl(m.img)) + '" alt="' + esc(m.dragon || m.name) + '" loading="lazy">' +
          '<span class="dc-rank">' + DM.pad2(i + 1) + '</span>' +
          '<span class="dc-score" style="color:' + DM.heatColor(it.dragon) + '">' + DM.scoreText(it.dragon) + '</span>' +
        '</span>' +
        '<span class="dc-body">' +
          '<span class="dc-model">' + esc(m.name) + '</span>' +
          '<span class="dc-name">' + esc(m.dragon || 'Untitled dragon') + '</span>' +
          '<span class="dc-foot"><span>' + esc(m.time || m.status || '—') + '</span><span>' + esc(m.lab) + '</span></span>' +
          '<span class="dc-bar"><i style="--w:' + w + '%"></i></span>' +
        '</span>' +
        '</button>';
    }).join('');
    DM.initReveals();
  }

  function scrollToStage() {
    const stage = document.getElementById('dragonStage');
    if (!stage) return;
    const behavior = (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) ? 'auto' : 'smooth';
    stage.scrollIntoView({ behavior: behavior, block: 'start' });
  }

  function select(idx, scroll) {
    const list = DM.dragonList;
    if (!list.length) return;
    state.dragonIndex = ((idx % list.length) + list.length) % list.length;
    renderStage();
    updateSelected();
    if (scroll) scrollToStage();
  }

  DM.dragonSelectById = (id) => {
    const idx = DM.dragonList.findIndex((x) => x.id.toLowerCase() === String(id || '').toLowerCase());
    if (idx < 0) return;
    select(idx, true);
  };

  DM.renderDragon = () => {
    renderGallery();
    renderStage();
    updateSelected();
  };

  const grid = document.getElementById('dragonGrid');
  if (grid) {
    grid.addEventListener('click', (e) => {
      const card = e.target.closest('.d-card');
      if (!card) return;
      select(Number(card.dataset.idx), true);
    });
  }
  const stage = document.getElementById('dragonStage');
  if (stage) {
    stage.addEventListener('click', (e) => {
      const step = e.target.closest('[data-step]');
      if (step) { select(state.dragonIndex + Number(step.dataset.step), false); return; }
      const modelBtn = e.target.closest('[data-model]');
      if (modelBtn) DM.openDossier(modelBtn.dataset.model);
    });
  }
})();
