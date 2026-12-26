(() => {
  const key = 'northline-saved';
  let saved;
  try { saved = new Set(JSON.parse(localStorage.getItem(key) || '[]')); } catch { saved = new Set(); }
  function refresh() {
    document.querySelectorAll('[data-save]').forEach(btn => {
      const on = saved.has(btn.dataset.save);
      btn.setAttribute('aria-pressed',String(on)); btn.setAttribute('aria-label',on?'Remove saved story':'Save story');
    });
    let count = 0;
    document.querySelectorAll('.saved-list [data-story]').forEach(card => {
      card.hidden = !saved.has(card.dataset.story); if(!card.hidden) count++;
    });
    const empty = document.querySelector('#saved-empty'); if(empty) empty.hidden = count > 0;
  }
  document.querySelectorAll('[data-save]').forEach(btn => btn.addEventListener('click',() => {
    const slug=btn.dataset.save; saved.has(slug)?saved.delete(slug):saved.add(slug);
    try {localStorage.setItem(key,JSON.stringify([...saved]));} catch {}
    refresh();
  }));
  refresh();
})();
