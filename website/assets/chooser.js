// Pick a game for me: a random game from the Top 150, without repeats until every match has come up.
const chooser = document.getElementById('chooser');
if (chooser) {
  const $ = id => document.getElementById(id), games = JSON.parse($('chooser-data').textContent);
  const kind = $('chooser-genre'), go = $('chooser-go'), out = $('chooser-out');
  let seen = new Set(), last;
  const el = (tag, text, cls) => { const x = document.createElement(tag); x.textContent = text; if (cls) x.className = cls; return x; };
  go.onclick = () => {
    const match = games.filter(g => !kind.value || g[3] === kind.value);
    let left = match.filter(g => !seen.has(g));
    if (!left.length) { match.forEach(g => seen.delete(g)); left = match.filter(g => g !== last || match.length === 1); }
    const g = last = left[Math.floor(Math.random() * left.length)]; seen.add(g);
    const box = document.createElement('div'); box.className = 'chosen';
    box.append(el('b', g[0]), el('span', [g[1], g[3], `#${g[2]} on my list`].filter(Boolean).join(', ')));
    if (g[4]) box.append(el('p', g[4]));
    out.replaceChildren(box); go.textContent = 'Pick another';
  };
  chooser.hidden = false;
}
