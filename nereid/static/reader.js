// Read: a book shelf, a paginated reader with tap-to-translate, offline dictionaries and "My words".
// Books are turned into plain text here in the browser (EPUB unzipped by hand, PDF through the vendored
// pdf.js, loaded from this origin only when a PDF is imported), then kept by the server so every device
// sees the same shelf. Lookups and saved words go to the server's offline dictionary.
// Every string from a book, the dictionary or the server goes through esc() before innerHTML.

import { voiceFor, speak as say, voiceNote, noVoiceOnce } from '/voices.js';

let C = null;                // context from main.js: { api, esc, num, toast, go, ICON, ov, setKeys }
const $ = (sel, root = document) => root.querySelector(sel);

/* ---------------- speech (voices.js: voices on this device only, never a remote one) ---------------- */
let LANG_NAME = { es: 'Spanish', fr: 'French', zh: 'Mandarin Chinese', ja: 'Japanese', ko: 'Korean', en: 'English', pt: 'Portuguese', it: 'Italian', de: 'German', other: 'this language' };
let LOOKUP = ['es'];          // languages the server has a dictionary for (from /api/dict/langs)
let langsLoaded = false;
async function loadLangs() {
  if (langsLoaded) return;
  const r = await C.api('/api/dict/langs');
  if (r.ok !== false && Array.isArray(r.lookup)) {
    LOOKUP = r.lookup.map(String);
    if (r.langs && typeof r.langs === 'object') LANG_NAME = { ...LANG_NAME, ...r.langs };
    langsLoaded = true;
  }
}
const hasLookup = (lang) => LOOKUP.includes(lang);
/** The languages that have a dictionary, in words: "Spanish, French and Korean". */
const lookupNames = () => { const n = LOOKUP.map((l) => LANG_NAME[l] || l); return n.length > 1 ? `${n.slice(0, -1).join(', ')} and ${n[n.length - 1]}` : n.join(''); };
/** Said plainly, with no promise: a language without a dictionary has no lookup; its books can still be read and heard. */
const noLookupNote = (lang) => `There is no word lookup for ${lang === 'other' || !LANG_NAME[lang] ? 'this language' : LANG_NAME[lang]}: lookup covers ${lookupNames()}.`;
/** The language the learner studies: the first one enrolled that has a dictionary (else the first that has one).
 *  The Dictionary, My words, the import picker and the starter shelf start on it, not on Spanish whatever is studied. */
function studyLang() {
  const ov = C && C.ov ? C.ov() : null;
  const by = new Map(((ov && ov.courses) || []).map((c) => [c.id, c]));
  for (const id of ((ov && ov.settings && ov.settings.courses) || [])) {
    const c = by.get(id); const l = c && c.kind === 'language' ? String(c.lang || '').split('-')[0] : '';
    if (l && hasLookup(l)) return l;
  }
  return LOOKUP[0] || 'es';
}
const speechNote = (lang) => voiceNote(lang, LANG_NAME);
/** The "no voice" explanation is shown in full once per session (per language); after that a muted icon carries it. */
const noteFirstTime = (lang) => !!noVoiceOnce(lang, LANG_NAME);
const speak = (text, lang, slow = false) => say(text, lang, { rate: slow ? 0.55 : 0.9 });

/* ---------------- turning files into text ---------------- */
const MAX_ENTRY = 32 * 1024 * 1024;           // one file inside an EPUB, unpacked
async function inflate(bytes) {
  if (typeof DecompressionStream === 'undefined') throw new Error('This browser cannot unpack EPUB files.');
  const ds = new DecompressionStream('deflate-raw'); const w = ds.writable.getWriter();
  w.write(bytes).catch(() => {}); w.close().catch(() => {});
  const r = ds.readable.getReader(); const parts = []; let n = 0;
  for (;;) {
    const { done, value } = await r.read(); if (done) break;
    n += value.length; if (n > MAX_ENTRY) { r.cancel().catch(() => {}); throw new Error('A file inside that EPUB is too large.'); }
    parts.push(value);
  }
  const out = new Uint8Array(n); let o = 0; for (const p of parts) { out.set(p, o); o += p.length; }
  return out;
}
function unzip(buf) {
  const u8 = new Uint8Array(buf), dv = new DataView(buf); let e = u8.length - 22;
  while (e >= 0 && dv.getUint32(e, true) !== 0x06054b50) e--;
  if (e < 0) throw new Error('That is not an EPUB (zip) file.');
  const n = dv.getUint16(e + 10, true); let p = dv.getUint32(e + 16, true); const F = new Map();
  const td = new TextDecoder();
  for (let i = 0; i < n && p + 46 <= u8.length; i++) {
    if (dv.getUint32(p, true) !== 0x02014b50) break;
    const m = dv.getUint16(p + 10, true), cs = dv.getUint32(p + 20, true), nl = dv.getUint16(p + 28, true), xl = dv.getUint16(p + 30, true), cl = dv.getUint16(p + 32, true), off = dv.getUint32(p + 42, true);
    F.set(td.decode(u8.subarray(p + 46, p + 46 + nl)), { m, cs, off });
    p += 46 + nl + xl + cl;
  }
  return {
    async get(name) {
      const f = F.get(name); if (!f || f.off + 30 > u8.length) return null;
      const s = f.off + 30 + dv.getUint16(f.off + 26, true) + dv.getUint16(f.off + 28, true), d = u8.subarray(s, s + f.cs);
      if (f.m === 0) return d;
      if (f.m !== 8) return null;
      return inflate(d);
    },
  };
}
function resolvePath(base, href) {
  const parts = base.split('/').slice(0, -1);
  for (const seg of String(href).split('#')[0].split('/')) { if (seg === '..') parts.pop(); else if (seg && seg !== '.') parts.push(seg); }
  const joined = parts.join('/');
  try { return decodeURIComponent(joined); } catch (_) { return joined; }
}
function blockText(doc) {
  doc.querySelectorAll('script,style,rt,rp').forEach((x) => x.remove());      // ruby readings (furigana) are not the text
  const body = doc.body || doc.documentElement; if (!body) return '';
  body.querySelectorAll('p,h1,h2,h3,h4,h5,h6,li,blockquote,div,br,tr').forEach((x) => x.after('\n\n'));
  return body.textContent.replace(/[ \t\r\f ]+/g, ' ').replace(/ ?\n ?/g, '\n').replace(/\n{3,}/g, '\n\n').trim();
}
async function epubText(buf) {
  // DOMParser documents are inert: nothing in them runs or loads; only their text is taken.
  const z = unzip(buf), td = new TextDecoder();
  const read = async (name) => { const d = await z.get(name); return d ? td.decode(d) : null; };
  const xml = (s) => new DOMParser().parseFromString(s || '', 'application/xml');
  const container = xml(await read('META-INF/container.xml')).querySelector('rootfile');
  if (!container) throw new Error('That EPUB has no table of contents.');
  const opfPath = container.getAttribute('full-path') || '';
  const opf = xml(await read(opfPath)); const man = {};
  opf.querySelectorAll('manifest > item').forEach((i) => { man[i.getAttribute('id')] = i.getAttribute('href'); });
  const dc = opf.getElementsByTagNameNS('*', 'title')[0] || opf.getElementsByTagName('dc:title')[0];
  const title = ((dc || {}).textContent || '').replace(/\s+/g, ' ').trim();
  let out = '';
  for (const r of opf.querySelectorAll('spine > itemref')) {
    const h = man[r.getAttribute('idref')]; if (!h) continue;
    const s = await read(resolvePath(opfPath, h)); if (!s) continue;
    out += blockText(new DOMParser().parseFromString(s, 'text/html')) + '\n\n';
    if (out.length > 4200000) break;
  }
  return { title, text: out };
}
let pdfLoading = null;
function loadPdfJs() {
  if (window.pdfjsLib) return Promise.resolve(window.pdfjsLib);
  if (!pdfLoading) {
    pdfLoading = new Promise((resolve, reject) => {
      const s = document.createElement('script'); s.src = '/vendor/pdfjs/pdf.min.js';
      s.onload = () => (window.pdfjsLib ? resolve(window.pdfjsLib) : reject(new Error('pdf.js did not start.')));
      s.onerror = () => { pdfLoading = null; reject(new Error('pdf.js could not be loaded.')); };
      document.head.appendChild(s);
    });
  }
  return pdfLoading;
}
async function pdfText(buf, progress) {
  const lib = await loadPdfJs();
  lib.GlobalWorkerOptions.workerSrc = '/vendor/pdfjs/pdf.worker.min.js';      // same origin: no blob worker needed
  let doc;
  try {
    doc = await lib.getDocument({ data: new Uint8Array(buf), isEvalSupported: false, disableFontFace: true, useSystemFonts: false,
      disableAutoFetch: true, disableStream: true }).promise;
  } catch (err) {         // pdf.js's own words ("No password given", "Invalid PDF structure.") say nothing to a learner
    throw new Error(err && err.name === 'PasswordException'
      ? 'That PDF is locked with a password, so its text cannot be read. Open it in a PDF reader with its password, save or print it as a new PDF without one, then add that.'
      : 'That PDF is damaged or is not a PDF, so its text cannot be read. If it opens in a PDF reader, save or print it as a new PDF, then add that.');
  }
  let out = '', title = '';
  try {
    try { const m = await doc.getMetadata(); title = String((m && m.info && m.info.Title) || '').replace(/\s+/g, ' ').trim(); } catch (_) { /* no metadata */ }
    if (/^(untitled|microsoft word\b|document\d*$)|\.(docx?|pdf|indd|tex)$/i.test(title)) title = '';   // a converter's placeholder, not a title
    for (let p = 1; p <= doc.numPages; p++) {
      progress(`Reading PDF page ${p} of ${doc.numPages}…`);
      const t = await (await doc.getPage(p)).getTextContent(); let s = '';
      t.items.forEach((i) => { s += (i.str || '') + (i.hasEOL ? '\n' : ''); });
      // Join the lines of a paragraph; a short line that ends a sentence ends the paragraph (as Aprende did).
      const ls = s.split('\n').map((x) => x.trim()).filter(Boolean); const mx = Math.max(0, ...ls.map((x) => x.length)); let q = '';
      ls.forEach((l) => { if (/\p{L}-$/u.test(l)) q += l.slice(0, -1); else q += l + (/[.!?:»”"]$/.test(l) && l.length < mx * 0.75 ? '\n\n' : ' '); });
      out += q.trim() + '\n\n';
      if (out.length > 4200000) break;
    }
  } finally { doc.destroy(); }
  return { title, text: out.replace(/ +\n/g, '\n').trim() };
}
/** The legacy encodings to try, in order, when a .txt/.html is not valid UTF-8: Japanese books are often Shift_JIS
 *  (Aozora Bunko) or EUC-JP, Chinese GB18030 or Big5, old Korean files EUC-KR/CP949, old French and Spanish ones
 *  windows-1252. */
function legacyEncoding(lang) {
  return { ja: ['shift_jis', 'euc-jp'], zh: ['gb18030', 'big5'], ko: ['euc-kr'], fr: ['windows-1252'], es: ['windows-1252'] }[lang] || [];
}
/** UTF-32 and UTF-16 (Notepad's "Unicode") by their byte-order marks, UTF-16 without one by its zero bytes (every
 *  other byte of Latin text); UTF-8 by its mark. '' when the bytes say nothing. */
function sniffEncoding(u8) {
  if (u8[0] === 0xFF && u8[1] === 0xFE && u8[2] === 0 && u8[3] === 0) return 'utf-32le';
  if (u8[0] === 0 && u8[1] === 0 && u8[2] === 0xFE && u8[3] === 0xFF) return 'utf-32be';
  if (u8[0] === 0xFF && u8[1] === 0xFE) return 'utf-16le';
  if (u8[0] === 0xFE && u8[1] === 0xFF) return 'utf-16be';
  if (u8[0] === 0xEF && u8[1] === 0xBB && u8[2] === 0xBF) return 'utf-8';
  const n = Math.min(u8.length, 4096) & ~1; let even = 0, odd = 0;
  for (let i = 0; i < n; i += 2) { if (!u8[i]) even++; if (!u8[i + 1]) odd++; }
  if (n >= 8 && odd > n / 8 && even < n / 64) return 'utf-16le';
  if (n >= 8 && even > n / 8 && odd < n / 64) return 'utf-16be';
  return '';
}
const READS = 'Nereid reads plain text, EPUB and PDF';
/** What a file IS by its first bytes, for the ones that are not text: a message saying so, else ''. */
function notText(u8) {
  const head = String.fromCharCode(...u8.subarray(0, 80));
  if (head.startsWith('PK\x03\x04')) return `That file is a zipped document (a Word .docx, an OpenDocument file or the like), not an EPUB. ${READS}: save it as plain text or EPUB first, then add that.`;
  if (head.startsWith('BOOKMOBI') || head.slice(60, 68) === 'BOOKMOBI' || head.slice(60, 68) === 'TEXtREAd') return `That file is a Kindle book (MOBI or AZW). ${READS}: convert it to EPUB or plain text first, then add that.`;
  if (head.startsWith('{\\rtf')) return `That file is a rich-text (RTF) document. ${READS}: save it as plain text first, then add that.`;
  if (head.startsWith('\xD0\xCF\x11\xE0')) return `That file is an older Word or Office document (.doc). ${READS}: save it as plain text first, then add that.`;
  return '';
}
/** Decoded text that is not text (binary read as letters, a wrong encoding): many replacement or control characters. */
function looksLikeText(s) {
  const bad = (s.match(/[�\x00-\x08\x0B\x0E-\x1F\x7F-\x9F]/g) || []).length;
  return bad <= Math.max(2, s.length * 0.005);
}
/** UTF-32 after its mark, by hand (TextDecoder has none); a code point that cannot be is a replacement character. */
function utf32(buf, le) {
  const v = new DataView(buf); const parts = []; let cps = [];
  for (let i = 4; i + 3 < buf.byteLength; i += 4) {
    const c = v.getUint32(i, le);
    cps.push(c > 0x10FFFF || (c >= 0xD800 && c <= 0xDFFF) ? 0xFFFD : c);
    if (cps.length === 4096) { parts.push(String.fromCodePoint(...cps)); cps = []; }
  }
  return parts.join('') + String.fromCodePoint(...cps);
}
/** The script a language is written in (Korean text may hold hanja). */
const SCRIPTS = { ja: /[\p{sc=Han}\p{sc=Hiragana}\p{sc=Katakana}ー]/u, zh: /\p{sc=Han}/u, ko: /[\p{sc=Hangul}\p{sc=Han}]/u,
  fr: /\p{sc=Latin}/u, es: /\p{sc=Latin}/u };
/** Decoded text that reads as the language (any of them when it is not known): nine letters in ten of its script
 *  (Japanese with its kana: UTF-16 read the wrong way round can come out as kanji alone), and no private-use,
 *  unassigned or control characters. */
function readsAs(s, lang) {
  const t = s.replace(/\s/g, '');
  if (!t || (t.match(/[\p{Co}\p{Cn}\p{Cc}�]/gu) || []).length > t.length * 0.002) return false;
  const letters = t.match(/\p{L}/gu) || [];
  if (letters.length < t.length * 0.6) return false;
  const share = (re) => letters.filter((c) => re.test(c)).length / letters.length;
  if (lang === 'ja' && share(/[\p{sc=Hiragana}\p{sc=Katakana}]/u) < 0.1) return false;
  return (SCRIPTS[lang] ? [SCRIPTS[lang]] : Object.values(SCRIPTS)).some((re) => share(re) >= 0.9);
}
async function decodeText(f, lang) {
  const buf = await f.arrayBuffer();
  const sniffed = sniffEncoding(new Uint8Array(buf, 0, Math.min(buf.byteLength, 4096)));
  if (sniffed.startsWith('utf-32')) return utf32(buf, sniffed === 'utf-32le');
  if (sniffed) return new TextDecoder(sniffed).decode(buf);          // (the mark itself is dropped)
  try { return new TextDecoder('utf-8', { fatal: true }).decode(buf); } catch (_) { /* not UTF-8: the language's own, or UTF-16 */ }
  const encs = legacyEncoding(lang), legacy = [];
  for (const enc of encs) {
    try { legacy.push(new TextDecoder(enc, { fatal: true }).decode(buf)); } catch (_) { /* not this one (or this browser lacks it) */ }
  }
  const clean = legacy.find((s) => readsAs(s, lang));
  if (clean) return clean;
  // UTF-16 with no mark: Chinese, Japanese or Korean text has a zero byte only in its spaces and line ends (none at all
  // in a text with neither), too few for sniffEncoding. Tried both ways, kept when it reads as the language.
  if (buf.byteLength % 2 === 0) {
    for (const enc of ['utf-16le', 'utf-16be']) {
      try { const s = new TextDecoder(enc, { fatal: true }).decode(buf); if (readsAs(s, lang)) return s; } catch (_) { /* a lone surrogate */ }
    }
  }
  if (legacy.length) return legacy[0];
  if (encs.length) { try { return new TextDecoder(encs[0]).decode(buf); } catch (_) { /* this browser lacks it */ } }
  return new TextDecoder().decode(buf);
}
/** Without a Project Gutenberg licence header and footer, so page 1 is the book. */
function stripGutenberg(text) {
  const start = text.search(/^\*{3}\s*START OF (?:THE|THIS) PROJECT GUTENBERG[^\n]*$/im);
  if (start >= 0) { const nl = text.indexOf('\n', start); text = nl >= 0 ? text.slice(nl + 1) : ''; }
  const end = text.search(/^\*{3}\s*END OF (?:THE|THIS) PROJECT GUTENBERG/im);
  if (end >= 0) text = text.slice(0, end);
  return text;
}
/** Aozora Bunko plain text: ruby 《reading》 and its ｜ base marker, ［＃…］ notes, the symbol key and the colophon go. */
function aozora(text) {
  if (!/《|［＃/.test(text)) return text;
  let t = text.replace(/\r/g, '');
  const dash = /^-{20,}\s*$/gm; const marks = [];
  let m; while ((m = dash.exec(t)) && marks.length < 2) marks.push([m.index, m.index + m[0].length]);
  if (marks.length === 2 && marks[0][0] < 4000) t = t.slice(0, marks[0][0]) + t.slice(marks[1][1]);
  const end = t.search(/\n底本[：:]/);
  if (end > t.length / 2) t = t.slice(0, end);
  return t.replace(/｜([^《\n]+)《[^》\n]*》/g, '$1').replace(/《[^》\n]*》/g, '').replace(/※?［＃[^］\n]*］/g, '').replace(/[ \t]+\n/g, '\n');
}
/** A title from a text file's own words: a Gutenberg "Title:" line, a Markdown heading, or a short first line. */
function textTitle(raw, text, md) {
  const g = /^Title:[ \t]*(.+)$/m.exec(raw.slice(0, 6000)) || /^\W*The Project Gutenberg e-?book of[ \t]+(.+?)(?:,[ \t]+by[ \t].*)?$/im.exec(raw.slice(0, 2000));
  if (g) return g[1];
  if (md) { const h = /^#{1,3}[ \t]+(.+?)[ \t#]*$/m.exec(text.slice(0, 6000)); if (h) return h[1]; }
  const first = (text.split('\n').map((x) => x.trim()).find(Boolean) || '').replace(/^#+\s*/, '');
  return first.length <= 90 && /\p{L}/u.test(first) && !/[.,;:]$/.test(first) ? first : '';
}
/** The file name as a title: no extension, no underscores. */
const nameTitle = (n) => String(n).replace(/\.[^.]+$/, '').replace(/_+/g, ' ').replace(/\s+/g, ' ').trim() || 'Untitled';
async function fileText(f, progress, lang = '') {
  let title = '', text;
  // what the file is goes by its first bytes, whatever its name says ("All files" in the picker takes anything)
  const u8 = new Uint8Array(await f.slice(0, 80).arrayBuffer()), head = String.fromCharCode(...u8);
  const epub = head.startsWith('PK\x03\x04') && head.slice(30, 58) === 'mimetypeapplication/epub+zip';
  if (epub || (/\.epub$/i.test(f.name) && !head.startsWith('%PDF'))) ({ title, text } = await epubText(await f.arrayBuffer()));
  else if (head.startsWith('%PDF') || /\.pdf$/i.test(f.name)) ({ title, text } = await pdfText(await f.arrayBuffer(), progress));
  else if (notText(u8)) throw new Error(notText(u8));
  else {
    const raw = (await decodeText(f, lang)).replace(/\r/g, '');
    if (!looksLikeText(raw)) {        // a text file is plain text already: what it needs is to be saved as UTF-8
      throw new Error(/\.(txt|text|md|markdown|html?)$/i.test(f.name)
        ? 'Nereid could not tell how this text is encoded. Save it as UTF-8 (in Notepad: Save as, Encoding: UTF-8) and import it again.'
        : `That file does not read as text. ${READS}: if it is a document, save it as plain text or EPUB first, then add that.`);
    }
    text = raw;
    if (/\.html?$/i.test(f.name)) {
      const doc = new DOMParser().parseFromString(raw, 'text/html');
      title = String(doc.title || (doc.querySelector('h1') || {}).textContent || '');
      text = blockText(doc);
    } else if (lang === 'ja') text = aozora(text);
    text = stripGutenberg(text);
    if (!title) title = textTitle(raw, text, /\.(md|markdown)$/i.test(f.name));
  }
  title = String(title || '').replace(/\s+/g, ' ').trim().slice(0, 120);
  return { title: title || nameTitle(f.name), text: String(text || '').replace(/\r/g, '') };
}

/* ---------------- pages ---------------- */
const PAGE = 1500;
/** Pages as [start, end) character offsets, so a saved position survives any screen size. */
function paginate(text) {
  const pages = []; const n = text.length; let start = 0;
  while (start < n) {
    let end = Math.min(n, start + PAGE);
    if (end < n) {
      const win = text.slice(start, end); const min = PAGE * 0.4;
      let cut = win.lastIndexOf('\n\n');
      if (cut < min) { let m, last = -1; const re = /[.!?…»”"]\s|[。！？」』]/g; while ((m = re.exec(win))) last = m.index + 1; cut = last; }
      if (cut < min) cut = win.lastIndexOf(' ');
      if (cut > 0) end = start + cut;
    }
    pages.push([start, end]);
    start = end; while (start < n && /\s/.test(text[start])) start++;
  }
  return pages.length ? pages : [[0, 0]];
}
const WORD = /[\p{L}\p{M}](?:[\p{L}\p{M}'’-]*[\p{L}\p{M}])?/gu;
/** Tokens ({t, k}) for a page. The server segments languages it has a dictionary for (Spanish splits on
 *  spaces; Chinese and Japanese will need their dictionary to find word boundaries); anything else is
 *  split on spaces here, so it can still be read and heard. */
async function tokens(text, lang) {
  if (hasLookup(lang)) {
    const r = await C.api('/api/dict/segment', { lang, text });
    if (r.ok !== false && Array.isArray(r.tokens) && r.tokens.map((x) => String(x.t)).join('') === text) return r.tokens;
  }
  const out = []; let last = 0, m; WORD.lastIndex = 0;
  while ((m = WORD.exec(text))) {
    if (m.index > last) out.push({ t: text.slice(last, m.index), k: null });
    out.push({ t: m[0], k: m[0].toLowerCase() }); last = m.index + m[0].length;
  }
  if (last < text.length) out.push({ t: text.slice(last), k: null });
  return out;
}
/** A page's HTML. ``hl``: [start, end) offsets in the book of a search match to mark (the part of it on this page). */
function pageHtml(toks, base, hl = null) {
  const esc = C.esc; let off = base, html = '<p>', first = true;
  const para = (s) => esc(s).replace(/\n\s*\n/g, '</p><p>').replace(/\n/g, '<br>');
  const cut = (t, at, fmt) => {
    if (!hl || at >= hl[1] || at + t.length <= hl[0]) return fmt(t);
    const a = Math.max(0, hl[0] - at), b = Math.min(t.length, hl[1] - at);
    if (/\n\s*\n/.test(t.slice(a, b))) return fmt(t);                 // (a paragraph break is never inside a mark)
    const m = `<mark class="hit"${first ? ' id="rd-hit"' : ''}>${fmt(t.slice(a, b))}</mark>`; first = false;
    return fmt(t.slice(0, a)) + m + fmt(t.slice(b));
  };
  for (const tok of toks) {
    const t = String(tok.t);
    if (tok.k) html += `<span class="w" data-o="${off}">${cut(t, off, esc)}</span>`;
    else html += cut(t, off, para);
    off += t.length;
  }
  return `${html}</p>`.replace(/<p>\s*<\/p>/g, '');
}
function sentenceAt(text, at) {
  let a = at, b = at;
  while (a > 0 && !/[.!?…\n。！？]/.test(text[a - 1])) a--;
  while (b < text.length && !/[.!?…\n。！？]/.test(text[b])) b++;
  return text.slice(a, Math.min(text.length, b + 1)).replace(/\s+/g, ' ').trim().slice(0, 240);
}

/* ---------------- the lookup card ---------------- */
const HOW = { form: 'a form of', pronouns: 'a verb with pronouns attached:', ending: 'probably from', accent: 'spelled', exact: '',
  elision: 'elided:', inversion: 'a verb with its pronoun after it:', particle: 'a noun with a particle:', number: '',
  variant: 'a variant of', inflected: 'a form of' };
const SRC = { mine: 'Yours', core: 'Core', wiktionary: 'Wiktionary', rule: 'Number', cedict: 'CC-CEDICT', jmdict: 'JMdict',
  number: 'Number', name: 'Name' };
const ROM = new Set(['ko', 'zh', 'ja']);       // languages whose words are shown with a romanisation
const cache = new Map();
async function lookup(word, lang, around) {
  const pre = around ? String(around.pre || '') : '', post = around ? String(around.post || '') : '';
  const k = `${lang}:${word.toLowerCase()}:${pre}:${post}`;
  if (cache.has(k)) return cache.get(k);
  const ctx = pre || post ? `&pre=${encodeURIComponent(pre)}&post=${encodeURIComponent(post)}` : '';
  const r = await C.api(`/api/dict?lang=${encodeURIComponent(lang)}&w=${encodeURIComponent(word)}${ctx}`);
  if (r.ok !== false) cache.set(k, r);
  return r;
}
let card = null;      // { el, word, lang, ctx, around }
/** On a wide screen the card is docked beside the page (never over it); on a narrow one it is a bottom sheet,
 *  and a spacer the sheet's height under the page lets every word be scrolled above it. */
const docked = (el) => !!el && getComputedStyle(el).position !== 'fixed';
function fitPad(word) {
  const pad = $('#rd-pad'); if (!pad) return;
  const el = card && card.el;
  if (!el || el.hidden || docked(el)) { pad.style.height = '0px'; return; }
  pad.style.height = `${Math.ceil(el.getBoundingClientRect().height) + 12}px`;
  if (word) {                                   // the tapped word, if the sheet now covers it, is lifted above it
    const top = el.getBoundingClientRect().top, wr = word.getBoundingClientRect();
    if (wr.bottom > top - 8) window.scrollBy(0, wr.bottom - top + 24);
  }
}
function closeCard() {
  if (card) { card.el.hidden = true; card.el.innerHTML = ''; }
  document.querySelectorAll('.w.on').forEach((x) => x.classList.remove('on')); card = null; fitPad();
}
function cardEl() {
  let el = $('#lk');
  if (!el) { el = document.createElement('aside'); el.id = 'lk'; el.className = 'lookup'; el.setAttribute('aria-live', 'polite'); C.view.appendChild(el); }
  return el;
}
/** Every meaning on the card, one gloss each ("to scratch", "to get drunk"…): the one picked is the one saved. */
export const glosses = (s) => {            // cut at "; ", but never inside brackets: "of, from (le livre de Paul = Paul's book; de Paris = from Paris)" is one meaning
  const out = []; let cur = '', depth = 0;
  const t = String(s.text);
  for (let i = 0; i < t.length; i++) {
    const c = t[i];
    if (c === '(' || c === '[') depth++; else if ((c === ')' || c === ']') && depth) depth--;
    if (c === ';' && t[i + 1] === ' ' && !depth) { out.push(cur); cur = ''; i++; } else cur += c;
  }
  out.push(cur);
  return out.map((g) => g.trim()).filter(Boolean);
};
function firstMeaning(r) {
  const s = (r.senses || [])[0]; if (!s) return '';
  return (glosses(s)[0] || '').slice(0, 200);
}
async function showCard(word, lang, ctx = '', around = null, tapped = null) {
  const esc = C.esc; const el = cardEl(); card = { el, word, lang, ctx, around };
  el.hidden = false;
  const note = speechNote(lang), full = note && noteFirstTime(lang);
  const sayBtns = note ? `<button class="say tiny mute" data-note aria-label="Why there is no sound" title="${esc(note)}">${C.ICON.sound}</button>`
    : `<button class="say tiny" data-say="0" aria-label="Hear it">${C.ICON.sound}</button><button class="btn quiet slow" data-say="1">Slow</button>`;
  const head = (w, rom) => `<div class="lk-head"><b class="lk-word" lang="${esc(lang)}">${esc(w)}</b>${rom ? `<span class="lk-rom dim">${esc(rom)}</span>` : ''}${sayBtns}<span class="grow"></span><button class="btn quiet lk-x" data-x aria-label="Close">Close</button></div>
    ${full ? `<p class="dim tiny lk-note">${esc(note)}</p>` : ''}`;
  const done = (res) => { bindCard(word, lang, res); fitPad(tapped); };
  if (!hasLookup(lang)) {
    el.innerHTML = `${head(word)}<p class="lk-only">${esc(noLookupNote(lang))}</p>`;
    done(); return;
  }
  el.innerHTML = `${head(word)}<p class="dim small">Looking it up…</p>`;
  done();
  const r = await lookup(word, lang, around);
  if (!card || card.word !== word) return;
  if (r.ok === false) { el.innerHTML = `${head(word)}<p class="dim">${esc(r.error)}</p>`; done(); return; }
  const L = esc(lang);
  const how = r.how_text ? `${r.how_text} of` : (HOW[r.how] || '');
  const lemRom = ROM.has(lang) && r.lemma_rom ? ` <span class="dim">(${esc(r.lemma_rom)})</span>` : '';
  // the grammar of the form tapped (tense and person, a particle or ending taken off) sits beside "a form of …"
  const gramTag = r.gram ? ` <span class="lk-gram">${esc(r.gram)}</span>` : '';
  const path = (r.path || []).length > 1 ? `<p class="lk-path"><span class="dim">${esc(how)}</span> ${r.path.slice(1).map((p) => `<b lang="${L}">${esc(p)}</b>`).join(' → ')}${lemRom}${gramTag}</p>`
    : (gramTag ? `<p class="lk-path">${gramTag}</p>` : '');
  // Chinese and Japanese: the reading (pinyin; kana + rōmaji) and the other ways the word is written
  const rd = r.reading ? `<span lang="${L}">${esc(r.reading)}</span>` : '';
  const ro = r.reading && r.rom && r.rom !== r.reading ? `<i>${esc(r.rom)}</i>` : '';
  const forms = (r.forms || []).length ? `<span class="dim">also written</span> ${r.forms.map((x) => `<span lang="${L}">${esc(x)}</span>`).join(', ')}` : '';
  const reading = rd || ro || forms ? `<p class="lk-read">${[rd, ro, forms].filter(Boolean).join(' · ')}</p>` : '';
  const many = (r.senses || []).filter((s) => s.read).length > 1;
  const pick = firstMeaning(r);
  let gi = 0;                                   // each gloss is a button: tap the meaning used here, and that one is saved
  // (the ";" between two meanings is inside the first one's button, so it can never start a line by itself)
  const gl = (g, i, all) => `<button type="button" class="gl${gi++ === 0 ? ' on' : ''}" data-g="${esc(g)}" aria-pressed="${gi === 1}">${esc(g)}${i < all.length - 1 ? '<span class="dim" aria-hidden="true">;</span>' : ''}</button>`;
  const sense = (s) => {
    const parts = glosses(s);
    const sr = many && s.read ? `<b lang="${L}" class="lk-sr">${esc(s.read)}</b>${s.rom && s.rom !== s.read ? ` <i class="dim">${esc(s.rom)}</i>` : ''} ` : '';
    return `<li><span class="tag ${s.src === 'mine' ? 'on' : ''}">${esc(SRC[s.src] || s.src)}</span> ${sr}${parts.slice(0, 6).map(gl).join(' ')}${s.src === 'mine' ? ` <button class="btn quiet small" data-unmine="${esc(r.lemma)}">Delete my meaning</button>` : ''}</li>`;
  };
  const all = r.senses || [];
  const shown = all.slice(0, 2).map(sense).join('');
  const hiddenSenses = all.slice(2).map(sense).join('');
  // at most two other words it may be, behind "More meanings", with any further senses
  const also = (r.also || []).slice(0, 2).map((a) => `<li><b lang="${L}">${esc(a.lemma)}</b>${a.reading && a.reading !== a.lemma ? ` <span lang="${L}">${esc(a.reading)}</span>` : ''} <span class="dim">${esc(String((a.senses[0] || {}).text || '').slice(0, 80))}</span></li>`).join('');
  const more = hiddenSenses || also ? `<details class="lk-more"><summary>More meanings ▾</summary>${hiddenSenses ? `<ol class="lk-senses" start="3">${hiddenSenses}</ol>` : ''}${also ? `<p class="small dim lk-also">It may also be</p><ul class="lk-alsos">${also}</ul>` : ''}</details>` : '';
  const target = r.found ? r.lemma : r.word;
  el.innerHTML = `${head(r.word || word, ROM.has(lang) && !r.reading ? r.rom : '')}${reading}${path}
    ${r.found ? `<ol class="lk-senses">${shown}</ol>${r.weak ? `<p class="dim small">${/^a guess:/.test(String(r.gram || '')) ? 'This reading is a guess: the word is not in the dictionary as written, and it may be another word. Check it against the sentence, or add your own meaning below.' : 'The dictionary only knows this spelling as a name; its everyday meaning may be missing. Add your own below.'}</p>` : ''}`
    : '<p class="lk-only">Not in the dictionary yet.</p>'}
    ${more}
    ${r.saved ? `<p class="small"><span class="tag good">Saved</span> in My words. <button class="btn quiet small" data-unsave="${esc(target)}">Remove</button></p>`
    : `<form class="lk-save" data-save><label class="small dim" for="lk-m">${r.found ? `Save <b lang="${L}">${esc(target)}</b> to My words as` : 'Add the English meaning'}</label>
      <div class="row"><input type="text" id="lk-m" maxlength="200" value="${esc(pick)}" autocomplete="off" placeholder="English meaning">
      <button class="btn primary" type="submit">${r.found ? 'Save word' : 'Add and save'}</button></div>
      ${r.found && gi > 1 ? '<p class="dim tiny" style="margin:4px 0 0">Tap the meaning it has here: only that one is saved and taught.</p>' : ''}</form>`}
    <p class="dim tiny">${esc(r.credit || '')}</p>`;
  done(r);
}
function bindCard(word, lang, r) {
  const el = card && card.el; if (!el) return;
  el.querySelectorAll('[data-say]').forEach((b) => { b.onclick = () => speak(word, lang, b.dataset.say === '1'); });
  const mute = $('[data-note]', el); if (mute) mute.onclick = () => C.toast(speechNote(lang));
  const x = $('[data-x]', el); if (x) x.onclick = closeCard;
  if (!r) return;
  const inp = $('#lk-m', el);
  el.querySelectorAll('.gl').forEach((b) => {
    b.onclick = () => {
      el.querySelectorAll('.gl.on').forEach((o) => { o.classList.remove('on'); o.setAttribute('aria-pressed', 'false'); });
      b.classList.add('on'); b.setAttribute('aria-pressed', 'true');
      if (inp) inp.value = b.dataset.g;
    };
  });
  el.querySelectorAll('details').forEach((d) => { d.ontoggle = () => fitPad(); });
  const again = () => showCard(word, lang, card ? card.ctx : '', card ? card.around : null);
  const form = $('[data-save]', el);
  if (form) {
    form.onsubmit = async (e) => {
      e.preventDefault();
      const meaning = inp.value.trim(); if (!meaning) { inp.focus(); return; }
      const target = r.found ? r.lemma : r.word;
      if (!r.found) {
        const a = await C.api('/api/dict/entry', { lang, word: target, meaning });
        if (a.ok === false) { C.toast(a.error); return; }
      }
      const s = await C.api('/api/words', { lang, word: target, meaning, form: r.word, ctx: card ? card.ctx : '' });
      if (s.ok === false) { C.toast(s.error); return; }
      cache.clear(); C.toast(`Saved “${target}” to My words as “${meaning}”.`);
      again();
    };
  }
  const q = `lang=${encodeURIComponent(lang)}&w=`;
  el.querySelectorAll('[data-unsave]').forEach((b) => { b.onclick = async () => { const res = await C.api(`/api/words?${q}${encodeURIComponent(b.dataset.unsave)}`, undefined, 'DELETE'); if (res.ok === false) C.toast(res.error); cache.clear(); again(); }; });
  el.querySelectorAll('[data-unmine]').forEach((b) => { b.onclick = async () => { const res = await C.api(`/api/dict/entry?${q}${encodeURIComponent(b.dataset.unmine)}`, undefined, 'DELETE'); if (res.ok === false) C.toast(res.error); cache.clear(); again(); }; });
}


/* ---------------- the same card, for other pages (the transcript of a listening conversation) ---------------- */
/** Cut a line into tappable words ({t, k}) the way a page is. ``ctx``: main.js's helpers. */
export async function wordTokens(ctx, text, lang) { C = C || ctx; await loadLangs(); return tokens(String(text), lang); }
/** Open the lookup card on a word: its meanings, "Save word" to My words. ``sentence`` is kept with a saved word. */
export async function lookupWord(ctx, word, lang, sentence = '', around = null, tapped = null) {
  C = C || ctx; await loadLangs();
  document.querySelectorAll('.w.on').forEach((x) => x.classList.remove('on'));
  if (tapped) tapped.classList.add('on');
  return showCard(String(word), lang, String(sentence).slice(0, 240), around, tapped);
}
export function closeLookup() { if (C) closeCard(); const el = document.getElementById('lk'); if (el) el.remove(); }

/* ---------------- views ---------------- */
const TABS = [['books', 'Books'], ['dict', 'Dictionary'], ['words', 'My words']];
function tabs(on) {
  return `<h1>Read</h1><div class="tabs" role="tablist">${TABS.map(([k, n]) =>
    `<button role="tab" data-rtab="${k}" aria-selected="${k === on}" class="${k === on ? 'on' : ''}">${n}</button>`).join('')}</div>`;
}
function bindTabs() { C.view.querySelectorAll('[data-rtab]').forEach((b) => { b.onclick = () => C.go(b.dataset.rtab === 'books' ? '/read' : `/read?tab=${b.dataset.rtab}`); }); }
/** How much of a book is read: the end of the page last open, over its length (the shelf and the pager agree). */
const readPct = (pos, total) => Math.max(0, Math.min(100, Math.round(100 * pos / Math.max(1, total))));
const kb = (n) => (n >= 1e6 ? `${(n / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1e3))} kB`);
const chars = (n) => (n >= 1e6 ? `${(n / 1e6).toFixed(1)} million` : n >= 1e4 ? `${Math.round(n / 1e3)},000` : n.toLocaleString("en-GB"));
/** A language picker over the languages that have a dictionary (one today; more as modules arrive). */
function langPicker(id, cur) {
  const esc = C.esc;
  if (LOOKUP.length < 2) return '';
  return `<select class="in" id="${id}" aria-label="Language" style="width:auto;min-height:40px">${LOOKUP.map((l) => `<option value="${esc(l)}" ${l === cur ? 'selected' : ''}>${esc(LANG_NAME[l] || l)}</option>`).join('')}</select>`;
}

/* ---------------- the starter shelf: public-domain stories and poems shipped with the app ---------------- */
const store = { get(k) { try { return localStorage.getItem(k); } catch (_) { return null; } }, set(k, v) { try { localStorage.setItem(k, v); } catch (_) { /* private mode */ } } };

/* ---------------- text size: five steps, kept on this device, for a book's page, a poem and a transcript ---------------- */
// One CSS variable (--read-scale, main.css) on <html>, set as this module loads (main.js imports it at the start),
// so a listening transcript follows the size chosen in a book. Pages are cut by characters, never by the screen:
// a new size keeps the same page, the same "% read", and (sizeTo) the same words in view.
const SIZES = [0.85, 0.92, 1, 1.12, 1.25];
const SIZE_KEY = 'nereid.text-size';
function sizeStep() { const v = store.get(SIZE_KEY), n = v ? Number(v) : NaN; return Number.isInteger(n) && n >= 0 && n < SIZES.length ? n : 2; }
function applySize(n) { try { document.documentElement.style.setProperty('--read-scale', String(SIZES[n])); } catch (_) { /* no page */ } }
applySize(sizeStep());
function sizeHtml() {
  const n = sizeStep();
  return `<div class="rd-size" role="group" aria-label="Text size">
    <button type="button" class="btn quiet" data-size="-1" aria-label="Smaller text" title="Smaller text" ${n ? '' : 'disabled'}><span class="sz-s" aria-hidden="true">A</span></button>
    <span class="dim small num" id="rd-size-n" aria-live="polite">Text size ${C.num(n + 1)} of ${C.num(SIZES.length)}</span>
    <button type="button" class="btn quiet" data-size="1" aria-label="Larger text" title="Larger text" ${n < SIZES.length - 1 ? '' : 'disabled'}><span class="sz-l" aria-hidden="true">A</span></button></div>`;
}
/** A new size, with the word at the top of the view kept where it was (the page does not jump to another place). */
function sizeTo(n) {
  n = Math.max(0, Math.min(SIZES.length - 1, n));
  const rd = $('#rd'); let anchor = null, was = 0;
  if (rd && rd.getBoundingClientRect().top < 0) {
    anchor = [...rd.querySelectorAll('.w')].find((w) => w.getBoundingClientRect().bottom > 0) || null;
    if (anchor) was = anchor.getBoundingClientRect().top;
  }
  store.set(SIZE_KEY, String(n)); applySize(n);
  if (anchor) window.scrollBy(0, anchor.getBoundingClientRect().top - was);
  C.view.querySelectorAll('[data-size]').forEach((b) => { b.disabled = Number(b.dataset.size) < 0 ? n === 0 : n === SIZES.length - 1; });
  const said = $('#rd-size-n'); if (said) said.textContent = `Text size ${C.num(n + 1)} of ${C.num(SIZES.length)}`;
  fitPad();
}
function bindSize() { C.view.querySelectorAll('[data-size]').forEach((b) => { b.onclick = () => sizeTo(sizeStep() + Number(b.dataset.size)); }); }

/* ---------------- search in the open book: accent- and case-blind, Chinese / Japanese / Korean by substring ---------------- */
// The book is folded once, on the first search, to a string of the SAME length (one UTF-16 unit in, one out), so an
// offset in the fold is an offset in the book: Latin letters lose their accents and case (é -> e, Ñ -> n), a line
// break or a tab is a space (a phrase is found across a line break), everything from U+2E80 on (CJK, kana, Hangul,
// full-width forms) is kept as written (a dakuten is part of its kana: が is not か). A book whose accents are written
// as separate marks (e + U+0301, as some PDFs give them) is folded without the marks, with a map back (foldBook).
// What a keyboard types one way and a book prints another folds together too, one unit for one: the apostrophes
// (’ ‘ ʼ ‛ as '), the double quotes (“ ” „ ‟ « » as "), and the hyphens inside a word (‐ ‑ ‒ – as -): l'homme finds
// l’homme. (The long dash — of dialogue stays as it is.)
const MAX_HITS = 2000, LIST_HITS = 100;
const MARKS = /[\u0300-\u036f\u1ab0-\u1aff\u1dc0-\u1dff\u20d0-\u20ff\ufe20-\ufe2f]/, MARKS_ALL = new RegExp(MARKS.source, 'g');
const TYPED = { '\u2019': "'", '\u2018': "'", '\u02bc': "'", '\u201b': "'", '\u201c': '"', '\u201d': '"', '\u201e': '"', '\u201f': '"',
  '\u00ab': '"', '\u00bb': '"', '\u2010': '-', '\u2011': '-', '\u2012': '-', '\u2013': '-' };
const foldMemo = new Map();
function foldChar(c) {
  const code = c.charCodeAt(0);
  if (code < 128) return code < 32 ? ' ' : c.toLowerCase();
  if (code === 0xa0) return ' ';
  if (TYPED[c]) return TYPED[c];
  let f = foldMemo.get(c);
  if (f === undefined) {
    f = c.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
    if (f.length !== 1) { f = c.toLowerCase(); if (f.length !== 1) f = c; }
    foldMemo.set(c, f);
  }
  return f;
}
export function foldText(s) {
  const t = String(s); const out = t.replace(/[A-Z\t\n\r\u0080-\u2e7f]/g, foldChar);
  return out.length === t.length ? out : t;
}
/** The book as searched: {s, map}. ``map`` is null when the fold is the book's length (then an offset in ``s`` is an
 *  offset in the book); with separate accent marks in the book, ``s`` leaves them out and ``map[k]`` is the book's
 *  offset of ``s[k]`` (``map[s.length]`` is the book's length). */
export function foldBook(text) {
  const t = String(text), s = foldText(t);
  if (!MARKS.test(t)) return { s, map: null };
  const map = new Int32Array(t.length + 1), out = []; let n = 0;
  for (let i = 0; i < t.length; i++) { if (!MARKS.test(t[i])) { out.push(s[i]); map[n++] = i; } }
  map[n] = t.length;
  return { s: out.join(''), map: map.subarray(0, n + 1) };
}
/** Every place ``q`` is found in a book's fold (foldBook, or a foldText string): its start and end offsets in the book,
 *  at most MAX_HITS ({at, end, more, len}). The end takes in any accent mark written after the last letter. */
export function findIn(folded, q) {
  const { s, map } = typeof folded === 'string' ? { s: folded, map: null } : folded;
  const fq = foldText(String(q).trim()).replace(MARKS_ALL, ''); const at = [], end = []; let more = false;
  if (fq) {
    let i = s.indexOf(fq);
    while (i >= 0) {
      if (at.length >= MAX_HITS) { more = true; break; }
      at.push(map ? map[i] : i); end.push(map ? map[i + fq.length] : i + fq.length);
      i = s.indexOf(fq, i + fq.length);
    }
  }
  return { at, end, more, len: fq.length };
}
/** A few words either side of a match, cut at a space where the language has spaces. */
function around(text, at, len) {
  const tidy = (s) => s.replace(/\s+/g, ' ');
  let pre = tidy(text.slice(Math.max(0, at - 44), at)), post = tidy(text.slice(at + len, at + len + 44));
  if (at > 44) { const sp = pre.indexOf(' '); if (sp >= 0 && sp < 16) pre = pre.slice(sp + 1); pre = `…${pre}`; }
  if (at + len + 44 < text.length) { const sp = post.lastIndexOf(' '); if (sp > 28) post = post.slice(0, sp); post = `${post}…`; }
  return { pre, hit: tidy(text.slice(at, at + len)), post };
}

/* ---------------- My words, as a copy in a text file (made here; the words stay in the app) ---------------- */
/** Tab-separated, one word a line: word, meaning, the saved sentence, romanisation (where there is one), date saved.
 *  Three lines first, each starting with #, name the separator and the columns: a person reading the file sees what
 *  each column is, and a flashcard app that reads such lines (Anki does) takes them as settings, not as a card. A cell
 *  never holds a tab or a line break; one with a double quote is quoted as a spreadsheet expects ("" inside). */
export const WORDS_HEAD = ['#separator:tab', '#html:false', '#columns:word\tmeaning\tsentence\tromanisation\tsaved'];
export function wordsFile(rows) {
  const cell = (s) => {
    const t = String(s == null ? '' : s).replace(/[\t\r\n\u2028\u2029]+/g, ' ').replace(/[\u0000-\u001f\u007f]/g, '').trim();
    return t.includes('"') ? `"${t.replace(/"/g, '""')}"` : t;
  };
  const day = (ts) => {
    const t = Number(ts); if (!(t > 0)) return '';
    const d = new Date(t * 1000); const p = (x) => String(x).padStart(2, '0');
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
  };
  const lines = rows.map((w) => [w.word, w.l1, w.ctx, w.rom, day(w.ts)].map(cell).join('\t'));
  return `﻿${[...WORDS_HEAD, ...lines].join('\r\n')}\r\n`;
}

const SHELF_LANGS = ['es', 'fr', 'zh', 'ja', 'ko'];
let starter = [], starterOn = '';
/* ---------------- the known-word share of a starter-shelf text (shelf_known.py) ---------------- */
// Never asked with the shelf itself: after it is drawn, what is already worked out is read (one cheap request), then
// each text of the language in view not worked out since the learner last met something is asked for, one at a time.
let knownRun = 0;
async function knownShares(lang) {
  const { num } = C; const run = ++knownRun;
  const live = () => run === knownRun && !!C.view.querySelector('[data-known]');
  const r = await C.api(`/api/shelf/known?lang=${encodeURIComponent(lang)}`);
  if (!live() || r.ok === false || !r.studied || !r.met) return;          // (nothing met yet in the language: no share)
  const note = C.view.querySelector(`[data-knote="${lang}"]`);
  if (note) {
    const [lo, hi] = Array.isArray(r.comfort) ? r.comfort.map(num) : [95, 98];
    const names = r.names === 'out' ? 'Names are left out of the count.' : 'A name you have not met counts as a word not known, so a story with many names reads a little lower.';
    note.textContent = `Each text says what share of its running words you have met in your courses (a word in any of its forms). Reading is usually comfortable from about ${lo} to ${hi}% known; below that, expect to look more words up. ${names}`;
    note.hidden = false;
  }
  const put = (id, v) => {
    const el = [...C.view.querySelectorAll('[data-known]')].find((x) => x.dataset.known === id);
    if (el && v && typeof v.pct === 'number') el.textContent = ` · you know about ${num(v.pct)}% of its words`;
  };
  const got = r.shares && typeof r.shares === 'object' ? r.shares : {};
  Object.entries(got).forEach(([id, v]) => put(id, v));
  for (const e of starter.filter((x) => x.lang === lang)) {
    if (got[e.id] && got[e.id].fresh) continue;
    const one = await C.api(`/api/shelf/known/${encodeURIComponent(e.id)}`);
    if (!live()) return;
    if (one.ok !== false && one.studied) put(e.id, one);
  }
}
function starterHtml(list) {
  const { esc, num } = C;
  starterOn = '';
  starter = list.filter((e) => e && SHELF_LANGS.includes(String(e.lang)));
  if (!starter.length) return '';
  const langs = SHELF_LANGS.filter((l) => starter.some((e) => e.lang === l));
  let on = store.get('nereid.starter-lang');
  if (!langs.includes(on)) on = langs.includes(studyLang()) ? studyLang() : starter[0].lang;      // the language studied, until one is chosen
  starterOn = on;
  const row = (e) => {
    const pct = readPct(num(e.pos), num(e.chars));
    return `<li class="row st-row"><div class="grow"><a href="/read?book=${encodeURIComponent(e.id)}" data-link class="bk-title" lang="${esc(e.lang)}">${esc(e.title)}</a>
      <div class="dim small">${esc(e.author)}${e.level ? ` · ${esc(e.level)}` : ''}${e.kind === 'poem' ? '' : ` · ${chars(num(e.chars))} characters`}${num(e.pos) ? ` · ${pct}% read` : ''}<span data-known="${esc(e.id)}"></span></div></div>
      <a class="btn" href="/read?book=${encodeURIComponent(e.id)}" data-link>${num(e.pos) && pct < 100 ? 'Continue' : 'Open'}</a></li>`;
  };
  const part = (l) => {
    const texts = starter.filter((e) => e.lang === l && e.kind !== 'poem'), poems = starter.filter((e) => e.lang === l && e.kind === 'poem');
    return `<div data-stl="${esc(l)}" ${l === on ? '' : 'hidden'}><p class="dim small st-knote" data-knote="${esc(l)}" hidden></p>
      ${texts.length ? `<h3 class="st-h">Stories and essays</h3><ul class="list">${texts.map(row).join('')}</ul>` : ''}
      ${poems.length ? `<h3 class="st-h">Poems <span class="dim small">with an English line to show or hide</span></h3><ul class="list">${poems.map(row).join('')}</ul>` : ''}</div>`;
  };
  return `<section class="panel shelf starter"><h2>Starter shelf</h2>
    <p class="dim small" style="margin:0">Public-domain stories, essays and famous poems, easiest first, ready to read with lookup. They come with the app and don't count against your shelf.</p>
    <div class="chips st-langs" role="group" aria-label="Language">${langs.map((l) => `<button class="chip" data-stlang="${esc(l)}" aria-pressed="${l === on}">${esc(LANG_NAME[l] || l)}</button>`).join('')}</div>
    ${langs.map(part).join('')}</section>`;
}
function bindStarter() {
  C.view.querySelectorAll('[data-stlang]').forEach((b) => {
    b.onclick = () => {
      const l = b.dataset.stlang; store.set('nereid.starter-lang', l);
      C.view.querySelectorAll('[data-stlang]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
      C.view.querySelectorAll('[data-stl]').forEach((x) => { x.hidden = x.dataset.stl !== l; });
      knownShares(l);
    };
  });
}
/** Where a starter-shelf text comes from, under the page (plain text: the page loads nothing from outside). */
function creditHtml(b) {
  const { esc, num } = C;
  if (!b.readonly) return '';
  let host = ''; try { host = new URL(String(b.source)).hostname; } catch (_) { /* no source */ }
  return `<p class="dim small st-credit">${esc(b.author)} (died ${num(b.died)}) · ${b.first_published_in ? esc(b.first_published_in) : `first published ${num(b.published)}`} · public domain${host ? ` · text from ${esc(host)}` : ''}${b.kind === 'poem' ? ' · English lines written for this app' : ''}</p>`;
}
/** A poem's lines: the original (tappable), then its reading and an English line, each shown or hidden by a toggle. */
function poemHtml(toks, lines) {
  const esc = C.esc; let off = 0, li = 0, cur = ''; const rows = [];
  const flush = () => {
    const L = lines[li] || { t: '' };
    rows.push(!String(L.t || '') ? '<div class="pm-gap"></div>'
      : `<div class="pm-l"><div class="pm-t">${cur}</div>${L.r ? `<div class="pm-r">${esc(L.r).split(' | ').join('<br>')}</div>` : ''}${L.en ? `<div class="pm-en" lang="en">${esc(L.en)}</div>` : ''}</div>`);
    cur = ''; li++;
  };
  for (const tok of toks) {
    const t = String(tok.t);
    if (tok.k) cur += `<span class="w" data-o="${off}">${esc(t)}</span>`;
    else t.split('\n').forEach((p, j) => { if (j) flush(); cur += esc(p); });
    off += t.length;
  }
  flush();
  return rows.join('');
}
/* ---------------- words by keyboard ---------------- */
// A page holds hundreds of words: each as a tab stop would bury everything after the text. So the text is ONE stop
// (a roving tabindex: the word last on, else the first one) and the arrow keys move within it: Left / Right to the
// word before / after, Up / Down to the line above / below, Home / End to the ends of the line. Enter or Space
// looks the word up, as a tap does. Used by a book's page, a poem and the transcript of a listening conversation.
const wordBox = (w) => w.getClientRects()[0] || w.getBoundingClientRect();
function wordOnLine(all, w, dir) {            // dir -1 / 1: the nearest word on the line above / below; 0: this line
  const r = wordBox(w); const mid = (r.left + r.right) / 2; const half = Math.max(4, r.height / 2);
  let best = null, bestDy = 0, bestGap = 0; const line = [];
  for (const o of all) {
    const b = wordBox(o); const dy = (b.top - r.top) * (dir || 1);
    if (!dir) { if (Math.abs(dy) < half) line.push(o); continue; }
    if (dy < half) continue;                                     // not on a line further that way
    const gap = Math.abs((b.left + b.right) / 2 - mid);
    if (!best || dy < bestDy - half || (Math.abs(dy - bestDy) < half && gap < bestGap)) { best = o; bestDy = dy; bestGap = gap; }
  }
  return dir ? best : line;
}
export function wordKeys(root) {
  if (!root) return;
  const all = () => [...root.querySelectorAll('.w')];
  // the one word that is the text's tab stop (only it carries a tabindex)
  const stop = (w) => { w.setAttribute('tabindex', '0'); root.querySelectorAll('.w[tabindex]').forEach((x) => { if (x !== w) x.removeAttribute('tabindex'); }); };
  const first = root.querySelector('.w');
  if (first && !root.querySelector('.w[tabindex]')) stop(first);
  if (root.dataset.wordKeys) return;                 // (a text may be filled line by line: the keys are bound once)
  root.dataset.wordKeys = '1';
  root.addEventListener('click', (e) => { const w = e.target.closest ? e.target.closest('.w') : null; if (w) stop(w); });      // the keys go on from a word that was tapped
  root.addEventListener('keydown', (e) => {
    const w = e.target.closest ? e.target.closest('.w') : null;
    if (!w || e.ctrlKey || e.metaKey || e.altKey) return;
    const list = all(); const i = list.indexOf(w); let to = null;
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); e.stopPropagation(); w.click(); return; }
    if (e.key === 'ArrowRight') to = list[i + 1];
    else if (e.key === 'ArrowLeft') to = list[i - 1];
    else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') to = wordOnLine(list, w, e.key === 'ArrowDown' ? 1 : -1);
    else if (e.key === 'Home' || e.key === 'End') { const line = wordOnLine(list, w, 0); to = e.key === 'Home' ? line[0] : line[line.length - 1]; }
    else return;
    e.preventDefault(); e.stopPropagation();           // (the arrows turn the page only when the text does not have the focus)
    if (to && to !== w) { to.setAttribute('tabindex', '0'); to.focus(); stop(to); }
  });
}
const keysHint = (lookup = true) => `With the keyboard: Tab to the text, the arrow keys move from word to word, Enter ${lookup ? 'looks one up' : 'plays one'}.`;
export const KEYS_HINT = keysHint();

/** Tap a word: highlight it, speak it if audio is on, and look it up with its sentence around it. */
function bindWords(el, text, lang) {
  const num = C.num;
  wordKeys(el);
  el.onclick = (ev) => {
    const w = ev.target.closest('.w'); if (!w) return;
    C.view.querySelectorAll('.w.on').forEach((x) => x.classList.remove('on')); w.classList.add('on');
    const word = w.textContent; const at = num(w.dataset.o);
    const ov = C.ov(); if (ov && ov.settings && ov.settings.audio) speak(word, lang);
    showCard(word, lang, sentenceAt(text, at), { pre: text.slice(Math.max(0, at - 6), at), post: text.slice(at + word.length, at + word.length + 6) }, w);
  };
}
async function renderPoem(id, r) {
  const { esc, num } = C;
  const b = r.book, text = String(r.text || ''), lang = String(b.lang);
  const lines = (Array.isArray(r.lines) ? r.lines : []).map((x) => ({ t: String((x && x.t) || ''), r: String((x && x.r) || ''), en: String((x && x.en) || '') }));
  const hasR = lines.some((x) => x.r);
  let showT = store.get('nereid.poem-en') === '1', showR = store.get('nereid.poem-rd') === '1';
  const toks = await tokens(text, lang);
  closeCard();
  C.view.innerHTML = `<div class="readtop"><a href="/read" data-link class="btn quiet">Shelf</a><b class="grow rt-title" lang="${esc(lang)}">${esc(b.title)}</b><span class="tag">${esc(b.language)}</span></div>
    <div class="rd-wrap"><div class="rd-main">
    <div class="rd-tools">${sizeHtml()}</div>
    <div class="row chips pm-tog" role="group" aria-label="Show">
      ${hasR ? `<button class="chip" id="pm-rd" aria-pressed="${showR}">${lang === 'zh' ? 'Pinyin' : lang === 'ja' ? 'Reading' : 'Romanisation'}</button>` : ''}
      <button class="chip" id="pm-en" aria-pressed="${showT}">Translation</button></div>
    <article class="page poem${showR ? '' : ' no-r'}${showT ? '' : ' no-en'}" lang="${esc(lang)}" id="rd">
      <p class="dim small" style="margin:0 0 12px">${esc(b.author)}</p>${poemHtml(toks, lines)}</article>
    ${creditHtml(b)}
    <p class="dim small" style="text-align:center">${hasLookup(lang) ? 'Tap any word for its meaning.' : 'Tap any word to hear it.'} ${esc(keysHint(hasLookup(lang)))}</p></div>
    <div class="rd-side"><p class="rd-hint dim small">${hasLookup(lang) ? 'Tap a word in the poem: its meaning and a way to save it appear here.' : 'Tap a word to hear it.'}</p>
      <aside id="lk" class="lookup" aria-live="polite" hidden></aside></div></div>
    <div id="rd-pad" aria-hidden="true"></div>`;
  const art = $('#rd');
  const tog = (btn, cls, key, val) => { btn.setAttribute('aria-pressed', String(val)); art.classList.toggle(cls, !val); store.set(key, val ? '1' : '0'); };
  $('#pm-en').onclick = () => { showT = !showT; tog($('#pm-en'), 'no-en', 'nereid.poem-en', showT); };
  if (hasR) $('#pm-rd').onclick = () => { showR = !showR; tog($('#pm-rd'), 'no-r', 'nereid.poem-rd', showR); };
  bindWords(art, text, lang);
  bindSize();
  if (num(b.pos) !== text.length) C.api(`/api/books/${encodeURIComponent(id)}/pos`, { pos: text.length }, 'PUT');
  C.setKeys((ev) => { if (ev.key === 'Escape') closeCard(); });
}

async function renderBooks() {
  const { esc, num } = C;
  C.view.innerHTML = `${tabs('books')}<p class="loading">Taking the books down from the shelf…</p>`;
  bindTabs();
  const r = await C.api('/api/books');
  if (r.ok === false) { C.view.insertAdjacentHTML('beforeend', `<div class="panel">${esc(r.error)}</div>`); return; }
  if (Array.isArray(r.lookup)) LOOKUP = r.lookup.map(String);
  const langs = r.langs || {};
  C.view.innerHTML = `${tabs('books')}
    <section class="panel"><h2>Add a book</h2>
      <p class="dim small">EPUB, PDF, plain text, Markdown or HTML. The text is taken out here on this device and kept by this app's server, so your phone and your computer share one shelf. Scanned PDFs (pictures of pages) have no text to read.</p>
      <div class="row imp"><label class="field grow" style="margin:0"><span>Language of the book</span>
        <select class="in" id="rb-lang">${Object.entries(langs).map(([k, v]) => `<option value="${esc(k)}" ${k === studyLang() ? 'selected' : ''}>${esc(v)}${hasLookup(k) ? '' : ' (no lookup)'}</option>`).join('')}</select></label>
      <label class="btn primary">Choose a file<input type="file" id="rb-file" accept=".epub,.pdf,.txt,.md,.html,.htm,application/epub+zip,application/pdf,text/plain" hidden></label></div>
      <p class="dim small" id="rb-note">Words can be looked up in ${esc(lookupNames())}. A book in any other language can still be read here, and heard if this device has a voice for it: there is no lookup for it.</p>
      <p class="small" id="rb-msg" role="status"></p>
      <p class="dim small" style="margin:0">Shelf: ${num(r.books.length)} of ${num(r.max_count)} books, ${kb(num(r.used))} of ${kb(num(r.max_bytes))}.</p></section>
    <section class="panel shelf">${r.books.length ? `<ul class="list">${r.books.map((b) => {
      const pct = readPct(num(b.pos), num(b.chars));
      return `<li class="row bk-row"><div class="grow"><a href="/read?book=${encodeURIComponent(b.id)}" data-link class="bk-title">${esc(b.title)}</a>
        <div class="dim small">${esc(b.language)} · ${chars(num(b.chars))} characters · ${pct}% read</div>
        <div class="bar thin"><i style="width:${pct}%"></i></div></div>
        <a class="btn" href="/read?book=${encodeURIComponent(b.id)}" data-link>${num(b.pos) ? 'Continue' : 'Open'}</a>
        <button class="btn quiet" data-ren="${esc(b.id)}" data-title="${esc(b.title)}">Rename</button>
        <button class="btn quiet" data-del="${esc(b.id)}" data-title="${esc(b.title)}">Delete</button></li>`;
    }).join('')}</ul>` : '<p class="dim" style="margin:0">No books of your own yet. Add one above, or start with the starter shelf below.</p>'}</section>
    ${starterHtml(Array.isArray(r.shelf) ? r.shelf : [])}`;
  bindTabs();
  bindStarter();
  if (starterOn) requestAnimationFrame(() => setTimeout(() => knownShares(starterOn), 0));     // after the shelf is on screen
  const msg = $('#rb-msg');
  $('#rb-file').onchange = async (e) => {
    const f = e.target.files[0]; if (!f) return;
    const lang = $('#rb-lang').value;
    msg.textContent = `Importing ${f.name}…`;
    try {
      const { title, text } = await fileText(f, (t) => { msg.textContent = t; }, lang);
      if (text.trim().length < 50) throw new Error('No readable text was found in that file. A scanned PDF is pictures of pages, with no text to read: look for the book as plain text, EPUB or a PDF made from text.');
      msg.textContent = 'Saving it to the shelf…';
      const res = await C.api('/api/books', { title, text, lang });
      if (res.ok === false) throw new Error(res.error);
      C.toast(`Added “${res.book.title}”.`);
      C.go(`/read?book=${encodeURIComponent(res.book.id)}`);
    } catch (err) { msg.textContent = (err && err.message) || 'That file could not be read. It may be damaged or protected.'; e.target.value = ''; }
  };
  C.view.querySelectorAll('[data-ren]').forEach((b) => {
    b.onclick = async () => {
      const t = prompt('A new title for this book:', b.dataset.title);
      if (t === null || !t.trim() || t.trim() === b.dataset.title) return;
      const res = await C.api(`/api/books/${encodeURIComponent(b.dataset.ren)}/title`, { title: t.trim() }, 'PUT');
      if (res.ok === false) C.toast(res.error); else renderBooks();
    };
  });
  C.view.querySelectorAll('[data-del]').forEach((b) => {
    b.onclick = async () => {
      if (!confirm(`Delete “${b.dataset.title}” from the shelf? Your saved words stay.`)) return;
      const res = await C.api(`/api/books/${encodeURIComponent(b.dataset.del)}`, undefined, 'DELETE');
      if (res.ok === false) C.toast(res.error); else renderBooks();
    };
  });
}

async function renderBook(id) {
  const { esc, num } = C;
  C.view.innerHTML = '<p class="loading">Opening the book…</p>';
  const r = await C.api(`/api/books/${encodeURIComponent(id)}`);
  if (r.ok === false || !r.book) { C.view.innerHTML = `<div class="panel"><p>${esc(r.error || 'That book is not on the shelf.')}</p><a class="btn" href="/read" data-link>Back to the shelf</a></div>`; return; }
  const b = r.book, text = String(r.text || ''), lang = String(b.lang);
  if (b.lookup && !hasLookup(lang)) LOOKUP = [...LOOKUP, lang];
  if (b.kind === 'poem' && Array.isArray(r.lines)) return renderPoem(id, r);
  const pages = paginate(text);
  // The saved position is the end of the page last open (so "% read" counts that page, on the shelf and here);
  // the book opens on the page that ends there. (An older position, a page's start, opens that page too.)
  let i = 0, drawn = 0, saved = num(b.pos);
  while (i < pages.length - 1 && pages[i][1] < saved) i++;
  // search in this book: what was asked, every place found, the one gone to (marked on its page), the list shown or not
  const find = { q: '', at: [], end: [], more: false, len: 0, on: -1, list: false, folded: null };
  const pageOf = (off) => { let lo = 0, hi = pages.length - 1; while (lo < hi) { const m = (lo + hi + 1) >> 1; if (pages[m][0] <= off) lo = m; else hi = m - 1; } return lo; };
  const findHtml = () => {
    const n = find.at.length, all = find.more ? `${num(MAX_HITS)} or more` : num(n);
    const count = !find.q.trim() ? '' : !n ? 'Not in this book.' : find.on >= 0 ? `${num(find.on + 1)} of ${all}` : `${all} ${n === 1 ? 'place' : 'places'}`;
    const list = find.list && n ? `<ol class="rd-hits" aria-label="Places found">${find.at.slice(0, LIST_HITS).map((o, k) => {
      const c = around(text, o, find.end[k] - o);
      return `<li><button type="button" class="rd-hit${k === find.on ? ' on' : ''}" data-hit="${k}"><span class="dim small num">Page ${num(pageOf(o) + 1)}</span>
        <span lang="${esc(lang)}">${esc(c.pre)}<mark>${esc(c.hit)}</mark>${esc(c.post)}</span></button></li>`;
    }).join('')}</ol>
      ${n > LIST_HITS ? `<p class="dim small" style="margin:6px 0 0">The first ${num(LIST_HITS)} are listed; Next and Previous go through all of them.</p>` : ''}` : '';
    return `<span class="dim small num" id="rd-count" role="status">${esc(count)}</span>
      ${n && !find.list ? ' <button type="button" class="linkish small" id="rd-list">Show the list</button>' : ''}${list}`;
  };
  function bindFind() {
    C.view.querySelectorAll('[data-hit]').forEach((x) => { x.onclick = () => goHit(Number(x.dataset.hit), false); });
    const l = $('#rd-list'); if (l) l.onclick = () => { find.list = true; drawFind(); };
  }
  const drawFind = () => {
    const el = $('#rd-found'); if (!el) return;
    el.innerHTML = findHtml(); bindFind();
    const on = !!find.at.length; const p = $('#rd-fprev'), n = $('#rd-fnext');
    if (p) p.disabled = !on; if (n) n.disabled = !on;
  };
  const search = (q) => {
    find.q = q; find.on = -1; find.list = true;
    if (!find.folded && q.trim()) find.folded = foldBook(text);
    Object.assign(find, q.trim() ? findIn(find.folded, q) : { at: [], end: [], more: false, len: 0 });
    drawFind();
  };
  const goHit = async (k, keepFocus) => {
    if (!find.at.length) return;
    find.on = (k + find.at.length) % find.at.length; find.list = false;
    i = pageOf(find.at[find.on]);
    await draw();
    const m = $('#rd-hit'); if (m) m.scrollIntoView({ block: 'center' });
    if (keepFocus) { const q = $('#rd-q'); if (q) { q.focus(); q.setSelectionRange(q.value.length, q.value.length); } }
    else if (m) {                                  // from the list: the keys go on in the text, from the word found
      const w = m.closest('.w') || m.querySelector('.w') || [...$('#rd').querySelectorAll('.w')].find((x) => num(x.dataset.o) >= find.at[find.on]);
      if (w) { $('#rd').querySelectorAll('.w[tabindex]').forEach((x) => x.removeAttribute('tabindex')); w.setAttribute('tabindex', '0'); w.focus({ preventScroll: true }); }
    }
  };
  const step = (d, keepFocus) => {
    if (!find.at.length) return;
    if (find.on >= 0) return goHit(find.on + d, keepFocus);
    const from = pages[i][0];                     // nothing gone to yet: the first place from this page on (or before it)
    const k = d > 0 ? find.at.findIndex((o) => o >= from) : find.at.findLastIndex((o) => o < from);
    return goHit(k < 0 ? (d > 0 ? 0 : find.at.length - 1) : k, keepFocus);
  };
  const draw = async () => {
    const mine = ++drawn; const [s, e] = pages[i];
    const toks = await tokens(text.slice(s, e), lang);
    if (mine !== drawn) return;
    closeCard();
    const hl = find.on >= 0 ? [find.at[find.on], find.end[find.on]] : null;
    C.view.innerHTML = `<div class="readtop"><a href="/read" data-link class="btn quiet">Shelf</a><b class="grow rt-title">${esc(b.title)}</b><span class="tag">${esc(b.language)}</span></div>
      <div class="rd-wrap"><div class="rd-main">
      <div class="rd-tools">${sizeHtml()}
        <form class="rd-find" role="search" id="rd-find"><input type="text" enterkeyhint="search" id="rd-q" value="${esc(find.q)}" autocomplete="off" spellcheck="false" maxlength="80"
          placeholder="Search this book" aria-label="Search this book" lang="${esc(lang)}">
          <button type="button" class="btn quiet" id="rd-fprev" ${find.at.length ? '' : 'disabled'}>Previous</button><button type="submit" class="btn" id="rd-fnext" ${find.at.length ? '' : 'disabled'}>Next</button></form></div>
      <div class="rd-found" id="rd-found">${findHtml()}</div>
      <article class="page" lang="${esc(lang)}" id="rd">${pageHtml(toks, s, hl)}</article>
      <div class="pager"><button class="btn" id="rd-prev" ${i ? '' : 'disabled'}>Previous</button>
        <span class="dim small num grow" style="text-align:center" id="rd-at">Page ${i + 1} of ${pages.length} · ${readPct(e, num(b.chars) || text.length)}% read</span>
        <button class="btn primary" id="rd-next" ${i < pages.length - 1 ? '' : 'disabled'}>Next</button></div>
      ${i === pages.length - 1 ? creditHtml(b) : ''}
      <p class="dim small" style="text-align:center">${hasLookup(lang) ? 'Tap any word for its meaning.' : `Tap any word to hear it. ${esc(noLookupNote(lang))}`} ${esc(keysHint(hasLookup(lang)))}</p></div>
      <div class="rd-side"><p class="rd-hint dim small">${hasLookup(lang) ? 'Tap a word on the page: its meaning, its grammar and a way to save it appear here, beside the text.' : 'Tap a word on the page to hear it.'}</p>
        <aside id="lk" class="lookup" aria-live="polite" hidden></aside></div></div>
      <div id="rd-pad" aria-hidden="true"></div>`;
    if (saved !== e) { saved = e; C.api(`/api/books/${encodeURIComponent(id)}/pos`, { pos: e }, 'PUT'); }
    $('#rd-prev').onclick = () => turn(-1);
    $('#rd-next').onclick = () => turn(1);
    bindWords($('#rd'), text, lang);
    bindSize();
    bindFind();
    let t = null; const q = $('#rd-q');
    const now = () => { clearTimeout(t); if (find.q !== q.value) search(q.value); };
    q.oninput = () => { clearTimeout(t); t = setTimeout(() => search(q.value), 160); };
    q.onkeydown = (ev) => {
      if (ev.key === 'Escape' && q.value) {
        ev.preventDefault(); ev.stopPropagation(); q.value = ''; now();
        draw().then(() => { const b = $('#rd-q'); if (b) b.focus(); });
      }
      else if (ev.key === 'Enter' && ev.shiftKey) { ev.preventDefault(); now(); step(-1, true); }
    };
    $('#rd-find').onsubmit = (ev) => { ev.preventDefault(); now(); step(1, document.activeElement === q); };
    $('#rd-fprev').onclick = () => { now(); step(-1, false); };
  };
  const turn = (d) => {
    const n = Math.max(0, Math.min(pages.length - 1, i + d)); if (n === i) return;
    i = n; draw(); window.scrollTo(0, 0);
  };
  C.setKeys((ev) => {
    if (ev.target && ev.target.closest && ev.target.closest('input,textarea,select')) return;
    if (ev.key === 'ArrowRight') turn(1); else if (ev.key === 'ArrowLeft') turn(-1); else if (ev.key === 'Escape') closeCard();
  });
  await draw();
}

let dictLang = '', dictDir = 'from', dictQ = '';      // dictLang: the language studied (studyLang) until one is chosen here
const DICT_HINT = { es: 'Busca una palabra: casas, dímelo, cúrale…', fr: 'Cherche un mot : chevaux, l’homme, dit-il…',
  zh: 'Characters or pinyin: 学习, xuéxí, xue2xi2, xuexi…', ja: 'Kanji, kana or rōmaji: 食べました, たべる, taberu…',
  ko: '단어 검색: 먹었어요, 학교에서… or romanised: hakgyo' };
const DICT_ABOUT = { es: 'About 85,000 Spanish words with their forms, plus your own entries. ',
  fr: 'About 85,000 French words and 330,000 of their forms (English Wiktionary, CC BY-SA 4.0), plus your own entries. ',
  zh: 'About 125,000 CC-CEDICT entries, simplified and traditional, plus your own entries. ',
  ja: 'About 210,000 JMdict entries with their conjugations, plus your own entries. ',
  ko: 'About 32,000 Korean words and 320,000 conjugated forms (English Wiktionary, CC BY-SA 4.0), plus your own entries. Particles and endings are taken off for you. ' };
function renderDict() {
  const { esc } = C;
  if (!hasLookup(dictLang)) dictLang = studyLang();
  const name = LANG_NAME[dictLang] || dictLang;
  C.view.innerHTML = `${tabs('dict')}
    <section class="panel"><div class="row" style="margin-bottom:10px">${langPicker('d-lang', dictLang)}<div class="tabs seg" style="margin:0">
      <button data-dir="from" class="${dictDir === 'from' ? 'on' : ''}">${esc(name)} → English</button><button data-dir="en" class="${dictDir === 'en' ? 'on' : ''}">English → ${esc(name)}</button></div></div>
      <input type="text" id="dq" value="${esc(dictQ)}" autocomplete="off" autocapitalize="off" spellcheck="false" aria-label="Search the dictionary"
        placeholder="${dictDir === 'from' ? (DICT_HINT[dictLang] || 'Search a word') : 'Search the English meanings: house, to heal…'}">
      ${dictDir === 'from' ? '<p class="dim tiny" style="margin:6px 0 0">A word, or a whole sentence: a sentence is shown word by word.</p>' : ''}
      <div id="dr" class="dres"></div>
      <p class="dim tiny" id="d-credit" style="margin:10px 0 0">${esc(DICT_ABOUT[dictLang] || '')}</p></section>
    <section class="panel"><h2>Add your own entry</h2><p class="dim small">For a word the dictionary lacks, or a meaning you prefer. Yours is shown first.</p>
      <form class="row" id="da"><input type="text" id="da-w" maxlength="40" placeholder="${esc(name)} word" autocomplete="off" style="flex:1 1 140px;width:auto">
      <input type="text" id="da-m" maxlength="200" placeholder="English meaning" autocomplete="off" style="flex:2 1 200px;width:auto"><button class="btn primary" type="submit">Add</button></form></section>`;
  bindTabs();
  const lp = $('#d-lang'); if (lp) lp.onchange = () => { dictLang = lp.value; dictQ = ''; renderDict(); };
  C.view.querySelectorAll('[data-dir]').forEach((b) => { b.onclick = () => { dictDir = b.dataset.dir; renderDict(); }; });
  let t = null, seq = 0;
  const credit = $('#d-credit'), base = credit.textContent;
  const run = async () => {
    const q = dictQ.trim(); const mine = ++seq;
    if (!q) { $('#dr').innerHTML = ''; return; }
    const r = await C.api(`/api/dict/search?lang=${encodeURIComponent(dictLang)}&q=${encodeURIComponent(q)}&dir=${dictDir}`);
    if (mine !== seq || !$('#dr')) return;
    if (r.ok === false) { $('#dr').innerHTML = `<p class="dim">${esc(r.error)}</p>`; return; }
    credit.textContent = base + (r.credit || '');
    $('#dr').innerHTML = r.results.length ? `<ul class="list">${r.results.map((x) => `<li><button class="dict-row" data-w="${esc(x.w)}"><b lang="${esc(dictLang)}">${esc(x.w)}</b>${x.read ? ` <span lang="${esc(dictLang)}">${esc(x.read)}</span>` : ''}${x.rom ? ` <span class="dim small">${esc(x.rom)}</span>` : ''}
      ${x.src === 'mine' ? '<span class="tag on">yours</span>' : ''}<span class="dim">${esc(String(x.en).slice(0, 160))}</span></button></li>`).join('')}</ul>`
      : '<p class="dim" style="margin:10px 0 0">No match. You can add it as your own entry below.</p>';
    // a sentence: its words one by one under whatever the search found (never called a translation: there is no translator here)
    const many = q.split(/\s+/).length > 1 || /[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]/.test(q);
    if (dictDir === 'en') {
      if (!r.results.length && q.split(/\s+/).length > 3) $('#dr').innerHTML = `<p class="dim" style="margin:10px 0 0">Nereid has no translator, so it cannot put an English sentence into ${esc(name)}. Search one English word at a time.</p>`;
    } else if (many) {
      const sv = await C.api(`/api/dict/sentence?lang=${encodeURIComponent(dictLang)}&q=${encodeURIComponent(q)}`);
      if (mine !== seq || !$('#dr')) return;
      if (sv.ok !== false && (sv.words || []).length) {
        if (!r.results.length) $('#dr').innerHTML = '';
        $('#dr').insertAdjacentHTML('beforeend', `<h3 class="dict-sent-h">Word by word</h3>
          <p class="dim small">Not a translation: each word with its first meaning, whatever the sentence. Press a word for its other meanings.</p>
          <ol class="list dict-sent">${sv.words.map((x) => `<li><button class="dict-row" data-w="${esc(x.t)}"><b lang="${esc(dictLang)}">${esc(x.t)}</b>${x.lemma && x.lemma.toLowerCase() !== x.t.toLowerCase() ? ` <span class="dim" lang="${esc(dictLang)}">${esc(x.lemma)}</span>` : ''}${x.rom ? ` <i class="dim">${esc(x.rom)}</i>` : ''}
            <span class="dim">${x.found ? esc(x.en) : 'not in the dictionary'}</span>${x.gram ? `<span class="dim small dict-gram">${esc(x.gram)}</span>` : ''}</button></li>`).join('')}</ol>
          ${sv.more ? '<p class="dim small">Only the first words are shown: search a shorter piece.</p>' : ''}`);
      }
    }
    $('#dr').querySelectorAll('[data-w]').forEach((b) => { b.onclick = () => showCard(b.dataset.w, dictLang); });
  };
  const inp = $('#dq');
  inp.oninput = () => { dictQ = inp.value; clearTimeout(t); t = setTimeout(run, 180); };
  inp.focus(); run();
  $('#da').onsubmit = async (e) => {
    e.preventDefault();
    const r = await C.api('/api/dict/entry', { lang: dictLang, word: $('#da-w').value, meaning: $('#da-m').value });
    if (r.ok === false) { C.toast(r.error); return; }
    cache.clear(); C.toast(`Added “${r.word}”.`); dictDir = 'from'; dictQ = r.word; renderDict();
  };
  C.setKeys((ev) => { if (ev.key === 'Escape') closeCard(); });
}

let wordsLang = '';          // the language studied (studyLang) until one is chosen here
async function renderWords() {
  const { esc, num } = C;
  if (!hasLookup(wordsLang)) wordsLang = studyLang();
  C.view.innerHTML = `${tabs('words')}<p class="loading">Gathering your words…</p>`;
  bindTabs();
  const r = await C.api(`/api/words?lang=${encodeURIComponent(wordsLang)}`);
  if (r.ok === false) { C.view.insertAdjacentHTML('beforeend', `<div class="panel">${esc(r.error)}</div>`); return; }
  const n = r.words.length, name = LANG_NAME[wordsLang] || wordsLang, canHear = !!voiceFor(wordsLang);
  C.view.innerHTML = `${tabs('words')}
    <section class="panel"><div class="row"><div class="grow" style="flex:1 1 260px"><div class="row"><h2>My words (${esc(name)})</h2>${langPicker('w-lang', wordsLang)}</div>
      <p class="dim small" style="margin:2px 0 0">${num(n)} saved. They are a course of their own: reviewed on the same schedule as everything else. A new word is met by choosing its meaning; once it holds, you type it from the English, or into the sentence you found it in.</p></div>
      ${n ? (r.enrolled ? `<a class="btn primary" href="/study?course=${encodeURIComponent(r.course)}" data-link>Study my words</a>`
    : '<button class="btn primary" id="mw-enrol">Add to my studies</button>') : ''}</div>
      ${n ? `<div class="row mw-copy"><button type="button" class="btn" id="mw-file">Save a copy as a text file</button>
        <p class="dim small grow" style="margin:0">A copy, made on this device: one word a line, with its meaning, the sentence you saved it from${ROM.has(wordsLang) ? ', its romanisation' : ''} and the day, separated by tabs, under three lines starting with # that name the columns (a spreadsheet or a flashcard app can open it). Your words stay here in the app.</p></div>` : ''}</section>
    <section class="panel">${n ? `<ul class="list">${r.words.map((w) => `<li class="row"><div class="grow"><b lang="${esc(wordsLang)}">${esc(w.word)}</b>${w.rom ? ` <i class="dim">${esc(w.rom)}</i>` : ''}
        <span class="tag ${w.state === 'mastered' ? 'good' : ''}">${esc(w.state)}${w.state !== 'new' ? ` ${num(w.strength)}%` : ''}</span>
        <div>${esc(w.l1)}</div>${w.ctx ? `<div class="dim small" lang="${esc(wordsLang)}">“${esc(w.ctx)}”</div>` : ''}</div>
        <button class="say tiny" data-say="${esc(w.word)}" aria-label="Hear ${esc(w.word)}" ${canHear ? '' : `disabled title="${esc(speechNote(wordsLang))}"`}>${C.ICON.sound}</button>
        <button class="btn quiet" data-del="${esc(w.word)}">Delete</button></li>`).join('')}</ul>`
    : '<p class="dim" style="margin:0">No saved words yet. Tap a word while reading, or look one up in the dictionary, and choose “Save word”.</p>'}
    ${n && !canHear ? `<p class="dim small" style="margin:10px 0 0">${esc(speechNote(wordsLang))}</p>` : ''}</section>`;
  bindTabs();
  const lp = $('#w-lang'); if (lp) lp.onchange = () => { wordsLang = lp.value; renderWords(); };
  const fl = $('#mw-file');
  if (fl) fl.onclick = () => {
    const d = new Date(); const p = (x) => String(x).padStart(2, '0');
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([wordsFile(r.words)], { type: 'text/plain;charset=utf-8' }));
    a.download = `my-words-${String(wordsLang).replace(/[^a-z]/g, '')}-${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}.txt`;
    a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    C.toast(`A copy of ${num(n)} ${n === 1 ? 'word' : 'words'} was saved to your downloads. The words stay in the app.`);
  };
  const en = $('#mw-enrol');
  if (en) en.onclick = async () => { const res = await C.api('/api/enroll', { course: r.course, on: true }); if (res.ok === false) C.toast(res.error); else { C.toast(`My words (${name}) is now one of your courses.`); renderWords(); } };
  C.view.querySelectorAll('[data-say]').forEach((b) => { b.onclick = () => speak(b.dataset.say, wordsLang); });
  C.view.querySelectorAll('[data-del]').forEach((b) => {
    b.onclick = async () => {
      if (!confirm(`Delete “${b.dataset.del}” from My words? Its card and its progress go with it; saved again later, it starts fresh.`)) return;
      const res = await C.api(`/api/words?lang=${encodeURIComponent(wordsLang)}&w=${encodeURIComponent(b.dataset.del)}`, undefined, 'DELETE');
      if (res.ok === false) C.toast(res.error); else { cache.clear(); renderWords(); }
    };
  });
}

/** Route /read: ?book=<id> opens a book, ?tab=dict|words, else the shelf. */
export async function renderRead(params, ctx) {
  C = ctx; card = null; knownRun++;
  await loadLangs();
  const book = params && params.get('book');
  if (book) return renderBook(book);
  const tab = params && params.get('tab');
  if (tab === 'dict') return renderDict();
  if (tab === 'words') return renderWords();
  return renderBooks();
}
