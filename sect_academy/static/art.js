// The app's icons: one set of plain line icons, drawn inline (nothing is fetched).
// The only pictures the app ships are the picture lessons' (static/art/pic_<id>.webp, placed by pictures.js).
// Nothing in this file takes untrusted text.

/* ---------------- icons (one visual language for the whole app) ---------------- */
const I = (d, extra = '') => `<svg class="ico" viewBox="0 0 24 24" aria-hidden="true" ${extra}>${d}</svg>`;
export const ICON = {
  home: I('<path d="M3 10.5 12 4l9 6.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M6 10.5V20h12v-9.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>'),
  tests: I('<rect x="5" y="4" width="14" height="17" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><path d="m8.5 10 1.5 1.5 3-3M8.500 16h7M14.500 10.500h1" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'),
  study: I('<path d="M4 5.5c2.5-1 5.5-1 8 .5 2.5-1.5 5.5-1.5 8-.5v13c-2.5-1-5.5-1-8 .5-2.5-1.5-5.5-1.5-8-.5z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><path d="M12 6v13" stroke="currentColor" stroke-width="2"/>'),
  library: I('<rect x="4" y="4" width="4.5" height="16" rx="1.2" fill="none" stroke="currentColor" stroke-width="2"/><rect x="10" y="4" width="4.5" height="16" rx="1.2" fill="none" stroke="currentColor" stroke-width="2"/><path d="m16.5 7 3.3-1 3 11.5-3.3 1z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" transform="translate(-2 1)"/>'),
  read: I('<path d="M3 5.5h6a3 3 0 0 1 3 3V20a2.5 2.5 0 0 0-2.5-2.5H3z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><path d="M21 5.5h-6a3 3 0 0 0-3 3V20a2.5 2.5 0 0 1 2.5-2.5H21z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>'),
  progress: I('<path d="M4 20V11M10 20V5M16 20v-7M22 20H2" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>'),
  lock: I('<rect x="5" y="10.500" width="14" height="10" rx="2.500" fill="currentColor"/><path d="M8 10.500V8a4 4 0 0 1 8 0v2.500" fill="none" stroke="currentColor" stroke-width="2"/>'),
  check: I('<path d="m5 12.500 4.500 4.500L19 7.500" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>'),
  sound: I('<path d="M4 9.500v5h3.500L12 18V6L7.500 9.500z" fill="currentColor"/><path d="M15 9a4 4 0 0 1 0 6M17.500 6.500a7.500 7.500 0 0 1 0 11" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>'),
};
