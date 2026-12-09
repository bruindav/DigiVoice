// Versie: fix-10
// DigiVoice service worker: app-shell offline, netwerk-eerst voor de app zelf, cache-eerst voor de rest.
// Cachet nooit gebruikersdata (die staat in IndexedDB) en nooit andere domeinen.
'use strict';
const CACHE = 'digivoice-fix-10';
const SHELL = ['./', 'index.html', 'app.js', 'platform.js', 'styles.css', 'manifest.webmanifest',
  'help.html', 'privacy.html', 'disclaimer.html', 'info.css',
  'icons/icon-192.png', 'icons/icon-512.png', 'icons/icon-maskable-512.png', 'icons/apple-touch-icon.png', 'icons/logo-mark.png'];
const NETWORK_FIRST = /\/(index\.html|app\.js|platform\.js|styles\.css)?$/;

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)));   // geen skipWaiting: de app vraagt eerst "Vernieuwen"
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k.startsWith('digivoice-') && k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener('message', e => { if (e.data && e.data.type === 'SKIP_WAITING') self.skipWaiting(); });
self.addEventListener('fetch', e => {
  const req = e.request; const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== self.location.origin) return;
  if (req.mode === 'navigate' || NETWORK_FIRST.test(url.pathname)) {
    e.respondWith(fetch(req).then(res => {
      if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }
      return res;
    }).catch(() => caches.match(req, { ignoreSearch: true })
      .then(r => r || (req.mode === 'navigate' ? caches.match('index.html') : Response.error()))));
    return;
  }
  e.respondWith(caches.match(req, { ignoreSearch: true }).then(r => r || fetch(req).then(res => {
    if (res.ok && res.type === 'basic') { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }
    return res;
  })));
});
