// Three optional prompts in a study session of a certificate course (the server side, and the evidence: prompts.py).
// - Sure / not sure: a quiet pair of toggles beside a choice question, tapped (or S / N) before the answer is sent;
//   the server decides what it does to the grade, and the verdict says it in a line (res.sure_said).
// - "Why?" before the reason: when the server says so (res.fold), the reasons wait behind one line and
//   "Show the reason" (focused: Enter shows them). Nothing typed, stored or graded.
// - Pre-questions before a new unit: offered once per unit on its note (note.pre); answered with no teaching
//   first, each followed by its answer and reason; then the unit's notes. Nothing is scheduled.
// Settings (three rows) and the "Sure, but wrong" list on Progress are drawn here too.

const ESC = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
const NUM = (v) => { const n = Number(v); return Number.isFinite(n) ? n : 0; };
const TYPES = new Set(['mcq', 'multi', 'order']);

/* ---------- sure / not sure ---------- */
// Offered for a first answer to a choice question of a certificate course, in a scheduled session.
export const offersSure = (s, ex, kind) => !!(s && s.prompts && s.prompts.sure && !s.practice && !ex.retry && TYPES.has(ex.mode) && kind === 'cert');
// Asked before the answer is sent (a single choice answers at once, so the tap comes before the click): the learner
// has read the options and judges the answer they are about to give. The wording says so.
export const sureHtml = (mode) => `<div class="sure" role="group" aria-label="Optional: sure of your answer?">
  <span class="dim small" id="sure-l">Optional, ${mode === 'mcq' ? 'before you choose' : 'before Check'}: sure of your answer? <span class="kbd">S</span> <span class="kbd">N</span></span>
  <div class="tabs seg" aria-labelledby="sure-l"><button type="button" data-sure="1" aria-pressed="false">Sure</button><button type="button" data-sure="0" aria-pressed="false">Not sure</button></div></div>`;
// Wire the pair in ``root``; returns { get: () => true | false | null, key: (e) => bool (handled) }.
export function bindSure(root) {
  let v = null;
  const paint = () => root.querySelectorAll('[data-sure]').forEach((b) => b.setAttribute('aria-pressed', String(v !== null && (b.dataset.sure === '1') === v)));
  const pick = (want) => { v = v === want ? null : want; paint(); };      // a second tap takes it back
  root.querySelectorAll('[data-sure]').forEach((b) => { b.onclick = () => pick(b.dataset.sure === '1'); });
  const lock = () => root.querySelectorAll('[data-sure]').forEach((b) => { b.disabled = true; });
  return {
    get: () => v,
    lock,
    key: (e) => {
      const k = String(e.key || '').toLowerCase();
      if (k !== 's' && k !== 'n') return false;
      if (e.target && e.target.closest && e.target.closest('input, textarea, select, [contenteditable]')) return false;     // typing is typing
      if (!root.querySelector('[data-sure]:not(:disabled)')) return false;
      pick(k === 's'); return true;
    },
  };
}
export const saidHtml = (res) => (res && res.sure_said ? `<p class="dim small sure-said">${ESC(res.sure_said)}</p>` : '');

/* ---------- "Why?" before the reason ---------- */
export const FOLD_LINE = 'Before you read why: say to yourself why this answer is right and the tempting one is wrong.';
// ``first``: "Show the reason" takes the focus (Enter shows it) after a wrong answer or a guess; after a plain right
// answer (a best-answer question) Continue keeps the focus and its Enter, so a learner who reads on costs no press.
export const foldHtml = (first) => `<div class="why-fold"${first ? ' data-enter' : ''}><p class="dim small" id="s-why-l">${ESC(FOLD_LINE)}</p><button type="button" class="btn" id="s-why" aria-describedby="s-why-l">Show the reason</button></div>`;
// ``reasons``: the html the fold stands for; ``more()``: draws what else waits (the reason under each option).
export function bindFold(foot, reasons, more, after) {
  const b = foot.querySelector('#s-why'); if (!b) return;
  if (foot.querySelector('.why-fold[data-enter]')) b.focus();
  b.onclick = () => {
    const box = foot.querySelector('.why-fold'); if (box) box.outerHTML = `<div class="why-shown">${reasons}</div>`;
    if (more) more();
    if (after) after();
  };
}

/* ---------- pre-questions before a new unit ---------- */
const WORDS = ['', 'One', 'Two', 'Three', 'Four', 'Five'];
// ``n``: the unit's note; ``pre``: its questions; ``ctx``: { shell, view, api, toast, questionHtml, bindQuestion, setKeys };
// ``done()``: on to the unit's notes.
export function runPre(n, pre, ctx, done) {
  const { shell, view, api, toast } = ctx;
  const $ = (sel) => view.querySelector(sel);
  const many = `${WORDS[pre.length] || NUM(pre.length)} question${pre.length === 1 ? '' : 's'} first`;
  shell(`<p class="ask">A new unit: ${ESC(n.title)}</p>
    <div class="introcard pre-offer"><span class="newtag">New unit</span><h2>${ESC(many)}</h2>
      <p>Before the notes, ${NUM(pre.length)} of this unit's own questions, with no teaching first. Each answer and its reason follow at once.</p>
      <p class="dim">Trying first, even wrongly, helps these stick. Nothing here is marked.</p></div>
    <div class="foot"><div class="row"><button type="button" class="btn quiet" id="pre-skip">Skip</button><button class="btn primary big grow" id="pre-go">Start</button></div></div>`);
  ctx.setKeys(null);
  $('#pre-skip').onclick = async () => {
    const r = await api('/api/prompts/pre/skip', { course: n.course, unit: n.unit });
    if (r.ok === false) toast(r.error);
    done();
  };
  $('#pre-go').onclick = () => ask(0);
  $('#pre-go').focus();

  function ask(i) {
    const q = pre[i]; let locked = false;
    shell(`<p class="ask"><span class="tag">Before the unit · ${NUM(i + 1)} of ${NUM(pre.length)}</span> ${ESC(q.ask || '')}</p>
      ${ctx.questionHtml(q, null, 'pre')}<div class="foot" id="s-foot"><button class="btn primary big" id="pre-check">Check</button></div>`);
    let given = null;
    const read = ctx.bindQuestion(q, null, (v) => { given = v; if (q.mode === 'mcq' && v) $('#pre-check').focus(); });
    ctx.setKeys((e) => {
      if (!locked && q.mode === 'mcq' && /^[1-9]$/.test(e.key)) { const o = view.querySelector(`.opt[data-i="${+e.key - 1}"]`); if (o) o.click(); }
    });
    $('#pre-check').onclick = async () => {
      given = read();
      const need = q.mode === 'multi' ? NUM(q.pick) : q.mode === 'order' ? q.steps.length : 1;
      if (locked || !given || (Array.isArray(given) && given.length !== need)) {
        if (!locked) toast(q.mode === 'multi' ? `Choose ${NUM(q.pick)}.` : q.mode === 'order' ? 'Place every step first.' : 'Choose an answer first.');
        return;
      }
      locked = true;
      const res = await api('/api/prompts/pre', { course: n.course, unit: n.unit, item: q.item, answer: given });
      if (res.ok === false) { locked = false; toast(res.error); return; }
      ctx.setKeys(null);
      const want = res.expected_list || [res.expected];
      const x = res.explain || {};
      view.querySelectorAll('.opt').forEach((o) => {
        o.disabled = true; const text = o.querySelector('span').textContent;
        o.classList.remove('picked');
        if (q.mode === 'order') {
          const ok = want.indexOf(text) === given.indexOf(text); o.classList.add(ok ? 'right' : 'wrong'); o.querySelector('kbd').textContent = want.indexOf(text) + 1;
        } else if (want.includes(text)) { o.classList.add('right'); if (q.mode === 'mcq') o.insertAdjacentHTML('beforeend', '<em class="mk">Right answer</em>'); }
        else if ((Array.isArray(given) ? given : [given]).includes(text)) { o.classList.add('wrong'); if (q.mode === 'mcq') o.insertAdjacentHTML('beforeend', '<em class="mk">Your answer</em>'); }
        const why = (x.whys || {})[text];
        if (why) { const d = document.createElement('small'); d.className = 'whyopt'; d.textContent = why; o.querySelector('span').appendChild(d); }
      });
      const last = i + 1 >= pre.length;
      $('#s-foot').innerHTML = `<div class="verdict ${res.correct ? 'ok' : 'no'}" role="status"><div class="grow"><h3>${res.correct ? 'Correct' : 'Not quite'}</h3>
        ${!res.correct && q.mode !== 'order' ? `<div class="ans">${ESC(res.expected)}</div>` : ''}${x.why ? `<p>${ESC(x.why)}</p>` : ''}
        <p class="dim small">Not marked: this question comes again later as part of the unit.</p></div></div>
        <button class="btn primary big" id="pre-next">${last ? 'On to the notes' : 'Next question'}</button>`;
      const b = $('#pre-next'); b.onclick = () => (last ? done() : ask(i + 1)); b.focus();
    };
  }
}

/* ---------- Settings: three rows ---------- */
const WHY_PICK = [['auto', 'As needed'], ['always', 'Always'], ['never', 'Never']];
export async function drawPromptSettings(el, { api, toast }) {
  if (!el) return;
  const r = await api('/api/prompts');
  if (r.ok === false || !r.on) return;
  const on = r.on;
  el.innerHTML = `<div class="setting"><div class="grow"><label for="set-sure"><b>Sure or not sure</b></label><span id="set-sure-d">With a certificate question, an optional tap before your answer is marked. A right answer you were not sure of counts as a guess and comes back sooner; a wrong one you were sure of is listed under Progress until you have it right twice.</span></div>
      <input type="checkbox" id="set-sure" aria-describedby="set-sure-d" ${on.sure ? 'checked' : ''}></div>
    <div class="setting"><div class="grow"><label for="set-why"><b>Why, before the reason</b></label><span id="set-why-d">Before the reason for an answer is shown, one line asks you to say to yourself why the answer is right and the tempting one is wrong. As needed: for best-answer questions, wrong answers and guesses.</span></div>
      <select class="in" id="set-why" aria-describedby="set-why-d">${WHY_PICK.map(([k, v]) => `<option value="${k}" ${on.why === k ? 'selected' : ''}>${v}</option>`).join('')}</select></div>
    <div class="setting"><div class="grow"><label for="set-pre"><b>Questions before a new unit</b></label><span id="set-pre-d">Before a certificate unit you have not started, a few of its questions (up to five) with no teaching first, offered once. Nothing is marked.</span></div>
      <input type="checkbox" id="set-pre" aria-describedby="set-pre-d" ${on.pre ? 'checked' : ''}></div>`;
  const put = async (patch) => { const res = await api('/api/prompts', patch, 'PUT'); toast(res.ok === false ? res.error : 'Saved.'); };
  el.querySelector('#set-sure').onchange = (e) => put({ sure: e.target.checked });
  el.querySelector('#set-why').onchange = (e) => put({ why: e.target.value });
  el.querySelector('#set-pre').onchange = (e) => put({ pre: e.target.checked });
}

/* ---------- Progress: sure, but wrong ---------- */
export async function drawSureList(el, { api }) {
  if (!el) return;
  const r = await api('/api/prompts');
  const rows = (r && r.sure_wrong) || [];
  if (r.ok === false || !rows.length) { el.hidden = true; return; }
  el.hidden = false;
  el.innerHTML = `<h2 id="sw-h">Sure, but wrong <span class="tag">${NUM(rows.length)}</span></h2>
    <p class="dim small">Questions you marked Sure and got wrong. These are the ones to look at again: they come first in Practise weak items. One comes off this list after two right answers at its reviews; practising them does not count toward that.</p>
    <ul class="list">${rows.slice(0, 30).map((x) => `<li><b>${ESC(x.prompt)}</b> <span class="dim small">${ESC(x.course)}</span>
      <div class="small"><span class="dim">Answer:</span> <span class="is">${ESC(x.expected)}</span> <span class="dim">· ${NUM(x.left)} more right answer${NUM(x.left) === 1 ? '' : 's'} at its reviews to leave this list</span></div></li>`).join('')}</ul>
    <a class="btn" href="/study?kind=sure" data-link>Practise these</a>`;
}
