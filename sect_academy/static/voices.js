// Speech. The ONE place the app touches speechSynthesis.
// Offline is a hard rule, and a voice that is not on the device (localService false: the browser sends the
// text to a speech service) would break it without any request the page itself makes. So only voices with
// `localService === true` are ever listed, chosen or spoken with. A language with no such voice is not
// spoken at all: callers fall back to reading / typing, and noVoiceOnce() says why, once.

const synth = window.speechSynthesis || null;
const SPEECH = { es: 'es-ES', fr: 'fr-FR', zh: 'zh-CN', ja: 'ja-JP', ko: 'ko-KR', en: 'en-GB', pt: 'pt-PT', it: 'it-IT', de: 'de-DE' };
const NAMES = { es: 'Spanish', fr: 'French', zh: 'Mandarin Chinese', ja: 'Japanese', ko: 'Korean', en: 'English', pt: 'Portuguese', it: 'Italian', de: 'German' };
export const WINDOWS_HINT = 'On Windows: Settings → Time & language → Language & region → add the language → Speech.';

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

/** Every local voice for a language ('ja' or 'ja-JP'), the one for the exact region first. Never a remote voice. */
export function voicesFor(lang) {
  if (!synth || !lang) return [];
  load();
  const b = base(lang); if (!b) return [];
  const want = String(lang).includes('-') || String(lang).includes('_') ? String(lang).replace('_', '-').toLowerCase() : (SPEECH[b] || b).toLowerCase();
  const all = voices.filter((v) => speaks(v, b));
  return [...all.filter((v) => tag(v) === want), ...all.filter((v) => tag(v) !== want)];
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

/** Stop whatever is being spoken. */
export function hush() { try { if (synth) synth.cancel(); } catch (_) { /* nothing to stop */ } }

/** The voice and pitch for each speaker of a conversation ({A: {voice, pitch}, ...}): two speakers get two
 *  different local voices when the language has two; with one voice the pitch is shifted instead. */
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
