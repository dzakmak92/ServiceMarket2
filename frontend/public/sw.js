/* ServiceMarket Service Worker
 * 1. Receives push events from the browser's push service (FCM / Mozilla / Apple Push)
 *    and shows a notification even when the page/browser is closed.
 * 2. Keeps the app itself for an employee's phone, so "Meine Arbeit" opens on a
 *    site without a connection. Only the program: no answer of the API is ever
 *    stored here (frontend/src/offline/ keeps the person's own data).
 *
 * Updates: a page always comes from the server first; the kept one is used only
 * when the server cannot be reached. Every script and style has its content in
 * its name (/static/...hash...), so a kept one is never an old version of a new
 * one. A new build replaces the kept one as a whole, once all of it is there.
 */

self.addEventListener('install', () => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim());
});

const SHELL = 'sm-shell-v1';
const PAGE = '/index.html';
const SLOW_MS = 5000;
const isWorkerPage = (path) => path === '/meine-arbeit' || path.startsWith('/meine-arbeit/') || path === '/mein-konto';
const isHtml = (res) => (res.headers.get('content-type') || '').includes('text/html');

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (req.mode === 'navigate') {
    // "/" is where the icon on the home screen starts.
    if (isWorkerPage(url.pathname)) event.respondWith(page(req, SLOW_MS));
    else if (url.pathname === '/') event.respondWith(page(req, 0));
  } else if (url.pathname.startsWith('/static/')) {
    event.respondWith(kept(req.url).then((hit) => hit || fetch(req)));
  } else if (url.pathname === '/error-guard.js') {
    event.respondWith(fetch(req).catch(async () => (await kept(req.url)) || Response.error()));
  }
});

async function kept(key) {
  try { return await (await caches.open(SHELL)).match(key); } catch { return undefined; }
}

/* The server's page; the kept one when there is no answer, or none within
   `slowMs`. */
async function page(req, slowMs) {
  const live = fetch(req);
  const shell = await kept(PAGE);
  if (!shell) return live;
  const waits = [live.catch(() => shell)];
  if (slowMs) waits.push(new Promise((resolve) => { setTimeout(() => resolve(shell), slowMs); }));
  return Promise.race(waits);
}

/* An employee's page tells which files it is made of (offline/keepApp.js). */
self.addEventListener('message', (event) => {
  if (event.data?.type !== 'sm-keep-app' || !Array.isArray(event.data.files)) return;
  event.waitUntil(keepApp(event.data.files).catch(() => { /* the one kept so far stays */ }));
});

async function keepApp(files) {
  const own = files.filter((f) => new URL(f, self.location.origin).pathname.startsWith('/static/'))
    .map((f) => new URL(f, self.location.origin).href);
  const res = await fetch(PAGE, { cache: 'no-store' });
  if (!res.ok || res.redirected || !isHtml(res)) return;
  /* Deployed in between: this page belongs to another build than the files. */
  const html = await res.clone().text();
  const needs = [...html.matchAll(/(?:src|href)="(\/static\/[^"]+)"/g)].map((m) => new URL(m[1], self.location.origin).href);
  if (!needs.length || needs.some((f) => !own.includes(f))) return;

  const cache = await caches.open(SHELL);
  await Promise.all(own.map(async (f) => {
    if (await cache.match(f)) return;
    const file = await fetch(f);
    // A file of an older build is answered with the page itself (vercel.json).
    if (!file.ok || isHtml(file)) throw new Error(`cannot keep ${f}`);
    await cache.put(f, file);
  }));
  const guard = new URL('/error-guard.js', self.location.origin).href;
  await fetch(guard).then((r) => (r.ok && !isHtml(r) ? cache.put(guard, r) : null)).catch(() => {});
  await cache.put(PAGE, res);
  const keep = new Set([...own, guard, new URL(PAGE, self.location.origin).href]);
  await Promise.all((await cache.keys()).filter((r) => !keep.has(r.url)).map((r) => cache.delete(r)));
}

self.addEventListener('push', (event) => {
  let data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch {
    data = { title: 'ServiceMarket', body: event.data ? event.data.text() : '' };
  }

  const title = data.title || 'ServiceMarket';
  const body = data.body || '';
  const url = data.url || '/';
  const tag = data.tag || 'servicemarket';
  // requireInteraction makes the notif stay until the user dismisses or clicks
  // (key for high-priority server messages like a shared invoice).
  const requireInteraction = !!data.requireInteraction;

  event.waitUntil(
    self.registration.showNotification(title, {
      body,
      tag,
      icon: '/icon-192.png',
      badge: '/icon-192.png',
      data: { url },
      vibrate: [80, 40, 80],
      renotify: requireInteraction,
      requireInteraction,
    })
  );
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const targetUrl = (event.notification.data && event.notification.data.url) || '/';

  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((clientsArr) => {
      // If an app tab is already open, focus + navigate it
      for (const client of clientsArr) {
        try {
          const u = new URL(client.url);
          if (u.origin === self.location.origin) {
            client.focus();
            client.postMessage({ type: 'navigate', url: targetUrl });
            // Best-effort navigation if supported
            if ('navigate' in client) {
              return client.navigate(targetUrl).catch(() => {});
            }
            return;
          }
        } catch {
          /* ignore bad URL */
        }
      }
      // Otherwise open a new tab on our origin
      return self.clients.openWindow(targetUrl);
    })
  );
});

// Handle a server-pushed instruction to refresh subscription (Optional, future use)
self.addEventListener('pushsubscriptionchange', (event) => {
  event.waitUntil(
    self.registration.pushManager.getSubscription().then(() => {
      // The client will resubscribe on next page load
    })
  );
});
