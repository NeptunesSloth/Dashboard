// Sect Academy — the app shell: the sect (a colony sim), study sessions, library, trials, progress.
// Everything is served from this origin; nothing is fetched from anywhere else.
// Vanilla JS, no build step. All server/user text goes through esc() before innerHTML.

import { ICON, backdrop, portrait } from '/art.js';
import { mountSect } from '/sect.js';
import { renderRead } from '/reader.js';
import { figure, label as pinLabel, introHtml as pictureIntro, labelAll, dragExercise, tapExercise } from '/pictures.js';
import { writeExercise } from '/handwriting.js';
import { hasSpeech, voiceFor, speak as say, noVoiceOnce, voiceNote, onVoices, voicesKnown, WINDOWS_HINT } from '/voices.js';
import { renderPlay, PLAY_ICON } from '/games.js';

const $ = (sel, root = document) => root.querySelector(sel);
const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
// Anything shown as a number is forced to be one, so a doctored save file cannot inject markup.
const num = (v) => { const n = Number(v); return Number.isFinite(n) ? n : 0; };
const TOKEN_KEY = 'sect.token';
const headers = () => { const t = localStorage.getItem(TOKEN_KEY) || ''; return t ? { 'x-academy-token': t } : {}; };

async function api(path, body, method) {
  try {
    const opts = { headers: headers() };
    if (body !== undefined) { opts.method = method || 'POST'; opts.headers = { 'Content-Type': 'application/json', ...headers() }; opts.body = JSON.stringify(body); }
    const r = await fetch(path, opts);
    if (r.status === 401) {
      // This copy of the app was started with an access token (SECT_ACADEMY_TOKEN).
      const t = prompt('This Sect Academy needs its access token:');
      if (t) { localStorage.setItem(TOKEN_KEY, t.trim()); return api(path, body, method); }
      return { ok: false, error: 'An access token is needed.' };
    }
    const data = await r.json().catch(() => ({}));
    if (!r.ok) return { ok: false, error: data.detail || `The server answered ${r.status}.` };
    return data;
  } catch (_) { return { ok: false, error: 'Cannot reach the server. Check your connection and try again.' }; }
}

const view = $('#view');
let OV = null;            // last overview
let leaveGuard = null;    // set while a session/trial is in flight

function toast(text, ms = 4200) {
  const t = document.createElement('div'); t.className = 'toast'; t.textContent = text;
  $('#toasts').appendChild(t); setTimeout(() => t.remove(), ms);
}
let lastProblem = '';
// Every field the UI prints as a bare number, by object. Strings are always esc()'d at the point of use.
const NUMERIC = {
  today: ['due', 'new_left', 'new_chars', 'answers', 'correct', 'sessions', 'new', 'reviews'],
  settings: ['new_per_day', 'session_size', 'retention', 'tz_offset_min'],
  course: ['total', 'seen', 'mastered', 'due', 'new_left', 'new_chars', 'strength', 'units_done'],
  unit: ['items', 'seen', 'mastered'],
};
const fix = (o, keys) => { if (o && typeof o === 'object') keys.forEach((k) => { if (k in o && o[k] !== null) o[k] = num(o[k]); }); return o; };
function scrub(ov) {
  fix(ov.today, NUMERIC.today); fix(ov.settings, NUMERIC.settings);
  (ov.courses || []).forEach((c) => { fix(c, NUMERIC.course); (c.units || []).forEach((u) => fix(u, NUMERIC.unit)); });
  Object.values(ov.placements || {}).forEach((pl) => fix(pl, ['passed_units', 'units', 'placed', 'asked', 'right']));
  (ov.tracks || []).forEach((t) => {
    fix(t, ['total', 'seen', 'mastered', 'due', 'new_left', 'new_chars', 'strength', 'units']);
    (t.stages || []).forEach((x) => fix(x, ['total', 'seen', 'mastered', 'due', 'units', 'pct']));
    (t.addons || []).forEach((x) => fix(x, ['total', 'seen', 'due', 'new_left', 'units', 'soon']));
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
// Settings: the voice each enrolled language will be spoken with (or that none is installed).
function voiceRows() {
  if (!hasSpeech()) return `<span>${esc(voiceNote(''))}</span>`;
  const seen = new Set(); const rows = []; let missing = false;
  for (const c of (OV && OV.courses) || []) {
    const b = String(c.lang || '').split('-')[0];
    if (!c.enrolled || c.kind !== 'language' || !b || seen.has(b)) continue;
    seen.add(b); const v = voiceFor(c.lang); const known = voicesKnown();
    if (!v && known) missing = true;
    rows.push(`<li><b>${esc(c.language || b)}</b>: ${v ? `${esc(v.name)} <span class="dim">(${esc(String(v.lang).replace('_', '-'))}, on this device)</span>` : (known ? '<span class="novoice">none installed</span>' : '<span class="dim">checking…</span>')}</li>`);
  }
  return `<span>Only voices installed on this device are used, so nothing you study is sent anywhere. A language with no voice is read and typed instead of spoken.</span>
    ${rows.length ? `<ul class="voices">${rows.join('')}</ul>` : '<span>Enrol in a language to see its voice here.</span>'}
    ${missing ? `<span>Adding one: ${esc(WINDOWS_HINT.replace('On Windows: ', 'on Windows, '))} Then restart the browser.</span>` : ''}`;
}
onVoices(() => { const el = document.getElementById('voices-row'); if (el) el.innerHTML = voiceRows(); });

/* ---------------- routing ---------------- */
// The reader lives in its own module; it gets the shell's helpers rather than copies of them.
const readCtx = { api, esc, num, toast, ICON, view, go: (p) => go(p), ov: () => OV, setKeys: (fn) => { keyHandler = fn; } };
// The sect is optional (settings.sect_enabled): with it off the app is study only, '/' is the study home and no Sect tab shows.
const sectOn = () => !OV || OV.settings.sect_enabled !== false;
const homeLabel = () => (sectOn() ? 'Return to the sect' : 'Return home');
const ROUTES = { '/': () => (sectOn() ? renderSect() : renderHome()), '/study': renderStudy, '/read': (params) => renderRead(params, readCtx), '/library': renderLibrary, '/trials': renderTrials, '/progress': renderProgress };
const NAV = [['/', 'sect', 'Sect'], ['/study', 'study', 'Study'], ['/read', 'read', 'Read'], ['/library', 'library', 'Library'], ['/trials', 'trials', 'Trials'], ['/progress', 'progress', 'Progress']];
const GUIDE = 'Elder Bai';
const guide = (mood = 'calm', size = 56) => portrait(GUIDE, { kind: 'elder', mood, size });
const face = (d, size = 48) => portrait(d.id + d.name, { root: d.root, size });

function drawNav() {
  const path = ROUTES[location.pathname] ? location.pathname : '/';
  const due = OV ? OV.today.due : 0;
  const nav = sectOn() ? NAV : [['/', 'sect', 'Home'], ...NAV.filter(([href]) => href !== '/')];
  $('#nav').innerHTML = nav.map(([href, glyph, label]) =>
    `<a href="${href}" data-link ${href === path ? 'aria-current="page"' : ''}>${ICON[glyph]}${label}${href === '/study' && due ? `<span class="badge">${due > 99 ? '99+' : due}</span>` : ''}</a>`).join('');
}
async function refresh() {
  const tz = -new Date().getTimezoneOffset();
  const ov = await api(`/api/overview?tz=${tz}`);
  if (ov && ov.courses) {
    OV = scrub(ov);
    if (ov.events && ov.events.length) showEvents(ov.events);
    if (ov.problem && ov.problem !== lastProblem) { lastProblem = ov.problem; toast(ov.problem, 12000); }
  }
  drawNav();
  return OV;
}
let herePath = location.pathname + location.search;
let sectView = null;
async function go(path, push = true) {
  if (leaveGuard && !(await leaveGuard())) {
    // The learner chose to stay: put the address bar back where the session lives.
    if (!push && location.pathname + location.search !== herePath) history.pushState({}, '', herePath);
    return;
  }
  leaveGuard = null; keyHandler = null;
  if (sectView) { sectView.stop(); sectView = null; }
  document.body.classList.remove('in-session');
  closeSheet();
  if (push && path !== location.pathname + location.search) history.pushState({}, '', path);
  herePath = path;
  const url = new URL(path, location.origin);
  await refresh();
  if (!OV) { view.innerHTML = `<div class="panel"><h2>The mountain gate is closed</h2><p class="dim">The server did not answer. Check that it is running, then try again.</p><button class="btn primary" id="retry">Try again</button></div>`; $('#retry').onclick = () => go(path, false); return; }
  if (!OV.sect.founded && sectOn()) { renderFounding(); return; }
  (ROUTES[url.pathname] || ROUTES['/'])(url.searchParams);
  view.focus({ preventScroll: true }); window.scrollTo(0, 0);
}
document.addEventListener('click', (e) => {
  const a = e.target.closest('a[data-link]'); if (!a) return;
  e.preventDefault(); go(a.getAttribute('href'));
});
window.addEventListener('popstate', () => go(location.pathname + location.search, false));

/* ---------------- play: the minigames live in games.js; this is their whole hook ---------------- */
ICON.play = PLAY_ICON;
ROUTES['/play'] = (params) => renderPlay(params, { api, esc, num, toast, view, go: (p) => go(p), setKeys: (fn) => { keyHandler = fn; } });
NAV.splice(NAV.length - 1, 0, ['/play', 'play', 'Play']);

/* ---------------- sheet ---------------- */
function openSheet(html) {
  const s = $('#sheet'); s.innerHTML = `<div class="body" role="dialog" aria-modal="true"><button class="btn quiet close" data-close>Close</button>${html}</div>`;
  s.hidden = false; s.onclick = (e) => { if (e.target === s || e.target.closest('[data-close]')) closeSheet(); };
  const f = $('.body', s); f.tabIndex = -1; f.focus();
}
function closeSheet() { const s = $('#sheet'); s.hidden = true; s.innerHTML = ''; }
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !$('#sheet').hidden) closeSheet(); });

/* ================= founding ================= */
/* A sect name from three small word lists: "Azure Cloud Sect", "Nine Lantern Pavilion", "Frost Lotus Valley". */
const SECT_FIRST = ['Azure', 'Crimson', 'Jade', 'Golden', 'Silver', 'Frost', 'Thunder', 'Cloud', 'Moon', 'Sun', 'Star', 'Nine', 'Seven', 'Hidden', 'Silent', 'Eternal', 'Heavenly', 'Misty', 'Scarlet', 'Violet', 'Iron', 'Ancient', 'Drifting', 'Burning', 'Falling', 'Endless', 'Twin', 'White', 'Black', 'Emerald'];
const SECT_SECOND = ['Lantern', 'Lotus', 'Peak', 'Cloud', 'Sword', 'Crane', 'Dragon', 'Phoenix', 'Tiger', 'Pine', 'Bamboo', 'Willow', 'River', 'Spring', 'Mist', 'Blossom', 'Feather', 'Moon', 'Star', 'Wind', 'Rain', 'Snow', 'Flame', 'Jade', 'Bell', 'Scroll', 'Mirror', 'Tortoise', 'Qilin', 'Plum'];
const SECT_KIND = ['Sect', 'Sect', 'Sect', 'Pavilion', 'Palace', 'Valley', 'Mountain', 'Peak', 'Hall', 'Manor', 'Temple', 'School', 'Gate', 'Sword Sect', 'Abode'];
function sectName() {
  const pick = (a) => a[Math.floor(Math.random() * a.length)];
  let a = pick(SECT_FIRST), b = pick(SECT_SECOND);
  while (b === a) b = pick(SECT_SECOND);
  let k = pick(SECT_KIND);
  if (k === 'Sword Sect' && b === 'Sword') k = 'Sect';
  if (k === 'Peak' && b === 'Peak') k = 'Sect';
  return `${a} ${b} ${k}`;
}

function renderFounding() {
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
  let step = 1; let openLang = null;
  let studyOnly = false;           // "Just study, no sect": step 2 is the last step, nothing is founded
  const tells = OV.sect.storytellers;
  let tell = 'balanced';

  view.innerHTML = `<div class="rite" style="--rite-bg:url(${backdrop('map')})">
    <div class="rite-panel">
      <ol class="rite-steps" aria-label="Founding steps">
        <li data-s="1">Name</li><li data-s="2">Arts</li><li data-s="3">World</li>
      </ol>
      <section class="rite-step" data-step="1">
        <h1>Found your sect</h1>
        <p class="rite-lede">Every answer you give from memory becomes qi. Qi raises your realm, and your realm raises the sect.</p>
        <label class="field"><span>Name of the sect</span><span class="namebox"><input type="text" id="f-name" maxlength="40" placeholder="${esc(sectName())}" autocomplete="off"><button type="button" class="dice" id="f-dice" title="Roll a sect name" aria-label="Roll a random sect name">🎲</button></span></label>
        <label class="field"><span>Your name as Sect Master</span><input type="text" id="f-master" maxlength="30" placeholder="Master Jay" autocomplete="off"></label>
        <div class="rite-foot"><span></span><button class="btn primary big" data-next>Choose your arts</button></div>
        <div class="rite-alt"><span>Rather not run a sect?</span><button type="button" class="btn quiet" id="f-study">Just study, no sect</button>
          <span class="dim small">The courses are the same. You can found a sect later in Progress, Settings.</span></div>
      </section>
      <section class="rite-step" data-step="2" hidden>
        <h2>What will you cultivate?</h2>
        <p class="rite-lede">Pick one or two to start. Each language is one long course, from its first words upward, and adds about eight new items a day. You can change them later in the library.</p>
        <div class="tongues" role="list">${langs.map(([l, native]) => `<button type="button" class="tongue" role="listitem" data-lang="${esc(l)}" aria-pressed="false" aria-expanded="false">
            <span class="native" lang="${esc((trackFor(l) || {}).lang || '')}">${esc(native)}</span><span class="en">${esc(l)}</span><span class="count" hidden>✓</span></button>`).join('')}</div>
        <div class="levels" id="f-levels" hidden></div>
        ${certs.length ? `<h3 class="rite-sub">Or a technical art</h3>
        <div class="seals">${certs.map((c) => `<button type="button" class="seal" data-id="${esc(c.id)}" aria-pressed="false" title="${esc(`${c.blurb} ${c.total} items.`)}">${esc(certName(c))}</button>`).join('')}</div>` : ''}
        <p class="rite-chosen" id="f-picked" aria-live="polite"></p>
        <p id="f-err2" class="rite-err" role="alert"></p>
        <div class="rite-foot"><button class="btn quiet" data-back>Back</button><button class="btn primary big" data-next>Next</button></div>
      </section>
      <section class="rite-step" data-step="3" hidden>
        <h2>How harsh is the world?</h2>
        <p class="rite-lede">The sect lives on its own clock. Disciples farm, build and cultivate whether or not you study; studying makes them better at it.</p>
        <div class="fates">${tells.map((t) => `<button type="button" class="fate" data-tell="${esc(t.id)}" aria-pressed="${t.id === tell}"><b>${esc(t.name)}</b><span>${esc(t.blurb)}</span></button>`).join('')}</div>
        <p id="f-err" class="rite-err" role="alert"></p>
        <div class="rite-foot"><button class="btn quiet" data-back>Back</button><button class="btn primary big" id="f-go">Found the sect</button></div>
      </section>
    </div>
  </div>`;

  const root = view.querySelector('.rite');
  const show = (n) => {
    step = n;
    if (n === 1) studyOnly = false;
    const steps = root.querySelector('.rite-steps');
    steps.querySelector('[data-s="1"]').textContent = studyOnly ? 'Study only' : 'Name';
    steps.querySelector('[data-s="3"]').hidden = studyOnly;
    root.querySelector('.rite-step[data-step="2"] [data-next]').textContent = studyOnly ? 'Begin studying' : 'Next';
    root.querySelectorAll('.rite-step').forEach((s) => { s.hidden = Number(s.dataset.step) !== n; });
    root.querySelectorAll('.rite-steps li').forEach((li) => { const s = Number(li.dataset.s); li.className = s === n ? 'now' : s < n ? 'done' : ''; li.setAttribute('aria-current', s === n ? 'step' : 'false'); });
    const f = root.querySelector(`.rite-step[data-step="${n}"] h1, .rite-step[data-step="${n}"] h2`); if (f) { f.tabIndex = -1; f.focus({ preventScroll: true }); }
    window.scrollTo({ top: 0 });
  };
  const sync = () => {
    const names = [];
    for (const t of tracks) {
      if (!picked.has(t.id)) continue;
      const extra = t.addons.filter((a) => picked.has(a.id)).map((a) => ADDON_NAME[a.addon] || a.title);
      names.push(`${t.language} (${t.span})${extra.length ? ` with ${extra.join(' and ')}` : ''}`);
    }
    certs.forEach((c) => { if (picked.has(c.id)) names.push(certName(c)); });
    root.querySelector('#f-picked').textContent = names.length ? `Chosen: ${names.join(', ')}` : '';
    root.querySelectorAll('.tongue').forEach((b) => {
      const t = trackFor(b.dataset.lang); const on = !!t && picked.has(t.id);
      b.querySelector('.count').hidden = !on;
      b.classList.toggle('has', on); b.classList.toggle('open', b.dataset.lang === openLang);
      b.setAttribute('aria-pressed', String(on)); b.setAttribute('aria-expanded', String(b.dataset.lang === openLang));
    });
    root.querySelectorAll('.seal').forEach((b) => { const on = picked.has(b.dataset.id); b.setAttribute('aria-pressed', String(on)); });
    root.querySelectorAll('.level').forEach((b) => b.setAttribute('aria-pressed', String(picked.has(b.dataset.id))));
  };
  // The open language's panel: the span of its one course, and its optional add-ons.
  const paintLevels = () => {
    const box = root.querySelector('#f-levels');
    const t = openLang && trackFor(openLang);
    if (!t) { box.hidden = true; box.innerHTML = ''; return; }
    box.hidden = false;
    box.innerHTML = `<div class="track-head"><b>${esc(t.language)}</b> <span class="span">${esc(t.span)} · ${num(t.total).toLocaleString('en')} items</span>
        <span class="tnote">One course: it begins at ${esc((t.stages[0] || {}).level || '')} and moves on to the next level by itself as you learn.</span></div>
      ${t.addons.length ? `<span class="track-sub">Add-ons, if you like</span>${t.addons.map((a) => `<button type="button" class="level" data-id="${esc(a.id)}" aria-pressed="false" ${a.units ? '' : 'disabled'}>
        <b>${esc(ADDON_NAME[a.addon] || a.title)}</b><span>${a.units ? `${esc(ADDON_NOTE[a.addon] || '')} · ${num(a.total)} items` : 'Pictures coming soon'}</span></button>`).join('')}` : ''}
      <button type="button" class="linkish small track-drop" data-unpick="${esc(t.id)}">Remove ${esc(t.language)}</button>`;
    sync();
  };
  root.addEventListener('click', (e) => {
    const t = e.target.closest('button'); if (!t || !root.contains(t)) return;
    if (t.matches('[data-next]')) {
      if (step === 2 && !picked.size) { root.querySelector('#f-picked').textContent = 'Choose at least one art to cultivate.'; return; }
      if (step === 2 && studyOnly) { found(true); return; }
      show(step + 1); return;
    }
    if (t.matches('[data-back]')) { show(step - 1); return; }
    if (t.id === 'f-study') { studyOnly = true; show(2); return; }
    if (t.classList.contains('tongue')) {
      const tr = trackFor(t.dataset.lang); if (!tr) return;
      if (!picked.has(tr.id)) { picked.add(tr.id); openLang = t.dataset.lang; }      // tapping a language takes up all of it
      else openLang = openLang === t.dataset.lang ? null : t.dataset.lang;
      paintLevels(); sync(); return;
    }
    if (t.matches('[data-unpick]')) {
      const tr = tracks.find((x) => x.id === t.dataset.unpick);
      if (tr) { picked.delete(tr.id); tr.addons.forEach((a) => picked.delete(a.id)); }
      openLang = null; paintLevels(); sync(); return;
    }
    if (t.classList.contains('level')) {
      const id = t.dataset.id; if (picked.has(id)) picked.delete(id); else picked.add(id);
      const tr = tracks.find((x) => x.addons.some((a) => a.id === id)); if (tr && picked.has(id)) picked.add(tr.id);
      sync(); return;
    }
    if (t.classList.contains('seal')) { const id = t.dataset.id; if (picked.has(id)) picked.delete(id); else picked.add(id); sync(); return; }
    if (t.classList.contains('fate')) { tell = t.dataset.tell; root.querySelectorAll('.fate').forEach((b) => b.setAttribute('aria-pressed', String(b === t))); }
  });
  root.querySelector('#f-dice').addEventListener('click', () => {
    const f = root.querySelector('#f-name'); let n = sectName(); for (let i = 0; i < 5 && n === f.value; i++) n = sectName();
    f.value = n; f.focus(); f.select();
  });
  root.querySelector('#f-name').addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); root.querySelector('#f-master').focus(); } });
  root.querySelector('#f-master').addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); show(2); } });
  show(1); sync();
  root.querySelector('#f-name').focus();
  const found = async (only) => {
    const list = [...picked];
    if (!list.length) { show(2); root.querySelector('#f-picked').textContent = 'Choose at least one art to cultivate.'; return; }
    // Study only: no name is asked; the one typed (or the one on offer) is kept for a sect founded later.
    const nameBox = $('#f-name');
    const res = await api('/api/setup', { name: nameBox.value || (only ? nameBox.placeholder : ''), master: $('#f-master').value, courses: list, storyteller: tell, study_only: !!only });
    if (res.ok === false) { $(only ? '#f-err2' : '#f-err').textContent = res.error; return; }
    await refresh();
    offerPlacement(list);
  };
  $('#f-go').onclick = () => found(false);
}

/* ================= sect home ================= */
// New items today, said honestly: characters of a script unit count half, so a day of 8 holds 16 of them.
const newWord = (n, chars) => (num(chars) > 0 && num(chars) >= num(n) ? `new character${num(n) === 1 ? '' : 's'}` : 'new');
const newNote = (n, chars) => (num(chars) > 0 ? `${num(chars) >= num(n) ? 'Characters count' : `${num(chars)} of them are characters, which count`} half toward your ${num(OV.settings.new_per_day)} new a day.` : '');
// Japanese: an entry with a kanji spelling (l2_k, ex_k) shows it as the main line and the kana as its reading underneath.
const yomi = (kanji, kana) => (kanji ? `<span class="yomi" lang="ja">${esc(kana)}</span>` : '');
// Where a conversation unit is best taken: "A1 unit 10: Shopping".
const afterLabel = (a) => `${a.level ? `${esc(a.level)} ` : ''}unit ${num(a.n)}: ${esc(a.title)}`;
const ago = (ts) => { const s = Date.now() / 1000 - ts; if (s < 90) return 'now'; if (s < 3600) return `${Math.round(s / 60)}m`; if (s < 86400) return `${Math.round(s / 3600)}h`; return `${Math.round(s / 86400)}d`; };

const shortName = (c) => { const [a, b] = String(c.title).split(' — '); return c.kind === 'language' && b ? `${a} ${b.split(' ')[0]}` : a; };
// A language's levels are one course (a track, OV.tracks); conversations, picture lessons and swearing are its add-ons.
const ADDON_NAME = { talk: 'Conversations', pictures: 'Picture lessons', swear: 'Swearing & slang' };
const ADDON_NOTE = { talk: 'Spoken exchanges', pictures: 'Words on pictures', swear: 'Opt-in: rude words, to understand real speech' };
const trackOf = (id) => (OV.tracks || []).find((t) => t.id === id) || null;
const addonName = (c) => ADDON_NAME[c.addon] || String(c.title).split(' — ').pop();
const isStage = (c) => !!c.track && !c.addon;
// A course as the learner names it: "French · A2", "French · Conversations", "Security+".
function courseLabel(c) {
  const t = c.track ? trackOf(c.track) : null;
  if (!t) return shortName(c);
  return c.addon ? `${t.language} · ${addonName(c)}` : `${t.language} · ${t.level}`;
}
// What you study: one line per enrolled language (its current level), one per add-on or other course.
function studyLines() {
  const out = (OV.tracks || []).filter((t) => t.enrolled).map((t) => ({ id: t.id, label: `${t.language} · ${t.level}`, due: t.due, new_left: t.new_left, new_chars: t.new_chars, seen: t.seen, total: t.total, mastered: t.mastered, track: t }));
  OV.courses.filter((c) => c.enrolled && !isStage(c)).forEach((c) => out.push({ id: c.id, label: courseLabel(c), due: c.due, new_left: c.new_left, new_chars: c.new_chars, seen: c.seen, total: c.total, mastered: c.mastered, course: c }));
  return out;
}

function todayPanel() {
  const t = OV.today, g = OV.sect;
  const mine = OV.courses.filter((c) => c.enrolled);
  const work = t.due + t.new_left;
  let head, sub, btn, mood = 'calm', tone = '';
  if (!mine.length) {
    head = 'Choose an art to study'; sub = 'You are not enrolled in any course yet. Pick one in the library to begin.';
    btn = `<a class="btn primary big" href="/library" data-link>Open the library</a>`; mood = 'think'; tone = 'rest';
  } else if (g.seclusion) {
    head = sectOn() ? 'The gates are sealed' : 'You are on holiday';
    sub = sectOn() ? 'You are in seclusion. Your study streak is frozen and the sect stands still until you return.' : 'Your study streak is frozen until you return. Studying ends the holiday.';
    btn = `<button class="btn primary big" data-act="unseclude">${sectOn() ? 'Reopen the gates' : 'End the holiday'}</button>`; tone = 'rest';
  } else if (work > 0) {
    head = g.studied_today ? 'There is more, if you wish' : 'Your study for today';
    sub = `<span class="counts"><span class="count"><b class="num">${t.due}</b>to review</span><span class="count new"><b class="num">${t.new_left}</b>${newWord(t.new_left, t.new_chars)}</span></span>${t.new_chars ? `<p class="dim small" style="margin:6px 0 0">${newNote(t.new_left, t.new_chars)}</p>` : ''}`;
    btn = `<a class="btn primary big" href="/study" data-link>${g.studied_today ? 'Keep studying' : 'Begin studying'}</a>`;
    mood = g.studied_today ? 'happy' : 'calm';
  } else {
    head = 'Today is complete'; sub = `Nothing more is due until tomorrow. ${sectOn() ? 'Tend the sect, or sharpen' : 'Read something, or sharpen'} your weakest items.`;
    btn = `<a class="btn big" href="/study?practice=1" data-link>Practice weak items</a>`; mood = 'happy'; tone = 'rest';
  }
  const extras = [OV.mistakes ? `<a class="chip" href="/study?kind=mistakes" data-link>Put right ${num(OV.mistakes)} mistake${num(OV.mistakes) === 1 ? '' : 's'}</a>` : '',
    OV.can_listen && hasSpeech() ? '<a class="chip" href="/study?kind=listen" data-link>Listening practice</a>' : ''].join('');
  const risk = g.streak_at_risk && !g.seclusion && work > 0 ? `<p class="small" style="margin:6px 0 0;font-weight:700">Study today to keep your ${g.streak}-day streak${g.grace ? ` (${g.grace} rest day${g.grace > 1 ? 's' : ''} in reserve)` : ''}.</p>` : '';
  const lines = studyLines();
  const chips = lines.length > 1 && work > 0 && !g.seclusion ? `<div class="chips">${lines.filter((c) => c.due + c.new_left > 0).map((c) =>
    `<a class="chip" href="/study?course=${encodeURIComponent(c.id)}" data-link>${esc(c.label)} <span class="dim num">${num(c.due + c.new_left)}</span></a>`).join('')}</div>` : '';
  const named = lines.length === 1 && work > 0 && !g.seclusion ? `<p class="dim small" style="margin:6px 0 0">${esc(lines[0].label)}</p>` : '';
  return `<section class="panel today ${tone}"><div class="says">${guide(mood)}<div class="bubble"><h2>${head}</h2>${named}<div style="margin-top:6px">${sub}</div>${risk}
      ${sectOn() ? '<p class="dim small" style="margin:8px 0 0">Each correct answer gives you qi and the sect a point of insight for research. A finished session lifts every disciple\'s mood.</p>' : ''}</div></div>
    <div class="row">${btn}</div>${chips}${extras ? `<div class="chips">${extras}</div>` : ''}</section>`;
}

// One line above the sect tabs, so study stays in reach without pushing the tabs down; the full panel sits below them.
function studyStrip() {
  const t = OV.today, g = OV.sect;
  const mine = OV.courses.filter((c) => c.enrolled);
  const work = t.due + t.new_left;
  let text, btn, tone = '';
  if (!mine.length) { text = 'Choose an art to study.'; btn = '<a class="btn primary" href="/library" data-link>Library</a>'; }
  else if (g.seclusion) { text = 'The gates are sealed: the sect stands still.'; btn = '<button class="btn primary" data-act="unseclude">Reopen the gates</button>'; tone = 'rest'; }
  else if (work > 0) {
    text = `${g.studied_today ? 'More if you wish' : 'Study today'}: <b class="num">${num(t.due)}</b> to review, <b class="num">${num(t.new_left)}</b> ${newWord(t.new_left, t.new_chars)}${g.streak_at_risk ? ` <span class="small">(keeps your ${num(g.streak)}-day streak)</span>` : ''}`;
    btn = `<a class="btn primary" href="/study" data-link>${g.studied_today ? 'Keep studying' : 'Begin'}</a>`;
  } else { text = 'Today\'s study is complete.'; btn = '<a class="btn" href="/study?practice=1" data-link>Practice</a>'; tone = 'rest'; }
  return `<section class="panel studystrip ${tone}" aria-label="Today's study"><span class="grow">${text}</span>${btn}
    <button type="button" class="linkish small" data-jump-study>Details ↓</button></section>`;
}

function masterPanel() {
  const g = OV.sect; const m = g.pawns.find((p) => p.master);
  if (!m) return '<section class="panel"></section>';
  const week = Array.from({ length: g.week.goal }, (_, i) => `<i class="${i < g.week.days ? 'on' : ''}"></i>`).join('');
  return `<section class="panel realm"><div class="who">${portrait(m.id + m.name, { root: m.root, size: 64, kind: 'master', mood: m.mood >= 65 ? 'happy' : 'calm' })}<span class="ring"></span></div>
    <div class="grow"><b>${esc(m.name)}</b> <span class="tag blue">${esc(m.realm)} · ${esc(m.stage)}</span>
      <div class="bar violet" title="${m.qi} of ${m.qi_need} qi"><i style="width:${m.qi_pct}%"></i></div>
      <div class="small dim" style="margin-top:4px">${ICON.qi} ${m.qi} / ${m.qi_need} qi. You gain it by meditating in the sect and by studying.</div>
      <div class="mini"><span><b class="num">${g.pawns.length}</b>disciples</span><span><b class="num">${g.wealth.toLocaleString()}</b>sect wealth</span>
        <span title="${g.week.days} of ${g.week.goal} study days this week"><b class="week">${week}</b>study week</span></div></div></section>`;
}

function renderSect() {
  sectView = mountSect({
    view, $, esc, api, toast, openSheet, closeSheet,
    sect: () => OV.sect, setSect: (s) => { OV.sect = s; }, todayPanel, masterPanel, studyStrip,
    bindToday: (root) => {
      root.querySelectorAll('[data-act="unseclude"]').forEach((un) => { un.onclick = async () => { await api('/api/sect/seclusion', { on: false }); go('/', false); }; });
      const jump = root.querySelector('[data-jump-study]');
      if (jump) jump.onclick = () => { const z = root.querySelector('#z-study'); if (z) z.scrollIntoView({ behavior: 'smooth' }); };
    },
  });
}

/* ================= study home (the sect is off) ================= */
function renderHome() {
  const lines = studyLines();
  const g = OV.sect;
  const streak = num(g.streak);
  view.innerHTML = `<div class="studyhome"><h1>Today</h1>
    ${todayPanel()}
    ${lines.length ? `<section class="panel"><h2>Your arts</h2>${lines.map((c) => `<div class="home-art"><div class="row small"><span class="grow"><b>${esc(c.label)}</b>
        <span class="dim num">${num(c.seen)}/${num(c.total)} learned, ${num(c.mastered)} mastered</span></span>
        ${num(c.due) + num(c.new_left) ? `<a class="chip" href="/study?course=${encodeURIComponent(c.id)}" data-link>${num(c.due)} due · ${num(c.new_left)} ${newWord(c.new_left, c.new_chars)}</a>` : '<span class="tag">Done today</span>'}</div>
      <div class="bar jade" style="margin-top:6px"><i style="width:${Math.round(100 * num(c.seen) / Math.max(num(c.total), 1))}%"></i></div></div>`).join('')}</section>` : ''}
    <div class="stats home-stats">
      <div class="stat"><b class="num">${streak}</b><span>day streak${num(g.best_streak) > streak ? ` (best ${num(g.best_streak)})` : ''}</span></div>
      <div class="stat"><b class="num">${num(OV.today.answers)}</b><span>answers today</span></div>
      <div class="stat"><b class="num">${num(OV.today.sessions)}</b><span>session${num(OV.today.sessions) === 1 ? '' : 's'} today</span></div>
    </div>
    <div class="chips home-links"><a class="chip" href="/read" data-link>Read</a><a class="chip" href="/library" data-link>Library</a><a class="chip" href="/trials" data-link>Trials and drills</a><a class="chip" href="/progress" data-link>Progress and settings</a></div>
  </div>`;
  view.querySelectorAll('[data-act="unseclude"]').forEach((un) => { un.onclick = async () => { await api('/api/sect/seclusion', { on: false }); go('/', false); }; });
}

/* ================= placement ================= */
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
    rows.push({ id: c.id, title: c.title, p: placed[c.id], sub: `${num(c.units.length)} units` });
  }
  const line = (r) => {
    if (!r.p) return `<span class="dim small">${esc(r.sub)}</span>`;
    const where = r.p.level ? `, you start at ${esc(r.lang)} ${esc(r.p.level)}` : '';
    return `<span class="dim small">Tested: ${num(r.p.right)}/${num(r.p.asked)} right, ${num(r.p.passed_units)} unit${num(r.p.passed_units) === 1 ? '' : 's'} known${where}</span>`;
  };
  const todo = rows.filter((r) => !r.p);
  view.innerHTML = `<div class="found"><div class="guide">${guide('think', 72)}<div class="speech">${todo.length ? 'Before we begin: how much do you already know?' : 'Your levels are set.'}</div></div>
    <h1>Find your level</h1>
    <p class="dim">A short test checks a course a unit at a time and stops when it finds your level. Units you already know are skipped (they come back as reviews, so a lucky guess is caught). You can test again later from the library.</p>
    ${rows.map((r) => `<div class="pick place-row ${r.p ? 'done' : 'test'}" style="cursor:default"><span class="grow"><b>${esc(r.title)}</b><br>${line(r)}</span>
      ${r.p ? '<span class="tag">Done</span>' : `<button class="btn primary" data-place="${esc(r.id)}">Take the test</button>`}</div>`).join('')}
    <div class="foot"><button class="btn ${todo.length ? '' : 'primary'} big" id="pl-skip">${todo.length ? 'Skip the tests and start from the beginning' : sectOn() ? 'Continue to the sect' : 'Continue'}</button></div></div>`;
  view.querySelectorAll('[data-place]').forEach((b) => { b.onclick = () => runPlacement(b.dataset.place, () => offerPlacement(ids)); });
  $('#pl-skip').onclick = () => go('/', false);
}

async function runPlacement(course, done) {
  const first = await api('/api/placement/start', { course });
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
      view.innerHTML = `<div class="session"><div class="top"><button aria-label="Stop the test" id="pl-exit">✕</button>
          <div class="bar azure"><i style="width:${Math.round(100 * num(b.unit) / Math.max(num(b.units), 1))}%"></i></div><span class="dim small num">unit ${num(b.unit) + 1}/${num(b.units)}</span></div>
        <div class="ex"><div class="guide">${guide('think')}<div class="speech">${b.level ? `${esc(b.level)} · ` : ''}${esc(b.unit_title)}: ${esc(q.ask || '')}</div></div>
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
        view.innerHTML = `<div class="session summary">${guide(res.passed_units ? 'happy' : 'calm', 96)}<h1>${res.passed_units ? 'Your level is found' : 'You start at the beginning'}</h1>
          <p class="dim">${esc(title)}</p>
          <div class="gains"><div><b class="num">${num(res.passed_units)}/${num(res.units)}</b><span>units known</span></div><div><b class="num">${num(res.placed)}</b><span>items skipped</span></div>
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
}

/* A question with no feedback (placement, trials): text box, single choice, choose-N or put-in-order. */
function questionHtml(q, value, idp) {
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
  zh: 'ā á ǎ à ē é ě è ī í ǐ ì ō ó ǒ ò ū ú ǔ ù ǖ ǘ ǚ ǜ'.split(' '), ja: 'ā ī ū ē ō'.split(' ') };
const TYPED = new Set(['type_l2', 'listen', 'cloze_type', 'build_l2', 'glyph_type']);
const TILES = new Set(['build_l2']);
// A question answered by typing: the typed modes, and one line of a conversation asked on its own (placement, trials).
const isTyped = (m) => TYPED.has(m) || /^line:\d+$/.test(String(m));

async function renderStudy(params) {
  const practice = params && params.get('practice') === '1';
  const course = (params && params.get('course')) || '';
  view.innerHTML = '<p class="loading">Preparing your session…</p>';
  const kind = params && ['mistakes', 'listen'].includes(params.get('kind')) ? params.get('kind') : '';
  const s = await api('/api/session', { course, practice, kind });
  if (!s.exercises || !s.exercises.length) {
    const t = OV.today;
    view.innerHTML = `<div class="panel summary" style="max-width:560px;margin:8vh auto"><h1>${kind ? 'Nothing here yet' : practice ? 'Nothing to practice yet' : 'Nothing is due'}</h1>
      <p class="dim">${kind ? esc(s.error || '') : practice ? 'Practice draws on items you have already learned. Finish a first session and come back.'
        : (t.sessions ? 'You have finished today\'s reviews and new items. They will return when your memory needs them.' : 'There is nothing scheduled right now.')}</p>
      <div class="row" style="justify-content:center;margin-top:16px">
        ${!practice && OV.courses.some((c) => c.seen > 0) ? '<a class="btn" href="/study?practice=1" data-link>Practice weak items</a>' : ''}
        ${!practice ? '<a class="btn" href="/library" data-link>Learn more today</a>' : ''}
        <a class="btn primary" href="/" data-link>${homeLabel()}</a></div></div>`;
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
  const tag = (ex) => (ex.retry ? ' <span class="tag gold">once more</span>' : ex.echo ? ' <span class="tag jade">practice</span>' : '');
  const st = { done: 0, first: 0, correct: 0, qi: 0, insight: 0, start: Date.now(), events: [], finished: false };
  leaveGuard = async () => {
    if (st.finished || !st.first) return true;
    if (!confirm('Leave this session? Your answers so far are saved.')) return false;
    await finish(true); return true;
  };
  const shell = (inner) => {
    view.innerHTML = `<div class="session"><div class="top"><button aria-label="Leave session" id="s-exit">✕</button>
      <div class="bar" role="progressbar" aria-valuemin="0" aria-valuemax="${total}" aria-valuenow="${st.done}"><i style="width:${Math.round(100 * st.done / Math.max(total, 1))}%"></i></div>
      <span class="dim small num">${st.done}/${total}</span></div><div class="ex">${inner}</div></div>`;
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
    if (res.ok === false) {
      leaveGuard = null;
      view.innerHTML = `<div class="session summary"><h1>Your answers are saved</h1>
        <p class="dim">The session could not be closed, so today's reward has not been paid yet: ${esc(res.error)}</p>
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
    const petals = acc >= 70 ? `<div class="petals" aria-hidden="true">${Array.from({ length: 18 }, (_, i) => `<i style="left:${(i * 53) % 100}%;animation-delay:${(i % 6) * 0.18}s"></i>`).join('')}</div>` : '';
    view.innerHTML = `<div class="session summary">${petals}${guide(acc >= 70 ? 'happy' : 'calm', 96)}<h1>${s.practice ? 'Practice complete' : 'Session complete'}</h1>
      <p class="dim">${acc >= 90 ? (sectOn() ? 'Clean recall. The sect grows stronger.' : 'Clean recall.') : acc >= 70 ? 'Solid work. The misses will come back until they stick.' : 'A hard session is where memory is built. The misses come back until they stick.'}</p>
      <div class="gains"><div><b class="num">${acc}%</b><span>first try</span></div>${sectOn() ? `<div><b class="num">+${num(st.qi)}</b><span>qi</span></div><div><b class="num">+${num(st.insight)}</b><span>insight</span></div>` : `<div><b class="num">${num(st.first)}</b><span>answered</span></div>`}</div>
      ${res && res.counted === false && !s.practice ? '<p class="dim small">Finish a whole session for it to count toward your streak.</p>' : ''}
      ${events.length ? `<ul class="list panel">${events.map((e) => `<li>${esc(e.text)}</li>`).join('')}</ul>` : ''}
      <div class="foot"><div class="row">
        ${res && res.due_left > 0 && !s.practice ? '<a class="btn grow" href="/study" data-link>Keep going</a>' : ''}
        <a class="btn primary grow" href="/" data-link>${homeLabel()}</a></div></div></div>`;
    refresh();
  }

  function showNotes() {
    const n = notes.shift();
    shell(`<div class="guide">${guide('calm')}<div class="speech">A new chapter opens. Read this once, then we practise.</div></div>
      <div class="introcard"><span class="newtag">New unit</span><h2 style="margin:2px 0 4px">${esc(n.title)}</h2>
      <p class="dim">${esc(n.goal)}</p>${md(n.notes)}</div><div class="foot"><button class="btn primary big" id="s-next">Start learning</button></div>`);
    $('#s-next').onclick = next; $('#s-next').focus();
  }

  function next() {
    if (notes.length) return showNotes();
    const ex = queue.shift();
    if (!ex) return finish(false);
    if (ex.mode === 'intro') return intro(ex);
    tellNoVoice(ex.lang);
    if (ex.mode === 'listen' && !canSpeak(ex.lang)) { ex.mode = 'type_l2'; ex.prompt = ex.hint; ex.ask = 'Type the translation'; }
    exercise(ex);
  }

  function intro(ex) {
    const c = ex.card; const lang = ex.lang;
    if (c.type === 'picture') {
      // A picture's new words, all on the painting at once.
      shell(`<div class="guide">${guide('calm')}<div class="speech">A new picture. Read each word on it aloud, then put them back yourself.</div></div>
        <div class="introcard">${pictureIntro(c, lang, sayBtn)}</div>
        <div class="foot"><button class="btn primary big" id="s-next">Got it</button></div>`);
      labelAll(view, c.pins); bindSay();
      $('#s-next').onclick = next; $('#s-next').focus();
      return;
    }
    if (c.type === 'dialogue') {
      // A new conversation: the whole exchange, both parts, to read aloud before playing your own part.
      const mine = (l) => l.who === c.you;
      shell(`<div class="guide">${guide('calm')}<div class="speech">A new conversation. Read it through aloud, both parts. Then you play your part.</div></div>
        <div class="introcard"><span class="newtag">New conversation</span><h2 style="margin:2px 0 4px">${esc(c.title)}</h2><p class="dim small">${esc(c.scene || '')}</p>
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
    shell(`<div class="guide">${guide('calm')}<div class="speech">Something new. Read it, say it aloud, then continue.</div></div>
      <div class="introcard"><span class="newtag">New</span>${body}${c.note ? `<div class="note">${esc(c.note)}</div>` : ''}</div>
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
    shell(`<div class="guide">${guide(ex.retry ? 'think' : 'calm')}<div class="speech">${esc(ex.ask || '')}${ex.retry ? ' <span class="tag gold">once more</span>' : ''}</div></div>
      ${questionHtml(ex, null, 's')}<div class="foot" id="s-foot"><button class="btn primary big" id="s-check">Check</button></div>`);
    const read = bindQuestion(ex, null, () => {});
    keyHandler = null;
    $('#s-check').onclick = async () => {
      const given = read();
      if (locked || !given || (ex.mode === 'multi' && given.length !== num(ex.pick)) || (ex.mode === 'order' && given.length !== ex.steps.length)) {
        if (!locked) toast(ex.mode === 'multi' ? `Choose ${num(ex.pick)}.` : 'Place every step first.');
        return;
      }
      locked = true;
      const res = await api('/api/answer', { session: s.session, item: ex.item, mode: ex.mode, answer: given, retry: !!ex.retry });
      if (res.ok === false) { locked = false; toast(res.error); return; }
      if (!ex.retry) {
        st.first += 1; st.correct += res.correct ? 1 : 0; st.qi += (res.rewards && res.rewards.qi) || 0; st.insight += (res.rewards && res.rewards.insight) || 0;
        if (res.rewards && res.rewards.events && res.rewards.events.length) { st.events.push(...res.rewards.events); showEvents(res.rewards.events); }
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
      shell(`<div class="guide">${guide(ex.retry ? 'think' : 'calm')}<div class="speech">${esc(ex.title)}${ex.retry ? ' <span class="tag gold">once more</span>' : ''}</div></div>
        <p class="dim small" style="margin:-6px 0 10px">${esc(ex.scene)}</p>
        <div class="chat">${log.join('')}<div class="say me cue"><div class="l1">Say: ${esc(ln.l1)}</div></div></div>
        ${build ? t.html : `<div class="typed"><input type="text" id="s-in" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" lang="${esc(ex.lang)}" aria-label="Your reply" enterkeyhint="done">
          ${accents.length ? `<div class="accents">${accents.map((a) => `<button type="button" data-acc="${a}" tabindex="-1">${a}</button>`).join('')}</div>` : ''}</div>`}
        <div class="foot" id="s-foot"><button class="btn primary big" id="s-check">Reply</button></div>`);
      const chat = view.querySelector('.chat'); chat.scrollTop = chat.scrollHeight;
      let read;
      if (build) read = t.bind();
      else {
        const inp = $('#s-in'); inp.focus(); read = () => inp.value;
        inp.onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); $('#s-check').click(); } };
        view.querySelectorAll('[data-acc]').forEach((b) => { b.onclick = () => { const p = inp.selectionStart ?? inp.value.length; inp.value = inp.value.slice(0, p) + b.dataset.acc + inp.value.slice(inp.selectionEnd ?? p); inp.focus(); inp.setSelectionRange(p + 1, p + 1); }; });
      }
      let locked = false;
      $('#s-check').onclick = async () => {
        const said = read().trim();
        if (locked || !said) return;
        locked = true;
        const res = await api('/api/line', { item: ex.item, index: ln.index, answer: said });
        if (res.ok === false) { locked = false; toast(res.error); return; }
        given.push(said); marks.push(!!res.correct);
        log.push(bubble('me', res.l2 || res.expected, ln.l1, res.correct ? 'ok' : 'no', res.rom, res.l2_k));
        speak(res.l2 || res.expected, ex.lang);
        $('#s-foot').innerHTML = `<div class="verdict ${res.correct ? 'ok' : 'no'}" role="status">${guide(res.correct ? 'happy' : 'oops', 52)}<div class="grow">
            <h3>${res.correct ? (res.flag ? 'Right, with a small slip' : 'Good') : 'A native speaker would say'}</h3><div class="ans" lang="${esc(ex.lang)}">${esc(res.l2_k || res.l2 || res.expected)}</div>${yomi(res.l2_k, res.l2)}${res.rom ? `<div class="rom">${esc(res.rom)}</div>` : ''}
            ${res.correct ? '' : `<p class="dim small">You said: ${esc(said)}</p>`}<p class="dim small">Now say it aloud.</p></div></div>
          <button class="btn ${res.correct ? 'primary' : 'seal'} big" id="s-next">Continue</button>`;
        const b = $('#s-next'); b.focus(); b.onclick = () => { at += 1; step(); };
      };
      keyHandler = null;
    };
    const finishDialogue = async () => {
      const res = await api('/api/answer', { session: s.session, item: ex.item, mode: ex.mode, answer: given, retry: !!ex.retry });
      if (res.ok === false) { toast(res.error); return; }
      if (!ex.retry) {
        st.first += 1; st.correct += res.correct ? 1 : 0; st.qi += (res.rewards && res.rewards.qi) || 0; st.insight += (res.rewards && res.rewards.insight) || 0;
        if (res.rewards && res.rewards.events && res.rewards.events.length) { st.events.push(...res.rewards.events); showEvents(res.rewards.events); }
      }
      if (res.correct) st.done += 1; else queue.splice(Math.min(3, queue.length), 0, { ...ex, retry: true });
      const right = marks.filter(Boolean).length;
      shell(`<div class="guide">${guide(res.correct ? 'happy' : 'think')}<div class="speech">${res.correct ? (right === mine.length ? 'That conversation went well.' : 'You got through it. A few lines to polish.') : 'Let us run that conversation again.'}</div></div>
        <div class="chat full">${(res.explain.dialogue || []).map((l) => bubble(l.mine ? 'me' : 'them', l.l2, l.l1, '', l.rom, l.l2_k)).join('')}</div>
        <p class="dim small">${right} of ${mine.length} of your lines were right${!ex.retry && res.next_days != null ? (num(res.next_days) <= 0 ? '. It returns later in this session.' : `. Next rehearsal in ${num(res.next_days)} day${num(res.next_days) === 1 ? '' : 's'}.`) : '.'}</p>
        <div class="foot"><button class="btn primary big" id="s-next">Continue</button></div>`);
      const b = $('#s-next'); b.onclick = next; b.focus();
    };
    step();
  }

  // Picture lessons (pictures.js draws them; the scoring is the same as every other exercise).
  const tally = (res, n, right) => {      // first answers only (callers skip retries)
    st.first += n; st.correct += right; st.qi += (res.rewards && num(res.rewards.qi)) || 0; st.insight += (res.rewards && num(res.rewards.insight)) || 0;
    if (res.rewards && res.rewards.events && res.rewards.events.length) { st.events.push(...res.rewards.events); showEvents(res.rewards.events); }
  };
  function picture(ex) {
    const ctx = { view, shell, guide, sayBtn, bindSay, speak };
    if (ex.mode === 'pic_drag') {
      return dragExercise(ex, { ...ctx,
        submit: async (placements) => {
          const res = await api('/api/answer/picture', { session: s.session, pins: placements, retry: !!ex.retry });
          if (res.ok === false) toast(res.error);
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
          $('#s-foot').innerHTML = `<div class="verdict ${wrong.length ? 'no' : 'ok'}" role="status">${guide(wrong.length ? 'oops' : 'happy', 52)}<div class="grow">
            <h3>${wrong.length ? `${num(res.right)} of ${num(res.total)} in place` : 'Every word in its place'}</h3>
            ${wrong.length ? `<p class="dim small">The red labels show where each word belongs. ${wrong.length === 1 ? 'That one comes' : 'Those come'} back in a moment.</p>` : ''}
            ${!ex.retry && !s.practice && nd.length ? `<p class="dim small">${Math.min(...nd.map(num)) <= 0 ? 'Some return later in this session.' : `Next review in ${Math.min(...nd.map(num))} day${Math.min(...nd.map(num)) === 1 ? '' : 's'}.`}${res.rewards && res.rewards.qi ? ` +${num(res.rewards.qi)} qi` : ''}</p>` : ''}</div></div>
            <button class="btn ${wrong.length ? 'seal' : 'primary'} big" id="s-next">Continue</button>`;
          const b = $('#s-next'); b.onclick = next; b.focus(); keyHandler = null;
        } });
    }
    return tapExercise(ex, { ...ctx,
      submit: async (given) => {
        const res = await api('/api/answer', { session: s.session, item: ex.item, mode: ex.mode, answer: given, retry: !!ex.retry });
        if (res.ok === false) { toast(res.error); return res; }
        if (!ex.retry && !ex.echo) tally(res, 1, res.correct ? 1 : 0);
        if (!res.correct && !ex.retry && !ex.echo) dropEcho(ex.item);
        if (res.correct) st.done += 1; else queue.splice(Math.min(3, queue.length), 0, { ...ex, retry: true });
        feedback(ex, res, given);
        return res;
      } });
  }

  // Handwriting (handwriting.js draws and hints; the server replays the strokes and grades them).
  function writing(ex) {
    return writeExercise(ex, { view, shell, guide, sayBtn, bindSay, speak,
      submit: async (body) => {
        const res = await api(body.self ? '/api/answer' : '/api/answer/write', body.self
          ? { session: s.session, item: ex.item, mode: 'glyph_self', answer: body.verdict === 'right' ? 'right' : 'wrong', retry: !!ex.retry }
          : { session: s.session, item: ex.item, chars: body.chars, assisted: !!body.assisted, retry: !!ex.retry });
        if (res.ok === false) { toast(res.error); return res; }
        if (!ex.retry) tally(res, 1, res.correct ? 1 : 0);
        if (res.correct) st.done += 1; else queue.splice(Math.min(3, queue.length), 0, { ...ex, retry: true });
        feedback(ex, res, '');
        return res;
      } });
  }

  function exercise(ex) {
    if (ex.mode === 'pic_drag' || ex.mode === 'pic_tap') { keyHandler = null; return picture(ex); }
    if (ex.mode === 'glyph_write') { keyHandler = null; return writing(ex); }
    if (ex.mode === 'multi' || ex.mode === 'order') return listExercise(ex);
    if (ex.mode === 'dialogue_build' || ex.mode === 'dialogue_type') return dialogue(ex);
    const lang = ex.lang; const typed = TYPED.has(ex.mode);
    const long = (ex.prompt || '').length > 90;
    let top;
    if (ex.mode === 'listen') top = `<div style="text-align:center">${sayBtn(ex.say, lang, 'huge')}<p class="dim small">Tap to hear it again. <button class="btn quiet" id="s-mute" style="min-height:32px;padding:0 8px">I can't listen now</button></p></div>`;
    else top = `${ex.picture ? figure(ex.picture, ex.pins, { buttons: false }) : ''}<div class="prompt ${long ? 'long' : ''} ${ex.big ? 'big' : ''}" lang="${esc(lang)}">${esc(ex.prompt_k || ex.prompt)} ${ex.say ? sayBtn(ex.say, lang) : ''}</div>${yomi(ex.prompt_k, ex.prompt)}${ex.rom ? `<div class="rom">${esc(ex.rom)}</div>` : ''}${ex.sub ? `<div class="sub">${esc(ex.sub)}${yomi(ex.sub_kana, ex.sub_kana)}</div>` : ''}`;
    const tile = TILES.has(ex.mode) ? tiles(ex.bank, ex.bank_rom) : null;
    const accents = typed && !tile ? (ACCENTS[(lang || '').slice(0, 2)] || []) : [];
    const input = tile ? tile.html : typed ? `<div class="typed"><input type="text" id="s-in" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" lang="${esc(lang)}" aria-label="Your answer" enterkeyhint="done">
        ${accents.length ? `<div class="accents">${accents.map((a) => `<button type="button" data-acc="${a}" tabindex="-1">${a}</button>`).join('')}</div>` : ''}</div>`
      : `<div class="opts">${ex.choices.map((c, i) => { const k = (ex.choices_k || {})[c]; return `<button class="opt" data-i="${i}"><kbd>${i + 1}</kbd><span>${esc(k || c)}${yomi(k, c)}</span></button>`; }).join('')}</div>`;
    shell(`<div class="guide">${guide(ex.retry ? 'think' : 'calm')}<div class="speech">${esc(ex.ask || '')}${tag(ex)}</div></div>${top}${input}
      <div class="foot" id="s-foot">${typed ? '<button class="btn primary big" id="s-check">Check</button>' : ''}</div>`);
    bindSay();
    if (ex.say && ex.mode !== 'choose_l2') speak(ex.say, lang);
    let locked = false;
    const submit = async (given, btn) => {
      if (locked) return; locked = true;
      const res = await api('/api/answer', { session: s.session, item: ex.item, mode: ex.mode, answer: given, retry: !!ex.retry, claim: !!ex.claim });
      if (res.ok === false) { locked = false; toast(res.error); return; }
      if (!ex.retry && !ex.echo) {
        st.first += 1; st.correct += res.correct ? 1 : 0; st.qi += (res.rewards && res.rewards.qi) || 0; st.insight += (res.rewards && res.rewards.insight) || 0;
        if (res.rewards && res.rewards.events && res.rewards.events.length) { st.events.push(...res.rewards.events); showEvents(res.rewards.events); }
        if (!res.correct) dropEcho(ex.item);
      }
      if (res.correct) st.done += 1;
      else queue.splice(Math.min(3, queue.length), 0, { ...ex, retry: true, claim: false });   // it comes back until it is right
      view.querySelectorAll('.opt').forEach((o) => {
        o.disabled = true; const txt = ex.choices[+o.dataset.i];
        if (txt === res.expected) o.classList.add('right'); else if (o === btn) o.classList.add('wrong');
      });
      const inp = $('#s-in'); if (inp) inp.disabled = true;
      feedback(ex, res, given);
    };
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
      if (!typed && !locked && /^[1-4]$/.test(e.key)) { const o = view.querySelector(`.opt[data-i="${+e.key - 1}"]`); if (o) o.click(); }
    };
  }

  function feedback(ex, res, given) {
    const x = res.line || res.explain || {};      // one line of a conversation asked alone: that line is the pair shown
    if (ex.picture && x.pin && ex.mode !== 'pic_tap') pinLabel(view, x.pin.n, x.l2, res.correct ? 'ok' : 'no');   // the word, on its place
    const zh = String(ex.lang || '').startsWith('zh');
    const flag = res.flag === 'tone' ? (zh ? 'Right — but mind the tones.' : 'Right — but mind the long vowels.') : res.flag === 'accent' ? 'Right — mind the accents.' : res.flag === 'typo' ? 'Right — with a small slip.' : 'Correct';
    // the right letters with no tone (or no long vowel): say so, instead of a bare "Not quite"
    const miss = res.flag === 'no_tone' ? (zh ? 'The right letters, but the tone is missing' : 'Nearly: the long vowel is missing') : 'Not quite';
    const when = ex.echo && !ex.retry ? 'A second look at something new. Practice only: its schedule does not change.' : !ex.retry && !s.practice && res.next_days != null ? (num(res.next_days) <= 0 ? 'It returns later in this session.' : `Next review in ${num(res.next_days)} day${num(res.next_days) === 1 ? '' : 's'}.`) : '';
    let detail;
    if (x.whys) {
      // Best-answer questions: say under each option why it is best or why it is weaker.
      view.querySelectorAll('.opt').forEach((o) => {
        const text = ex.choices[+o.dataset.i]; const why = x.whys[text];
        if (why && !o.querySelector('.whyopt')) { const d = document.createElement('small'); d.className = 'whyopt'; d.textContent = why; o.querySelector('span').appendChild(d); }
      });
    }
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
    $('#s-foot').innerHTML = `<div class="verdict ${res.correct ? 'ok' : 'no'}" role="status">${guide(res.correct ? 'happy' : 'oops', 52)}<div class="grow"><h3>${res.correct ? flag : miss}</h3>
      ${showExpected ? `<div class="ans">${esc(res.expected)}</div>` : ''}${detail}
      ${when ? `<p class="dim small">${when}${!ex.retry && res.rewards && res.rewards.qi ? ` +${num(res.rewards.qi)} qi` : ''}</p>` : ''}</div></div>
      <button class="btn ${res.correct ? 'primary' : 'seal'} big" id="s-next">Continue</button>`;
    if (TYPED.has(ex.mode) || ex.mode === 'choose_l2') speak(x.l2 || res.expected, ex.lang);
    const b = $('#s-next'); b.onclick = next; b.focus();
    keyHandler = null;
  }

  next();
}
let keyHandler = null;
document.addEventListener('keydown', (e) => { if (keyHandler && !e.metaKey && !e.ctrlKey && !e.altKey) keyHandler(e); });
window.addEventListener('beforeunload', (e) => { if (leaveGuard && document.body.classList.contains('in-session')) { e.preventDefault(); e.returnValue = ''; } });

/* ================= library ================= */
function renderLibrary(params) {
  const cid = params && params.get('course'); const uid = params && params.get('unit');
  if (cid && uid) return renderUnit(cid, uid);
  const others = OV.courses.filter((c) => !c.track);
  const mine = others.filter((c) => c.enrolled), rest = others.filter((c) => !c.enrolled);
  const tracks = OV.tracks || [];
  const myTracks = tracks.filter((t) => t.enrolled), restTracks = tracks.filter((t) => !t.enrolled);
  const few = myTracks.length + mine.length <= 2;
  const HUE = { tongues_west: ['#5bb6ff', 'Fr'], tongues_south: ['#ff8a5c', 'Es'], ward_hall: ['#2fd39a', 'Sec'] };
  const LANG_HUE = { fr: ['#5bb6ff', 'Fr'], es: ['#ff8a5c', 'Es'], zh: ['#f2b84b', '中'], ja: ['#ec8fae', '日'], ko: ['#7fd1c7', '한'] };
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
        ${enrolled && u.seen > 0 && !u.done ? `<span class="bar thin jade" style="display:block"><i style="width:${Math.round(100 * u.seen / Math.max(u.items, 1))}%"></i></span>` : ''}</span></button>`;
    }).join('')}${(c.soon || []).map((u) => `<div class="step locked soon"><span class="node">${ICON.lock}</span>
        <span><b>${esc(u.title)}</b><span class="dim small">Picture coming soon: this lesson opens once its painting is in.</span></span></div>`).join('')}</div></details>`;
  };
  const card = (c) => {
    const [hue, mark] = HUE[c.hall] || ['#a78bfa', '·'];
    return `<section class="panel course">
    <header><span class="crest" style="background:${hue};color:#10233f" aria-hidden="true">${c.hall === 'ward_hall' ? esc((c.exam && c.exam.code || 'Sec').slice(0, 3)) : mark}</span>
      <div class="grow"><h2>${esc(c.title)}</h2><p class="dim small" style="margin:2px 0 0">${esc(c.blurb)}</p></div>
      ${c.enrolled ? `<span class="tag jade">Enrolled</span>` : !c.units.length && (c.soon || []).length ? '<span class="tag gold">Pictures coming soon</span>' : `<button class="btn primary" data-enroll="${esc(c.id)}">Begin this course</button>`}</header>
    ${c.enrolled ? `<div class="row small"><span class="grow dim">${num(c.seen)} of ${num(c.total)} learned · ${num(c.mastered)} mastered · memory ${num(c.strength)}%</span></div>
      <div class="bar jade" style="margin:6px 0 12px"><i style="width:${Math.round(100 * c.seen / Math.max(c.total, 1))}%"></i></div>
      <div class="row"><a class="btn primary" href="/study?course=${encodeURIComponent(c.id)}" data-link>Study this art <span class="num">${num(c.due + c.new_left)}</span></a>
        ${c.seen < c.total ? `<button class="btn" data-more="${esc(c.id)}">Learn 5 more today</button>` : ''}
        ${c.seen < c.total ? `<button class="btn" data-place="${esc(c.id)}">${(OV.placements || {})[c.id] ? 'Retake the placement test' : 'Placement test'}</button>` : ''}
        <button class="btn quiet" data-drop="${esc(c.id)}">Set aside</button></div>` : ''}
    ${units(c, c.enrolled, c.enrolled && few, '')}
  </section>`;
  };
  // One card per language: its levels as one strip, its add-ons below, each level's units to browse.
  const trackCard = (t) => {
    const [hue, mark] = LANG_HUE[String(t.lang).slice(0, 2)] || ['#a78bfa', '·'];
    const stages = t.stages.map((x) => byId(x.id)).filter(Boolean);
    const curIdx = t.stages.findIndex((x) => x.current);
    const strip = `<ol class="stages" aria-label="Levels">${t.stages.map((x, i) => {
      const cls = t.enrolled && x.current ? 'now' : x.pct >= 100 ? 'done' : '';
      return `<li class="stage ${cls}" ${t.enrolled && x.current ? 'aria-current="step"' : ''} title="${esc(x.title)}: ${num(x.seen)} of ${num(x.total)} met">
        <b>${esc(x.level)}</b><span class="bar thin ${cls === 'now' ? 'gold' : 'jade'}"><i style="width:${num(x.pct)}%"></i></span><span class="pct num">${num(x.pct)}%</span>${i < t.stages.length - 1 ? '<span class="arrow" aria-hidden="true">▸</span>' : ''}</li>`;
    }).join('')}</ol>`;
    const cur = curIdx >= 0 ? t.stages[curIdx] : null;
    const addons = t.addons.map((a) => byId(a.id)).filter(Boolean);
    return `<section class="panel course langcourse">
    <header><span class="crest" style="background:${hue};color:#10233f" aria-hidden="true" lang="${esc(t.lang)}">${esc(mark)}</span>
      <div class="grow"><h2>${esc(t.language)}</h2><p class="dim small" style="margin:2px 0 0">One course, ${esc(t.span)}: ${num(t.total).toLocaleString('en')} items in ${num(t.units)} units. Each level opens as you finish introducing the one before.</p></div>
      ${t.enrolled ? `<span class="tag jade">Enrolled · ${esc(t.level)}</span>` : `<button class="btn primary" data-enroll="${esc(t.id)}">Begin ${esc(t.language)}</button>`}</header>
    ${strip}
    ${t.enrolled ? `<div class="row small"><span class="grow dim">${cur ? `Now: <b>${esc(cur.title.split(' — ').pop())}</b> · ` : ''}${num(t.seen)} of ${num(t.total)} learned · ${num(t.mastered)} mastered · memory ${num(t.strength)}%</span></div>
      <div class="row" style="margin-top:10px"><a class="btn primary" href="/study?course=${encodeURIComponent(t.id)}" data-link>Study ${esc(t.language)} <span class="num">${num(t.due + t.new_left)}</span></a>
        ${t.seen < t.total ? `<button class="btn" data-more="${esc(t.id)}">Learn 5 more today</button>` : ''}
        ${t.seen < t.total ? `<button class="btn" data-place="${esc(t.id)}">${t.placement ? 'Retake the placement test' : 'Placement test'}</button>` : ''}
        <button class="btn quiet" data-drop="${esc(t.id)}">Set aside</button></div>` : ''}
    ${addons.length ? `<div class="addons"><h3>Add-ons</h3>${addons.map((c) => `<div class="addon"><span class="grow"><b>${esc(addonName(c))}</b>
        <span class="dim small">${c.units.length ? `${esc(ADDON_NOTE[c.addon] || '')} · ${num(c.total)} items${c.enrolled ? ` · ${num(c.seen)} learned` : ''}` : 'Pictures coming soon'}</span></span>
        ${c.enrolled && c.due + c.new_left > 0 ? `<a class="btn" href="/study?course=${encodeURIComponent(c.id)}" data-link>Study <span class="num">${num(c.due + c.new_left)}</span></a>` : ''}
        <button type="button" class="toggle" role="switch" aria-checked="${c.enrolled}" data-addon="${esc(c.id)}" ${c.units.length || c.enrolled ? '' : 'disabled'} aria-label="${esc(addonName(c))}: ${c.enrolled ? 'on' : 'off'}"><i></i><span>${c.enrolled ? 'On' : 'Off'}</span></button></div>
        ${c.enrolled && c.hold && c.hold.held ? `<div class="addon held"><span class="grow small"><b>${esc(c.hold.title)}</b> opens after ${afterLabel(c.hold.after)}.
          <span class="dim">Its conversations use words the course teaches by then.</span></span>
          <button type="button" class="btn" data-talk-open="${esc(c.hold.unit)}" data-course="${esc(c.id)}">Start anyway</button></div>` : ''}
        ${c.enrolled ? units(c, true, false, `${esc(addonName(c))}: `) : ''}`).join('')}</div>` : ''}
    ${stages.map((c, i) => units(c, t.enrolled, t.enrolled && few && c.current_stage, `<b>${esc(c.level)}</b> ${esc(c.title.split(' — ').pop().replace(/^[A-C][12]\s*/, ''))}: `, curIdx >= 0 && i > curIdx)).join('')}
  </section>`;
  };
  view.innerHTML = `<h1 style="margin-bottom:14px">Library</h1>${myTracks.map(trackCard).join('')}${mine.map(card).join('')}
    ${restTracks.length + rest.length ? `<h2 style="margin:22px 0 10px">Other arts you can take up</h2>${restTracks.map(trackCard).join('')}${rest.map(card).join('')}` : ''}`;
  view.querySelectorAll('[data-unit]').forEach((b) => { b.onclick = () => go(`/library?course=${encodeURIComponent(b.dataset.course)}&unit=${encodeURIComponent(b.dataset.unit)}`); });
  view.querySelectorAll('[data-enroll]').forEach((b) => { b.onclick = async () => { const r = await api('/api/enroll', { course: b.dataset.enroll, on: true }); if (r.ok === false) { toast(r.error); return; } await refresh(); offerPlacement([b.dataset.enroll]); }; });
  view.querySelectorAll('[data-place]').forEach((b) => { b.onclick = () => runPlacement(b.dataset.place, () => go('/library', false)); });
  view.querySelectorAll('[data-drop]').forEach((b) => { b.onclick = async () => { if (!confirm('Set this art aside? Your progress is kept, and you can take it up again any time.')) return; await api('/api/enroll', { course: b.dataset.drop, on: false }); go('/library', false); }; });
  view.querySelectorAll('[data-addon]').forEach((b) => { b.onclick = async () => { const on = b.getAttribute('aria-checked') !== 'true'; const r = await api('/api/enroll', { course: b.dataset.addon, on }); if (r.ok === false) toast(r.error);
    const y = window.scrollY; await refresh(); renderLibrary(); window.scrollTo(0, y); }; });
  view.querySelectorAll('[data-talk-open]').forEach((b) => { b.onclick = async () => { const r = await api('/api/talk-open', { course: b.dataset.course, unit: b.dataset.talkOpen });
    if (r.ok === false) { toast(r.error); return; } const y = window.scrollY; await refresh(); renderLibrary(); window.scrollTo(0, y); toast('Opened. Its conversations are in your next session.'); }; });
  view.querySelectorAll('[data-more]').forEach((b) => { b.onclick = async () => { const r = await api('/api/learn-more', { course: b.dataset.more, n: 5 }); if (r.ok !== false) { toast('5 more new items added to today.'); go(`/study?course=${encodeURIComponent(b.dataset.more)}`); } else toast(r.error); }; });
}

async function renderUnit(cid, uid) {
  view.innerHTML = '<p class="loading">Unrolling the scroll…</p>';
  const u = await api(`/api/unit?course=${encodeURIComponent(cid)}&unit=${encodeURIComponent(uid)}`);
  if (u.ok === false) { view.innerHTML = `<div class="panel"><p>${esc(u.error)}</p><a class="btn" href="/library" data-link>Back to the library</a></div>`; return; }
  const lang = u.lang;
  const row = (it) => {
    let a, b;
    if (it.type === 'concept') { a = esc(it.term); b = esc(it.def); }
    else if (it.type === 'mcq' || it.type === 'multi' || it.type === 'order') { a = esc(it.q); b = `<span class="dim">${esc(it.correct)}.</span> ${esc(it.why || '')}`; }
    else if (it.type === 'dialogue') { a = `<b>${esc(it.title)}</b>`; b = esc(it.scene || ''); }
    else if (it.type === 'cloze') { const full = it.full; a = `${esc(full)} ${canSpeak(lang) ? `<button class="say tiny" data-say="${esc(full)}" aria-label="Play audio">${ICON.sound}</button>` : ''}`; b = esc(it.l1 || ''); }
    else if (it.type === 'glyph') { a = `<span class="glyph" lang="${esc(lang)}">${esc(it.l2)}</span> ${canSpeak(lang) ? `<button class="say tiny" data-say="${esc(it.l2)}" aria-label="Play audio">${ICON.sound}</button>` : ''}`; b = `${esc(it.rom)}${it.l1 ? ` <span class="dim small">${esc(it.l1)}</span>` : ''}`; }
    else { a = `<span lang="${esc(lang)}">${esc(it.l2_k || it.l2)}</span>${it.l2_k ? ` <span class="yomi inline" lang="ja">${esc(it.l2)}</span>` : ''}${it.rom ? ` <span class="rom">${esc(it.rom)}</span>` : ''} ${canSpeak(lang) ? `<button class="say tiny" data-say="${esc(it.l2)}" aria-label="Play audio">${ICON.sound}</button>` : ''}`; b = `${esc(it.l1)}${it.note ? `<br><span class="dim small">${esc(it.note)}</span>` : ''}`; }
    const hide = (it.type === 'mcq' || it.type === 'multi' || it.type === 'order') && it.state === 'new';
    return `<tr><td><span class="dot ${esc(it.state)}" title="${esc(it.state)}"></span>${a}</td><td>${hide ? '<span class="dim">Answer hidden until you have met this question.</span>' : b}</td>
      <td class="dim small num" style="white-space:nowrap">${it.state === 'new' ? '' : `${num(it.strength)}%`}</td></tr>`;
  };
  view.innerHTML = `<p><a href="/library" data-link>Library</a></p><h1>${esc(u.title)}</h1><p class="dim">${esc(u.goal)}</p>
    <section class="panel">${md(u.notes)}</section>
    <section class="panel"><h2>Items</h2><p class="dim small"><span class="dot"></span>new <span class="dot learning" style="margin-left:10px"></span>learning <span class="dot mastered" style="margin-left:10px"></span>mastered. The percentage is the chance you would recall it right now.</p>
      <div class="scroll-x"><table class="items">${u.items.map(row).join('')}</table></div></section>`;
  view.querySelectorAll('[data-say]').forEach((b) => { b.onclick = () => speak(b.dataset.say, lang); });
}

/* ================= trials ================= */
async function renderTrials() {
  // A language's levels each have a checkpoint, shown once the level is begun (or is the current one).
  const mine = OV.courses.filter((c) => c.enrolled && (!isStage(c) || c.seen > 0 || c.current_stage));
  view.innerHTML = '<p class="loading">Reading the heavens…</p>';
  const infos = await Promise.all(mine.map((c) => api(`/api/trial?course=${encodeURIComponent(c.id)}`)));
  view.innerHTML = `<h1>Trials</h1><p class="dim" style="max-width:68ch">A trial is a timed test with no hints and no feedback until the end. The pass mark here is set above the real exam's, and the questions are harder, so that passing here means something. ${sectOn() ? 'Passing lifts the whole sect; anything' : 'Anything'} you get wrong that you have studied goes back into your review queue.</p>
    ${infos.map((t, i) => (t.ok === false ? '' : `<section class="panel"><div class="row"><div class="grow"><h2>${esc(t.name)}</h2>
        <p class="dim small" style="margin:2px 0 0">${num(t.questions)} questions, ${num(t.minutes)} minutes, ${num(t.pass_pct)}% to pass${t.best != null ? `. Your best: ${num(t.best)}%` : ''}</p></div>
        <button class="btn seal" data-trial="${esc(mine[i].id)}" ${t.ready ? '' : 'disabled'}>Quick trial</button>
        ${t.full ? `<button class="btn" data-full="${esc(mine[i].id)}">Full mock: ${num(t.full.questions)} questions, ${num(t.full.minutes)} min</button>` : ''}</div>
        ${t.need ? `<p class="dim small" style="margin:8px 0 0">${esc(t.need)}</p>` : ''}
        ${mine[i].exam ? `<p class="dim small" style="margin:8px 0 0">Modelled on ${esc(mine[i].exam.name)} ${esc(mine[i].exam.code)}: questions are drawn across the official domains by their exam weights, including choose-two and put-in-order questions.</p>` : ''}
        ${t.readiness ? `<div class="ready ${t.readiness.ready ? 'yes' : ''}"><b>${t.readiness.ready ? 'You are ready to book the real exam.' : 'Ready for the real exam when all four are ticked:'}</b>
          <ul class="list">${t.readiness.checks.map((c) => `<li class="quest ${c.ok ? 'done' : ''}"><span class="mark">${c.ok ? ICON.check : ''}</span><span class="grow">${esc(c.label)}</span><span class="dim small">${esc(c.detail)}</span></li>`).join('')}</ul></div>` : ''}
        ${t.weak && t.weak.length ? `<p class="small" style="margin:8px 0 0"><b>Where the marks are going</b> (last three trials): ${t.weak.map((w) => `${esc(w.title)} <span class="tag ${num(w.pct) >= num(t.pass_pct) ? 'jade' : 'red'}">${num(w.pct)}%</span>`).join(' · ')}</p>` : ''}
        ${t.history.length ? `<ul class="list small" style="margin-top:8px">${t.history.slice().reverse().slice(0, 5).map((h) => `<li><span class="tag ${h.passed ? 'jade' : 'red'}">${h.passed ? 'Passed' : 'Failed'}</span> ${num(h.pct)}% (${num(h.right)}/${num(h.total)})${h.full ? ' full mock' : ''} <span class="dim">${ago(num(h.ts))} ago</span></li>`).join('')}</ul>` : ''}
      </section>`)).join('') || '<div class="panel dim">Enrol in a course to unlock its trial.</div>'}`;
  if (mine.some((c) => c.kind === 'cert')) {
    const best = (k) => (OV.drills && OV.drills[k] ? ` <span class="dim small">best ${num(OV.drills[k].best)}%, ${num(OV.drills[k].runs)} run${num(OV.drills[k].runs) === 1 ? '' : 's'}</span>` : '');
    view.insertAdjacentHTML('beforeend', `<section class="panel"><h2>Drills</h2><p class="dim small">Ten fresh questions made on the spot, with the working shown. Speed at these comes only from doing a great many.</p>
      <div class="row"><button class="btn" data-drill="subnet">Subnetting</button>${best('subnet')}<button class="btn" data-drill="ports">Ports and protocols</button>${best('ports')}</div></section>`);
    view.querySelectorAll('[data-drill]').forEach((b) => { b.onclick = () => runDrill(b.dataset.drill); });
  }
  const dlangs = [...new Set(mine.filter((c) => c.kind === 'language').map((c) => String(c.lang || '').slice(0, 2)))].filter((l) => DRILL_LANGS[l]);
  if (dlangs.length) {
    const best = (k) => (OV.drills && OV.drills[k] ? ` <span class="dim small">best ${num(OV.drills[k].best)}%</span>` : '');
    view.insertAdjacentHTML('beforeend', `<section class="panel" id="lang-drills"><h2>Language drills</h2><p class="dim small">Fresh questions made on the spot: verb forms, and numbers, times, dates, prices and counters. Choose what you have studied; every answer shows the rule.</p>
      ${dlangs.map((l) => `<div class="row drill-row"><b class="grow">${esc(DRILL_LANGS[l])}</b>${l !== 'zh' ? `<button class="btn" data-ldrill="conj-${l}">Verbs</button>${best(`conj-${l}`)}` : ''}<button class="btn" data-ldrill="num-${l}">Numbers</button>${best(`num-${l}`)}</div>`).join('')}</section>`);
    view.querySelectorAll('[data-ldrill]').forEach((b) => { b.onclick = () => drillSetup(b.dataset.ldrill); });
  }
  if (OV.mistakes) view.insertAdjacentHTML('beforeend', `<section class="panel"><h2>Missed questions</h2><p class="dim small">${num(OV.mistakes)} question${num(OV.mistakes) === 1 ? '' : 's'} you got wrong, in sessions or trials, and have not yet put right.</p>
    <a class="btn primary" href="/study?kind=mistakes" data-link>Work through them</a></section>`);
  view.querySelectorAll('[data-trial]').forEach((b) => { b.onclick = () => startTrial(b.dataset.trial, false); });
  view.querySelectorAll('[data-full]').forEach((b) => { b.onclick = () => startTrial(b.dataset.full, true); });
}

const DRILL_LANGS = { es: 'Spanish', fr: 'French', zh: 'Chinese', ja: 'Japanese', ko: 'Korean' };
const drillPrefs = (kind, v) => {                 // the learner's last choices for this drill (this browser only)
  try {
    if (v === undefined) return JSON.parse(localStorage.getItem(`sect.drill.${kind}`) || 'null');
    localStorage.setItem(`sect.drill.${kind}`, JSON.stringify(v));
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
    <p class="dim" style="max-width:68ch">${what === 'conj' ? 'Each question names a verb, a tense or form, and a person; type the form. Choose only what you have studied.' : 'Numbers both ways, clock times, dates, prices and counters. Choose the kinds you want.'} ${script ? 'Answer in the script or in its romanisation.' : 'A missing accent is accepted and pointed out.'}</p>
    <section class="panel"><h2>${what === 'conj' ? 'Tenses and forms' : 'Questions'}</h2><div class="optset" id="d-pick">${list.map((t) => `<label><input type="checkbox" value="${esc(t.id)}" ${on.has(t.id) ? 'checked' : ''}><span lang="${esc(o.lang)}">${esc(t.name)}</span>${t.en && t.en !== t.name ? `<span class="dim small">${esc(t.en)}</span>` : ''}</label>`).join('')}</div>
    ${sets.length > 1 ? `<h3>Verbs</h3><div class="optset" id="d-set">${sets.map((x) => `<label><input type="radio" name="d-set" value="${esc(x.id)}" ${x.id === vset ? 'checked' : ''}><span>${esc(x.name)}</span></label>`).join('')}</div>` : ''}
    ${ranges.length ? `<h3>Number size</h3><div class="optset" id="d-range">${ranges.map((x) => `<label><input type="radio" name="d-range" value="${esc(x.id)}" ${x.id === range ? 'checked' : ''}><span>${esc(x.name)}</span>${x.id === part.range ? '<span class="dim small">where your course has reached</span>' : ''}</label>`).join('')}</div>
      <p class="dim small" style="margin:6px 0 12px">For the plain number questions. Times, dates, prices and counters keep their everyday sizes.</p>` : ''}
    <h3>Questions in a run</h3><div class="optset" id="d-size">${[10, 20, 30].map((n) => `<label><input type="radio" name="d-size" value="${n}" ${n === size ? 'checked' : ''}><span class="num">${n}</span></label>`).join('')}</div>
    <div class="row" style="margin-top:16px"><a class="btn" href="/trials" data-link>Back</a><button class="btn primary grow" id="d-go">Start</button></div></section>`;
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
    view.innerHTML = `<div class="session summary">${guide(score >= 0.8 * d.questions.length ? 'happy' : 'calm', 96)}<h1>${esc(d.name)}: ${score}/${d.questions.length}</h1>
      <p class="dim">${score === d.questions.length ? 'Clean. Do it again tomorrow, faster.' : 'Read the working on the ones you missed, then go again.'}</p>
      <div class="foot"><div class="row"><button class="btn grow" id="d-again">${d.questions.length === 10 ? 'Another ten' : `Another ${num(d.questions.length)}`}</button><a class="btn primary grow" href="/trials" data-link>Done</a></div></div></div>`;
    $('#d-again').onclick = () => runDrill(kind, opts);
    refresh();
  };
  const draw = () => {
    const q = d.questions[cur];
    view.innerHTML = `<div class="session"><div class="top"><button aria-label="Stop the drill" id="d-exit">✕</button><div class="bar azure"><i style="width:${Math.round(100 * cur / d.questions.length)}%"></i></div><span class="dim small num">${cur + 1}/${d.questions.length}</span></div>
      <div class="ex"><p class="ask">${esc(d.name)}${q.hint ? ` · ${esc(q.hint)}` : ''}</p><h2 class="prompt" lang="${esc(q.lang || '')}">${esc(q.q)}</h2>
      ${q.choices ? `<div class="opts">${q.choices.map((c, i) => `<button class="opt" data-c="${i}"><span>${esc(c)}</span></button>`).join('')}</div>`
        : `<div class="typed"><input type="text" id="d-in" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" inputmode="text" aria-label="Your answer" enterkeyhint="done" lang="${esc(q.lang || '')}">
          ${(ACCENTS[q.lang] || []).length ? `<div class="accents">${ACCENTS[q.lang].map((a) => `<button type="button" data-acc="${esc(a)}" tabindex="-1">${esc(a)}</button>`).join('')}</div>` : ''}</div>`}
      <div class="foot" id="d-foot">${q.choices ? '' : '<button class="btn primary big" id="d-check">Check</button>'}</div></div></div>`;
    $('#d-exit').onclick = () => { document.body.classList.remove('in-session'); go('/trials', false); };
    let locked = false;
    const send = async (val) => {
      if (locked || !String(val).trim()) return; locked = true;
      const res = await api('/api/drill/answer', { drill: d.drill, n: q.n, answer: String(val) });
      if (res.ok === false) { toast(res.error); locked = false; return; }
      if (res.correct) score += 1;
      view.querySelectorAll('.opt').forEach((o) => { o.disabled = true; if (q.choices[+o.dataset.c] === res.expected) o.classList.add('right'); else if (q.choices[+o.dataset.c] === val) o.classList.add('wrong'); });
      const slip = res.flag === 'accent' ? 'Right — mind the accents' : res.flag === 'tone' ? (q.lang === 'zh' ? 'Right — mind the tones' : 'Right — mind the long vowels') : 'Right';
      $('#d-foot').innerHTML = `<div class="verdict ${res.correct ? 'ok' : 'no'}" role="status">${guide(res.correct ? 'happy' : 'oops', 52)}<div class="grow"><h3>${res.correct ? slip : 'Not quite'}</h3>
        <div class="ans" lang="${esc(q.lang || '')}">${esc(res.expected)}</div><p class="small">${esc(res.why)}</p></div></div><button class="btn ${res.correct ? 'primary' : 'seal'} big" id="d-next">Continue</button>`;
      const b = $('#d-next'); b.focus(); b.onclick = () => { cur += 1; if (cur >= d.questions.length) done(); else draw(); };
    };
    if (q.choices) view.querySelectorAll('.opt').forEach((o) => { o.onclick = () => send(q.choices[+o.dataset.c]); });
    else {
      const inp = $('#d-in'); inp.focus();
      view.querySelectorAll('[data-acc]').forEach((b) => { b.onclick = () => { const p = inp.selectionStart ?? inp.value.length; inp.value = inp.value.slice(0, p) + b.dataset.acc + inp.value.slice(inp.selectionEnd ?? p); inp.focus(); inp.setSelectionRange(p + 1, p + 1); }; });
      inp.onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); send(inp.value); } }; $('#d-check').onclick = () => send(inp.value); }
  };
  draw();
}

async function startTrial(course, full) {
  const t = await api('/api/trial/start', { course, full: !!full });
  if (t.ok === false) { toast(t.error); return; }
  document.body.classList.add('in-session');
  const qs = t.questions; const answers = qs.map(() => null); const flagged = new Set(); let cur = 0; let over = false; let sending = false;
  const deadline = Date.now() + num(t.minutes) * 60000;
  let timer = null;
  leaveGuard = async () => {
    if (over) return true;
    if (!confirm('Abandon this trial? Nothing will be recorded.')) return false;
    over = true; clearInterval(timer);                       // this trial's clock must never fire again
    api('/api/trial/abandon', { trial: t.trial });
    return true;
  };
  const draw = () => {
    const q = qs[cur]; const typed = isTyped(q.mode); const listq = q.mode === 'multi' || q.mode === 'order';
    view.innerHTML = `<div class="session"><div class="top"><b class="grow">${esc(t.name)}</b><span class="timer" id="t-clock"></span></div>
      <div class="ex"><p class="ask">Question ${cur + 1} of ${qs.length}. ${esc(q.ask || '')}</p>
      ${questionHtml(q, answers[cur], 't')}
      <p style="margin:10px 0 0"><button class="btn quiet" id="t-flag" aria-pressed="${flagged.has(cur)}">${flagged.has(cur) ? '⚑ Flagged for review (tap to clear)' : '⚐ Flag for review'}</button></p>
      <div class="qnav">${qs.map((_, i) => `<button class="${i === cur ? 'cur' : ''} ${answers[i] ? 'done' : ''} ${flagged.has(i) ? 'flag' : ''}" data-q="${i}" aria-label="Question ${i + 1}${flagged.has(i) ? ', flagged' : ''}${answers[i] ? '' : ', unanswered'}">${i + 1}</button>`).join('')}</div>
      <div class="foot"><div class="row"><button class="btn grow" id="t-prev" ${cur ? '' : 'disabled'}>Back</button>
        ${cur < qs.length - 1 ? '<button class="btn primary grow" id="t-next">Next</button>' : '<button class="btn seal grow" id="t-done">Submit trial</button>'}</div></div></div></div>`;
    const read = bindQuestion(q, answers[cur], (v) => {
      answers[cur] = v;
      if (!typed && !listq && v) { if (cur < qs.length - 1) move(cur + 1); else draw(); }
    });
    tick();
    const keep = () => { answers[cur] = read(); };
    function move(n) { keep(); cur = n; draw(); }
    view.querySelectorAll('[data-q]').forEach((b) => { b.onclick = () => move(+b.dataset.q); });
    const inp = $('#t-in');
    if (inp) inp.onkeydown = (e) => { if (e.key === 'Enter' && cur < qs.length - 1) move(cur + 1); };
    $('#t-flag').onclick = () => { keep(); if (flagged.has(cur)) flagged.delete(cur); else flagged.add(cur); draw(); };
    $('#t-prev').onclick = () => move(cur - 1);
    if ($('#t-next')) $('#t-next').onclick = () => move(cur + 1);
    if ($('#t-done')) $('#t-done').onclick = () => { keep(); const blank = answers.filter((a) => !a).length; const fl = flagged.size;
      const msg = [blank ? `${blank} unanswered` : '', fl ? `${fl} flagged for review` : ''].filter(Boolean).join(' and ');
      if (!msg || confirm(`You have ${msg}. Submit anyway?`)) submit(); else { const first = [...flagged].sort((a, b) => a - b)[0]; const b0 = answers.findIndex((a) => !a); move(first != null ? first : b0 >= 0 ? b0 : cur); } };
    keyHandler = (e) => { if (!typed && !listq && /^[1-4]$/.test(e.key)) { const o = view.querySelector(`.opt[data-i="${+e.key - 1}"]`); if (o) o.click(); } };
  };
  const tick = () => {
    if (over) return;
    const el = $('#t-clock'); if (!el) return;
    const left = Math.max(0, Math.round((deadline - Date.now()) / 1000));
    el.textContent = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`; el.classList.toggle('low', left < 60);
    if (left <= 0 && !over) submit();
  };
  timer = setInterval(() => { if (over) clearInterval(timer); else tick(); }, 1000);
  const submit = async () => {
    if (over || sending) return; sending = true;
    const live = $('#t-in'); if (live) answers[cur] = live.value.trim() || null;
    const res = await api('/api/trial/submit', { trial: t.trial, answers });
    sending = false;
    if (res.ok === false) {
      // Keep every answer: the learner can submit again once the connection is back.
      toast(`${res.error} Your answers are still here — submit again.`, 8000);
      if (Date.now() >= deadline) { over = true; clearInterval(timer); leaveGuard = null; }
      return;
    }
    over = true; keyHandler = null; clearInterval(timer);
    leaveGuard = null; document.body.classList.remove('in-session');
    showEvents(res.events);
    const misses = res.review.filter((r) => !r.correct);
    view.innerHTML = `<div class="summary" style="max-width:720px;margin:0 auto">${guide(res.passed ? 'happy' : 'think', 96)}<h1>${res.passed ? 'You passed the trial' : 'The trial stands unbroken'}</h1>
      <p class="dim">${res.passed ? 'Your foundation holds.' : res.overtime ? 'The time ran out before you finished.' : `You need ${num(res.pass_pct)}% to pass. What you missed is listed below, and the ones you have studied are back in your review queue.`}</p>
      <div class="gains"><div><b class="num">${num(res.pct)}%</b><span>score</span></div><div><b class="num">${num(res.right)}/${num(res.total)}</b><span>correct</span></div><div><b class="num">${res.passed ? '✓' : '—'}</b><span>${res.passed ? (sectOn() ? 'the sect surges' : 'passed') : 'try again'}</span></div></div>
      ${res.domains.length > 1 ? `<section class="panel" style="text-align:left"><h2>By domain</h2>${res.domains.map((d) => `<div style="margin-top:10px"><div class="row small"><span class="grow">${esc(d.title)}</span><b class="num">${num(d.pct)}%</b></div>
        <div class="bar ${num(d.pct) >= num(res.pass_pct) ? 'jade' : ''}"><i style="width:${num(d.pct)}%"></i></div></div>`).join('')}</section>` : ''}
      ${misses.length ? `<section class="panel" style="text-align:left"><h2>What you missed</h2><ul class="list">${misses.map((m) => `<li><b>${esc(m.prompt)}</b>
        <div class="small"><span style="color:#ff9a8a">${m.given ? esc(m.given) : 'No answer'}</span> <span class="dim">should be</span> <span style="color:var(--jade)">${esc(m.expected_k || m.expected)}</span>${m.expected_k ? ` <span class="yomi inline" lang="ja">${esc(m.expected)}</span>` : ''}</div>
        ${m.explain.whys && m.explain.whys[m.given] ? `<div class="small">Your choice: ${esc(m.explain.whys[m.given])}</div>` : ''}
        ${m.explain.why ? `<div class="dim small">${esc(m.explain.why)}</div>` : ''}</li>`).join('')}</ul></section>` : ''}
      <div class="row" style="justify-content:center;margin-top:16px"><a class="btn" href="/trials" data-link>Back to trials</a><a class="btn primary" href="/" data-link>${homeLabel()}</a></div></div>`;
    window.scrollTo(0, 0); refresh();
  };
  draw();
}

/* ================= progress ================= */
async function renderProgress() {
  view.innerHTML = '<p class="loading">Counting the days…</p>';
  const s = await api('/api/stats?days=119');
  if (s.ok === false) { view.innerHTML = `<div class="panel">${esc(s.error)}</div>`; return; }
  const set = OV.settings; const g = OV.sect;
  ['cards', 'mastered', 'minutes', 'active_days', 'answers'].forEach((k) => { s[k] = num(s[k]); });
  s.accuracy = s.accuracy == null ? null : num(s.accuracy);
  s.forecast = (s.forecast || []).map(num); s.days.forEach((d) => { d.answers = num(d.answers); });
  const max = Math.max(1, ...s.forecast);
  const first = new Date(`${s.days[0].day}T12:00:00`); const pad = (first.getDay() + 6) % 7;
  const heat = `${'<i style="visibility:hidden"></i>'.repeat(pad)}${s.days.map((d) => `<i class="${d.answers >= 40 ? 'l3' : d.answers >= 15 ? 'l2' : d.answers ? 'l1' : ''}" title="${esc(d.day)}: ${d.answers} answers"></i>`).join('')}`;
  const mine = studyLines();
  view.innerHTML = `<h1 style="margin-bottom:14px">Progress</h1>
    <div class="stats">
      <div class="stat"><b class="num">${s.cards}</b><span>items learned</span></div>
      <div class="stat"><b class="num">${s.mastered}</b><span>mastered (3+ weeks stable)</span></div>
      <div class="stat"><b class="num">${s.accuracy == null ? '–' : `${s.accuracy}%`}</b><span>first-try accuracy</span></div>
      <div class="stat"><b class="num">${s.minutes}</b><span>minutes studied over ${s.active_days} day${s.active_days === 1 ? '' : 's'}</span></div>
    </div>
    <section class="panel" style="margin-top:14px"><h2>The last 17 weeks</h2><p class="dim small">Each square is a day. Brighter means more answers. Best streak: ${g.best_streak} day${g.best_streak === 1 ? '' : 's'}.</p><div class="heat">${heat}</div></section>
    <section class="panel"><h2>Reviews coming due</h2><p class="dim small">How many items your memory will need you to revisit over the next two weeks.</p>
      <div class="cols" style="margin-top:22px">${s.forecast.map((n, i) => `<div class="${i ? '' : 'today'}" style="height:${Math.round(100 * n / max)}%" title="${i ? `In ${i} day${i > 1 ? 's' : ''}` : 'Today'}: ${n}"><span>${n || ''}</span></div>`).join('')}</div>
      <div class="row small dim" style="justify-content:space-between;margin-top:4px"><span>Today</span><span>In 2 weeks</span></div></section>
    <section class="panel"><h2>Arts</h2>${mine.map((c) => `<div style="margin-top:12px"><div class="row small"><span class="grow"><b>${esc(c.label)}</b></span><span class="dim num">${num(c.seen)}/${num(c.total)} learned, ${num(c.mastered)} mastered</span></div>
      <div class="bar jade" style="margin-top:4px"><i style="width:${Math.round(100 * num(c.seen) / Math.max(num(c.total), 1))}%"></i></div>
      ${c.track ? `<div class="small dim levels-line">${c.track.stages.map((x) => `<span class="${x.current ? 'now' : ''}">${esc(x.level)} ${num(x.pct)}%</span>`).join(' ▸ ')}</div>` : ''}</div>`).join('')}</section>
    <section class="panel" id="mistakes-panel" hidden></section>
    <section class="panel"><h2>Settings</h2>
      <div class="setting"><div class="grow"><b>New items a day, per art</b><span>A language counts as one art, whatever its level. More items now means more reviews later. 8 is a steady pace. Characters in a script unit (kana, Hangul, first hanzi) count half, so 8 a day is 16 of them.</span></div><input type="number" id="set-new" min="0" max="40" value="${set.new_per_day}"></div>
      <div class="setting"><div class="grow"><b>Session length</b><span>The number of exercises in one session.</span></div><input type="number" id="set-size" min="5" max="60" value="${set.session_size}"></div>
      <div class="setting"><div class="grow"><b>Target recall</b><span>How sure you want to be of remembering an item when it comes back. Higher means more reviews.</span></div>
        <select class="in" id="set-ret" style="width:110px">${[0.85, 0.9, 0.93].map((r) => `<option value="${r}" ${Math.abs(set.retention - r) < 0.005 ? 'selected' : ''}>${Math.round(r * 100)}%</option>`).join('')}</select></div>
      <div class="setting"><div class="grow"><b>Spoken audio</b><span>${hasSpeech() ? 'Words and sentences are read aloud, and some exercises are by ear.' : 'This browser cannot speak aloud, so listening exercises become typing ones.'}</span></div>
        <input type="checkbox" id="set-audio" style="width:24px;height:24px;accent-color:var(--jade)" ${set.audio ? 'checked' : ''}></div>
      <div class="setting"><div class="grow"><b>Voices</b><div id="voices-row" class="voices-row">${voiceRows()}</div></div></div>
      <div class="setting"><div class="grow"><b>Handwriting</b><span>Known characters are sometimes asked written, stroke by stroke, on a writing pad. Turn it off if you only type.</span></div>
        <input type="checkbox" id="set-hand" style="width:24px;height:24px;accent-color:var(--jade)" ${set.handwriting !== false ? 'checked' : ''}></div>
      <div class="setting" id="sect-row"><div class="grow"><b>The sect</b><span>${sectOn()
          ? 'A cultivation sim that runs beside your study. Turn it off to just study: it is paused, and nothing is deleted.'
          : g.founded ? 'Off: you just study. Your sect is paused where you left it; turn it on to reopen it.'
            : 'Off: you just study. Turn it on to found a sect whose disciples grow with your study.'}</span>
          <div class="sect-found" id="sect-found" hidden>
            <label class="field"><span>Name of the sect</span><input type="text" id="sf-name" maxlength="40" autocomplete="off" value="${esc(set.sect_name || '')}" placeholder="${esc(sectName())}"></label>
            <label class="field"><span>Your name as Sect Master</span><input type="text" id="sf-master" maxlength="30" autocomplete="off" value="${esc(set.sect_master || '')}" placeholder="Master Jay"></label>
            <div class="row"><button class="btn quiet" id="sf-cancel">Not now</button><button class="btn primary" id="sf-go">Found the sect</button></div></div></div>
        <input type="checkbox" id="set-sect" aria-label="The sect" style="width:24px;height:24px;accent-color:var(--jade)" ${sectOn() ? 'checked' : ''}></div>
      <div class="setting"><div class="grow"><b>${sectOn() ? 'Seclusion' : 'Holiday mode'}</b><span>${sectOn() ? 'Holiday mode: freezes your study streak and the sect until you return.' : 'Freezes your study streak until you return.'}</span></div>
        <button class="btn" id="set-sec">${g.seclusion ? (sectOn() ? 'Reopen the gates' : 'End the holiday') : (sectOn() ? 'Enter seclusion' : 'Start a holiday')}</button></div>
      ${sectOn() ? `<div class="setting"><div class="grow"><b>Storyteller</b><span>How often trouble finds the sect.</span></div>
        <select class="in" id="set-tell" style="width:190px">${g.storytellers.map((t) => `<option value="${esc(t.id)}" ${t.id === g.storyteller ? 'selected' : ''}>${esc(t.name)}</option>`).join('')}</select></div>` : ''}
      <div class="setting"><div class="grow"><b>Backup</b><span>Download everything (progress${sectOn() || g.founded ? ' and sect' : ''}) as one file, or restore from one.</span></div>
        <button class="btn" id="set-exp">Download backup</button><label class="btn">Restore<input type="file" id="set-imp" accept="application/json" hidden></label></div>
    </section>
    <p class="dim small" style="margin-top:18px">Everything runs on this device: no account, no internet, nothing sent anywhere.</p>`;
  const save = async (patch) => { const r = await api('/api/settings', patch, 'PUT'); if (r.ok === false) toast(r.error); else { Object.assign(OV.settings, r); toast('Saved.'); } };
  api('/api/mistakes').then((m) => {
    const el = $('#mistakes-panel'); if (!el || m.ok === false || !m.count) return;
    el.hidden = false;
    el.innerHTML = `<h2>Mistakes to put right <span class="tag red">${num(m.count)}</span></h2>
      <p class="dim small">Everything you answered wrong in a session or a trial stays here until you get it right. The number is how many times it still has to be answered correctly.</p>
      <ul class="list">${m.items.slice(0, 20).map((x) => `<li><b>${esc(x.prompt)}</b> <span class="tag red">×${num(x.n)}</span> <span class="dim small">${esc(x.course)}</span>
        <div class="small"><span style="color:#ff9a8a">${x.given ? esc(x.given) : 'No answer'}</span> <span class="dim">should be</span> <span style="color:var(--jade)">${esc(x.expected_k || x.expected)}</span>${x.expected_k ? ` <span class="yomi inline" lang="ja">${esc(x.expected)}</span>` : ''}</div></li>`).join('')}</ul>
      <a class="btn primary" href="/study?kind=mistakes" data-link style="margin-top:10px">Work through them</a>`;
  });
  $('#set-new').onchange = (e) => save({ new_per_day: +e.target.value });
  $('#set-size').onchange = (e) => save({ session_size: +e.target.value });
  $('#set-ret').onchange = (e) => save({ retention: +e.target.value });
  $('#set-audio').onchange = (e) => save({ audio: e.target.checked });
  $('#set-hand').onchange = (e) => save({ handwriting: e.target.checked });
  $('#set-sec').onclick = async () => { await api('/api/sect/seclusion', { on: !g.seclusion }); go('/progress', false); };
  if ($('#set-tell')) $('#set-tell').onchange = async (e) => { await api('/api/sect/storyteller', { storyteller: e.target.value }); toast('Saved.'); };
  // The sect on or off. On, when it was never founded, asks for its name first (prefilled with the one kept at setup).
  const sectMode = async (body) => {
    const r = await api('/api/sect-mode', body);
    if (r.ok === false) { toast(r.error); $('#set-sect').checked = sectOn(); return; }
    toast(body.on ? (g.founded ? 'The sect is open again. Its clock starts from now.' : 'Your sect is founded.') : 'The sect is paused. Nothing is lost.');
    if (body.on && !g.founded) go('/'); else go('/progress', false);
  };
  $('#set-sect').onchange = (e) => {
    if (!e.target.checked) { sectMode({ on: false }); return; }
    if (g.founded) { sectMode({ on: true }); return; }
    $('#sect-found').hidden = false; $('#sf-name').focus();
  };
  $('#sf-cancel').onclick = () => { $('#sect-found').hidden = true; $('#set-sect').checked = false; };
  $('#sf-go').onclick = () => sectMode({ on: true, name: $('#sf-name').value || $('#sf-name').placeholder, master: $('#sf-master').value });
  $('#set-exp').onclick = async () => {
    const data = await api('/api/export'); if (data.ok === false) { toast(data.error); return; }
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(data)], { type: 'application/json' }));
    a.download = `sect-academy-${esc(OV.today.day)}.json`; a.click(); URL.revokeObjectURL(a.href);
  };
  $('#set-imp').onchange = async (e) => {
    const f = e.target.files[0]; if (!f) return;
    let data; try { data = JSON.parse(await f.text()); } catch (_) { toast('That file is not a Sect Academy backup.'); return; }
    if (!confirm('Replace all current progress with this backup?')) return;
    const r = await api('/api/import', data); if (r.ok === false) toast(r.error); else { toast('Backup restored.'); go('/', false); }
  };
}

// Offline shell: after the first visit the pages load even with the server stopped
// (study itself needs the local server, which holds your progress).
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});

go(location.pathname + location.search, false);
