(function () {
  'use strict';
  const DM = window.DM;
  if (!DM) return;
  const esc = DM.esc;
  const D = DM.D;

  DM.websiteList = DM.activeMetrics
    .filter((x) => x.webObj)
    .sort((a, b) => {
      const as = a.website == null ? -1 : a.website;
      const bs = b.website == null ? -1 : b.website;
      return (bs - as) || String(a.model.name).localeCompare(String(b.model.name));
    });

  DM.switchSite = (id, url) => {
    const w = DM.getWebsite(id);
    const entryUrl = url || (w && w.url) || '';
    const msg = { type: 'dragonmaxing:switch-site', siteId: id };
    if (window.parent && window.parent !== window) {
      try {
        window.parent.postMessage(msg, '*');
      } catch (err) {
        if (entryUrl) window.location.href = entryUrl;
      }
    } else if (entryUrl) {
      window.location.href = entryUrl;
    }
  };

  function renderCurrent() {
    const box = document.getElementById('websiteCurrent');
    if (!box) return;
    const m = DM.getModel(DM.CURRENT_ID) || { name: 'DeepSeek V4.1 Flash (Q3)', lab: 'deepseek' };
    box.innerHTML = '<div class="current-site reveal">' +
      '<div class="cs-main">' +
        '<span class="mono-kicker">You are here · this page</span>' +
        '<h3>The Cinder Codex</h3>' +
        '<p>' + esc(m.name) + ' built this page as its Website Design entry. It is submitted, self-contained, and ready to score.</p>' +
      '</div>' +
      '<div class="cs-side">' +
        '<span class="status-chip">Ready to score · in review</span>' +
        '<span class="mono-dim">' + esc(m.name) + ' · current design</span>' +
      '</div>' +
      '</div>';
  }

  function renderReady() {
    const box = document.getElementById('websiteReady');
    if (!box) return;
    const m = DM.getModel(DM.CURRENT_ID) || { name: 'DeepSeek V4.1 Flash (Q3)', lab: 'deepseek', id: DM.CURRENT_ID };
    box.innerHTML = '<div class="ready-block reveal">' +
      '<div class="queue-head"><span class="mono-kicker">Ready to score</span><span class="mono-dim">01 submitted · awaiting judges</span></div>' +
      '<div class="queue-list">' +
        '<span class="queue-chip current"><span class="q-dot"></span><b>The Cinder Codex</b><span>· ' + esc(m.name) + '</span><em>awaiting score</em>' +
        '<button type="button" class="small-btn accent" data-site="' + esc(m.id) + '">Switch to this design ↗</button></span>' +
      '</div>' +
      '</div>';
  }

  function renderGrid() {
    const grid = document.getElementById('websiteGrid');
    const count = document.getElementById('websiteCount');
    if (!grid) return;
    const scored = DM.websiteList.filter((x) => x.website != null);
    if (count) count.textContent = DM.pad2(scored.length) + ' scored · ' + DM.pad2(DM.websiteList.length) + ' submitted';
    grid.innerHTML = scored.map((it, i) => {
      const w = it.webObj;
      const m = it.model;
      const heat = DM.heatColor(it.website);
      return '<article class="web-card reveal">' +
        '<div class="wc-img">' +
          (w.preview ? '<img src="' + esc(DM.assetUrl(w.preview)) + '" alt="Preview of ' + esc(w.title || m.name) + '" loading="lazy">' : '') +
          '<span class="wc-rank">No. ' + DM.pad2(i + 1) + '</span>' +
          '<span class="wc-score" style="color:' + heat + '">' + DM.scoreText(it.website) + '</span>' +
        '</div>' +
        '<div class="wc-body">' +
          '<div class="wc-model">' + esc(m.name) + ' · ' + esc(m.lab) + '</div>' +
          '<h3 class="wc-title">' + esc(w.title || 'Untitled design') + '</h3>' +
          '<p class="wc-summary">' + esc(w.summary || '') + '</p>' +
          '<div class="wc-foot">' +
            '<span class="wc-time">' + (w.time ? 'Built in ' + esc(w.time) : 'Submission') + '</span>' +
            '<button type="button" class="small-btn accent wc-open" data-site="' + esc(m.id) + '">Open design ↗</button>' +
          '</div>' +
        '</div>' +
        '</article>';
    }).join('');
  }

  function renderQueue() {
    const box = document.getElementById('websiteQueue');
    if (!box) return;
    const missing = DM.activeModels.filter((m) => !DM.getWebsite(m.id));
    box.innerHTML = '<div class="queue-head"><span class="mono-kicker">Awaiting a build</span><span class="mono-dim">' + DM.pad2(missing.length) + ' active models · no website submitted</span></div>' +
      '<div class="queue-list">' + missing.map((m) =>
        '<span class="queue-chip"><span class="q-dot"></span><b>' + esc(m.name) + '</b><span>· ' + esc(m.lab) + '</span><em>queued</em></span>'
      ).join('') + '</div>';
  }

  /* archive */
  function renderArchive() {
    const grid = document.getElementById('archiveGrid');
    if (!grid) return;
    const list = (D.models || []).filter((m) => DM.isExcluded(m.id));
    grid.innerHTML = list.map((m) => {
      const mm = DM.metricsFor(m);
      const img = m.img ? '<img src="' + esc(DM.assetUrl(m.img)) + '" alt="' + esc(m.dragon || m.name) + '" loading="lazy">' : '<span class="ar-noimg">NO PLATE</span>';
      const stat = (label, val) => '<span class="ar-stat">' + label + ' <b>' + DM.scoreText(val) + '</b></span>';
      return '<article class="ar-card reveal">' +
        '<div class="ar-img">' + img + '</div>' +
        '<div class="ar-body">' +
          '<span class="ar-tag">Excluded</span>' +
          '<h3 class="ar-name">' + esc(m.name) + '</h3>' +
          '<div class="ar-id">' + esc(m.id) + '</div>' +
          '<div class="ar-stats">' +
            stat('Dragon', mm.dragon) + stat('Song', mm.song) + stat('Halite', mm.halite) + stat('Website', mm.website) + stat('Open', mm.openSource) +
          '</div>' +
          (m.summary ? '<p class="ar-summary">' + esc(m.summary) + '</p>' : '') +
        '</div>' +
        '</article>';
    }).join('');
  }

  /* method */
  function renderMethod() {
    const weightsEl = document.getElementById('methodWeights');
    const noteEl = document.getElementById('methodWeightsNote');
    const rubricEl = document.getElementById('methodRubric');
    const openNote = document.getElementById('methodOpenNote');
    if (weightsEl) {
      const rows = [
        ['dragon', 'Dragon', DM.WEIGHTS.dragon || 0],
        ['song', 'Song', DM.WEIGHTS.song || 0],
        ['halite2', 'Halite II', DM.WEIGHTS.halite2 || 0],
        ['website', 'Website', DM.WEIGHTS.website || 0],
        ['openSource', 'Open Source', DM.WEIGHTS.openSource || 0]
      ];
      const max = Math.max.apply(null, rows.map((r) => Number(r[2]) || 0).concat([1]));
      weightsEl.innerHTML = rows.map((r) =>
        '<div class="mw-row"><span class="mw-label">' + r[1] + '</span>' +
        '<span class="mw-bar"><i style="width:' + ((Number(r[2]) || 0) / max * 100) + '%"></i></span>' +
        '<span class="mw-weight">×' + r[2] + '</span></div>'
      ).join('');
      if (noteEl) noteEl.textContent = 'Weights are renormalized over the disciplines each model actually completed; a missing trial is not scored as zero. Overall = weighted sum ÷ sum of available weights.';
    }
    if (rubricEl) {
      const items = Array.isArray(D.openSourceRubric) ? D.openSourceRubric : [];
      rubricEl.innerHTML = items.map((it) => {
        const pts = Number(it.points);
        return '<div class="rub-row" title="' + esc(it.description || '') + '">' +
          '<span class="rub-label">' + esc(it.tier || it.label || it.id) + '</span>' +
          '<span class="rub-pts ' + (pts < 0 ? 'minus' : 'plus') + '">' + esc(it.label || (pts > 0 ? '+' + pts : String(pts))) + '</span>' +
          '</div>';
      }).join('');
      if (openNote) openNote.textContent = 'Open-source score is the rubric sum clamped to the 0–10 scale; it carries weight 1 in the overall mean.';
    }
  }

  /* switching */
  document.addEventListener('click', (e) => {
    const btn = e.target.closest('#website [data-site], #websiteReady [data-site]');
    if (!btn) return;
    const id = btn.dataset.site;
    const w = DM.getWebsite(id);
    DM.switchSite(id, w && w.url);
  });

  DM.renderWebArchive = () => {
    renderCurrent();
    renderReady();
    renderGrid();
    renderQueue();
    renderArchive();
    renderMethod();
    DM.initReveals();
  };
})();
