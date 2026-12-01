// The Play page and its five minigames (server: games.py).
// The page only renders: every answer is graded by the server, and nothing here touches the review schedule.
// It gets the shell's helpers from main.js (ctx) rather than copies of them.

export const PLAY_ICON = '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="7.5" width="18" height="11" rx="5.5" fill="currentColor" opacity=".22"/><rect x="3" y="7.5" width="18" height="11" rx="5.5" fill="none" stroke="currentColor" stroke-width="2.2"/><path d="M7.5 11v4M5.5 13h4" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/><circle cx="15" cy="14.5" r="1.3" fill="currentColor"/><circle cx="17.8" cy="11.6" r="1.3" fill="currentColor"/></svg>';

// Each game's own drawing, in the app's line (a soft fill under a round stroke). They take the colour of their block.
const G = (d) => `<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;
const GAME_ICON = {
  rematch: G('<circle cx="12" cy="12" r="7.5" fill="currentColor" stroke="none" opacity=".2"/><path d="M19.5 12a7.5 7.5 0 1 1-2.600-5.700"/><path d="M17.200 2.800v3.700h-3.700"/><path d="M9.5 12.200l1.800 1.800 3.400-3.800"/>'),
  near: G('<circle cx="9" cy="12" r="5.5" fill="currentColor" stroke="none" opacity=".2"/><circle cx="9" cy="12" r="5.5"/><circle cx="15" cy="12" r="5.5"/>'),
  runs: G('<circle cx="12" cy="13.5" r="7" fill="currentColor" stroke="none" opacity=".2"/><circle cx="12" cy="13.5" r="7"/><path d="M10 3.5h4M12 3.5v3M12 13.5l3-3.200M18.200 7.300l1.300-1.300"/>'),
  quick: G('<path d="M13.5 3 6 13.5h5L10.5 21 18 10.5h-5z" fill="currentColor" stroke="none" opacity=".2"/><path d="M13.5 3 6 13.5h5L10.5 21 18 10.5h-5z"/>'),
  flash: G('<path d="M2.5 12c2.400-4 5.600-6 9.5-6s7.100 2 9.5 6c-2.400 4-5.600 6-9.5 6s-7.100-2-9.5-6z" fill="currentColor" stroke="none" opacity=".2"/><path d="M2.5 12c2.400-4 5.600-6 9.5-6s7.100 2 9.5 6c-2.400 4-5.600 6-9.5 6s-7.100-2-9.5-6z"/><circle cx="12" cy="12" r="2.800"/>'),
};
const ACCENTS = { fr: 'é è ê à ç ù â î ô û ë ï œ'.split(' '), es: 'á é í ó ú ñ ü ¿ ¡'.split(' '),
  zh: 'ā á ǎ à ē é ě è ī í ǐ ì ō ó ǒ ò ū ú ǔ ù ǖ ǘ ǚ ǜ'.split(' ') };   // (none for Japanese: a macron is not an accepted answer)
const PREFS_KEY = 'play.prefs';
const prefs = () => { try { const p = JSON.parse(localStorage.getItem(PREFS_KEY) || '{}'); return p && typeof p === 'object' ? p : {}; } catch (_) { return {}; } };
const savePrefs = (patch) => { try { localStorage.setItem(PREFS_KEY, JSON.stringify({ ...prefs(), ...patch })); } catch (_) { /* private mode: the choice lasts for this visit only */ } };
const stillMotion = () => window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const clock = (ms, whole) => { const s = Math.max(0, ms) / 1000; const m = Math.floor(s / 60); const r = s - 60 * m; const t = whole ? String(Math.floor(r)) : r.toFixed(1); return m ? `${m}:${(whole ? t.padStart(2, '0') : t.padStart(4, '0'))}` : `${t} s`; };
const LOOK_NAMES = { auto: 'Adapts to me', long: 'Twice as long', hold: 'Until I hide it' };

export async function renderPlay(params, ctx) {
  const { api, esc, num, view } = ctx;
  const $ = (sel) => view.querySelector(sel);
  const m = await api('/api/games');
  if (!m || m.ok === false) { view.innerHTML = `<div class="panel"><h2>Play</h2><p class="dim">${esc((m && m.error) || 'The games could not be loaded.')}</p></div>`; return; }
  const p = prefs();
  const timedOn = (id) => (p.timed || {})[id] !== false;
  const courseSel = (g) => ((g.courses || []).length > 1
    ? `<label class="g-field"><span>Course</span><select data-course="${esc(g.id)}"><option value="">All (${num(g.courses.reduce((a, c) => a + num(c.n), 0))})</option>${g.courses.map((c) => `<option value="${esc(c.id)}"${(p.course || {})[g.id] === c.id ? ' selected' : ''}>${esc(c.name)} (${num(c.n)})</option>`).join('')}</select></label>` : '');
  const timedBox = (id, label) => `<label class="g-check"><input type="checkbox" data-timed="${esc(id)}"${timedOn(id) ? ' checked' : ''}> <span>${esc(label)}</span></label>`;
  const best = (b, bu) => ((b || bu) ? `<p class="small g-best">Your best: ${[b ? `${esc(b)} (timed)` : '', bu ? `${esc(bu)} (no clock)` : ''].filter(Boolean).join(' · ')}</p>` : '');
  const card = (g) => {
    let ctl = '';
    if (g.id === 'runs') {
      ctl = `${timedBox('runs', 'Timed')}${g.kinds.map((k) => `<button class="btn primary" data-start="${esc(k.id)}">${esc(k.name)} · ${num(k.n)} questions</button>`).join('')}`;
    } else if (g.available) {
      ctl = `${courseSel(g)}${g.timed ? timedBox(g.id, 'Timed') : ''}${g.id === 'flash'
        ? `<label class="g-field"><span>Sentence stays</span><select id="g-look">${Object.entries(LOOK_NAMES).map(([k, v]) => `<option value="${k}"${p.look === k ? ' selected' : ''}>${v}</option>`).join('')}</select></label>` : ''}
        <button class="btn primary" data-start="${esc(g.id)}">Play</button>`;
    } else {
      ctl = `<button class="btn" disabled aria-describedby="why-${esc(g.id)}">Nothing to play yet</button>`;
    }
    const bests = g.id === 'runs' ? g.kinds.map((k) => ((k.best || k.best_untimed) ? `<p class="small g-best">${esc(k.name)}, your best: ${[k.best ? `${esc(k.best)} (timed)` : '', k.best_untimed ? `${esc(k.best_untimed)} (no clock)` : ''].filter(Boolean).join(' · ')}</p>` : '')).join('')
      : g.id === 'flash' ? (g.best ? `<p class="small g-best">Your best: ${esc(g.best)} clean on the first look</p>` : '') : best(g.best, g.best_untimed);
    return `<section class="panel game${g.available ? '' : ' off'}" aria-labelledby="gh-${esc(g.id)}">
      <span class="g-ico">${GAME_ICON[g.id] || ''}</span>
      <div class="g-text"><h2 id="gh-${esc(g.id)}">${esc(g.name)}</h2><p>${esc(g.line)}</p>
        ${g.available ? `<p class="small dim">${esc(g.draws)}</p>` : `<p class="small g-why" id="why-${esc(g.id)}">${esc(g.reason)}</p>`}${bests}</div>
      <div class="g-ctl">${ctl}</div></section>`;
  };
  view.innerHTML = `<div class="play"><header class="play-head"><h1>Play</h1>
    <p class="dim">Short optional rounds on what your reviews have already covered. A game never changes when a card comes back, and its results stay out of your review record.</p></header>
    ${m.games.map(card).join('')}
    ${num(m.held_back) ? `<p class="small dim play-foot">${num(m.held_back)} ${num(m.held_back) === 1 ? 'item is' : 'items are'} held back from the games today, picked at random, so later reviews can show whether playing helps.</p>` : ''}</div>`;
  view.querySelectorAll('[data-timed]').forEach((b) => { b.onchange = () => savePrefs({ timed: { ...(prefs().timed || {}), [b.dataset.timed]: b.checked } }); });
  view.querySelectorAll('[data-course]').forEach((s) => { s.onchange = () => savePrefs({ course: { ...(prefs().course || {}), [s.dataset.course]: s.value } }); });
  if ($('#g-look')) $('#g-look').onchange = (e) => savePrefs({ look: e.target.value });
  view.querySelectorAll('[data-start]').forEach((b) => {
    b.onclick = () => {
      const id = b.dataset.start; const now = prefs();
      const tkey = id === 'subnet' || id === 'ports' ? 'runs' : id;
      const sel = view.querySelector(`[data-course="${id}"]`);
      startRound(id, { timed: (now.timed || {})[tkey] !== false, course: sel ? sel.value : '', look: now.look || 'auto' }, ctx);
    };
  });
}

async function startRound(game, opts, ctx) {
  const { api, esc, num, toast, view } = ctx;
  const $ = (sel) => view.querySelector(sel);
  const rd = await api('/api/games/start', { game, opts });
  if (!rd || rd.ok === false) { toast((rd && rd.error) || 'The round could not be started.'); return; }
  document.body.classList.add('in-session');
  const qs = rd.questions.slice();
  let cur = 0; let right = 0; let spent = 0; let misses = 0; let ticker = null;
  const stopTick = () => { if (ticker) { clearInterval(ticker); ticker = null; } };
  const leave = () => { stopTick(); ctx.setKeys(null); document.body.classList.remove('in-session'); ctx.go('/play'); };

  const explainHtml = (res, q) => {
    const x = res.explain || {}; const rows = [];
    if (res.line) rows.push(`<p lang="${esc(q.lang || '')}">${esc(res.line.l2_k || res.line.l2)}${res.line.rom ? ` <span class="dim">${esc(res.line.rom)}</span>` : ''}</p><p class="dim">${esc(res.line.l1)}</p>`);
    if (q.kind === 'flash') { if (x.kana) rows.push(`<p lang="${esc(q.lang || '')}">${esc(x.kana)}</p>`); if (x.rom) rows.push(`<p class="dim">${esc(x.rom)}</p>`); if (x.l1) rows.push(`<p>${esc(x.l1)}</p>`); }
    else if (res.versus) { /* the two are shown side by side below */ }
    else if (x.l2 || x.l1) rows.push(`<p><b lang="${esc(q.lang || q.plang || q.clang || '')}">${esc(x.l2_k || x.l2 || '')}</b>${x.l2_k ? ` <span lang="ja">${esc(x.l2)}</span>` : ''}${x.rom ? ` <span class="dim">${esc(x.rom)}</span>` : ''}${x.l1 ? ` — ${esc(x.l1)}` : ''}</p>`);
    if (x.note && !res.versus) rows.push(`<p class="small">${esc(x.note)}</p>`);
    if (x.ex) rows.push(`<div class="exm"><span lang="${esc(q.lang || q.plang || q.clang || '')}">${esc(x.ex_k || x.ex)}</span>${x.ex_rom ? `<span class="dim small">${esc(x.ex_rom)}</span>` : ''}${x.ex_l1 ? `<span class="dim small">${esc(x.ex_l1)}</span>` : ''}</div>`);
    if (x.why && !res.versus) rows.push(`<p class="small">${esc(x.why)}</p>`);
    if (res.versus) {
      const side = (label, s) => `<div class="g-side"><span class="small dim">${label}</span><b>${esc(s.head)}</b>${s.rom ? `<span class="dim small">${esc(s.rom)}</span>` : ''}<span>${esc(s.body || '')}</span>${s.note ? `<span class="small dim">${esc(s.note)}</span>` : ''}</div>`;
      rows.push(`<div class="g-versus">${side('You chose', res.versus.yours)}${side('The answer', res.versus.right)}</div>`);
    }
    return rows.join('');
  };

  const end = (s) => {
    stopTick(); ctx.setKeys(null);
    document.body.classList.remove('in-session');
    const lines = [];
    if (s.timed) {
      lines.push(`<div class="g-stat"><span class="dim small">Time</span><b class="num">${esc(s.time)}</b>${num(s.penalty_ms) ? `<span class="small dim">includes ${clock(num(s.penalty_ms), true)} added for misses</span>` : ''}</div>`);
      lines.push(`<div class="g-stat"><span class="dim small">Accuracy</span><b class="num">${num(s.right)} of ${num(s.total)}</b></div>`);
      lines.push(`<div class="g-stat"><span class="dim small">Per question</span><b class="num">${num(s.per_q).toFixed(1)} s</b>${s.median_per_q != null ? `<span class="small dim">your median so far: ${num(s.median_per_q).toFixed(1)} s</span>` : ''}</div>`);
    }
    if (s.game === 'near') lines.push(`<div class="g-stat"><span class="dim small">Mix-ups told apart</span><b class="num">${num(s.untangled)}</b><span class="small dim">next round: ${num(s.options_next)} options a question</span></div>`);
    if (s.game === 'flash') lines.push(`<div class="g-stat"><span class="dim small">Typed right</span><b class="num">${num(s.right)} of ${num(s.total)}</b></div>`);
    const bestLine = s.new_best ? `A new personal best. Before: ${esc(s.best_before)}.` : s.first_best ? 'Your first result here; it is now the one to beat.' : s.best ? `Your best: ${esc(s.best)}.` : '';
    const waiting = s.game === 'rematch' && num(rd.waiting) ? `${num(rd.waiting)} more of today's misses are waiting for another round.` : '';
    view.innerHTML = `<div class="session summary g-end"><h1 tabindex="-1" id="g-h">${esc(s.name)}: ${esc(s.headline)}</h1>
      ${lines.length ? `<div class="g-stats">${lines.join('')}</div>` : ''}
      ${bestLine ? `<p class="g-bestline">${bestLine}</p>` : ''}${waiting ? `<p class="dim">${waiting}</p>` : ''}
      ${(s.missed || []).length ? `<div class="panel list g-missed"><h2>Worth another look</h2><ul>${s.missed.map((x) => `<li><span class="dim">${esc(x.prompt)}</span><b>${esc(x.expected)}</b></li>`).join('')}</ul></div>` : '<p class="dim">Nothing missed.</p>'}
      <p class="small dim">Game results are kept apart from your reviews. Nothing was rescheduled.</p>
      <div class="foot"><div class="row"><button class="btn grow" id="g-again">Again</button><button class="btn primary grow" id="g-done">Done</button></div></div></div>`;
    $('#g-again').onclick = () => startRound(game, opts, ctx);
    $('#g-done').onclick = () => ctx.go('/play');
    $('#g-h').focus({ preventScroll: true });
  };

  const draw = () => {
    const q = qs[cur];
    const t0 = performance.now();
    let locked = false; let looks = 1;
    const head = `<div class="top"><button id="g-exit" class="g-stop">Stop</button><div class="bar" role="progressbar" aria-label="Round progress" aria-valuemin="0" aria-valuemax="${qs.length}" aria-valuenow="${cur}"><i style="width:${Math.round(100 * cur / qs.length)}%"></i></div>
      <span class="tally num"><b>${cur + 1}</b> of ${qs.length}</span>${rd.timed ? '<span class="g-clock num" id="g-clock" role="timer" aria-label="Time so far"></span>' : ''}</div>`;
    const ask = `<p class="ask">${esc(rd.name)}${q.course ? ` · ${esc(q.course)}` : ''} · ${esc(q.ask || '')}${q.again ? ' · once more' : ''}</p>`;
    const promptHtml = q.prompt_k
      ? `<h2 class="prompt" lang="${esc(q.plang || '')}">${esc(q.prompt_k)} <span class="yomi" lang="ja">${esc(q.prompt)}</span></h2>`
      : `<h2 class="prompt${q.long ? ' long' : ''}${q.big ? ' g-big' : ''}" lang="${esc(q.plang || '')}">${esc(q.prompt || '')}</h2>`;
    const sub = `${q.rom && q.kind === 'choose' ? `<p class="sub">${esc(q.rom)}</p>` : ''}${q.sub ? `<p class="sub">${esc(q.sub)}${q.sub_kana ? ` <span lang="ja">(${esc(q.sub_kana)})</span>` : ''}</p>` : ''}`;
    const typedBox = `<div class="typed"><input type="text" id="g-in" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" inputmode="${q.digits ? 'numeric' : 'text'}" aria-label="Your answer" enterkeyhint="done" lang="${esc(q.lang || '')}">
      ${(ACCENTS[q.lang] || []).length ? `<div class="accents">${ACCENTS[q.lang].map((a) => `<button type="button" data-acc="${esc(a)}" tabindex="-1" aria-label="Insert ${esc(a)}">${esc(a)}</button>`).join('')}</div>` : ''}</div>`;
    const typedFoot = '<div class="row"><button class="btn quiet" id="g-skip">Show the answer</button><button class="btn primary big grow" id="g-check">Check</button></div>';
    let body = ''; let foot = '';
    if (q.kind === 'type') { body = `${promptHtml}${sub}${typedBox}`; foot = typedFoot; }
    else if (q.kind === 'choose') {
      body = `${promptHtml}${sub}<div class="opts" role="group" aria-label="Options">${q.choices.map((c, i) => `<button class="opt" data-c="${i}" lang="${esc(q.clang || '')}"><kbd>${i + 1}</kbd><span>${esc(c)}</span></button>`).join('')}</div>`;
    } else if (q.kind === 'multi') {
      body = `${promptHtml}${sub}<p class="small dim">Choose ${num(q.pick)} (or press their numbers), then Enter checks.</p><div class="opts" role="group" aria-label="Options">${q.choices.map((c, i) => `<button class="opt" data-c="${i}" aria-pressed="false"><kbd>${i + 1}</kbd><span>${esc(c)}</span></button>`).join('')}</div>`;
      foot = '<button class="btn primary big" id="g-check" disabled>Check</button>';
    } else if (q.kind === 'order') {
      body = `${promptHtml}${sub}<p class="small dim">Choose the steps in order (or press their numbers). Choosing a step again takes it back out; Enter checks.</p><div class="opts g-order" role="group" aria-label="Steps">${q.steps.map((c, i) => `<button class="opt" data-c="${i}"><kbd>${i + 1}</kbd><span>${esc(c)}</span><em class="g-pos" aria-live="polite"></em></button>`).join('')}</div>`;
      foot = '<button class="btn primary big" id="g-check" disabled>Check</button>';
    } else {
      body = `<div class="g-flash" id="g-card"><p class="g-sent" lang="${esc(q.lang || '')}">${esc(q.text)}</p>${q.kana ? `<p class="g-kana" lang="${esc(q.lang || '')}">${esc(q.kana)}</p>` : ''}${q.rom ? `<p class="dim">${esc(q.rom)}</p>` : ''}${q.l1 ? `<p class="dim">${esc(q.l1)}</p>` : ''}
        <p class="small dim" id="g-count" aria-live="off"></p><div class="g-drain" id="g-drain" hidden><i></i></div></div>
        <div id="g-recall" hidden><p class="sub">${esc(q.l1 || '')}</p>${typedBox}</div>`;
      foot = `<div id="g-foot-show"><button class="btn primary big" id="g-hide">I have it: hide the sentence</button></div>
        <div id="g-foot-type" hidden><div class="row"><button class="btn quiet" id="g-look2">Look again</button><button class="btn quiet" id="g-skip">Show the answer</button><button class="btn primary big grow" id="g-check">Check</button></div></div>`;
    }
    view.innerHTML = `<div class="session g-round">${head}<div class="ex">${ask}${body}<div class="foot" id="g-foot">${foot}</div></div></div>`;
    $('#g-exit').onclick = leave;
    window.scrollTo(0, 0);

    // the clock: runs while a question is open, stands still while its answer is read
    stopTick();
    const live = () => spent + (locked ? 0 : performance.now() - t0) + misses * num(rd.miss_adds_ms);
    const paint = () => { const el = document.getElementById('g-clock'); if (!el) { stopTick(); return; } el.textContent = clock(live(), stillMotion()); };
    if (rd.timed) { paint(); ticker = setInterval(paint, stillMotion() ? 1000 : 100); }

    const verdict = (res, picked) => {
      const ok = !!res.correct;
      if (ok) right += 1; else misses += 1;
      view.querySelectorAll('.opt').forEach((o) => {
        const c = (q.choices || q.steps)[+o.dataset.c]; o.disabled = true;
        const isRight = res.expected_list ? res.expected_list.includes(c) : c === res.expected;
        const mine = Array.isArray(picked) ? picked.includes(c) : c === picked;
        if (q.kind === 'order') return;
        if (isRight) { o.classList.add('right'); o.insertAdjacentHTML('beforeend', '<em class="g-mark">Right answer</em>'); }
        else if (mine) { o.classList.add('wrong'); o.insertAdjacentHTML('beforeend', '<em class="g-mark">Your answer</em>'); }
      });
      const inp = $('#g-in'); if (inp) inp.disabled = true;
      const slip = { accent: 'Right. Mind the accents', tone: 'Right. Mind the tones', typo: 'Right, with a slip of the keys', close: 'Right. In full it is', slips: 'Right, with slips' }[res.flag];
      const title = ok ? (q.kind === 'flash' && !res.clean ? 'Right, after a second look' : slip || 'Right') : 'Not quite';
      const expected = res.expected_list && q.kind === 'order' ? `<ol class="g-steps">${res.expected_list.map((x) => `<li>${esc(x)}</li>`).join('')}</ol>`
        : `<div class="ans" lang="${esc(q.lang || q.clang || '')}">${res.expected_k ? `${esc(res.expected_k)} <span lang="ja" class="dim">${esc(res.expected)}</span>` : esc(res.expected)}</div>`;
      const mineTyped = !ok && typeof picked === 'string' && picked && !q.choices ? `<p class="small dim">You typed: ${esc(picked)}</p>` : '';
      const added = !ok && rd.timed && num(rd.miss_adds_ms) ? `<p class="small dim">${clock(num(rd.miss_adds_ms), true)} added to your time.</p>` : '';
      const back = res.added && res.added.length ? '<p class="small dim">It comes back once at the end of the round.</p>' : '';
      $('#g-foot').innerHTML = `<div class="verdict ${ok ? 'ok' : 'no'}" role="status"><div class="grow"><h3>${title}</h3>${expected}${mineTyped}${explainHtml(res, q)}${added}${back}</div></div>
        <button class="btn primary big" id="g-next">${res.finished ? 'See the result' : 'Continue'}</button>`;
      const b = $('#g-next'); b.focus();
      b.onclick = () => { if (res.finished && res.summary) { end(res.summary); return; } cur += 1; if (cur >= qs.length) { leave(); return; } draw(); };
      ctx.setKeys(null);
    };
    const send = async (val, allowEmpty) => {
      if (locked) return;
      if (!allowEmpty && (Array.isArray(val) ? !val.length : !String(val).trim())) return;
      const ms = Math.round(performance.now() - t0);
      locked = true; spent += ms; if (rd.timed) paint();
      const res = await api('/api/games/answer', { round: rd.round, n: q.n, answer: val, ms, looks });
      if (!res || res.ok === false) { toast((res && res.error) || 'That answer could not be checked.'); locked = false; spent -= ms; if (/expired/.test((res && res.error) || '')) leave(); return; }
      (res.added || []).forEach((a) => qs.push(a));
      verdict(res, val);
    };

    const wireTyped = () => {
      const inp = $('#g-in'); if (!inp) return;
      view.querySelectorAll('[data-acc]').forEach((b) => { b.onclick = () => { const at = inp.selectionStart ?? inp.value.length; inp.value = inp.value.slice(0, at) + b.dataset.acc + inp.value.slice(inp.selectionEnd ?? at); inp.focus(); inp.setSelectionRange(at + 1, at + 1); }; });
      inp.onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); send(inp.value); } };
      $('#g-check').onclick = () => send(inp.value);
      $('#g-skip').onclick = () => send('', true);
    };
    const digitKeys = (fn) => ctx.setKeys((e) => { const i = '123456789'.indexOf(e.key); const opts = view.querySelectorAll('.opt'); if (i >= 0 && i < opts.length && !opts[i].disabled) { e.preventDefault(); fn(opts[i]); } else if (e.key === 'Enter' && $('#g-check') && !$('#g-check').disabled) { e.preventDefault(); $('#g-check').click(); } });

    if (q.kind === 'type') { wireTyped(); $('#g-in').focus(); }
    else if (q.kind === 'choose') {
      const pick = (o) => send(q.choices[+o.dataset.c]);
      view.querySelectorAll('.opt').forEach((o) => { o.onclick = () => pick(o); });
      digitKeys(pick);
      const first = view.querySelector('.opt'); if (first) first.focus();
    } else if (q.kind === 'multi') {
      const chosen = new Set();
      const toggle = (o) => { const c = q.choices[+o.dataset.c]; if (chosen.has(c)) chosen.delete(c); else chosen.add(c); o.classList.toggle('picked', chosen.has(c)); o.setAttribute('aria-pressed', chosen.has(c) ? 'true' : 'false'); $('#g-check').disabled = chosen.size !== num(q.pick); };
      view.querySelectorAll('.opt').forEach((o) => { o.onclick = () => toggle(o); });
      $('#g-check').onclick = () => send([...chosen]);
      digitKeys(toggle);
      const first = view.querySelector('.opt'); if (first) first.focus();
    } else if (q.kind === 'order') {
      const seq = [];
      const repaint = () => { view.querySelectorAll('.opt').forEach((o) => { const at = seq.indexOf(q.steps[+o.dataset.c]); o.classList.toggle('picked', at >= 0); o.querySelector('.g-pos').textContent = at >= 0 ? `Step ${at + 1}` : ''; }); $('#g-check').disabled = seq.length !== q.steps.length; };
      const toggle = (o) => { const c = q.steps[+o.dataset.c]; const at = seq.indexOf(c); if (at >= 0) seq.splice(at, 1); else seq.push(c); repaint(); };
      view.querySelectorAll('.opt').forEach((o) => { o.onclick = () => toggle(o); });
      $('#g-check').onclick = () => send(seq.slice());
      digitKeys(toggle);
      const first = view.querySelector('.opt'); if (first) first.focus();
    } else {
      // Flash and type: the sentence shows, then hides; the answer box only exists once it is hidden.
      let hideAt = 0; let timer = null;
      const count = $('#g-count'); const drain = $('#g-drain');
      const hide = () => {
        if (timer) { clearInterval(timer); timer = null; }
        $('#g-card').hidden = true; $('#g-recall').hidden = false; $('#g-foot-show').hidden = true; $('#g-foot-type').hidden = false;
        $('#g-in').focus();
      };
      const show = () => {
        $('#g-card').hidden = false; $('#g-recall').hidden = true; $('#g-foot-show').hidden = false; $('#g-foot-type').hidden = true;
        const ms = num(q.show_ms);
        if (!ms) { count.textContent = 'It stays until you hide it.'; drain.hidden = true; $('#g-hide').focus(); return; }
        hideAt = performance.now() + ms;
        const tick = () => { if (!document.getElementById('g-count')) { clearInterval(timer); timer = null; return; } const left = hideAt - performance.now(); if (left <= 0) { hide(); return; } count.textContent = `Hides in ${Math.ceil(left / 1000)} s`; };
        tick(); timer = setInterval(tick, 200);
        if (!stillMotion()) { drain.hidden = false; const bar = drain.firstElementChild; bar.style.transition = 'none'; bar.style.width = '100%'; void bar.offsetWidth; bar.style.transition = `width ${ms}ms linear`; bar.style.width = '0%'; }
        $('#g-hide').focus();
      };
      wireTyped();
      $('#g-hide').onclick = hide;
      $('#g-look2').onclick = () => { looks += 1; show(); };
      show();
    }
  };
  draw();
}
