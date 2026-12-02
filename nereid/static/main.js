// The app shell: home, study sessions, library, tests, progress and settings.
// Everything is served from this origin; nothing is fetched from anywhere else.
// Vanilla JS, no build step. All server/user text goes through esc() before innerHTML.

import { ICON, MARK, ring, week, stillLife, neptune } from '/draw.js';
import { renderRead, wordTokens, lookupWord, closeLookup, wordKeys, KEYS_HINT } from '/reader.js';
import { figure, label as pinLabel, introHtml as pictureIntro, labelAll, dragExercise, tapExercise } from '/pictures.js';
import { writeExercise } from '/handwriting.js';
import { HANDS, handsHtml, bindHands, ready as handsReady, markedHtml, verdictHtml } from '/hands.js';
import { hasSpeech, voiceFor, speak as say, noVoiceOnce, voiceNote, onVoices, voicesKnown, spokenLangs, leaveView, WINDOWS_HINT, voiceChoices, chooseVoice, sample as hearVoice } from '/voices.js';
import { listenExercise, noVoiceHtml } from '/listening.js';
import { renderPlay, PLAY_ICON } from '/games.js';
import { timesHtml, fullStart, renderReview, paceLine, examHtml, bindExam, drawPace } from '/tests.js';
import { findHtml, bindFind, drawStanding } from '/learned.js';
import { offersSure, sureHtml, bindSure, saidHtml, foldHtml, bindFold, runPre, drawPromptSettings, drawSureList } from '/prompts.js';
import { tablesPanel } from '/tables.js';        // tables from memory and the acronym lists (Tests page, Drills)
import { playStart, playPanels, unitPractice } from '/langpractice.js';
import { offerUndo } from '/undo.js';
import { unitRecall, renderRecall, drawSwitches } from '/recall.js';      // unit recall from a blank page (recall.py)
import { contrastSession, contrastCard, contrastEntry, contrastLines } from '/contrast.js';      // contrast sets (contrast.py)
import { renderHelp } from '/help.js';          // the help page, /help

const $ = (sel, root = document) => root.querySelector(sel);
const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
// Anything shown as a number is forced to be one, so a doctored save file cannot inject markup.
const num = (v) => { const n = Number(v); return Number.isFinite(n) ? n : 0; };
const TOKEN_KEY = 'nereid.token';
const headers = () => { const t = localStorage.getItem(TOKEN_KEY) || ''; return t ? { 'x-nereid-token': t } : {}; };

async function api(path, body, method) {
  try {
    const opts = { headers: headers() };
    // The method is sent with or without a body: a DELETE has none, and dropping it sent a GET.
    if (method) opts.method = method;
    if (body !== undefined) { opts.method = method || 'POST'; opts.headers = { 'Content-Type': 'application/json', ...headers() }; opts.body = JSON.stringify(body); }
    const r = await fetch(path, opts);
    noteUnsaved(r.headers.get('x-nereid-unsaved') === '1');
    if (r.status === 401) {
      // This copy of the app was started with an access token (the NEREID_TOKEN env var).
      const t = prompt('This app needs its access token:');
      if (t) { localStorage.setItem(TOKEN_KEY, t.trim()); return api(path, body, method); }
      return { ok: false, error: 'An access token is needed.' };
    }
    const data = await r.json().catch(() => ({}));
    if (!r.ok) return { ok: false, error: data.detail || `The server answered ${r.status}.` };
    return data;
  } catch (_) { return { ok: false, gone: true, error: `${appName()} is not running. To start it again, ${howToStart()}, then try again.` }; }
}
// No answer at all (``gone``): the program is not running. The app is one program on this computer, so there is no
// connection to check: say what stopped and how to start it again. (appName() is the server's; with the server gone
// it is read from the page's title.)
const howToStart = () => `double-click “Start ${appName()}” (or run python -m nereid in its folder)`;

const view = $('#view');
let OV = null;            // last overview
let leaveGuard = null;    // set while a session or a test is in flight

function toast(text, ms = 4200) {
  const t = document.createElement('div'); t.className = 'toast'; t.textContent = text;
  $('#toasts').appendChild(t); setTimeout(() => t.remove(), Math.max(ms, 55 * String(text).length));      // a longer line stays long enough to be read
}
/* ---------------- the notice above every page ----------------
   Two things stay in view there until they are over. A save that is failing: every API answer carries a header
   while it does, so the notice goes up at once, in a session too, and comes down as soon as a save has worked.
   And what went wrong with the save file at the start (damaged or missing, a backup restored), until it is read. */
let unsaved = false; let noticeText = '';
function drawNotice() {
  const el = $('#notice'); if (!el) return;
  el.hidden = !noticeText; el.className = `notice${unsaved ? ' bad' : ''}`;
  el.innerHTML = noticeText ? `<p><b>${unsaved ? 'Your progress is not being saved.' : 'About your saved progress.'}</b> ${esc(noticeText)}</p>
    ${unsaved ? '<p class="small"><a href="/help#help-unsaved" data-link>What to do: Help</a></p>' : '<button type="button" class="btn" id="notice-ok">I have read this</button>'}` : '';
  const ok = $('#notice-ok');
  if (ok) ok.onclick = async () => { const r = await api('/api/problem/seen', {}); if (r.ok !== false) setNotice(r.problem, r.unsaved); };
}
function setNotice(text, failing) { noticeText = String(text || ''); unsaved = !!failing && !!noticeText; drawNotice(); }
function noteUnsaved(flag) {
  if (flag === unsaved) return;
  // the words come from the server (not through api(): its answer would come back here)
  if (flag) setNotice('Free some disk space, or check that the folder your progress is kept in can be written to. Keep the app open: nothing is lost while it is, and the next save that works keeps everything.', true);
  fetch('/api/problem', { headers: headers() }).then((r) => r.json()).then((p) => setNotice(p.problem, p.unsaved)).catch(() => {});
}
let lastFail = null;      // the last overview's failure ({error, gone}), or null: said in place of the page
// Every field the UI prints as a bare number, by object. Strings are always esc()'d at the point of use.
const NUMERIC = {
  today: ['due', 'new_left', 'new_chars', 'answers', 'correct', 'sessions', 'new', 'reviews', 'next_days'],
  settings: ['new_per_day', 'session_size', 'retention', 'tz_offset_min'],
  course: ['total', 'seen', 'mastered', 'due', 'new_left', 'new_chars', 'strength', 'units_done', 'aside'],
  unit: ['items', 'seen', 'mastered', 'aside'],
};
const fix = (o, keys) => { if (o && typeof o === 'object') keys.forEach((k) => { if (k in o && o[k] !== null) o[k] = num(o[k]); }); return o; };
function scrub(ov) {
  fix(ov.today, NUMERIC.today); fix(ov.settings, NUMERIC.settings);
  if (ov.today) fix(ov.today.backlog, ['due', 'size', 'sessions', 'limit']);
  (ov.courses || []).forEach((c) => { fix(c, NUMERIC.course); (c.units || []).forEach((u) => fix(u, NUMERIC.unit)); });
  Object.values(ov.placements || {}).forEach((pl) => fix(pl, ['passed_units', 'units', 'placed', 'asked', 'right']));
  (ov.tracks || []).forEach((t) => {
    fix(t, ['total', 'seen', 'mastered', 'due', 'new_left', 'new_chars', 'strength', 'units', 'aside']);
    (t.stages || []).forEach((x) => fix(x, ['total', 'seen', 'mastered', 'due', 'units', 'pct']));
    (t.addons || []).forEach((x) => fix(x, ['total', 'seen', 'due', 'new_left', 'units', 'soon', 'aside']));
    if (t.placement) fix(t.placement, ['passed_units', 'units', 'placed', 'asked', 'right']);
  });
  return ov;
}
function showEvents(events) { (events || []).slice(0, 4).forEach((e, i) => setTimeout(() => toast(e.text), i * 700)); }

/* ---------------- light markdown for unit notes ---------------- */
function md(src) {
  const inline = (s) => esc(s).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/(^|[^*])\*([^*\s][^*]*?)\*/g, '$1<i>$2</i>').replace(/`([^`]+)`/g, '<code>$1</code>');
  const lines = String(src || '').replace(/\r/g, '').split('\n');
  let out = '', para = [], list = [], table = [];
  const flush = () => {
    if (para.length) { out += `<p>${inline(para.join(' '))}</p>`; para = []; }
    if (list.length) { out += `<ul>${list.map((l) => `<li>${inline(l)}</li>`).join('')}</ul>`; list = []; }
    if (table.length) {
      const rows = table.filter((r) => !/^\|?[\s:|-]+\|?$/.test(r)).map((r) => r.replace(/^\||\|$/g, '').split('|').map((c) => c.trim()));
      out += `<div class="scroll-x"><table>${rows.map((r, i) => `<tr>${r.map((c) => (i ? `<td>${inline(c)}</td>` : `<th>${inline(c)}</th>`)).join('')}</tr>`).join('')}</table></div>`;
      table = [];
    }
  };
  for (const raw of lines) {
    const l = raw.trim();
    if (!l) { flush(); continue; }
    if (/^#{1,4}\s/.test(l)) { flush(); out += `<h3>${inline(l.replace(/^#+\s*/, ''))}</h3>`; continue; }
    if (/^[-*•]\s+/.test(l)) { if (para.length || table.length) flush(); list.push(l.replace(/^[-*•]\s+/, '')); continue; }
    if (l.startsWith('|')) { if (para.length || list.length) flush(); table.push(l); continue; }
    if (list.length || table.length) flush();
    para.push(l);
  }
  flush();
  return `<div class="md">${out}</div>`;
}

/* ---------------- speech (voices.js: voices on this device only, never a remote one) ---------------- */
const audioOn = () => !!(OV && OV.settings.audio) && hasSpeech();
const canSpeak = (lang) => audioOn() && !!voiceFor(lang);
function speak(text, lang) {
  if (!audioOn() || !text) return;
  say(String(text).replace(/_+/g, ' '), lang);
}
// A language with no voice on this device is read and typed, not spoken; say so once, plainly.
function tellNoVoice(lang) {
  if (!audioOn() || !lang) return;
  const note = noVoiceOnce(lang); if (note) toast(note, 14000);
}
// Settings: the voice each enrolled language is spoken with, chosen from the voices on this device (voices.js keeps
// the choice and only ever lists local ones); with two or more, also the second speaker of a conversation. "Hear it"
// speaks a sample. A language with no local voice says so, with the steps to add one.
function voiceRows() {
  if (!hasSpeech()) return `<span>${esc(voiceNote(''))}</span>`;
  const seen = new Set(); const rows = []; let missing = false; let two = false;
  const hear = (b, name, second) => `<button type="button" class="btn" data-hear="${esc(b)}" data-second="${second ? '1' : '0'}" aria-label="Hear it: the ${esc(name)} ${second ? 'second ' : ''}voice">Hear it</button>`;
  const pick = (b, name, slot, list, chosen) => `<label class="vp-f"><span>${slot === 'a' ? 'Voice' : 'Second speaker'}</span>
    <select class="in" data-voice="${esc(b)}" data-slot="${slot}" aria-label="${esc(name)}: ${slot === 'a' ? 'voice' : 'second speaker’s voice'}">${list.map((v) => `<option value="${esc(v.id)}" ${v.id === chosen ? 'selected' : ''}>${esc(v.name)} (${esc(v.lang)})</option>`).join('')}</select></label>`;
  for (const c of (OV && OV.courses) || []) {
    const b = String(c.lang || '').split('-')[0];
    if (!c.enrolled || c.kind !== 'language' || !b || seen.has(b)) continue;
    seen.add(b); const ch = voiceChoices(c.lang); const known = voicesKnown(); const name = c.language || b;
    if (!ch.all.length) {
      if (known) missing = true;
      rows.push(`<li><b>${esc(name)}</b><span>${known ? '<span class="novoice">none installed</span>' : '<span class="dim">checking…</span>'}</span></li>`);
    } else if (ch.all.length === 1) {
      rows.push(`<li><b>${esc(name)}</b><span class="vp-one">${esc(ch.all[0].name)} <span class="dim">(${esc(ch.all[0].lang)}, on this device)</span></span>${hear(b, name, false)}</li>`);
    } else {
      two = true;
      rows.push(`<li><b>${esc(name)}</b><div class="vp">${pick(b, name, 'a', ch.all, ch.first)}${hear(b, name, false)}</div>
        <div class="vp">${pick(b, name, 'b', ch.all.filter((v) => v.id !== ch.first), ch.second)}${hear(b, name, true)}</div></li>`);
    }
  }
  return `<span>Only voices installed on this device are used, so nothing you study is sent anywhere. A language with no voice is read and typed instead of spoken.${rows.length ? ' Your choice is kept on this device.' : ''}</span>
    ${rows.length ? `<ul class="voices">${rows.join('')}</ul>` : '<span>Enrol in a language to see its voice here.</span>'}
    ${two ? '<span>The second speaker is the other voice in a conversation you listen to.</span>' : ''}
    ${missing ? `<span>Adding one: ${esc(WINDOWS_HINT.replace('On Windows: ', 'on Windows, '))} Then restart the browser.</span>` : ''}`;
}
// Draw the Voices row of Settings (again when the device's voices arrive, or a choice changes what can be chosen).
function drawVoices(focus) {
  const el = document.getElementById('voices-row'); if (!el) return;
  el.innerHTML = voiceRows();
  el.querySelectorAll('select[data-voice]').forEach((sel) => { sel.onchange = () => {
    if (!chooseVoice(sel.dataset.voice, sel.dataset.slot, sel.value)) toast('That voice is no longer on this device.');
    drawVoices(`select[data-voice="${CSS.escape(sel.dataset.voice)}"][data-slot="${sel.dataset.slot === 'b' ? 'b' : 'a'}"]`);      // the row is drawn again: keep the place
  }; });
  el.querySelectorAll('[data-hear]').forEach((b) => { b.onclick = () => { if (!hearVoice(b.dataset.hear, b.dataset.second === '1')) toast('That voice could not be played.'); }; });
  const back = focus && el.querySelector(focus); if (back) back.focus();
}
// The languages this device can speak (es, ja, ...), once its voices are known; before that, null ("not said").
// The server needs it: a listening conversation is only issued for a language with a local voice.
const LANG_STEMS = ['es', 'fr', 'zh', 'ja', 'ko'];
const heardLangs = () => (hasSpeech() ? (voicesKnown() ? spokenLangs(LANG_STEMS) : null) : []);
const takesListening = () => !!OV && (OV.courses || []).some((c) => c.addon === 'listen' && c.enrolled);
onVoices(() => {
  drawVoices();
  // the voices arrived after the page was drawn: the listening counts on Home and in the Library depend on them
  if (takesListening() && !document.body.classList.contains('in-session') && ['/', '/library'].includes(location.pathname)) go(location.pathname + location.search, false);
});

/* ---------------- routing ---------------- */
// The reader lives in its own module; it gets the shell's helpers rather than copies of them.
const readCtx = { api, esc, num, toast, ICON, view, go: (p) => go(p), ov: () => OV, setKeys: (fn) => { keyHandler = fn; } };
// The app's name comes from the server (engine.APP_NAME), so it is written in one place only.
const appName = () => (OV && OV.app) || document.title || '';
// '/trials': the Tests page's address before the rename, so an old bookmark still opens it.
const ROUTES = { '/': renderHome, '/study': renderStudy, '/read': (params) => renderRead(params, readCtx), '/library': renderLibrary, '/tests': renderTests, '/trials': renderTests, '/progress': renderProgress };
const NAV = [['/', 'home', 'Home'], ['/study', 'study', 'Study'], ['/read', 'read', 'Read'], ['/library', 'library', 'Library'], ['/tests', 'tests', 'Tests'], ['/progress', 'progress', 'Progress']];

function drawNav() {
  let path = ROUTES[location.pathname] ? location.pathname : '/';
  if (path === '/trials') path = '/tests';
  const due = OV ? OV.today.due : 0;
  $('#nav').innerHTML = `<span class="brand">${MARK}<span>${esc(appName())}</span></span>` + NAV.map(([href, glyph, label]) =>
    `<a href="${href}" data-link ${href === path ? 'aria-current="page"' : ''}>${ICON[glyph]}<span class="lbl">${label}</span>${href === '/study' && due ? `<span class="badge" aria-label="${due} to review">${due > 99 ? '99+' : due}</span>` : ''}</a>`).join('');
}
async function refresh() {
  const tz = -new Date().getTimezoneOffset();
  const heard = heardLangs();
  const ov = await api(`/api/overview?tz=${tz}${heard ? `&voices=${encodeURIComponent(heard.join(','))}` : ''}`);
  lastFail = ov && ov.ok === false ? ov : null;
  if (ov && ov.courses) {
    OV = scrub(ov); ovAt = Date.now(); ovDay = localDay();
    if (ov.events && ov.events.length) showEvents(ov.events);
    setNotice(ov.problem, ov.unsaved);
  }
  drawNav();
  return OV;
}
let herePath = location.pathname + location.search;
// A page left open overnight, or a laptop woken from sleep, must not go on showing yesterday. When the tab is shown
// again and the local day has changed since the overview was fetched, or STALE_MS have passed, a page that only shows
// numbers (Home, Library, Tests, Progress) is drawn again from a fresh overview, where it was scrolled. Never while
// a session, a test, a placement, a drill, a game or a form with something in it is open (nothing is lost), and it
// asks only what opening the page asks (the overview writes only the day's first look, as on any visit).
let ovAt = 0, ovDay = '';
const STALE_MS = 5 * 60000;
const localDay = () => { const d = new Date(); return `${d.getFullYear()}-${d.getMonth() + 1}-${d.getDate()}`; };
const FRESH_ROUTES = new Set(['/', '/library', '/tests', '/trials', '/progress']);
function busyHere() {
  if (leaveGuard || document.body.classList.contains('in-session')) return true;
  if (view.querySelector('.summary:not(.empty)')) return true;      // a result (a drill's, a test's, a placement's) is not a list
  const a = document.activeElement;
  if (a && view.contains(a) && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName)) return true;
  if (view.querySelector('.aside.open, .rc-list') || ($('#sheet') && !$('#sheet').hidden)) return true;         // a note, a recall being marked, a sheet
  return [...view.querySelectorAll('textarea, input[type="text"], input[type="search"], input:not([type])')].some((x) => x.value.trim());
}
async function freshen() {
  if (document.visibilityState === 'hidden' || !OV || !FRESH_ROUTES.has(location.pathname)) return;
  if (Date.now() - ovAt < STALE_MS && localDay() === ovDay) return;
  if (busyHere()) return;
  ovAt = Date.now();                       // (one at a time: the three events of a wake ask once)
  const y = window.scrollY;
  await go(location.pathname + location.search, false);
  window.scrollTo(0, y);
}
document.addEventListener('visibilitychange', freshen);
window.addEventListener('pageshow', (e) => { if (e.persisted) freshen(); });
window.addEventListener('focus', freshen);
async function go(path, push = true) {
  if (leaveGuard && !(await leaveGuard())) {
    // The learner chose to stay: put the address bar back where the session lives.
    if (!push && location.pathname + location.search !== herePath) history.pushState({}, '', herePath);
    return;
  }
  leaveGuard = null; keyHandler = null;
  document.body.classList.remove('in-session');
  leaveView();                               // this view is over (voices.js): nothing it started speaks or runs on
  closeSheet();
  if (push && path !== location.pathname + location.search) history.pushState({}, '', path);
  herePath = path;
  const url = new URL(path, location.origin);
  await refresh();
  // the help reads even when the program has stopped, and before a course is chosen: that is when it is wanted
  if (url.pathname === '/help') { document.body.classList.remove('setup'); renderHelp({ view, app: appName, ov: () => OV }); return; }
  if (!OV || (lastFail && lastFail.gone)) {
    // Nothing came back: the program is not running, which is said in place of the page asked for (it could only show
    // what was true before it stopped). Anything else the server said, such as a missing token, is said as it is.
    const name = appName() || 'The app';
    view.innerHTML = lastFail && !lastFail.gone ? `<div class="panel"><h2>${esc(name)} could not open</h2><p>${esc(lastFail.error || '')}</p><button class="btn primary" id="retry">Try again</button></div>`
      : `<div class="panel stopped"><h2>${esc(name)} is not running</h2>
      <p>${esc(name)} is a program on this computer, and this page only shows it. The program has stopped: its black window was closed, or the computer was restarted.</p>
      <p>To start it again, ${esc(howToStart())} and wait for its black window to open. Then press Try again.</p>
      <p><a href="/help#help-stopped" data-link>Help</a> opens even while it is stopped.</p>
      <p class="dim">${unsaved ? 'Saving had stopped working before it stopped (the notice above said so): what was done after that was not saved. Your answers before then are.' : 'Your answers up to then are saved.'}</p>
      <button class="btn primary" id="retry">Try again</button></div>`;
    $('#retry').onclick = () => go(path, false); return;
  }
  document.body.classList.toggle('setup', !OV.onboarded);
  if (!OV.onboarded) { renderSetup(); return; }
  (ROUTES[url.pathname] || ROUTES['/'])(url.searchParams);
  view.focus({ preventScroll: true }); window.scrollTo(0, 0);
}
document.addEventListener('click', (e) => {
  const skip = e.target.closest('a.skip');      // (a plain #view link would move the address, and the page would be drawn again)
  if (skip) { e.preventDefault(); const v = document.getElementById('view'); if (v) { v.setAttribute('tabindex', '-1'); v.focus(); } return; }
  const a = e.target.closest('a[data-link]'); if (!a) return;
  e.preventDefault(); go(a.getAttribute('href'));
});
window.addEventListener('popstate', () => go(location.pathname + location.search, false));

/* ---------------- play: the minigames live in games.js; this is their whole hook ---------------- */
ICON.play = PLAY_ICON;
ROUTES['/play'] = (params) => renderPlay(params, { api, esc, num, toast, view, go: (p) => go(p), setKeys: (fn) => { keyHandler = fn; } });
NAV.splice(NAV.length - 1, 0, ['/play', 'play', 'Play']);
ROUTES['/help'] = () => {};      // (drawn by go() itself: help.js)
NAV.push(['/help', 'help', 'Help']);

/* ---------------- language practice (langpractice.js): put a conversation back, review by ear; this is its whole hook
   (with one line in renderUnit): two entries on Play under the games, a run at /play?putback=<id> ---------------- */
const lpCtx = () => ({ api, esc, num, toast, view, go: (p) => go(p), setKeys: (fn) => { keyHandler = fn; } });
ROUTES['/play'] = ((games) => async (params) => {
  if (await playStart(params, lpCtx())) return;
  await games(params);
  await playPanels(lpCtx());
})(ROUTES['/play']);

/* ---------------- search and the numbers on Progress live in learned.js; this is their hook ---------------- */
// (built when used: the helpers it is given are declared further down)
const learnedCtx = () => ({ api, esc, num, toast, view, go: (p) => go(p), ov: () => OV, refresh, courseLabel, asideForm, rowToggle, rowBody, bindRows });
// "/" outside a session, a test, a typing box, the reader and the games (their keys are their own): the Library's search box
document.addEventListener('keydown', async (e) => {
  if (e.key !== '/' || e.metaKey || e.ctrlKey || e.altKey || leaveGuard || !OV || !OV.onboarded || ['/read', '/play', '/help'].includes(location.pathname)) return;
  if (document.body.classList.contains('in-session') || e.target.closest('input, textarea, select, [contenteditable]')) return;
  e.preventDefault();
  if (!$('#find-q')) await go('/library');
  const box = $('#find-q'); if (box) { box.focus(); box.select(); }
});

/* ---------------- sheet ---------------- */
function openSheet(html) {
  const s = $('#sheet'); s.innerHTML = `<div class="body" role="dialog" aria-modal="true"><button class="btn quiet close" data-close>Close</button>${html}</div>`;
  s.hidden = false; s.onclick = (e) => { if (e.target === s || e.target.closest('[data-close]')) closeSheet(); };
  const f = $('.body', s); f.tabIndex = -1; f.focus();
}
function closeSheet() { const s = $('#sheet'); s.hidden = true; s.innerHTML = ''; }
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !$('#sheet').hidden) closeSheet(); });

/* ================= first run: pick what to study ================= */
function renderSetup() {
  const courses = OV.courses;
  const tracks = OV.tracks || [];
  const LANGS = [
    ['Spanish', 'Español'], ['French', 'Français'], ['Mandarin', '中文'], ['Japanese', '日本語'], ['Korean', '한국어'],
  ];
  const certName = (c) => String(c.title).split(' — ')[0].replace(/\s*\(.*\)$/, '');
  const known = new Set(LANGS.map((l) => l[0]));
  const langs = [...LANGS.filter(([l]) => tracks.some((t) => t.language === l)),
    ...tracks.filter((t) => !known.has(t.language)).map((t) => [t.language, t.language])];
  const trackFor = (l) => tracks.find((t) => t.language === l);
  const certs = courses.filter((c) => c.kind !== 'language');
  const picked = new Set();        // track ids, add-on ids, certificate ids
  let openLang = null;

  view.innerHTML = `<div class="setup-page">
    <p class="setup-brand">${MARK}<span>${esc(appName())}</span></p>
    <h1>What do you want to study?</h1>
    <p class="lede">Pick one or two to start. Each language is one long course, from its first words upward, and adds about eight new items a day. You can add or remove courses later in the Library.</p>
    <h2>Languages</h2>
    <div class="langs" role="list">${langs.map(([l, native]) => `<button type="button" class="lang-tile" role="listitem" data-lang="${esc(l)}" aria-pressed="false" aria-expanded="false">
        <span class="native" lang="${esc((trackFor(l) || {}).lang || '')}">${esc(native)}</span><span class="en">${esc(l)}</span></button>`).join('')}</div>
    <div class="lang-panel" id="f-levels" hidden></div>
    ${certs.length ? `<h2>IT certificates</h2>
    <div class="certs">${certs.map((c) => `<button type="button" class="cert" data-id="${esc(c.id)}" aria-pressed="false" title="${esc(`${c.blurb} ${c.total} items.`)}">${esc(certName(c))}</button>`).join('')}</div>` : ''}
    <div class="setup-foot"><p class="chosen" id="f-picked" aria-live="polite"></p>
      <p id="f-err" class="err" role="alert"></p>
      <button class="btn primary big" id="f-go">Begin</button></div>
    <p class="setup-restore small dim">Studied with ${esc(appName())} before? <label class="linkish" tabindex="0" role="button" id="f-restore-l">Restore a backup<input type="file" id="f-restore" accept="application/json,.json" hidden></label></p>
    <p class="setup-restore small dim">How it all works: <a href="/help" data-link>Help</a>.</p>
  </div>`;

  const root = view.querySelector('.setup-page');
  const sync = () => {
    const names = [];
    for (const t of tracks) {
      if (!picked.has(t.id)) continue;
      const extra = t.addons.filter((a) => picked.has(a.id)).map((a) => ADDON_NAME[a.addon] || a.title);
      names.push(`${t.language} (${t.span})${extra.length ? ` with ${extra.join(' and ')}` : ''}`);
    }
    certs.forEach((c) => { if (picked.has(c.id)) names.push(certName(c)); });
    root.querySelector('#f-picked').textContent = names.length ? `Chosen: ${names.join(', ')}` : 'Nothing chosen yet.';
    root.querySelector('#f-err').textContent = '';
    root.querySelectorAll('.lang-tile').forEach((b) => {
      const t = trackFor(b.dataset.lang); const on = !!t && picked.has(t.id);
      b.classList.toggle('open', b.dataset.lang === openLang);
      b.setAttribute('aria-pressed', String(on)); b.setAttribute('aria-expanded', String(b.dataset.lang === openLang));
    });
    root.querySelectorAll('.cert').forEach((b) => { b.setAttribute('aria-pressed', String(picked.has(b.dataset.id))); });
    root.querySelectorAll('.addon-pick').forEach((b) => b.setAttribute('aria-pressed', String(picked.has(b.dataset.id))));
  };
  // The open language's panel: the span of its one course, and its optional add-ons.
  const paintLevels = () => {
    const box = root.querySelector('#f-levels');
    const t = openLang && trackFor(openLang);
    if (!t) { box.hidden = true; box.innerHTML = ''; return; }
    box.hidden = false;
    box.innerHTML = `<p class="lp-head"><b>${esc(t.language)}</b> <span class="dim">${esc(t.span)} · ${num(t.total).toLocaleString('en')} items</span></p>
      <p class="dim small">One course: it begins at ${esc((t.stages[0] || {}).level || '')} and moves on to the next level by itself as you learn.</p>
      ${t.addons.length ? `<p class="small lp-sub">Optional add-ons</p><div class="lp-addons">${t.addons.map((a) => `<button type="button" class="addon-pick" data-id="${esc(a.id)}" aria-pressed="false" ${a.units ? '' : 'disabled'}>
        <b>${esc(ADDON_NAME[a.addon] || a.title)}</b><span>${a.units ? `${esc(ADDON_NOTE[a.addon] || '')} · ${num(a.total)} ${a.addon === 'listen' ? 'conversations' : 'items'}` : 'Pictures coming soon'}</span></button>`).join('')}</div>` : ''}
      <button type="button" class="linkish small" data-unpick="${esc(t.id)}">Remove ${esc(t.language)}</button>`;
    sync();
  };
  root.addEventListener('click', (e) => {
    const t = e.target.closest('button'); if (!t || !root.contains(t)) return;
    if (t.classList.contains('lang-tile')) {
      const tr = trackFor(t.dataset.lang); if (!tr) return;
      if (!picked.has(tr.id)) { picked.add(tr.id); openLang = t.dataset.lang; }      // choosing a language takes up all of it
      else openLang = openLang === t.dataset.lang ? null : t.dataset.lang;
      paintLevels(); sync(); return;
    }
    if (t.matches('[data-unpick]')) {
      const tr = tracks.find((x) => x.id === t.dataset.unpick);
      if (tr) { picked.delete(tr.id); tr.addons.forEach((a) => picked.delete(a.id)); }
      openLang = null; paintLevels(); sync(); return;
    }
    if (t.classList.contains('addon-pick')) {
      const id = t.dataset.id; if (picked.has(id)) picked.delete(id); else picked.add(id);
      const tr = tracks.find((x) => x.addons.some((a) => a.id === id)); if (tr && picked.has(id)) picked.add(tr.id);
      sync(); return;
    }
    if (t.classList.contains('cert')) { const id = t.dataset.id; if (picked.has(id)) picked.delete(id); else picked.add(id); sync(); }
  });
  sync();
  $('#f-restore').onchange = (e) => { restoreFrom(e.target.files[0]); e.target.value = ''; };
  $('#f-restore-l').onkeydown = (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); $('#f-restore').click(); } };
  $('#f-go').onclick = async () => {
    const list = [...picked];
    if (!list.length) { $('#f-err').textContent = 'Choose at least one course to begin.'; return; }
    const res = await api('/api/setup', { courses: list });
    if (res.ok === false) { $('#f-err').textContent = res.error; return; }
    await refresh();
    document.body.classList.remove('setup');
    offerPlacement(list);
  };
}

/* ================= home ================= */
// New items today, said honestly: characters of a script unit count half, so a day of 8 holds 16 of them.
const newWord = (n, chars) => (num(chars) > 0 && num(chars) >= num(n) ? `new character${num(n) === 1 ? '' : 's'}` : 'new');
const newNote = (n, chars) => (num(chars) > 0 ? `${num(chars) >= num(n) ? 'Characters count' : `${num(chars)} of them are characters, which count`} half toward the day's new items.` : '');
// Japanese: an entry with a kanji spelling (l2_k, ex_k) shows it as the main line and the kana as its reading underneath.
const yomi = (kanji, kana) => (kanji ? `<span class="yomi" lang="ja">${esc(kana)}</span>` : '');
// Where a conversation unit is best taken: "A1 unit 10: Shopping".
const afterLabel = (a) => `${a.level ? `${esc(a.level)} ` : ''}unit ${num(a.n)}: ${esc(a.title)}`;
// A day given as YYYY-MM-DD, written out ("3 March 2027"); anything else comes back as it was (callers esc() it).
const longDay = (iso) => { const t = new Date(`${String(iso).slice(0, 10)}T12:00:00`); return Number.isNaN(t.getTime()) ? String(iso ?? '') : t.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' }); };
const ago = (ts) => { const s = Date.now() / 1000 - ts; if (s < 90) return 'now'; if (s < 3600) return `${Math.round(s / 60)}m`; if (s < 86400) return `${Math.round(s / 3600)}h`; return `${Math.round(s / 86400)}d`; };

const shortName = (c) => { const [a, b] = String(c.title).split(' — '); return c.kind === 'language' && b ? `${a} ${b.split(' ')[0]}` : a; };
// A language's levels are one course (a track, OV.tracks); conversations, picture lessons and swearing are its add-ons.
const ADDON_NAME = { talk: 'Conversations', pictures: 'Picture lessons', swear: 'Swearing & slang', listen: 'Listening' };
const ADDON_NOTE = { talk: 'Spoken exchanges', pictures: 'Words on pictures', swear: 'Opt-in: rude words, to understand real speech',
  listen: 'Conversations you hear before you read them' };
const trackOf = (id) => (OV.tracks || []).find((t) => t.id === id) || null;
const addonName = (c) => ADDON_NAME[c.addon] || String(c.title).split(' — ').pop();
const isStage = (c) => !!c.track && !c.addon;
// A course as the learner names it: "French · A2", "French · Conversations", "Security+". A level of a language is
// named by its own level, not the one the learner has reached: a review from A1 says A1 while new items come from A2.
function courseLabel(c) {
  const t = c.track ? trackOf(c.track) : null;
  if (!t) return shortName(c);
  return c.addon ? `${t.language} · ${addonName(c)}` : `${t.language} · ${c.level || t.level}`;
}
// A course's mark, for its ring: a letter of the language's own script, or the first letters of a certificate's name.
const LANG_MARK = { fr: 'é', es: 'ñ', zh: '中', ja: 'あ', ko: '한' };
const markOf = (lang, name) => LANG_MARK[String(lang || '').slice(0, 2)] || String(name || '').replace(/\s+/g, '').slice(0, 2);
// What you study: one line per enrolled language (its current level), one per add-on or other course.
// ``name`` and ``tag`` are the label in two parts ("Japanese" + "A1", "A+ Core 2" + "220-1202").
function studyLines() {
  const out = (OV.tracks || []).filter((t) => t.enrolled).map((t) => ({ id: t.id, label: `${t.language} · ${t.level}`, name: t.language, tag: t.level, lang: t.lang, mark: markOf(t.lang, t.language),
    due: t.due, new_left: t.new_left, new_chars: t.new_chars, seen: t.seen, total: t.total, mastered: t.mastered, track: t }));
  OV.courses.filter((c) => c.enrolled && !isStage(c)).forEach((c) => {
    const t = c.track ? trackOf(c.track) : null;
    const m = t ? null : /^(.*?)\s*\(([^)]+)\)$/.exec(shortName(c));
    const name = t ? t.language : m ? m[1] : shortName(c);
    out.push({ id: c.id, label: courseLabel(c), name, tag: t ? addonName(c) : m ? m[2] : '', lang: c.lang, mark: markOf(c.lang, name),
      due: c.due, new_left: c.new_left, new_chars: c.new_chars, seen: c.seen, total: c.total, mastered: c.mastered, course: c });
  });
  return out;
}

const endHoliday = async () => { await api('/api/holiday', { on: false }); go('/', false); };

// When there is next something to do, once today is done (the overview's next_days: 1 is tomorrow, null nothing at all).
const dayAhead = (n) => new Date(Date.now() + num(n) * 86400000).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' });
const nextNote = (n) => (n == null ? 'Nothing is scheduled.' : num(n) <= 1 ? 'Nothing more is due until tomorrow.'
  : `Nothing more is due until ${esc(dayAhead(n))}, in ${num(n)} days.`);
// A large backlog (engine.big_backlog), in one sentence: while new items wait, and how many sessions of the learner's own
// size the reviews are. Nothing is said about why there are so many.
// An exam's light day (pace.py): that course's reviews today are capped, and Home's count holds only those.
const lightNote = (ls) => (ls || []).map((l) => `<p class="hero-note light-note">Your ${esc(l.name)} exam is ${l.today ? 'today' : 'tomorrow'}: ${num(l.light)} reviews today${l.today ? '' : ` and ${num(l.light)} on the exam day`}, the rest wait until after it.</p>`).join('');
const backlogNote = (bl) => `New items wait while more than ${num(bl.limit)} reviews are due: the ${num(bl.due)} due now are about ${num(bl.sessions)} sessions of ${num(bl.size)}.`;
// A course with nothing left to introduce: every item has been met, and only its reviews go on. Said in one plain
// sentence where the course is shown; nothing more is offered of it that does not exist (no "Study 0", no "Learn more").
const allLearned = (o) => num(o.total) > 0 && num(o.seen) >= num(o.total);
const LEARNED = 'You have learned everything in this course. Its reviews go on, so that it stays learned.';
// Is there still something to learn in a course being studied (a language or a course of its own: the ones "Learn 5 more today" is for)?
const moreToLearn = () => (OV.tracks || []).some((t) => t.enrolled && !allLearned(t)) || OV.courses.some((c) => c.enrolled && !c.track && !allLearned(c));
// What a course with nothing to do today says of itself. "Done today" is never said of one that is waiting, has not
// begun or has no more to give. (``c``: a line of studyLines; an add-on carries its course, with hold / listen / silent.)
function restNote(c) {
  const k = c.course || {};
  if (k.silent) return `Needs a ${esc(k.language || 'local')} voice on this device`;
  if (k.hold && k.hold.held && k.hold.after) return `${num(c.seen) ? 'Its next unit opens' : 'Waiting: it opens'} after ${afterLabel(k.hold.after)}`;
  if (k.listen && k.listen.wait && !num(k.listen.ready)) return `Waiting: the next conversation opens when you know ${num(k.listen.need)}% of its words (${num(k.listen.wait.share)}% now)`;
  if (allLearned(c)) return 'All learned: nothing to review today';
  if (OV.today.backlog) return 'New items wait for the reviews';
  if (!num(c.seen)) return 'Nothing learned yet';
  return 'Done today';
}

// Which palette is on the page (look.js sets it on <html> before the first paint).
const lookNow = () => (window.studyLook ? window.studyLook.now() : 'day');

function todayPanel(date) {
  const t = OV.today, g = OV.streak;
  const mine = OV.courses.filter((c) => c.enrolled);
  const work = t.due + t.new_left;
  let head, sub, btn;
  if (!mine.length) {
    head = 'Choose a course'; sub = '<p>You are not studying anything yet. Pick a course in the Library to begin.</p>';
    btn = '<a class="btn primary big" href="/library" data-link>Open the Library</a>';
  } else if (g.holiday) {
    head = 'You are on holiday';
    sub = '<p>Your study streak is frozen until you return. Studying ends the holiday.</p>';
    btn = '<button class="btn primary big" data-act="end-holiday">End the holiday</button>';
  } else if (work > 0) {
    // A large backlog (the learner has been away): new items wait, so no count of them is shown unless some were asked for.
    const bl = t.backlog;
    head = g.studied_today ? 'More, if you like' : 'Today';
    sub = `<div class="counts"><span class="count"><b class="num">${num(t.due)}</b><span>to review</span></span>${bl && !t.new_left ? '' : `<span class="count new"><b class="num">${t.new_left}</b><span>${newWord(t.new_left, t.new_chars)}</span></span>`}</div>${t.new_chars ? `<p class="hero-note">${newNote(t.new_left, t.new_chars)}</p>` : ''}${bl ? `<p class="hero-note" id="backlog-note">${backlogNote(bl)}</p>` : ''}${lightNote(t.light)}`;
    btn = `<a class="btn primary big" href="/study" data-link data-enter>${g.studied_today ? 'Keep studying' : 'Start studying'}<span class="kbd">Enter</span></a>`;
  } else {
    head = g.studied_today ? 'Done for today' : 'Nothing is due today';
    sub = `<p>${nextNote(t.next_days)} Read something, or practise your weakest items.</p>${lightNote(t.light)}`;
    btn = '<a class="btn primary big" href="/study?practice=1" data-link>Practise weak items</a>';
  }
  const extras = [OV.mistakes ? `<a href="/study?kind=mistakes" data-link>Put right ${num(OV.mistakes)} mistake${num(OV.mistakes) === 1 ? '' : 's'}</a>` : '',
    OV.can_listen && hasSpeech() ? '<a href="/study?kind=listen" data-link>Listening practice</a>' : ''].filter(Boolean).join('');
  const risk = g.at_risk && !g.holiday && work > 0 ? `<p class="risk">Study today to keep your ${num(g.streak)}-day streak${g.grace ? ` (${num(g.grace)} rest day${g.grace > 1 ? 's' : ''} in reserve)` : ''}.</p>` : '';
  return `<section class="today hero ${work > 0 && mine.length && !g.holiday ? 'work' : 'idle'}"><div class="hero-text"><h1>${head}</h1><p class="date">${esc(date)}</p>${sub}${risk}
    <div class="row today-act">${btn}${extras ? `<span class="links">${extras}</span>` : ''}</div></div><div class="hero-art" aria-hidden="true"></div></section>`;
}

// The picture on Home: a still life by day (inside the block), Neptune by night (behind the page, running off its corner).
// Each is drawn by draw.js unless the owner has painted it (static/art/home_day.webp, home_night.webp; the overview's
// home_art names the ones that are there). A painted still life carries no course mark: its top card stays blank.
const HOME_PIC = { day: '/art/home_day.webp', night: '/art/home_night.webp' };
let homeMark = ['', ''];
function homeArt() {
  const home = view.querySelector('.home'); if (!home) return;
  const look = lookNow(); const night = look === 'night';
  const slot = home.querySelector('.hero-art'); const sky = home.querySelector('.sky');
  const drawn = () => {
    if (slot) slot.innerHTML = night ? '' : stillLife(homeMark[0], homeMark[1]);
    if (sky) { sky.textContent = ''; if (night) sky.appendChild(neptune()); }
  };
  if (!OV || !Array.isArray(OV.home_art) || !OV.home_art.includes(look)) { drawn(); return; }
  const img = new Image();
  img.className = night ? 'neptune' : 'still'; img.alt = ''; img.decoding = 'async'; img.draggable = false;
  img.onload = () => img.classList.add('on');
  img.onerror = () => { if (img.isConnected) drawn(); };          // the file went away: the drawn one takes its place
  img.src = HOME_PIC[look];
  if (slot) slot.textContent = '';
  if (sky) sky.textContent = '';
  const into = night ? sky : slot; if (into) into.appendChild(img);
}
document.addEventListener('lookchange', homeArt);

// The streak: the number, the week as seven pebbles (seven moons by night), three plain facts. "This week" counts the
// days marked for the streak, the pebbles: a day studied, or one with nothing scheduled (streak.credit_rest_day).
// Progress counts something else and says so: the days with study time.
function streakBand() {
  const g = OV.streak; const wk = g.week || {}; const n = num(g.streak);
  return `<section class="streak" aria-label="Your streak"><p class="st-n"><b class="num">${n}</b><span>day${n === 1 ? '' : 's'} in a row</span></p>
      ${week(wk.marks, wk.today)}
      <dl class="facts">
        <div><dt>Best</dt><dd class="num">${num(g.best)} day${num(g.best) === 1 ? '' : 's'}</dd></div>
        <div><dt>This week</dt><dd class="num">${num(wk.days) > num(wk.goal)
    ? `${num(wk.days)} days marked (goal ${num(wk.goal)})`
    : `${num(wk.days)} of ${num(wk.goal)} days marked`}</dd></div>
        <div><dt>Today</dt><dd class="num">${num(OV.today.answers)} answer${num(OV.today.answers) === 1 ? '' : 's'}</dd></div>
      </dl></section>`;
}

// This device's date reads wrong against the answers on record (clock.py; OV.clock): Home says which way, by how
// much and what to check. Until the learner has settled it (the date put right, or "The date is right"), answers
// are checked but nothing is scheduled against that date.
function clockNote() {
  const c = OV.clock; if (!c || !c.state) return '';
  const day = (iso) => esc(longDay(iso));
  const n = num(c.days); const days = `${n} day${n === 1 ? '' : 's'}`; const late = num(c.cards);
  const body = c.state === 'behind'
    ? `<p>This device says today is <b>${day(c.today)}</b>, but your last answers are dated <b>${day(c.then)}</b>, ${days} later.</p>
      <p>If today's date is wrong, put it right in this device's date and time settings and come back. If it is right, the date was wrong when those answers were given${late ? `: ${late} item${late === 1 ? '' : 's'} will not come back until then` : ''}. To undo that day, restore the automatic copy from before it (Progress, Backup).</p>`
    : `<p>This device says today is <b>${day(c.today)}</b>: ${days} after your last answer, on <b>${day(c.then)}</b>.</p>
      <p>If you have been away that long, say so and carry on. If not, put the date right in this device's date and time settings and come back.</p>`;
  return `<section class="panel clock-note" role="status"><h2>Check the date</h2>${body}
    <p>Until this is settled you can still study, but answers are only checked: nothing is rescheduled and the day is not counted.</p>
    <div class="row"><button type="button" class="btn" data-act="clock-ok">The date is right</button></div></section>`;
}

/* The home page: what is due today, the streak and its week, your courses. */
function renderHome() {
  const lines = studyLines();
  const date = new Date().toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' });
  const todo = (c) => num(c.due) + num(c.new_left);
  // What has work today comes first, as cards (three at most); everything else is a line in the ledger.
  const busy = lines.filter((c) => todo(c) > 0).sort((a, b) => todo(b) - todo(a));
  const cards = busy.slice(0, 3);
  if (lines.length <= 3) lines.forEach((c) => { if (!cards.includes(c)) cards.push(c); });
  const rest = lines.filter((c) => !cards.includes(c)).sort((a, b) => todo(b) - todo(a));
  homeMark = cards.length ? [cards[0].mark, cards[0].lang] : lines.length ? [lines[0].mark, lines[0].lang] : ['', ''];
  const title = (c) => `${esc(c.name)}${c.tag ? `<small${String(c.tag).length > 3 ? ' class="own"' : ''}>${esc(c.tag)}</small>` : ''}`;
  const counts = (c) => `${num(c.due) ? `<div><b class="num">${num(c.due)}</b>due</div>` : ''}${num(c.new_left) ? `<div><b class="num">${num(c.new_left)}</b>${newWord(c.new_left, c.new_chars)}</div>` : ''}`;
  const card = (c) => {
    const inner = `<div class="cc-top"><div><h3>${title(c)}</h3><p class="num"><b>${num(c.seen)}</b> of ${num(c.total)} learned<br><b>${num(c.mastered)}</b> mastered</p></div>
        <span class="cc-ring">${ring(c.seen, c.mastered, c.total, { glyph: c.mark, lang: c.lang, label: false })}</span></div>
      <div class="cc-nums">${todo(c) ? counts(c) : `<div class="cc-done">${restNote(c)}</div>`}</div>`;
    return `<li class="course-row">${todo(c) ? `<a href="/study?course=${encodeURIComponent(c.id)}" data-link>${inner}</a>` : `<div class="cc-box">${inner}</div>`}</li>`;
  };
  // a ledger line: the course (its name opens its session when there is work), then its numbers in columns
  const line = (c) => `<tr class="course-row${todo(c) ? '' : ' rest'}"><td class="lg-ring">${ring(c.seen, c.mastered, c.total, { glyph: c.mark, lang: c.lang, label: false })}</td>
      <th scope="row" class="lg-name">${todo(c) ? `<a href="/study?course=${encodeURIComponent(c.id)}" data-link>${title(c)}</a>` : title(c)}</th>
      <td class="num"><b>${num(c.seen)}</b> <span class="dim">of ${num(c.total)}</span></td><td class="num lg-m">${num(c.mastered)}</td>
      ${todo(c) ? `<td class="num lg-d">${num(c.due) || ''}</td><td class="num lg-n">${num(c.new_left) || ''}${num(c.new_left) && newWord(c.new_left, c.new_chars) !== 'new' ? ' <small>characters</small>' : ''}</td>`
    : `<td colspan="2" class="lg-done dim">${restNote(c)}</td>`}</tr>`;
  view.innerHTML = `${clockNote()}<div class="home"><div class="sky" aria-hidden="true"></div>
    ${todayPanel(date)}
    ${streakBand()}
    ${lines.length ? `<section class="courses"><h2 class="sr">Your courses</h2>
      ${cards.length ? `<ul class="course-list cards k${cards.length}">${cards.map(card).join('')}</ul>` : ''}
      ${rest.length ? `<table class="ledger"><thead><tr><td></td><th scope="col">${cards.length ? 'Also studying' : 'Course'}</th><th scope="col">learned</th><th scope="col" class="lg-m">mastered</th><th scope="col">due</th><th scope="col">new</th></tr></thead>
        <tbody>${rest.map(line).join('')}</tbody></table>` : ''}</section>` : ''}
  </div>`;
  homeArt();
  view.querySelectorAll('[data-act="end-holiday"]').forEach((un) => { un.onclick = endHoliday; });
  view.querySelectorAll('[data-act="clock-ok"]').forEach((b) => { b.onclick = async () => { await api('/api/clock', {}); go('/', false); }; });
  // Enter starts today's session, unless a link or a button has the focus (it then does its own thing)
  keyHandler = (e) => {
    if (e.key !== 'Enter' || (e.target.closest && e.target.closest('a, button, input, select, textarea, summary'))) return;
    const cta = view.querySelector('[data-enter]'); if (cta) { e.preventDefault(); cta.click(); }
  };
}

/* ================= placement ================= */
// When a certificate's test stops, as the page says it: engine.PLACEMENT_BLANK and PLACEMENT_MAX_QUESTIONS (a test compares them).
const PLACEMENT = { blank: 3, cap: 60 };
function offerPlacement(ids) {
  // One test per language (it walks on through the levels) and one per other course.
  const placed = OV.placements || {};
  const rows = [];
  for (const t of OV.tracks || []) {
    if (!ids.includes(t.id) && !t.stages.some((x) => ids.includes(x.id))) continue;
    rows.push({ id: t.id, title: `Find your ${t.language} level`, p: t.placement, lang: t.language,
      sub: `${t.span} · ${num(t.units)} units. It starts at ${t.level} and goes on to the next level only if you know all of this one.` });
  }
  for (const c of OV.courses) {
    if (!ids.includes(c.id) || c.track || !c.units.length) continue;
    // what the test can reach is the server's own count (engine._placement_units: a cap of questions, no hands-on unit)
    const reach = c.place_units == null ? c.units.length : num(c.place_units);
    rows.push({ id: c.id, title: c.title, p: placed[c.id], cert: c.kind !== 'language',
      sub: reach < c.units.length ? `${num(c.units.length)} units. The test reaches the first ${num(reach)}; the rest you then learn in order.` : `${num(c.units.length)} units` });
  }
  const line = (r) => {
    if (!r.p) return `<span class="dim small">${esc(r.sub)}</span>`;
    const where = r.p.level ? `, you start at ${esc(r.lang)} ${esc(r.p.level)}` : '';
    return `<span class="dim small">Tested: ${num(r.p.right)}/${num(r.p.asked)} right, ${num(r.p.passed_units)} unit${num(r.p.passed_units) === 1 ? '' : 's'} passed${where}</span>`;
  };
  const todo = rows.filter((r) => !r.p);
  // what the test does, said for the kinds of course on this page (a language is a ladder; a certificate is not)
  const how = `${rows.some((r) => r.lang) ? ' A language test stops at your level: the first two units in a row that you do not pass.' : ''}${rows.some((r) => r.cert)
    ? ` A certificate test stops after ${num(PLACEMENT.blank)} units in a row with nothing right; once you pass a unit, it goes on through the units in order, ${num(PLACEMENT.cap)} questions at most, so it may stop before the end of a long course.` : ''}`;
  view.innerHTML = `<div class="found"><h1>${todo.length ? 'Find your level' : 'Your levels are set'}</h1>
    <p class="dim">A placement test asks two or three questions about each unit, in order.${how} Press “I don't know” rather than guess. The items of a unit you pass are skipped in study (they come back as reviews, so a lucky guess is caught). You can test again later from the Library.</p>
    ${rows.map((r) => `<div class="place-row ${r.p ? 'done' : 'test'}"><span class="grow"><b>${esc(r.title)}</b><br>${line(r)}</span>
      ${r.p ? '<span class="tag">Done</span>' : `<button class="btn primary" data-place="${esc(r.id)}">Take the test</button>`}</div>`).join('')}
    <div class="foot"><button class="btn ${todo.length ? '' : 'primary'} big" id="pl-skip">${todo.length ? 'Skip the tests and start from the beginning' : 'Continue'}</button></div></div>`;
  view.querySelectorAll('[data-place]').forEach((b) => { b.onclick = () => runPlacement(b.dataset.place, () => offerPlacement(ids)); });
  $('#pl-skip').onclick = () => go('/', false);
}

async function runPlacement(course, done, only) {      // only: a unit's id, to test out of that unit alone (its page)
  const first = await api('/api/placement/start', only ? { course, only } : { course });
  if (first.ok === false) { toast(first.error); return; }
  document.body.classList.add('in-session');
  let over = false;
  leaveGuard = async () => over || confirm('Stop the placement test? What you have proven so far is kept.');
  const tr = trackOf(course);
  const title = tr ? tr.language : (OV.courses.find((c) => c.id === course) || {}).title || '';
  const block = (b) => {
    const qs = b.questions; const answers = qs.map(() => null); let cur = 0; let sending = false;
    const draw = () => {
      const q = qs[cur];
      view.innerHTML = `<div class="session"><div class="top"><button aria-label="Stop the test" id="pl-exit">Stop</button><span class="where">${esc(title)} <span>placement</span></span>
          <div class="bar"><i style="width:${Math.round(100 * (num(b.step) - 1) / Math.max(num(b.units), 1))}%"></i></div><span class="tally num">unit <b>${num(b.step)}</b> of ${num(b.units)}</span></div>
        <div class="ex"><p class="ask">${b.level ? `${esc(b.level)} · ` : ''}${esc(b.unit_title)}: ${esc(q.ask || '')}</p>
          ${questionHtml(q, answers[cur], 'pl')}
          <div class="foot"><div class="row"><button class="btn grow" id="pl-idk">I don't know</button><button class="btn primary big grow" id="pl-next">Next</button></div></div></div></div>`;
      $('#pl-exit').onclick = async () => { if (await leaveGuard()) { over = true; leaveGuard = null; document.body.classList.remove('in-session'); (done || (() => go('/library', false)))(); } };
      const read = bindQuestion(q, answers[cur], (v) => { answers[cur] = v; });
      const advance = async (skip) => {
        if (sending) return;                       // a double tap must not answer the next block
        answers[cur] = skip ? null : read();
        if (cur < qs.length - 1) { cur += 1; draw(); return; }
        sending = true;
        const res = await api('/api/placement/answer', { placement: first.placement, unit: b.unit, answers });
        sending = false;
        if (res.ok === false) { toast(res.error); return; }
        if (!res.done) { block(res); return; }
        over = true; leaveGuard = null; document.body.classList.remove('in-session');
        await refresh();
        if (res.only) {
          view.innerHTML = `<div class="session summary"><h1>${res.passed_unit ? 'You tested out of this unit' : 'Not this time'}</h1>
            <p class="dim">${esc(res.unit_title)}: ${num(res.right)} of ${num(res.asked)} right.</p>
            <p>${res.passed_unit ? `${num(res.placed)} item${num(res.placed) === 1 ? '' : 's'} skipped. Each returns once for a quick check over the next two weeks.` : 'The unit stays as it was: you will learn it in the usual way. You can try again.'}</p>
            <div class="foot"><button class="btn primary big" id="pl-done">Continue</button></div></div>`;
          $('#pl-done').onclick = () => done(); $('#pl-done').focus();
          return;
        }
        view.innerHTML = `<div class="session summary"><h1>${res.passed_units ? 'Your level is found' : 'You start at the beginning'}</h1>
          <p class="dim">${esc(title)}${num(res.early) ? `. The test stopped early: nothing right in ${num(res.early)} units in a row.` : ''}</p>
          <div class="gains"><div><b class="num">${num(res.passed_units)}/${num(res.units)}</b><span>units passed</span></div><div><b class="num">${num(res.placed)}</b><span>items skipped</span></div>
            <div><b class="num">${num(res.right)}/${num(res.asked)}</b><span>answered right</span></div></div>
          <p>${res.start_at ? `You will start at <b>${res.level ? `${esc(title)} ${esc(res.level)}: ` : ''}${esc(res.start_at)}</b>.` : 'You tested out of the whole course. It will come back as reviews.'}
            ${res.placed ? ' The items you skipped return for a quick check over the next two weeks.' : ''}</p>
          <div class="foot"><button class="btn primary big" id="pl-done">Continue</button></div></div>`;
        $('#pl-done').onclick = () => (done || (() => go('/library', false)))();
      };
      $('#pl-next').onclick = () => advance(false);
      $('#pl-idk').onclick = () => advance(true);
    };
    draw();
  };
  block(first);
  window.scrollTo(0, 0);        // (the Library may have been scrolled)
}

/* A question with no feedback (placement, tests): text box, single choice, choose-N, put-in-order or hands-on. */
function questionHtml(q, value, idp) {
  if (HANDS.has(q.mode)) return handsHtml(q, value);          // a table, a log, a match or a terminal (hands.js)
  const long = (q.prompt || '').length > 90;
  const head = `${q.picture ? figure(q.picture, q.pins, { buttons: false }) : ''}<div class="prompt ${long ? 'long' : ''} ${q.big ? 'big' : ''}" lang="${esc(q.lang || '')}">${esc(q.prompt || '')}</div>${q.rom ? `<div class="rom">${esc(q.rom)}</div>` : ''}${q.sub ? `<div class="sub">${esc(q.sub)}${yomi(q.sub_kana, q.sub_kana)}</div>` : ''}`;
  if (q.mode === 'order') {
    const picked = Array.isArray(value) ? value : [];
    return `${head}<p class="dim small">Tap the steps in the order they happen. Tap a numbered step to take it back.</p>
      <div class="opts">${q.steps.map((c, i) => { const at = picked.indexOf(c); return `<button class="opt ${at >= 0 ? 'picked' : ''}" data-step="${i}"><kbd>${at >= 0 ? at + 1 : ''}</kbd><span>${esc(c)}</span></button>`; }).join('')}</div>`;
  }
  if (q.mode === 'multi') {
    const picked = Array.isArray(value) ? value : [];
    return `${head}<p class="dim small">Choose ${num(q.pick)}.</p>
      <div class="opts">${q.choices.map((c, i) => `<button class="opt ${picked.includes(c) ? 'picked' : ''}" data-multi="${i}"><kbd>${picked.includes(c) ? '✓' : ''}</kbd><span>${esc(c)}</span></button>`).join('')}</div>`;
  }
  if (isTyped(q.mode)) {
    const accents = ACCENTS[(q.lang || '').slice(0, 2)] || [];
    return `${head}<div class="typed"><input type="text" id="${idp}-in" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" value="${esc(typeof value === 'string' ? value : '')}" aria-label="Your answer">
      ${accents.length ? `<div class="accents">${accents.map((a) => `<button type="button" data-acc="${a}" tabindex="-1">${a}</button>`).join('')}</div>` : ''}</div>`;
  }
  return `${head}<div class="opts">${q.choices.map((c, i) => `<button class="opt ${value === c ? 'picked' : ''}" data-i="${i}"><kbd>${i + 1}</kbd><span>${esc(c)}</span></button>`).join('')}</div>`;
}

/* Wire a questionHtml() block; returns a function that reads the current answer. */
function bindQuestion(q, value, onChange) {
  if (HANDS.has(q.mode)) return bindHands(q, view, value, onChange, { api, toast });
  let cur = Array.isArray(value) ? value.slice() : value;
  const repaint = (sel, isOn, label) => view.querySelectorAll(sel).forEach((b) => {
    const text = b.querySelector('span').textContent; b.classList.toggle('picked', isOn(text)); b.querySelector('kbd').textContent = label(text);
  });
  if (q.mode === 'order' || q.mode === 'multi') {
    cur = Array.isArray(cur) ? cur : [];
    const sel = q.mode === 'order' ? '[data-step]' : '[data-multi]';
    view.querySelectorAll(sel).forEach((b) => {
      b.onclick = () => {
        const text = b.querySelector('span').textContent;
        if (cur.includes(text)) cur = cur.filter((x) => x !== text);
        else if (q.mode === 'order' || cur.length < num(q.pick)) cur.push(text);
        repaint(sel, (t) => cur.includes(t), (t) => (q.mode === 'order' ? (cur.indexOf(t) >= 0 ? cur.indexOf(t) + 1 : '') : (cur.includes(t) ? '✓' : '')));
        onChange(cur.length ? cur.slice() : null);
      };
    });
    return () => (cur.length ? cur.slice() : null);
  }
  const inp = view.querySelector('.typed input');
  if (inp) {
    inp.focus();
    inp.oninput = () => onChange(inp.value.trim() || null);
    view.querySelectorAll('[data-acc]').forEach((b) => {
      b.onclick = () => { const at = inp.selectionStart ?? inp.value.length; inp.value = inp.value.slice(0, at) + b.dataset.acc + inp.value.slice(inp.selectionEnd ?? at); inp.focus(); inp.setSelectionRange(at + 1, at + 1); onChange(inp.value.trim() || null); };
    });
    return () => inp.value.trim() || null;
  }
  view.querySelectorAll('.opt[data-i]').forEach((b) => {
    b.onclick = () => { cur = q.choices[+b.dataset.i]; view.querySelectorAll('.opt[data-i]').forEach((o) => o.classList.toggle('picked', o === b)); onChange(cur); };
  });
  return () => cur || null;
}

/* ================= study session ================= */
const ACCENTS = { fr: 'é è ê à ç ù â î ô û ë ï œ'.split(' '), es: 'á é í ó ú ñ ü ¿ ¡'.split(' '),
  zh: 'ā á ǎ à ē é ě è ī í ǐ ì ō ó ǒ ò ū ú ǔ ù ǖ ǘ ǚ ǜ'.split(' ') };   // (none for Japanese: rōmaji is typed as the kana are written, gakkou, and a macron is not accepted)
const TYPED = new Set(['type_l2', 'listen', 'cloze_type', 'build_l2', 'glyph_type']);
// a card reviewed in another session (another tab) since this one opened: this answer is practice (engine.answer)
const ELSEWHERE = 'Already reviewed in another session since this one began: practice only, its schedule does not change.';
const TILES = new Set(['build_l2']);
// A question answered by typing: the typed modes, and one line of a conversation asked on its own (placement, tests).
const isTyped = (m) => TYPED.has(m) || /^line:\d+$/.test(String(m));

async function renderStudy(params) {
  const practice = params && params.get('practice') === '1';
  const course = (params && params.get('course')) || '';
  view.innerHTML = '<p class="loading">Preparing your session…</p>';
  const kind = params && ['mistakes', 'sure', 'listen', 'read', 'weak', 'contrast'].includes(params.get('kind')) ? params.get('kind') : '';
  const s = kind === 'contrast' ? await contrastSession(api, course, params.get('set'))      // a contrast set's practice (contrast.js)
    : await api('/api/session', { course, practice, kind, voices: heardLangs() });
  if (!s.exercises || !s.exercises.length) {
    const t = OV.today;
    const quiet = OV.courses.find((c) => c.id === course && c.addon === 'listen' && c.enrolled && c.silent);
    if (quiet && !kind) {                       // the Listening add-on on a device with no voice for the language
      view.innerHTML = `<div class="summary empty left"><div class="panel ls-novoice">${noVoiceHtml(quiet.lang, quiet.language)}</div>
        <div class="row center"><a class="btn primary" href="/study?kind=read&course=${encodeURIComponent(quiet.id)}" data-link>Read the next conversation instead</a><a class="btn" href="/library" data-link>Library</a></div></div>`;
      return;
    }
    // Asked of one course (a language, or a course of its own), or of everything studied: is it all learned?
    const one = course ? (trackOf(course) || OV.courses.find((c) => c.id === course)) : null;
    const lines = studyLines();
    const spent = one ? allLearned(one) : lines.length > 0 && lines.every(allLearned);
    view.innerHTML = `<div class="summary empty"><h1>${kind ? 'Nothing here yet' : practice ? 'Nothing to practise yet' : 'Nothing is due'}</h1>
      <p class="dim">${kind ? esc(s.error || '') : practice ? 'Practice draws on items you have already learned. Finish a first session and come back.'
        : spent ? `${one ? LEARNED : 'You have learned everything in your courses. The reviews go on, so that it stays learned.'}${one ? '' : ` ${nextNote(t.next_days)}`}`
        : t.backlog ? backlogNote(t.backlog)
          : (t.sessions ? 'You have finished today\'s reviews and new items. They will return when your memory needs them.' : one ? 'There is nothing scheduled in this course right now.' : nextNote(t.next_days))}</p>
      <div class="row center">
        ${!practice && OV.courses.some((c) => c.seen > 0) ? '<a class="btn" href="/study?practice=1" data-link>Practise weak items</a>' : ''}
        ${!practice && moreToLearn() ? '<a class="btn" href="/library" data-link>Learn more today</a>' : ''}
        <a class="btn primary" href="/" data-link>Home</a></div></div>`;
    return;
  }
  runSession(s);
}

function runSession(s) {
  document.body.classList.add('in-session');
  const queue = s.exercises.slice();
  const notes = (s.notes || []).slice();
  let total = queue.filter((e) => e.mode !== 'intro').length;
  // A new item's second look later in the session (ex.echo) is practice: it is not tallied, and it is dropped when
  // the first answer was a miss (that item already comes back "once more" until it is right) or was typed as a claim.
  const dropEcho = (item) => { for (let i = queue.length - 1; i >= 0; i -= 1) if (queue[i].echo && queue[i].item === item) { queue.splice(i, 1); total -= 1; } };
  const tag = (ex) => (ex.retry ? ' <span class="tag">once more</span>' : ex.echo ? ' <span class="tag">practice</span>' : '');
  // A card set aside from its marked answer (asideHtml / bindAside below): whatever the session still held for it goes
  // (its second look, its "once more"; of a picture's pins asked together, that pin and its word), and the session
  // moves on. The answer already given stays as the server graded it.
  const dropCard = (item, word) => {
    for (let i = queue.length - 1; i >= 0; i -= 1) {
      const q = queue[i];
      if (q.mode === 'pic_drag' && q.pins) {
        if (!q.pins.some((x) => x.item === item)) continue;
        q.pins = q.pins.filter((x) => x.item !== item);
        const k = (q.chips || []).findIndex((c) => c.l2 === word); if (k >= 0) q.chips.splice(k, 1);
        if (q.pins.length) { q.item = q.pins[0].item; continue; }
      } else if (q.item !== item || (q.mode === 'intro' && q.card && q.card.type === 'picture')) continue;
      queue.splice(i, 1); if (q.mode !== 'intro') total -= 1;
    }
  };
  const setAside = (cards) => bindAside(view.querySelector('.aside'), cards, (card) => { dropCard(card.item, card.label); next(); });
  const st = { done: 0, first: 0, correct: 0, start: Date.now(), events: [], finished: false };
  leaveGuard = async () => {
    if (st.finished || !st.first) return true;
    if (!confirm(unsaved ? 'Leave this session? Your progress is not being saved right now (the notice at the top says why): keep the app open until a save works.' : 'Leave this session? Your answers so far are saved.')) return false;
    await finish(true); return true;
  };
  // The session is gone (the app was restarted: sessions live in memory): one plain panel in place of the question,
  // never a toast on every Check. The answers given before it are saved, and its day is counted (engine.overview).
  const here = location.pathname + location.search;
  const gone = () => {
    st.finished = true; leaveGuard = null; keyHandler = null;
    view.innerHTML = `<div class="session summary"><h1>This session ended</h1>
      <p class="dim">${esc(appName())} was restarted, so this session ended. Your answers before that are saved.</p>
      <div class="foot row"><button class="btn primary big" id="s-new">Start a new session</button><button class="btn big" id="s-home">Home</button></div></div>`;
    $('#s-new').onclick = () => go(here.startsWith('/study') ? here : '/study');
    $('#s-home').onclick = () => go('/');
    $('#s-new').focus();
  };
  // An answer refused: the session gone (above), or the card gone (a word deleted from My words while this session
  // was open: skipped quietly). Anything else is said in a toast. True when the session cannot go on with this card.
  const refused = (res, ex) => {
    const e = String((res && res.error) || '');
    if (/has expired/.test(e)) { gone(); return true; }
    if (e === 'unknown item' && ex) { dropCard(ex.item); if (ex.mode !== 'intro') total -= 1; next(); return true; }
    toast(e || 'That answer could not be checked.');
    return false;
  };
  let cur = null;               // the exercise on the page: the top line says which course and unit it is from
  const where = () => {
    const c = cur && OV.courses.find((x) => x.id === cur.course); if (!c) return '';
    const u = (c.units || []).find((x) => x.id === cur.unit);
    return `<span class="where">${esc(courseLabel(c))}${u ? ` <span>${esc(u.title)}</span>` : ''}</span>`;
  };
  // The date reads wrong (OV.clock, clock.py): answers here are only checked. Said on every exercise, not only on Home.
  const held = !s.practice && OV && OV.clock && OV.clock.state
    ? '<p class="notice held-note" role="status">This device\'s date looks wrong, so these answers are only checked: nothing is rescheduled and the day is not counted. Home says what to check.</p>' : '';
  const shell = (inner) => {
    view.innerHTML = `<div class="session"><div class="top"><button aria-label="Leave session" id="s-exit">Leave</button>${where()}
      <div class="bar" role="progressbar" aria-valuemin="0" aria-valuemax="${total}" aria-valuenow="${st.done}"><i style="width:${Math.round(100 * st.done / Math.max(total, 1))}%"></i></div>
      <span class="tally num"><b>${st.done}</b> of ${total}</span></div>${held}<div class="ex">${inner}</div></div>`;
    $('#s-exit').onclick = () => go('/');
  };
  const sayBtn = (text, lang, cls = '') => (canSpeak(lang) ? `<button class="say ${cls}" data-say="${esc(text)}" data-lang="${esc(lang)}" aria-label="Play audio">${ICON.sound}</button>` : '');
  const bindSay = () => view.querySelectorAll('[data-say]').forEach((b) => { b.onclick = () => speak(b.dataset.say, b.dataset.lang); });

  async function finish(silent) {
    if (st.finished) return null; st.finished = true;
    const body = { session: s.session, secs: Math.round((Date.now() - st.start) / 1000) };
    let res = await api('/api/session/finish', body);
    if (res.ok === false) res = await api('/api/session/finish', body);      // one retry on a dropped connection
    if (silent) return res;
    if (res.ok === false && /has expired/.test(res.error || '')) { gone(); return res; }   // nothing to try again
    if (res.ok === false) {
      leaveGuard = null;
      view.innerHTML = `<div class="session summary"><h1>${unsaved ? 'Your answers are not saved yet' : 'Your answers are saved'}</h1>
        <p class="dim">The session could not be closed, so it has not been counted for today yet: ${esc(res.error)}</p>
        <div class="foot"><button class="btn primary big" id="s-again">Try again</button></div></div>`;
      $('#s-again').onclick = () => { st.finished = false; finish(false); };
      return res;
    }
    summary(res);
    return res;
  }

  function summary(res) {
    leaveGuard = null;
    const acc = st.first ? Math.round(100 * st.correct / st.first) : 0;
    const events = [...st.events, ...((res && res.events) || [])];
    // the course of this session that still has something new to learn (none after practice, or with reviews still waiting)
    const last = [...s.exercises].reverse().find((e) => e.course);
    const lc = last && !s.practice && s.kind !== 'read' && !(res && res.due_left > 0) ? OV.courses.find((c) => c.id === last.course) : null;
    const whole = lc && ((lc.track && trackOf(lc.track)) || lc);            // a language's levels are one course: its next level counts
    const moreOf = lc && !lc.final && num(whole.seen) < num(whole.total) ? lc.id : '';
    view.innerHTML = `<div class="session summary"><h1>${s.kind === 'read' ? 'Read, not heard' : s.practice ? 'Practice complete' : 'Session complete'}</h1>
      ${res && res.problem ? `<p class="notice bad" role="alert"><b>This session is not saved yet.</b> ${esc(res.problem)}</p>` : ''}
      <p class="dim">${acc >= 90 ? 'Clean recall.' : acc >= 70 ? 'Solid work. The misses will come back until they stick.' : 'A hard session is where memory is built. The misses come back until they stick.'}</p>
      <div class="gains"><div><b class="num">${acc}%</b><span>right first time</span></div><div><b class="num">${num(st.first)}</b><span>answered</span></div>${res && res.streak ? `<div id="s-streak"><b class="num">${num(res.streak)}</b><span>day streak</span></div>` : ''}</div>
      ${res && res.counted === false && !s.practice && !res.held ? '<p class="dim small">Finish a whole session for it to count toward your streak.</p>' : ''}
      <div id="s-week"></div>
      ${events.length ? `<ul class="list panel">${events.map((e) => `<li>${esc(e.text)}</li>`).join('')}</ul>` : ''}
      <div class="foot"><div class="row">
        ${res && res.due_left > 0 && !s.practice ? '<a class="btn grow" href="/study" data-link>Keep going</a>' : ''}
        ${moreOf ? '<button type="button" class="btn grow" id="s-more">Learn 5 more now</button>' : ''}
        <a class="btn primary grow" href="/" data-link>Home</a></div></div></div>`;
    // today's allowance is a pace, not a wall: another five new items of this course, and straight into them
    if (moreOf) $('#s-more').onclick = async () => {
      const r = await api('/api/learn-more', { course: moreOf, n: 5 });
      if (r.ok === false) { toast(r.error); return; }
      go(`/study?course=${encodeURIComponent(moreOf)}`);
    };
    // a session that counted: the week, with today's mark now filled
    refresh().then(() => {
      const el = $('#s-week'); if (!el || !OV || !res || res.counted === false || !res.streak || s.practice) return;
      el.innerHTML = streakBand(); const dup = $('#s-streak'); if (dup) dup.remove();      // the band says the streak
    });
  }

  function showNotes() {
    const n = notes.shift(); cur = null;
    if (n.pre && n.pre.length) {          // prompts.js: a new certificate unit's own questions first, then these notes
      const pre = n.pre; delete n.pre; notes.unshift(n);
      return runPre(n, pre, { shell, view, api, toast, questionHtml, bindQuestion, setKeys: (fn) => { keyHandler = fn; } }, next);
    }
    shell(`<p class="ask">A new unit. Read this once, then practise.</p>
      <div class="introcard"><span class="newtag">New unit</span><h2>${esc(n.title)}</h2>
      <p class="dim">${esc(n.goal)}</p>${md(n.notes)}</div><div class="foot"><button class="btn primary big" id="s-next">Start learning</button></div>`);
    $('#s-next').onclick = next; $('#s-next').focus();
  }

  function next() {
    if (notes.length) return showNotes();
    const ex = queue.shift();
    if (!ex) return finish(false);
    cur = ex;
    if (ex.mode === 'intro') return intro(ex);
    if (ex.mode === 'listening') return listening(ex);      // it says itself when the language has no voice here
    tellNoVoice(ex.lang);
    if (ex.mode === 'listen' && !canSpeak(ex.lang)) { ex.mode = 'type_l2'; ex.prompt = ex.hint; ex.ask = 'Type the translation'; }
    keep(ex);
    exercise(ex);
  }

  // Undo the answer just given (undo.js; undo.py puts the server's state back): what this page held when the exercise
  // was shown is kept (``keep``), and after an undo it is put back and the same exercise is drawn again, unanswered.
  let back = null;
  const keep = (ex) => { back = { ex: structuredClone(ex), queue: structuredClone(queue), total, first: st.first, correct: st.correct, done: st.done }; };
  const undoAt = (res) => offerUndo(view.querySelector('.aside'), res, { api, toast, session: s.session, again: () => {
    if (!back) return;
    queue.splice(0, queue.length, ...back.queue); total = back.total;
    Object.assign(st, { first: back.first, correct: back.correct, done: back.done });
    const ex = back.ex; keep(ex); keyHandler = null; cur = ex; exercise(ex);
  } });

  function intro(ex) {
    const c = ex.card; const lang = ex.lang;
    if (c.type === 'contrast') { shell(contrastCard(c, lang, esc)); $('#s-next').onclick = next; $('#s-next').focus(); return; }      // a set side by side (contrast.js)
    if (c.type === 'picture') {
      // A picture's new words, all on the picture at once.
      shell(`<p class="ask">A new picture. Read each word on it aloud, then put them back yourself.</p>
        <div class="introcard">${pictureIntro(c, lang, sayBtn)}</div>
        <div class="foot"><button class="btn primary big" id="s-next">Got it</button></div>`);
      labelAll(view, c.pins); bindSay();
      $('#s-next').onclick = next; $('#s-next').focus();
      return;
    }
    if (c.type === 'dialogue') {
      // A new conversation: the whole exchange, both parts, to read aloud before playing your own part.
      const mine = (l) => l.who === c.you;
      shell(`<p class="ask">A new conversation. Read it through aloud, both parts. Then you play your part.</p>
        <div class="introcard"><span class="newtag">New conversation</span><h2>${esc(c.title)}</h2><p class="dim small">${esc(c.scene || '')}</p>
        <div class="chat full">${(c.lines || []).map((l) => `<div class="say ${mine(l) ? 'me' : 'them'}"><div class="l2" lang="${esc(lang)}">${esc(l.l2_k || l.l2)}</div>${yomi(l.l2_k, l.l2)}${l.rom ? `<div class="rom">${esc(l.rom)}</div>` : ''}<div class="l1">${esc(l.l1)}</div></div>`).join('')}</div></div>
        <div class="foot"><button class="btn primary big" id="s-next">I have read it</button></div>`);
      $('#s-next').onclick = next; $('#s-next').focus();
      return;
    }
    let body;
    if (c.type === 'concept') body = `<div class="l2">${esc(c.term)}</div><div class="l1">${esc(c.def)}</div>`;
    else if (c.type === 'cloze') body = `<div class="l2">${esc(c.full)} ${sayBtn(c.full, lang)}</div><div class="l1">${esc(c.l1 || '')}</div>`;
    else body = `<div class="l2 ${c.type === 'glyph' ? 'prompt big' : ''}" lang="${esc(lang)}">${esc(c.l2_k || c.l2)} ${sayBtn(c.l2, lang)}</div>${yomi(c.l2_k, c.l2)}${c.rom ? `<div class="rom">${esc(c.rom)}</div>` : ''}<div class="l1">${esc(c.l1 || '')}</div>
      ${c.ex ? `<div class="exm"><div lang="${esc(lang)}">${esc(c.ex_k || c.ex)} ${sayBtn(c.ex, lang)}</div>${yomi(c.ex_k, c.ex)}${c.ex_rom ? `<div class="rom">${esc(c.ex_rom)}</div>` : ''}<div class="dim">${esc(c.ex_l1 || '')}</div></div>` : ''}`;
    const canClaim = c.type !== 'concept';
    shell(`<p class="ask">Something new. Read it, say it aloud, then continue.</p>
      <div class="introcard word"><span class="newtag">New</span>${body}${c.note ? `<div class="note">${esc(c.note)}</div>` : ''}</div>
      <div class="foot"><div class="row">${canClaim ? '<button class="btn grow" id="s-know">I know this already</button>' : ''}<button class="btn primary big grow" id="s-next">Got it</button></div></div>`);
    bindSay();
    if (c.type !== 'concept') speak(c.type === 'cloze' ? c.full : c.l2, lang);
    $('#s-next').onclick = next; $('#s-next').focus();
    if (canClaim) $('#s-know').onclick = () => {
      // Prove it: the upcoming check becomes a typed answer from memory.
      const later = queue.find((q) => q.item === ex.item && q.mode !== 'intro');
      if (later) {
        if (c.type === 'cloze') Object.assign(later, { mode: 'cloze_type', prompt: c.text, sub: c.l1 || '', ask: 'Type the missing word', claim: true });
        else Object.assign(later, { mode: 'type_l2', prompt: c.l1, ask: 'Type it from memory', claim: true });
        delete later.choices;
        dropEcho(ex.item);
      }
      next();
    };
  }

  // "Choose TWO" and "put these in order": build the answer, then check it.
  function listExercise(ex) {
    let locked = false;
    const sureOn = offersSure(s, ex, (OV.courses.find((c) => c.id === ex.course) || {}).kind);      // (prompts.js)
    shell(`<p class="ask">${esc(ex.ask || '')}${ex.retry ? ' <span class="tag">once more</span>' : ''}</p>
      ${questionHtml(ex, null, 's')}<div class="foot" id="s-foot">${sureOn ? sureHtml(ex.mode) : ''}<button class="btn primary big" id="s-check">Check</button></div>`);
    const read = bindQuestion(ex, null, () => {});
    const sure = sureOn ? bindSure($('#s-foot')) : null;
    keyHandler = sure ? (e) => { if (!locked) sure.key(e); } : null;
    $('#s-check').onclick = async () => {
      const given = read();
      if (locked || !given || (ex.mode === 'multi' && given.length !== num(ex.pick)) || (ex.mode === 'order' && given.length !== ex.steps.length)) {
        if (!locked) toast(ex.mode === 'multi' ? `Choose ${num(ex.pick)}.` : 'Place every step first.');
        return;
      }
      locked = true;
      const res = await api('/api/answer', { session: s.session, item: ex.item, mode: ex.mode, answer: given, retry: !!ex.retry, ...(sure && sure.get() !== null ? { sure: sure.get() } : {}) });
      if (res.ok === false) { locked = false; refused(res, ex); return; }
      if (!ex.retry) {
        st.first += 1; st.correct += res.correct ? 1 : 0;
      }
      if (res.correct) st.done += 1; else queue.splice(Math.min(3, queue.length), 0, { ...ex, retry: true });
      const want = res.expected_list || [];
      view.querySelectorAll('.opt').forEach((o) => {
        o.disabled = true; const text = o.querySelector('span').textContent;
        if (ex.mode === 'multi') { if (want.includes(text)) o.classList.add('right'); else if (given.includes(text)) o.classList.add('wrong'); o.classList.remove('picked'); }
        else { const ok = want.indexOf(text) === given.indexOf(text); o.classList.remove('picked'); o.classList.add(ok ? 'right' : 'wrong'); o.querySelector('kbd').textContent = want.indexOf(text) + 1; }
      });
      feedback(ex, res, given);
    };
  }

  // A hands-on question of a certificate course (hands.js draws it; the server grades every part, right only when
  // all are). After the check the answer area is drawn again with every part marked, and the verdict says the rest.
  function handsExercise(ex) {
    let locked = false;
    shell(`<p class="ask">${esc(ex.ask || '')}${tag(ex)}</p>${handsHtml(ex, null)}
      <div class="foot" id="s-foot"><button class="btn primary big" id="s-check">Check</button></div>`);
    const read = bindHands(ex, view, null, () => {}, { api, toast });
    keyHandler = null;
    $('#s-check').onclick = async () => {
      if (locked) return;
      const given = read(); const missing = handsReady(ex, given);
      if (missing) { toast(missing); return; }
      locked = true;
      const res = await api('/api/answer', { session: s.session, item: ex.item, mode: ex.mode, answer: given, retry: !!ex.retry });
      if (res.ok === false) { locked = false; refused(res, ex); return; }
      if (!ex.retry) { st.first += 1; st.correct += res.correct ? 1 : 0; }
      if (res.correct) st.done += 1; else queue.splice(Math.min(3, queue.length), 0, { ...ex, retry: true });     // it comes back until it is right
      const box = view.querySelector('.hx'); if (box) box.outerHTML = markedHtml(ex, res);
      const when = res.elsewhere ? ELSEWHERE : !ex.retry && !s.practice && res.next_days != null ? (num(res.next_days) <= 0 ? 'It returns later in this session.' : `Next review in ${num(res.next_days)} day${num(res.next_days) === 1 ? '' : 's'}.`) : '';
      $('#s-foot').innerHTML = `<div class="verdict ${res.correct ? 'ok' : 'no'}" role="status"><div class="grow">${verdictHtml(ex, res)}${when ? `<p class="dim small">${when}</p>` : ''}</div></div>
        <button class="btn primary big" id="s-next">Continue</button>${asideHtml()}`;
      const b = $('#s-next'); b.onclick = next; b.focus();
      setAside([{ item: ex.item }]); undoAt(res);
    };
  }

  // Sentence tiles: tap words into order. Returns {html, bind(onReady) -> read()}.
  // ``roms``: the romanisation of each tile (pinyin, rōmaji, Revised Romanization), shown small under it.
  function tiles(bank, roms) {
    const face = (i) => `${esc(bank[i])}${roms && roms[i] ? `<small class="trom">${esc(roms[i])}</small>` : ''}`;
    const html = `<div class="built" id="s-built" aria-label="Your sentence"></div><div class="bank" id="s-bank">${bank.map((w, i) => `<button class="tile" data-t="${i}">${face(i)}</button>`).join('')}</div>`;
    const bind = () => {
      const picked = [];
      const paint = () => {
        $('#s-built').innerHTML = picked.map((i, k) => `<button class="tile on" data-k="${k}">${face(i)}</button>`).join('') || '<span class="dim">Tap the words in order</span>';
        view.querySelectorAll('#s-bank .tile').forEach((b) => { b.disabled = picked.includes(+b.dataset.t); });
        view.querySelectorAll('#s-built .tile').forEach((b) => { b.onclick = () => { picked.splice(+b.dataset.k, 1); paint(); }; });
      };
      view.querySelectorAll('#s-bank .tile').forEach((b) => { b.onclick = () => { picked.push(+b.dataset.t); paint(); }; });
      paint();
      return () => picked.map((i) => bank[i]).join(' ');
    };
    return { html, bind };
  }

  // A conversation: the partner speaks, you answer line by line, then the whole exchange is graded.
  function dialogue(ex) {
    const build = ex.mode === 'dialogue_build';
    const mine = ex.lines.filter((l) => l.mine);
    const given = []; const marks = [];
    let at = 0;                                   // index into ex.lines
    const log = [];                               // rendered bubbles so far
    // ``kanji``: the line written with kanji (Japanese), shown as the main line with the kana under it
    const bubble = (who, l2, l1, cls = '', rom = '', kanji = '') => `<div class="say ${who === 'me' ? 'me' : 'them'} ${cls}"><div class="l2" lang="${esc(ex.lang)}">${esc(kanji || l2)}</div>${yomi(kanji, l2)}${rom ? `<div class="rom">${esc(rom)}</div>` : ''}<div class="l1">${esc(l1)}</div></div>`;
    const step = () => {
      while (at < ex.lines.length && !ex.lines[at].mine) {
        const ln = ex.lines[at]; log.push(bubble('them', ln.l2, ln.l1, '', ln.rom, ln.l2_k)); speak(ln.l2, ex.lang); at += 1;
      }
      if (at >= ex.lines.length) return finishDialogue();
      const ln = ex.lines[at];
      const t = build ? tiles(ln.bank, ln.bank_rom) : null;
      const accents = ACCENTS[(ex.lang || '').slice(0, 2)] || [];
      shell(`<p class="ask">${esc(ex.title)}${ex.retry ? ' <span class="tag">once more</span>' : ''}</p>
        <p class="dim small scene">${esc(ex.scene)}</p>
        <div class="chat">${log.join('')}<div class="say me cue"><div class="l1">Say: ${esc(ln.l1)}</div></div></div>
        ${build ? t.html : `<div class="typed"><input type="text" id="s-in" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" lang="${esc(ex.lang)}" aria-label="Your reply" enterkeyhint="done">
          ${accents.length ? `<div class="accents">${accents.map((a) => `<button type="button" data-acc="${a}" tabindex="-1">${a}</button>`).join('')}</div>` : ''}</div>`}
        <div class="foot" id="s-foot"><div class="row"><button type="button" class="btn quiet" id="s-idk">I don't know</button><button class="btn primary big grow" id="s-check">Reply</button></div></div>`);
      const chat = view.querySelector('.chat'); chat.scrollTop = chat.scrollHeight;
      let read;
      if (build) read = t.bind();
      else {
        const inp = $('#s-in'); inp.focus(); read = () => inp.value;
        inp.onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); $('#s-check').click(); } };
        view.querySelectorAll('[data-acc]').forEach((b) => { b.onclick = () => { const p = inp.selectionStart ?? inp.value.length; inp.value = inp.value.slice(0, p) + b.dataset.acc + inp.value.slice(inp.selectionEnd ?? p); inp.focus(); inp.setSelectionRange(p + 1, p + 1); }; });
      }
      let locked = false;
      // ``skipped``: "I don't know": the line is sent as nothing said, and marked as a line said wrong is
      const reply = async (said, skipped) => {
        if (locked || (!said && !skipped)) return;
        locked = true;
        if (build) view.querySelectorAll('.tile').forEach((b) => { b.disabled = true; });
        const res = await api('/api/line', { item: ex.item, index: ln.index, answer: said });
        if (res.ok === false) { locked = false; toast(res.error); return; }
        given.push(said); marks.push(!!res.correct);
        log.push(bubble('me', res.l2 || res.expected, ln.l1, res.correct ? 'ok' : 'no', res.rom, res.l2_k));
        speak(res.l2 || res.expected, ex.lang);
        $('#s-foot').innerHTML = `<div class="verdict ${res.correct ? 'ok' : 'no'}" role="status"><div class="grow">
            <h3>${res.correct ? (res.flag ? 'Right, with a small slip' : 'Good') : 'A native speaker would say'}</h3><div class="ans" lang="${esc(ex.lang)}">${esc(res.l2_k || res.l2 || res.expected)}</div>${yomi(res.l2_k, res.l2)}${res.rom ? `<div class="rom">${esc(res.rom)}</div>` : ''}
            ${res.correct || !said ? '' : `<p class="dim small">You said: ${esc(said)}</p>`}<p class="dim small">Now say it aloud.</p></div></div>
          <button class="btn primary big" id="s-next">Continue</button>`;
        const b = $('#s-next'); b.focus(); b.onclick = () => { at += 1; step(); };
      };
      $('#s-check').onclick = () => reply(read().trim(), false);
      $('#s-idk').onclick = () => reply('', true);
      keyHandler = null;
    };
    const finishDialogue = async () => {
      const res = await api('/api/answer', { session: s.session, item: ex.item, mode: ex.mode, answer: given, retry: !!ex.retry });
      if (res.ok === false) { refused(res, ex); return; }
      if (!ex.retry) {
        st.first += 1; st.correct += res.correct ? 1 : 0;
      }
      if (res.correct) st.done += 1; else queue.splice(Math.min(3, queue.length), 0, { ...ex, retry: true });
      const right = marks.filter(Boolean).length;
      shell(`<p class="ask">${res.correct ? (right === mine.length ? 'That conversation went well.' : 'You got through it. A few lines to polish.') : 'Let us run that conversation again.'}</p>
        <div class="chat full">${(res.explain.dialogue || []).map((l) => bubble(l.mine ? 'me' : 'them', l.l2, l.l1, '', l.rom, l.l2_k)).join('')}</div>
        <p class="dim small">${right} of ${mine.length} of your lines were right${!ex.retry && res.next_days != null ? (num(res.next_days) <= 0 ? '. It returns later in this session.' : `. Next rehearsal in ${num(res.next_days)} day${num(res.next_days) === 1 ? '' : 's'}.`) : '.'}</p>
        <div class="foot"><button class="btn primary big" id="s-next">Continue</button>${asideHtml()}</div>`);
      const b = $('#s-next'); b.onclick = next; b.focus();
      setAside([{ item: ex.item }]); undoAt(res);
    };
    step();
  }

  // Picture lessons (pictures.js draws them; the scoring is the same as every other exercise).
  const tally = (res, n, right) => {      // first answers only (callers skip retries)
    st.first += n; st.correct += right;
  };
  function picture(ex) {
    const ctx = { view, shell, sayBtn, bindSay, speak };
    if (ex.mode === 'pic_drag') {
      return dragExercise(ex, { ...ctx,
        submit: async (placements) => {
          const res = await api('/api/answer/picture', { session: s.session, pins: placements, retry: !!ex.retry });
          if (res.ok === false) refused(res, ex);
          return res;
        },
        done: (res) => {
          if (!ex.retry) tally(res, num(res.total), num(res.right));
          const wrong = (res.pins || []).filter((r) => !r.correct);
          if (!ex.retry) wrong.forEach((r) => dropEcho(r.item));
          if (!wrong.length) st.done += 1;
          else {
            // the missed pins come back, with their own words, until each is placed right once
            const keep = new Set(wrong.map((r) => r.item));
            queue.splice(Math.min(3, queue.length), 0, { ...ex, retry: true, pins: ex.pins.filter((p) => keep.has(p.item)),
              chips: wrong.map((r) => ({ l2: (r.explain && r.explain.l2) || r.expected })) });
          }
          const nd = (res.pins || []).map((r) => r.next_days).filter((d) => d != null);
          $('#s-foot').innerHTML = `<div class="verdict ${wrong.length ? 'no' : 'ok'}" role="status"><div class="grow">
            <h3>${wrong.length ? `${num(res.right)} of ${num(res.total)} in place` : 'Every word in its place'}</h3>
            ${wrong.length ? `<p class="dim small">Each slot now shows the word that belongs there; a cross marks the ones you missed. ${wrong.length === 1 ? 'That one comes' : 'Those come'} back in a moment.</p>` : ''}
            ${!ex.retry && !s.practice && nd.length ? `<p class="dim small">${Math.min(...nd.map(num)) <= 0 ? 'Some return later in this session.' : `Next review in ${Math.min(...nd.map(num))} day${Math.min(...nd.map(num)) === 1 ? '' : 's'}.`}</p>` : ''}</div></div>
            <button class="btn primary big" id="s-next">Continue</button>${asideHtml()}`;
          const b = $('#s-next'); b.onclick = next; b.focus(); keyHandler = null;
          setAside((res.pins || []).map((r) => ({ item: r.item, label: (r.explain && r.explain.l2) || r.expected }))); undoAt(res);
        } });
    }
    return tapExercise(ex, { ...ctx,
      submit: async (given) => {
        const res = await api('/api/answer', { session: s.session, item: ex.item, mode: ex.mode, answer: given, retry: !!ex.retry });
        if (res.ok === false) { refused(res, ex); return res; }
        if (!ex.retry && !ex.echo) tally(res, 1, res.correct ? 1 : 0);
        if (!res.correct && !ex.retry && !ex.echo) dropEcho(ex.item);
        if (res.correct) st.done += 1; else queue.splice(Math.min(3, queue.length), 0, { ...ex, retry: true });
        feedback(ex, res, given);
        return res;
      } });
  }

  // A conversation to hear (listening.js plays it and asks; the server grades each answer and schedules the one card).
  function listening(ex) {
    listenExercise(ex, { view, shell, api, toast, next, audioOn, questionHtml, bindQuestion, session: s.session,
      aside: { html: asideHtml, bind: (leave) => bindAside(view.querySelector('.aside'), [{ item: ex.item }], (card) => { leave(); dropCard(card.item); next(); }) },
      setKeys: (fn) => { keyHandler = fn; },
      expired: gone,                                           // the server was restarted: the session is gone
      tally: (ok) => { st.first += 1; st.correct += ok ? 1 : 0; st.done += 1; },
      accents: (lang) => ACCENTS[String(lang || '').slice(0, 2)] || [],
      words: (text, lang) => wordTokens(readCtx, text, String(lang).slice(0, 2)),
      lookup: (word, lang, sentence, around, el) => lookupWord(readCtx, word, String(lang).slice(0, 2), sentence, around, el),
      closeLookup, wordKeys, keysHint: KEYS_HINT });
  }

  // Handwriting (handwriting.js draws and hints; the server replays the strokes and grades them).
  function writing(ex) {
    return writeExercise(ex, { view, shell, sayBtn, bindSay, speak,
      submit: async (body) => {
        const res = await api(body.self ? '/api/answer' : '/api/answer/write', body.self
          ? { session: s.session, item: ex.item, mode: 'glyph_self', answer: body.verdict === 'right' ? 'right' : 'wrong', retry: !!ex.retry }
          : { session: s.session, item: ex.item, chars: body.chars, assisted: !!body.assisted, retry: !!ex.retry });
        if (res.ok === false) { refused(res, ex); return res; }
        if (!ex.retry) tally(res, 1, res.correct ? 1 : 0);
        if (res.correct) st.done += 1; else queue.splice(Math.min(3, queue.length), 0, { ...ex, retry: true });
        feedback(ex, res, '');
        return res;
      } });
  }

  function exercise(ex) {
    if (ex.mode === 'pic_drag' || ex.mode === 'pic_tap') { keyHandler = null; return picture(ex); }
    if (ex.mode === 'glyph_write') { keyHandler = null; return writing(ex); }
    if (HANDS.has(ex.mode)) return handsExercise(ex);
    if (ex.mode === 'multi' || ex.mode === 'order') return listExercise(ex);
    if (ex.mode === 'dialogue_build' || ex.mode === 'dialogue_type') return dialogue(ex);
    const lang = ex.lang; const typed = TYPED.has(ex.mode);
    const long = (ex.prompt || '').length > 90;
    let top;
    if (ex.mode === 'listen') top = `<div class="listen">${sayBtn(ex.say, lang, 'huge')}<p class="dim small">Press to hear it again. <button class="linkish" id="s-mute">I can't listen now</button></p></div>`;
    else top = `${ex.picture ? figure(ex.picture, ex.pins, { buttons: false }) : ''}<div class="prompt ${long ? 'long' : ''} ${ex.big ? 'big' : ''}" lang="${esc(lang)}">${esc(ex.prompt_k || ex.prompt)} ${ex.say ? sayBtn(ex.say, lang) : ''}</div>${yomi(ex.prompt_k, ex.prompt)}${ex.rom ? `<div class="rom">${esc(ex.rom)}</div>` : ''}${ex.sub ? `<div class="sub">${esc(ex.sub)}${yomi(ex.sub_kana, ex.sub_kana)}</div>` : ''}`;
    const tile = TILES.has(ex.mode) ? tiles(ex.bank, ex.bank_rom) : null;
    const accents = typed && !tile ? (ACCENTS[(lang || '').slice(0, 2)] || []) : [];
    const input = tile ? tile.html : typed ? `<div class="typed"><input type="text" id="s-in" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" lang="${esc(lang)}" aria-label="Your answer" enterkeyhint="done">
        ${accents.length ? `<div class="accents">${accents.map((a) => `<button type="button" data-acc="${a}" tabindex="-1">${a}</button>`).join('')}</div>` : ''}</div>`
      : `<div class="opts"${ex.contrast ? ` data-contrast="${ex.mode === 'glyph_pick' ? 'glyph' : 'set'}"${ex.mode === 'choose_term' ? '' : ` lang="${esc(lang)}"`}` : ''}>${ex.choices.map((c, i) => { const k = (ex.choices_k || {})[c]; return `<button class="opt" data-i="${i}"><kbd>${i + 1}</kbd><span>${esc(k || c)}${yomi(k, c)}</span></button>`; }).join('')}</div>`;
    const sureOn = !typed && !tile && offersSure(s, ex, (OV.courses.find((c) => c.id === ex.course) || {}).kind);      // (prompts.js)
    shell(`<p class="ask">${esc(ex.ask || '')}${tag(ex)}</p>${top}${input}
      <div class="foot" id="s-foot">${typed ? `<div class="row"><button type="button" class="btn quiet" id="s-idk">I don't know</button><button class="btn primary big grow" id="s-check">Check</button></div>` : sureOn ? sureHtml(ex.mode) : ''}</div>`);
    const sure = sureOn ? bindSure($('#s-foot')) : null;
    bindSay();
    if (ex.say && ex.mode !== 'choose_l2') speak(ex.say, lang);
    let locked = false;
    // ``skipped``: "I don't know": sent as no answer, which the server grades as it grades any wrong one
    const submit = async (given, btn, skipped) => {
      if (locked) return; locked = true;
      const res = await api('/api/answer', { session: s.session, item: ex.item, mode: ex.mode, answer: given, retry: !!ex.retry, claim: !!ex.claim, ...(sure && sure.get() !== null ? { sure: sure.get() } : {}) });
      if (res.ok === false) { locked = false; refused(res, ex); return; }
      if (!ex.retry && !ex.echo) {
        st.first += 1; st.correct += res.correct ? 1 : 0;
        if (!res.correct) dropEcho(ex.item);
      }
      if (res.correct) st.done += 1;
      else queue.splice(Math.min(3, queue.length), 0, { ...ex, retry: true, claim: false });   // it comes back until it is right
      view.querySelectorAll('.opt').forEach((o) => {
        o.disabled = true; const txt = ex.choices[+o.dataset.i];
        if (txt === res.expected) { o.classList.add('right'); o.insertAdjacentHTML('beforeend', '<em class="mk">Right answer</em>'); }
        else if (o === btn) { o.classList.add('wrong'); o.insertAdjacentHTML('beforeend', '<em class="mk">Your answer</em>'); }
      });
      const inp = $('#s-in'); if (inp) { inp.disabled = true; inp.classList.add(res.correct ? 'ok' : 'no'); }
      const built = $('#s-built'); if (built) built.classList.add(res.correct ? 'ok' : 'no');
      feedback(ex, res, given, skipped);
    };
    const idk = $('#s-idk');
    if (idk) idk.onclick = () => { view.querySelectorAll('.tile').forEach((b) => { b.disabled = true; }); submit('', null, true); };
    if (tile) {
      const read = tile.bind();
      $('#s-check').onclick = () => { if (read().trim()) { view.querySelectorAll('.tile').forEach((b) => { b.disabled = true; }); submit(read()); } };
    } else if (typed) {
      const inp = $('#s-in'); inp.focus();
      $('#s-check').onclick = () => { if (inp.value.trim()) submit(inp.value); else inp.focus(); };
      inp.onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); $('#s-check') && $('#s-check').click(); } };
      view.querySelectorAll('[data-acc]').forEach((b) => {
        b.onclick = () => { const p = inp.selectionStart ?? inp.value.length; inp.value = inp.value.slice(0, p) + b.dataset.acc + inp.value.slice(inp.selectionEnd ?? p); inp.focus(); inp.setSelectionRange(p + 1, p + 1); };
      });
      const mute = $('#s-mute'); if (mute) mute.onclick = () => { ex.mode = 'type_l2'; ex.prompt = ex.hint; ex.ask = 'Type the translation'; exercise(ex); };
    } else {
      view.querySelectorAll('.opt').forEach((o) => { o.onclick = () => submit(ex.choices[+o.dataset.i], o); });
    }
    keyHandler = (e) => {
      if (!typed && !locked && /^[1-9]$/.test(e.key)) { const o = view.querySelector(`.opt[data-i="${+e.key - 1}"]`); if (o) o.click(); }
      else if (sure && !locked) sure.key(e);
    };
  }

  function feedback(ex, res, given, skipped) {
    const x = res.line || res.explain || {};      // one line of a conversation asked alone: that line is the pair shown
    if (ex.picture && x.pin && ex.mode !== 'pic_tap') pinLabel(view, x.pin.n, x.l2, res.correct ? 'ok' : 'no');   // the word, on its place
    const zh = String(ex.lang || '').startsWith('zh');
    const flag = res.flag === 'tone' ? (zh ? 'Right — but mind the tones.' : 'Right — but mind the long vowels.') : res.flag === 'accent' ? 'Right — mind the accents.' : res.flag === 'typo' ? 'Right — with a small slip.' : 'Correct';
    // the right letters with no tone (or no long vowel): say so, instead of a bare "Not quite"
    const miss = skipped ? 'The answer' : res.flag === 'no_tone' ? (zh ? 'The right letters, but the tone is missing' : 'Nearly: the long vowel is missing') : 'Not quite';
    const when = ex.echo && !ex.retry ? 'A second look at something new. Practice only: its schedule does not change.' : res.elsewhere ? ELSEWHERE : !ex.retry && !s.practice && res.next_days != null ? (num(res.next_days) <= 0 ? 'It returns later in this session.' : `Next review in ${num(res.next_days)} day${num(res.next_days) === 1 ? '' : 's'}.`) : '';
    let detail;
    const fold = !!(res.fold && x.why);       // prompts.js: "Why?" before the reason
    const whys = () => {
      if (!x.whys) return;
      // Best-answer questions: say under each option why it is best or why it is weaker.
      view.querySelectorAll('.opt').forEach((o) => {
        const text = ex.choices[+o.dataset.i]; const why = x.whys[text];
        if (why && !o.querySelector('.whyopt')) { const d = document.createElement('small'); d.className = 'whyopt'; d.textContent = why; o.querySelector('span').appendChild(d); }
      });
    };
    if (!fold) whys();
    if (x.why) detail = `<p>${esc(x.why)}</p>`;
    else {
      // Show the pair once: the target-language form, then its meaning.
      const pair = x.l2 ? `<div class="ans" lang="${esc(ex.lang)}">${esc(x.l2_k || x.l2)}</div>${yomi(x.l2_k, x.l2)}${x.rom ? `<div class="rom">${esc(x.rom)}</div>` : ''}${x.l1 ? `<p class="dim">${esc(x.l1)}</p>` : ''}` : '';
      const typedWrong = TYPED.has(ex.mode) && (!res.correct || res.flag) && res.expected !== x.l2 && res.expected !== x.l2_k ? `<p>Answer: <b>${esc(res.expected)}</b></p>` : '';
      // After a miss, the word in use: its example sentence is part of the correction.
      const inUse = !res.correct && x.ex ? `<div class="exm small"><div lang="${esc(ex.lang)}">${esc(x.ex_k || x.ex)}</div>${yomi(x.ex_k, x.ex)}${x.ex_rom ? `<div class="rom">${esc(x.ex_rom)}</div>` : ''}${x.ex_l1 ? `<div class="dim">${esc(x.ex_l1)}</div>` : ''}</div>` : '';
      detail = `${pair}${typedWrong}${x.note ? `<p class="dim small">${esc(x.note)}</p>` : ''}${inUse}`;
    }
    const showExpected = x.why && !res.correct && ex.mode !== 'order';
    $('#s-foot').innerHTML = `<div class="verdict ${res.correct ? 'ok' : 'no'}" role="status"><div class="grow"><h3>${res.correct ? flag : miss}</h3>
      ${showExpected ? `<div class="ans">${esc(res.expected)}</div>` : ''}${fold ? foldHtml(!res.correct || !!res.sure_said) : detail}${saidHtml(res)}
      ${when ? `<p class="dim small">${when}</p>` : ''}</div></div>
      <button class="btn primary big" id="s-next">Continue</button>${asideHtml()}`;
    if (TYPED.has(ex.mode) || ex.mode === 'choose_l2') speak(x.l2 || res.expected, ex.lang);
    const b = $('#s-next'); b.onclick = next; b.focus();
    if (fold) bindFold($('#s-foot'), detail, whys, () => { clearOfSheet($('#s-foot')); b.focus(); });
    keyHandler = null;
    setAside([{ item: ex.item }]); undoAt(res);
  }

  next();
}
/* ---------------- cards set aside: the control under a marked answer (and on a unit's page), and its small form ---------------- */
// The courses cannot be corrected while the app is in use, so a card the learner believes is wrong, or that is broken
// for them, can be taken out by the learner: after an answer is marked, "Set this card aside" (text, never a button
// that competes with Continue) opens a small form in place: a note of why, for whoever looks after the courses, then
// Set aside or Cancel. The server takes the card out of the schedule at once (aside.py) and the session moves on:
// the card is not asked again in it (dropCard in runSession), and the answer just given stays as it was graded.
// The same form opens under an item on its unit's page in the Library, for a card remembered rather than met.
// The list, and "Bring back", are on the Progress page.
// On the verdict sheet the form is a row of the sheet above the verdict, so the sheet grows upward: the verdict and
// Continue stay where they are, and what was answered is scrolled clear of the taller sheet (clearOfSheet).
const ASIDE_NOTE_MAX = 200;        // as aside.NOTE_MAX on the server, which clips the note whatever is sent
const asideHtml = () => '<div class="aside"><button type="button" class="linkish aside-open" aria-expanded="false">Set this card aside</button></div>';
// The form, put into ``host``. ``cards``: [{item, label}], more than one only for a picture's pins asked together (the
// form then asks which word). ``done(card)``: the server has set it aside. ``close()``: Cancel or Escape.
function asideForm(host, cards, { done, close, where = 'under Progress' }) {
  host.insertAdjacentHTML('beforeend', `<form class="aside-form" novalidate aria-label="Set this card aside">
    <p class="aside-h"><b>Set this card aside</b> <span class="dim small">It is not asked again until you bring it back, ${esc(where)}.</span></p>
    ${cards.length > 1 ? `<label class="aside-f aside-which"><span>Which word?</span><select class="in" id="aside-which">${cards.map((c, i) => `<option value="${num(i)}">${esc(c.label)}</option>`).join('')}</select></label>` : ''}
    <label class="aside-f"><span>Why? For yourself: the answer looks wrong, a typo… <span class="dim">(optional)</span></span>
      <input type="text" id="aside-note" maxlength="${ASIDE_NOTE_MAX}" autocomplete="off" enterkeyhint="done"></label>
    <div class="aside-acts"><button type="submit" class="btn" id="aside-yes">Set aside</button><button type="button" class="btn quiet" id="aside-no">Cancel</button></div></form>`);
  const form = host.querySelector('.aside-form'); const note = form.querySelector('#aside-note');
  let busy = false;
  form.onsubmit = async (e) => {
    e.preventDefault(); if (busy) return; busy = true;
    const which = form.querySelector('#aside-which'); const card = cards[which ? num(which.value) : 0] || cards[0];
    form.querySelectorAll('button').forEach((x) => { x.disabled = true; });
    const r = await api('/api/aside', { item: card.item, note: note.value.slice(0, ASIDE_NOTE_MAX) });
    if (r.ok === false) { busy = false; form.querySelectorAll('button').forEach((x) => { x.disabled = false; }); toast(r.error); return; }
    done(card);
  };
  form.querySelector('#aside-no').onclick = close;
  form.onkeydown = (e) => { if (e.key === 'Escape') { e.stopPropagation(); close(); } };
  return form;
}
// The control under a marked answer: ``box`` is what asideHtml() drew.
function bindAside(box, cards, done) {
  if (!box) return;
  if (!cards || !cards.length) { box.remove(); return; }
  const opener = box.querySelector('.aside-open');
  const sheet = () => { const foot = box.closest('.foot'); return foot && foot.querySelector(':scope > .verdict') ? foot : null; };
  const close = () => {
    const form = box.querySelector('.aside-form'); if (form) form.remove();
    box.classList.remove('open'); opener.hidden = false; opener.setAttribute('aria-expanded', 'false'); opener.focus();
  };
  opener.onclick = () => {
    opener.hidden = true; opener.setAttribute('aria-expanded', 'true'); box.classList.add('open');
    const form = asideForm(box, cards, { close, done: (card) => { toast('Set aside; your answer still counts. You can bring it back under Progress.'); done(card); } });
    (form.querySelector('#aside-which') || form.querySelector('#aside-note')).focus({ preventScroll: !!sheet() });
    if (sheet()) clearOfSheet(sheet()); else form.scrollIntoView({ block: 'nearest' });
  };
}

/* ---------------- layout hints, set here for every module that draws a question ---------------- */
// Choices short enough to sit two abreast do; a short prompt is set large. When the verdict sheet comes up, what the
// learner answered (the marked choices, the box they typed in) is scrolled clear of it: the sheet never covers them.
const wide = (s) => { let n = 0; for (const ch of String(s)) n += /[\u1100-\u11ff\u2e80-\u9fff\uac00-\ud7af\uff00-\uffef]/.test(ch) ? 2 : 1; return n; };
function clearOfSheet(foot) {
  const ex = foot.closest('.ex') || view;
  const box = (sel) => [...ex.querySelectorAll(sel)].map((m) => m.getBoundingClientRect());
  const marked = box('.opt.right, .opt.wrong, .typed input, .ls-gapline, .built, .pic, .hw-pad, .chat, .hx-marked');      // the answer given, and the right one
  if (!marked.length) return;
  const all = [...marked, ...box('.opt')];                                                         // and, where there is room, every choice
  const top = window.innerHeight - foot.offsetHeight + (parseFloat(getComputedStyle(foot).borderTopWidth) || 0);      // where the sheet's edge comes to rest
  const clear = (rects) => Math.max(...rects.map((r) => r.bottom)) - top + 22;
  const room = Math.min(...marked.map((r) => r.top)) - 12;      // further than this and the marked answer would leave the top of the window
  const by = Math.max(clear(marked), Math.min(clear(all), room));
  if (by > 0) window.scrollBy({ top: by, behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
}
function tidy() {
  view.querySelectorAll('.opts:not([data-cols])').forEach((box) => {
    const opts = [...box.children].filter((o) => o.classList.contains('opt'));
    const longest = Math.max(0, ...opts.map((o) => wide((o.querySelector('span') || o).textContent.trim())));
    box.dataset.cols = opts.length >= 2 && opts.length % 2 === 0 && longest <= 24 ? '2' : '1';
  });
  view.querySelectorAll('.prompt:not([data-len])').forEach((p) => {
    const n = wide(p.textContent.trim());
    p.dataset.len = p.classList.contains('long') || p.classList.contains('big') ? 'x' : n <= 16 ? 's' : n <= 44 ? 'm' : 'l';
  });
  view.querySelectorAll('.ex:not([data-air])').forEach(settle);
  const v = view.querySelector('.foot > .verdict:not([data-seen])');
  if (v) { v.dataset.seen = '1'; clearOfSheet(v.parentElement); }
}
// A question that does not fill the window is set down from the bar by a share of the room it leaves, so it sits
// composed on the page instead of under the bar with a void below. Measured once, when the question is drawn (the
// verdict sheet coming up moves nothing), and never so far that the sheet would have to cover what was answered:
// where a verdict will come (a foot with an id: s-foot, d-foot, g-foot) the room of a sheet is kept under it.
const SHEET_ROOM = 330;
function settle(ex) {
  ex.dataset.air = '1';
  // (a hands-on question grows as it is answered, a terminal line by line: it starts at the top)
  if (!document.body.classList.contains('in-session') || window.innerWidth < 700 || ex.querySelector('.chat:not(.full), .hx')) return;
  const kids = [...ex.children].filter((k) => k.getClientRects().length);
  if (!kids.length) return;
  const room = window.innerHeight - (Math.max(...kids.map((k) => k.getBoundingClientRect().bottom)) + window.scrollY);
  const keep = ex.querySelector('.foot[id]') ? SHEET_ROOM : 48;
  const air = Math.round(Math.min(room * 0.42, room - keep, 170));
  if (air > 0) ex.style.setProperty('--air', `${air}px`);
}
new MutationObserver(tidy).observe(view, { childList: true, subtree: true });

let keyHandler = null;
document.addEventListener('keydown', (e) => { if (keyHandler && !e.metaKey && !e.ctrlKey && !e.altKey) keyHandler(e); });
window.addEventListener('beforeunload', (e) => { if (leaveGuard && document.body.classList.contains('in-session')) { e.preventDefault(); e.returnValue = ''; } });

/* ---------------- ledgers (Library, Tests): a line each, "Details" opens a line in place ---------------- */
// What the learner opened or closed is kept while the page lives, so a redraw (a switch flipped) leaves it as it was.
const rowsOpen = new Map();
const rowOpen = (key, dflt = false) => (rowsOpen.has(key) ? rowsOpen.get(key) : dflt);
const rowId = (key) => `rw-${String(key).replace(/[^a-zA-Z0-9_-]/g, '_')}`;
const rowToggle = (key, label, dflt = false) => `<button type="button" class="rw-more" data-row="${esc(key)}" aria-expanded="${rowOpen(key, dflt)}" aria-controls="${rowId(key)}" aria-label="Details: ${esc(label)}" title="Details"></button>`;
const rowBody = (key, html, dflt = false) => `<div class="rw-body" id="${rowId(key)}" ${rowOpen(key, dflt) ? '' : 'hidden'}>${html}</div>`;
function bindRows() {
  view.querySelectorAll('.rw-more[data-row]').forEach((b) => { b.onclick = () => {
    const body = document.getElementById(rowId(b.dataset.row)); if (!body) return;
    const open = body.hidden;
    body.hidden = !open; b.setAttribute('aria-expanded', String(open)); rowsOpen.set(b.dataset.row, open);
  }; });
}

/* ================= library ================= */
function renderLibrary(params) {
  const cid = params && params.get('course'); const uid = params && params.get('unit');
  if (cid && uid) return params.get('recall') ? renderRecall(learnedCtx(), cid, uid) : renderUnit(cid, uid);      // (recall.js)
  const findQ = (params && params.get('q')) || '';         // search (learned.js): the query is kept in the address
  const others = OV.courses.filter((c) => !c.track);
  const mine = others.filter((c) => c.enrolled), rest = others.filter((c) => !c.enrolled);
  const tracks = OV.tracks || [];
  const myTracks = tracks.filter((t) => t.enrolled), restTracks = tracks.filter((t) => !t.enrolled);
  const few = myTracks.length + mine.length <= 2;
  // Up to three courses: each is a card, as before. More than that: one ledger, a line per course (its ring, how far it
  // is, today's work), and "Details" opens a line in place. What is not being studied is always a tighter ledger.
  const stack = myTracks.length + mine.length <= 3;
  const byId = (id) => OV.courses.find((c) => c.id === id);
  // A course's units as a path. ``later``: a level not reached yet, so its units show as locked.
  const units = (c, enrolled, open, label, later = false) => {
    const cur = enrolled && !later ? c.units.find((u) => u.unlocked && !u.done) : null;
    return `<details class="units" ${open ? 'open' : ''}><summary>${label}${num(c.units.length + (c.soon || []).length)} units${enrolled ? `, ${num(c.units_done)} finished` : ''}</summary>
    <div class="path">${c.units.map((u, i) => {
      // a conversation unit waiting for its course unit shows as locked, with what opens it
      const held = enrolled && c.hold && c.hold.held && c.hold.unit === u.id;
      const state = !enrolled ? '' : u.done ? 'done' : held ? 'locked' : (cur && cur.id === u.id) ? 'now' : (u.unlocked && !later) ? '' : 'locked';
      return `<button class="step ${state}" data-unit="${esc(u.id)}" data-course="${esc(c.id)}">
        <span class="node">${state === 'done' ? ICON.check : state === 'locked' ? ICON.lock : i + 1}</span>
        <span><b>${esc(u.title)}</b><span class="dim small">${esc(u.goal)}</span>
        ${u.after ? `<span class="small after ${held ? 'held' : ''}">${held ? 'Opens after' : 'Best after'} ${afterLabel(u.after)}</span>` : ''}
        ${enrolled && u.seen > 0 && !u.done ? `<span class="bar thin"><i style="width:${Math.round(100 * u.seen / Math.max(u.items, 1))}%"></i></span>` : ''}</span></button>`;
    }).join('')}${(c.soon || []).map((u) => `<div class="step locked soon"><span class="node">${ICON.lock}</span>
        <span><b>${esc(u.title)}</b><span class="dim small">Picture coming soon: this lesson opens once its picture is ready.</span></span></div>`).join('')}</div></details>`;
  };
  const crest = (o, name) => ring(o.seen, o.mastered, o.total, { glyph: markOf(o.lang, name), lang: o.lang, label: false });
  // cards the learner has set aside: said on the course's line when there are any; the words lead to the list
  const asideNote = (o) => (num(o.aside) > 0 ? ` · <a href="/progress?show=aside" data-link class="aside-n">${num(o.aside)} set aside</a>` : '');
  // A course with everything learned and nothing due is not offered a session of 0: it says so (LEARNED) and offers practice.
  const spent = (o, n) => !num(n) && allLearned(o);
  const practise = (o, cls = '') => `<a class="btn ${cls}" href="/study?practice=1&course=${encodeURIComponent(o.id)}" data-link>Practise weak items</a>`;
  const study = (o, n, name = '') => (spent(o, n) ? practise(o) : `<a class="btn primary" href="/study?course=${encodeURIComponent(o.id)}" data-link>Study${name ? ` ${esc(name)}` : ''} <span class="num">${num(n)}</span></a>`);
  const learned = (o) => (allLearned(o) ? `<p class="small note-line all-learned">${LEARNED}</p>` : '');
  // what else can be done with a course being studied: more today, the placement test, stopping
  const manage = (o, placed) => `${o.final ? '<p class="small note-line">The final week before your exam is on: no new items until the exam, only reviews and practice. To learn more, turn the final week off on Tests.</p>'
    : o.seen < o.total ? `<button class="btn" data-more="${esc(o.id)}">Learn 5 more today</button>` : ''}
        ${o.seen < o.total ? `<button class="btn" data-place="${esc(o.id)}">${placed ? 'Retake the placement test' : 'Placement test'}</button>` : ''}
        ${contrastEntry(OV, o.id, esc, num)}
        <button class="btn quiet" data-drop="${esc(o.id)}">Stop studying</button>`;
  // a certificate's name in two parts: "A+ Core 2" and "220-1202"
  const named = (c) => { const m = /^(.*?)\s*\(([^)]+)\)$/.exec(shortName(c)); return m ? [m[1], m[2]] : [shortName(c), '']; };
  const card = (c) => {
    return `<section class="panel course">
    <header><span class="crest">${crest(c, shortName(c))}</span>
      <div class="grow"><h2>${esc(c.title)}</h2><p class="dim small">${esc(c.blurb)}</p></div>
      <span class="tag on">${allLearned(c) ? 'All learned' : 'Studying'}</span></header>
    <p class="small dim meta">${num(c.seen)} of ${num(c.total)} learned · ${num(c.mastered)} mastered · memory ${num(c.strength)}%${asideNote(c)}</p>
      <div class="bar"><i style="width:${Math.round(100 * c.seen / Math.max(c.total, 1))}%"></i></div>${learned(c)}
      <div class="row acts">${study(c, c.due + c.new_left)}
        ${manage(c, (OV.placements || {})[c.id])}</div>
    ${units(c, true, few, '')}
  </section>`;
  };
  // The Listening add-on: what it needs (a voice on this device) and what it is waiting for (words you know).
  const listenNote = (c) => {
    const novoice = hasSpeech() ? (voicesKnown() && !voiceFor(c.lang)) : true;
    const g = c.listen || {};
    const wait = g.wait && !num(g.ready) ? `<div class="addon held"><span class="grow small"><b>${esc(g.wait.title)}</b> opens when you know ${num(g.need)}% of its words: you know ${num(g.wait.share)}% now.
      <span class="dim">A conversation is only played once nearly every word in it is one you have met.</span></span></div>` : '';
    return `${novoice ? `<div class="addon ls-novoice">${noVoiceHtml(c.lang, c.language)}
        <p class="small">Until then: <a href="/study?kind=read&course=${encodeURIComponent(c.id)}" data-link>read the next conversation</a> and answer the same questions. Read, it is not counted as listening.</p></div>` : ''}${wait}
      ${!novoice && !wait ? `<div class="addon"><span class="grow small dim">Up to ${num(g.per_day)} new conversations a day, each about five minutes: listen, answer, then read. Replays are free.</span></div>` : ''}`;
  };
  // A language's parts, shared by its card and its ledger line: the levels as one strip, the add-ons, each level's units.
  const trackParts = (t) => {
    const stages = t.stages.map((x) => byId(x.id)).filter(Boolean);
    const curIdx = t.stages.findIndex((x) => x.current);
    const strip = `<ol class="stages" aria-label="Levels">${t.stages.map((x) => {
      const cls = t.enrolled && x.current ? 'now' : x.pct >= 100 ? 'done' : '';
      return `<li class="stage ${cls}" ${t.enrolled && x.current ? 'aria-current="step"' : ''} title="${esc(x.title)}: ${num(x.seen)} of ${num(x.total)} learned">
        <b>${esc(x.level)}</b><span class="bar thin"><i style="width:${num(x.pct)}%"></i></span><span class="pct num">${num(x.pct)}%</span></li>`;
    }).join('')}</ol>`;
    const cur = curIdx >= 0 ? t.stages[curIdx] : null;
    const addons = t.addons.map((a) => byId(a.id)).filter(Boolean);
    const about = `One course, ${esc(t.span)}: ${num(t.total).toLocaleString('en')} items in ${num(t.units)} units. Each level opens as you finish introducing the one before.`;
    const extras = `${addons.length ? `<div class="addons"><h3>Add-ons</h3>${addons.map((c) => `<div class="addon"><span class="grow"><b>${esc(addonName(c))}</b>
        <span class="dim small">${c.units.length ? `${esc(ADDON_NOTE[c.addon] || '')} · ${num(c.total)} ${c.addon === 'listen' ? 'conversations' : 'items'}${c.enrolled ? ` · ${num(c.seen)} ${c.addon === 'listen' ? 'heard' : 'learned'}` : ''}${asideNote(c)}` : 'Pictures coming soon'}</span></span>
        ${c.enrolled && c.due + c.new_left > 0 ? `<a class="btn" href="/study?course=${encodeURIComponent(c.id)}" data-link>Study <span class="num">${num(c.due + c.new_left)}</span></a>` : ''}
        <button type="button" class="toggle" role="switch" aria-checked="${c.enrolled}" data-addon="${esc(c.id)}" ${c.units.length || c.enrolled ? '' : 'disabled'} aria-label="${esc(addonName(c))}: ${c.enrolled ? 'on' : 'off'}"><i></i><span>${c.enrolled ? 'On' : 'Off'}</span></button></div>
        ${c.enrolled && c.hold && c.hold.held ? `<div class="addon held"><span class="grow small"><b>${esc(c.hold.title)}</b> opens after ${afterLabel(c.hold.after)}.
          <span class="dim">Its conversations use words the course teaches by then.</span></span>
          ${c.addon !== 'listen' || (c.listen && c.listen.held_ready) ? `<button type="button" class="btn" data-talk-open="${esc(c.hold.unit)}" data-course="${esc(c.id)}">Start anyway</button>` : ''}</div>` : ''}
        ${c.addon === 'listen' && c.enrolled ? listenNote(c) : ''}
        ${c.enrolled ? units(c, true, false, `${esc(addonName(c))}: `) : ''}`).join('')}</div>` : ''}
    ${stages.map((c, i) => units(c, t.enrolled, t.enrolled && stack && few && c.current_stage, `<b>${esc(c.level)}</b> ${esc(c.title.split(' — ').pop().replace(/^[A-C][12]\s*/, ''))}: `, curIdx >= 0 && i > curIdx)).join('')}`;
    return { strip, cur, about, extras };
  };
  // One card per language: its levels as one strip, its add-ons below, each level's units to browse.
  const trackCard = (t) => {
    const x = trackParts(t);
    return `<section class="panel course langcourse">
    <header><span class="crest">${crest(t, t.language)}</span>
      <div class="grow"><h2>${esc(t.language)}</h2><p class="dim small">${x.about}</p></div>
      <span class="tag on">${allLearned(t) ? 'All learned' : `Studying · ${esc(t.level)}`}</span></header>
    ${x.strip}
    <p class="small dim meta">${x.cur ? `Now: <b>${esc(x.cur.title.split(' — ').pop())}</b> · ` : ''}${num(t.seen)} of ${num(t.total)} learned · ${num(t.mastered)} mastered · memory ${num(t.strength)}%${asideNote(t)}</p>${learned(t)}
      <div class="row acts">${study(t, t.due + t.new_left, t.language)}
        ${manage(t, t.placement)}</div>
    ${x.extras}
  </section>`;
  };
  // A ledger line. ``key`` names it (so it stays open across a redraw); ``body`` is what "Details" opens in place.
  const line = (key, label, { ringHtml, name, tag = '', sub = '', stat = '', acts = '', body = '' }) => `<div class="rw course">
    <div class="rw-line"><span class="rw-ring">${ringHtml}</span>
      <div class="rw-name"><h3>${esc(name)}${tag ? ` <small>${esc(tag)}</small>` : ''}</h3>${sub ? `<p class="dim small">${sub}</p>` : ''}</div>
      <div class="rw-stat">${stat}</div>
      <div class="rw-acts">${acts}${rowToggle(key, label)}</div></div>
    ${rowBody(key, body)}</div>`;
  const far = (o) => `<span class="num"><b>${num(o.seen)}</b> of ${num(o.total)} learned</span><span class="bar thin"><i style="width:${Math.round(100 * num(o.seen) / Math.max(num(o.total), 1))}%"></i></span>`;
  const today = (o, n) => (spent(o, n) ? practise(o, 'rw-go') : `<a class="btn rw-go" href="/study?course=${encodeURIComponent(o.id)}" data-link>Study <span class="num">${num(n)}</span></a>`);
  // a course being studied, as a line of the ledger
  const trackLine = (t) => {
    const x = trackParts(t);
    return line(`lib-${t.id}`, t.language, { ringHtml: crest(t, t.language), name: t.language, tag: t.level,
      sub: `${allLearned(t) ? 'All learned · ' : x.cur ? `${esc(x.cur.title.split(' — ').pop())} · ` : ''}${num(t.mastered)} mastered · memory ${num(t.strength)}%${asideNote(t)}`,
      stat: far(t), acts: today(t, t.due + t.new_left),
      body: `<p class="dim small">${x.about}</p>${learned(t)}${x.strip}<div class="row acts">${manage(t, t.placement)}</div>${x.extras}` });
  };
  const courseLine = (c) => {
    const [name, tag] = named(c);
    return line(`lib-${c.id}`, name, { ringHtml: crest(c, shortName(c)), name, tag, sub: `${allLearned(c) ? 'All learned · ' : ''}${num(c.mastered)} mastered · memory ${num(c.strength)}%${asideNote(c)}`,
      stat: far(c), acts: today(c, c.due + c.new_left),
      body: `<p class="dim small">${esc(c.blurb)}</p>${learned(c)}<div class="row acts">${manage(c, (OV.placements || {})[c.id])}</div>${units(c, true, false, '')}` });
  };
  // a course not being studied: its name, its size, Start; "Details" shows what is in it (levels, add-ons, units)
  const size = (items, n) => `<span class="num">${num(items).toLocaleString('en')} items</span><span class="dim small num">${num(n)} units</span>`;
  const restTrack = (t) => {
    const x = trackParts(t);
    return line(`lib-${t.id}`, t.language, { ringHtml: crest(t, t.language), name: t.language, tag: t.span, sub: `<span class="rw-clip">${esc((byId((t.stages[0] || {}).id) || {}).blurb || '')}</span>`,
      stat: size(t.total, t.units), acts: `<button class="btn" data-enroll="${esc(t.id)}" aria-label="Start ${esc(t.language)}">Start</button>`,
      body: `<p class="dim small">${x.about}</p>${x.strip}${x.extras}` });
  };
  const restCourse = (c) => {
    const [name, tag] = named(c); const soon = !c.units.length && (c.soon || []).length;
    return line(`lib-${c.id}`, name, { ringHtml: crest(c, shortName(c)), name, tag, sub: `<span class="rw-clip">${esc(c.blurb)}</span>`,
      stat: size(c.total, c.units.length + (c.soon || []).length), acts: soon ? '<span class="tag">Pictures coming soon</span>' : `<button class="btn" data-enroll="${esc(c.id)}" aria-label="Start ${esc(name)}">Start</button>`,
      body: `<p class="dim small">${esc(c.title)}. ${esc(c.blurb)}</p>${units(c, false, false, '')}` });
  };
  const yours = myTracks.length + mine.length;
  view.innerHTML = `<h1>Library</h1>${findHtml(findQ, esc)}${yours ? '<h2 class="sec">Your courses</h2>' : ''}
    ${stack ? `${myTracks.map(trackCard).join('')}${mine.map(card).join('')}` : `<div class="panel rows">${myTracks.map(trackLine).join('')}${mine.map(courseLine).join('')}</div>`}
    ${restTracks.length + rest.length ? `<h2 class="sec">More courses</h2><div class="panel rows tight">${restTracks.map(restTrack).join('')}${rest.map(restCourse).join('')}</div>` : ''}`;
  bindRows();
  bindFind(learnedCtx(), findQ);
  view.querySelectorAll('[data-unit]').forEach((b) => { b.onclick = () => go(`/library?course=${encodeURIComponent(b.dataset.course)}&unit=${encodeURIComponent(b.dataset.unit)}`); });
  view.querySelectorAll('[data-enroll]').forEach((b) => { b.onclick = async () => { const r = await api('/api/enroll', { course: b.dataset.enroll, on: true }); if (r.ok === false) { toast(r.error); return; } await refresh(); offerPlacement([b.dataset.enroll]); }; });
  view.querySelectorAll('[data-place]').forEach((b) => { b.onclick = () => runPlacement(b.dataset.place, () => go('/library', false)); });
  view.querySelectorAll('[data-drop]').forEach((b) => { b.onclick = async () => { if (!confirm('Stop studying this course? Your progress is kept, and you can start it again any time.')) return; await api('/api/enroll', { course: b.dataset.drop, on: false }); go('/library', false); }; });
  view.querySelectorAll('[data-addon]').forEach((b) => { b.onclick = async () => { const on = b.getAttribute('aria-checked') !== 'true'; const r = await api('/api/enroll', { course: b.dataset.addon, on }); if (r.ok === false) toast(r.error);
    const y = window.scrollY; await refresh(); renderLibrary(); window.scrollTo(0, y); }; });
  view.querySelectorAll('[data-talk-open]').forEach((b) => { b.onclick = async () => { const r = await api('/api/talk-open', { course: b.dataset.course, unit: b.dataset.talkOpen });
    if (r.ok === false) { toast(r.error); return; } const y = window.scrollY; await refresh(); renderLibrary(); window.scrollTo(0, y); toast('Opened. Its conversations are in your next session.'); }; });
  view.querySelectorAll('[data-more]').forEach((b) => { b.onclick = async () => { const r = await api('/api/learn-more', { course: b.dataset.more, n: 5 }); if (r.ok !== false) { toast('5 more new items added to today.'); go(`/study?course=${encodeURIComponent(b.dataset.more)}`); } else toast(r.error); }; });
}

// ``keep``: drawn again after a card was set aside or brought back: {y, item} keep the place and the focus.
async function renderUnit(cid, uid, keep) {
  if (!keep) view.innerHTML = '<p class="loading">Loading…</p>';
  const u = await api(`/api/unit?course=${encodeURIComponent(cid)}&unit=${encodeURIComponent(uid)}`);
  if (u.ok === false) { view.innerHTML = `<div class="panel"><p>${esc(u.error)}</p><a class="btn" href="/library" data-link>Back to the Library</a></div>`; return; }
  const lang = u.lang;
  const row = (it) => {
    let a, b;
    if (it.type === 'concept') { a = esc(it.term); b = esc(it.def); }
    else if (it.type === 'mcq' || it.type === 'multi' || it.type === 'order' || HANDS.has(it.type)) { a = esc(it.q); b = `<span class="dim">${esc(it.correct)}.</span> ${esc(it.why || '')}`; }
    else if (it.type === 'dialogue') { a = `<b>${esc(it.title)}</b>`; b = esc(it.scene || ''); }
    else if (it.type === 'listening') {
      a = `<b>${esc(it.title)}</b>`;
      b = `${esc(it.scene || '')}${it.lines ? `<details class="ls-heardtext"><summary>The text</summary>${it.lines.map((l) => `<p><span class="dim small">${esc(l.name)}</span> <span lang="${esc(lang)}">${esc(l.l2_k || l.l2)}</span>${l.rom ? ` <span class="rom">${esc(l.rom)}</span>` : ''}<br><span class="dim small">${esc(l.l1)}</span></p>`).join('')}</details>` : '<br><span class="dim small">The text is shown once you have heard it.</span>'}`;
    }
    else if (it.type === 'cloze') { const full = it.full; a = `${esc(full)} ${canSpeak(lang) ? `<button class="say tiny" data-say="${esc(full)}" aria-label="Play audio">${ICON.sound}</button>` : ''}`; b = esc(it.l1 || ''); }
    else if (it.type === 'glyph') { a = `<span class="glyph" lang="${esc(lang)}">${esc(it.l2)}</span> ${canSpeak(lang) ? `<button class="say tiny" data-say="${esc(it.l2)}" aria-label="Play audio">${ICON.sound}</button>` : ''}`; b = `${esc(it.rom)}${it.l1 ? ` <span class="dim small">${esc(it.l1)}</span>` : ''}`; }
    else { a = `<span lang="${esc(lang)}">${esc(it.l2_k || it.l2)}</span>${it.l2_k ? ` <span class="yomi inline" lang="ja">${esc(it.l2)}</span>` : ''}${it.rom ? ` <span class="rom">${esc(it.rom)}</span>` : ''} ${canSpeak(lang) ? `<button class="say tiny" data-say="${esc(it.l2)}" aria-label="Play audio">${ICON.sound}</button>` : ''}`; b = `${esc(it.l1)}${it.note ? `<br><span class="dim small">${esc(it.note)}</span>` : ''}`; }
    const hide = (it.type === 'mcq' || it.type === 'multi' || it.type === 'order' || HANDS.has(it.type)) && it.state === 'new';
    // one card, one line: it can be set aside here (a card remembered, not only one just met), and brought back
    const name = it.l2_k || it.l2 || it.term || it.q || it.title || it.full || '';
    const act = it.aside ? `<button type="button" class="linkish aside-open" data-back="${esc(it.id)}" aria-label="Bring back: ${esc(name)}">Bring back</button>`
      : `<button type="button" class="linkish aside-open" data-aside="${esc(it.id)}" aria-expanded="false" aria-label="Set aside: ${esc(name)}">Set aside</button>`;
    return `<tr class="${it.aside ? 'is-aside' : ''}" data-item="${esc(it.id)}"><td><span class="dot ${esc(it.state)}" title="${esc(it.state)}"></span>${a}</td><td>${hide ? '<span class="dim">Answer hidden until you have met this question.</span>' : b}</td>
      <td class="dim small num nowrap">${it.aside ? '<span class="tag">set aside</span>' : it.state === 'new' ? '' : `${num(it.strength)}%`}</td><td class="it-act">${act}</td></tr>`;
  };
  view.innerHTML = `<p class="crumb"><a href="/library" data-link>Library</a></p><h1>${esc(u.title)}</h1><p class="dim lede">${esc(u.goal)}</p>
    ${u.items.some((it) => it.state === 'new' && !it.aside && !HANDS.has(it.type) && it.type !== 'listening') ? `<p class="small unit-out"><button type="button" class="btn" id="unit-out">Test out of this unit</button> <span class="dim">Know it already? A few questions with nothing shown first. Pass, and its new items are skipped; each returns once for a check.</span></p>` : ''}
    <section class="panel">${md(u.notes)}</section>
    <section class="panel"><h2>Items</h2><p class="dim small"><span class="dot"></span>new <span class="dot learning"></span>learning <span class="dot known"></span>known: right in three or more sessions <span class="dot mastered"></span>mastered. The percentage is the chance you would recall it right now. A card that looks wrong can be set aside: it is not asked, and not counted, until you bring it back.</p>
      <div class="scroll-x"><table class="items">${u.items.map(row).join('')}</table></div></section>`;
  view.querySelectorAll('[data-say]').forEach((b) => { b.onclick = () => speak(b.dataset.say, lang); });
  const out = $('#unit-out'); if (out) out.onclick = () => runPlacement(cid, () => renderUnit(cid, uid), uid);
  unitRecall(learnedCtx(), cid, uid); contrastLines(learnedCtx(), cid, uid);      // the recall line, "often confused with" (recall.js, contrast.js)
  unitPractice(view, cid, uid, lang, lpCtx());           // langpractice.js: "Put it back into …" on a studied conversation
  // drawn again with the server's answer, in the same place, the focus on the card's own control
  const again = async (item) => { await refresh(); await renderUnit(cid, uid, { y: window.scrollY, item }); };
  view.querySelectorAll('[data-aside]').forEach((b) => { b.onclick = () => {
    if (b.getAttribute('aria-expanded') === 'true') return;
    view.querySelectorAll('.aside-tr').forEach((x) => x.remove());                 // one form at a time
    view.querySelectorAll('[data-aside][aria-expanded="true"]').forEach((x) => x.setAttribute('aria-expanded', 'false'));
    const line = document.createElement('tr'); line.className = 'aside-tr';
    line.innerHTML = '<td colspan="4"><div class="aside open"></div></td>';
    b.closest('tr').after(line); b.setAttribute('aria-expanded', 'true');
    const form = asideForm(line.querySelector('.aside'), [{ item: b.dataset.aside }], { where: 'here or under Progress',
      close: () => { line.remove(); b.setAttribute('aria-expanded', 'false'); b.focus(); },
      done: (card) => { toast('Set aside. It is not asked until you bring it back.'); again(card.item); } });
    form.querySelector('#aside-note').focus(); form.scrollIntoView({ block: 'nearest' });
  }; });
  view.querySelectorAll('[data-back]').forEach((b) => { b.onclick = async () => {
    b.disabled = true;
    const r = await api('/api/aside/back', { item: b.dataset.back });
    if (r.ok === false) { b.disabled = false; toast(r.error); return; }
    toast('Brought back. It is in your schedule again, as it was.'); again(b.dataset.back);
  }; });
  // opened from a search result (learned.js): that card's line, marked and in view
  const found = !keep && new URLSearchParams(location.search).get('item');
  const hit = found && [...view.querySelectorAll('tr[data-item]')].find((x) => x.dataset.item === found);
  if (hit) { hit.classList.add('is-hit'); setTimeout(() => hit.scrollIntoView({ block: 'center' }), 0); }
  if (keep) {
    window.scrollTo(0, keep.y);
    const b = [...view.querySelectorAll('[data-aside], [data-back]')].find((x) => (x.dataset.aside || x.dataset.back) === keep.item); if (b) b.focus({ preventScroll: true });
  }
}

/* ================= tests (mock exams, checkpoints) and drills ================= */
// A test left by a reload or a closed tab, while its time runs (engine._left_open): a forward-only mock can be
// continued (its answers are on the server); an ordinary one's answers were only on the page, so it says so.
const leftHtml = (left) => {
  const l = (left || [])[0];
  if (!l) return '';
  const mins = Math.max(1, Math.round(num(l.secs_left) / 60));
  return l.forward
    ? `<p class="small left-test">You left a test unfinished: ${num(l.answered)} of ${num(l.total)} answered, about ${num(mins)} minute${mins === 1 ? '' : 's'} left. <button class="btn" data-left="${esc(l.test)}">Continue the test you left</button></p>`
    : '<p class="dim small left-test">A test you started here was left unfinished. It was not marked, and nothing was recorded.</p>';
};

async function renderTests(params) {
  // tests.js: a finished test read again (?review=<test id>)
  if (params && params.get('review')) { renderReview(params.get('review'), { api, esc, num, view, HANDS, markedHtml }); return; }
  // A language's levels each have a checkpoint, shown once the level is begun (or is the current one).
  const mine = OV.courses.filter((c) => c.enrolled && (!isStage(c) || c.seen > 0 || c.current_stage));
  view.innerHTML = '<p class="loading">Loading…</p>';
  const [infos, pv] = await Promise.all([Promise.all(mine.map((c) => api(`/api/test?course=${encodeURIComponent(c.id)}`))), api('/api/pace')]);
  const paceOf = (id) => ((pv && pv.courses) || []).find((x) => x.key === id);      // an exam date and its pace (tests.js)
  // One ledger line per test: its course's ring, what it asks, where you stand, and its buttons. What else there is to
  // say (the readiness list, where the marks went, past results) opens in place under "Details". Mock exams come
  // first, then the checkpoints of the languages; with one or two exams their details start open.
  const rows = infos.map((t, i) => ({ t, c: mine[i] })).filter((r) => r.t.ok !== false);
  const exams = rows.filter((r) => r.c.kind !== 'language'), checks = rows.filter((r) => r.c.kind === 'language');
  const openExams = exams.length <= 2;
  const testLine = ({ t, c }, _i, group) => {
    const key = `test-${c.id}`; const dflt = c.kind !== 'language' && openExams;
    const rd = t.readiness; const ticked = rd ? rd.checks.filter((x) => x.ok).length : 0;
    const last = t.history.length ? t.history[t.history.length - 1] : null;
    const detail = `${examHtml(paceOf(c.id), { esc, num }, pv.today, pv.light)}${t.full ? `<p class="dim small note-line">Full mock: ${num(t.full.questions)} questions, ${num(t.full.minutes)} min.</p>` : ''}${c.exam ? `<p class="dim small note-line">Modelled on ${esc(c.exam.name)} ${esc(c.exam.code)}: questions are drawn across the official domains by their exam weights, including choose-two and put-in-order questions.${num(t.hands) ? ' As on the real exam, a test opens with hands-on questions (a table to complete, a log to read, items to match or commands to type): one in a quick test, three to five in a full mock. Each counts as one question, right only if every part is right.' : ''}</p>` : ''}
        ${rd ? `<div class="ready ${rd.ready ? 'yes' : ''}"><b>${rd.ready ? 'You are ready to book the real exam.' : 'Ready for the real exam when all four are ticked:'}</b>
          <ul class="list">${rd.checks.map((x) => `<li class="quest ${x.ok ? 'done' : ''}"><span class="mark">${x.ok ? ICON.check : ''}</span><span class="grow">${esc(x.label)}</span><span class="dim small">${esc(x.detail)}</span></li>`).join('')}</ul></div>` : ''}
        ${t.weak && t.weak.length ? `<p class="small note-line"><b>Where the marks are going</b> (last three tests): ${t.weak.map((w) => `${esc(w.title)} <span class="tag ${num(w.pct) >= num(t.pass_pct) ? 'good' : 'bad'}">${num(w.pct)}%</span>`).join(' · ')}</p>` : ''}
        ${t.history.length ? `<ul class="list small history">${t.history.slice().reverse().slice(0, 5).map((h) => `<li><span class="tag ${h.passed ? 'good' : 'bad'}">${h.passed ? 'Passed' : 'Not passed'}</span> ${num(h.pct)}% (${num(h.right)}/${num(h.total)})${h.full ? ' full mock' : ''} <span class="dim">${ago(num(h.ts)) === 'now' ? 'just now' : `${ago(num(h.ts))} ago`}</span> <a href="/tests?review=${encodeURIComponent(h.id)}" data-link class="rv-link">Review</a></li>`).join('')}</ul>` : ''}`;
    const more = (r) => !!(r.c.exam || r.t.readiness || (r.t.weak && r.t.weak.length) || r.t.history.length);
    const has = more({ t, c });
    return `<div class="rw test">
      <div class="rw-line"><span class="rw-ring">${ring(c.seen, c.mastered, c.total, { glyph: markOf(c.lang, shortName(c)), lang: c.lang, label: false })}</span>
        <div class="rw-name"><h3>${esc(t.name)}</h3>
          <p class="dim small">${num(t.questions)} questions, ${num(t.minutes)} minutes, ${num(t.pass_pct)}% to pass</p>
          ${t.need ? `<p class="dim small">${esc(t.need)}</p>` : ''}${leftHtml(t.left)}${paceLine(paceOf(c.id), { esc })}
          ${rd || last || t.best != null ? `<p class="small rw-ready">${!rd ? '' : rd.ready ? '<span class="tag good">Ready for the real exam</span>' : `<span class="rw-pips"><span class="pips" aria-hidden="true">${rd.checks.map((x) => `<i class="${x.ok ? 'on' : ''}"></i>`).join('')}</span><span class="dim">${num(ticked)} of ${num(rd.checks.length)} ticked for the real exam</span></span>`}
            ${last ? `<span class="rw-last"><span class="tag ${last.passed ? 'good' : 'bad'}">${last.passed ? 'Passed' : 'Not passed'} ${num(last.pct)}%</span> <span class="dim">${ago(num(last.ts)) === 'now' ? 'just now' : `${ago(num(last.ts))} ago`}</span></span>` : ''}
            ${t.best != null ? `<span class="dim rw-last">Your best: ${num(t.best)}%</span>` : ''}</p>` : ''}</div>
        <div class="rw-stat"></div>
        <div class="rw-acts"><button class="btn rw-go" data-test="${esc(c.id)}" ${t.ready ? '' : 'disabled'}>Quick test</button>
          ${t.full ? `<button class="btn rw-full" data-full="${esc(c.id)}" title="Full mock: ${num(t.full.questions)} questions, ${num(t.full.minutes)} min"><span class="num">Full mock · ${num(t.full.minutes)} min</span></button>` : ''}${has ? rowToggle(key, t.name, dflt) : group.some(more) ? '<span class="rw-nomore"></span>' : ''}</div></div>
      ${has ? rowBody(key, detail, dflt) : ''}</div>`;
  };
  view.innerHTML = `<h1>Tests</h1><p class="dim lede">A test is timed, with no hints and no feedback until the end. The pass mark here is set above the real exam's, and the questions are harder, so that passing here means something. Anything you get wrong that you have studied goes back into your review queue.</p>
    ${exams.length ? `<h2 class="sec">Mock exams</h2><div class="panel rows">${exams.map(testLine).join('')}</div>` : ''}
    ${checks.length ? `<h2 class="sec">Checkpoints</h2><div class="panel rows">${checks.map(testLine).join('')}</div>` : ''}
    ${rows.length ? '' : '<div class="panel dim">Start a course to unlock its test.</div>'}`;
  bindRows();
  bindExam(view, { api, toast }, () => renderTests());
  if (mine.some((c) => c.kind === 'cert')) {
    const best = (k) => (OV.drills && OV.drills[k] ? ` <span class="dim small">best ${num(OV.drills[k].best)}%, ${num(OV.drills[k].runs)} run${num(OV.drills[k].runs) === 1 ? '' : 's'}</span>` : '');
    view.insertAdjacentHTML('beforeend', `<section class="panel"><h2>Drills</h2><p class="dim small">Ten fresh questions made on the spot, with the working shown. Speed at these comes only from doing a great many.</p>
      <div class="row"><button class="btn" data-drill="subnet">Subnetting</button>${best('subnet')}<button class="btn" data-drill="ports">Ports and protocols</button>${best('ports')}</div><div id="tables-slot"></div></section>`);
    view.querySelectorAll('[data-drill]').forEach((b) => { b.onclick = () => runDrill(b.dataset.drill); });
    tablesPanel($('#tables-slot'), { api, esc, num, toast, view, go: (p) => go(p) });      // (tables.js)
  }
  const dlangs = [...new Set(mine.filter((c) => c.kind === 'language').map((c) => String(c.lang || '').slice(0, 2)))].filter((l) => DRILL_LANGS[l]);
  if (dlangs.length) {
    const best = (k) => (OV.drills && OV.drills[k] ? ` <span class="dim small">best ${num(OV.drills[k].best)}%</span>` : '');
    view.insertAdjacentHTML('beforeend', `<section class="panel" id="lang-drills"><h2>Language drills</h2><p class="dim small">Fresh questions made on the spot: verb forms, and numbers, times, dates, prices and counters. Choose what you have studied; every answer shows the rule.</p>
      ${dlangs.map((l) => `<div class="row drill-row"><b class="grow">${esc(DRILL_LANGS[l])}</b>${l !== 'zh' ? `<button class="btn" data-ldrill="conj-${l}">Verbs</button>${best(`conj-${l}`)}` : ''}<button class="btn" data-ldrill="num-${l}">Numbers</button>${best(`num-${l}`)}</div>`).join('')}</section>`);
    view.querySelectorAll('[data-ldrill]').forEach((b) => { b.onclick = () => drillSetup(b.dataset.ldrill); });
  }
  if (OV.mistakes) view.insertAdjacentHTML('beforeend', `<section class="panel"><h2>Missed questions</h2><p class="dim small">${num(OV.mistakes)} question${num(OV.mistakes) === 1 ? '' : 's'} you got wrong, in sessions or tests, and have not yet put right.</p>
    <a class="btn primary" href="/study?kind=mistakes" data-link>Work through them</a></section>`);
  view.querySelectorAll('[data-test]').forEach((b) => { b.onclick = () => startTest(b.dataset.test, false); });
  view.querySelectorAll('[data-left]').forEach((b) => { b.onclick = () => startTest('', true, true, b.dataset.left); });
  // a full mock: how it runs is chosen first (tests.js)
  view.querySelectorAll('[data-full]').forEach((b) => { b.onclick = () => { const r = rows.find((x) => x.c.id === b.dataset.full);
    fullStart(r.t, { esc, num, view, start: (fwd) => startTest(b.dataset.full, true, fwd) }); }; });
}

const DRILL_LANGS = { es: 'Spanish', fr: 'French', zh: 'Chinese', ja: 'Japanese', ko: 'Korean' };
const drillPrefs = (kind, v) => {                 // the learner's last choices for this drill (this browser only)
  try {
    if (v === undefined) return JSON.parse(localStorage.getItem(`nereid.drill.${kind}`) || 'null');
    localStorage.setItem(`nereid.drill.${kind}`, JSON.stringify(v));
  } catch (_) { /* storage blocked: start from the defaults */ }
  return null;
};

/* Language drills: choose tenses or question types, the verb set and the length, then run. */
async function drillSetup(kind) {
  const [what, lang] = kind.split('-');
  const o = await api(`/api/drill/options?lang=${encodeURIComponent(lang)}`);
  if (o.ok === false) { toast(o.error); return; }
  const part = what === 'conj' ? o.conj : o.num;
  if (!part) { toast('No such drill.'); return; }
  const list = what === 'conj' ? part.tenses : part.kinds;
  const prev = drillPrefs(kind) || {};
  const on = new Set(Array.isArray(prev.pick) && prev.pick.length ? prev.pick : list.slice(0, what === 'conj' ? 2 : 3).map((t) => t.id));
  const size = [10, 20, 30].includes(prev.size) ? prev.size : 10;
  const sets = part.sets || [];
  const vset = sets.some((x) => x.id === prev.set) ? prev.set : (sets[0] || {}).id;
  const script = ['ja', 'ko', 'zh'].includes(o.lang);
  // how big the plain numbers get: the learner's last choice, else as far as their course has counted
  const ranges = what === 'num' ? (part.ranges || []) : [];
  const range = ranges.some((x) => x.id === prev.range) ? prev.range : part.range;
  view.innerHTML = `<h1>${esc(o.name)} ${what === 'conj' ? 'verbs' : 'numbers'}</h1>
    <p class="dim lede">${what === 'conj' ? 'Each question names a verb, a tense or form, and a person; type the form. Choose only what you have studied.' : 'Numbers both ways, clock times, dates, prices and counters. Choose the kinds you want.'} ${script ? 'Answer in the script or in its romanisation.' : 'A missing accent is accepted and pointed out.'}</p>
    <section class="panel"><h2>${what === 'conj' ? 'Tenses and forms' : 'Questions'}</h2><div class="optset" id="d-pick">${list.map((t) => `<label><input type="checkbox" value="${esc(t.id)}" ${on.has(t.id) ? 'checked' : ''}><span lang="${esc(o.lang)}">${esc(t.name)}</span>${t.en && t.en !== t.name ? `<span class="dim small">${esc(t.en)}</span>` : ''}</label>`).join('')}</div>
    ${sets.length > 1 ? `<h3>Verbs</h3><div class="optset" id="d-set">${sets.map((x) => `<label><input type="radio" name="d-set" value="${esc(x.id)}" ${x.id === vset ? 'checked' : ''}><span>${esc(x.name)}</span></label>`).join('')}</div>` : ''}
    ${ranges.length ? `<h3>Number size</h3><div class="optset" id="d-range">${ranges.map((x) => `<label><input type="radio" name="d-range" value="${esc(x.id)}" ${x.id === range ? 'checked' : ''}><span>${esc(x.name)}</span>${x.id === part.range ? '<span class="dim small">where your course has reached</span>' : ''}</label>`).join('')}</div>
      <p class="dim small">For the plain number questions. Times, dates, prices and counters keep their everyday sizes.</p>` : ''}
    <h3>Questions in a run</h3><div class="optset" id="d-size">${[10, 20, 30].map((n) => `<label><input type="radio" name="d-size" value="${n}" ${n === size ? 'checked' : ''}><span class="num">${n}</span></label>`).join('')}</div>
    <div class="row acts"><a class="btn" href="/tests" data-link>Back</a><button class="btn primary grow" id="d-go">Start</button></div></section>`;
  window.scrollTo(0, 0);        // (the drills sit low on the Tests page: this page starts at its top)
  $('#d-go').onclick = () => {
    const pick = [...view.querySelectorAll('#d-pick input:checked')].map((i) => i.value);
    if (!pick.length) { toast('Choose at least one.'); return; }
    const setIn = view.querySelector('#d-set input:checked');
    const opts = { size: num((view.querySelector('#d-size input:checked') || {}).value) || 10, set: setIn ? setIn.value : vset };
    opts[what === 'conj' ? 'tenses' : 'kinds'] = pick;
    const rangeIn = view.querySelector('#d-range input:checked');
    if (rangeIn) opts.range = rangeIn.value;
    drillPrefs(kind, { pick, size: opts.size, set: opts.set, range: opts.range });
    runDrill(kind, opts);
  };
}

async function runDrill(kind, opts) {
  const d = await api('/api/drill', opts ? { kind, opts } : { kind });
  if (d.ok === false) { toast(d.error); return; }
  document.body.classList.add('in-session');
  leaveGuard = null;
  let cur = 0; let score = 0;
  const done = () => {
    document.body.classList.remove('in-session');
    view.innerHTML = `<div class="session summary"><h1>${esc(d.name)}: ${score}/${d.questions.length}</h1>
      <p class="dim">${score === d.questions.length ? 'Clean. Do it again tomorrow, faster.' : 'Read the working on the ones you missed, then go again.'}</p>
      <div class="foot"><div class="row"><button class="btn grow" id="d-again">${d.questions.length === 10 ? 'Another ten' : `Another ${num(d.questions.length)}`}</button><a class="btn primary grow" href="/tests" data-link>Done</a></div></div></div>`;
    $('#d-again').onclick = () => runDrill(kind, opts);
    refresh();
  };
  const draw = () => {
    const q = d.questions[cur];
    view.innerHTML = `<div class="session"><div class="top"><button aria-label="Stop the drill" id="d-exit">Stop</button><div class="bar"><i style="width:${Math.round(100 * cur / d.questions.length)}%"></i></div><span class="tally num"><b>${cur + 1}</b> of ${d.questions.length}</span></div>
      <div class="ex"><p class="ask">${esc(d.name)}${q.hint ? ` · ${esc(q.hint)}` : ''}</p><h2 class="prompt" lang="${esc(q.lang || '')}">${esc(q.q)}</h2>
      ${q.choices ? `<div class="opts">${q.choices.map((c, i) => `<button class="opt" data-c="${i}"><span>${esc(c)}</span></button>`).join('')}</div>`
        : `<div class="typed"><input type="text" id="d-in" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" inputmode="text" aria-label="Your answer" enterkeyhint="done" lang="${esc(q.lang || '')}">
          ${(ACCENTS[q.lang] || []).length ? `<div class="accents">${ACCENTS[q.lang].map((a) => `<button type="button" data-acc="${esc(a)}" tabindex="-1">${esc(a)}</button>`).join('')}</div>` : ''}</div>`}
      <div class="foot" id="d-foot">${q.choices ? '' : '<button class="btn primary big" id="d-check">Check</button>'}</div></div></div>`;
    $('#d-exit').onclick = () => { document.body.classList.remove('in-session'); go('/tests', false); };
    let locked = false;
    const send = async (val) => {
      if (locked || !String(val).trim()) return; locked = true;
      const res = await api('/api/drill/answer', { drill: d.drill, n: q.n, answer: String(val) });
      if (res.ok === false) { toast(res.error); locked = false; return; }
      if (res.correct) score += 1;
      const box = $('#d-in'); if (box) { box.disabled = true; box.classList.add(res.correct ? 'ok' : 'no'); }
      view.querySelectorAll('.opt').forEach((o) => {
        o.disabled = true;
        if (q.choices[+o.dataset.c] === res.expected) { o.classList.add('right'); o.insertAdjacentHTML('beforeend', '<em class="mk">Right answer</em>'); }
        else if (q.choices[+o.dataset.c] === val) { o.classList.add('wrong'); o.insertAdjacentHTML('beforeend', '<em class="mk">Your answer</em>'); }
      });
      const slip = res.flag === 'accent' ? 'Right — mind the accents' : res.flag === 'tone' ? (q.lang === 'zh' ? 'Right — mind the tones' : 'Right — mind the long vowels') : 'Right';
      $('#d-foot').innerHTML = `<div class="verdict ${res.correct ? 'ok' : 'no'}" role="status"><div class="grow"><h3>${res.correct ? slip : 'Not quite'}</h3>
        <div class="ans" lang="${esc(q.lang || '')}">${esc(res.expected)}</div><p class="small">${esc(res.why)}</p></div></div><button class="btn primary big" id="d-next">Continue</button>`;
      const b = $('#d-next'); b.focus(); b.onclick = () => { cur += 1; if (cur >= d.questions.length) done(); else draw(); };
    };
    if (q.choices) view.querySelectorAll('.opt').forEach((o) => { o.onclick = () => send(q.choices[+o.dataset.c]); });
    else {
      const inp = $('#d-in'); inp.focus();
      view.querySelectorAll('[data-acc]').forEach((b) => { b.onclick = () => { const p = inp.selectionStart ?? inp.value.length; inp.value = inp.value.slice(0, p) + b.dataset.acc + inp.value.slice(inp.selectionEnd ?? p); inp.focus(); inp.setSelectionRange(p + 1, p + 1); }; });
      inp.onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); send(inp.value); } }; $('#d-check').onclick = () => send(inp.value); }
  };
  draw();
  window.scrollTo(0, 0);        // (started from low on the Tests page)
}

// ``forward``: an exam-shaped full mock (tests.js offers it): each answer is sent as the question is left and is final
// there (the server takes it once, in turn: mock.py), so there is no Back, no list of questions and no flag. An
// ordinary mock goes back freely and flags for review; the flagged ones are listed before it is handed in. The
// seconds each question is on screen are counted for the result and the review.
// ``left``: a forward-only mock left by a reload (POST /api/test/resume): it goes on from the next question in turn,
// with the time it has left; the answers before it are on the server and stay as they were given.
async function startTest(course, full, forward = false, left = null) {
  const t = left ? await api('/api/test/resume', { test: left }) : await api('/api/test/start', { course, full: !!full, forward: !!forward });
  if (t.ok === false) { toast(t.error); if (left) renderTests(); return; }
  document.body.classList.add('in-session');
  const qs = t.questions; const answers = qs.map(() => null); const flagged = new Set(); let cur = Math.min(num(t.from), qs.length - 1); let over = false; let sending = false;
  const fwd = !!t.forward; const spent = qs.map(() => 0); let shownAt = Date.now();
  // (shownAt is null while no question is on screen: the list before handing in)
  const clockOff = () => { if (shownAt != null) spent[cur] += Math.max(0, Date.now() - shownAt) / 1000; shownAt = Date.now(); };
  const deadline = Date.now() + (t.secs_left != null ? num(t.secs_left) * 1000 : num(t.minutes) * 60000);
  let timer = null;
  leaveGuard = async () => {
    if (over) return true;
    if (!confirm('Abandon this test? Nothing will be recorded.')) return false;
    over = true; clearInterval(timer);                       // this test's clock must never fire again
    api('/api/test/abandon', { test: t.test });
    return true;
  };
  const top = () => `<div class="top timed"><span class="where grow">${esc(t.name)}${fwd ? ' <span class="tag">forward only</span>' : ''}</span><span class="tally num">question <b>${cur + 1}</b> of ${qs.length}</span><span class="timer" id="t-clock" role="timer" aria-label="Time left"></span></div>`;
  const draw = () => {
    const q = qs[cur]; const typed = isTyped(q.mode); const listq = q.mode === 'multi' || q.mode === 'order' || HANDS.has(q.mode);
    view.innerHTML = `<div class="session">${top()}
      <div class="ex"><p class="ask">${esc(q.ask || '')}</p>
      ${questionHtml(q, answers[cur], 't')}
      ${fwd ? '<p class="dim small flagrow">Your answer is final when you go on: this test does not go back.</p>'
        : `<p class="flagrow"><button class="btn quiet" id="t-flag" aria-pressed="${flagged.has(cur)}">${flagged.has(cur) ? '⚑ Flagged for review (tap to clear)' : '⚐ Flag for review'}</button></p>
      <div class="qnav">${qs.map((_, i) => `<button class="${i === cur ? 'cur' : ''} ${answers[i] ? 'done' : ''} ${flagged.has(i) ? 'flag' : ''}" data-q="${i}" aria-label="Question ${i + 1}${flagged.has(i) ? ', flagged' : ''}${answers[i] ? '' : ', unanswered'}">${i + 1}</button>`).join('')}</div>`}
      <div class="foot"><div class="row">${fwd ? '' : `<button class="btn grow" id="t-prev" ${cur ? '' : 'disabled'}>Back</button>`}
        ${cur < qs.length - 1 ? '<button class="btn primary grow" id="t-next">Next</button>' : '<button class="btn primary grow" id="t-done">Submit test</button>'}</div></div></div></div>`;
    const read = bindQuestion(q, answers[cur], (v) => {
      answers[cur] = v;
      if (!fwd && !typed && !listq && v) { if (cur < qs.length - 1) move(cur + 1); else draw(); }
    });
    tick();
    const keep = () => { answers[cur] = read(); };
    function move(n) { keep(); clockOff(); const other = n !== cur; cur = n; draw(); if (other) window.scrollTo(0, 0); }      // another question starts at its top
    // forward only: the answer goes to the server as the question is left, and stays as it was given
    async function onward(last) {
      keep();
      if (!answers[cur] && !confirm(`Leave question ${cur + 1} unanswered? This test does not go back to it.`)) return;
      clockOff();
      const r = await api('/api/test/step', { test: t.test, n: cur, answer: answers[cur], secs: Math.round(spent[cur]) });
      if (over || sending) return;          // (the time ran out meanwhile: the test is being handed in, or is marked)
      if (r.ok === false && r.next == null) { toast(`${r.error} Your answer is still here: try again.`, 8000); return; }
      if (last) { submit(); return; }
      cur = r.ok === false ? num(r.next) : cur + 1; draw(); window.scrollTo(0, 0);
    }
    if (fwd) {
      if ($('#t-next')) $('#t-next').onclick = () => onward(false);
      if ($('#t-done')) $('#t-done').onclick = () => onward(true);
      keyHandler = (e) => { if (!typed && !listq && /^[1-9]$/.test(e.key)) { const o = view.querySelector(`.opt[data-i="${+e.key - 1}"]`); if (o) o.click(); } };
      return;
    }
    view.querySelectorAll('[data-q]').forEach((b) => { b.onclick = () => move(+b.dataset.q); });
    const inp = $('#t-in');
    if (inp) inp.onkeydown = (e) => { if (e.key === 'Enter' && cur < qs.length - 1) move(cur + 1); };
    $('#t-flag').onclick = () => { keep(); if (flagged.has(cur)) flagged.delete(cur); else flagged.add(cur); draw(); };
    $('#t-prev').onclick = () => move(cur - 1);
    if ($('#t-next')) $('#t-next').onclick = () => move(cur + 1);
    if ($('#t-done')) $('#t-done').onclick = () => { keep(); clockOff();
      if (!flagged.size && answers.every((a) => a)) submit(); else handIn(); };
    keyHandler = (e) => { if (!typed && !listq && /^[1-9]$/.test(e.key)) { const o = view.querySelector(`.opt[data-i="${+e.key - 1}"]`); if (o) o.click(); } };
  };
  // Before an ordinary mock is handed in: the questions flagged for review and those not answered, each a step away.
  const clip = (x, n) => (x.length <= n ? x : `${x.slice(0, n).replace(/\s+\S*$/, '')}…`);      // a long question, cut at a word
  const handIn = () => {
    keyHandler = null; shownAt = null;
    const list = qs.map((q, i) => ({ q, i })).filter(({ i }) => flagged.has(i) || !answers[i]);
    view.innerHTML = `<div class="session">${top()}
      <div class="ex handin"><h2>Before you hand it in</h2>
      <p class="dim">${[flagged.size ? `${flagged.size} flagged for review` : '', answers.filter((a) => !a).length ? `${answers.filter((a) => !a).length} not answered` : ''].filter(Boolean).join(', ')}. Open one to look at it again, or hand the test in as it is.</p>
      <ul class="list handin-list">${list.map(({ q, i }) => `<li><span class="num handin-n">${i + 1}</span><span class="grow handin-q">${esc(clip(String(q.prompt || q.ask || ''), 140))}</span>
        ${flagged.has(i) ? '<span class="tag">⚑ flagged</span>' : ''}${answers[i] ? '' : '<span class="tag">not answered</span>'}<button class="btn" data-goq="${i}">Open question ${i + 1}</button></li>`).join('')}</ul>
      <div class="foot"><div class="row"><button class="btn grow" id="t-back">Back to the test</button><button class="btn primary grow" id="t-hand">Hand it in</button></div></div></div></div>`;
    tick();
    view.querySelectorAll('[data-goq]').forEach((b) => { b.onclick = () => { cur = +b.dataset.goq; shownAt = Date.now(); draw(); window.scrollTo(0, 0); }; });
    $('#t-back').onclick = () => { shownAt = Date.now(); draw(); };
    $('#t-hand').onclick = () => submit();
    window.scrollTo(0, 0);
  };
  const tick = () => {
    if (over) return;
    const el = $('#t-clock'); if (!el) return;
    const left = Math.max(0, Math.round((deadline - Date.now()) / 1000));
    el.textContent = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`; el.classList.toggle('low', left < 60);
    if (left <= 0 && !over) submit(true);
  };
  timer = setInterval(() => { if (over) clearInterval(timer); else tick(); }, 1000);
  const submit = async (timeUp) => {
    if (over || sending) return; sending = true;
    const live = $('#t-in'); if (live) answers[cur] = live.value.trim() || null;
    if (timeUp && fwd && $('#t-clock')) {      // time is up on a question not yet sent: it goes as it stands
      clockOff();
      await api('/api/test/step', { test: t.test, n: cur, answer: answers[cur], secs: Math.round(spent[cur]) });
    } else if (timeUp) clockOff();
    const res = await api('/api/test/submit', { test: t.test, answers, secs: spent.map((s) => Math.round(s)), flags: [...flagged] });
    sending = false;
    if (res.ok === false) {
      // Keep every answer: the learner can submit again once the connection is back.
      toast(`${res.error} Your answers are still here — submit again.`, 8000);
      if (Date.now() >= deadline) { over = true; clearInterval(timer); leaveGuard = null; }
      return;
    }
    over = true; keyHandler = null; clearInterval(timer);
    leaveGuard = null; document.body.classList.remove('in-session');
    // (no toast here: the page below says the result, and a toast sat on its heading)
    const misses = res.review.filter((r) => !r.correct);
    view.innerHTML = `<div class="summary result"><h1>${res.passed ? 'You passed' : 'Not passed this time'}</h1>
      <p class="dim">${res.passed ? 'A pass at this level is a good sign for the real thing.' : res.overtime ? 'The time ran out before you finished.' : res.held ? `You need ${num(res.pass_pct)}% to pass. What you missed is listed below. The date on this device looks wrong, so no review was moved; Home says what to check.`
        : `You need ${num(res.pass_pct)}% to pass. What you missed is listed below, and the ones you have studied are back in your review queue.`}</p>
      <div class="gains"><div><b class="num">${num(res.pct)}%</b><span>score</span></div><div><b class="num">${num(res.right)}/${num(res.total)}</b><span>correct</span></div><div><b class="num">${num(res.pass_pct)}%</b><span>pass mark</span></div></div>
      <div class="row center"><a class="btn primary" id="t-review" href="/tests?review=${encodeURIComponent(res.id)}" data-link>Review every question</a></div>
      ${res.domains.length > 1 ? `<section class="panel left"><h2>By domain</h2>${res.domains.map((d) => `<div class="meter"><div class="row small"><span class="grow">${esc(d.title)}</span><b class="num">${num(d.pct)}%</b></div>
        <div class="bar ${num(d.pct) >= num(res.pass_pct) ? 'good' : 'bad'}"><i style="width:${num(d.pct)}%"></i></div></div>`).join('')}</section>` : ''}
      ${res.times ? timesHtml(res.times, res.review, { esc, num }) : ''}
      ${misses.length ? `<section class="panel left"><h2>What you missed</h2><ul class="list">${misses.map((m) => `<li><b>${esc(m.prompt)}</b>
        ${qs[m.n] && HANDS.has(qs[m.n].mode) ? `<div class="hx-review">${markedHtml(qs[m.n], m)}</div>`      // a hands-on question: every part, marked
          : `<div class="small"><span class="was">${m.given ? esc(m.given) : 'No answer'}</span> <span class="dim">should be</span> <span class="is">${esc(m.expected_k || m.expected)}</span>${m.expected_k ? ` <span class="yomi inline" lang="ja">${esc(m.expected)}</span>` : ''}</div>`}
        ${m.explain.whys && m.explain.whys[m.given] ? `<div class="small">Your choice: ${esc(m.explain.whys[m.given])}</div>` : ''}
        ${m.explain.why ? `<div class="dim small">${esc(m.explain.why)}</div>` : ''}</li>`).join('')}</ul></section>` : ''}
      <div class="row center"><a class="btn" href="/tests" data-link>Back to tests</a><a class="btn primary" href="/" data-link>Home</a></div></div>`;
    window.scrollTo(0, 0); refresh();
  };
  if (num(t.from) >= qs.length) { submit(); return; }      // continued with every answer already given: hand it in
  draw();
  window.scrollTo(0, 0);        // the Tests page may have been scrolled: the test starts at its top, the clock in view
}

// What the Backup row says: what the downloaded file leaves out, when the app last made a copy by itself and where
// those copies are (OV.backup, from state.backups()), and when a backup was last downloaded with this browser.
const BACKUP_KEY = 'nereid.backup';
function backupLines() {
  const b = OV.backup || {};
  let mine = ''; try { mine = localStorage.getItem(BACKUP_KEY) || ''; } catch (_) { /* no storage */ }
  return `<span>Download all your progress as one file, or restore from one. Books you have imported are not in that file${b.books ? `: they are kept in <span class="folder">${esc(b.books)}</span>, a folder to copy as well` : ''}.</span>
    ${b.dir ? `<span>${num(b.count) ? `The app also keeps copies by itself: the newest is from ${esc(longDay(b.last))} (${num(b.count)} kept: one a day for a week, then one a week, then one a month)` : 'The app also keeps copies by itself, one at the first save of each day, from the second day on'}, in <span class="folder">${esc(b.dir)}</span>. Any of them can be given to Restore.</span>` : ''}
    ${b.error ? `<span><b>${esc(b.error)}</b></span>` : ''}
    <span id="bk-mine">${mine ? `You last downloaded a backup with this browser on ${esc(longDay(mine))}.` : 'You have not downloaded a backup with this browser yet.'}</span>`;
}

/* ================= progress ================= */
async function renderProgress(params) {
  view.innerHTML = '<p class="loading">Loading…</p>';
  const s = await api('/api/stats?days=119');
  if (s.ok === false) { view.innerHTML = `<div class="panel">${esc(s.error)}</div>`; return; }
  const set = OV.settings; const g = OV.streak;
  ['cards', 'mastered', 'minutes', 'active_days', 'answers'].forEach((k) => { s[k] = num(s[k]); });
  s.accuracy = s.accuracy == null ? null : num(s.accuracy);
  s.forecast = (s.forecast || []).map(num); s.days.forEach((d) => { d.answers = num(d.answers); });
  const max = Math.max(1, ...s.forecast);
  const first = new Date(`${s.days[0].day}T12:00:00`); const pad = (first.getDay() + 6) % 7;
  const heat = `${'<i style="visibility:hidden"></i>'.repeat(pad)}${s.days.map((d) => `<i class="${d.answers >= 40 ? 'l3' : d.answers >= 15 ? 'l2' : d.answers ? 'l1' : ''}" title="${esc(d.day)}: ${d.answers} answers"></i>`).join('')}`;
  const mine = studyLines();
  // a setting's title is the label of its input (so a screen reader names the box, and a press on the title reaches it)
  const named = (id, title) => `<label for="${id}"><b>${title}</b></label>`;
  view.innerHTML = `<h1>Progress</h1>
    <div class="stats">
      <div class="stat"><b class="num">${s.cards}</b><span>items learned</span></div>
      <div class="stat"><b class="num">${s.mastered}</b><span>mastered (3+ weeks stable)</span></div>
      <div class="stat"><b class="num">${s.accuracy == null ? '–' : `${s.accuracy}%`}</b><span>first-try accuracy in the last 17 weeks</span></div>
      <div class="stat"><b class="num">${num(s.minutes_all)}</b><span>minutes studied in all, on ${num(s.study_days_all)} day${num(s.study_days_all) === 1 ? '' : 's'} with study time; ${num(s.minutes_week)} in the last 7 days</span></div>
    </div>
    <section class="panel"><h2>The last 17 weeks</h2><p class="dim small">Each square is a day. Stronger means more answers. Best streak: ${num(g.best)} day${num(g.best) === 1 ? '' : 's'}.${num(s.undos) > 0 ? ` Answers you took back with Undo: ${num(s.undos)}.` : ''}</p><div class="heat">${heat}</div></section>
    <section class="panel"><h2>Reviews coming due</h2><p class="dim small">How many items your memory will need you to revisit over the next two weeks.</p>
      <div class="cols">${s.forecast.map((n, i) => `<div class="${i ? '' : 'today'}" style="height:${Math.round(100 * n / max)}%" title="${i ? `In ${i} day${i > 1 ? 's' : ''}` : 'Today'}: ${n}"><span>${n || ''}</span></div>`).join('')}</div>
      <div class="row small dim between"><span>Today</span><span>In 2 weeks</span></div></section>
    <section class="panel"><h2>Courses</h2>${mine.map((c) => `<div class="meter"><div class="row small"><span class="grow"><b>${esc(c.label)}</b></span><span class="dim num">${num(c.seen)} of ${num(c.total)} learned, ${num(c.mastered)} mastered</span></div>
      <div class="bar"><i style="width:${Math.round(100 * num(c.seen) / Math.max(num(c.total), 1))}%"></i></div>
      ${c.track ? `<div class="small dim levels-line">${c.track.stages.map((x) => `<span class="${x.current ? 'now' : ''}">${esc(x.level)} ${num(x.pct)}%</span>`).join(' · ')}</div>` : ''}</div>`).join('')}</section>
    <section class="panel standing" id="standing-panel" aria-labelledby="st-h"><h2 id="st-h">Reviews and time</h2></section>
    <section class="panel" id="mistakes-panel" hidden></section>
    <section class="panel" id="sure-panel" aria-labelledby="sw-h" hidden></section>
    <section class="panel" id="aside-panel" aria-labelledby="aside-h"><h2 id="aside-h" tabindex="-1">Cards set aside</h2></section>
    <section class="panel"><h2>Settings</h2>
      <div class="setting"><div class="grow">${named('set-new', 'New items a day, per course')}<span id="set-new-d">A language counts as one course, whatever its level. More items now means more reviews later. 8 is a steady pace. Characters in a script unit (kana, Hangul, first hanzi) count half, so 8 a day is 16 of them.</span></div><input type="number" id="set-new" aria-describedby="set-new-d" min="0" max="40" value="${set.new_per_day}"></div>
      <div class="pace-set" id="pace-rows" hidden></div>
      <div class="setting"><div class="grow">${named('set-size', 'Session length')}<span id="set-size-d">The number of exercises in one session.</span></div><input type="number" id="set-size" aria-describedby="set-size-d" min="5" max="60" value="${set.session_size}"></div>
      <div class="setting"><div class="grow">${named('set-ret', 'Target recall')}<span id="set-ret-d">How sure you want to be of remembering an item when it comes back. Higher means more reviews.</span></div>
        <select class="in" id="set-ret" aria-describedby="set-ret-d">${[0.85, 0.9, 0.93].map((r) => `<option value="${r}" ${Math.abs(set.retention - r) < 0.005 ? 'selected' : ''}>${Math.round(r * 100)}%</option>`).join('')}</select></div>
      <div class="setting"><div class="grow">${named('set-audio', 'Spoken audio')}<span id="set-audio-d">${hasSpeech() ? 'Words and sentences are read aloud, and some exercises are by ear.' : 'This browser cannot speak aloud, so listening exercises become typing ones.'}</span></div>
        <input type="checkbox" id="set-audio" aria-describedby="set-audio-d" ${set.audio ? 'checked' : ''}></div>
      <div class="setting"><div class="grow"><b>Voices</b><div id="voices-row" class="voices-row"></div></div></div>
      <div class="setting"><div class="grow">${named('set-hand', 'Handwriting')}<span id="set-hand-d">Known characters are sometimes asked written, stroke by stroke, on a writing pad. Turn it off if you only type.</span></div>
        <input type="checkbox" id="set-hand" aria-describedby="set-hand-d" ${set.handwriting !== false ? 'checked' : ''}></div>
      <div id="prompt-set"></div>
      <div id="aids-set"></div>
      <div class="setting"><div class="grow"><b>Look</b><span>Clay by day, Neptune by night. Auto follows this device's light or dark setting. Your choice is remembered on this device only.</span></div>
        <div class="tabs seg" role="group" aria-label="Look" id="set-look">${[['auto', 'Auto'], ['day', 'Day'], ['night', 'Night']].map(([k, v]) => `<button type="button" data-pick="${k}" aria-pressed="${(window.studyLook ? window.studyLook.pref() : 'auto') === k}">${v}</button>`).join('')}</div></div>
      <div class="setting"><div class="grow"><b>Holiday mode</b><span>Freezes your study streak until you return. Studying ends it.</span></div>
        <button class="btn" id="set-hol">${g.holiday ? 'End the holiday' : 'Start a holiday'}</button></div>
      <div class="setting"><div class="grow"><b>Backup</b>${backupLines()}</div>
        <button class="btn" id="set-exp">Download backup</button><label class="btn">Restore<input type="file" id="set-imp" accept="application/json,.json" hidden></label></div>
    </section>
    <p class="dim small foot-note">Everything runs on this device: no account, no internet, nothing sent anywhere. How everything works, and what to do when something goes wrong: <a href="/help" data-link>Help</a>.</p>`;
  const save = async (patch) => { const r = await api('/api/settings', patch, 'PUT'); if (r.ok === false) toast(r.error); else { Object.assign(OV.settings, r); toast('Saved.'); } };
  drawVoices();
  drawPace($('#pace-rows'), { api, esc, num, toast });      // new items a day per course (tests.js)
  drawStanding($('#standing-panel'), learnedCtx());          // (learned.js)
  drawAside(params && params.get('show') === 'aside');      // (a course's "3 set aside" in the Library leads here)
  drawSureList($('#sure-panel'), { api });                  // sure, but wrong (prompts.js)
  drawPromptSettings($('#prompt-set'), { api, toast });     // the three prompts' switches (prompts.js)
  drawSwitches($('#aids-set'), learnedCtx());               // recall from a blank page, contrast sets: on or off (recall.js)
  api('/api/mistakes').then((m) => {
    const el = $('#mistakes-panel'); if (!el || m.ok === false || !m.count) return;
    el.hidden = false;
    el.innerHTML = `<h2>Mistakes to put right <span class="tag bad">${num(m.count)}</span></h2>
      <p class="dim small">Everything you answered wrong in a session or a test stays here until you get it right. The number is how many times it still has to be answered correctly.</p>
      <ul class="list">${m.items.slice(0, 20).map((x) => `<li><b>${esc(x.prompt)}</b> <span class="tag bad">×${num(x.n)}</span>${x.sure ? ' <span class="tag">sure, but wrong</span>' : ''} <span class="dim small">${esc(x.course)}</span>
        <div class="small"><span class="was">${x.given ? esc(x.given) : 'No answer'}</span> <span class="dim">should be</span> <span class="is">${esc(x.expected_k || x.expected)}</span>${x.expected_k ? ` <span class="yomi inline" lang="ja">${esc(x.expected)}</span>` : ''}</div></li>`).join('')}</ul>
      <a class="btn primary" href="/study?kind=mistakes" data-link>Work through them</a>`;
  });
  $('#set-new').onchange = (e) => save({ new_per_day: +e.target.value }).then(() => drawPace($('#pace-rows'), { api, esc, num, toast }));
  $('#set-size').onchange = (e) => save({ session_size: +e.target.value });
  $('#set-ret').onchange = (e) => save({ retention: +e.target.value });
  $('#set-audio').onchange = (e) => save({ audio: e.target.checked });
  $('#set-hand').onchange = (e) => save({ handwriting: e.target.checked });
  view.querySelectorAll('#set-look button').forEach((b) => { b.onclick = () => {
    if (window.studyLook) window.studyLook.set(b.dataset.pick);
    view.querySelectorAll('#set-look button').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
  }; });
  $('#set-hol').onclick = async () => { await api('/api/holiday', { on: !g.holiday }); go('/progress', false); };
  $('#set-exp').onclick = async () => {
    const data = await api('/api/export'); if (data.ok === false) { toast(data.error); return; }
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(data)], { type: 'application/json' }));
    a.download = `${appName().toLowerCase().replace(/[^a-z0-9]+/g, '-') || 'study'}-backup-${esc(OV.today.day)}.json`; a.click(); URL.revokeObjectURL(a.href);
    try { localStorage.setItem(BACKUP_KEY, String(OV.today.day)); } catch (_) { /* no storage: the line stays as it is */ }
    const said = $('#bk-mine'); if (said) said.textContent = `You last downloaded a backup with this browser on ${longDay(OV.today.day)}.`;
  };
  $('#set-imp').onchange = (e) => { restoreFrom(e.target.files[0]); e.target.value = ''; };
}

// Restore from a backup file (Progress, and the first screen of a fresh install). The server keeps the save as it
// stands before it replaces it, and refuses a backup with no progress in it while there is progress here: the
// page then asks again, in plain words, before it sends it a second time.
async function restoreFrom(f) {
  if (!f) return;
  let data; try { data = JSON.parse(await f.text()); } catch (_) { toast('That file is not a backup of this app.'); return; }
  const has = !!OV && OV.courses.some((c) => num(c.seen) > 0);
  if (has && !confirm('Replace all current progress with this backup? What you have now is kept first, beside the automatic copies.')) return;
  let r = await api('/api/import', data);
  if (r.ok === false && r.error && r.error.empty) {
    if (!confirm(`That backup holds no progress at all. Replace the ${num(r.error.have)} item${num(r.error.have) === 1 ? '' : 's'} you have learned here with nothing?`)) return;
    r = await api('/api/import?empty=1', data);
  }
  if (r.ok === false) { toast(typeof r.error === 'string' ? r.error : 'That file could not be restored.'); return; }
  toast(has ? 'Backup restored. What you had before is kept beside the automatic copies.' : 'Backup restored.', 7000);
  go('/', false);
}

/* ---------------- the list of cards set aside (Progress): what each asks, its note, the day, "Bring back" ---------------- */
// A ledger, a line a card, newest first. A line shows what the card asks (never its answer, and not its id: a word's id
// spells the word), its course, the note and the day it was set aside. "Bring back" puts the card in the schedule again
// exactly as it was. "Copy the list" gives the whole list as plain text (course, item id, what it asks, note), to hand to
// whoever looks after the courses: on the clipboard, or, where the browser will not write to it, as a text file. Neither
// leaves this device. (A card not met yet is set aside from its unit's page, in the Library.)
async function copyText(text, name) {
  try { await navigator.clipboard.writeText(text); return 'copied'; } catch (_) { /* no clipboard here (a page not on localhost, an old browser) */ }
  try {
    const ta = document.createElement('textarea'); ta.value = text; ta.readOnly = true; ta.className = 'sr'; document.body.appendChild(ta); ta.select();
    const ok = document.execCommand('copy'); ta.remove(); if (ok) return 'copied';
  } catch (_) { /* the old way is gone too: a file, then */ }
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type: 'text/plain' })); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000);      // (revoked at once, a download can fail)
  return 'saved';
}
async function drawAside(show) {
  const el = document.getElementById('aside-panel'); if (!el) return;
  const d = await api('/api/aside');
  if (!el.isConnected) return;
  const head = (n) => `<div class="aside-top"><h2 id="aside-h" tabindex="-1">Cards set aside${n ? ` <span class="tag">${num(n)}</span>` : ''}</h2>${n ? '<button type="button" class="btn" id="aside-copy">Copy the list</button>' : ''}</div>`;
  if (d.ok === false) { el.innerHTML = `${head(0)}<p class="err">${esc(d.error)}</p>`; return; }
  const items = d.items || [];
  const day = (v) => { const t = new Date(`${v}T12:00:00`); return v && !Number.isNaN(t.getTime()) ? t.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : ''; };
  const course = (r) => { const c = OV.courses.find((x) => x.id === r.course); return c ? courseLabel(c) : r.course_title; };
  const row = (r) => `<div class="rw"><div class="rw-line">
      <div class="rw-name"><h3 class="${String(r.prompt).length > 70 ? 'long' : ''}" ${r.lang ? `lang="${esc(r.lang)}"` : ''}>${esc(r.prompt)}</h3>
        <p class="dim small">${esc(course(r))}${r.picture ? ` · ${esc(r.picture)}` : ''} · ${esc(r.kind)}${day(r.day) ? ` · set aside ${esc(day(r.day))}` : ''}${r.met ? '' : ' · not met yet'}</p>
        ${r.note ? `<p class="aside-note"><span class="sr">Your note: </span>${esc(r.note)}</p>` : ''}</div>
      <div class="rw-acts"><button type="button" class="btn" data-back="${esc(r.item)}" aria-label="Bring back: ${esc(r.prompt)}">Bring back</button></div></div></div>`;
  el.innerHTML = `${head(items.length)}
    ${items.length ? `<p class="dim small">Not asked and not counted until you bring them back; each keeps its progress as it was. The notes are yours: copy the list for whoever looks after the courses.</p>
      <div class="rows aside-list">${items.map(row).join('')}</div>`
    : '<p class="dim aside-none">No cards are set aside. In a session, “Set this card aside” is under every marked answer.</p>'}`;
  // drawn again after a change (the counts in the nav and the courses with it); the heading takes the focus the button had
  const again = async () => { await refresh(); await drawAside(false); const h = document.getElementById('aside-h'); if (h) h.focus({ preventScroll: true }); };
  el.querySelectorAll('[data-back]').forEach((b) => { b.onclick = async () => {
    b.disabled = true;
    const r = await api('/api/aside/back', { item: b.dataset.back });
    if (r.ok === false) { b.disabled = false; toast(r.error); return; }
    toast('Brought back. It is in your schedule again, as it was.'); again();
  }; });
  const copy = el.querySelector('#aside-copy');
  if (copy) copy.onclick = async () => {
    const how = await copyText(d.text || '', `${appName().toLowerCase().replace(/[^a-z0-9]+/g, '-') || 'study'}-set-aside-${String(OV.today.day).replace(/[^0-9-]/g, '')}.txt`);
    toast(how === 'copied' ? 'The list is copied, as plain text.' : 'The list could not be copied here, so it was saved as a text file.');
  };
  if (show) el.scrollIntoView({ block: 'start' });
}

// Offline shell: after the first visit the pages load even with the server stopped
// (study itself needs the local server, which holds your progress).
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});

go(location.pathname + location.search, false);
