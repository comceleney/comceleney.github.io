// Service worker: pages and styles load from the network when online and from cache when offline;
// data files always try the network first so projections are never stale when a connection exists.
const V = 'v2';
const SHELL = ['/', '/basketball/', '/football/', '/offline.html', '/manifest.webmanifest', '/icons/icon-192.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(V).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== 'GET' || u.origin !== location.origin) return;
  // Pages and styles revalidate with the server every time (cheap 304s), so a new deploy shows on the next load.
  const fresh = r.mode === 'navigate' || u.pathname.endsWith('.css') || u.pathname.endsWith('.json');
  e.respondWith(fetch(r, fresh ? { cache: 'no-cache' } : {}).then(res => {
    if (res.ok) { const copy = res.clone(); caches.open(V).then(c => c.put(r, copy)); }
    return res;
  }).catch(() => caches.match(r).then(m => m || (r.mode === 'navigate' ? caches.match('/offline.html') : undefined))));
});
