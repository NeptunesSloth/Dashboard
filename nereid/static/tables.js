// Tables written from memory (the subnet chart, the powers of two, a course's port table) and CompTIA's acronym lists.
// Server: tables.py (/api/tables, /api/tables/start, /api/tables/check, /api/acronyms/start, /api/acronyms/answer).
// The page draws and sends; every cell and every answer is graded on the server, which also keeps the one record
// (the day a table was last written clean, a list's place and its misses). Nothing here is scheduled or counted.
// It gets the shell's helpers from main.js (ctx: api, esc, num, toast, view, go). Every string goes through esc(),
// every number through num(). The marks reuse the hands-on table's look (hands.js): a tick or a cross, solid or
// dashed, and words.

const TIMER_KEY = 'nereid.tables.timer';
const timerOn = (v) => {                       // a visible count-up clock, off unless the learner turns it on (this browser)
  try {
    if (v === undefined) return localStorage.getItem(TIMER_KEY) === '1';
    localStorage.setItem(TIMER_KEY, v ? '1' : '0');
  } catch (_) { /* storage blocked: no clock */ }
  return false;
};
const mark = (ok, word) => `<span class="hx-mk ${ok ? 'ok' : 'no'}" aria-hidden="true"></span><span class="hx-word">${word}</span>`;

// "Last written clean 9 days ago, in 2 tries" (or nothing)
export const lastLine = (last, num) => {
  if (!last) return '';
  const d = num(last.days); const t = num(last.tries);
  const when = d === 0 ? 'today' : d === 1 ? 'yesterday' : `${d} days ago`;
  return `Last written clean ${when}, ${t === 1 ? 'at the first try' : `in ${t} tries`}`;
};

/* ---------------- the hook on the Tests page: filled into the Drills panel ---------------- */
export async function tablesPanel(slot, ctx) {
  const { api, esc, num } = ctx;
  if (!slot) return;
  const o = await api('/api/tables');
  if (!o || o.ok === false) return;
  const subnetLast = o.subnet.map((t) => t.last).filter(Boolean).sort((a, b) => num(a.days) - num(b.days))[0];
  slot.innerHTML = `<h3 class="tb-h">Tables from memory</h3>
    <p class="dim small">The charts to write on the scratch sheet as the exam starts, filled in from a blank grid.</p>
    <div class="row"><button class="btn" id="tb-subnet">Write the subnet chart</button>${subnetLast ? `<span class="dim small">${esc(lastLine(subnetLast, num))}</span>` : ''}
      ${o.ports.length ? '<button class="btn" id="tb-ports">Write the port table</button>' : ''}</div>
    ${o.acronyms.length ? `<h3 class="tb-h">Acronyms</h3><p class="dim small">CompTIA's own acronym list for each exam, from its exam objectives.</p>
      <div class="row">${o.acronyms.map((a) => `<button class="btn" data-acr="${esc(a.list)}">${esc(a.title)}</button>`).join('')}</div>` : ''}`;
  slot.querySelector('#tb-subnet').onclick = () => chooseSubnet(o, ctx);
  const p = slot.querySelector('#tb-ports'); if (p) p.onclick = () => choosePorts(o, ctx);
  slot.querySelectorAll('[data-acr]').forEach((b) => { b.onclick = () => chooseAcronyms(o.acronyms.find((a) => a.list === b.dataset.acr), ctx); });
}

const backRow = (label) => `<div class="row acts"><a class="btn" href="/tests" data-link>Back</a>${label ? `<button class="btn primary grow" id="tb-go">${label}</button>` : ''}</div>`;
const timerBox = () => `<label class="tb-timer"><input type="checkbox" id="tb-clock" ${timerOn() ? 'checked' : ''}><span>Show a clock that counts up</span></label>`;

function chooseSubnet(o, ctx) {
  const { esc, num, view } = ctx;
  view.innerHTML = `<h1>Write the subnet chart</h1>
    <p class="dim lede">A blank grid: type every cell, then check. Each cell is marked on its own, and a wrong one shows what it should be. Then the whole table again until it is clean.</p>
    <section class="panel"><h2>Which table</h2><div class="optset tb-pick">${o.subnet.map((t, i) => `<label><input type="radio" name="tb-t" value="${esc(t.key)}" ${i === 0 ? 'checked' : ''}><span>${esc(t.name)}</span>${t.last ? `<span class="dim small">${esc(lastLine(t.last, num))}</span>` : ''}</label>`).join('')}</div>
    ${timerBox()}${backRow('Start')}</section>`;
  window.scrollTo(0, 0);
  view.querySelector('#tb-go').onclick = () => {
    timerOn(view.querySelector('#tb-clock').checked);
    runTable({ table: view.querySelector('input[name="tb-t"]:checked').value }, ctx);
  };
}

function choosePorts(o, ctx) {
  const { esc, num, view } = ctx;
  let course = o.ports[0].course; let way = 'service';
  const draw = () => {
    const c = o.ports.find((x) => x.course === course);
    view.innerHTML = `<h1>Write the port table</h1>
      <p class="dim lede">The well-known ports this course teaches, in blocks of about ten. Type the port and the transport for each service, or the service and the transport for each port. Transport: TCP, UDP or Both.</p>
      <section class="panel">${o.ports.length > 1 ? `<h2>Course</h2><div class="optset" id="tb-course">${o.ports.map((x) => `<label><input type="radio" name="tb-c" value="${esc(x.course)}" ${x.course === course ? 'checked' : ''}><span>${esc(x.title)}</span><span class="dim small">${num(x.ports)} ports</span></label>`).join('')}</div>` : `<h2>${esc(c.title)}</h2><p class="dim small">${num(c.ports)} ports</p>`}
      <h3>Given</h3><div class="optset" id="tb-way"><label><input type="radio" name="tb-w" value="service" ${way === 'service' ? 'checked' : ''}><span>The service: fill in port and transport</span></label>
        <label><input type="radio" name="tb-w" value="port" ${way === 'port' ? 'checked' : ''}><span>The port: fill in service and transport</span></label></div>
      <h3>Block</h3><div class="optset tb-pick">${c.blocks.map((b, i) => `<label><input type="radio" name="tb-b" value="${num(b.n)}" ${i === 0 ? 'checked' : ''}><span>Ports ${num(b.from)} to ${num(b.to)}</span><span class="dim small">${num(b.rows)} rows${b.last[way] ? ` · ${esc(lastLine(b.last[way], num))}` : ''}</span></label>`).join('')}</div>
      ${timerBox()}${backRow('Start')}</section>`;
    view.querySelectorAll('input[name="tb-c"]').forEach((i) => { i.onchange = () => { course = i.value; draw(); }; });
    view.querySelectorAll('input[name="tb-w"]').forEach((i) => { i.onchange = () => { way = i.value; draw(); }; });
    view.querySelector('#tb-go').onclick = () => {
      timerOn(view.querySelector('#tb-clock').checked);
      runTable({ table: 'ports', course, way, block: num(view.querySelector('input[name="tb-b"]:checked').value) }, ctx);
    };
  };
  draw();
  window.scrollTo(0, 0);
}

/* ---------------- a table: blank, checked, marked, again until clean ---------------- */
async function runTable(spec, ctx) {
  const { api, esc, num, toast, view } = ctx;
  const t = await api('/api/tables/start', spec);
  if (!t || t.ok === false) { toast((t && t.error) || 'That table could not be opened.'); return; }
  let clock = null; let began = 0;
  const stopClock = () => { if (clock) clearInterval(clock); clock = null; };
  const tick = () => {
    const el = view.querySelector('#tb-time'); if (!el) { stopClock(); return; }
    const s = Math.floor((Date.now() - began) / 1000);
    el.textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
  };
  const head = () => `<h1>${esc(t.name)}</h1><div class="row tb-top"><p class="dim grow" id="tb-say">${t.last ? esc(lastLine(t.last, num)) : 'Type every empty cell, then check.'}</p>${timerOn() ? '<span class="timer" id="tb-time" role="timer" aria-label="Time so far">0:00</span>' : ''}</div>`;
  const grid = (body) => `<div class="hx hx-table tb-table"><div class="scroll-x"><table class="hx-grid"><thead><tr>${t.cols.map((c) => `<th scope="col">${esc(c)}</th>`).join('')}</tr></thead><tbody>${body}</tbody></table></div></div>`;
  const rowName = (row, r) => { const g = row.find((c) => c.t != null); return g ? String(g.t) : `row ${r + 1}`; };   // the row's first given cell
  const blank = () => {
    asked = false;
    view.innerHTML = `${head()}${grid(t.rows.map((row, r) => `<tr>${row.map((cell, c) => (cell.blank
      ? `<td class="hx-blank"><input type="text" class="tb-in" data-r="${r}" data-c="${c}" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" aria-label="${esc(t.cols[c])}, ${esc(rowName(row, r))}"></td>`
      : `<td>${esc(cell.t)}</td>`)).join('')}</tr>`).join(''))}
      <p class="small tb-empty" id="tb-empty" role="status"></p>
      <div class="row acts"><a class="btn" href="/tests" data-link id="tb-stop">Stop</a><button class="btn primary grow" id="tb-check">Check the table</button></div>`;
    const ins = [...view.querySelectorAll('.tb-in')];
    const at = (r, c) => view.querySelector(`.tb-in[data-r="${r}"][data-c="${c}"]`);
    // Enter: the next cell in reading order (the last one checks); up and down arrows: the same column a row away
    ins.forEach((inp, k) => {
      inp.onkeydown = (e) => {
        if (e.key === 'Enter') { e.preventDefault(); if (ins[k + 1]) ins[k + 1].focus(); else check(); return; }
        if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
          const to = at(Number(inp.dataset.r) + (e.key === 'ArrowDown' ? 1 : -1), inp.dataset.c);
          if (to) { e.preventDefault(); to.focus(); }
        }
      };
      inp.oninput = () => { asked = false; const n = view.querySelector('#tb-empty'); if (n) n.textContent = ''; view.querySelector('#tb-check').textContent = 'Check the table'; };
    });
    if (ins[0]) ins[0].focus();
    view.querySelector('#tb-stop').addEventListener('click', stopClock);
    view.querySelector('#tb-check').onclick = check;
    stopClock();
    if (timerOn()) { began = Date.now(); clock = setInterval(tick, 1000); }
  };
  let sending = false; let asked = false;
  async function check() {
    if (sending) return;
    const cells = t.rows.map((row, r) => row.map((_, c) => { const i = view.querySelector(`.tb-in[data-r="${r}"][data-c="${c}"]`); return i ? i.value : ''; }));
    const empty = [...view.querySelectorAll('.tb-in')].filter((i) => !i.value.trim());
    if (empty.length && !asked) {           // asked once, in the page: an empty cell is marked wrong
      asked = true;
      view.querySelector('#tb-empty').textContent = `${num(empty.length)} ${empty.length === 1 ? 'cell is' : 'cells are'} still empty and would be marked wrong. Fill ${empty.length === 1 ? 'it' : 'them'} in, or check the table as it is.`;
      view.querySelector('#tb-check').textContent = 'Check it as it is';
      empty[0].focus();
      return;
    }
    sending = true;
    const res = await api('/api/tables/check', { id: t.table, cells });
    sending = false;
    if (!res || res.ok === false) { toast((res && res.error) || 'Could not check the table.'); return; }
    stopClock();
    const time = view.querySelector('#tb-time') ? view.querySelector('#tb-time').textContent : '';
    view.innerHTML = `${head()}${grid(t.rows.map((row, r) => `<tr>${row.map((cell, c) => {
      if (!cell.blank) return `<td>${esc(cell.t)}</td>`;
      const m = (res.marks[r] || [])[c] || { ok: false, given: '', expected: '' };
      return `<td class="hx-blank ${m.ok ? 'ok' : 'no'}"><span class="hx-v">${m.given ? esc(m.given) : '<span class="dim">empty</span>'}</span>${mark(m.ok, m.ok ? 'right' : `should be <b>${esc(m.expected)}</b>`)}</td>`;
    }).join('')}</tr>`).join(''))}
      <div class="verdict ${res.clean ? 'ok' : 'no'} tb-verdict" role="status"><div class="grow"><h3>${res.clean ? `Clean, ${num(res.tries) === 1 ? 'at the first try' : `in ${num(res.tries)} tries`}` : `${num(res.right)} of ${num(res.total)} cells right`}</h3>
        <p class="small">${res.clean ? 'Write it again tomorrow, from a blank grid.' : 'Read the marked cells, then write the whole table again from a blank grid.'}${time ? ` Time: ${esc(time)}.` : ''}</p></div></div>
      <div class="row acts"><a class="btn" href="/tests" data-link>Done</a><button class="btn primary grow" id="tb-again">${res.clean ? 'Write it again' : 'The whole table again'}</button></div>`;
    const tv = view.querySelector('#tb-time'); if (tv && time) tv.textContent = time;
    const say = view.querySelector('#tb-say'); if (say && (res.clean || !t.last)) say.textContent = '';    // (the verdict says it now)
    const again = view.querySelector('#tb-again'); again.focus(); again.onclick = blank;
  }
  blank();
  window.scrollTo(0, 0);
}

/* ---------------- an acronym list: choose the way and the round ---------------- */
function chooseAcronyms(a, ctx) {
  const { esc, num, view } = ctx;
  if (!a) return;
  const n = num(a.count); const pos = num(a.pos) >= n ? 0 : num(a.pos);
  const to = Math.min(n, pos + 20);
  view.innerHTML = `<h1>${esc(a.title)}</h1>
    <p class="dim lede">The ${num(n)} acronyms on the official list for ${esc(a.exam)} ${esc(a.code)}, spelled out as the exam objectives print them; where the list has a plain misprint, the established form is asked and the print is named beside it. Twenty a round; the ones you miss come back at the end of the round. Practice only: nothing is scheduled.</p>
    <section class="panel"><h2>Which way</h2><div class="optset" id="tb-way"><label><input type="radio" name="tb-w" value="a2e" checked><span>Acronym to its spelled-out form</span><span class="dim small">Case, hyphens, "and" or "&amp;", a plural s and British or American spelling do not matter; one slip in a long word is forgiven and pointed out, unless it makes another word.</span></label>
      <label><input type="radio" name="tb-w" value="e2a"><span>Spelled-out form to its acronym</span><span class="dim small">Exact, but capitals do not matter.</span></label></div>
    <h3>Which entries</h3><div class="optset" id="tb-mode"><label><input type="radio" name="tb-m" value="next" checked><span>${pos === 0 && num(a.pos) >= n ? 'From the start again' : 'The next twenty'}</span><span class="dim small">Entries ${num(pos + 1)} to ${num(to)} of ${num(n)}, in the list's order</span></label>
      <label><input type="radio" name="tb-m" value="missed" ${num(a.missed) ? '' : 'disabled'}><span>Only the ones missed</span><span class="dim small">${num(a.missed) ? `${num(a.missed)} missed and not yet put right` : 'None missed so far'}</span></label></div>
    ${backRow('Start')}</section>`;
  window.scrollTo(0, 0);
  view.querySelector('#tb-go').onclick = () => runAcronyms({ list: a.list, way: view.querySelector('input[name="tb-w"]:checked').value, mode: view.querySelector('input[name="tb-m"]:checked').value }, ctx);
}

async function runAcronyms(spec, ctx) {
  const { api, esc, num, toast, view, go } = ctx;
  const d = await api('/api/acronyms/start', spec);
  if (!d || d.ok === false) { toast((d && d.error) || 'That list could not be opened.'); return; }
  document.body.classList.add('in-session');
  const qs = d.questions.map((q, n) => ({ ...q, n }));
  let cur = 0; let right = 0; const base = qs.length;
  const leave = () => { document.body.classList.remove('in-session'); };
  const done = async () => {
    leave();
    const o = await api('/api/tables');
    const a = o && o.acronyms ? o.acronyms.find((x) => x.list === d.list) : null;
    view.innerHTML = `<div class="session summary"><h1>${esc(d.title)}: ${num(right)} of ${num(base)}</h1>
      <p class="dim">${num(right) === num(base) ? 'All of them at the first try.' : 'The ones you missed are kept: "Only the ones missed" asks them again.'}</p>
      <div class="foot"><div class="row"><button class="btn grow" id="ac-more">Another round</button><a class="btn primary grow" href="/tests" data-link>Done</a></div></div></div>`;
    view.querySelector('#ac-more').onclick = () => (a ? chooseAcronyms(a, ctx) : go('/tests'));
  };
  const draw = () => {
    const q = qs[cur]; const again = cur >= base;
    view.innerHTML = `<div class="session"><div class="top"><button aria-label="Stop the round" id="ac-exit">Stop</button><div class="bar"><i style="width:${num(Math.round(100 * Math.min(cur, qs.length) / qs.length))}%"></i></div><span class="tally num"><b>${num(cur + 1)}</b> of ${num(qs.length)}</span></div>
      <div class="ex"><p class="ask">${esc(d.title)} · ${d.way === 'a2e' ? 'Spell it out' : 'The acronym'}${again ? ' · once more' : ''}</p><h2 class="prompt${d.way === 'e2a' ? ' long' : ''}">${esc(q.q)}</h2>
      <div class="typed"><input type="text" id="ac-in" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" aria-label="Your answer" enterkeyhint="done"></div>
      <div class="foot" id="ac-foot"><button class="btn primary big" id="ac-check">Check</button></div></div></div>`;
    view.querySelector('#ac-exit').onclick = () => { leave(); go('/tests'); };
    let locked = false;
    const send = async (val) => {
      if (locked || !String(val).trim()) return; locked = true;
      const res = await api('/api/acronyms/answer', { id: d.round, n: q.n, answer: String(val) });
      if (!res || res.ok === false) { toast((res && res.error) || 'Could not check that.'); locked = false; return; }
      if (res.correct && !again) right += 1;
      if (res.again) qs.push({ ...res.again });
      const box = view.querySelector('#ac-in'); box.disabled = true; box.classList.add(res.correct ? 'ok' : 'no');
      const both = (res.also || []).filter((x) => x && x !== res.expected);
      view.querySelector('#ac-foot').innerHTML = `<div class="verdict ${res.correct ? 'ok' : 'no'}" role="status"><div class="grow"><h3>${res.correct ? (res.flag === 'typo' ? 'Right — mind the spelling' : 'Right') : 'Not quite'}</h3>
        <div class="ans">${esc(res.acronym)}: ${esc(res.full)}</div>${both.length ? `<p class="small">Also accepted: ${both.map(esc).join('; ')}</p>` : ''}${res.note ? `<p class="small">${esc(res.note)}</p>` : ''}${res.again ? '<p class="small dim">It comes back once at the end of this round.</p>' : ''}</div></div><button class="btn primary big" id="ac-next">Continue</button>`;
      const b = view.querySelector('#ac-next'); b.focus(); b.onclick = () => { cur += 1; if (cur >= qs.length) done(); else draw(); };
    };
    const inp = view.querySelector('#ac-in'); inp.focus();
    inp.onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); send(inp.value); } };
    view.querySelector('#ac-check').onclick = () => send(inp.value);
  };
  draw();
  window.scrollTo(0, 0);
}
