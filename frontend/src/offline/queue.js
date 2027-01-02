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
 *     flush, because a later write may depend on an earlier one having landed
 *     (offline/replay.js; entries of different groups do not wait for each
 *     other when it is the server and not the connection that fails).
 *
 * Raw IndexedDB rather than a wrapper library: this is perhaps eighty lines of
 * the API and the dependency would be larger than the code.
 *
 * Entries belong to the account that wrote them (`user_id`) and are only ever
 * replayed while that account is signed in. A 401, or a 403 that says another
 * account is signed in, means "wait for that account", not "drop it": a pro whose 30-day session ran
 * out, or who used "Überall abmelden", lost every diary entry captured on
 * site, without a word. The replay never redirects to the sign-in page (it
 * used to throw visitors on public pages to /auth). Every replayed request
 * names its account (X-Account), so the server refuses an entry when somebody
 * else has signed in on this phone in another tab.
 *
 * What the server refuses for good stays here too, marked with the reason,
 * until the person sends it again or throws it away.
 */
import { currentScopeUser } from '../utils/userScope';
import { formatError } from '../api/client';
import { belongsTo, replay } from './replay';

export { belongsTo, isAuthWait, isPermanent } from './replay';

/** Fired on window whenever the queue changes, so badges can recount. */
export const QUEUE_EVENT = 'sm-offline-queue';
/** Fired for every entry the server took: detail { entry, data }. */
export const SENT_EVENT = 'sm-offline-sent';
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

/** Queue a request for later. `body` must already carry its client_id.
 *  `file` (a Blob) makes it a form upload with `body` as its fields; `group`
 *  and `gone_ok` are for replay.js; `meta` is what a screen needs to show the
 *  entry before it is sent. */
export async function enqueue(entry) {
  // Whose write this is. Replayed only for this account (see flush).
  const owner = entry.user_id ?? currentScopeUser();
  if (!owner) throw new Error('nobody is signed in');
  const db = await openDb();
  const record = {
    method: (entry.method || 'post').toLowerCase(),
    url: entry.url,
    body: entry.body ?? null,
    file: entry.file ?? null,
    label: entry.label || entry.url,
    group: entry.group || null,
    gone_ok: !!entry.gone_ok,
    meta: entry.meta ?? null,
    queued_at: new Date().toISOString(),
    attempts: 0,
    rejected: null,
    user_id: owner,
  };
  const seq = await tx(db, 'readwrite', (s) => s.add(record));
  notify();
  return { ...record, seq };
}

export async function list() {
  const db = await openDb();
  return tx(db, 'readonly', (s) => s.getAll());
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

async function put(record) {
  const db = await openDb();
  return tx(db, 'readwrite', (s) => s.put(record));
}

/* The request of one entry. X-Sent-At lets the server work out when it was
   recorded even when the phone's clock is wrong. skipAuthRedirect: a 401 here
   must keep the entry, not send the person to /auth from whatever page they
   are on. */
async function send(api, entry, onProgress) {
  let data = entry.body;
  const headers = { 'X-Sent-At': new Date().toISOString() };
  if (entry.user_id) headers['X-Account'] = String(entry.user_id);
  if (entry.file) {
    data = new FormData();
    data.append('file', entry.file, entry.file.name || 'foto.jpg');
    Object.entries(entry.body || {}).forEach(([k, v]) => { if (v != null) data.append(k, v); });
    headers['Content-Type'] = 'multipart/form-data';
  }
  const res = await api.request({
    method: entry.method, url: entry.url, data, headers, skipAuthRedirect: true,
    // A dead spot does not always end a request by itself.
    timeout: entry.file ? 120000 : 30000,
    ...(onProgress ? { onUploadProgress: onProgress } : {}),
  });
  return res.data;
}

let flushing = null;
let signIn = false;
/** The last run stopped because the login has ended, not for lack of a connection. */
export const waitsForSignIn = () => signIn;
let again = false;
/* Entries somebody is looking at right now (submit): seq → its progress
   callback, and afterwards what became of it. */
const watched = new Map();

/**
 * Replay queued writes oldest-first (offline/replay.js). A call while one is
 * running joins it, and what was added in the meantime goes along.
 */
export async function flush(api, userId) {
  // Nobody signed in: nothing may be sent, and nothing is touched.
  if (!userId) return { sent: 0, rejected: 0, waiting: false, remaining: await count() };
  if (flushing) { again = true; return flushing; }
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    return { sent: 0, rejected: 0, waiting: false, remaining: await count(userId) };
  }
  flushing = (async () => {
    const total = { sent: 0, rejected: 0, waiting: false };
    do {
      again = false;
      // eslint-disable-next-line no-await-in-loop
      const r = await replay({
        list: () => listFor(userId),
        send: (e) => send(api, e, watched.get(e.seq)?.onProgress),
        sent: async (e, data) => {
          if (watched.has(e.seq)) watched.set(e.seq, { data, sent: true });
          // First told, then forgotten: a screen never shows it as undone.
          try { window.dispatchEvent(new CustomEvent(SENT_EVENT, { detail: { entry: e, data } })); } catch { /* no window */ }
          await remove(e.seq);
        },
        rejected: async (e, error) => {
          if (watched.has(e.seq)) watched.set(e.seq, { error });
          await put({ ...e, rejected: { status: error.response.status, message: formatError(error), at: new Date().toISOString() } });
        },
        failed: (e) => put({ ...e, attempts: e.attempts + 1 }),
        // Signed out, or somebody else signed in, while this was running.
        mine: () => String(currentScopeUser() ?? '') === String(userId),
      });
      total.sent += r.sent;
      total.rejected += r.rejected;
      total.waiting = r.waiting;
    } while (again && !total.waiting);
    return { ...total, remaining: await count(userId) };
  })();
  let result;
  try { result = await flushing; } finally { flushing = null; }
  signIn = result.waiting;
  try { window.dispatchEvent(new CustomEvent(QUEUE_EVENT, { detail: result })); } catch { /* no window */ }
  return result;
}

/** What the server refused is tried once more, on the person's say-so. */
export async function retryRejected(api, userId) {
  for (const e of await listFor(userId)) {
    // eslint-disable-next-line no-await-in-loop
    if (e.rejected) await put({ ...e, rejected: null });
  }
  notify();
  return flush(api, userId);
}

/** Neither a connection nor a place to keep the entry. */
export class NotKeptError extends Error {
  constructor() { super('not kept'); this.name = 'NotKeptError'; }
}

/**
 * Keep first, then send: the write is on the phone before anything leaves it,
 * so a closed app or a dead spot cannot lose it, and it takes its place
 * behind what already waits.
 *
 * Resolves to { queued: false, data } once the server has it and to
 * { queued: true } when it waits. A refusal throws and is not kept, because
 * the person is right there to correct it; only after `waitMs` it is one of
 * the refused entries in the list.
 */
export async function submit(api, entry, { onProgress, waitMs = 8000 } = {}) {
  const owner = currentScopeUser();
  let rec;
  try {
    rec = await enqueue({ ...entry, user_id: owner });
  } catch {
    // Private mode or a full phone: straight to the server, or not at all.
    try {
      return { queued: false, data: await send(api, { ...entry, method: entry.method || 'post', user_id: owner }, onProgress) };
    } catch (e) { throw e?.response ? e : new NotKeptError(); }
  }
  watched.set(rec.seq, { onProgress });
  let looking = true;
  const outcome = flush(api, owner).then(async () => {
    const o = watched.get(rec.seq);
    watched.delete(rec.seq);
    if (o?.sent) return { queued: false, data: o.data };
    if (o?.error && looking) {
      await remove(rec.seq);
      throw o.error;
    }
    return { queued: true, data: null };
  });
  const patience = new Promise((resolve) => {
    setTimeout(() => { looking = false; resolve({ queued: true, data: null }); }, entry.file ? 120000 : waitMs);
  });
  return Promise.race([outcome, patience]);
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
  window.addEventListener('sm:session-back', run);
  document.addEventListener('visibilitychange', onVisible);
  // And neither fires when a dead spot simply ends.
  const timer = setInterval(async () => {
    if (document.visibilityState === 'visible' && (await listFor(userId)).some((e) => !e.rejected)) run();
  }, 45 * 1000);
  run();
  return () => {
    clearInterval(timer);
    window.removeEventListener('online', run);
    window.removeEventListener('sm:session-back', run);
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
  // Whoever wrote it, also when they sign out before the request fails.
  const owner = currentScopeUser();
  try {
    const res = await api.request({ method, url, data: body });
    return { queued: false, data: res.data };
  } catch (err) {
    // A response means the server was reached and disagreed; that is a real
    // error and must surface, not be hidden in a queue.
    if (err?.response || !owner) throw err;
    await enqueue({ method, url, body, label, user_id: owner });
    return { queued: true, data: null };
  }
}
