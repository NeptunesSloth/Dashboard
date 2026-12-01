// Search what you study (the Library's box, or "/" anywhere outside a session) and the numbers on Progress.
// Server: search.py (/api/search) and standing.py (/api/standing). The page only shows what the server says:
// nothing here grades, schedules or decides a state. It gets the shell's helpers from main.js (ctx).

// ---------------------------------------------------------------- a count said honestly
// Under 20 answers a share is said as "4 of 5", never as "80%".
export const share = (right, n, num) => {
  const r = num(right), t = num(n);
  if (!t) return '';
  return t < 20 ? `${r} of ${t}` : `${Math.round((100 * r) / t)}% of ${t.toLocaleString('en')}`;
};

// When a card is due, in words
const dueWords = (d, num) => {
  const n = num(d);
  if (n <= 0) return 'due now';
  if (n === 1) return 'due tomorrow';
  if (n < 14) return `due in ${n} days`;
  if (n < 60) return `due in ${Math.round(n / 7)} weeks`;
  if (n < 365) return `due in ${Math.round(n / 30)} months`;
  return 'due in over a year';
};
const STATE = { new: 'Not met', learning: 'Learning', known: 'Known', mastered: 'Mastered', aside: 'Set aside' };
const STATE_NOTE = { known: 'right in three or more sessions', mastered: 'held three weeks or more' };
const QUESTIONS = new Set(['mcq', 'multi', 'order', 'table', 'lines', 'match', 'cli']);

/* ================================ search ================================ */
export const findHtml = (q, esc) => `<form class="panel find" role="search" id="find" aria-label="Search your courses">
    <label for="find-q" class="find-l"><b>Search your courses</b> <span class="dim small">a word or sentence, a meaning, a term, words of a question, an item id. Press / to come here (not while typing, nor on Read, Play or Help).</span></label>
    <input type="text" id="find-q" autocomplete="off" spellcheck="false" enterkeyhint="search" maxlength="80" value="${esc(q || '')}" aria-describedby="find-say">
    <p class="dim small find-say" id="find-say" aria-live="polite"></p></form>
  <div id="find-out"></div>`;

export function bindFind(ctx, q) {
  const { api, esc, num, toast, view } = ctx;
  const box = view.querySelector('#find-q'); const out = view.querySelector('#find-out'); const say = view.querySelector('#find-say');
  if (!box || !out) return;
  let seq = 0; let timer = null;
  const keepUrl = (v) => {           // the query is in the address, so Back from a unit's page comes back to the results
    const url = v ? `/library?q=${encodeURIComponent(v)}` : '/library';
    if (location.pathname + location.search !== url) history.replaceState({}, '', url);
  };
  const course = (r) => { const c = (ctx.ov().courses || []).find((x) => x.id === r.course); return c ? ctx.courseLabel(c) : r.course_title; };
  const main = (r) => {
    const s = r.show || {}; const lang = r.lang ? ` lang="${esc(String(r.lang).split('-')[0])}"` : '';
    if (QUESTIONS.has(r.type)) return { head: esc(s.q), sub: '' };
    if (r.type === 'concept') return { head: esc(s.term), sub: esc(s.def || '') };
    if (r.type === 'dialogue' || r.type === 'listening') return { head: esc(s.title), sub: esc(s.scene || '') };
    if (r.type === 'cloze') return { head: `<span${lang}>${esc(s.full || s.text)}</span>`, sub: esc(s.l1 || '') };
    if (r.type === 'glyph') return { head: `<span class="glyph"${lang}>${esc(s.l2)}</span>`, sub: `${esc(s.rom || '')}${s.l1 ? ` · ${esc(s.l1)}` : ''}` };
    return { head: `<span${lang}>${esc(s.l2_k || s.l2)}</span>${s.l2_k ? ` <span class="yomi inline" lang="ja">${esc(s.l2)}</span>` : ''}${s.rom ? ` <span class="rom">${esc(s.rom)}</span>` : ''}`,
      sub: `${esc(s.l1 || '')}${s.picture_title ? ` <span class="dim">· ${esc(s.picture_title)}</span>` : ''}` };
  };
  const row = (r) => {
    const m = main(r); const key = `find-${r.item}`;
    const opened = QUESTIONS.has(r.type)
      ? (r.met && r.show.correct ? `<p class="small"><span class="dim">Answer:</span> ${esc(r.show.correct)}.</p>${r.show.why ? `<p class="small dim">${esc(r.show.why)}</p>` : ''}`
        : '<p class="small dim">Answer hidden until you have met this question.</p>') : '';
    const unitUrl = `/library?course=${encodeURIComponent(r.course)}&unit=${encodeURIComponent(r.unit_id)}&item=${encodeURIComponent(r.item)}`;
    const act = r.state === 'aside' ? `<button type="button" class="linkish" data-fback="${esc(r.item)}">Bring back</button>`
      : `<button type="button" class="linkish" data-fput="${esc(r.item)}" aria-expanded="false">Set aside</button>`;
    return `<div class="rw" data-hit="${esc(r.item)}"><div class="rw-line">
      <div class="rw-name"><h3 class="${String(r.show.q || '').length > 90 ? 'long' : ''}">${m.head}</h3>${m.sub ? `<p class="small">${m.sub}</p>` : ''}
        <p class="dim small">${esc(course(r))}${r.unit ? ` · ${esc(r.unit)}` : ''} · ${esc(r.kind)}</p></div>
      <div class="rw-stat"><span class="find-state"><span class="dot ${esc(r.state)}" aria-hidden="true"></span>${esc(STATE[r.state] || r.state)}</span>
        <span class="dim small">${STATE_NOTE[r.state] ? esc(STATE_NOTE[r.state]) : r.state === 'new' ? 'not asked yet' : r.state === 'aside' ? 'not asked until brought back' : ''}${r.due_days != null ? `${STATE_NOTE[r.state] ? ', ' : ''}${dueWords(r.due_days, num)}` : ''}</span></div>
      <div class="rw-acts">${act}<a class="btn" href="${esc(unitUrl)}" data-link aria-label="Open its unit: ${esc(r.unit)}">Open in its unit</a>${opened ? ctx.rowToggle(key, 'the answer') : ''}</div></div>
      ${opened ? ctx.rowBody(key, opened) : ''}<div class="find-aside"></div></div>`;
  };
  const run = async (v, focusItem) => {
    const mine = ++seq; keepUrl(v.trim());
    if (!v.trim()) { out.innerHTML = ''; say.textContent = ''; return; }
    const r = await api(`/api/search?q=${encodeURIComponent(v)}`);
    if (mine !== seq || !out.isConnected) return;
    if (!r || r.ok === false) { say.textContent = (r && r.error) || 'The search did not answer.'; out.innerHTML = ''; return; }
    if (r.short) { say.textContent = 'Type at least two letters (one is enough for a Chinese, Japanese or Korean character).'; out.innerHTML = ''; return; }
    const n = num(r.total);
    say.textContent = !n ? `Nothing in your courses matches “${v.trim()}”.`
      : n > r.items.length ? `${n.toLocaleString('en')} cards match; the first ${num(r.items.length)} are shown. More words narrow it.` : `${n} card${n === 1 ? '' : 's'} match.`;
    out.innerHTML = n ? `<div class="panel rows hits">${r.items.map(row).join('')}</div>` : '';
    ctx.bindRows();
    out.querySelectorAll('[data-fback]').forEach((b) => { b.onclick = async () => {
      b.disabled = true; const x = await api('/api/aside/back', { item: b.dataset.fback });
      if (x.ok === false) { b.disabled = false; toast(x.error); return; }
      toast('Brought back. It is in your schedule again, as it was.'); await ctx.refresh(); run(box.value, b.dataset.fback);
    }; });
    out.querySelectorAll('[data-fput]').forEach((b) => { b.onclick = () => {
      if (b.getAttribute('aria-expanded') === 'true') return;
      out.querySelectorAll('.find-aside').forEach((x) => { x.innerHTML = ''; });
      out.querySelectorAll('[data-fput]').forEach((x) => x.setAttribute('aria-expanded', 'false'));
      const host = b.closest('[data-hit]').querySelector('.find-aside'); b.setAttribute('aria-expanded', 'true');
      const form = ctx.asideForm(host, [{ item: b.dataset.fput }], { where: 'here, on its unit’s page or under Progress',
        close: () => { host.innerHTML = ''; b.setAttribute('aria-expanded', 'false'); b.focus(); },
        done: async (card) => { toast('Set aside. It is not asked until you bring it back.'); await ctx.refresh(); run(box.value, card.item); } });
      form.querySelector('#aside-note').focus(); form.scrollIntoView({ block: 'nearest' });
    }; });
    if (focusItem) {
      const hit = [...out.querySelectorAll('[data-hit]')].find((x) => x.dataset.hit === focusItem);
      const ctl = hit && hit.querySelector('[data-fput], [data-fback]'); if (ctl) ctl.focus({ preventScroll: true });
    }
  };
  box.oninput = () => { clearTimeout(timer); timer = setTimeout(() => run(box.value), 160); };
  view.querySelector('#find').onsubmit = (e) => { e.preventDefault(); clearTimeout(timer); run(box.value); };
  box.onkeydown = (e) => { if (e.key === 'Escape' && box.value) { e.stopPropagation(); box.value = ''; run(''); } };
  if (q) run(q);
}

/* ================================ Progress: the numbers ================================ */
const shortDay = (iso) => { const t = new Date(`${String(iso).slice(0, 10)}T12:00:00`); return Number.isNaN(t.getTime()) ? String(iso || '') : t.toLocaleDateString('en-GB', { day: 'numeric', month: 'short' }); };
const longDay = (iso) => { const t = new Date(`${String(iso).slice(0, 10)}T12:00:00`); return Number.isNaN(t.getTime()) ? String(iso || '') : t.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' }); };
const mins = (m, num) => { const n = num(m); return n < 60 ? `${n} min` : `${Math.floor(n / 60)} h ${String(n % 60).padStart(2, '0')} min`; };

export async function drawStanding(el, ctx) {
  const { api, esc, num } = ctx;
  const s = await api('/api/standing');
  if (!el.isConnected) return;
  if (!s || s.ok === false) { el.innerHTML = `<h2>Reviews and time</h2><p class="err">${esc((s && s.error) || 'These numbers could not be read.')}</p>`; return; }
  const target = Math.round(100 * num(s.retention));
  const t = s.time || { days: [], weeks: [] };
  const today = t.days.length ? t.days[t.days.length - 1] : { min: 0 };
  const week = t.weeks.length ? t.weeks[t.weeks.length - 1] : { min: 0 };
  const rate = (p) => (num(p[0]) ? share(p[1], p[0], num) : 'none yet');
  const pct = (right, n) => (num(n) >= 20 ? Math.round((100 * num(right)) / num(n)) : null);
  const vsTarget = (p) => { const v = pct(p[1], p[0]); return v == null ? '' : ` <span class="dim">(target ${target}%)</span>`; };
  // a course: its pass rate, its cards right in three or more sessions; Details: per unit, and a certificate's domains
  const domains = (c) => (c.domains && c.domains.length ? `<h3 class="st-h">Exam domains, weakest first</h3>
      <p class="dim small">Every answer: in study (each card’s first answer of a session, a new card’s first answer too; a placement test’s mark counts as one) and in tests.</p>
      <div class="scroll-x"><table class="items st-dom"><thead><tr><th scope="col">Domain</th><th scope="col">Weight</th><th scope="col">Items learned</th><th scope="col">Answered right</th><th scope="col"><span class="sr">Open</span></th></tr></thead><tbody>
      ${c.domains.map((d) => { const n = num(d.n) + num(d.test_n), r = num(d.right) + num(d.test_right);
        return `<tr><td>${esc(d.title)}</td><td class="num">${num(d.weight)}%</td><td class="num">${num(d.met)} of ${num(d.items)}</td>
          <td class="num">${n ? esc(share(r, n, num)) : '<span class="dim">no answers yet</span>'}${num(d.test_n) ? `<span class="dim small st-split">study ${esc(share(d.right, d.n, num) || 'none')}, tests ${esc(share(d.test_right, d.test_n, num))}</span>` : ''}</td>
          <td>${d.unit ? `<a class="linkish" href="/library?course=${encodeURIComponent(c.packs[0])}&unit=${encodeURIComponent(d.unit.id)}" data-link aria-label="Open ${esc(d.unit.title)}">Open ${esc(d.unit.title)}</a>` : ''}</td></tr>`; }).join('')}
      </tbody></table></div>` : '');
  const units = (c) => `<div class="scroll-x"><table class="items st-units"><thead><tr><th scope="col">Unit</th><th scope="col">Cards</th><th scope="col">Learned</th><th scope="col">Known: right in 3+ sessions</th></tr></thead><tbody>
      ${c.units.map((u) => `<tr><td>${u.level ? `<span class="dim">${esc(u.level)}</span> ` : ''}<a href="/library?course=${encodeURIComponent(u.course)}&unit=${encodeURIComponent(u.id)}" data-link>${esc(u.title)}</a></td>
        <td class="num">${num(u.total)}</td><td class="num">${num(u.met)}</td><td class="num">${num(u.learned)}</td></tr>`).join('')}</tbody></table></div>`;
  const line = (c) => {
    const key = `st-${c.id}`;
    return `<div class="rw st-course"><div class="rw-line">
      <div class="rw-name"><h3>${esc(c.title)}</h3>
        <p class="small">${num(c.learned).toLocaleString('en')} of ${num(c.total).toLocaleString('en')} cards known: right in three or more sessions · ${num(c.met).toLocaleString('en')} learned${num(c.aside) ? ` · ${num(c.aside)} set aside` : ''}</p></div>
      <div class="rw-stat"><span>Reviews right, 30 days: <b class="num">${esc(rate(c.d30))}</b>${vsTarget(c.d30)}</span>
        <span class="dim small">All recorded: ${esc(rate(c.all))}</span></div>
      <div class="rw-acts">${c.practice ? `<a class="btn" href="/study?practice=1&course=${encodeURIComponent(c.id)}" data-link>Practise weak items</a>` : ''}${ctx.rowToggle(key, `${c.title}: by unit`)}</div></div>
      ${c.domains && c.domains.length ? `<div class="st-domains">${domains(c)}</div>` : ''}
      ${ctx.rowBody(key, `<h3 class="st-h">By unit</h3>${units(c)}`)}</div>`;
  };
  el.innerHTML = `<h2 id="st-h">Reviews and time</h2>
    <p class="dim small">A review is a card answered again after it was met; right means right the first time it was asked in that session. A card skipped by a placement test (its unit passed) counts that test as one of its sessions once it has been asked in study. Your recall target is ${target}% (Settings). ${s.since ? `Reviews per course are counted from ${esc(longDay(s.since))}.` : 'Reviews per course are counted from the next one you answer.'} Under 20 answers a share is given as a count.</p>
    <div class="st-time">
      <p><b class="num">${esc(mins(today.min, num))}</b> <span class="dim">today</span> · <b class="num">${esc(mins(week.min, num))}</b> <span class="dim">this week</span></p>
      <div class="scroll-x"><table class="items st-weeks"><caption class="dim small">Minutes in finished sessions, by week (Monday to Sunday)</caption><tbody>
        <tr><th scope="row">Week of</th>${t.weeks.map((w) => `<td>${esc(shortDay(w.start))}</td>`).join('')}</tr>
        <tr><th scope="row">Minutes</th>${t.weeks.map((w) => `<td class="num">${num(w.min)}</td>`).join('')}</tr>
        <tr><th scope="row">Days with study time</th>${t.weeks.map((w) => `<td class="num">${num(w.days)}</td>`).join('')}</tr></tbody></table></div>
      <div class="scroll-x"><table class="items st-days"><caption class="dim small">Minutes, the last 14 days</caption><tbody>
        <tr><th scope="row">Day</th>${t.days.map((d) => `<td>${esc(shortDay(d.day))}</td>`).join('')}</tr>
        <tr><th scope="row">Minutes</th>${t.days.map((d) => `<td class="num">${num(d.min)}</td>`).join('')}</tr></tbody></table></div>
    </div>
    ${s.courses.length ? `<div class="rows st-rows">${s.courses.map(line).join('')}</div>` : ''}
    <p class="small st-aside">${num(s.aside) ? `${num(s.aside)} card${num(s.aside) === 1 ? ' is' : 's are'} set aside: listed below, and in none of these counts.` : 'No cards are set aside.'}</p>`;
  ctx.bindRows();
}
