/**
 * Offline write queue.
 *
 * Field capture happens where the signal does not: Sanitär cellars, new-build
 * sites, rural gardens. A write that fails there must not be lost, and must
 * not be applied twice when it eventually goes through.
 *
 * Two rules make that safe, and both matter:
 *
 *  1. Only *idempotent* operations may be queued. Every enqueued request
 *     carries a client-chosen id that the server uses as the row key, so a
 *     replay lands once. Queueing a plain POST would turn one flaky
 *     connection into two diary entries.
 *  2. Order is preserved. Entries replay oldest-first and a failure stops the
 *     flush, because a later write may depend on an earlier one having landed.
 *
 * Raw IndexedDB rather than a wrapper library: this is perhaps eighty lines of
 * the API and the dependency would be larger than the code.
 *
 * Entries belong to the account that wrote them (`user_id`) and are only ever
 * replayed while that account is signed in. A 401/403 means "wait for that
 * account to sign in again", not "drop it": a pro whose 30-day session ran
 * out, or who used "Überall abmelden", lost every diary entry captured on
 * site, without a word. The replay never redirects to the sign-in page (it
 * used to throw visitors on public pages to /auth).
 */
import { currentScopeUser } from '../utils/userScope';

/** Fired on window whenever the queue changes, so badges can recount. */
export const QUEUE_EVENT = 'sm-offline-queue';
function notify() {
  try { window.dispatchEvent(new Event(QUEUE_EVENT)); } catch { /* no window */ }
}

/**
 * A client-chosen row id. Part of the replay contract, so it lives here
 * rather than in a util: an enqueued write without one is not safe to retry.
 */
export function newId() {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) return crypto.randomUUID();
  // Older Safari. Not cryptographically strong, but this only needs to be
  // unique among one device's unsent writes.
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    return (c === 'x' ? r : (r & 0x3) | 0x8).toString(16);
  });
}

const DB_NAME = 'sm-offline';
const DB_VERSION = 1;
const STORE = 'writes';

let dbPromise = null;

function openDb() {
  if (dbPromise) return dbPromise;
  dbPromise = new Promise((resolve, reject) => {
    if (typeof indexedDB === 'undefined') {
      reject(new Error('IndexedDB unavailable'));
      return;
    }
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(STORE)) {
        // autoIncrement gives a monotonic key, which is what preserves replay
        // order — timestamps collide when several writes happen in one second.
        db.createObjectStore(STORE, { keyPath: 'seq', autoIncrement: true });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
  return dbPromise;
}

function tx(db, mode, fn) {
  return new Promise((resolve, reject) => {
    const t = db.transaction(STORE, mode);
    const store = t.objectStore(STORE);
    let out;
    try {
      out = fn(store);
    } catch (e) {
      reject(e);
      return;
    }
    t.oncomplete = () => resolve(out && out.result !== undefined ? out.result : out);
    t.onerror = () => reject(t.error);
    t.onabort = () => reject(t.error);
  });
}

/** Queue a request for later. `body` must already carry its client_id. */
export async function enqueue(entry) {
  const db = await openDb();
  const record = {
    method: (entry.method || 'post').toLowerCase(),
    url: entry.url,
    body: entry.body ?? null,
    label: entry.label || entry.url,
    queued_at: new Date().toISOString(),
    attempts: 0,
    // Whose write this is. Replayed only for this account (see flush).
    user_id: entry.user_id ?? currentScopeUser(),
  };
  await tx(db, 'readwrite', (s) => s.add(record));
  notify();
  return record;
}

export async function list() {
  const db = await openDb();
  return tx(db, 'readonly', (s) => s.getAll());
}

/* Entries written before entries carried an owner have user_id undefined.
   They were written on this device by its pro, so whoever is signed in may
   send them; the API still only accepts a write for the job's own pro. */
export function belongsTo(entry, userId) {
  return !!userId && (entry.user_id == null || String(entry.user_id) === String(userId));
}

/** This account's unsent writes, oldest first. */
export async function listFor(userId) {
  if (!userId) return [];
  try {
    return (await list()).filter((e) => belongsTo(e, userId)).sort((a, b) => a.seq - b.seq);
  } catch {
    return [];
  }
}

/** How many writes are waiting: this account's when given, else all. */
export async function count(userId) {
  try {
    const all = await list();
    return userId === undefined ? all.length : all.filter((e) => belongsTo(e, userId)).length;
  } catch {
    return 0;
  }
}

async function remove(seq) {
  const db = await openDb();
  const out = await tx(db, 'readwrite', (s) => s.delete(seq));
  notify();
  return out;
}

/** Throw one unsent write away, on the pro's explicit say-so. */
export async function discard(seq) { return remove(seq); }

async function bump(record) {
  const db = await openDb();
  return tx(db, 'readwrite', (s) => s.put({ ...record, attempts: record.attempts + 1 }));
}

// 401/403: the session is over (or not this account's). The write is fine;
// it waits until its own pro is signed in again.
export function isAuthWait(status) {
  return status === 401 || status === 403;
}

// A request that the server actively rejected will be rejected again — the
// payload is wrong, not the network. Keeping it would block every later write
// behind it forever, so it is dropped and counted.
export function isPermanent(status) {
  return status >= 400 && status < 500 && status !== 408 && status !== 429 && !isAuthWait(status);
}

let flushing = false;

/**
 * Replay queued writes oldest-first.
 *
 * Stops at the first network failure: the connection is evidently still down,
 * and continuing would burn attempts on every remaining entry.
 */
export async function flush(api, userId) {
  // Nobody signed in: nothing may be sent, and nothing is touched.
  if (!userId) return { sent: 0, dropped: 0, waiting: false, remaining: await count() };
  if (flushing || typeof navigator !== 'undefined' && navigator.onLine === false) {
    return { sent: 0, dropped: 0, waiting: false, remaining: await count(userId) };
  }
  flushing = true;
  let sent = 0;
  let dropped = 0;
  let waiting = false;
  try {
    const entries = await listFor(userId);
    for (const entry of entries) {
      try {
        // skipAuthRedirect: a 401 here must keep the entry, not send the
        // person to /auth from whatever page they are on.
        await api.request({
          method: entry.method, url: entry.url, data: entry.body, skipAuthRedirect: true,
        });
        await remove(entry.seq);
        sent += 1;
      } catch (err) {
        const status = err?.response?.status;
        if (status && isAuthWait(status)) {
          waiting = true;  // kept: sent once this pro is signed in again
          break;
        }
        if (status && isPermanent(status)) {
          await remove(entry.seq);
          dropped += 1;
          continue;
        }
        await bump(entry);
        break;  // still offline, or the server is down — try again later
      }
    }
  } finally {
    flushing = false;
  }
  const result = { sent, dropped, waiting, remaining: await count(userId) };
  try { window.dispatchEvent(new CustomEvent(QUEUE_EVENT, { detail: result })); } catch { /* no window */ }
  return result;
}

/**
 * Flush now, and whenever the browser regains connectivity — for one signed-in
 * account. Called by the app shell only while a pro is signed in and on an
 * app page; never for a visitor on a public page.
 */
export function startAutoFlush(api, userId) {
  if (typeof window === 'undefined' || !userId) return () => {};
  const run = () => { flush(api, userId).catch(() => {}); };
  // Coming back to the app is as good a signal as the online event, which
  // some mobile browsers fire unreliably after a screen lock.
  const onVisible = () => { if (document.visibilityState === 'visible') run(); };
  window.addEventListener('online', run);
  document.addEventListener('visibilitychange', onVisible);
  run();
  return () => {
    window.removeEventListener('online', run);
    document.removeEventListener('visibilitychange', onVisible);
  };
}

/**
 * Send now, or queue if the network is the reason it failed.
 *
 * Returns {queued: true} when it was stored for later, so the caller can tell
 * the user their entry is saved but not yet sent — rather than showing a
 * success that has not happened.
 */
export async function sendOrQueue(api, { method = 'post', url, body, label }) {
  try {
    const res = await api.request({ method, url, data: body });
    return { queued: false, data: res.data };
  } catch (err) {
    // A response means the server was reached and disagreed; that is a real
    // error and must surface, not be hidden in a queue.
    if (err?.response) throw err;
    await enqueue({ method, url, body, label });
    return { queued: true, data: null };
  }
}
