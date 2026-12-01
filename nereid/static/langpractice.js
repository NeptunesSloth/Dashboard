// Language practice (server: lang_practice.py). Two kinds, both practice only: nothing here is scheduled, counted or
// marked as a mistake.
//
// Put it back: a conversation the learner has studied, one line at a time in English, typed back into the language.
// The server grades each line (the app's typed-line grading) and says "the same as the original" or "different from
// the original", never "wrong"; the original is shown beside what was typed, word by word. After a different one the
// learner may say "Mine means the same": their own judgement (the app cannot check meaning). Requests: the list
// (GET /api/putback), a start, one answer per line, and "Mine means the same" when pressed.
//
// Review by ear: items known well, the cue spoken, a silence about as long as the answer takes to say (gapFor, the
// rule of "Say it with them" in listening.js), then the answer spoken. The page asks the server once for the list
// (POST /api/ear/run) and then for nothing: the "Had it" / "Not yet" keys only build the list shown at the end.
// Speech goes through voices.js alone (voices on this device only); nothing listens.
// Every string goes through esc() before innerHTML; numbers through num().

import { hasSpeech, voiceFor, voicesKnown, onVoices, speakLine, hush, langName, WINDOWS_HINT, viewNow, here, whenLeft } from '/voices.js';
import { gapFor } from '/listening.js';

// (no macrons for Japanese: rōmaji is typed as the kana are written, gakkou, and a macron would not be accepted)
const ACCENTS = { fr: 'é è ê à ç ù â î ô û ë ï œ'.split(' '), es: 'á é í ó ú ñ ü ¿ ¡'.split(' '),
  zh: 'ā á ǎ à ē é ě è ī í ǐ ì ō ó ǒ ò ū ú ǔ ù ǖ ǘ ǚ ǜ'.split(' ') };
const SIZES = [10, 20, 40];
const PREFS_KEY = 'nereid.langpractice';
const prefs = () => { try { const p = JSON.parse(localStorage.getItem(PREFS_KEY) || '{}'); return p && typeof p === 'object' ? p : {}; } catch (_) { return {}; } };
const savePrefs = (patch) => { try { localStorage.setItem(PREFS_KEY, JSON.stringify({ ...prefs(), ...patch })); } catch (_) { /* the choice lasts for this visit */ } };
const stillMotion = () => !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
const I = (d) => `<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;
const ICONS = {
  putback: I('<rect x="3" y="4.5" width="18" height="15" rx="5" fill="currentColor" stroke="none" opacity=".2"/><path d="M7 9h10M7 13h6"/><path d="M15.5 16.5h-6l2-2M9.5 16.5l2 2"/>'),
  ear: I('<path d="M7 9a5 5 0 0 1 10 0c0 3-3 4-3 7a3 3 0 0 1-5.5 1.5" fill="currentColor" stroke="none" opacity=".2"/><path d="M7 9a5 5 0 0 1 10 0c0 3-3 4-3 7a3 3 0 0 1-5.5 1.5"/><path d="M10 9.5a2 2 0 0 1 4 0"/><path d="M19.5 7.5c.8 1.2 1 3 .3 4.5"/>'),
};

/** When a run by ear can be made, and what is spoken or shown: the word in the language must be spoken (else no
 *  run); the English meaning is spoken when there is a local English voice, else shown as text after the silence
 *  (or, as the cue, before it). ``dir``: 'say' (the meaning, then the word: the default) or 'hear'. */
export function earPlan(dir, l2Voice, enVoice) {
  if (!l2Voice) return { ok: false, cue: '', answer: '', shown: false };
  const meaning = enVoice ? 'speak' : 'show';
  return dir === 'hear' ? { ok: true, cue: 'speak', answer: meaning, shown: !enVoice } : { ok: true, cue: meaning, answer: 'speak', shown: !enVoice };
}

/** About how long ``text`` takes to say, in ms, at ``rate``: syllables per second differ by script. */
export function saidMs(text, lang, rate = 0.9) {
  const chars = [...String(text || '')].filter((c) => /[\p{L}\p{N}]/u.test(c)).length;
  const per = { zh: 260, ja: 140, ko: 190 }[lang] || 75;
  return Math.round(chars * per / Math.max(0.4, rate)) + 300;
}

/** The silence after a cue, in ms: gapFor (listening.js) of how long the answer takes to say, and never less than
 *  a real chance to recall it: 3 s when the answer is to be said aloud in the language ('say'), 2.5 s when it is
 *  the meaning to think of ('hear'), plus a second to find the words before saying them. Slower lengthens it all. */
export const EAR_FLOOR = { say: 3000, hear: 2500 };
export function earGap(answer, lang, dir, rate = 0.9) {
  const slow = 0.9 / Math.max(0.4, rate);
  const said = gapFor(saidMs(answer, lang, rate)) + (dir === 'say' ? 1000 : 0);
  return Math.round(Math.min(15000 * slow, Math.max((EAR_FLOOR[dir] || EAR_FLOOR.say) * slow, said)));
}

const lastLine = (last, num) => {
  if (!last) return 'Not put back yet.';
  const d = num(last.days);
  const when = d === 0 ? 'today' : d === 1 ? 'yesterday' : `${d} days ago`;
  const more = num(last.mine) ? `, ${num(last.mine)} more you judged to mean the same` : '';
  return `Put back ${when}: ${num(last.same)} of ${num(last.n)} line${num(last.n) === 1 ? '' : 's'} the same as the original${more}.`;
};
const whenLine = (last, num) => { const d = num(last.days); return `put back ${d === 0 ? 'today' : d === 1 ? 'yesterday' : `${d} days ago`}`; };
const into = (language) => (language ? `Put it back into ${language}` : 'Put it back');

/* ============================== the hooks main.js calls ============================== */

/** /play?putback=<conversation id>: start that conversation at once (true), else false. */
export async function playStart(params, ctx) {
  const id = params && params.get('putback');
  if (!id) return false;
  const from = String(params.get('from') || '');
  await putBack(id, { ...ctx, back: from.startsWith('/library') ? from : '/play' });
  return true;
}

/** The two entries on Play, under the games. */
export async function playPanels(ctx) {
  const { api, esc, num, view } = ctx;
  const host = view.querySelector('.play'); if (!host) return;
  const [pb, ear] = await Promise.all([api('/api/putback'), api('/api/ear')]);
  if (!host.isConnected) return;
  const box = document.createElement('div'); box.className = 'lp-play';
  host.appendChild(box);            // after the games and their note (what is held back from the games today)
  const p = prefs();
  const convs = (pb && pb.items) || [];
  const langs = (pb && pb.languages) || [];
  const one = langs.length === 1 ? langs[0].language : '';
  const pbCtl = convs.length
    ? `<label class="g-field"><span>Conversation (the one put back longest ago first)</span><select id="lp-conv">${convs.map((c) => `<option value="${esc(c.id)}">${esc(c.title)}${one ? '' : ` (${esc(c.language)})`} · ${esc(c.last ? whenLine(c.last, num) : 'not put back yet')}</option>`).join('')}</select></label>
       <button class="btn primary" id="lp-go">Begin</button>`
    : '<button class="btn" disabled aria-describedby="why-putback">Nothing to put back yet</button>';
  const pbText = convs.length ? `${num(convs.length)} ${convs.length === 1 ? 'conversation' : 'conversations'} you have studied. You see each line in English, with the lines before it as you heard them, and type the original.`
    : 'This draws on conversations you have studied: a conversation you have rehearsed, or a listening conversation you have understood. None is free to practise now (one due today waits for its review).';
  const earLangs = ((ear && ear.languages) || []).filter((l) => num(l.n) > 0);
  const chosen = earLangs.find((l) => l.lang === p.earLang) || earLangs[0];
  box.innerHTML = `<h2 class="sec">Language practice</h2>
    <section class="panel game lp" aria-labelledby="gh-putback"><span class="g-ico">${ICONS.putback}</span>
      <div class="g-text"><h2 id="gh-putback">${esc(one ? `Put a conversation back into ${one}` : 'Put a conversation back into its language')}</h2>
        <p>A conversation in English, a line at a time: type it in the language, then see it beside the original. No clock, and nothing is scheduled.</p>
        <p class="small ${convs.length ? 'dim' : 'g-why'}" id="why-putback">${esc(pbText)}</p></div>
      <div class="g-ctl">${pbCtl}</div></section>
    <section class="panel game lp" aria-labelledby="gh-ear"><span class="g-ico">${ICONS.ear}</span>
      <div class="g-text"><h2 id="gh-ear">Review by ear</h2>
        <p>Words and sentences you know well, spoken, so you need not look: hear the cue, say the answer aloud in the silence, then hear it. For time away from the screen. It is practice, and no replacement for your reviews: nothing is marked or scheduled.</p>
        <p class="small ${earLangs.length ? 'dim' : 'g-why'}" id="lp-ear-why">${earLangs.length ? '' : esc(`Nothing known well yet. An item joins when its memory strength reaches ${num(ear && ear.min_s)} days.`)}</p>
        <div id="lp-ear-voice"></div></div>
      <div class="g-ctl">${earLangs.length ? `
        ${earLangs.length > 1 ? `<label class="g-field"><span>Language</span><select id="lp-ear-lang">${earLangs.map((l) => `<option value="${esc(l.lang)}"${l === chosen ? ' selected' : ''}>${esc(l.language)} (${num(l.n)})</option>`).join('')}</select></label>` : ''}
        <label class="g-field"><span>Direction</span><select id="lp-ear-dir"></select></label>
        <label class="g-field"><span>Items</span><select id="lp-ear-size">${SIZES.map((n) => `<option value="${n}"${num(p.earSize || 20) === n ? ' selected' : ''}>${n}</option>`).join('')}</select></label>
        <button class="btn primary" id="lp-ear-go">Begin</button>` : '<button class="btn" disabled aria-describedby="lp-ear-why">Nothing to review by ear yet</button>'}</div></section>`;
  const $ = (sel) => box.querySelector(sel);
  if ($('#lp-go')) $('#lp-go').onclick = () => putBack($('#lp-conv').value, { ...ctx, back: '/play' });
  if (!earLangs.length) return;
  const lang = () => ($('#lp-ear-lang') ? $('#lp-ear-lang').value : chosen.lang);
  const language = () => (earLangs.find((l) => l.lang === lang()) || chosen).language;
  const draw = () => {
    if (!box.isConnected) return;
    const l = lang(); const name = language();
    const dir = $('#lp-ear-dir').value || p.earDir || 'say';
    $('#lp-ear-dir').innerHTML = `<option value="say"${dir === 'say' ? ' selected' : ''}>The meaning, then say it in ${esc(name)}</option><option value="hear"${dir === 'hear' ? ' selected' : ''}>The ${esc(name)}, then think of the meaning</option>`;
    const n = num((earLangs.find((x) => x.lang === l) || {}).n);
    $('#lp-ear-why').textContent = `${name}: ${n} ${n === 1 ? 'item' : 'items'} you know well (memory strength of ${num(ear.min_s)} days or more).${n < num(ear.min_items) ? ` A run needs ${num(ear.min_items)}.` : ''}`;
    const plan = earPlan(dir, !!voiceFor(l), !!voiceFor('en'));
    const known = voicesKnown();
    $('#lp-ear-voice').innerHTML = !known ? '' : !plan.ok ? noVoiceHtml(l, name, esc)
      : plan.shown ? `<p class="small lp-note">${esc('There is no English voice on this device, so the meaning is shown as text instead of spoken.')}</p>` : '';
    $('#lp-ear-go').disabled = !known || !plan.ok || n < num(ear.min_items);
  };
  ['#lp-ear-lang', '#lp-ear-dir', '#lp-ear-size'].forEach((s) => { if ($(s)) $(s).onchange = () => { savePrefs({ earLang: lang(), earDir: $('#lp-ear-dir').value, earSize: num($('#lp-ear-size').value) }); draw(); }; });
  $('#lp-ear-dir').innerHTML = `<option value="${p.earDir === 'hear' ? 'hear' : 'say'}" selected></option>`;
  draw();
  const off = onVoices(() => { if (!box.isConnected) { off(); return; } draw(); });
  $('#lp-ear-go').onclick = () => byEar(lang(), language(), $('#lp-ear-dir').value, num($('#lp-ear-size').value), ctx);
}

/** On a unit's page: "Put it back into Spanish" and its plain line, on each conversation that can be put back. */
export async function unitPractice(view, course, unit, lang, ctx) {
  if (!lang) return;
  const { api, esc, num } = ctx;
  const r = await api(`/api/putback?course=${encodeURIComponent(course)}&unit=${encodeURIComponent(unit)}`);
  ((r && r.items) || []).forEach((c) => {
    const tr = [...view.querySelectorAll('tr[data-item]')].find((x) => x.dataset.item === c.id);
    const cell = tr && tr.children[1]; if (!cell || cell.querySelector('.lp-unit')) return;
    const p = document.createElement('p'); p.className = 'small lp-unit';
    p.innerHTML = `<button type="button" class="linkish" data-putback="${esc(c.id)}">${esc(into(c.language))}</button> <span class="dim">${esc(lastLine(c.last, num))}</span>`;
    cell.appendChild(p);
    p.querySelector('button').onclick = () => ctx.go(`/play?putback=${encodeURIComponent(c.id)}&from=${encodeURIComponent(location.pathname + location.search)}`);
  });
}

function noVoiceHtml(lang, name, esc) {
  const n = name || langName(lang) || 'this language';
  const why = hasSpeech() ? `This device has no ${n} voice, and only voices installed on the device are used, so nothing you study is sent anywhere.`
    : 'This browser cannot speak aloud.';
  return `<div class="lp-novoice"><p class="small"><b>${esc(`Review by ear needs ${/^[aeiou]/i.test(n) ? 'an' : 'a'} ${n} voice on this device.`)}</b> ${esc(why)}</p>
    <ol class="ls-steps small"><li>${esc(WINDOWS_HINT)}</li><li>On a Mac: System Settings → Accessibility → Spoken Content → System voice → Manage voices.</li>
    <li>Restart the browser, then come back.</li></ol></div>`;
}

/* ============================== put it back ============================== */
async function putBack(id, ctx) {
  const { api, esc, num, toast, view } = ctx;
  const $ = (sel) => view.querySelector(sel);
  const run = await api('/api/putback/start', { item: id });
  if (!run || run.ok === false) { toast((run && run.error) || 'That conversation could not be started.'); ctx.go(ctx.back || '/play'); return; }
  document.body.classList.add('in-session');
  const leave = (to) => { ctx.setKeys(null); document.body.classList.remove('in-session'); ctx.go(to || ctx.back || '/play'); };
  const lang = run.lang;
  let step = run.step; let same = 0; let mine = 0;
  const lineHtml = (l) => `<div class="lp-line"><span class="lp-who">${esc(l.who)}</span><div><span lang="${esc(lang)}">${esc(l.l2_k || l.l2)}</span>${l.l2_k ? `<span class="yomi" lang="ja">${esc(l.l2)}</span>` : ''}${l.rom ? `<span class="rom">${esc(l.rom)}</span>` : ''}</div></div>`;
  const toks = (list) => (list || []).map((x) => (x.k === 'same' ? `<span class="lp-w">${esc(x.t)}</span>` : `<span class="lp-w ${x.k === 'accent' || x.k === 'slip' ? 'acc' : 'dif'}">${esc(x.t)}</span>`)).join(' ');

  const end = (s) => {
    ctx.setKeys(null); document.body.classList.remove('in-session');
    view.innerHTML = `<div class="session summary g-end lp-end"><h1 tabindex="-1" id="lp-h">${esc(run.title)}: put back</h1>
      <div class="g-stats"><div class="g-stat"><span class="dim small">The same as the original</span><b class="num">${num(s.same)} of ${num(s.n)}</b></div>
        ${num(mine) ? `<div class="g-stat"><span class="dim small">You judged to mean the same</span><b class="num">${num(mine)}</b></div>` : ''}</div>
      <p class="small dim">Practice only: nothing was scheduled or counted. The date and these numbers are kept for this conversation, to show where it is offered.</p>
      <div class="foot"><div class="row"><button class="btn grow" id="lp-more">Another conversation</button><button class="btn primary grow" id="lp-done">Done</button></div></div></div>`;
    $('#lp-more').onclick = () => ctx.go('/play');
    $('#lp-done').onclick = () => ctx.go(ctx.back || '/play');
    $('#lp-h').focus({ preventScroll: true });
  };

  const draw = () => {
    let locked = false;
    view.innerHTML = `<div class="session lp-round"><div class="top"><button id="lp-exit">Stop</button><div class="bar" role="progressbar" aria-label="Lines put back" aria-valuemin="0" aria-valuemax="${num(step.of)}" aria-valuenow="${num(step.k)}"><i style="width:${Math.round(100 * num(step.k) / Math.max(1, num(step.of)))}%"></i></div>
      <span class="tally num"><b>${num(step.k) + 1}</b> of ${num(step.of)}</span></div>
      <div class="ex"><p class="ask">${esc(into(run.language))} · ${esc(run.title)}</p>
        ${step.k === 0 && run.scene ? `<p class="lp-scene">${esc(run.scene)}</p>` : ''}
        ${step.before.length ? `<div class="lp-before" aria-label="The conversation so far">${step.before.map(lineHtml).join('')}</div>` : ''}
        <p class="lp-now-who">${esc(step.who)}</p>
        <h2 class="prompt long" id="lp-l1">${esc(step.l1)}</h2>
        <div class="typed"><input type="text" id="lp-in" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" aria-labelledby="lp-l1" aria-describedby="lp-how" lang="${esc(lang)}" enterkeyhint="done">
          ${(ACCENTS[lang] || []).length ? `<div class="accents">${ACCENTS[lang].map((a) => `<button type="button" data-acc="${esc(a)}" tabindex="-1" aria-label="Insert ${esc(a)}">${esc(a)}</button>`).join('')}</div>` : ''}
          <p class="small dim" id="lp-how">Type the line as it was said in ${esc(run.language || 'the language')}.${['zh', 'ja', 'ko'].includes(lang) ? ' The script or the romanisation, as in your sessions.' : ''}</p></div>
        <div class="foot" id="lp-foot"><div class="row"><button class="btn quiet" id="lp-skip">Show the original</button><button class="btn primary big grow" id="lp-check">Check</button></div></div></div></div>`;
    $('#lp-exit').onclick = () => leave();
    const inp = $('#lp-in');
    view.querySelectorAll('[data-acc]').forEach((b) => { b.onclick = () => { const at = inp.selectionStart ?? inp.value.length; inp.value = inp.value.slice(0, at) + b.dataset.acc + inp.value.slice(inp.selectionEnd ?? at); inp.focus(); inp.setSelectionRange(at + 1, at + 1); }; });
    const send = async (val) => {
      if (locked) return; locked = true;
      const res = await api('/api/putback/answer', { run: run.run, k: step.k, answer: val });
      if (!res || res.ok === false) { locked = false; toast((res && res.error) || 'That line could not be checked.'); if (/expired/.test((res && res.error) || '')) leave(); return; }
      verdict(res);
    };
    inp.onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); if (inp.value.trim()) send(inp.value); } };
    $('#lp-check').onclick = () => { if (inp.value.trim()) send(inp.value); else inp.focus(); };
    $('#lp-skip').onclick = () => send('');
    window.scrollTo(0, 0); inp.focus();
  };

  const verdict = (res) => {
    if (res.same) same += 1;
    $('#lp-in').disabled = true;
    const o = res.original || {};
    const slip = { accent: 'An accent differs; the line is the same.', typo: 'One letter differs; the line is the same.', tone: 'The tones are missing; the line is the same.' }[res.flag] || '';
    const title = res.skipped ? 'The original' : res.same ? 'The same as the original' : 'Different from the original';
    const d = res.diff;
    const vs = d && d.vs === 'rom' ? 'The original, romanised' : d && d.vs === 'alt' ? 'The nearest form the course accepts' : 'The original';
    const cmp = d ? `<div class="lp-cmp"><div class="lp-row"><span class="small dim">Yours</span><p lang="${esc(lang)}">${toks(d.yours)}</p></div>
        <div class="lp-row"><span class="small dim">${esc(vs)}</span><p lang="${esc(lang)}">${toks(d.orig)}</p></div>
        <p class="small dim lp-key">${num(d.differ) ? `Underlined with dashes: not in the other line. With dots: the same word but for an accent, a tone mark or one letter. ${num(d.differ)} ${num(d.differ) === 1 ? 'word differs' : 'words differ'}.` : 'Word for word the same.'}</p></div>` : '';
    const orig = `<div class="lp-orig"><div class="ans" lang="${esc(lang)}">${esc(o.l2_k || o.l2)}</div>${o.l2_k ? `<span class="yomi" lang="ja">${esc(o.l2)}</span>` : ''}${o.rom ? `<div class="rom">${esc(o.rom)}</div>` : ''}<p class="small dim">${esc(o.l1)}</p></div>`;
    const canMine = !res.same && !res.skipped;
    $('#lp-foot').innerHTML = `<div class="verdict ${res.same ? 'ok' : 'lp-diff'}" role="status"><div class="grow"><h3>${esc(title)}</h3>${slip ? `<p class="small">${esc(slip)}</p>` : ''}${orig}${cmp}
        ${canMine ? '<p class="small lp-mine"><button type="button" class="linkish" id="lp-mine">Mine means the same</button> <span class="dim">Your own judgement: the app cannot check meaning, so a different line is never counted against you.</span></p>' : ''}</div></div>
      <button class="btn primary big" id="lp-next">${res.finished ? 'See how it went' : 'Next line'}</button>`;
    if ($('#lp-mine')) $('#lp-mine').onclick = async () => {
      const b = $('#lp-mine'); b.disabled = true;
      const r = await api('/api/putback/same', { run: run.run, k: res.k });
      if (!r || r.ok === false) { b.disabled = false; toast((r && r.error) || 'That could not be kept.'); if (/expired/.test((r && r.error) || '')) leave(); return; }
      mine += 1;
      b.closest('.lp-mine').innerHTML = '<span>Marked: yours means the same (your judgement).</span>';
      $('#lp-next').focus();
    };
    const nx = $('#lp-next'); nx.focus();
    nx.onclick = () => { if (res.finished) { end(res.finished); return; } step = res.next; draw(); };
  };
  draw();
}

/* ============================== review by ear ============================== */
async function byEar(lang, language, dir, size, ctx) {
  const { api, esc, num, toast, view } = ctx;
  const $ = (sel) => view.querySelector(sel);
  const plan = earPlan(dir, !!voiceFor(lang), !!voiceFor('en'));
  if (!plan.ok) { toast(`No ${language} voice on this device.`); return; }
  const v = viewNow();                                                    // the view the run was asked from (voices.js)
  const list = await api('/api/ear/run', { lang, size, dir });            // the one request of the run
  if (!list || list.ok === false) { toast((list && list.error) || 'The run could not be started.'); return; }
  if (!here(v)) return;                                                   // left while it was asked for
  const items = list.items || [];
  document.body.classList.add('in-session');
  const still = stillMotion();
  const sh = { i: 0, phase: 'cue', paused: false, run: 0, slow: false, timer: null, tick: null, ends: 0, left: 0, gap: 0, stop: null, rated: {} };
  const rate = () => (sh.slow ? 0.7 : 0.9);
  const meaning = (it) => it.l1_say || it.l1;                 // spoken: the first meaning, without the notes
  const cueText = (it) => (dir === 'hear' ? it.say : meaning(it));
  const ansText = (it) => (dir === 'hear' ? meaning(it) : it.say);
  const cueLang = dir === 'hear' ? lang : 'en';
  const ansLang = dir === 'hear' ? 'en' : lang;
  const ask = dir === 'hear' ? `Hear the ${language}, think of the meaning` : `Hear the meaning, say it in ${language}`;
  if (plan.shown) toast('There is no English voice on this device: the meaning is shown as text instead of spoken.');
  view.innerHTML = `<div class="session lp-ear" id="lp-ear" data-phase="cue" data-paused="0"><div class="top"><button id="lp-exit">Stop</button>
      <div class="bar" role="progressbar" aria-label="Items heard" aria-valuemin="0" aria-valuemax="${num(items.length)}" aria-valuenow="0"><i id="lp-prog" style="width:0%"></i></div>
      <span class="tally num" id="lp-count"></span></div>
    <div class="ex"><p class="ask">Review by ear · ${esc(ask)}</p>
      <p class="lp-status" id="lp-status" role="status" aria-live="polite"></p>
      <div class="lp-shown" id="lp-shown" aria-live="polite"></div>
      <div class="bar ls-gapbar" aria-hidden="true"><i id="lp-gapbar" style="width:100%"></i></div>
      <div class="row ls-ctl"><button class="btn" id="lp-again">Replay</button><button class="btn" id="lp-slow" aria-pressed="false">Slower</button><button class="btn" id="lp-pause">Pause</button></div>
      <div class="row lp-rate" role="group" aria-label="Your own mark, for the list at the end (optional)"><button class="btn" id="lp-had" aria-pressed="false"><kbd>1</kbd> Had it</button><button class="btn" id="lp-not" aria-pressed="false"><kbd>2</kbd> Not yet</button></div>
      <p class="small dim lp-keys">Space pauses. The marks are optional, are not sent anywhere and only make the list at the end. Nothing is scheduled.</p></div></div>`;
  // this run's own page: its timers and its voice go on only while this very node is shown in this view, so a run
  // left in a silence never wakes inside a newer run's page (the same id), and two runs never overlap
  const mineBox = $('#lp-ear');
  const box = () => (here(v) && $('#lp-ear') === mineBox ? mineBox : null);
  const quiet = () => { clearTimeout(sh.timer); clearInterval(sh.tick); sh.timer = null; sh.tick = null; };
  const stopVoice = () => { if (sh.stop) { sh.stop(); sh.stop = null; } };
  whenLeft(() => { sh.run += 1; quiet(); stopVoice(); });                 // the page left: the run ends where it stood
  const bar = () => {
    const el = $('#lp-gapbar'); if (!el) { clearInterval(sh.tick); return; }
    const left = sh.phase !== 'gap' ? (sh.phase === 'cue' ? sh.gap || 1 : 0) : sh.paused ? sh.left : Math.max(0, sh.ends - performance.now());
    el.style.width = `${Math.round(100 * left / Math.max(1, sh.gap || 1))}%`;
  };
  const paint = () => {
    const el = box(); if (!el) return;
    const it = items[sh.i] || {};
    el.dataset.phase = sh.phase; el.dataset.paused = sh.paused ? '1' : '0';
    $('#lp-count').innerHTML = sh.phase === 'end' ? `<b>${num(items.length)}</b> of ${num(items.length)}` : `<b>${num(sh.i + 1)}</b> of ${num(items.length)}`;
    $('#lp-prog').style.width = `${Math.round(100 * (sh.phase === 'end' ? items.length : sh.i) / Math.max(1, items.length))}%`;
    const at = `${sh.i + 1} of ${items.length}`;
    $('#lp-status').textContent = sh.phase === 'end' ? 'That was every item.' : sh.paused ? `${at}: paused.`
      : sh.phase === 'cue' ? `${at}: listen.` : sh.phase === 'gap' ? (dir === 'hear' ? `${at}: think of the meaning.` : `${at}: your turn. Say it aloud.`) : `${at}: the answer.`;
    // the whole meaning as text, for a glance (only its first sense is spoken), once it has been said: as the cue
    // from the start, as the answer once the answer is due; the only text where there is no English voice
    const showCue = dir !== 'hear' && ['cue', 'gap', 'answer', 'rest'].includes(sh.phase);
    const showAns = dir === 'hear' && ['answer', 'rest'].includes(sh.phase);
    $('#lp-shown').innerHTML = sh.phase === 'end' ? '' : (showCue || showAns) ? `<p>${esc(it.l1 || '')}</p>` : '';
    $('#lp-pause').textContent = sh.paused ? 'Continue' : 'Pause';
    const r = sh.rated[sh.i];
    $('#lp-had').setAttribute('aria-pressed', String(r === 'had')); $('#lp-not').setAttribute('aria-pressed', String(r === 'not'));
    bar();
  };
  const readMs = (text) => Math.min(6000, Math.max(1500, 1200 + 45 * String(text || '').length));
  async function say(text, l) {                       // one utterance; resolves 'end', 'stopped' or 'error'
    if (!box()) return 'stopped';
    const [done, stop] = speakLine(text, { voice: voiceFor(l), pitch: 1 }, { rate: rate() });
    sh.stop = stop; const how = await done; sh.stop = null; return how;
  }
  const after = (ms, mine, fn) => { sh.ends = performance.now() + ms; sh.left = ms; sh.timer = setTimeout(() => { if (mine === sh.run && box()) fn(); }, ms); };
  async function cue(i) {
    const mine = (sh.run += 1); quiet(); stopVoice();
    if (i >= items.length) return finish();
    sh.i = i; sh.phase = 'cue'; sh.paused = false;
    const it = items[i];
    sh.gap = earGap(ansText(it), ansLang === 'en' ? 'en' : lang, dir, rate());
    paint();
    if (plan.cue === 'speak') {
      const how = await say(cueText(it), cueLang);
      if (mine !== sh.run || !box()) return;
      if (how !== 'end') { sh.paused = true; paint(); if (how === 'error') toast('The voice stopped. Continue tries again.'); return; }
      gap(mine, sh.gap);
    } else after(readMs(it.l1), mine, () => gap(mine, sh.gap));
  }
  function gap(mine, ms) {
    sh.phase = 'gap'; sh.paused = false; paint();
    after(ms, mine, () => answer(mine));
    sh.tick = setInterval(bar, still ? 500 : 100);
  }
  async function answer(mine) {
    quiet(); sh.phase = 'answer'; paint();
    const it = items[sh.i];
    if (plan.answer === 'speak') {
      const how = await say(ansText(it), ansLang);
      if (mine !== sh.run || !box()) return;
      if (how !== 'end') { sh.paused = true; paint(); if (how === 'error') toast('The voice stopped. Continue tries again.'); return; }
      rest(mine, 900);
    } else rest(mine, readMs(it.l1));
  }
  function rest(mine, ms) { sh.phase = 'rest'; paint(); after(ms, mine, () => cue(sh.i + 1)); }
  function finish() {
    const heard = sh.i >= items.length ? items.length : sh.i + (['answer', 'rest'].includes(sh.phase) ? 1 : 0);
    quiet(); stopVoice(); sh.phase = 'end'; ctx.setKeys(null); document.body.classList.remove('in-session');
    const not = items.filter((_, i) => sh.rated[i] === 'not'); const had = items.filter((_, i) => sh.rated[i] === 'had').length;
    view.innerHTML = `<div class="session summary g-end lp-end"><h1 tabindex="-1" id="lp-h">Review by ear: ${num(heard)} ${heard === 1 ? 'item' : 'items'} heard</h1>
      ${had || not.length ? `<p class="dim">You marked ${num(had)} as had and ${num(not.length)} as not yet.</p>` : ''}
      ${not.length ? `<div class="panel list g-missed"><h2>Not yet: look at these</h2><ul>${not.map((x) => `<li><span lang="${esc(lang)}">${esc(x.shown)}${x.kana ? ` <span class="dim">${esc(x.kana)}</span>` : ''}${x.rom ? ` <span class="rom">${esc(x.rom)}</span>` : ''}</span><b>${esc(x.l1)}</b></li>`).join('')}</ul></div>` : ''}
      <p class="small dim">Practice only: nothing was scheduled, and your marks were not kept. They come back in your reviews when they are due.</p>
      <div class="foot"><div class="row"><button class="btn grow" id="lp-again2">Again</button><button class="btn primary grow" id="lp-done">Done</button></div></div></div>`;
    $('#lp-again2').onclick = () => byEar(lang, language, dir, size, ctx);
    $('#lp-done').onclick = () => ctx.go('/play');
    $('#lp-h').focus({ preventScroll: true });
  }
  const pause = () => {
    if (sh.phase === 'end') return;
    if (sh.paused) {                                  // go on from where it stood: the rest of a silence, else the step again
      sh.paused = false; const mine = (sh.run += 1);
      if (sh.phase === 'gap') return gap(mine, sh.left);
      if (sh.phase === 'answer') return answer(mine);
      if (sh.phase === 'rest') return cue(sh.i + 1);
      return cue(sh.i);
    }
    sh.run += 1; sh.paused = true;
    if (sh.phase === 'gap') sh.left = Math.max(0, sh.ends - performance.now());
    quiet(); stopVoice(); hush();
    return paint();
  };
  const rateIt = (how) => { if (sh.phase === 'end') return; sh.rated[sh.i] = sh.rated[sh.i] === how ? undefined : how; paint(); };
  $('#lp-exit').onclick = () => { sh.run += 1; quiet(); stopVoice(); hush(); finish(); };
  $('#lp-again').onclick = () => cue(sh.i);
  $('#lp-slow').onclick = () => { sh.slow = !sh.slow; $('#lp-slow').setAttribute('aria-pressed', String(sh.slow)); if (!sh.paused) cue(sh.i); };
  $('#lp-pause').onclick = pause;
  $('#lp-had').onclick = () => rateIt('had');
  $('#lp-not').onclick = () => rateIt('not');
  ctx.setKeys((e) => {
    if (!box()) return;
    if (e.key === ' ' || e.code === 'Space') { e.preventDefault(); pause(); } else if (e.key === '1') { e.preventDefault(); rateIt('had'); } else if (e.key === '2') { e.preventDefault(); rateIt('not'); }
  });
  $('#lp-pause').focus();
  cue(0);
}
