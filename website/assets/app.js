// Filters for lists already on the page
for (const box of document.querySelectorAll('[data-filter]')) {
  const inputs = [...box.querySelectorAll('[data-key]')], rows = [...box.querySelectorAll('tr[data-text]')];
  const out = box.querySelector('output'), none = box.querySelector('.none');
  const run = () => {
    let n = 0;
    for (const r of rows) {
      const ok = inputs.every(i => {
        const v = i.value.trim(); if (!v) return true;
        const d = r.dataset[i.dataset.key];
        return i.type === 'search' ? d.includes(v.toLowerCase()) : 'part' in i.dataset ? d.includes(v) : d === v;
      });
      r.hidden = !ok; n += ok;
    }
    for (const g of box.querySelectorAll('[data-group]')) g.hidden = !g.querySelector('tr[data-text]:not([hidden])');
    for (const h of box.querySelectorAll(':scope > h2')) {
      let s = h.nextElementSibling, any = false;
      while (s && s.matches('[data-group]')) { any ||= !s.hidden; s = s.nextElementSibling; }
      h.hidden = !any;
    }
    out.textContent = `${n} ${n === 1 ? out.dataset.noun.replace(/s$/, '') : out.dataset.noun}`; none.hidden = n > 0;
  };
  inputs.forEach(i => i.addEventListener('input', run)); run();
}
// Game of the Year
const all = document.querySelector('[data-toggle-all]'), years = [...document.querySelectorAll('.year')];
if (all) {
  const label = () => all.textContent = years.every(y => y.open) ? 'Close all years' : 'Open all years';
  all.onclick = () => { const o = !years.every(y => y.open); years.forEach(y => y.open = o); label(); };
  years.forEach(y => y.addEventListener('toggle', label));
  const go = () => { const y = document.getElementById(location.hash.slice(1)); if (y?.matches('.year')) { y.open = true; y.scrollIntoView(); } };
  addEventListener('hashchange', go); go();
}
// Collapse the contents list on small screens
if (matchMedia('(max-width:52rem)').matches) document.querySelector('.toc')?.removeAttribute('open');
// Every tracked game
const rec = document.getElementById('rec');
if (rec) (async () => {
  const $ = id => document.getElementById(id), q = $('rec-q'), p = $('rec-p'), s = $('rec-s'), more = $('rec-more');
  let data, limit = 100;
  try { const r = await fetch('records.json'); if (!r.ok) throw 0; data = await r.json(); }
  catch { rec.textContent = "The game list didn't load. Refresh the page to try again."; return; }
  const main = ['PlayStation', 'Xbox', 'Steam'], time = m => m == null ? '–' : `${Math.floor(m / 60)}h ${m % 60}m`;
  const draw = () => {
    const t = q.value.trim().toLowerCase();
    const hit = data.filter(r => r[0].toLowerCase().includes(t) && (!p.value || (p.value === 'Other' ? !main.includes(r[1]) : r[1] === p.value)));
    if (s.value === 'd') hit.sort((a, b) => b[4].localeCompare(a[4])); if (s.value === 'n') hit.sort((a, b) => a[0].localeCompare(b[0]));
    $('rec-n').textContent = `${hit.length.toLocaleString()} record${hit.length === 1 ? '' : 's'}`; more.hidden = hit.length <= limit;
    if (!hit.length) { rec.textContent = 'No games match. Try a shorter name or set the platform back to All.'; return; }
    const tb = document.createElement('table'); tb.className = 'recs';
    tb.innerHTML = '<thead><tr><th scope="col">Game</th><th scope="col">Platform</th><th scope="col" class="n">Playtime</th><th scope="col" class="n">Completion</th><th scope="col" class="n">Last played</th></tr></thead>';
    const b = tb.createTBody();
    for (const r of hit.slice(0, limit)) {
      const tr = b.insertRow();
      [r[0], r[1], time(r[2]), r[3] === '' ? '–' : r[3] + '%', r[4] || '–'].forEach((v, i) => { const c = tr.insertCell(); c.textContent = v; c.className = `c${i}${i > 1 ? ' n' : ''}`; });
    }
    rec.replaceChildren(tb);
  };
  [q, p, s].forEach(x => x.addEventListener('input', () => { limit = 100; draw(); })); more.onclick = () => { limit += 100; draw(); }; draw();
})();
