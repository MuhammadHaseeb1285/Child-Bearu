const still = matchMedia('(prefers-reduced-motion: reduce)').matches;

// numbers count up
document.querySelectorAll('[data-count]').forEach(el => {
  const to = Number(el.dataset.count), start = performance.now();
  if (still) { el.textContent = to; return; }
  const step = now => { const t = Math.min(1, (now - start) / 900); el.textContent = Math.round(to * (1 - (1 - t) ** 3)); if (t < 1) requestAnimationFrame(step); };
  requestAnimationFrame(step);
});

// cards rise into view
const seen = new IntersectionObserver(entries => entries.forEach(e => e.isIntersecting && (e.target.classList.add('in'), seen.unobserve(e.target))));
document.querySelectorAll('.reveal').forEach((el, i) => { el.style.transitionDelay = (i % 6) * 60 + 'ms'; seen.observe(el); });

// search and filter
function filter(target) {
  const box = document.querySelector(target);
  const q = (document.querySelector(`[data-search="${target}"]`)?.value || '').toLowerCase();
  const place = document.querySelector(`[data-place="${target}"]`)?.value || '';
  let visible = 0;
  box.querySelectorAll('[data-text]').forEach(el => {
    el.hidden = !(el.dataset.text.toLowerCase().includes(q) && (!place || el.dataset.where === place));
    if (!el.hidden) { visible++; el.classList.add('in'); }
  });
  const none = box.querySelector('.none');
  if (none) none.hidden = visible > 0;
}
document.querySelectorAll('[data-search]').forEach(i => i.addEventListener('input', () => filter(i.dataset.search)));
document.querySelectorAll('[data-place]').forEach(i => i.addEventListener('change', () => filter(i.dataset.place)));

document.querySelectorAll('[data-reveal]').forEach(button => button.addEventListener('click', () => {
  const input = button.previousElementSibling, hidden = input.type === 'password';
  input.type = hidden ? 'text' : 'password';
  button.textContent = hidden ? 'Hide' : 'Show';
}));
document.querySelectorAll('[data-preview]').forEach(input => input.addEventListener('change', () => {
  const img = input.parentElement.querySelector('img'), file = input.files[0];
  img.hidden = !file;
  if (file) img.src = URL.createObjectURL(file);
}));
document.querySelectorAll('[data-confirm]').forEach(form => form.addEventListener('submit', e => confirm(form.dataset.confirm) || e.preventDefault()));
document.querySelectorAll('.toasts .toast').forEach(t => setTimeout(() => t.classList.add('gone'), 4200));
document.querySelector('.wrong input, .wrong select, .wrong textarea')?.focus();
