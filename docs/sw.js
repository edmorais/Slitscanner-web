/* Slitscanner service worker: keeps the app on the device so it opens
   offline. build.py fills in the version and the list of files.

   Everything the page needs is cached when the worker installs, and served
   from the cache from then on. A new build changes this file (its version
   is a hash of the cached files), so the browser installs the new worker,
   which takes over at once and drops the old cache. The page that is
   already open keeps running; the next launch uses the new files.

   Video files and the camera never pass through here: a loaded file is a
   blob: URL, and snapshots are made in the page. */
'use strict';
const VERSION = '2a4a0651ed0e';
const CACHE = 'slitscanner-' + VERSION;
const SHELL = [
  "./",
  "manifest.json",
  "fonts/fonts.css",
  "fonts/barlow-condensed-latin-500-normal.woff2",
  "fonts/barlow-condensed-latin-600-normal.woff2",
  "fonts/barlow-condensed-latin-700-italic.woff2",
  "fonts/barlow-condensed-latin-700-normal.woff2",
  "fonts/barlow-condensed-latin-800-normal.woff2",
  "fonts/barlow-latin-400-normal.woff2",
  "fonts/barlow-latin-500-normal.woff2",
  "fonts/barlow-latin-600-normal.woff2",
  "fonts/share-tech-mono-latin-400-normal.woff2",
  "fonts/vt323-latin-400-normal.woff2",
  "icons/apple-touch-icon.png",
  "icons/favicon-16.png",
  "icons/favicon-32.png",
  "icons/icon-192.png",
  "icons/icon-512.png",
  "icons/maskable-192.png",
  "icons/maskable-512.png",
  "icons/shortcut-camera-96.png"
];

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    // bypass the HTTP cache, so an update never caches a stale copy
    await cache.addAll(SHELL.map((url) => new Request(url, { cache: 'reload' })));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) {
      if (key.startsWith('slitscanner-') && key !== CACHE) await caches.delete(key);
    }
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (req.mode === 'navigate') {
    // every page in the app's folder is the app: ./, index.html, ./?source=camera
    event.respondWith((async () => {
      const cache = await caches.open(CACHE);
      const hit = await cache.match('./');
      if (hit) return hit;
      return fetch(req);
    })());
    return;
  }
  event.respondWith((async () => {
    const cache = await caches.open(CACHE);
    const hit = await cache.match(req, { ignoreSearch: true });
    return hit || fetch(req);
  })());
});
