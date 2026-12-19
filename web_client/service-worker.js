/* Static shell only; user fit data remains browser-local and is never cached here. */
'use strict';
var CACHE = 'pyfa-web-shell-v4';
var ASSETS = ['./', './index.html', './styles.css', './app.js', './manifest.webmanifest', './data/fitting-types.js'];
self.addEventListener('install', function (event) { event.waitUntil(caches.open(CACHE).then(function (cache) { return cache.addAll(ASSETS); }).then(function () { return self.skipWaiting(); })); });
self.addEventListener('activate', function (event) { event.waitUntil(caches.keys().then(function (keys) { return Promise.all(keys.filter(function (key) { return key.indexOf('pyfa-web-shell-') === 0 && key !== CACHE; }).map(function (key) { return caches.delete(key); })); }).then(function () { return self.clients.claim(); })); });
self.addEventListener('fetch', function (event) { if (event.request.method !== 'GET' || new URL(event.request.url).origin !== self.location.origin) return; event.respondWith(caches.match(event.request).then(function (cached) { if (cached) return cached; return fetch(event.request).then(function (response) { if (response.ok && new URL(event.request.url).origin === self.location.origin) { var copy = response.clone(); caches.open(CACHE).then(function (cache) { cache.put(event.request, copy); }); } return response; }).catch(function () { return caches.match('./index.html'); }); })); });
