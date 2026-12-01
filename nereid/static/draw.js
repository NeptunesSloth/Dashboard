// Everything the app draws itself, inline (nothing is fetched): the icons, the mark, a course's ring,
// the week's seven pebbles (moons by night) and the two Home pictures, a still life by day and Neptune by night.
// The only pictures the app ships as files are the picture lessons' (static/art/pic_<id>.webp, placed by pictures.js).
// The two Home pictures here are stand-ins the owner may replace with paintings (static/art/home_day.webp and
// home_night.webp: main.js uses a painted one when the server says it is there, else the drawing below).
// Colours come from the tokens in main.css (classes below), except inside the two paintings.
// Text that reaches this file (a course's mark, a label) is escaped here; numbers are forced to numbers.

const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
const num = (v) => { const n = Number(v); return Number.isFinite(n) ? n : 0; };
const f1 = (v) => (Math.round(v * 10) / 10).toString();

/* ---------------- icons: one drawn set, a soft fill under a round line ---------------- */
const I = (d, extra = '') => `<svg class="ico" viewBox="0 0 24 24" aria-hidden="true" ${extra}>${d}</svg>`;
const L = 'fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"';
const S = 'fill="currentColor" opacity=".22"';
export const ICON = {
  home: I(`<path d="M4 11.5 12 4.5l8 7V19a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 19z" ${S}/><path d="M3 12 12 4l9 8M5.5 10.5V19a1 1 0 0 0 1 1H10v-5h4v5h3.5a1 1 0 0 0 1-1v-8.5" ${L}/>`),
  study: I(`<rect x="7" y="4" width="13" height="16" rx="3" ${S}/><rect x="4" y="6" width="13" height="15" rx="3" ${L} transform="rotate(-8 10 13)"/><path d="M9.5 3.5H18a3 3 0 0 1 3 3V17" ${L}/>`),
  read: I(`<path d="M12 6.5C9.5 4.8 6.5 4.5 3.5 5v13c3-.5 6-.2 8.5 1.5z" ${S}/><path d="M12 6.5C9.5 4.8 6.5 4.5 3.5 5v13c3-.5 6-.2 8.5 1.5 2.5-1.7 5.5-2 8.5-1.5V5c-3-.5-6-.2-8.5 1.5zM12 6.5v13" ${L}/>`),
  library: I(`<rect x="4" y="4" width="4.5" height="16" rx="1.5" ${S}/><path d="M4 5.5A1.5 1.5 0 0 1 5.5 4H7a1.5 1.5 0 0 1 1.5 1.5V20H4zM8.5 8.5A1.5 1.5 0 0 1 10 7h1.5A1.5 1.5 0 0 1 13 8.5V20H8.5zM14.2 7.6l3-.8 3.3 12.4-3 .8z" ${L}/>`),
  tests: I(`<rect x="5" y="5" width="14" height="16" rx="3" ${S}/><rect x="5" y="5" width="14" height="16" rx="3" ${L}/><path d="M9 4.5A1.5 1.5 0 0 1 10.5 3h3A1.5 1.5 0 0 1 15 4.5V7H9zM8.8 13.8l2.2 2.2 4.3-4.6" ${L}/>`),
  progress: I(`<rect x="15" y="4.5" width="5" height="15.5" rx="2" ${S}/><path d="M4 20v-6.5A1.5 1.5 0 0 1 5.5 12h1A1.5 1.5 0 0 1 8 13.5V20M9.8 20V9.5A1.5 1.5 0 0 1 11.3 8h1a1.5 1.5 0 0 1 1.5 1.5V20M15.5 20V6A1.5 1.5 0 0 1 17 4.5h1A1.5 1.5 0 0 1 19.5 6v14M3 20h18" ${L}/>`),
  lock: I('<rect x="5" y="10.5" width="14" height="10" rx="3" fill="currentColor"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>'),
  check: I('<path d="M5 12.8l4.6 4.6L19.5 7" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>'),
  cross: I('<path d="M6.5 6.5l11 11M17.5 6.5l-11 11" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round"/>'),
  help: I(`<circle cx="12" cy="12" r="8.5" ${S}/><circle cx="12" cy="12" r="8.5" ${L}/><path d="M9.6 9.6a2.5 2.5 0 1 1 3.4 2.3c-.6.3-1 .8-1 1.5v.4" ${L}/><circle cx="12" cy="17" r="1.2" fill="currentColor"/>`),
  sound: I('<path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" fill="currentColor"/><path d="M15.5 9a4.5 4.5 0 0 1 0 6M18 6.5a8 8 0 0 1 0 11" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>'),
};

/* ---------------- the mark: a sloth hanging from a line. A mark only: it has no moods and says nothing. ---------------- */
export const MARK = `<svg class="mark" viewBox="0 0 46 30" aria-hidden="true">
  <path class="m-line" d="M1.5 8.6C14 3.2 32 3.2 44.5 8.6" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
  <path d="M16.4 16.2C14.6 13 14 9.6 14.8 5.2M30.6 16C32.2 12.8 32.6 9.4 31.6 5.1" fill="none" stroke="currentColor" stroke-width="3.1" stroke-linecap="round"/>
  <path class="m-far" d="M20.4 16.4C19.6 13.6 19.6 10.4 20.6 6.4M27 16.4C27.8 13.6 27.8 10.4 26.8 6.4" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"/>
  <path d="M14.6 14.4C17.6 16.6 29.8 16.6 32.4 14.2 34.6 20.8 29.2 26.2 23.2 26.2 17.4 26.2 12.8 21 14.6 14.4Z" fill="currentColor"/>
  <circle cx="12" cy="19.2" r="5.1" fill="currentColor"/>
  <path class="m-cut" d="M9 17.9l2.3 1.1M15.1 17.9l-2.3 1.1" fill="none" stroke-width="1.5" stroke-linecap="round"/>
  <circle class="m-dot" cx="12" cy="20.9" r=".85"/></svg>`;

/* ---------------- a course's ring: what is learned (outer arc) and what is mastered (inner arc) ---------------- */
// glyph: the course's mark in the middle (あ, ñ, A+). The arcs are drawn from 12 o'clock; anything above nothing shows at least a dot.
export function ring(seen, mastered, total, { glyph = '', lang = '', label = true } = {}) {
  const t = Math.max(num(total), 1);
  const arc = (r, share, cls) => {
    const c = 2 * Math.PI * r; const k = share <= 0 ? 0 : Math.max(.012, Math.min(1, share));
    return `<circle class="rg-t" cx="50" cy="50" r="${r}"/>${k ? `<circle class="${cls}" cx="50" cy="50" r="${r}" stroke-dasharray="${f1(c * k)} ${f1(c)}" transform="rotate(-90 50 50)"/>` : ''}`;
  };
  const g = String(glyph || '');
  const aria = label ? `role="img" aria-label="${num(seen)} of ${num(total)} learned, ${num(mastered)} mastered"` : 'aria-hidden="true"';
  return `<svg class="ring" viewBox="0 0 100 100" ${aria}>${arc(42, num(seen) / t, 'rg-a')}${arc(29.5, num(mastered) / t, 'rg-b')}${g ? `<text x="50" y="51" text-anchor="middle" dominant-baseline="central" class="rg-g${g.length > 1 ? ' two' : ''}"${lang ? ` lang="${esc(lang)}"` : ''}>${esc(g)}</text>` : ''}</svg>`;
}

/* ---------------- the week: seven pebbles by day, seven moons by night; today's stays open until it is studied ---------------- */
// states: 'done' (studied), 'missed' (a past day with no study), 'open' (today, not yet), 'future'. Each state has its own
// shape, so the row reads without colour. Both drawings are in the markup; the stylesheet shows the one for the palette.
const PEBBLE = ['M12 3.2c5 0 8.8 3.3 8.8 8.3 0 5.2-3.6 9.3-8.9 9.3-5 0-8.7-3.8-8.7-8.9 0-5 3.7-8.7 8.8-8.7z',
  'M12.3 3c4.9.2 8.4 3.9 8.5 8.7.1 5.1-3.9 9.1-8.8 9.1-5.2 0-8.8-3.6-8.8-8.6C3.2 6.9 7.2 2.8 12.3 3z',
  'M11.7 3.4c5-.3 9 3.2 9.1 8.2.1 5.2-3.5 9.2-8.6 9.2-5.1.1-9-3.5-9-8.7 0-4.8 3.7-8.5 8.5-8.7z'];
function weekMark(state, i) {
  const p = PEBBLE[i % PEBBLE.length];
  if (state === 'done') {
    return `<svg class="wk" viewBox="0 0 24 24" aria-hidden="true"><g class="by-day"><path class="pb" d="${p}"/><path class="pb-lo" d="M3.6 13.6c1.2 4.2 4.4 7.2 8.4 7.2s7.6-3 8.6-7.4c-2 3.2-5 4.8-8.6 4.8s-6.6-1.6-8.4-4.6z"/><ellipse class="pb-hi" cx="9" cy="7.8" rx="3.6" ry="1.9" transform="rotate(-28 9 7.8)"/></g>
      <g class="by-night"><circle class="mn" cx="12" cy="12" r="8.6"/><path class="mn-lo" d="M18.1 5.9A8.6 8.6 0 0 1 5.9 18.1 10.6 10.6 0 0 0 18.1 5.9Z"/><circle class="mn-c" cx="9" cy="9.3" r="1.7"/><circle class="mn-c" cx="13.6" cy="14.2" r="1.2"/><circle class="mn-c" cx="8.3" cy="14.6" r=".8"/></g></svg>`;
  }
  if (state === 'open') {
    return `<svg class="wk" viewBox="0 0 24 24" aria-hidden="true"><g class="by-day"><path class="pb-hole" d="${p}"/><path class="pb-rim" d="M4 9.6C5.2 6.2 8.2 4 12 4s6.8 2.2 8 5.6" /></g>
      <g class="by-night"><circle class="mn-ring" cx="12" cy="12" r="7.8"/></g></svg>`;
  }
  if (state === 'missed') {
    return `<svg class="wk" viewBox="0 0 24 24" aria-hidden="true"><g class="by-day"><ellipse class="pb-dent" cx="12" cy="12.5" rx="5" ry="4.2"/></g>
      <g class="by-night"><circle class="mn-new" cx="12" cy="12" r="5.2"/></g></svg>`;
  }
  return '<svg class="wk" viewBox="0 0 24 24" aria-hidden="true"><circle class="wk-dot" cx="12" cy="12" r="2"/></svg>';
}
const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
/** marks: seven booleans, Monday first (marked for the streak or not: studied, or nothing was scheduled); today: 0-6. */
export function week(marks, today) {
  const t = Math.max(0, Math.min(6, Math.round(num(today))));
  const st = DAYS.map((_, i) => (marks && marks[i] === true ? 'done' : i === t ? 'open' : i < t ? 'missed' : 'future'));
  const said = DAYS.filter((_, i) => st[i] === 'done');
  const aria = `This week: ${said.length ? `marked ${said.join(', ')}` : 'no day marked yet'}; today ${st[t] === 'done' ? 'is done' : 'is still open'}.`;
  return `<ol class="week" role="img" aria-label="${esc(aria)}">${DAYS.map((d, i) => `<li class="${st[i]}${i === t ? ' today' : ''}">${weekMark(st[i], i)}<span>${d[0]}</span></li>`).join('')}</ol>`;
}

/* ---------------- Home by day: a still life (a lamp-yellow sun, a plant, a cup, a stack of cards) ---------------- */
// glyph: what is written on the top card, the mark of the course that is first today.
export function stillLife(glyph = '', lang = '') {
  const g = String(glyph || '');
  return `<svg class="still" viewBox="0 0 330 300" aria-hidden="true">
  <defs><radialGradient id="sl1" cx=".35" cy=".3" r=".8"><stop offset="0" stop-color="#ffd772"/><stop offset="1" stop-color="#e59a22"/></radialGradient>
  <linearGradient id="sl2" x1="0" x2="1"><stop offset="0" stop-color="#3f9a8a"/><stop offset="1" stop-color="#1f5c53"/></linearGradient>
  <linearGradient id="sl3" x1="0" x2="1"><stop offset="0" stop-color="#7a4366"/><stop offset=".6" stop-color="#5b2f4b"/><stop offset="1" stop-color="#3f1e33"/></linearGradient>
  <linearGradient id="sl4" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fffaf0"/><stop offset="1" stop-color="#f1dcb9"/></linearGradient>
  <linearGradient id="sl5" x1="0" x2="1"><stop offset="0" stop-color="#fff6e6"/><stop offset="1" stop-color="#e6cda6"/></linearGradient>
  <radialGradient id="sl6"><stop offset="0" stop-color="#5a1c05" stop-opacity=".42"/><stop offset=".6" stop-color="#5a1c05" stop-opacity=".2"/><stop offset="1" stop-color="#5a1c05" stop-opacity="0"/></radialGradient></defs>
  <circle cx="212" cy="104" r="92" fill="url(#sl1)"/><ellipse cx="180" cy="62" rx="40" ry="22" fill="#fff" opacity=".22" transform="rotate(-30 180 62)"/>
  <ellipse cx="170" cy="272" rx="168" ry="26" fill="url(#sl6)"/>
  <path d="M236 150c-2-40 14-70 34-84 10 30 2 62-16 86z" fill="url(#sl2)"/><path d="M240 156c-26-22-36-52-30-80 24 12 40 40 40 76z" fill="#3f9a8a"/><path d="M250 158c10-26 34-40 60-40-4 26-24 44-52 46z" fill="#1f5c53"/>
  <path d="M206 160h92l-9 96a16 16 0 0 1-16 14h-42a16 16 0 0 1-16-14z" fill="url(#sl3)"/><rect x="198" y="148" width="108" height="26" rx="13" fill="#7a4366"/><rect x="206" y="152" width="60" height="7" rx="3.5" fill="#fff" opacity=".2"/>
  <g transform="rotate(-13 100 200)"><rect x="30" y="150" width="150" height="104" rx="18" fill="#e6cda6"/></g>
  <g transform="rotate(-5 100 200)"><rect x="28" y="140" width="150" height="104" rx="18" fill="#f3e1c0"/></g>
  <g transform="rotate(6 100 190)"><rect x="24" y="126" width="156" height="110" rx="20" fill="url(#sl4)"/>
    ${g ? `<text x="102" y="${g.length > 1 ? 199 : 204}" text-anchor="middle" class="still-g${g.length > 1 ? ' two' : ''}"${lang ? ` lang="${esc(lang)}"` : ''}>${esc(g)}</text>` : ''}
    <rect x="40" y="140" width="46" height="8" rx="4" fill="#3a2318" opacity=".16"/></g>
  <path d="M176 214h18a20 20 0 0 1 0 40h-12" fill="none" stroke="#e6cda6" stroke-width="12" stroke-linecap="round"/>
  <path d="M112 206h76v36a30 30 0 0 1-30 30h-16a30 30 0 0 1-30-30z" fill="url(#sl5)"/><ellipse cx="150" cy="206" rx="38" ry="9" fill="#5a2c14"/><ellipse cx="150" cy="204" rx="38" ry="9" fill="#fff6e6"/><ellipse cx="150" cy="206" rx="31" ry="6" fill="#8a4a22"/>
  <path d="M140 190c-8-10 8-16 0-28M160 192c-8-10 8-16 0-28" fill="none" stroke="#fff6e6" stroke-width="6" stroke-linecap="round" opacity=".75"/></svg>`;
}

/* ---------------- Home by night: Neptune, painted ----------------
   Bands are latitude circles on a tilted sphere, stroked wide and pushed about by noise; a few hundred short brush
   strokes follow them; the dark spot, thin cirrus, a soft terminator and the lit rim of the atmosphere go on top.
   The filters are costly, so the picture is painted ONCE into a canvas (through an SVG image) and the canvas is
   kept: nothing on the page can make the filters run again. */
function rng(seed) {
  let a = seed >>> 0;
  const next = () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const uni = (lo, hi) => lo + (hi - lo) * next();
  const gauss = (mu, sd) => mu + sd * Math.sqrt(-2 * Math.log(1 - next())) * Math.cos(2 * Math.PI * next());
  return { next, uni, gauss, pick: (list) => list[Math.floor(next() * list.length)] };
}
const BANDS = [[-90, [120, 170, 255]], [-74, [44, 78, 196]], [-62, [74, 122, 240]], [-50, [36, 66, 184]], [-38, [58, 104, 232]], [-26, [40, 76, 204]], [-14, [84, 138, 250]],
  [0, [50, 92, 222]], [12, [96, 150, 255]], [24, [58, 104, 232]], [38, [110, 160, 255]], [52, [60, 104, 226]], [66, [84, 130, 240]], [80, [54, 92, 208]], [90, [70, 110, 220]]];
function bandColour(lat) {
  for (let i = 0; i < BANDS.length - 1; i += 1) {
    const [a, ca] = BANDS[i]; const [b, cb] = BANDS[i + 1];
    if (lat >= a && lat <= b) { let k = (lat - a) / (b - a); k = k * k * (3 - 2 * k); return ca.map((v, j) => v + (cb[j] - v) * k); }
  }
  return BANDS[BANDS.length - 1][1];
}
const rad = (d) => d * Math.PI / 180;
// the visible part of a latitude circle on a sphere of radius R whose pole leans B degrees toward the viewer
function latPath(R, lat, B, t0 = 0, t1 = 360, step = 4) {
  const la = rad(lat), b = rad(B); const segs = []; let pts = [];
  for (let t = t0; t <= t1 + 1e-6; t += step) {
    const tr = rad(t);
    const x = Math.cos(la) * Math.cos(tr);
    const yu = Math.sin(la) * Math.cos(b) - Math.cos(la) * Math.sin(b) * Math.sin(tr);
    const z = Math.sin(la) * Math.sin(b) + Math.cos(la) * Math.cos(b) * Math.sin(tr);
    if (z > -0.02) pts.push(`${f1(x * R)} ${f1(-yu * R)}`);
    else { if (pts.length > 1) segs.push(pts); pts = []; }
  }
  if (pts.length > 1) segs.push(pts);
  return segs.map((s) => `M${s.join(' L')}`).join(' ');
}
function sphereXY(R, lat, lon, B) {
  const la = rad(lat), b = rad(B), tr = rad(lon);
  return [Math.cos(la) * Math.cos(tr) * R, -(Math.sin(la) * Math.cos(b) - Math.cos(la) * Math.sin(b) * Math.sin(tr)) * R];
}
function planetSvg(W, H, cx, cy, R) {
  const r = rng(4); const light = 215, tilt = -28, B = -18, mid = .34, k = .75, w = .45;
  const lx = Math.cos(rad(light)), ly = Math.sin(rad(light));
  const off = (xp) => Math.max(0, Math.min(1, (xp + k) / 1.75)).toFixed(3);
  const n = (v) => Math.round(v);
  const clamp = (v) => Math.max(0, Math.min(255, Math.round(v)));
  const o = [`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}"><defs>
<clipPath id="c"><circle cx="${cx}" cy="${cy}" r="${R}"/></clipPath>
<radialGradient id="body" gradientUnits="userSpaceOnUse" cx="${n(cx + lx * R * .5)}" cy="${n(cy + ly * R * .5)}" r="${n(R * 1.5)}"><stop offset="0" stop-color="#6ea4ff"/><stop offset=".3" stop-color="#4577ee"/><stop offset=".62" stop-color="#2c52cf"/><stop offset="1" stop-color="#1b2f8c"/></radialGradient>
<radialGradient id="night" gradientUnits="userSpaceOnUse" cx="${n(cx + lx * R * k)}" cy="${n(cy + ly * R * k)}" r="${n(R * 1.75)}"><stop offset="0" stop-color="#030620" stop-opacity="0"/><stop offset="${off(mid - w)}" stop-color="#030620" stop-opacity="0"/><stop offset="${off(mid - w * .45)}" stop-color="#050a2c" stop-opacity=".26"/><stop offset="${off(mid)}" stop-color="#040826" stop-opacity=".62"/><stop offset="${off(mid + w * .5)}" stop-color="#03061c" stop-opacity=".87"/><stop offset="${off(mid + w)}" stop-color="#02040f" stop-opacity=".965"/><stop offset="1" stop-color="#02040f" stop-opacity=".985"/></radialGradient>
<radialGradient id="limb" gradientUnits="userSpaceOnUse" cx="${cx}" cy="${cy}" r="${R}"><stop offset="0" stop-color="#061040" stop-opacity="0"/><stop offset=".78" stop-color="#061040" stop-opacity="0"/><stop offset=".93" stop-color="#061040" stop-opacity=".3"/><stop offset="1" stop-color="#040a30" stop-opacity=".66"/></radialGradient>
<radialGradient id="sheen" gradientUnits="userSpaceOnUse" cx="${n(cx + lx * R * .6)}" cy="${n(cy + ly * R * .6)}" r="${n(R * .78)}"><stop offset="0" stop-color="#e2efff" stop-opacity=".36"/><stop offset=".5" stop-color="#a9c9ff" stop-opacity=".12"/><stop offset="1" stop-color="#a9c9ff" stop-opacity="0"/></radialGradient>
<linearGradient id="rim" gradientUnits="userSpaceOnUse" x1="${n(cx + lx * R)}" y1="${n(cy + ly * R)}" x2="${n(cx - lx * R)}" y2="${n(cy - ly * R)}"><stop offset="0" stop-color="#d6e6ff"/><stop offset=".3" stop-color="#8fb6ff" stop-opacity=".75"/><stop offset=".58" stop-color="#5f8dff" stop-opacity=".28"/><stop offset="1" stop-color="#4a74f0" stop-opacity=".16"/></linearGradient>
<filter id="brush" x="-20%" y="-20%" width="140%" height="140%" color-interpolation-filters="sRGB"><feGaussianBlur stdDeviation="${f1(R * .012)}" result="b"/><feTurbulence type="fractalNoise" baseFrequency="${(2.2 / R).toFixed(5)} ${(8 / R).toFixed(5)}" numOctaves="3" seed="4" result="n"/><feDisplacementMap in="b" in2="n" scale="${n(R * .05)}" xChannelSelector="R" yChannelSelector="G"/></filter>
<filter id="dab" x="-20%" y="-20%" width="140%" height="140%" color-interpolation-filters="sRGB"><feGaussianBlur stdDeviation="${f1(R * .0042)}" result="b"/><feTurbulence type="fractalNoise" baseFrequency="${(5 / R).toFixed(5)} ${(16 / R).toFixed(5)}" numOctaves="2" seed="9" result="n"/><feDisplacementMap in="b" in2="n" scale="${n(R * .022)}" xChannelSelector="R" yChannelSelector="G"/></filter>
<filter id="streak" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB"><feTurbulence type="fractalNoise" baseFrequency="${(1.1 / R).toFixed(5)} ${(21 / R).toFixed(5)}" numOctaves="4" seed="13"/><feColorMatrix type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  2.6 0 0 0 -1.05"/></filter>
<filter id="grain" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB"><feTurbulence type="fractalNoise" baseFrequency=".62" numOctaves="2" seed="5"/><feColorMatrix type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .5 -.16"/></filter>
<filter id="b3"><feGaussianBlur stdDeviation="${f1(R * .005)}"/></filter><filter id="b8"><feGaussianBlur stdDeviation="${f1(R * .016)}"/></filter>
<filter id="halo" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="${f1(R * .03)}"/></filter></defs>`];
  o.push(`<circle cx="${cx}" cy="${cy}" r="${f1(R * 1.004)}" fill="none" stroke="url(#rim)" stroke-width="${f1(R * .055)}" filter="url(#halo)" opacity=".56"/>`);
  o.push(`<g clip-path="url(#c)"><circle cx="${cx}" cy="${cy}" r="${R}" fill="url(#body)"/><g transform="translate(${cx} ${cy}) rotate(${tilt})"><g filter="url(#brush)" fill="none">`);
  for (let lat = -85; lat <= 85; lat += 5) {
    const [cr, cg, cb] = bandColour(lat + r.uni(-2, 2)); const j = r.uni(-8, 8);
    const wd = R * rad(5) * 1.3 * Math.max(.4, Math.max(0, Math.cos(rad(lat - B))) ** .6);
    o.push(`<path d="${latPath(R, lat, B)}" stroke="rgb(${clamp(cr + j)},${clamp(cg + j)},${clamp(cb + j * .5)})" stroke-width="${f1(wd)}" stroke-opacity=".92"/>`);
  }
  o.push('</g><g filter="url(#dab)" fill="none" stroke-linecap="round">');
  for (let i = 0; i < 300; i += 1) {
    const la = Math.max(-84, Math.min(84, r.gauss(-6, 38)));
    const span = r.uni(14, 70) * (Math.abs(la) > 55 ? 1.5 : 1);
    const a0 = r.uni(-10, 190 - span * .5);
    let [cr, cg, cb] = bandColour(la); const t = r.next(); let m;
    if (t < .46) { m = r.uni(.12, .45); cr += (190 - cr) * m; cg += (220 - cg) * m; cb += (255 - cb) * m; }          // lighter: high cloud
    else if (t < .9) { m = r.uni(.15, .5); cr += (18 - cr) * m; cg += (34 - cg) * m; cb += (130 - cb) * m; }         // darker: deep ultramarine
    else { m = r.uni(.2, .4); cr += (60 - cr) * m; cg += (170 - cg) * m; cb += (230 - cb) * m; }                     // a touch of green-blue
    const wd = R * r.pick([.006, .009, .012, .018, .026, .034]); const op = r.uni(.22, .6);
    const d = latPath(R, la, B, a0, a0 + span, 3);
    if (d) o.push(`<path d="${d}" stroke="rgb(${clamp(cr)},${clamp(cg)},${clamp(cb)})" stroke-width="${f1(wd)}" opacity="${op.toFixed(2)}"/>`);
  }
  o.push(`</g><rect x="${-R}" y="${-R}" width="${2 * R}" height="${2 * R}" filter="url(#streak)" opacity=".16" style="mix-blend-mode:soft-light"/>`);
  const [sx, sy] = sphereXY(R, -22, 136, B); const [dx, dy] = sphereXY(R, -52, 118, B);
  o.push(`<g filter="url(#b8)"><ellipse cx="${n(sx)}" cy="${n(sy)}" rx="${n(R * .15)}" ry="${n(R * .064)}" fill="#16277c" opacity=".8"/><ellipse cx="${n(sx + R * .015)}" cy="${n(sy - R * .004)}" rx="${n(R * .09)}" ry="${n(R * .034)}" fill="#0e1a5c" opacity=".75"/></g>
<ellipse cx="${n(dx)}" cy="${n(dy)}" rx="${n(R * .045)}" ry="${n(R * .022)}" fill="#13226e" opacity=".72" filter="url(#b3)"/><g filter="url(#b3)" fill="none" stroke="#f1f7ff" stroke-linecap="round">`);
  for (const [la, a, b, wd, op] of [[-29.5, 122, 150, .01, .85], [-31.5, 128, 146, .006, .65], [-27.6, 140, 156, .005, .5], [-41, 96, 118, .007, .6], [-14, 150, 168, .006, .5], [-56, 108, 124, .006, .6],
    [24, 118, 150, .007, .5], [27, 132, 164, .005, .45], [-6, 100, 122, .005, .42], [46, 128, 152, .006, .4], [-68, 120, 150, .006, .42], [8, 140, 160, .004, .4], [-36, 150, 170, .005, .45]]) {
    const d = latPath(R, la, B, a, b, 2);
    if (d) o.push(`<path d="${d}" stroke-width="${f1(R * wd)}" opacity="${op}"/>`);
  }
  o.push(`</g></g><circle cx="${cx}" cy="${cy}" r="${R}" fill="url(#sheen)"/><circle cx="${cx}" cy="${cy}" r="${R}" fill="url(#night)"/><circle cx="${cx}" cy="${cy}" r="${R}" fill="url(#limb)"/>
<rect x="${cx - R}" y="${cy - R}" width="${2 * R}" height="${2 * R}" filter="url(#grain)" opacity=".5" style="mix-blend-mode:overlay"/>
<circle cx="${cx}" cy="${cy}" r="${f1(R * .995)}" fill="none" stroke="url(#rim)" stroke-width="${f1(R * .011)}" filter="url(#b3)" opacity=".9"/></g></svg>`);
  return o.join('');
}

// The canvas the planet is painted into: made once, then moved from page to page.
const SKY = { w: 700, h: 590, cx: 560, cy: 66, r: 440 };      // the planet's centre sits beyond the top right corner: it runs off the page
let sky = null;
export function neptune() {
  if (sky) return sky;
  sky = document.createElement('canvas');
  sky.className = 'neptune'; sky.setAttribute('aria-hidden', 'true');
  const scale = Math.min(2, Math.max(1, window.devicePixelRatio || 1));
  sky.width = SKY.w * scale; sky.height = SKY.h * scale;
  const img = new Image();
  img.onload = () => { const g = sky.getContext('2d'); if (g) g.drawImage(img, 0, 0, sky.width, sky.height); sky.classList.add('on'); };
  img.onerror = () => { /* no picture: the page is whole without it */ };
  img.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(planetSvg(SKY.w, SKY.h, SKY.cx, SKY.cy, SKY.r))}`;
  return sky;
}
