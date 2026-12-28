/**
 * Per-account browser data.
 *
 * Calculation drafts and the Folierung price list lived under one global
 * localStorage key each. When pro A signed out and pro B signed in on the same
 * browser, B saw A's drafts (customer, m², price) in Werkzeuge and under
 * Angebote › Entwürfe, and could turn them into a quote. Module-level caches
 * (the pro's own invoice country, the weather, signed file URLs) carried over
 * the same way until the next full reload.
 *
 * Now:
 *   - `scopedKey(base)` is `base:<user id>`, or null while nobody is signed in
 *     (the stores then read nothing and write nothing);
 *   - `setScopeUser(id)` is called by AuthContext whenever the signed-in user
 *     changes, and runs every `onAccountChange` callback when it really does,
 *     so the caches empty themselves.
 *
 * Data written under the old global keys belongs to nobody we can name. It
 * stays where it is until someone is signed in, and is then handed to the
 * account whose session was still open when this version first loaded (that
 * is the browser's own pro, who wrote it). After a fresh sign-in the drafts
 * and saved calculations (customer names, quantities, prices) are deleted
 * rather than given to whoever signed in; only the Folierung price list, which
 * holds no customer data and would be costly to re-enter, goes to that account.
 */
const LEGACY_KEYS = [
  { key: 'sm_calc_drafts_v1', claimOnLogin: false },
  { key: 'folierung_draft_v1', claimOnLogin: false },
  { key: 'folierung_calcs_v1', claimOnLogin: false },
  { key: 'folierung_settings_v1', claimOnLogin: true },
];

let currentUser = null;
const listeners = new Set();

export function currentScopeUser() { return currentUser; }

/** `base:<user id>`, or null when nobody is signed in. */
export function scopedKey(base) {
  return currentUser ? `${base}:${currentUser}` : null;
}

/** Run `fn` whenever the signed-in account changes (sign-out included). */
export function onAccountChange(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

function handleLegacy(uid, { restored }) {
  if (!uid) return;  // nobody to give it to yet
  LEGACY_KEYS.forEach(({ key, claimOnLogin }) => {
    try {
      const raw = localStorage.getItem(key);
      if (raw === null) return;
      if (restored || claimOnLogin) {
        const target = `${key}:${uid}`;
        if (localStorage.getItem(target) === null) localStorage.setItem(target, raw);
      }
      localStorage.removeItem(key);
    } catch { /* private mode */ }
  });
}

/**
 * Tell the stores who is signed in. `restored` is true when the session was
 * already open on page load (GET /me), false for a fresh sign-in.
 */
export function setScopeUser(id, { restored = false } = {}) {
  const next = id ? String(id) : null;
  handleLegacy(next, { restored });
  if (next === currentUser) return;
  currentUser = next;
  listeners.forEach((fn) => { try { fn(next); } catch { /* one cache must not stop the rest */ } });
}
