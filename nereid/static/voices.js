// Speech. The ONE place the app touches speechSynthesis.
// Offline is a hard rule, and a voice that is not on the device (localService false: the browser sends the
// text to a speech service) would break it without any request the page itself makes. So only voices with
// `localService === true` are ever listed, chosen or spoken with. A language with no such voice is not
// spoken at all: callers fall back to reading / typing, and noVoiceOnce() says why, once.
// Which local voice speaks a language is the learner's choice (Settings, Voices; kept on this device under
// `nereid.voices`), and every caller gets it through voicesFor() / voiceFor() / cast(): a saved voice that is no
// longer there, or is not a local voice of that language, matches nothing and the default order is used.
// Speech only ever goes out: nothing here, or anywhere in the app, listens (no microphone, no recognition).

const synth = window.speechSynthesis || null;
const SPEECH = { es: 'es-ES', fr: 'fr-FR', zh: 'zh-CN', ja: 'ja-JP', ko: 'ko-KR', en: 'en-GB', pt: 'pt-PT', it: 'it-IT', de: 'de-DE' };
const NAMES = { es: 'Spanish', fr: 'French', zh: 'Mandarin Chinese', ja: 'Japanese', ko: 'Korean', en: 'English', pt: 'Portuguese', it: 'Italian', de: 'German' };
export const WINDOWS_HINT = 'On Windows: Settings → Time & language → Language & region → Add a language, with “Text-to-speech” ticked.';

let voices = [];          // local voices only: nothing else ever leaves this module
let settled = false;      // the browser has told us its voices (they arrive late in Chromium)
const waiting = new Set();
function load() {
  let all = [];
  try { all = synth ? synth.getVoices() : []; } catch (_) { all = []; }
  voices = Array.from(all || []).filter((v) => v && v.localService === true);
  if (all && all.length) settled = true;
}
function changed() { load(); settled = true; waiting.forEach((fn) => { try { fn(); } catch (_) { /* a listener's own trouble */ } }); }
if (synth) {
  load();
  try { synth.addEventListener('voiceschanged', changed); } catch (_) { /* old Safari */ }
  setTimeout(() => { if (!settled) changed(); }, 2500);      // a device with no voices never fires the event
} else settled = true;

const tag = (v) => String(v.lang || '').replace('_', '-').toLowerCase();
const base = (lang) => String(lang || '').replace('_', '-').toLowerCase().split('-')[0];

/** Can this browser speak at all? */
export const hasSpeech = () => !!synth;
/** True once the list of voices is known (before that, "no voice" would be a guess). */
export const voicesKnown = () => { if (!settled) load(); return settled; };
/** Call ``fn`` whenever the device's voices change (and once they first become known). */
export function onVoices(fn) { waiting.add(fn); return () => waiting.delete(fn); }
/** The name of a language, for messages ("Japanese"; '' when unknown). ``lang``: 'ja' or 'ja-JP'. */
export const langName = (lang, names) => (names && base(lang) !== 'other' && names[base(lang)]) || NAMES[base(lang)] || '';

// Mandarin is never spoken by a Cantonese voice: zh-HK / zh-MO / yue are another language to the ear.
const CANTONESE = /^(yue|zh-(hk|mo)|zh-yue|zh-hant-(hk|mo))\b|cantonese|粤|粵/i;
const speaks = (v, b) => {
  const t = tag(v);
  if (b === 'zh') return (t.split('-')[0] === 'zh' || t.split('-')[0] === 'cmn') && !CANTONESE.test(t) && !CANTONESE.test(String(v.name || ''));
  return t.split('-')[0] === b;
};

/** Every local voice for a language ('ja' or 'ja-JP') in the default order: the one for the exact region
 *  first. Never a remote voice, and for Mandarin never a Cantonese one. */
function localVoices(lang) {
  if (!synth || !lang) return [];
  load();
  const b = base(lang); if (!b) return [];
  const want = String(lang).includes('-') || String(lang).includes('_') ? String(lang).replace('_', '-').toLowerCase() : (SPEECH[b] || b).toLowerCase();
  const all = voices.filter((v) => speaks(v, b));
  return [...all.filter((v) => tag(v) === want), ...all.filter((v) => tag(v) !== want)];
}

// The learner's choice of voice per language: {es: {a: <voice id>, b: <voice id>}}, a = the voice, b = the second
// speaker of a conversation. Kept on this device only. Read each time it is needed, so a choice made in Settings
// is used by the very next utterance. If the browser's storage will not take it, the choice lasts for this page.
const PREF_KEY = 'nereid.voices';
const idOf = (v) => String((v && (v.voiceURI || v.name)) || '');
let unsaved = null;       // a choice the storage refused: used until one is saved
function prefs() {
  if (unsaved) return unsaved;
  try {
    const p = JSON.parse(localStorage.getItem(PREF_KEY) || 'null');
    if (p && typeof p === 'object' && !Array.isArray(p)) return p;
  } catch (_) { /* storage blocked, or not what this app wrote */ }
  return {};
}

/** The local voices for a language in the order they are used: the learner's choice first and their choice
 *  for a second speaker second, then the rest in the default order. A choice is looked for among the local
 *  voices of that language only, so one that has been removed (or was never one of them) changes nothing. */
export function voicesFor(lang) {
  const all = localVoices(lang);
  if (all.length < 2) return all;
  const mine = prefs()[base(lang)];
  const find = (id) => (typeof id === 'string' && id ? all.find((v) => idOf(v) === id) : null) || null;
  const first = find(mine && mine.a) || all[0];
  const rest = all.filter((v) => v !== first);
  const picked = find(mine && mine.b);
  const second = picked && picked !== first ? picked : rest[0];
  return [first, second, ...rest.filter((v) => v !== second)];
}
/** The local voice used for a language, or null. */
export function voiceFor(lang) { return voicesFor(lang)[0] || null; }
/** The languages (es, ja, ...) among ``langs`` that have a local voice on this device. */
export const spokenLangs = (langs) => [...new Set((langs || []).map(base))].filter((b) => b && !!voiceFor(b));

// The one place an utterance is made: a local voice, or nothing.
function utter(text, v, { rate = 0.9, pitch = 1 } = {}) {
  if (!v || v.localService !== true || !text) return null;   // belt and braces: voicesFor only returns local voices
  const u = new SpeechSynthesisUtterance(String(text));
  u.voice = v; u.lang = String(v.lang).replace('_', '-'); u.rate = rate; u.pitch = pitch;
  return u;
}

/** Speak ``text`` in ``lang`` with a local voice. Returns false (and says nothing) when there is none. */
export function speak(text, lang, { rate = 0.9 } = {}) {
  try {
    const u = utter(text, voiceFor(lang), { rate }); if (!u) return false;
    synth.cancel();
    synth.speak(u);
  } catch (_) { return false; }
  return true;
}

/** What Settings shows for a language: its local voices ({id, name, lang}, default order) and the ids of the
 *  two in use (``first``: the voice; ``second``: the second speaker of a conversation, '' with one voice). */
export function voiceChoices(lang) {
  const use = voicesFor(lang);
  return { all: localVoices(lang).map((v) => ({ id: idOf(v), name: String(v.name || ''), lang: String(v.lang || '').replace('_', '-') })),
    first: use[0] ? idOf(use[0]) : '', second: use[1] ? idOf(use[1]) : '' };
}

/** Keep the learner's choice for a language. ``slot``: 'a' (the voice) or 'b' (the second speaker). Only a
 *  local voice of that language can be chosen: anything else is refused (false) and nothing is kept. */
export function chooseVoice(lang, slot, id) {
  const b = base(lang);
  if (!b || (slot !== 'a' && slot !== 'b') || !localVoices(lang).some((v) => idOf(v) === id)) return false;
  const all = prefs(); const mine = all[b] && typeof all[b] === 'object' ? all[b] : {};
  const next = { ...all, [b]: { ...mine, [slot]: String(id) } };
  try { localStorage.setItem(PREF_KEY, JSON.stringify(next)); unsaved = null; } catch (_) { unsaved = next; }
  return true;
}

// A sentence to hear a voice by: a greeting and "this is my voice", in each language.
const SAMPLE = { es: 'Hola. Esta es mi voz.', fr: 'Bonjour. Voici ma voix.', zh: '你好。这是我的声音。', ja: 'こんにちは。これが私の声です。',
  ko: '안녕하세요. 이것이 제 목소리입니다.', en: 'Hello. This is my voice.', pt: 'Olá. Esta é a minha voz.', it: 'Ciao. Questa è la mia voce.', de: 'Hallo. Das ist meine Stimme.' };

/** Speak a short sample in a language with the voice in use (``second``: the second speaker's voice).
 *  False (and silence) when there is no such local voice or no sample for the language. */
export function sample(lang, second = false) {
  try {
    const u = utter(SAMPLE[base(lang)], voicesFor(lang)[second ? 1 : 0]); if (!u) return false;
    synth.cancel();
    synth.speak(u);
  } catch (_) { return false; }
  return true;
}

/** Stop whatever is being spoken. */
export function hush() { try { if (synth) synth.cancel(); } catch (_) { /* nothing to stop */ } }

/* The view token: the one way a page says "this view is over". main.js's go() calls leaveView() on every route change:
 * the token moves on, every stop registered with whenLeft() is called once, and speech is hushed. A loop that speaks
 * (a conversation and its follow-ups, say it with them, review by ear) takes viewNow() when it starts and, after every
 * wait (a line said, a pause, a silence), goes on only while here(token): nothing is said, and no timer of it runs on,
 * once its page has been left. hush() alone stops only an utterance being said, not the pause before the next. */
let viewToken = 0;
const leaving = new Set();
export const viewNow = () => viewToken;
export const here = (token) => token === viewToken;
export function whenLeft(stop) { leaving.add(stop); return () => leaving.delete(stop); }
export function leaveView() {
  viewToken += 1;
  const stops = [...leaving]; leaving.clear();
  stops.forEach((stop) => { try { stop(); } catch (_) { /* a page already gone */ } });
  hush();
}

/** The voice and pitch for each speaker of a conversation ({A: {voice, pitch}, ...}): two speakers get two
 *  different local voices when the language has two (the learner's two choices, if they made any); with one
 *  voice the pitch is shifted instead. */
export function cast(lang, speakers) {
  const vs = voicesFor(lang); const out = {};
  const PITCH = [0.9, 1.15, 1.0];
  (speakers || []).forEach((who, i) => {
    if (vs.length >= 2) out[who] = { voice: vs[i % 2], pitch: i < 2 ? 1 : 1.12 };
    else out[who] = { voice: vs[0] || null, pitch: PITCH[i % 3] };
  });
  return out;
}

/** Speak one line as its own utterance and wait for it: resolves 'end' when it has been said, 'error' when
 *  the voice failed or there is none (the caller stops and offers the text), 'stopped' when ``stop()`` (the
 *  second value returned) was called. ``part``: {voice, pitch} from cast(). */
export function speakLine(text, part, { rate = 0.9 } = {}) {
  let finish = () => {};
  const done = new Promise((resolve) => {
    let over = false; let timer = null;
    finish = (how) => { if (over) return; over = true; clearTimeout(timer); resolve(how); };
    try {
      const u = utter(text, part && part.voice, { rate, pitch: (part && part.pitch) || 1 });
      if (!u) { finish('error'); return; }
      u.onend = () => finish('end');
      u.onerror = (e) => finish(e && (e.error === 'canceled' || e.error === 'interrupted') ? 'stopped' : 'error');
      // a browser that never reports the end must not hang the conversation: allow a generous time per character
      timer = setTimeout(() => finish('end'), 6000 + String(text).length * 450 / Math.max(0.4, rate));
      synth.speak(u);
    } catch (_) { finish('error'); }
  });
  return [done, () => { finish('stopped'); hush(); }];
}

/** Why a language is silent, in plain words ('' when it can be spoken). */
export function voiceNote(lang, names) {
  if (!synth) return 'This browser cannot speak aloud, so you read and type instead.';
  if (voiceFor(lang)) return '';
  const name = langName(lang, names);
  return `${name ? `No ${name} voice` : 'No voice for this language'} is installed on this device, so nothing is spoken: you read and type instead. ${WINDOWS_HINT}`;
}

/** voiceNote(), but only the first time it is asked for a language in this browser session ('' after that,
 *  and '' while the voices are still loading). */
const told = new Set();
export function noVoiceOnce(lang, names) {
  const b = base(lang);
  if (!b || !voicesKnown()) return '';
  const note = voiceNote(lang, names); if (!note) return '';
  let seen = told.has(b);
  try { seen = seen || sessionStorage.getItem(`voice-note-${b}`) === '1'; } catch (_) { /* storage blocked */ }
  if (seen) return '';
  told.add(b); try { sessionStorage.setItem(`voice-note-${b}`, '1'); } catch (_) { /* storage blocked */ }
  return note;
}
