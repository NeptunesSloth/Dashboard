// Sect Academy — speech. The ONE place the app touches speechSynthesis.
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

/** The local voice used for a language ('ja' or 'ja-JP'), or null. Never a remote voice. */
export function voiceFor(lang) {
  if (!synth || !lang) return null;
  load();
  const b = base(lang); if (!b) return null;
  const want = String(lang).includes('-') || String(lang).includes('_') ? String(lang).replace('_', '-').toLowerCase() : (SPEECH[b] || b).toLowerCase();
  return voices.find((v) => tag(v) === want) || voices.find((v) => tag(v).split('-')[0] === b) || null;
}

/** Speak ``text`` in ``lang`` with a local voice. Returns false (and says nothing) when there is none. */
export function speak(text, lang, { rate = 0.9 } = {}) {
  const v = voiceFor(lang); if (!v || !text) return false;
  if (v.localService !== true) return false;                 // belt and braces: voiceFor only returns local voices
  try {
    synth.cancel();
    const u = new SpeechSynthesisUtterance(String(text));
    u.voice = v; u.lang = String(v.lang).replace('_', '-'); u.rate = rate;
    synth.speak(u);
  } catch (_) { return false; }
  return true;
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
