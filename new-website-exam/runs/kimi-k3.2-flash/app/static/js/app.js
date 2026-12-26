(function () {
  'use strict';

  // Theme toggle (Paper <-> Night Watch)
  document.querySelectorAll('.theme-toggle').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var html = document.documentElement;
      var next = html.dataset.theme === 'night' ? 'paper' : 'night';
      html.dataset.theme = next;
      try { localStorage.setItem('cb_theme', next); } catch (e) {}
    });
  });

  // Copy helpers
  function copyText(text, button) {
    var done = function () {
      if (!button) return;
      var old = button.textContent;
      button.textContent = 'Copied!';
      setTimeout(function () { button.textContent = old; }, 1600);
    };
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done).catch(function () { fallbackCopy(text); done(); });
    } else {
      fallbackCopy(text);
      done();
    }
  }
  function fallbackCopy(text) {
    var ta = document.createElement('textarea');
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand('copy'); } catch (e) {}
    document.body.removeChild(ta);
  }

  document.querySelectorAll('[data-copy]').forEach(function (btn) {
    btn.addEventListener('click', function () { copyText(btn.getAttribute('data-copy'), btn); });
  });
  document.querySelectorAll('[data-copy-target]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var el = document.querySelector(btn.getAttribute('data-copy-target'));
      if (el) copyText(el.textContent, btn);
    });
  });
  document.querySelectorAll('[data-reveal-token]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var input = btn.parentElement.querySelector('.token-input');
      if (input) {
        var showing = input.type === 'text';
        input.type = showing ? 'password' : 'text';
        btn.textContent = showing ? (btn.dataset.label || 'Reveal') : 'Hide';
      }
    });
  });

  // Bookmarks (localStorage Field Kit)
  function getSaved() {
    try { return JSON.parse(localStorage.getItem('cb_saved') || '[]'); } catch (e) { return []; }
  }
  function setSaved(list) {
    try { localStorage.setItem('cb_saved', JSON.stringify(list)); } catch (e) {}
  }
  function syncBookmarkButtons() {
    var saved = getSaved();
    document.querySelectorAll('[data-bookmark]').forEach(function (btn) {
      var slug = btn.getAttribute('data-bookmark');
      var on = saved.indexOf(slug) !== -1;
      btn.classList.toggle('is-saved', on);
      var label = btn.querySelector('span');
      if (label) label.textContent = on ? 'Saved' : 'Save';
    });
  }
  document.querySelectorAll('[data-bookmark]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var slug = btn.getAttribute('data-bookmark');
      var saved = getSaved();
      var idx = saved.indexOf(slug);
      if (idx === -1) saved.push(slug); else saved.splice(idx, 1);
      setSaved(saved);
      syncBookmarkButtons();
    });
  });
  syncBookmarkButtons();

  document.querySelectorAll('[data-bookmarks-list]').forEach(function (box) {
    var saved = getSaved();
    if (!saved.length) {
      box.innerHTML = '<p class="muted-text">Nothing bookmarked yet. Hit “Save” on any article to build a reading list.</p>';
      return;
    }
    Promise.all(saved.map(function (slug) {
      return fetch('/api/articles/' + encodeURIComponent(slug)).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; });
    })).then(function (items) {
      var valid = items.filter(Boolean);
      if (!valid.length) { box.innerHTML = '<p class="muted-text">Saved stories are no longer available.</p>'; return; }
      box.innerHTML = valid.map(function (a) {
        return '<div class="saved-item"><a href="' + a.url + '"><strong>' + escapeHtml(a.title) + '</strong></a>' +
          '<span class="mono-muted">' + escapeHtml(a.category) + '</span></div>';
      }).join('');
    });
  });

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  // Share
  document.querySelectorAll('[data-share]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var slug = btn.getAttribute('data-share');
      copyText(window.location.origin + '/article/' + slug, null);
      var label = btn.querySelector('span');
      if (label) {
        var old = label.textContent;
        label.textContent = 'Copied!';
        setTimeout(function () { label.textContent = old; }, 1600);
      }
    });
  });

  // Signal Boost
  document.querySelectorAll('[data-boost]').forEach(function (btn) {
    var slug = btn.getAttribute('data-boost');
    var boosted = [];
    try { boosted = JSON.parse(localStorage.getItem('cb_boosted') || '[]'); } catch (e) {}
    if (boosted.indexOf(slug) !== -1) btn.classList.add('is-boosted');
    btn.addEventListener('click', function () {
      var rect = btn.getBoundingClientRect();
      spawnSparks(rect.left + rect.width / 2, rect.top + rect.height / 2);
      if (btn.dataset.busy === '1') return;
      btn.dataset.busy = '1';
      fetch('/api/articles/' + encodeURIComponent(slug) + '/boost', { method: 'POST' })
        .then(function (r) { return r.json(); })
        .then(function (data) {
          if (data && typeof data.boosts === 'number') {
            var countEl = btn.querySelector('.boost-count');
            if (countEl) countEl.textContent = data.boosts;
          }
          btn.classList.add('is-boosted');
          var b = [];
          try { b = JSON.parse(localStorage.getItem('cb_boosted') || '[]'); } catch (e) {}
          if (b.indexOf(slug) === -1) { b.push(slug); try { localStorage.setItem('cb_boosted', JSON.stringify(b)); } catch (e) {} }
        })
        .catch(function () {})
        .finally(function () { btn.dataset.busy = '0'; });
    });
  });

  function spawnSparks(x, y) {
    for (var i = 0; i < 14; i++) {
      var s = document.createElement('div');
      s.className = 'boost-spark';
      var angle = (Math.PI * 2 * i) / 14 + Math.random() * 0.4;
      var dist = 40 + Math.random() * 55;
      s.style.left = (x - 4) + 'px';
      s.style.top = (y - 4) + 'px';
      s.style.setProperty('--dx', Math.cos(angle) * dist + 'px');
      s.style.setProperty('--dy', (Math.sin(angle) * dist - 25) + 'px');
      s.style.background = i % 2 ? '#f0b24a' : '#c8432b';
      document.body.appendChild(s);
      setTimeout(function (node) { node.remove(); }.bind(null, s), 850);
    }
  }

  // Reading progress bar on article pages
  var progressBar = document.getElementById('reading-progress-bar');
  var articleBody = document.querySelector('.dropcap');
  if (progressBar && articleBody) {
    var onScroll = function () {
      var rect = articleBody.getBoundingClientRect();
      var total = rect.height - window.innerHeight + 160;
      var done = Math.min(Math.max((160 - rect.top) / (total || 1), 0), 1);
      progressBar.style.width = (done * 100) + '%';
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
  }

  // Admin: live markdown preview
  var mdEditor = document.getElementById('md-editor');
  var mdPreview = document.getElementById('md-preview');
  if (mdEditor && mdPreview) {
    var timer = null;
    var doPreview = function () {
      fetch('/admin/preview', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ markdown: mdEditor.value })
      }).then(function (r) { return r.ok ? r.json() : null; })
        .then(function (data) { if (data && data.html !== undefined) mdPreview.innerHTML = data.html; })
        .catch(function () {});
    };
    mdEditor.addEventListener('input', function () {
      clearTimeout(timer);
      timer = setTimeout(doPreview, 350);
    });
    document.querySelectorAll('[data-md-toolbar] button').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var start = mdEditor.selectionStart, end = mdEditor.selectionEnd;
        var val = mdEditor.value;
        var sel = val.slice(start, end) || 'text';
        if (btn.hasAttribute('data-md-bold')) {
          mdEditor.value = val.slice(0, start) + '**' + sel + '**' + val.slice(end);
        } else {
          var prefix = btn.getAttribute('data-md-wrap') || '## ';
          mdEditor.value = val.slice(0, start) + '\n' + prefix + sel + '\n' + val.slice(end);
        }
        mdEditor.focus();
        doPreview();
      });
    });
  }

  // Admin: preset image gallery picker
  document.querySelectorAll('[data-image-pick]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var input = document.getElementById('image-url-input');
      if (input) {
        input.value = btn.getAttribute('data-image-pick');
        document.querySelectorAll('[data-image-pick]').forEach(function (b) { b.classList.remove('is-selected'); });
        btn.classList.add('is-selected');
      }
    });
  });

  // Developers page: live MCP JSON-RPC tester
  document.querySelectorAll('.mcp-tester').forEach(function (box) {
    var runBtn = box.querySelector('[data-mcp-run]');
    var out = box.querySelector('[data-mcp-output]');
    if (!runBtn || !out) return;
    runBtn.addEventListener('click', function () {
      var endpoint = box.getAttribute('data-mcp-endpoint');
      var tool = box.querySelector('[data-mcp-tool]').value;
      var token = box.querySelector('[data-mcp-token]').value.trim();
      var arg = box.querySelector('[data-mcp-arg]').value.trim();
      var args = {};
      if (tool === 'search_articles') args = { query: arg || 'Cedarbrook', limit: 3 };
      else if (tool === 'get_article') args = { slug_or_id: arg || 'mill-creek-runoff-readings-town-hall-kept-out-of-the-packet' };
      else if (tool === 'get_latest_news') args = { limit: 3 };

      out.textContent = 'Calling ' + tool + ' via MCP over HTTP…';
      var headers = { 'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream' };
      if (token) headers['Authorization'] = 'Bearer ' + token;
      fetch(endpoint, {
        method: 'POST',
        headers: headers,
        body: JSON.stringify({ jsonrpc: '2.0', id: Date.now(), method: 'tools/call', params: { name: tool, arguments: args } })
      }).then(function (r) { return r.json(); })
        .then(function (json) {
          var textOut = '';
          try {
            if (json.result && json.result.structuredContent) {
              var sc = json.result.structuredContent;
              if (sc && typeof sc === 'object' && Object.keys(sc).length === 1 && 'result' in sc) sc = sc.result;
              textOut = JSON.stringify(sc, null, 2);
            } else if (json.result && json.result.content) {
              textOut = json.result.content.map(function (c) { return c.text || ''; }).join('\n');
            }
          } catch (e) {}
          out.textContent = textOut ? ('isError: ' + (json.result && json.result.isError) + '\n\n' + textOut) : JSON.stringify(json, null, 2);
        })
        .catch(function (err) { out.textContent = 'MCP call failed: ' + err; });
    });
  });
})();
