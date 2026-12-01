// Hands-on questions of the certificate courses: a table to fill in, a log to pick lines from, items to match, a
// terminal to type commands at. Drawn here; graded on the server (hands.py, cli.py), which says which parts were
// right. The same drawing serves a study session, a test and a test's review:
//   handsHtml(q, value)              the task, its exhibit and the answer area (value: an answer to put back)
//   bindHands(q, root, value, onChange, { api, toast })   -> read(): the answer so far (a list of strings) or null
//   ready(q, answer)                 -> '' when the answer is complete enough to check, else what is missing
//   markedHtml(q, res)               the answer area again, read-only, every part marked right or wrong (tick or
//                                    cross, solid or dashed, and words: never colour alone)
//   verdictHtml(q, res)              the heading and the explanation for the verdict sheet
// Every string goes through esc(); every number through num().

const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
const num = (v) => { const n = Number(v); return Number.isFinite(n) ? n : 0; };
const WORDS = ['', 'one', 'two', 'three', 'four', 'five', 'six'];
export const HANDS = new Set(['table', 'lines', 'match', 'cli']);

const mark = (ok, word) => `<span class="hx-mk ${ok ? 'ok' : 'no'}" aria-hidden="true"></span><span class="hx-word">${word}</span>`;

/* ---------------- the question ---------------- */
export function handsHtml(q, value) {
  const head = `<div class="prompt long">${esc(q.prompt || '')}</div>${q.exhibit && q.exhibit.length ? exhibitHtml(q.exhibit) : ''}`;
  return head + ({ table: tableHtml, lines: linesHtml, match: matchHtml, cli: cliHtml }[q.mode] || (() => ''))(q, Array.isArray(value) ? value : null);
}
const exhibitHtml = (rows) => `<figure class="hx-exhibit"><figcaption class="dim small">Exhibit</figcaption><pre class="hx-pre">${rows.map((r) => esc(r)).join('\n')}</pre></figure>`;

function rowName(q, r) {
  const first = (q.rows[r] || [])[0];
  return first && first.t != null && first.t !== '' ? String(first.t) : `row ${r + 1}`;
}

function tableHtml(q, value) {
  const body = q.rows.map((row, r) => `<tr>${row.map((cell, c) => {
    if (cell.b == null) return `<td>${esc(cell.t)}</td>`;
    const b = num(cell.b); const cur = value ? String(value[b] ?? '') : '';
    return `<td class="hx-blank"><select class="in hx-sel" data-b="${b}" aria-label="${esc(q.cols[c])}, ${esc(rowName(q, r))}">
      <option value="">Choose…</option>${cell.from.map((o) => `<option value="${esc(o)}" ${o === cur ? 'selected' : ''}>${esc(o)}</option>`).join('')}</select></td>`;
  }).join('')}</tr>`).join('');
  return `<div class="hx hx-table"><div class="scroll-x"><table class="hx-grid"><thead><tr>${q.cols.map((c) => `<th scope="col">${esc(c)}</th>`).join('')}</tr></thead>
    <tbody>${body}</tbody></table></div></div>`;
}

function linesHtml(q, value) {
  const on = new Set((value || []).map(String));
  const n = num(q.pick);
  return `<div class="hx hx-lines"><p class="hx-count small" aria-live="polite">${on.size} of ${n} chosen</p>
    <ol class="hx-log">${q.log.map((ln, i) => `<li><button type="button" class="hx-ln ${on.has(String(i)) ? 'on' : ''}" data-ln="${i}" aria-pressed="${on.has(String(i))}">
      <span class="hx-no">${i + 1}</span><span class="hx-tx">${esc(ln)}</span><span class="hx-pick" aria-hidden="true"></span></button></li>`).join('')}</ol></div>`;
}

function matchHtml(q, value) {
  return `<div class="hx hx-match"><ol class="hx-pairs">${q.left.map((l, i) => {
    const v = value ? String(value[i] ?? '') : '';
    return `<li><button type="button" class="hx-left ${i === 0 ? 'on' : ''}" data-l="${i}" aria-pressed="${i === 0}">
      <span class="hx-lt">${esc(l)}</span><span class="hx-slot ${v ? 'set' : ''}" data-slot="${i}">${v ? esc(v) : 'Choose…'}</span></button></li>`;
  }).join('')}</ol>
    <div class="hx-side"><p class="dim small hx-help">Choose an item on the left, then its match here. With the keyboard: the number of a match${q.targets.length >= 10 ? ' (0 for the tenth)' : ''}.</p>
    <div class="hx-targets" role="group" aria-label="Matches">${q.targets.map((t, k) => `<button type="button" class="hx-t" data-t="${k}"><kbd>${k < 9 ? k + 1 : k === 9 ? 0 : ''}</kbd><span>${esc(t)}</span></button>`).join('')}</div></div></div>`;
}

function cliHtml(q, value) {
  const term = q.term || {};
  return `<div class="hx hx-cli"><div class="hx-term">
    <ol class="hx-hist" aria-label="Commands typed">${(value || []).map((ln) => `<li><span class="hx-pr">${esc(term.prompt)}</span><span class="hx-cmd">${esc(ln)}</span></li>`).join('')}</ol>
    <label class="hx-in"><span class="hx-pr" id="hx-pr">${esc(term.prompt)}</span><input type="text" id="hx-cmd" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" aria-label="Command" enterkeyhint="send"></label></div>
    <p class="hx-tools small"><span class="dim">Enter adds the line. Backspace on an empty line takes the last one back.</span> <button type="button" class="linkish" id="hx-back">Take back the last line</button></p></div>`;
}

/* ---------------- answering ---------------- */
export function bindHands(q, root, value, onChange, opts = {}) {
  const box = root.querySelector('.hx');
  if (!box) return () => null;
  if (q.mode === 'table') {
    const sels = [...box.querySelectorAll('select[data-b]')];
    const read = () => { const out = new Array(num(q.blanks)).fill(''); sels.forEach((s) => { out[num(s.dataset.b)] = s.value; }); return out.some(Boolean) ? out : null; };
    sels.forEach((s) => { s.onchange = () => onChange(read()); });
    return read;
  }
  if (q.mode === 'lines') {
    const on = new Set((value || []).map(String)); const n = num(q.pick);
    const count = box.querySelector('.hx-count');
    const read = () => (on.size ? [...on].sort((a, b) => num(a) - num(b)) : null);
    box.querySelectorAll('[data-ln]').forEach((b) => { b.onclick = () => {
      const i = String(num(b.dataset.ln));
      if (on.has(i)) on.delete(i);
      else if (on.size < n) on.add(i);
      else { if (opts.toast) opts.toast(`${n} chosen already: take one back first.`); return; }
      b.classList.toggle('on', on.has(i)); b.setAttribute('aria-pressed', String(on.has(i)));
      count.textContent = `${on.size} of ${n} chosen`;
      onChange(read());
    }; });
    return read;
  }
  if (q.mode === 'match') {
    const vals = q.left.map((_, i) => (value ? String(value[i] ?? '') : ''));
    let at = 0;
    const read = () => (vals.some(Boolean) ? vals.slice() : null);
    const paint = () => box.querySelectorAll('[data-l]').forEach((b) => {
      const i = num(b.dataset.l); const s = b.querySelector('.hx-slot');
      b.classList.toggle('on', i === at); b.setAttribute('aria-pressed', String(i === at));
      s.textContent = vals[i] || 'Choose…'; s.classList.toggle('set', !!vals[i]);
    });
    const give = (k) => {
      const t = q.targets[k]; if (t == null || at == null) return;
      vals[at] = vals[at] === t ? '' : t;                          // the same match again takes it back
      const nextFree = vals.findIndex((v, i) => !v && i > at);
      const free = nextFree >= 0 ? nextFree : vals.findIndex((v) => !v);
      if (vals[at]) at = free >= 0 ? free : at;
      paint(); onChange(read());
      const cur = box.querySelector(`[data-l="${at}"]`); if (cur && document.activeElement && document.activeElement.closest('.hx-targets')) cur.focus({ preventScroll: true });
    };
    box.querySelectorAll('[data-l]').forEach((b) => { b.onclick = () => { at = num(b.dataset.l); paint(); }; });
    box.querySelectorAll('[data-t]').forEach((b) => { b.onclick = () => give(num(b.dataset.t)); });
    box.addEventListener('keydown', (e) => {
      if (e.metaKey || e.ctrlKey || e.altKey || !/^[0-9]$/.test(e.key)) return;
      const k = e.key === '0' ? 9 : num(e.key) - 1;                 // one key a match: 0 is the tenth
      if (k < q.targets.length) { e.preventDefault(); give(k); }
    });
    paint();
    // the number keys are read inside the box: start there, so they work at once (as on a choice question)
    const first = box.querySelector('[data-l="0"]'); if (first && !value) first.focus({ preventScroll: true });
    return read;
  }
  if (q.mode === 'cli') {
    const lines = (value || []).slice(); let prompts = [];
    const inp = box.querySelector('#hx-cmd'); const hist = box.querySelector('.hx-hist'); const pr = box.querySelector('#hx-pr');
    const term = q.term || {};
    const draw = () => {
      hist.innerHTML = lines.map((ln, i) => `<li><span class="hx-pr">${esc(prompts[i] || term.prompt)}</span><span class="hx-cmd">${esc(ln)}</span></li>`).join('');
      pr.textContent = prompts[lines.length] || (lines.length ? pr.textContent : term.prompt);
      const t = box.querySelector('.hx-term'); t.scrollTop = t.scrollHeight;
    };
    let asked = 0;
    // The prompt follows the mode (interface, router, line...): the server reads the lines as the grader does.
    const follow = async () => {
      const mine = ++asked;
      if (!opts.api) return;
      const r = await opts.api('/api/cli/prompt', { item: q.item, lines });
      if (mine !== asked || !r || r.ok === false || !Array.isArray(r.prompts)) return;
      prompts = r.prompts.map(String); draw();
    };
    const changed = () => { draw(); follow(); onChange(read()); };
    const read = () => { const pending = inp.value.trim(); const all = pending ? [...lines, pending] : lines.slice(); return all.length ? all : null; };
    inp.onkeydown = (e) => {
      if (e.key === 'Enter') {
        e.preventDefault(); e.stopPropagation();
        const v = inp.value.replace(/\s+/g, ' ').trim();
        if (!v) return;
        if (lines.length >= 30) { if (opts.toast) opts.toast('That is as many lines as a task takes.'); return; }
        lines.push(v.slice(0, 200)); inp.value = ''; changed();
      } else if (e.key === 'Backspace' && !inp.value && lines.length) {
        e.preventDefault(); inp.value = lines.pop(); changed();
      }
    };
    inp.oninput = () => onChange(read());
    box.querySelector('#hx-back').onclick = () => { if (lines.length) { lines.pop(); changed(); } inp.focus(); };
    if (lines.length) follow();
    inp.focus({ preventScroll: true });
    return read;
  }
  return () => null;
}

export function ready(q, answer) {
  const a = Array.isArray(answer) ? answer : [];
  if (q.mode === 'table') return a.length === num(q.blanks) && a.every(Boolean) ? '' : 'Choose a value for every empty cell.';
  if (q.mode === 'lines') return a.length === num(q.pick) ? '' : `Choose ${WORDS[num(q.pick)] || num(q.pick)} line${num(q.pick) === 1 ? '' : 's'}.`;
  if (q.mode === 'match') return a.length === q.left.length && a.every(Boolean) ? '' : 'Match every item first.';
  if (q.mode === 'cli') return a.length ? '' : 'Type a command first.';
  return '';
}

/* ---------------- marked: after the answer, and in a test's review ---------------- */
export function markedHtml(q, res) {
  const parts = Array.isArray(res.parts) ? res.parts : [];
  if (q.mode === 'table') {
    const byCell = new Map(parts.map((p) => [`${num(p.row)}:${num(p.col)}`, p]));
    const body = q.rows.map((row, r) => `<tr>${row.map((cell, c) => {
      if (cell.b == null) return `<td>${esc(cell.t)}</td>`;
      const p = byCell.get(`${r}:${c}`) || { ok: false, given: '', expected: [] };
      const want = (p.expected || []).map(esc).join(' or ');
      return `<td class="hx-blank ${p.ok ? 'ok' : 'no'}"><span class="hx-v">${p.given ? esc(p.given) : '<span class="dim">no answer</span>'}</span>${mark(p.ok, p.ok ? 'right' : `should be <b>${want}</b>`)}</td>`;
    }).join('')}</tr>`).join('');
    return `<div class="hx hx-table hx-marked"><div class="scroll-x"><table class="hx-grid"><thead><tr>${q.cols.map((c) => `<th scope="col">${esc(c)}</th>`).join('')}</tr></thead><tbody>${body}</tbody></table></div></div>`;
  }
  if (q.mode === 'lines') {
    const by = new Map(parts.map((p) => [num(p.n), p]));
    return `<div class="hx hx-lines hx-marked"><ol class="hx-log">${q.log.map((ln, i) => {
      const p = by.get(i);
      const cls = !p ? '' : p.picked && p.want ? 'ok' : p.picked ? 'no' : 'miss';
      const word = !p ? '' : p.picked && p.want ? 'one of them' : p.picked ? 'not one of them' : 'missed: this is one';
      return `<li><div class="hx-ln ${cls}"><span class="hx-no">${i + 1}</span><span class="hx-tx">${esc(ln)}</span>${p ? `<span class="hx-res">${mark(p.ok, word)}</span>` : ''}</div></li>`;
    }).join('')}</ol></div>`;
  }
  if (q.mode === 'match') {
    return `<div class="hx hx-match hx-marked"><ol class="hx-pairs wide">${parts.map((p) => `<li><div class="hx-left ${p.ok ? 'ok' : 'no'}"><span class="hx-lt">${esc(p.left)}</span>
      <span class="hx-slot set">${p.given ? esc(p.given) : '<span class="dim">no answer</span>'}</span><span class="hx-res">${mark(p.ok, p.ok ? 'right' : `should be <b>${esc(p.expected)}</b>`)}</span></div></li>`).join('')}</ol></div>`;
  }
  if (q.mode === 'cli') {
    const typed = Array.isArray(res.typed) ? res.typed : [];
    const missing = parts.filter((p) => p.why === 'missing');
    const row = (t) => {
      const st = String(t.status || '');
      const cls = st === 'ok' ? 'ok' : st === 'quiet' ? 'quiet' : 'no';
      const note = st === 'ok' ? `step ${num(t.step) + 1}` : esc(t.note || '');
      return `<li class="${cls}"><span class="hx-pr">${esc(t.prompt)}</span><span class="hx-cmd">${esc(t.line)}</span>${st === 'quiet' ? `<span class="hx-res"><span class="hx-word">${note}</span></span>` : `<span class="hx-res">${mark(st === 'ok', note)}</span>`}</li>`;
    };
    return `<div class="hx hx-cli hx-marked"><div class="hx-term"><ol class="hx-hist">${typed.map(row).join('') || '<li class="quiet"><span class="hx-word">No commands typed.</span></li>'}</ol></div>
      ${missing.length ? `<ul class="hx-missing">${missing.map((p) => `<li>${mark(false, `missing, step ${num(p.n) + 1}:`)} <code>${esc(p.expected)}</code></li>`).join('')}</ul>` : ''}</div>`;
  }
  return '';
}

export function verdictHtml(q, res) {
  const parts = Array.isArray(res.parts) ? res.parts : [];
  const right = parts.filter((p) => p.ok).length;
  const x = res.explain || {};
  let head;
  if (q.mode === 'lines') {
    const want = parts.filter((p) => p.want).length; const found = parts.filter((p) => p.want && p.picked).length; const extra = parts.filter((p) => p.picked && !p.want).length;
    head = res.correct ? `All ${num(want)} line${num(want) === 1 ? '' : 's'} found` : `${num(found)} of ${num(want)} line${num(want) === 1 ? '' : 's'} found${extra ? `, ${num(extra)} chosen that ${extra === 1 ? 'is' : 'are'} not` : ''}`;
  } else if (q.mode === 'cli') {
    const extra = (res.typed || []).filter((t) => ['extra', 'mode', 'order'].includes(t.status)).length;
    head = res.correct ? `All ${num(parts.length)} commands right` : `${num(right)} of ${num(parts.length)} commands right${extra ? `; ${num(extra)} line${extra === 1 ? '' : 's'} wrong` : ''}`;
  } else {
    head = res.correct ? `All ${num(parts.length)} parts right` : `${num(right)} of ${num(parts.length)} parts right`;
  }
  const key = q.mode === 'cli' && !res.correct ? `<p class="small">The commands:</p><pre class="hx-key">${parts.map((p) => esc(p.expected)).join('\n')}</pre>` : '';
  return `<h3>${head}</h3>${!res.correct ? '<p class="dim small">Each part is marked above, with what was expected.</p>' : ''}${x.why ? `<p>${esc(x.why)}</p>` : ''}${key}`;
}
