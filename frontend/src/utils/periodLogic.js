/* Billing by period (package B4-ABO): the small rules both screens share,
   the tradesperson's Wartungsvertrag and the admin's Abo. Pure, so
   `periodLogic.test.mjs` runs it under plain node. Which periods exist, what
   they cost and whether one is due is decided on the server only. */

/** "2026-12-31" → "31.12.2026"; '' when empty. */
export function isoDe(v) {
  const [y, m, d] = String(v || '').slice(0, 10).split('-');
  return y && m && d ? `${d}.${m}.${y}` : '';
}

/** "01.12. – 31.12.2026", with both years when they differ. */
export function spanDe(a, b) {
  const x = isoDe(a);
  const y = isoDe(b);
  if (x === y) return x;
  return `${x.slice(6) === y.slice(6) ? x.slice(0, 6) : x} – ${y}`;
}

const TONES = { draft: 'info', issued: 'ok', cancelled: 'muted', deleted: 'warn' };
export const stateTone = (state) => TONES[state] || 'muted';

/** A period without a live invoice: only the user can ask for a new draft. */
export const canRedraft = (p) => p.state === 'deleted' || p.state === 'cancelled';

/**
 * The line under a period without a live invoice: what "Neuer Entwurf" would
 * bill now. null when it is just what the row says. `tone` warn: the contract
 * went on or was cut since, so the row alone would mislead.
 */
export function redraftNote(p) {
  const r = canRedraft(p) ? p.redraft : null;
  if (!r) return null;
  if (!r.service_start) return { key: 'b4a_redraft_none', tone: 'muted' };
  if (r.ready_on) return { key: 'b4a_redraft_later', tone: 'warn', d: isoDe(r.ready_on) };
  if (r.changed) return { key: 'b4a_redraft_now', tone: 'warn' };
  return null;
}

/** Whether the button can do anything: something to bill, and all of it over. */
export const redraftReady = (p) => canRedraft(p) && (!p.redraft || (!!p.redraft.service_start && !p.redraft.ready_on));

/** Where a period's invoice opens. */
export const periodHref = (p) => (p.state === 'draft' ? `/invoices/${p.invoice_id}/edit`
  : `/my-invoices?q=${encodeURIComponent(p.invoice_number || '')}`);

/** The hints a billing screen shows, by translation key, in order. */
export function noteKeys(b) {
  const all = [...(b?.due || []), ...(b?.periods || []).filter((p) => p.state === 'draft')];
  return [
    all.some((p) => p.locked) && 'b4a_note_locked',
    all.some((p) => p.own_visits) && 'b4a_note_own_visits',
    b?.foreign_customer && 'b4a_note_foreign',
    b?.small_business && 'b4a_note_small',
  ].filter(Boolean);
}

/** An end before the earliest regular one: the admin confirms it. */
export const isEarly = (endsOn, earliest) => !!endsOn && !!earliest && endsOn < earliest;
