// Picture lessons: a painting with numbered places.
// A place is three things: a small ring on the exact spot, a numbered slot beside the painting, and a line
// between the two. Only the ring sits on the paint, so what a number points to is never covered; the word goes
// in the slot. Three exercises: put the word chips on the slots (drag on a desktop; on a phone tap a slot then
// a word; by keyboard focus a slot, press Enter, then choose a word), tap the slot of the place a word names,
// and type the word for a lit place (the ordinary typed exercise, with the picture above it). Grading and
// scheduling happen on the server, pin by pin.
// Every string goes through esc() or textContent; numbers through num(); the image
// path must be one of the server's /art/pic_<id>.webp names.

const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
const num = (v) => { const n = Number(v); return Number.isFinite(n) ? n : 0; };
const pct = (v) => Math.min(100, Math.max(0, num(v)));
const SRC = /^\/art\/pic_[a-z][a-z0-9_]{1,31}\.webp$/;

/**
 * Which side of the painting each place's slot sits on, and how far down (percent of the painting's height).
 * The places are split by where they are across the painting, so a line never has to cross the whole picture:
 * about half go left and half right, cut at the widest gap near the middle of the row (so places stacked on one
 * line, like head, neck and chest, stay on one side). Each side runs top to bottom in the order of its places,
 * kept GAP apart, and then any two lines that cross swap slots, so no line crosses another on its side.
 */
const GAP = 10.5; const SIDE = 8;
function slots(pins) {
  const across = [...pins].sort((p, q) => pct(p.x) - pct(q.x) || pct(p.y) - pct(q.y));
  const n = across.length; const mid = n / 2; const reach = Math.max(1, Math.round(n / 6));
  let half = n === 1 && pct(across[0].x) >= 50 ? 0 : Math.ceil(mid); let best = -1;       // one place: the nearer side
  for (let k = 1; k < n; k++) {
    if (Math.abs(k - mid) > reach || (n <= 2 * SIDE && (k > SIDE || n - k > SIDE))) continue;   // no side over SIDE slots
    const gap = pct(across[k].x) - pct(across[k - 1].x) - Math.abs(k - mid) * 1.5;       // a wide gap, but near the even split
    if (gap > best) { best = gap; half = k; }
  }
  const out = new Map();
  [[across.slice(0, half), 'l'], [across.slice(half), 'r']].forEach(([col, side]) => {
    col.sort((p, q) => pct(p.y) - pct(q.y) || pct(p.x) - pct(q.x));
    const gap = Math.min(GAP, 100 / Math.max(col.length, 1));
    const ys = col.map((p) => pct(p.y));
    for (let i = 0; i < ys.length; i++) ys[i] = Math.max(ys[i], i ? ys[i - 1] + gap : gap / 2);
    for (let i = ys.length - 1; i >= 0; i--) ys[i] = Math.min(ys[i], i < ys.length - 1 ? ys[i + 1] - gap : 100 - gap / 2);
    // Untangle: while two lines on this side cross, their places swap slots. Each swap shortens the lines, so it ends.
    const ax = side === 'l' ? -4 : 104;                 // about where a slot's number sits, in percent of the painting
    for (let again = true, guard = 0; again && guard < 60; guard++) {
      again = false;
      for (let i = 0; i < col.length; i++) for (let j = i + 1; j < col.length; j++) {
        if (crosses([ax, ys[i]], [pct(col[i].x), pct(col[i].y)], [ax, ys[j]], [pct(col[j].x), pct(col[j].y)])) {
          [col[i], col[j]] = [col[j], col[i]]; again = true;
        }
      }
    }
    col.forEach((p, i) => out.set(p.n, { side, y: ys[i] }));
  });
  return out;
}
/** Do the segments a-b and c-d cross? */
function crosses(a, b, c, d) {
  const turn = (p, q, r) => Math.sign((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]));
  return turn(a, b, c) * turn(a, b, d) < 0 && turn(c, d, a) * turn(c, d, b) < 0;
}

/** The painting with its places. pins: [{n, x, y, lit?}]; `buttons` makes the slots buttons (default) or plain marks. */
export function figure(picture, pins, { buttons = true, cls = '' } = {}) {
  const pic = picture || {};
  // "Name the lit place": the one place alone, so nothing else is on the picture.
  const all = !buttons && (pins || []).some((p) => p.lit) ? pins.filter((p) => p.lit) : (pins || []);
  const src = SRC.test(String(pic.src || '')) ? pic.src : '';
  const at = slots(all);
  const slot = (p) => {
    const lit = p.lit ? 'lit' : '';
    const style = `top:${pct(at.get(p.n).y)}%`;
    const inner = `<b>${num(p.n)}</b><span class="lab" data-lab="${num(p.n)}" hidden></span>`;
    return buttons
      ? `<button type="button" class="pin ${lit}" data-pin="${num(p.n)}" style="${style}" aria-label="Place ${num(p.n)}">${inner}</button>`
      : `<span class="pin ${lit}" data-pin="${num(p.n)}" style="${style}">${inner}</span>`;
  };
  const side = (name) => `<div class="pic-side ${name}">${all.filter((p) => at.get(p.n).side === name).sort((p, q) => at.get(p.n).y - at.get(q.n).y).map(slot).join('')}</div>`;
  const dot = (p) => `<i class="dot ${p.lit ? 'lit' : ''}" data-dot="${num(p.n)}" style="left:${pct(p.x)}%;top:${pct(p.y)}%"></i>`;
  const line = (p) => `<g class="${p.lit ? 'lit' : ''}" data-line="${num(p.n)}"><line class="case"/><line class="ink"/></g>`;
  // On a phone the slots hold the number alone, so the words also go in a numbered list under the picture.
  const legend = cls.includes('labelled') ? '' : `<ol class="pic-legend">${all.map((p) => `<li data-leg="${num(p.n)}" hidden><b>${num(p.n)}</b> <span></span></li>`).join('')}</ol>`;
  return `<figure class="pic ${esc(cls)}">${side('l')}
    <div class="pic-art">${src ? `<img src="${esc(src)}" alt="${esc(pic.title || 'Picture')}" draggable="false">` : '<div class="pic-blank"></div>'}${all.map(dot).join('')}</div>
    ${side('r')}<svg class="pic-lines" aria-hidden="true" focusable="false">${all.map(line).join('')}</svg></figure>${legend}`;
}

/** Every part of place n (its slot, its ring, its line): to mark all three alike. */
function parts(root, n) {
  return [...root.querySelectorAll(`.pic [data-pin="${num(n)}"], .pic [data-dot="${num(n)}"], .pic [data-line="${num(n)}"]`)];
}
export function mark(root, n, cls, on) { parts(root, n).forEach((x) => x.classList.toggle(cls, !!on)); }

/** Draw each line from its slot's number to its ring. Measured on the page, so any layout and width works. */
function wire(fig) {
  const svg = fig.querySelector('.pic-lines'); if (!svg) return;
  const box = svg.getBoundingClientRect(); if (!box.width) return;
  svg.querySelectorAll('[data-line]').forEach((g) => {
    const n = num(g.dataset.line);
    const dot = fig.querySelector(`[data-dot="${n}"]`); const b = fig.querySelector(`[data-pin="${n}"] > b`);
    if (!dot || !b) return;
    const d = dot.getBoundingClientRect(); const t = b.getBoundingClientRect();
    const x2 = d.left + d.width / 2 - box.left; const y2 = d.top + d.height / 2 - box.top;
    const fromLeft = t.left + t.width / 2 < d.left;
    const x1 = (fromLeft ? t.right : t.left) - box.left; const y1 = t.top + t.height / 2 - box.top;
    // stop at the ring's edge, so the middle of the ring stays clear
    const len = Math.hypot(x2 - x1, y2 - y1) || 1; const r = Math.min(d.width / 2, len);
    const ex = x2 - (x2 - x1) * r / len; const ey = y2 - (y2 - y1) * r / len;
    g.querySelectorAll('line').forEach((ln) => {
      ln.setAttribute('x1', x1.toFixed(1)); ln.setAttribute('y1', y1.toFixed(1)); ln.setAttribute('x2', ex.toFixed(1)); ln.setAttribute('y2', ey.toFixed(1));
    });
  });
}

/** Write the word in place n's slot (textContent: never markup). state: '', 'ok' or 'no'. */
export function label(root, n, text, state = '') {
  const el = root.querySelector(`.pic [data-pin="${num(n)}"]`);
  const lab = root.querySelector(`.pic [data-lab="${num(n)}"]`);
  if (!el || !lab) return;
  lab.textContent = text || ''; lab.hidden = !text;
  mark(root, n, 'ok', state === 'ok'); mark(root, n, 'no', state === 'no');
  const fig = el.closest('.pic'); if (fig) wire(fig);
  const leg = root.querySelector(`.pic-legend [data-leg="${num(n)}"]`);
  if (leg) { leg.querySelector('span').textContent = text || ''; leg.hidden = !text; leg.classList.toggle('ok', state === 'ok'); leg.classList.toggle('no', state === 'no'); }
}

/** The introduction: the painting with every new word on it, and the list to read aloud. */
export function introHtml(card, lang, sayBtn) {
  const pins = card.pins || [];
  return `<span class="newtag">New picture</span><h2>${esc(card.title || '')}</h2>
    ${figure(card.picture, pins, { buttons: false, cls: 'labelled' })}
    <ol class="piclist">${pins.map((p) => `<li value="${num(p.n)}"><span lang="${esc(lang)}"><b>${esc(p.l2)}</b></span> ${sayBtn(p.l2, lang)}
      ${p.rom ? `<span class="rom">${esc(p.rom)}</span>` : ''} <span class="dim">${esc(p.l1)}</span></li>`).join('')}</ol>`;
}

export function labelAll(root, pins) { (pins || []).forEach((p) => label(root, p.n, p.l2)); }

/**
 * Put the words on the picture. ctx: {view, shell, retry, submit(placements) -> Promise<res>, done(res, placements)}.
 * placements: [{item, answer}] (one per pin of the exercise).
 */
export function dragExercise(ex, ctx) {
  const { view } = ctx;
  const chips = (ex.chips || []).map((c, i) => ({ ...c, i }));
  const targets = ex.pins || [];
  const placed = new Map();           // pin n -> chip index
  let selPin = null; let selChip = null; let locked = false;
  ctx.shell(`<p class="ask">${esc(ex.ask || '')}${ex.retry ? ' <span class="tag">once more</span>' : ''}</p>
    ${figure(ex.picture, targets)}
    <p class="dim small pic-help">Each number's line ends on its place. Drag a word onto its number, or tap a number and then a word. Tap a placed word to take it back.</p>
    <div class="bank chips" id="p-chips" aria-label="Words">${chips.map((c) => `<button type="button" class="tile chip" draggable="true" data-chip="${c.i}" lang="${esc(ex.lang)}">${esc(c.l2)}</button>`).join('')}</div>
    <div class="foot" id="s-foot"><button class="btn primary big" id="s-check" disabled>Check</button></div>`);
  const pinEl = (n) => view.querySelector(`.pic [data-pin="${num(n)}"]`);
  const chipEl = (i) => view.querySelector(`[data-chip="${num(i)}"]`);
  const paint = () => {
    targets.forEach((p) => {
      const c = placed.get(p.n);
      label(view, p.n, c == null ? '' : chips[c].l2);
      const el = pinEl(p.n);
      mark(view, p.n, 'sel', selPin === p.n); el.classList.toggle('full', c != null);
      el.setAttribute('aria-pressed', selPin === p.n ? 'true' : 'false');
      el.setAttribute('aria-label', `Place ${num(p.n)}${c == null ? ', empty' : `: ${chips[c].l2}`}`);
    });
    const used = new Set(placed.values());
    chips.forEach((c) => { const b = chipEl(c.i); b.classList.toggle('used', used.has(c.i)); b.classList.toggle('on', selChip === c.i); b.disabled = locked; });
    $check().disabled = locked || placed.size < targets.length;
  };
  const $check = () => view.querySelector('#s-check');
  const place = (n, i) => {
    for (const [k, v] of placed) if (v === i) placed.delete(k);      // a word sits on one pin only
    placed.set(n, i); selPin = null; selChip = null; paint();
    const nextEmpty = targets.find((p) => !placed.has(p.n));
    if (nextEmpty) pinEl(nextEmpty.n).focus(); else $check().focus();
  };
  targets.forEach((p) => {
    const el = pinEl(p.n);
    el.onclick = () => {
      if (locked) return;
      if (selChip != null) return place(p.n, selChip);
      if (placed.has(p.n)) { placed.delete(p.n); selPin = p.n; paint(); return; }
      selPin = selPin === p.n ? null : p.n; paint();
      if (selPin != null) { const free = chips.find((c) => ![...placed.values()].includes(c.i)); if (free) chipEl(free.i).focus(); }
    };
    el.ondragover = (e) => { if (!locked) { e.preventDefault(); el.classList.add('over'); } };
    el.ondragleave = () => el.classList.remove('over');
    el.ondrop = (e) => {
      e.preventDefault(); el.classList.remove('over');
      const i = Number(e.dataTransfer.getData('text/plain'));
      if (!locked && Number.isInteger(i) && chips[i]) place(p.n, i);
    };
  });
  chips.forEach((c) => {
    const b = chipEl(c.i);
    b.onclick = () => {
      if (locked) return;
      if (selPin != null) return place(selPin, c.i);
      selChip = selChip === c.i ? null : c.i; paint();
    };
    b.ondragstart = (e) => { e.dataTransfer.setData('text/plain', String(c.i)); e.dataTransfer.effectAllowed = 'move'; };
  });
  paint();
  $check().onclick = async () => {
    if (locked || placed.size < targets.length) return;
    locked = true; paint();
    const placements = targets.map((p) => ({ item: p.item, answer: chips[placed.get(p.n)].l2 }));
    const res = await ctx.submit(placements);
    if (!res || res.ok === false) { locked = false; paint(); return; }
    (res.pins || []).forEach((r) => {
      const ex2 = r.explain || {};
      label(view, r.n, r.correct ? (ex2.l2 || r.expected) : `${ex2.l2 || r.expected}`, r.correct ? 'ok' : 'no');
    });
    view.querySelectorAll('.chip').forEach((b) => { b.disabled = true; });
    ctx.done(res, placements);
  };
  const first = targets[0]; if (first) pinEl(first.n).focus();
}

/** Tap the slot of the place a word names. ctx: {view, shell, sayBtn, bindSay, speak, submit(answer, el) -> Promise<res>}. */
export function tapExercise(ex, ctx) {
  const { view } = ctx;
  let locked = false;
  ctx.shell(`<p class="ask">${esc(ex.ask || '')}${ex.retry ? ' <span class="tag">once more</span>' : ''}</p>
    <div class="prompt" lang="${esc(ex.lang)}">${esc(ex.prompt)} ${ex.say ? ctx.sayBtn(ex.say, ex.lang) : ''}</div>${ex.rom ? `<div class="rom">${esc(ex.rom)}</div>` : ''}
    ${figure(ex.picture, ex.pins)}
    <div class="foot" id="s-foot"></div>`);
  ctx.bindSay();
  if (ex.say) ctx.speak(ex.say, ex.lang);
  view.querySelectorAll('.pic .pin').forEach((el) => {
    el.onclick = async () => {
      if (locked) return; locked = true;
      const res = await ctx.submit(String(num(el.dataset.pin)), el);
      if (!res || res.ok === false) { locked = false; return; }
      const right = (res.explain && res.explain.pin && res.explain.pin.n) || null;
      if (!res.correct) mark(view, num(el.dataset.pin), 'no', true);
      if (right != null) label(view, right, (res.explain && res.explain.l2) || ex.prompt, 'ok');
      view.querySelectorAll('.pic .pin').forEach((p) => { p.disabled = true; });
    };
  });
}

// Lines are drawn when a picture reaches the page, when its painting loads and whenever its size changes.
// Pointing at a slot (or focusing it) lights its line and ring, so it is plain what the number points to.
const sizes = typeof ResizeObserver !== 'undefined' ? new ResizeObserver((es) => { for (const e of es) wire(e.target); }) : null;
function setUp(fig) {
  wire(fig);
  if (sizes) sizes.observe(fig);
  const img = fig.querySelector('img'); if (img && !img.complete) img.addEventListener('load', () => wire(fig), { once: true });
  fig.querySelectorAll('.pin').forEach((el) => {
    const n = num(el.dataset.pin);
    const hot = (on) => () => mark(fig.parentNode || fig, n, 'hot', on);
    el.addEventListener('pointerenter', hot(true)); el.addEventListener('pointerleave', hot(false));
    el.addEventListener('focus', hot(true)); el.addEventListener('blur', hot(false));
  });
}
if (typeof MutationObserver !== 'undefined' && typeof document !== 'undefined') {
  new MutationObserver((muts) => {
    for (const m of muts) for (const n of m.addedNodes) {
      if (n.nodeType !== 1) continue;
      if (n.matches && n.matches('figure.pic')) setUp(n);
      if (n.querySelectorAll) n.querySelectorAll('figure.pic').forEach(setUp);
    }
  }).observe(document.documentElement, { childList: true, subtree: true });
}
