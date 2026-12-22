const data = window.DRAGONMAXING_DATA;
const tournament = window.HALITE2_DATA;
const page = document.querySelector('#page');
const dialog = document.querySelector('#detail');
const detail = document.querySelector('#detail-content');
const excluded = new Set(data.boycottedIds);
const active = data.models.filter(model => !excluded.has(model.id));
const labels = {overall:'Overall leaderboard', dragon:'3D Dragon', song:'30s Song', halite:'Halite II', website:'Website Design', 'boycot-anthropic':'Archive'};
const escape = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
const score = value => Number.isFinite(value) ? value.toFixed(1) : '—';
const isScored = entry => entry?.status === 'scored' && Number.isFinite(entry.score);
const rank = entries => [...entries].sort((a,b) => (b.value ?? -Infinity) - (a.value ?? -Infinity));
const modelLabel = model => `<span class="lab" aria-hidden="true">${data.logos[model.lab] || ''}</span>${escape(model.name)}`;
const table = (headers, rows) => `<div class="table"><table><thead><tr>${headers.map(header => `<th scope="col">${header}</th>`).join('')}</tr></thead><tbody>${rows.map(row => `<tr>${row.map(cell => `<td>${cell}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
const heading = (title, description) => `<h1>${title}</h1><p class="sub">${description}</p>`;
const points = value => `<span class="score">${score(value)}</span>`;
const section = (title, content) => `<section class="section"><h2>${title}</h2>${content}</section>`;
let replayCleanup;
let viewerRequest = 0;
function resetViewer() {
  viewerRequest++;
  replayCleanup?.();
  replayCleanup = undefined;
}
dialog.addEventListener('close', () => {
  if (dialog.open) return;
  resetViewer();
  detail.replaceChildren();
});
function openDetail(title, content) {
  resetViewer();
  document.querySelector('#detail-title').textContent = title;
  detail.innerHTML = content;
  if (!dialog.open) dialog.showModal();
}
function overall() {
  const showWeb = active.some(model => isScored(data.websites[model.id]));
  const entries = rank(active.map(model => {
    const results = [model, data.songs[model.id], ...(showWeb ? [data.websites[model.id]] : [])];
    const scores = results.filter(isScored).map(entry => entry.score);
    return {model, results, value:scores.length ? scores.reduce((sum, value) => sum + value, 0) / scores.length : undefined};
  }));
  const featured = rank(active.filter(model => model.img && isScored(model)).map(model => ({model,value:model.score})))[0].model;
  return `<section class="hero"><img src="${escape(featured.img)}" alt=""><span class="kicker">THE DRAGONMAXING BENCHMARKS</span><h1>The Ember<br>Index.</h1><p>Dragons built in Blender, music made in code, bots battling for space, and websites built by the models themselves.</p><button class="hero-meta" data-dragon="${escape(featured.id)}">${escape(featured.dragon)} ↗</button></section>
  <div class="stats"><div><strong>${active.length}</strong><span>Active models</span></div><div><strong>04</strong><span>Benchmarks</span></div><div><strong>${tournament.total_matches}</strong><span>Halite II matches</span></div></div>
  <h2>Overall leaderboard</h2><p class="sub">Mean of each model’s available scores out of 10. Halite II has its own TrueSkill ranking.</p>
  ${table(['Rank','Model','Average','3D Dragon','30s Song',...(showWeb ? ['Website'] : [])],entries.map(({model,results,value},index) => [value == null ? '—' : index+1,modelLabel(model),points(value),...results.map(entry => points(isScored(entry) ? entry.score : undefined))]))}`;
}
function card(model, entry, type) {
  const title = type === 'dragon' ? model.dragon : entry.title;
  const image = type === 'dragon' ? model.img : type === 'website' ? entry.preview : null;
  const playable = type === 'song' && entry.audio;
  return `<article class="card">${image ? `<img loading="lazy" class="${model.fit && type === 'dragon' ? 'contain' : ''}" src="${escape(image)}" alt="${escape(title)}">` : ''}
  <div class="body"><span class="tag">${isScored(entry) ? score(entry.score)+' / 10' : escape(entry.status === 'unscored' ? 'Ready to score' : entry.status || 'Queued')}${entry.time ? ' · '+escape(entry.time) : ''}</span>
  <h3>${escape(title || model.name)}</h3><p>${modelLabel(model)}${entry.duration ? ' · '+escape(entry.duration)+(typeof entry.duration === 'number' ? 's' : '') : ''}</p>
  ${entry.summary ? `<p>${escape(entry.summary)}</p>` : ''}
  ${playable ? `<audio controls preload="none" aria-label="${escape(title)}" src="${escape(entry.audio)}"></audio>` : ''}
  ${type === 'dragon' && image ? `<button data-dragon="${escape(model.id)}">View render ↗</button>` : ''}
  ${type === 'website' && entry.url ? `<button data-site="${escape(model.id)}">Open design ↗</button>` : ''}</div></article>`;
}
function benchmark(type) {
  const descriptions = {dragon:'Procedural dragons built with the Blender CLI.',song:'Short compositions generated with SCAMP.',website:'Explore the model-built designs competing in this benchmark.'};
  const records = active.map(model => {
    const entry = type === 'dragon' ? model : data[type === 'song' ? 'songs' : 'websites'][model.id];
    return {model,entry,value:isScored(entry) ? entry.score : undefined};
  });
  const scored = rank(records.filter(record => record.value != null));
  const ready = records.filter(({entry,value}) => entry && entry.status !== 'generate' && value == null);
  const queued = records.filter(({entry}) => !entry || entry.status === 'generate');
  const gallery = records => `<div class="grid">${records.map(({model,entry}) => card(model,entry,type)).join('')}</div>`;
  return heading(labels[type], descriptions[type]) +
    (scored.length ? section('Leaderboard',table(['Rank','Model','Entry','Score','Build time'],scored.map(({model,entry,value},index) => [index+1,modelLabel(model),escape(entry.title || model.dragon),points(value),escape(entry.time || '—')]))) : '') +
    (scored.length ? section(type === 'dragon' ? 'Render gallery' : type === 'song' ? 'Track library' : 'Scored designs',gallery(scored)) : '') +
    (ready.length ? section(type === 'website' ? 'Ready to score' : 'Other entries',gallery(ready)) : '') +
    (queued.length ? section('Generation queue',table(['Model','Status'],queued.map(({model}) => [modelLabel(model),'Queued']))) : '');
}
function halite() {
  const bots = tournament.leaderboard.filter(bot => !excluded.has(bot.id));
  return heading('Halite II','Space strategy tournament. Ranked by TrueSkill (μ − 3σ).') +
    section('TrueSkill leaderboard',table(['Rank','Bot','TrueSkill','μ','σ','Games','Wins','Win rate'],bots.map((bot,index) => [index+1,escape(bot.bot_name),points(bot.rank_score),score(bot.mu),score(bot.sigma),bot.games,bot.wins,`${bot.win_rate.toFixed(1)}%`]))) +
    section('Match replays',`<p class="sub">Browse ${tournament.replays.length} matches and watch them turn by turn.</p><div class="controls"><input id="search" type="search" aria-label="Search matches" placeholder="Search by bot or match ID"><select id="players" aria-label="Number of players"><option value="">All formats</option><option value="2">2 players</option><option value="4">4 players</option></select></div><div id="matches"></div>`);
}
const batchSize = 12;
let matchPage = 0;
function renderMatches() {
  const search = document.querySelector('#search').value.trim().toLowerCase();
  const format = document.querySelector('#players').value;
  const matches = tournament.replays.filter(match => (!format || String(match.num_players) === format) &&
    [match.id,...match.players.map(player => player.bot_name)].some(value => String(value).toLowerCase().includes(search)));
  const start = matchPage * batchSize;
  document.querySelector('#matches').innerHTML = matches.length ? table(['Match','Winner','Map','Turns','Replay'],matches.slice(start,start+batchSize).map(match => [
    escape(match.id),escape(match.players.find(player => player.rank === 1)?.bot_name || '—'),match.dims.join(' × '),match.turns,`<button data-match="${escape(match.id)}">Watch ↗</button>`
  ])) + `<div class="controls paging"><button data-page="-1" ${start ? '' : 'disabled'}>Previous</button><span>${start+1}–${Math.min(start+batchSize,matches.length)} of ${matches.length}</span><button data-page="1" ${start+batchSize < matches.length ? '' : 'disabled'}>Next</button></div>` : '<p class="empty">No matches found.</p>';
}
function render() {
  const key = location.hash.slice(1);
  const route = Object.hasOwn(labels,key) ? key : 'overall';
  if (dialog.open) dialog.close();
  document.querySelector('#crumb').textContent = labels[route];
  document.querySelectorAll('nav a').forEach(link => {
    if (link.hash === '#'+route) link.setAttribute('aria-current','page');
    else link.removeAttribute('aria-current');
  });
  if (route === 'overall') page.innerHTML = overall();
  else if (route === 'halite') {
    page.innerHTML = halite();
    matchPage = 0;
    renderMatches();
  } else if (route === 'boycot-anthropic') {
    page.innerHTML = heading('Archive','No longer covered · excluded from leaderboard rankings') +
      `<div class="grid">${data.models.filter(model => excluded.has(model.id)).map(model => card(model,model,'dragon')).join('')}</div>`;
  } else page.innerHTML = benchmark(route);
  window.scrollTo(0,0);
}
page.addEventListener('input', event => {
  if (['search','players'].includes(event.target.id)) {
    matchPage = 0;
    renderMatches();
  }
});
page.addEventListener('click', async event => {
  const button = event.target.closest('button');
  if (!button) return;
  const {dragon, site, match, page:direction} = button.dataset;
  if (dragon) {
    const model = data.models.find(model => model.id === dragon);
    openDetail(model.dragon,`<img class="full-render" src="${escape(model.img)}" alt="${escape(model.dragon)}"><p>${modelLabel(model)} · ${points(model.score)} / 10 · ${escape(model.time)}</p><p class="sub">${escape(model.summary)}</p>`);
  }
  if (site) {
    if (window.parent !== window) window.parent.postMessage({type:'dragonmaxing:switch-site',siteId:site},'*');
    else location.href = data.websites[site].url;
  }
  if (direction) {
    matchPage += Number(direction);
    renderMatches();
    document.querySelector(`[data-page="${direction}"]:not(:disabled), [data-page]:not(:disabled)`)?.focus();
  }
  if (match) {
    const replay = tournament.replays.find(record => String(record.id) === match);
    openDetail('Match '+match,`<p class="sub">${replay.players.map(player => escape(player.bot_name)).join(' · ')}</p><div></div>`);
    const container = detail.lastElementChild;
    const request = viewerRequest;
    try {
      const cleanup = await window.mountHaliteViewer(container,replay.file);
      if (request === viewerRequest && dialog.open) replayCleanup = cleanup;
      else cleanup?.();
    } catch {
      if (request === viewerRequest) container.textContent = 'This replay could not be loaded.';
    }
  }
});
window.addEventListener('hashchange',render);
render();
