// The Tests page's additions (server: mock.py, pace.py): a finished test read again question by question, the choice
// of how a full mock runs, time per question and per domain, an exam date with its pace and the final week, and
// the number of new items a day per course (Settings).
// The page decides nothing: the verdicts, the dates and the numbers all come from the server.
// It gets the shell's helpers from main.js (ctx) rather than copies of them.

// Seconds as a short time: "45 s", "3:07".
export const secsText = (s) => { const n = Math.max(0, Math.round(Number(s) || 0)); return n < 60 ? `${n} s` : `${Math.floor(n / 60)}:${String(n % 60).padStart(2, '0')}`; };

// Time on the test: in all, on a question on average, and per domain (a line each). ``rows``: the questions, for the
// slowest ones.
export function timesHtml(t, rows, { esc, num }) {
  if (!t) return '';
  const slow = (rows || []).filter((r) => num(r.secs) > 0).sort((a, b) => num(b.secs) - num(a.secs)).slice(0, 3);
  return `<section class="panel left times"><h2>Time</h2>
    <p class="small">${secsText(t.total)} in all, ${secsText(t.mean)} a question on average.${slow.length ? ` Longest: ${slow.map((r) => `question ${num(r.n) + 1} (${secsText(r.secs)})`).join(', ')}.` : ''}</p>
    ${(t.domains || []).length > 1 ? `<table class="tm-tab"><thead><tr><th scope="col">Domain</th><th scope="col">Questions</th><th scope="col">Right</th><th scope="col">Time</th><th scope="col">A question</th></tr></thead>
      <tbody>${t.domains.map((d) => `<tr><td>${esc(d.title)}</td><td class="num">${num(d.n)}</td><td class="num">${num(d.right)}</td><td class="num">${secsText(d.secs)}</td><td class="num">${secsText(d.mean)}</td></tr>`).join('')}</tbody></table>` : ''}</section>`;
}

/* ---------------- a full mock: how it runs, chosen at the start ---------------- */
export function fullStart(t, ctx) {
  const { esc, num, view, start } = ctx;
  const fwd = /ISC2/.test(String(t.name || ''));   // the way the real exam runs is the one offered first
  view.innerHTML = `<h1>${esc(t.name)}, full length</h1>
    <p class="dim lede">${num(t.full.questions)} questions, ${num(t.full.minutes)} minutes, ${num(t.pass_pct)}% to pass. Choose how it runs.</p>
    <section class="panel"><h2>How the test runs</h2>
      <div class="optset fs-pick" role="radiogroup" aria-label="How the test runs">
        <label><input type="radio" name="fs-how" value="back"${fwd ? '' : ' checked'}><span>Go back and flag</span><span class="dim small">You can return to any question, change an answer and flag questions to look at before you hand the test in, as on CompTIA's exams.</span></label>
        <label><input type="radio" name="fs-how" value="forward"${fwd ? ' checked' : ''}><span>Forward only</span><span class="dim small">Each answer is final when you go on, and there is no going back, as on ISC2's exams.</span></label>
      </div>
      <div class="row acts"><a class="btn" href="/tests" data-link>Back</a><button class="btn primary grow" id="fs-go">Start the test</button></div></section>`;
  window.scrollTo(0, 0);
  view.querySelector('#fs-go').onclick = () => start(view.querySelector('input[name="fs-how"]:checked').value === 'forward');
}

/* ---------------- a finished test, read again ---------------- */
const mark = (ok) => (ok ? '<span class="tag good rv-v"><span class="rv-tick" aria-hidden="true"></span>Right</span>' : '<span class="tag bad rv-v"><span class="rv-cross" aria-hidden="true"></span>Wrong</span>');

function body(r, ctx) {
  const { esc, num, HANDS, markedHtml } = ctx;
  const q = r.q || {}; const why = r.explain || {}; const whys = why.whys || {};
  const reason = (c) => (whys[c] ? `<span class="whyopt">${esc(whys[c])}</span>` : '');
  if (HANDS.has(q.mode)) return `<div class="hx-review">${markedHtml(q, { parts: r.parts || [], typed: r.typed || [] })}</div>`;
  if (q.mode === 'order') {
    const right = r.expected_list || []; const mine = r.picked || [];
    return `<div class="rv-order"><div><b class="small">Your order</b><ol>${mine.length ? mine.map((s, i) => `<li class="${s === right[i] ? 'ok' : 'no'}">${esc(s)}<span class="sr">${s === right[i] ? ' (in its place)' : ' (out of place)'}</span></li>`).join('') : '<li class="dim">No answer</li>'}</ol></div>
      <div><b class="small">The right order</b><ol>${right.map((s) => `<li>${esc(s)}</li>`).join('')}</ol></div></div>`;
  }
  if (q.choices && !isTypedMode(q.mode)) {
    const want = q.mode === 'multi' ? new Set(r.expected_list || []) : new Set([r.expected]);
    const mine = q.mode === 'multi' ? new Set(r.picked || []) : new Set([r.given]);
    return `<div class="opts rv-opts">${q.choices.map((c) => {
      const ok = want.has(c); const picked = mine.has(c);
      const cls = ok ? 'right' : picked ? 'wrong' : '';
      const word = ok && picked ? 'Your answer, right' : ok ? 'Right answer' : picked ? 'Your answer' : '';
      return `<div class="opt ${cls}"><span>${esc(c)}${reason(c)}</span>${word ? `<em class="mk">${word}</em>` : ''}</div>`;
    }).join('')}</div>`;
  }
  return `<div class="small rv-typed"><span class="${r.correct ? 'is' : 'was'}">${r.given ? esc(r.given) : 'No answer'}</span>${r.correct ? '' : ` <span class="dim">should be</span> <span class="is">${esc(r.expected_k || r.expected)}</span>`}${r.expected_k ? ` <span class="yomi inline" lang="ja">${esc(r.expected)}</span>` : ''}</div>`;
  function isTypedMode(m) { return ['type_l2', 'listen', 'cloze_type', 'build_l2', 'glyph_type'].includes(m) || /^line:\d+$/.test(String(m)); }
}

export async function renderReview(id, ctx) {
  const { api, esc, num, view } = ctx;
  view.innerHTML = '<p class="loading">Loading…</p>';
  const d = await api(`/api/test/review?id=${encodeURIComponent(id)}`);
  if (d.ok === false) { view.innerHTML = `<div class="panel"><h2>Review</h2><p>${esc(d.error)}</p><a class="btn" href="/tests" data-link>Back to tests</a></div>`; return; }
  const when = new Date(`${String(d.day)}T12:00:00`);
  const day = Number.isNaN(when.getTime()) ? '' : when.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
  const head = `<h1>Review of a test</h1>
    <p class="dim lede">${esc(d.name)}${d.full ? ', full length' : ''}${d.forward ? ', forward only' : ''}${day ? `, ${esc(day)}` : ''}: ${num(d.pct)}% (${num(d.right)} of ${num(d.total)}), ${d.passed ? 'passed' : 'not passed'}${d.overtime ? ', out of time' : ''}. Reading it changes nothing: not the score and not your reviews.</p>`;
  if (!d.detail) {
    const missed = d.missed || [];
    view.innerHTML = `${head}<section class="panel"><h2>What was kept</h2>
      <p>${d.older ? 'Only the last 20 tests keep every question. This one keeps its score, its domains' : 'This test was taken before every question was kept. It keeps its score, its domains'} and the questions it missed that you have not yet put right.</p>
      ${(d.domains || []).length ? `<ul class="list small">${d.domains.map((x) => `<li>${esc(x.title)}: <b class="num">${num(x.right)}</b> of ${num(x.total)}</li>`).join('')}</ul>` : ''}</section>
      ${missed.length ? `<section class="panel"><h2>Missed, still to put right</h2><ul class="list">${missed.map((m) => `<li><b>${esc(m.prompt)}</b>
        <div class="small"><span class="was">${m.given ? esc(m.given) : 'No answer'}</span> <span class="dim">should be</span> <span class="is">${esc(m.expected_k || m.expected)}</span></div></li>`).join('')}</ul></section>` : ''}
      <div class="row center"><a class="btn" href="/tests" data-link>Back to tests</a></div>`;
    return;
  }
  const qs = d.questions || [];
  const doms = [...new Map(qs.filter((r) => r.domain).map((r) => [r.domain, r.domain_title])).entries()];
  const n = { all: qs.length, wrong: qs.filter((r) => !r.correct).length, right: qs.filter((r) => r.correct).length, flag: qs.filter((r) => r.flag).length };
  let show = n.wrong ? 'wrong' : 'all'; let dom = '';
  // time per domain, from the questions as kept
  const by = new Map();
  qs.forEach((r) => { const k = r.domain || ''; const a = by.get(k) || { id: k, title: r.domain_title || 'Other', secs: 0, n: 0, right: 0 }; a.secs += num(r.secs); a.n += 1; a.right += r.correct ? 1 : 0; by.set(k, a); });
  const total = qs.reduce((s, r) => s + num(r.secs), 0);
  const times = { total, mean: qs.length ? Math.round(total / qs.length) : 0, domains: [...by.values()].map((a) => ({ ...a, mean: a.n ? Math.round(a.secs / a.n) : 0 })) };
  const card = (r) => `<section class="panel rv-q" data-ok="${r.correct ? 1 : 0}" data-dom="${esc(r.domain || '')}" data-flag="${r.flag ? 1 : 0}" aria-labelledby="rv-h-${num(r.n)}">
    <div class="rv-head"><h2 id="rv-h-${num(r.n)}" class="rv-n">Question ${num(r.n) + 1}</h2>${mark(r.correct)}${r.flag ? '<span class="tag">⚑ flagged</span>' : ''}
      <span class="dim small grow rv-meta">${esc(r.domain_title || '')}${r.domain_title ? ' · ' : ''}${secsText(r.secs)}</span></div>
    ${r.gone ? `<p class="dim">This question is no longer in the course. Your answer was: ${r.given ? esc(r.given) : 'none'}.</p>` : `
    ${r.q && r.q.ask ? `<p class="ask">${esc(r.q.ask)}</p>` : ''}
    <div class="prompt ${String((r.q && r.q.prompt) || r.prompt || '').length > 90 ? 'long' : ''}" ${r.q && r.q.lang ? `lang="${esc(r.q.lang)}"` : ''}>${esc((r.q && r.q.prompt) || r.prompt || '')}</div>
    ${body(r, ctx)}
    ${r.explain && r.explain.why ? `<p class="small rv-why"><b>Why:</b> ${esc(r.explain.why)}</p>` : ''}`}</section>`;
  view.innerHTML = `${head}
    <div class="rv-bar"><div class="tabs seg" role="group" aria-label="Show">${[['all', 'All'], ['wrong', 'Wrong'], ['right', 'Right'], ...(n.flag ? [['flag', 'Flagged']] : [])].map(([k, v]) => `<button type="button" data-show="${k}" aria-pressed="${show === k}">${v} <span class="num">${num(n[k])}</span></button>`).join('')}</div>
      ${doms.length > 1 ? `<label class="rv-dom"><span class="small dim">Domain</span> <select class="in" id="rv-dom"><option value="">All domains</option>${doms.map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join('')}</select></label>` : ''}</div>
    ${n.flag || d.forward ? '' : '<p class="dim small rv-hint">To find your guesses here, flag them as you take a test: a flag is how a guess is marked, and the flagged ones get a filter of their own.</p>'}
    <p class="dim small rv-count" role="status" id="rv-count"></p>
    <div class="rv-list">${qs.map(card).join('')}</div>
    ${timesHtml(times, qs, ctx)}
    <div class="row center"><a class="btn" href="/tests" data-link>Back to tests</a></div>`;
  const apply = () => {
    let shown = 0;
    view.querySelectorAll('.rv-q').forEach((el) => {
      const ok = el.dataset.ok === '1';
      const on = (show === 'all' || (show === 'wrong' && !ok) || (show === 'right' && ok) || (show === 'flag' && el.dataset.flag === '1')) && (!dom || el.dataset.dom === dom);
      el.hidden = !on; shown += on ? 1 : 0;
    });
    view.querySelector('#rv-count').textContent = shown ? `${shown} question${shown === 1 ? '' : 's'} shown.` : 'No question here matches.';
    view.querySelectorAll('[data-show]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.show === show)));
  };
  view.querySelectorAll('[data-show]').forEach((b) => { b.onclick = () => { show = b.dataset.show; apply(); }; });
  const sel = view.querySelector('#rv-dom'); if (sel) sel.onchange = () => { dom = sel.value; apply(); };
  apply();
}

/* ---------------- an exam date, its pace and the final week (a certificate's line on the Tests page) ---------------- */
// The one line, under the course's name (none without a date).
export const paceLine = (row, { esc }) => (row && row.line ? `<p class="small pace-line">${esc(row.line)}</p>` : '');

// In the line's details: the date, and in the last days the final week.
export function examHtml(row, ctx, today, light) {
  const { esc, num } = ctx;
  if (!row || !row.exam_ok) return '';
  const p = row.plan;
  return `<div class="exam-set" data-key="${esc(row.key)}">
    <div class="exam-date"><label for="exd-${esc(row.key)}"><b>Your exam date</b></label>
      <input type="date" id="exd-${esc(row.key)}" min="${esc(today)}" value="${esc(p ? p.exam : '')}">
      <button type="button" class="btn" data-exsave>${p ? 'Change' : 'Set the date'}</button>${p ? '<button type="button" class="btn quiet" data-exclear>Clear it</button>' : ''}</div>
    <p class="dim small">Optional. With a date, this course says how many new items a day meet everything two weeks before it, and whether your present pace does.</p>
    ${p && p.final_offer ? `<div class="final-week"><p class="small"><b>The final week.</b> ${p.final ? 'On for this course: no new items, only your reviews and practice of your weakest domains.' : 'If you want it: no new items for this course, only your reviews and practice of your weakest domains.'} On the day before the exam and on the day itself, at most ${num(light)} of this course's reviews are asked in the whole day; the others keep their dates and come back after the exam. Stop whenever you like.</p>
      <div class="row">${p.final ? `<a class="btn primary" href="/study?kind=weak&course=${encodeURIComponent(row.key)}" data-link>Practise your weakest domains</a><button type="button" class="btn" data-final="0">End the final week</button>`
        : '<button type="button" class="btn" data-final="1">Start the final week</button>'}</div></div>` : ''}
  </div>`;
}

export function bindExam(root, ctx, redraw) {
  const { api, toast } = ctx;
  root.querySelectorAll('.exam-set').forEach((box) => {
    const key = box.dataset.key;
    const send = async (patch) => { const r = await api('/api/pace', { course: key, patch }); if (r.ok === false) { toast(r.error); return; } redraw(r); };
    const save = box.querySelector('[data-exsave]'); const input = box.querySelector('input[type=date]');
    if (save) save.onclick = () => { if (!input.value) { toast('Choose the day of your exam first.'); return; } send({ exam: input.value }); };
    const clear = box.querySelector('[data-exclear]'); if (clear) clear.onclick = () => send({ exam: '' });
    box.querySelectorAll('[data-final]').forEach((b) => { b.onclick = () => send({ final: b.dataset.final === '1' }); });
  });
}

/* ---------------- new items a day, per course (Settings) ---------------- */
export async function drawPace(el, ctx) {
  const { api, esc, num, toast } = ctx;
  if (!el) return;
  const v = await api('/api/pace');
  if (!el.isConnected) return;
  if (v.ok === false) { el.innerHTML = `<p class="err">${esc(v.error)}</p>`; return; }
  const rows = v.courses || [];
  if (rows.length < 2 && !rows.some((r) => r.plan)) { el.innerHTML = ''; el.hidden = true; return; }
  el.hidden = false;
  const need = (r) => { const p = r.plan; if (!p || p.past || p.held) return ''; if (!num(p.unmet)) return 'every item met'; return p.need == null ? 'too close to the exam to meet every item two weeks before' : num(p.need) > 40 ? `meeting every item two weeks before your exam would take ${num(p.need)} a day, more than can be set` : `${num(p.need)} a day meets every item two weeks before your exam`; };
  el.innerHTML = `<p class="small dim">Each course can have its own number. A course you have not set follows the number above (${num(v.global)}).</p>
    <ul class="list pace-list">${rows.map((r) => `<li class="pace-row"><span class="grow"><label for="pd-${esc(r.key)}"><b>${esc(r.title)}</b></label>
      <span class="dim small">${r.own ? 'its own number' : 'follows the number above'}${r.final ? ' · the final week: no new items until the exam' : ''}${need(r) ? ` · ${esc(need(r))}` : ''}</span></span>
      ${r.own ? `<button type="button" class="btn quiet" data-pdreset="${esc(r.key)}">Follow the number above</button>` : ''}
      <input type="number" id="pd-${esc(r.key)}" data-pd="${esc(r.key)}" min="0" max="40" value="${num(r.per_day)}"></li>`).join('')}</ul>`;
  const send = async (key, n) => { const r = await api('/api/pace', { course: key, patch: { per_day: n } }); if (r.ok === false) toast(r.error); else toast('Saved.'); drawPace(el, ctx); };
  el.querySelectorAll('[data-pd]').forEach((i) => { i.onchange = () => { const n = Math.round(Number(i.value)); if (!Number.isFinite(n) || n < 0 || n > 40) { toast('A whole number from 0 to 40.'); drawPace(el, ctx); return; } send(i.dataset.pd, n); }; });
  el.querySelectorAll('[data-pdreset]').forEach((b) => { b.onclick = () => send(b.dataset.pdreset, null); });
}
