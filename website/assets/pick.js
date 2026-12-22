// This or that: pick between two games, then compare the result with the current Top 150.
// Every game starts at its current rank. Picks pull it up or down from there (Bradley-Terry with a prior).
const STEP = 0.04, HOLD = 2;            // rating gap between neighbors; how firmly a game holds its current spot
const seedOf = i => -i * STEP;

function rate(n, duels) {               // duels: [winner, loser] indexes
  const r = Array.from({ length: n }, (_, i) => seedOf(i)), met = Array.from({ length: n }, () => []);
  for (const [w, l] of duels) { met[w].push([l, 1]); met[l].push([w, 0]); }
  for (let sweep = 0, moved = 1; sweep < 60 && moved > 1e-4; sweep++) {
    moved = 0;
    for (let i = 0; i < n; i++) if (met[i].length) {
      let g = -(r[i] - seedOf(i)) * HOLD, h = HOLD;
      for (const [j, won] of met[i]) { const p = 1 / (1 + Math.exp(r[j] - r[i])); g += won - p; h += p * (1 - p); }
      r[i] += g / h; moved = Math.max(moved, Math.abs(g / h));
    }
  }
  return { r, met: met.map(m => m.length) };
}
const orderOf = r => r.map((_, i) => i).sort((a, b) => r[b] - r[a] || a - b);

const draw = (weights, rnd) => {
  let t = rnd() * weights.reduce((a, b) => a + b, 0);
  for (let i = 0; i < weights.length; i++) if (weights[i] > 0 && (t -= weights[i]) <= 0) return i;
  return weights.findLastIndex(w => w > 0);
};
const pairKey = (a, b) => a < b ? `${a}-${b}` : `${b}-${a}`;
// Prefer games with few picks or that are on the move, against a game rated close by.
function nextPair({ r, met }, seen, last = [], rnd = Math.random) {
  const skip = i => last.includes(i);
  const a = draw(r.map((x, i) => skip(i) ? 0 : (1 + Math.abs(x - seedOf(i))) / (1 + met[i]) ** 2), rnd);
  const b = draw(r.map((x, j) => j === a || skip(j) || seen.has(pairKey(a, j)) ? 0 : Math.exp(-(((x - r[a]) / 0.6) ** 2)) / (1 + met[j])), rnd);
  return b < 0 ? null : rnd() < 0.5 ? [a, b] : [b, a];
}

const app = document.getElementById('pick');
if (app) {
  const $ = id => document.getElementById(id), KEY = 'this-or-that-v2', ENOUGH = 20; // raise the version whenever picks are applied to the Top 150, so they don't count twice
  const games = JSON.parse($('pick-data').textContent), index = new Map(games.map((g, i) => [g[0], i]));
  const cards = [...app.querySelectorAll('.card')], arena = app.querySelector('.arena');
  let picks = [], pair, state, busy = false;       // a pick is [first game, second game, 1], or 0 for a skip; first game won
  try { picks = JSON.parse(localStorage.getItem(KEY)) || []; } catch { }
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(picks)); $('pick-warn').hidden = true; } catch { $('pick-warn').hidden = false; } };
  const known = () => picks.map(p => [index.get(p[0]), index.get(p[1]), p[2]]).filter(p => p[0] != null && p[1] != null);

  const el = (tag, text, cls) => { const x = document.createElement(tag); x.textContent = text; if (cls) x.className = cls; return x; };
  const change = d => d ? `${d > 0 ? '▲' : '▼'} ${Math.abs(d)}` : '–';

  function results() {
    const order = orderOf(state.r), n = picks.filter(p => p[2]).length;
    $('pick-count').textContent = `${n} pick${n === 1 ? '' : 's'}`;
    $('pick-undo').disabled = !picks.length;
    $('pick-wait').hidden = n >= ENOUGH; $('pick-out').hidden = n < ENOUGH; $('pick-reset').hidden = !picks.length; $('pick-early').hidden = n >= 200;
    $('pick-wait').textContent = `Make ${ENOUGH - n} more pick${ENOUGH - n === 1 ? '' : 's'} to see the first results.`;
    const rows = order.map((g, k) => ({ g, now: g + 1, mine: k + 1, d: g - k, met: state.met[g] }));
    const movers = dir => rows.filter(x => x.met && x.d * dir > 0).sort((a, b) => dir * (b.d - a.d)).slice(0, 5);
    for (const [id, dir] of [['pick-up', 1], ['pick-down', -1]]) {
      const list = movers(dir).map(x => { const li = document.createElement('li'); li.append(el('b', games[x.g][0]), el('span', `#${x.now} now, #${x.mine} by your picks`)); return li; });
      $(id).replaceChildren(...(list.length ? list : [el('li', 'Nothing yet')]));
    }
    $('pick-rows').replaceChildren(...rows.map(x => {
      const tr = document.createElement('tr');
      tr.append(el('td', x.mine, 'c0 n'), el('td', games[x.g][0], 'c1'), el('td', x.now, 'n'), el('td', change(x.d), 'n'), el('td', x.met, 'n'));
      return tr;
    }));
    return rows;
  }
  function deal() {
    const all = known();
    state = rate(games.length, all.filter(p => p[2]));
    for (const p of all) if (!p[2]) { state.met[p[0]]++; state.met[p[1]]++; }   // skipped pairs were asked too
    pair = nextPair(state, new Set(all.map(p => pairKey(p[0], p[1]))), all.length ? all[all.length - 1].slice(0, 2) : []);
    show(); results();
  }
  function show() {
    arena.hidden = $('pick-skip').hidden = !pair; $('pick-done').hidden = !!pair;
    if (pair) cards.forEach((c, i) => {
      const [name, year] = games[pair[i]];
      c.querySelector('b').textContent = name; c.querySelector('span').textContent = year;
      c.classList.remove('won', 'lost'); c.style.transform = '';
    });
  }
  function choose(side) {                 // 0 left, 1 right, -1 skip
    if (busy || !pair) return;
    const [a, b] = side === 1 ? [pair[1], pair[0]] : pair;
    picks.push([games[a][0], games[b][0], side < 0 ? 0 : 1]); save();
    $('pick-say').textContent = side < 0 ? 'Skipped' : `Picked ${games[a][0]}`;
    if (side < 0) return deal();
    busy = true; cards[side].classList.add('won'); cards[1 - side].classList.add('lost');
    setTimeout(() => { busy = false; deal(); }, 260);
  }
  $('pick-skip').onclick = () => choose(-1);
  $('pick-undo').onclick = () => {
    if (busy || !picks.length) return;
    const p = picks.pop(); save(); deal();
    const a = index.get(p[0]), b = index.get(p[1]);
    if (a != null && b != null) { pair = [a, b]; show(); }     // ask the same one again
    $('pick-say').textContent = 'Undone';
  };
  addEventListener('keydown', ev => {
    if (ev.repeat || ev.metaKey || ev.ctrlKey || ev.altKey || ev.shiftKey) return;
    const side = { ArrowLeft: 0, ArrowRight: 1 }[ev.key];
    if (side != null) { ev.preventDefault(); choose(side); }
  });
  // Swipe toward the game you want. Taps are ordinary clicks.
  let from = null, swiped = false;
  arena.addEventListener('pointerdown', ev => { swiped = false; if (ev.pointerType !== 'mouse' && ev.isPrimary) from = ev.clientX; });
  addEventListener('pointermove', ev => {
    if (from == null || busy) return;
    const dx = ev.clientX - from;
    cards.forEach((c, i) => c.style.transform = Math.abs(dx) > 10 && (dx > 0) === (i === 1) ? `translateX(${Math.max(-24, Math.min(24, dx / 4))}px)` : '');
  });
  const end = ev => {
    if (from == null) return;
    const dx = ev.clientX - from; from = null; cards.forEach(c => c.style.transform = '');
    if (ev.type === 'pointerup' && Math.abs(dx) > 50) { swiped = true; choose(dx > 0 ? 1 : 0); }
  };
  addEventListener('pointerup', end); addEventListener('pointercancel', end);
  cards.forEach((c, i) => c.onclick = () => { if (swiped) swiped = false; else choose(i); });

  $('pick-copy').onclick = async () => {
    const n = picks.filter(p => p[2]).length;
    const text = `My this-or-that results after ${n} picks\n` + results().map(x => `${x.mine}. ${games[x.g][0]} (now #${x.now}, ${x.met} picks)`).join('\n');
    try { await navigator.clipboard.writeText(text); $('pick-copied').textContent = 'Copied'; }
    catch { $('pick-copied').textContent = "Couldn't copy. Select the table below instead."; }
    setTimeout(() => $('pick-copied').textContent = '', 4000);
  };
  let sure = 0;
  $('pick-reset').onclick = ev => {
    const b = ev.currentTarget, back = () => { sure = 0; b.textContent = 'Start over'; };
    if (sure) { clearTimeout(sure); back(); picks = []; save(); return deal(); }
    b.textContent = `Erase all ${picks.length}?`; sure = setTimeout(back, 4000);
  };
  deal();
}
