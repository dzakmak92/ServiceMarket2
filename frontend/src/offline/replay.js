/* How the offline queue is sent: in order, once each, nothing lost.

   Without IndexedDB, axios or app imports, so replay.test.mjs runs it under
   plain node. offline/queue.js hands in the storage and the request. */

/* Entries written before entries carried an owner have user_id undefined.
   They were written on this device by its pro, so whoever is signed in may
   send them; the API still only accepts a write for the job's own pro. */
export function belongsTo(entry, userId) {
  return !!userId && (entry.user_id == null || String(entry.user_id) === String(userId));
}

// 401/403: the session is over (or not this account's). The write is fine;
// it waits until its own pro is signed in again.
export function isAuthWait(status) {
  return status === 401 || status === 403;
}

// A request that the server actively rejected will be rejected again: the
// payload is wrong, not the network. It is set aside with the reason, so it
// does not block the writes behind it and nobody loses it without a word.
export function isPermanent(status) {
  return status >= 400 && status < 500 && status !== 408 && status !== 429 && !isAuthWait(status);
}

/** Entries of one group depend on each other (stopping a clock needs its
 *  start); different groups do not. Entries without a group are one group. */
export const groupOf = (entry) => entry.group || '';

/**
 * Send what waits, oldest first.
 *
 *   list()              the account's entries in order, read again for every
 *                       step, so one added meanwhile goes too
 *   send(entry)         the request; throws like axios
 *   sent(entry, data)   it arrived: forget it
 *   rejected(entry, e)  the server refused it for good: keep it, with why
 *   failed(entry, e)    not now
 *   mine()              still the same person signed in?
 *
 * No connection ends the run. A server that answers with an error of its own
 * only holds back the entry's group: a photo store that is down must not
 * keep the hours on the phone.
 */
export async function replay({ list, send, sent, rejected, failed, mine = () => true }) {
  const tried = new Set();
  const held = new Set();
  const result = { sent: 0, rejected: 0, waiting: false };
  for (;;) {
    // One after the other on purpose: the order is the point.
    // eslint-disable-next-line no-await-in-loop
    const entry = (await list()).find((e) => !e.rejected && !tried.has(e.seq) && !held.has(groupOf(e)));
    if (!entry || !mine()) return result;
    tried.add(entry.seq);
    let data;
    let error = null;
    try {
      // eslint-disable-next-line no-await-in-loop
      data = await send(entry);
    } catch (e) { error = e; }
    const status = error?.response?.status;
    if (!error || (entry.gone_ok && status === 404)) {
      // eslint-disable-next-line no-await-in-loop
      await sent(entry, data);
      result.sent += 1;
    } else if (status && isAuthWait(status)) {
      result.waiting = true;
      return result;
    } else if (status && isPermanent(status)) {
      // eslint-disable-next-line no-await-in-loop
      await rejected(entry, error);
      result.rejected += 1;
    } else {
      // eslint-disable-next-line no-await-in-loop
      await failed(entry, error);
      if (!status) return result;
      held.add(groupOf(entry));
    }
  }
}
