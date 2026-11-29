// Listen-first conversations (the Listening add-on; server side: listening.py).
// A conversation is heard before it is read: scene (and a guess at the words to come), first listen with
// nothing on the page but a marker per speaker, the gist questions, a second listen with the detail
// questions in view, the detail questions, then the transcript, "what made it hard?" and its follow-up.
// The server issues the questions, grades each first answer and schedules the one card; this file only
// plays and shows. Speech goes through voices.js (voices on this device only), one utterance per line.
// No voice for the language: the reading version (the text shown, the same questions, nothing scheduled).
// Every string goes through esc() before innerHTML; numbers through num().

import { hasSpeech, voiceFor, voicesKnown, onVoices, cast, speakLine, hush, langName, WINDOWS_HINT } from '/voices.js';

const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
const num = (v) => { const n = Number(v); return Number.isFinite(n) ? n : 0; };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const HARD = [['fast', 'It was too fast'], ['words', 'Words I didn’t know'], ['apart', 'I couldn’t pick the words apart'], ['thread', 'I lost the thread'], ['nothing', 'Nothing: it was fine']];

/** The message for a language with no voice here: what is missing and how to add it. */
export function noVoiceHtml(lang, language) {
  const name = language || langName(lang) || 'this language';
  return `<h2>Listening needs ${/^[aeiou]/i.test(name) ? 'an' : 'a'} ${esc(name)} voice on this device</h2>
    <p class="dim">Only voices installed on the device are used, so nothing you study is sent anywhere. This device has none for ${esc(name)}.</p>
    <ol class="ls-steps"><li>${esc(WINDOWS_HINT)}</li><li>On a Mac: System Settings → Accessibility → Spoken Content → System voice → Manage voices.</li>
    <li>Restart the browser, then come back: the conversations will be played to you.</li></ol>`;
}

/**
 * Run one conversation. ctx: {view, shell(html), api, toast, next(), tally(ok), audioOn(), questionHtml, bindQuestion,
 * setKeys(fn), session, practice, words(text, lang) -> tokens, lookup(word, lang, sentence, el), closeLookup()}.
 */
export function listenExercise(ex, ctx) {
  const { view, api } = ctx;
  const $ = (sel) => view.querySelector(sel);
  const lang = ex.lang;
  const qs = ex.questions || [];
  const gist = qs.filter((q) => q.stage === 'gist'), detail = qs.filter((q) => q.stage !== 'gist');
  const body = (extra) => ({ session: ctx.session, item: ex.item, ...extra });
  const st = { reading: !!ex.reading, text: ex.text || null, slow: 0, played: 0, answers: {}, result: null, opened: null,
    guess: new Set(), heard: null, stop: null, token: 0, tallied: false };
  ctx.setKeys(null);
  const show = (html) => { ctx.shell(html); window.scrollTo(0, 0); };      // each step starts at the top of the page
  const leave = () => { st.token += 1; if (st.stop) st.stop(); hush(); ctx.closeLookup(); };
  const head = (step) => `<p class="ask">${st.reading ? 'Reading version' : 'Listening'} · ${esc(step)}${st.reading ? ' <span class="tag">not counted as listening</span>' : ''}</p>`;
  const title = () => `<h2 class="ls-title">${esc(ex.title)}</h2>${ex.scene ? `<p class="ls-scene">${esc(ex.scene)}</p>` : ''}`;
  const rate = () => Math.max(0.5, num(ex.rate || 0.9) - 0.15 * st.slow);

  /* ---------- the player: one utterance per line, a pause between turns, the speaker's marker lit ---------- */
  const markers = () => `<div class="ls-cast" aria-hidden="true">${(ex.speakers || []).map((w, i) => `<span class="ls-who" data-who="${esc(w)}"><b>${esc(w)}</b><small>Speaker ${num(i + 1)}</small></span>`).join('')}</div>`;
  const playerHtml = (label) => `<div class="ls-player" id="ls-player">${markers()}
      <p class="ls-status dim small" id="ls-status" role="status" aria-live="polite">${esc(label || '')}</p>
      <div class="row ls-ctl"><button class="btn" id="ls-play">Play</button><button class="btn" id="ls-slow" aria-pressed="${st.slow > 0}">Slower</button>
        <span class="dim small" id="ls-rate"></span></div></div>`;
  const light = (i) => {
    const who = i == null ? null : ex.lines[i].who;
    view.querySelectorAll('.ls-who').forEach((el) => el.classList.toggle('on', el.dataset.who === who));
    view.querySelectorAll('.ls-line').forEach((el) => el.classList.toggle('now', i != null && num(el.dataset.line) === i));
    const s = $('#ls-status'); if (s && i != null) s.textContent = `Line ${i + 1} of ${ex.lines.length}`;
  };
  /** Play the lines (all, or ``only``) in order. Resolves 'end', 'stopped' or 'error'. */
  async function play({ only = null, pause = null } = {}) {
    if (st.stop) st.stop();
    const mine = (st.token += 1);
    const parts = cast(lang, ex.speakers);
    const idx = only || ex.lines.map((_, i) => i);
    let how = 'end';
    for (let k = 0; k < idx.length; k += 1) {
      const i = idx[k]; const ln = ex.lines[i];
      light(i);
      const [done, stop] = speakLine(ln.say, parts[ln.who], { rate: rate() });
      st.stop = stop;
      how = await done;
      if (mine !== st.token || !$('#ls-play')) return 'stopped';      // a newer play, or the page has moved on
      if (how !== 'end') break;
      if (k < idx.length - 1) await sleep(pause == null ? num(ex.pause) : pause);
      if (mine !== st.token) return 'stopped';
    }
    st.stop = null; light(null);
    return how;
  }
  function bindPlayer({ onEnd, auto = true, label = 'Play again' } = {}) {
    const btn = $('#ls-play'), slow = $('#ls-slow'), status = $('#ls-status'), rt = $('#ls-rate');
    const paint = () => { slow.setAttribute('aria-pressed', String(st.slow > 0)); slow.classList.toggle('on', st.slow > 0); rt.textContent = st.slow ? 'Slower voice' : ''; };
    const run = async () => {
      btn.textContent = 'Stop'; btn.dataset.playing = '1';
      const how = await play();
      if (!btn.isConnected) return;
      btn.textContent = label; delete btn.dataset.playing;
      if (how === 'end') { st.played += 1; status.textContent = 'That was the whole conversation. Replays are free.'; if (onEnd) onEnd(); }
      else if (how === 'error') voiceFailed();
      else status.textContent = 'Stopped.';
    };
    btn.onclick = () => { if (btn.dataset.playing) { st.token += 1; if (st.stop) st.stop(); btn.textContent = label; delete btn.dataset.playing; status.textContent = 'Stopped.'; light(null); } else run(); };
    slow.onclick = () => { st.slow = st.slow ? 0 : 1; paint(); if (btn.dataset.playing) run(); };
    paint();
    if (auto) run();
  }
  function voiceFailed() {
    leave();
    show(`${head('the voice stopped')}<div class="introcard">${title()}
      <p>The voice on this device stopped part of the way through, so the conversation cannot be played right now.</p>
      <p class="dim small">You can try again, or read it instead. Read, it does not count as listening: it will be played to you another day.</p></div>
      <div class="foot"><div class="row"><button class="btn grow" id="ls-read">Read it instead</button><button class="btn primary grow" id="ls-retry">Try again</button></div></div>`);
    $('#ls-retry').onclick = () => (st.played ? second() : first());
    $('#ls-read').onclick = toReading;
  }
  async function toReading() {
    const r = await api('/api/listen/read', body());
    if (r.ok === false) { ctx.toast(r.error); return; }
    st.reading = true; st.text = r.text;
    readingStage();
  }

  /* ---------- 0: is there a voice? ---------- */
  function start() {
    if (st.reading) return readingStage();
    if (!ctx.audioOn() && hasSpeech()) return noSound();
    if (!hasSpeech() || (voicesKnown() && !voiceFor(lang))) return noVoice();
    if (!voicesKnown()) {
      show(`${head('checking this device’s voices')}<p class="loading">One moment…</p>`);
      const off = onVoices(() => { off(); start(); });
      return null;
    }
    return scene();
  }
  function noVoice() {
    show(`${head('no voice')}<div class="introcard ls-novoice">${noVoiceHtml(lang, ex.language)}
      <p class="dim small">Until then you can read this conversation and answer the same questions. Read, it is not counted as understood by ear: it will still be played to you the first time a voice is there.</p></div>
      <div class="foot"><div class="row"><button class="btn grow" id="ls-skip">Skip it for now</button><button class="btn primary grow" id="ls-read">Read it instead</button></div></div>`);
    $('#ls-read').onclick = toReading; $('#ls-skip').onclick = () => { leave(); ctx.next(); };
  }
  function noSound() {
    show(`${head('sound is off')}<div class="introcard"><h2>Sound is switched off</h2>
      <p class="dim">This is a conversation to listen to. Sound is switched off in Settings, so it cannot be played.</p></div>
      <div class="foot"><div class="row"><button class="btn grow" id="ls-skip">Skip it for now</button><button class="btn grow" id="ls-read">Read it instead</button><button class="btn primary grow" id="ls-on">Play it anyway</button></div></div>`);
    $('#ls-read').onclick = toReading; $('#ls-skip').onclick = () => { leave(); ctx.next(); };
    $('#ls-on').onclick = () => ((voicesKnown() && !voiceFor(lang)) ? noVoice() : scene());
  }

  /* ---------- 1: the scene, and a guess ---------- */
  function scene() {
    const p = ex.predict;
    show(`${head('before you listen')}
      <div class="introcard"><span class="newtag">${ex.first ? 'A new conversation to hear' : 'A conversation you have heard, again'}</span>${title()}
      ${p ? `<div class="ls-predict"><p><b>${esc(p.q)}</b> <span class="dim small">A guess, not marked. You find out after the first listen.</span></p>
        <div class="bank">${p.options.map((o, i) => `<button type="button" class="tile ls-guess" data-g="${i}" aria-pressed="false" lang="${esc(lang)}">${esc(o)}${p.options_rom ? `<small class="trom">${esc(p.options_rom[i])}</small>` : ''}</button>`).join('')}</div></div>` : ''}
      <p class="dim small ls-how">You will hear it with nothing on the page: listen for who is speaking and what it is about. Then two short rounds of questions, with a second listen in between. The text comes last.</p></div>
      <div class="foot"><button class="btn primary big" id="ls-go">Start listening</button></div>`);
    view.querySelectorAll('.ls-guess').forEach((b) => { b.onclick = () => { const i = num(b.dataset.g); if (st.guess.has(i)) st.guess.delete(i); else st.guess.add(i); b.classList.toggle('on', st.guess.has(i)); b.setAttribute('aria-pressed', String(st.guess.has(i))); }; });
    $('#ls-go').onclick = first; $('#ls-go').focus();
  }

  /* ---------- 2: first listen, nothing shown ---------- */
  const giveUp = '<p class="ls-giveup"><button type="button" class="linkish small" id="ls-open">Show me the text now</button> <span class="dim small">The result is then Hard at best.</span></p>';
  function bindGiveUp() { const b = $('#ls-open'); if (b) b.onclick = async () => { if (await reveal()) { st.early = true; ask(nextUnanswered()); } }; }
  const nextUnanswered = () => qs.find((q) => !(q.n in st.answers)) || null;
  function first() {
    show(`${head('first listen')}<div class="ls-stage">${title()}
      <p class="dim small">Nothing to read yet. The marker shows who is speaking.</p>${playerHtml('')}</div>
      <div class="foot"><button class="btn primary big" id="ls-next" disabled>Answer two questions</button>${giveUp}</div>`);
    const nx = $('#ls-next');
    nx.textContent = gist.length === 1 ? 'Answer one question' : `Answer ${gist.length} questions`;
    nx.onclick = async () => { leave(); if (ex.predict && st.heard == null) { const r = await api('/api/listen/heard', body()); st.heard = r.ok === false ? [] : r.heard; } ask(gist[0] || detail[0]); };
    bindGiveUp();
    bindPlayer({ onEnd: () => { nx.disabled = false; nx.focus(); } });
  }

  /* ---------- 3 and 5: a question ---------- */
  function predictionHtml() {
    const p = ex.predict; if (!p || st.heard == null || st.predShown) return '';
    st.predShown = true;
    const heard = new Set(st.heard);
    return `<div class="ls-heard panel"><p class="small"><b>Your guess.</b> These came up: ${p.options.filter((o) => heard.has(o)).map((o) => `<span lang="${esc(lang)}" class="${st.guess.has(p.options.indexOf(o)) ? 'hit' : ''}">${esc(o)}</span>`).join(', ')}.
      ${[...st.guess].some((i) => !heard.has(p.options[i])) ? ` Not said: ${[...st.guess].filter((i) => !heard.has(p.options[i])).map((i) => `<span lang="${esc(lang)}">${esc(p.options[i])}</span>`).join(', ')}.` : ''}
      <span class="dim">${st.guess.size ? `You expected ${[...st.guess].filter((i) => heard.has(p.options[i])).length} of the ${heard.size}.` : 'You made no guess.'}</span></p></div>`;
  }
  const textHtml = (lines, { marks = null, english = false } = {}) => `<div class="ls-text" id="ls-text">${lines.map((l, i) => {
    const tied = marks ? marks.filter((m) => (m.lines || []).includes(i)) : [];
    const wrong = tied.filter((m) => !m.correct);
    return `<div class="ls-line ${wrong.length ? 'miss' : ''}" data-line="${i}"><span class="ls-name">${esc(l.name || l.who)}</span>
      <div class="ls-said"><div class="l2" lang="${esc(lang)}" data-l2="${i}">${esc(l.l2_k || l.l2)}</div>${l.l2_k ? `<div class="yomi" lang="ja">${esc(l.l2)}</div>` : ''}${l.rom ? `<div class="rom">${esc(l.rom)}</div>` : ''}
      ${english ? `<div class="l1" data-l1="${i}" hidden>${esc(l.l1 || '')}</div>` : ''}
      ${wrong.map((m) => `<p class="ls-point small">This line answers “${esc(m.q)}”</p>`).join('')}</div>
      ${english ? `<button type="button" class="linkish small ls-en" data-en="${i}" aria-expanded="false">English</button>` : ''}</div>`;
  }).join('')}</div>`;
  function ask(q) {
    if (!q) return finish();
    const stage = q.stage === 'gist' ? 'what is it about?' : 'the details';
    const of = `${qs.indexOf(q) + 1} of ${qs.length}`;
    const opts = q.kind === 'order' ? ctx.questionHtml({ mode: 'order', steps: q.steps, prompt: '' }, null, 'ls')
      : `<div class="opts">${q.options.map((c, i) => `<button class="opt" data-i="${i}"><kbd>${i + 1}</kbd><span>${esc(c)}</span></button>`).join('')}</div>`;
    show(`${head(stage)}${predictionHtml()}
      ${st.reading && !st.opened ? `<details class="ls-reread" open><summary>The conversation</summary>${textHtml(st.text || [])}</details>` : ''}
      ${st.opened ? `<details class="ls-reread"><summary>The text (open)</summary>${textHtml(st.opened.lines)}</details>` : ''}
      <p class="ls-qn dim small">Question ${esc(of)}${q.kind === 'tfn' ? ' · true, false, or not said?' : ''}</p>
      <div class="prompt ls-q">${esc(q.q)}</div>${opts}
      <div class="foot" id="s-foot">${q.kind === 'order' ? '<button class="btn primary big" id="s-check">Check</button>' : ''}${st.reading || st.opened ? '' : giveUp}</div>`);
    bindGiveUp();
    let locked = false;
    const submit = async (given, btn) => {
      if (locked) return; locked = true;
      // Nothing can be pressed again while the answer is on its way to the server.
      const held = [...view.querySelectorAll('.opt'), $('#s-check')].filter(Boolean);
      held.forEach((o) => { o.disabled = true; });
      const res = await api('/api/listen/answer', body({ n: q.n, answer: given }));
      if (res.ok === false) { locked = false; held.forEach((o) => { o.disabled = false; }); ctx.toast(res.error); return; }
      st.answers[q.n] = !!res.correct;
      if (res.result) st.result = res.result;
      view.querySelectorAll('.opt').forEach((o) => {
        o.disabled = true; const text = o.querySelector('span').textContent;
        if (q.kind === 'order') { const want = res.expected || []; const ok = want.indexOf(text) === given.indexOf(text); o.classList.remove('picked'); o.classList.add(ok ? 'right' : 'wrong'); o.querySelector('kbd').textContent = want.indexOf(text) + 1; }
        else if (text === res.expected) { o.classList.add('right'); o.insertAdjacentHTML('beforeend', '<em class="mk">Right answer</em>'); }
        else if (o === btn) { o.classList.add('wrong'); o.insertAdjacentHTML('beforeend', '<em class="mk">Your answer</em>'); }
      });
      const after = nextStep(q);
      $('#s-foot').innerHTML = `<div class="verdict ${res.correct ? 'ok' : 'no'}" role="status"><div class="grow"><h3>${res.correct ? 'Correct' : 'Not quite'}</h3>
        ${!res.correct && q.kind !== 'order' ? `<div class="ans">${esc(res.expected)}</div>` : ''}
        ${res.why ? `<p>${esc(res.why)}</p>` : `<p class="dim small">${res.correct ? '' : 'The line that answers it is shown with the text, at the end.'}</p>`}</div></div>
        <button class="btn primary big" id="s-next">${esc(after.label)}</button>`;
      const b = $('#s-next'); b.onclick = after.go; b.focus(); ctx.setKeys(null);
    };
    if (q.kind === 'order') {
      const read = ctx.bindQuestion({ mode: 'order', steps: q.steps }, null, () => {});
      $('#s-check').onclick = () => { const given = read(); if (!given || given.length !== q.steps.length) { ctx.toast('Place every step first.'); return; } submit(given, null); };
    } else {
      view.querySelectorAll('.opt').forEach((o) => { o.onclick = () => submit(q.options[num(o.dataset.i)], o); });
      ctx.setKeys((e) => { if (!locked && /^[1-4]$/.test(e.key)) { const o = view.querySelector(`.opt[data-i="${num(e.key) - 1}"]`); if (o) o.click(); } });
    }
  }
  function nextStep(q) {
    const rest = qs.filter((x) => !(x.n in st.answers));
    if (!rest.length) return { label: st.reading ? 'See the English and the answers' : 'See the text', go: finish };
    const moreGist = rest.find((x) => x.stage === 'gist');
    if (q.stage === 'gist' && !moreGist && !st.reading && !st.opened && !st.secondDone) return { label: 'Listen again, for the details', go: second };
    return { label: 'Next question', go: () => ask(moreGist || rest[0]) };
  }

  /* ---------- 4: second listen, the detail questions in view ---------- */
  function second() {
    st.secondDone = true;
    show(`${head('second listen')}<div class="ls-stage">${title()}
      <p class="dim small">Read the questions first. Then listen again for these details.</p>
      <ol class="ls-ahead">${detail.map((q) => `<li>${esc(q.q)}${q.kind === 'tfn' ? ' <span class="dim small">(true, false, or not said)</span>' : q.kind === 'order' ? ` <span class="dim small">(${q.steps.map(esc).join(' · ')})</span>` : ''}</li>`).join('')}</ol>
      ${playerHtml('Press Play when you have read the questions.')}</div>
      <div class="foot"><button class="btn primary big" id="ls-next">Answer the questions</button>${giveUp}</div>`);
    $('#ls-next').onclick = () => { leave(); ask(detail.find((q) => !(q.n in st.answers)) || nextUnanswered()); };
    bindGiveUp();
    bindPlayer({ auto: false, label: 'Play again' });
    $('#ls-play').focus();
  }

  /* ---------- the reading version: the text from the start ---------- */
  function readingStage() {
    show(`${head('read it')}<div class="introcard"><span class="newtag">To read, not to hear</span>${title()}
      ${textHtml(st.text || [])}
      <p class="dim small ls-how">The same questions follow. This is practice: the conversation is still played to you, for the first time, once a voice is there.</p></div>
      <div class="foot"><button class="btn primary big" id="ls-go">Answer the questions</button></div>`);
    $('#ls-go').onclick = () => ask(nextUnanswered()); $('#ls-go').focus();
  }

  /* ---------- 6: the transcript ---------- */
  async function reveal() {
    if (st.opened) return true;
    const r = await api('/api/listen/reveal', body());
    if (r.ok === false) { ctx.toast(r.error); return false; }
    leave();
    st.opened = r; return true;
  }
  async function finish() {
    leave();
    if (st.opened) { st.opened = null; }                 // read again: the marks of every answer are wanted now
    if (!(await reveal())) return;
    const r = st.opened; const res = st.result || {};
    if (!st.tallied) { st.tallied = true; ctx.tally(res.grade !== 'again'); }
    const right = num(res.asked) - num(res.wrong);
    const when = res.scheduled ? (num(res.next_days) <= 0 ? 'It comes back later today, with other questions.' : `You hear it again in ${num(res.next_days)} day${num(res.next_days) === 1 ? '' : 's'}, with other questions.`)
      : (res.reading ? 'Read, not heard: nothing is scheduled. It will be played to you once a voice is there.' : 'Practice: its schedule does not change.');
    const verdict = res.grade === 'good' ? 'You followed it' : res.grade === 'hard' ? (res.early && !num(res.wrong) ? 'Right, with the text open' : 'Nearly all of it') : 'This one needs another hearing';
    const marks = r.marks || [];
    show(`${head('the text')}
      <div class="ls-cols"><div class="ls-main">
      <div class="verdict ${res.grade === 'again' ? 'no' : 'ok'} ls-result" role="status"><h3>${esc(verdict)}</h3>
        <p>${num(right)} of ${num(res.asked)} right${res.early ? ', and the text was opened before the last answer' : ''}. <span class="dim">${esc(when)}</span></p></div>
      <div class="ls-open">${title()}
        <div class="row ls-ctl">${st.reading || !voiceFor(lang) || !ctx.audioOn() ? '' : '<button class="btn" id="ls-play">Play it with the text</button><button class="btn" id="ls-slow" aria-pressed="false">Slower</button>'}
          <button class="btn" id="ls-allen" aria-pressed="false">English for every line</button><span class="dim small" id="ls-rate"></span></div>
        <p class="dim small" id="ls-status" role="status" aria-live="polite">Tap any word to look it up or save it to My words.</p>
        ${textHtml(r.lines, { marks, english: true })}</div></div>
      <div class="ls-side">${cardSlot}
      <section class="ls-marks"><h3>Your answers</h3><ol>${marks.map((m) => `<li class="${m.correct ? 'ok' : 'no'}"><p><span class="tag ${m.correct ? 'good' : 'bad'}">${m.correct ? 'Right' : 'Wrong'}</span> ${esc(m.q)}</p>
        <p class="small"><b>${esc(Array.isArray(m.expected) ? m.expected.join(' → ') : m.expected)}</b>. ${esc(m.why)} <button type="button" class="linkish small" data-show="${(m.lines || []).map(num).join(',')}">Show the line${(m.lines || []).length === 1 ? '' : 's'}</button></p></li>`).join('')}</ol></section></div></div>
      <div class="foot"><button class="btn primary big" id="ls-next">Continue</button></div>`);
    view.querySelectorAll('[data-en]').forEach((b) => { b.onclick = () => { const el = view.querySelector(`[data-l1="${num(b.dataset.en)}"]`); el.hidden = !el.hidden; b.setAttribute('aria-expanded', String(!el.hidden)); }; });
    const all = $('#ls-allen');
    all.onclick = () => { const on = all.getAttribute('aria-pressed') !== 'true'; all.setAttribute('aria-pressed', String(on)); all.classList.toggle('on', on); view.querySelectorAll('[data-l1]').forEach((el) => { el.hidden = !on; }); view.querySelectorAll('[data-en]').forEach((b) => b.setAttribute('aria-expanded', String(on))); };
    view.querySelectorAll('[data-show]').forEach((b) => { b.onclick = () => {
      const want = b.dataset.show.split(',').map(num);
      view.querySelectorAll('.ls-line').forEach((el) => el.classList.toggle('shown', want.includes(num(el.dataset.line))));
      const el = view.querySelector(`.ls-line[data-line="${want[0]}"]`); if (el) el.scrollIntoView({ block: 'center', behavior: 'auto' });
    }; });
    if ($('#ls-play')) bindPlayer({ auto: false, label: 'Play it with the text' });
    wordsIn(r.lines);
    $('#ls-next').onclick = () => { leave(); if (st.reading) ctx.next(); else whatWasHard(); };
  }
  // each word of the transcript opens the reader's lookup card (meanings, "Save word" to My words)
  // Where the card opens: on a wide screen in the column beside the text (a hint holds the place until a word is
  // tapped), so the text never moves and is never covered; on a narrow one the card is a sheet at the bottom.
  const cardSlot = `<p class="ls-hint dim small">Tap a word in the text: its meaning and a way to save it appear here, beside the text.</p>
        <aside id="lk" class="lookup" aria-live="polite" hidden></aside>`;
  async function wordsIn(lines) {
    for (let i = 0; i < lines.length; i += 1) {
      const el = view.querySelector(`[data-l2="${i}"]`); if (!el) return;
      const text = lines[i].l2_k || lines[i].l2;
      let toks = null;
      try { toks = await ctx.words(text, lang); } catch (_) { toks = null; }
      if (!toks || !el.isConnected) continue;
      let at = 0;
      const who = new Set(lines.flatMap((l) => String(l.name || '').split(/\s+/)));      // a speaker's name is not a word to look up
      el.innerHTML = toks.map((t) => { const s = String(t.t); const o = at; at += s.length; return t.k && !who.has(s) ? `<span class="w" data-o="${o}">${esc(s)}</span>` : esc(s); }).join('');
      el.querySelectorAll('.w').forEach((w) => { w.onclick = () => {
        const o = num(w.dataset.o); const word = w.textContent;
        ctx.lookup(word, lang, lines[i].l2, { pre: text.slice(Math.max(0, o - 6), o), post: text.slice(o + word.length, o + word.length + 6) }, w);
      }; });
    }
  }

  /* ---------- 7: what made it hard, and the follow-up ---------- */
  function whatWasHard() {
    show(`${head('one last thing')}<div class="ls-stage"><h2 class="ls-title">What made it hard?</h2>
      <p class="dim">One tap. It chooses what comes next, and how the next conversation is played.</p>
      <div class="opts ls-hard">${HARD.map(([k, label]) => `<button class="opt" data-hard="${k}"><span>${esc(label)}</span></button>`).join('')}</div></div>
      <div class="foot" id="s-foot"></div>`);
    view.querySelectorAll('[data-hard]').forEach((b) => { b.onclick = async () => {
      const r = await api('/api/listen/hard', body({ what: b.dataset.hard }));
      if (r.ok === false) { ctx.toast(r.error); return; }
      if (r.follow === 'none') return ctx.next();
      if (r.follow === 'dictation') return dictation(r.dictation || []);
      if (r.follow === 'pauses') return pauses();
      if (r.follow === 'lookup') return lookupWords();
      return followNote('The next conversation is played a step slower', 'Slower is easier to follow, and the voice keeps its shape better with pauses than at a crawl. Say “Nothing: it was fine” after one that goes well and the speed comes back up.');
    }; });
  }
  function followNote(h, p) {
    show(`${head('noted')}<div class="introcard"><h2>${esc(h)}</h2><p class="dim">${esc(p)}</p></div>
      <div class="foot"><button class="btn primary big" id="ls-next">Continue</button></div>`);
    $('#ls-next').onclick = () => { leave(); ctx.next(); }; $('#ls-next').focus();
  }
  function lookupWords() {
    const r = st.opened;
    show(`${head('the words')}<div class="ls-cols"><div class="ls-main"><div class="ls-open"><h2 class="ls-title">Tap the words you did not know</h2>
      <p class="dim small" id="ls-status">Each one opens with its meanings. “Save word” puts it in My words, and it will be taught to you.</p>
      ${textHtml(r.lines, { english: true })}</div></div><div class="ls-side">${cardSlot}</div></div>
      <div class="foot"><button class="btn primary big" id="ls-next">Continue</button></div>`);
    view.querySelectorAll('[data-en]').forEach((b) => { b.onclick = () => { const el = view.querySelector(`[data-l1="${num(b.dataset.en)}"]`); el.hidden = !el.hidden; }; });
    wordsIn(r.lines);
    $('#ls-next').onclick = () => { leave(); ctx.next(); };
  }
  function pauses() {
    const r = st.opened;
    show(`${head('once more, with pauses')}<div class="ls-open"><h2 class="ls-title">One line at a time</h2>
      <p class="dim small" id="ls-status" role="status">A long pause after every line. Follow the text as it is said.</p>
      <div class="row ls-ctl"><button class="btn" id="ls-play">Play with pauses</button><button class="btn" id="ls-slow" aria-pressed="false">Slower</button><span class="dim small" id="ls-rate"></span></div>
      ${textHtml(r.lines, { english: true })}</div>
      <div class="foot"><button class="btn primary big" id="ls-next">Continue</button></div>`);
    view.querySelectorAll('[data-en]').forEach((b) => { b.onclick = () => { const el = view.querySelector(`[data-l1="${num(b.dataset.en)}"]`); el.hidden = !el.hidden; }; });
    const btn = $('#ls-play'); const slow = $('#ls-slow');
    const run = async () => {
      btn.textContent = 'Stop'; btn.dataset.playing = '1';
      const how = await play({ pause: 1800 });
      if (!btn.isConnected) return;
      btn.textContent = 'Play with pauses'; delete btn.dataset.playing;
      if (how === 'error') ctx.toast('The voice stopped. The text is still here to read.');
    };
    btn.onclick = () => { if (btn.dataset.playing) { st.token += 1; if (st.stop) st.stop(); btn.textContent = 'Play with pauses'; delete btn.dataset.playing; light(null); } else run(); };
    slow.onclick = () => { st.slow = st.slow ? 0 : 1; slow.setAttribute('aria-pressed', String(st.slow > 0)); slow.classList.toggle('on', st.slow > 0); };
    $('#ls-next').onclick = () => { leave(); ctx.next(); };
    run();
  }
  function dictation(list) {
    let k = 0;
    const one = () => {
      const d = list[k]; if (!d) return ctx.next();
      const ln = ex.lines[d.line];
      const sayIt = async () => { const parts = cast(lang, ex.speakers); st.token += 1; if (st.stop) st.stop(); const [done, stop] = speakLine(ln.say, parts[ln.who], { rate: rate() }); st.stop = stop; const how = await done; if (how === 'error') ctx.toast('The voice stopped.'); };
      show(`${head(`hear it, type it (${k + 1} of ${list.length})`)}<div class="ls-stage"><h2 class="ls-title">Type the line you hear</h2>
        <p class="dim small">One line of the conversation, as often as you like. ${/^(zh|ja|ko)/.test(lang) ? 'You can type it in the script or in its romanisation.' : 'Spelling counts; capitals and punctuation do not.'} Practice only.</p>
        <div class="row ls-ctl"><button class="btn" id="ls-say">Play the line</button><button class="btn" id="ls-slow" aria-pressed="${st.slow > 0}">Slower</button></div>
        <div class="typed"><input type="text" id="s-in" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" lang="${esc(lang)}" aria-label="What you heard" enterkeyhint="done"></div></div>
        <div class="foot" id="s-foot"><div class="row"><button class="btn grow" id="ls-skip">Skip</button><button class="btn primary big grow" id="s-check">Check</button></div></div>`);
      const inp = $('#s-in'); inp.focus();
      $('#ls-say').onclick = sayIt;
      $('#ls-slow').onclick = () => { st.slow = st.slow ? 0 : 1; $('#ls-slow').setAttribute('aria-pressed', String(st.slow > 0)); $('#ls-slow').classList.toggle('on', st.slow > 0); sayIt(); };
      $('#ls-skip').onclick = () => { leave(); k += 1; one(); };
      const check = async () => {
        if (!inp.value.trim()) { inp.focus(); return; }
        const res = await api('/api/listen/dictation', body({ n: d.line, answer: inp.value }));
        if (res.ok === false) { ctx.toast(res.error); return; }
        inp.disabled = true;
        $('#s-foot').innerHTML = `<div class="verdict ${res.correct ? 'ok' : 'no'}" role="status"><div class="grow"><h3>${res.correct ? (res.flag ? 'Right, with a small slip' : 'Correct') : 'Not quite'}</h3>
          <div class="ans" lang="${esc(lang)}">${esc(res.l2_k || res.l2)}</div>${res.l2_k ? `<div class="yomi" lang="ja">${esc(res.l2)}</div>` : ''}${res.rom ? `<div class="rom">${esc(res.rom)}</div>` : ''}
          <p class="dim">${esc(res.l1 || '')}</p></div></div><button class="btn primary big" id="s-next">${k + 1 < list.length ? 'Next line' : 'Continue'}</button>`;
        const b = $('#s-next'); b.onclick = () => { leave(); k += 1; one(); }; b.focus();
      };
      $('#s-check').onclick = check;
      inp.onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); const c = $('#s-check'); if (c) c.click(); } };
      sayIt();
    };
    one();
  }

  start();
  return leave;
}
