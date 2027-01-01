/* What an employee has seen of the own work, kept on the phone so it can be
   read without a connection, and whose phone it is right now.

   Only for employees, only for the person signed in, and only the answers of
   /api/my-work, which hold no prices. Signing out, an ended access and
   another person signing in clear it. Entries that were not sent yet are not
   here but in offline/queue.js; they stay for their own account.

   `createSeen(storage)` so seen.test.mjs can run it under node. */

export const DATA_KEY = 'sm_mywork_v1';
export const ACCOUNT_KEY = 'sm_staff_account_v1';
export const SIGNOUT_KEY = 'sm_signout_pending_v1';
export const MAX_AGE_MS = 14 * 24 * 3600 * 1000;
const WEEKS_KEPT = 4;

export function createSeen(storage, now = () => Date.now()) {
  let uid = null;
  let items = {};
  const listeners = new Set();
  const held = new Map();
  const tell = () => listeners.forEach((fn) => fn());
  const read = (key) => { try { return JSON.parse(storage()?.getItem(key) || 'null'); } catch { return null; } };
  const write = (key, value) => {
    try {
      if (value == null) storage()?.removeItem(key); else storage()?.setItem(key, JSON.stringify(value));
    } catch { /* full or private: it lives until the page closes */ }
  };
  const save = () => write(DATA_KEY, uid ? { uid, items } : null);

  const seen = {
    subscribe(fn) { listeners.add(fn); return () => listeners.delete(fn); },
    get: (key) => items[key] || null,

    set(key, data) {
      if (!uid) return;
      items = { ...items, [key]: { data, at: now() } };
      if (key === 'plan') {
        /* A job that is no longer theirs is not kept either. */
        const mine = new Set([...(data.appointments || []), ...(data.jobs || [])].map((j) => `job:${j.id}`));
        items = Object.fromEntries(Object.entries(items).filter(([k]) => !k.startsWith('job:') || held.has(k) || mine.has(k)));
      }
      const weeks = Object.keys(items).filter((k) => k.startsWith('week:')).sort().reverse();
      weeks.slice(WEEKS_KEPT).filter((k) => !held.has(k)).forEach((k) => { delete items[k]; });
      save(); tell();
    },

    /** On screen right now: not tidied away. Returns what ends it. */
    hold(key) {
      held.set(key, (held.get(key) || 0) + 1);
      return () => { const n = held.get(key) - 1; if (n > 0) held.set(key, n); else held.delete(key); };
    },

    drop(key) {
      if (!items[key]) return;
      items = { ...items };
      delete items[key];
      save(); tell();
    },

    /** Change what is kept without calling it fresh: fn(key, data) → data. */
    patch(fn) {
      items = Object.fromEntries(Object.entries(items).map(([k, v]) => [k, { ...v, data: fn(k, v.data) }]));
      save(); tell();
    },

    /** This account is signed in. Anything of another one goes. */
    open(user) {
      const id = String(user.id);
      write(ACCOUNT_KEY, user);
      if (uid === id) return;
      const kept = read(DATA_KEY);
      uid = id;
      items = kept?.uid === id
        ? Object.fromEntries(Object.entries(kept.items || {}).filter(([, v]) => now() - v.at < MAX_AGE_MS)) : {};
      save(); tell();
    },

    /** Who was signed in when there was last a connection. */
    account: () => read(ACCOUNT_KEY),

    /** Signed out, access ended, or not an employee. */
    clear() {
      uid = null; items = {};
      write(DATA_KEY, null); write(ACCOUNT_KEY, null);
      tell();
    },

    /* Signing out without a connection: the session cookie can only be
       ended by the server, so that is done before anything else next time. */
    signOutPending: () => !!read(SIGNOUT_KEY),
    setSignOutPending: (v) => write(SIGNOUT_KEY, v ? 1 : null),
  };
  return seen;
}

const seen = createSeen(() => (typeof window === 'undefined' ? null : window.localStorage));
export default seen;
