document.querySelectorAll('[data-copy]').forEach(button => button.addEventListener('click', async () => {
  try { await navigator.clipboard.writeText(document.getElementById(button.dataset.copy).textContent); button.textContent = 'Copied ✓'; }
  catch { button.textContent = 'Select the key above to copy'; }
}));
document.querySelectorAll('[data-share]').forEach(button => button.addEventListener('click', async () => {
  try { await navigator.clipboard.writeText(location.href); button.textContent = 'Link copied ✓'; }
  catch { button.textContent = 'Copy the address in your browser'; }
}));
document.querySelectorAll('[data-confirm]').forEach(form => form.addEventListener('submit', event => {
  if (!confirm(form.dataset.confirm)) event.preventDefault();
}));
