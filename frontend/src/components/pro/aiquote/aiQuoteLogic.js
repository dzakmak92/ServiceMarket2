/* KI-Entwurf: the rules of the proposed positions, free of React so node can
   test them (aiQuoteLogic.test.mjs). A position the AI proposed carries
   `ai: { reason, qty, ok }` in the calculator's `picked` map
   (backend/services/ai_quote.py draft_entry); `ok` turns true only when the
   user confirms it. Until then no quote can be made from the calculation:
   the buttons are locked here, and the server refuses the position
   (`ai_unconfirmed`). */

/** Ticked positions the AI proposed that nobody confirmed yet: [id, state]. */
export function aiOpen(picked) {
  return Object.entries(picked || {}).filter(([, p]) => p?.checked && p.ai && !p.ai.ok);
}

/** The flag a position is sent with; nothing for a normal or confirmed one. */
export const aiFlag = (p) => (p?.ai && !p.ai.ok ? { ai_unconfirmed: true } : {});

/** `picked` with one proposal confirmed. */
export function confirmAi(picked, id) {
  const p = picked?.[id];
  if (!p?.ai || p.ai.ok) return picked;
  return { ...picked, [id]: { ...p, ai: { ...p.ai, ok: true } } };
}

/** The address of a new draft: its trade and id. A job, a customer or the
 *  quote it goes into stay in the address; what opened another calculation
 *  (`from`) does not. */
export function draftPath(entry, params) {
  const q = new URLSearchParams(params || '');
  q.delete('from');
  q.set('draft', entry.id);
  return `/estimate/${entry.trade}?${q.toString()}`;
}

export const MIN_TEXT = 10;
/** Why the form cannot be sent yet: a translation key, or null. */
export function formProblem(text, photos, { max_text: maxText = 4000, max_photos: maxPhotos = 4 } = {}) {
  const n = String(text || '').trim().length;
  if (n > maxText) return 'b5ai_too_long';
  if ((photos || []).length > maxPhotos) return 'b5ai_too_many_photos';
  if (n < MIN_TEXT && !(photos || []).length) return 'b5ai_too_short';
  return null;
}
