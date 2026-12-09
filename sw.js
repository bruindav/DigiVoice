// Versie: fix-12
// DigiVoice service worker: app-shell offline, netwerk-eerst voor de app zelf, cache-eerst voor de rest.
// Cachet nooit gebruikersdata (die staat in IndexedDB) en nooit andere domeinen.
// fix-12: voegt COOP/COEP-headers toe aan alle eigen responses (coi-serviceworker-principe), zodat de app
// cross-origin-geïsoleerd is en WASM met meerdere threads kan rekenen. GitHub Pages kan die headers zelf niet zetten.
// COEP 'credentialless': het spraakmodel van Hugging Face (CORS) blijft downloadbaar.
'use strict';
const CACHE = 'digivoice-fix-12';
const VENDOR = 'digivoice-vendor-tjs4.3.2-ort1.31';   // grote bestanden (WASM): blijven bewaard over versies heen
const SHELL = ['./', 'index.html', 'app.js', 'platform.js', 'transcribe-worker.js', 'pcm-worklet.js', 'styles.css', 'manifest.webmanifest',
  'help.html', 'privacy.html', 'disclaimer.html', 'info.css',
  'icons/icon-192.png', 'icons/icon-512.png', 'icons/icon-maskable-512.png', 'icons/apple-touch-icon.png', 'icons/logo-mark.png'];
const NETWORK_FIRST = /\/(index\.html|app\.js|platform\.js|styles\.css|transcribe-worker\.js|pcm-worklet\.js)?$/;

// Eigen response opnieuw verpakken met isolatie-headers (alleen gewone, niet-lege responses)
function isolate(res) {
  if (!res || res.status === 0 || res.type === 'opaque' || res.type === 'opaqueredirect' || res.type === 'error') return res;
  const h = new Headers(res.headers);
  h.set('Cross-Origin-Embedder-Policy', 'credentialless');
  h.set('Cross-Origin-Opener-Policy', 'same-origin');
  h.set('Cross-Origin-Resource-Policy', 'same-origin');
  return new Response(res.body, { status: res.status, statusText: res.statusText, headers: h });
}

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)));   // geen skipWaiting: de app vraagt eerst "Vernieuwen"
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k.startsWith('digivoice-') && k !== CACHE && k !== VENDOR).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener('message', e => { if (e.data && e.data.type === 'SKIP_WAITING') self.skipWaiting(); });
self.addEventListener('fetch', e => {
  const req = e.request; const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== self.location.origin) return;
  if (req.mode === 'navigate' || NETWORK_FIRST.test(url.pathname)) {
    e.respondWith(fetch(req).then(res => {
      if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }
      return isolate(res);
    }).catch(async () => {
      const r = (await caches.match(req, { ignoreSearch: true })) || (req.mode === 'navigate' ? await caches.match('index.html') : null);
      return r ? isolate(r) : Response.error();
    }));
    return;
  }
  if (url.pathname.includes('/vendor/')) {   // transformers.js en onnxruntime-WASM: cache-eerst in een eigen, blijvende cache
    e.respondWith(caches.open(VENDOR).then(c => c.match(req).then(r => r || fetch(req).then(res => { if (res.ok) c.put(req, res.clone()); return res; }))).then(isolate));
    return;
  }
  e.respondWith(caches.match(req, { ignoreSearch: true }).then(r => r || fetch(req).then(res => {
    if (res.ok && res.type === 'basic') { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }
    return res;
  })).then(isolate));
});
