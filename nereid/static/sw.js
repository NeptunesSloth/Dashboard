// Service worker: keeps the app shell available offline.
// Network-first, so an updated server is picked up at once; the cache is only
// the fallback. API calls are never cached (they are your live progress).
const CACHE = 'nereid-shell-v28';      // a new name: activate drops every other cache, so an older shell is replaced
const SHELL = ['/', '/look.js', '/main.js', '/draw.js', '/reader.js', '/pictures.js', '/hands.js', '/handwriting.js', '/voices.js', '/listening.js', '/games.js', '/tests.js', '/learned.js', '/prompts.js', '/undo.js', '/tables.js', '/recall.js', '/contrast.js', '/langpractice.js', '/help.js', '/main.css', '/icon.svg', '/manifest.webmanifest'];
const PAGES = ['/', '/study', '/read', '/library', '/tests', '/trials', '/play', '/progress', '/help'];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== self.location.origin || url.pathname.startsWith('/api/')) return;
  const key = PAGES.includes(url.pathname) ? '/' : url.pathname;
  e.respondWith(fetch(e.request).then((res) => {
    if (res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(key, copy)); }
    return res;
  }).catch(() => caches.match(key)));
});
