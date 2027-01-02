/**
 * "Wartet auf Sie": the same list on the phone and on the desk
 * (hooks/useWaits loads it). Only what the APIs can actually count.
 *
 * A part that could not be loaded is null and left out; the page then says
 * that something is missing instead of "nothing is waiting".
 */
const DAY = 86400000;
const OPENQ = ['sent', 'viewed', 'negotiating'];

/* An offer past its validity date is no longer waiting for an answer
   ("abgelaufen"), even before the server has marked it so. */
export const waitingQuote = (q, today) => OPENQ.includes(q.status)
  && !(q.valid_until && String(q.valid_until).slice(0, 10) < today);

/**
 * @param side    { counts, quotes, overdue } as loaded, each null if it failed
 * @param opts    { unplanned, today: 'YYYY-MM-DD', now, t, money }
 */
export function waitsOf(side, { unplanned, today, now = Date.now(), t, money }) {
  const out = [];
  const c = side?.counts || {};
  /* To the inbox, where each enquiry has its Kalkulieren. */
  if (c.leads) out.push({ key: 'leads', title: t('h2_w_leads'), meta: t('h2_w_leads_m', { n: c.leads }), b: t('h2_w_leads_v'), to: '/anfragen' });
  const openQ = (side?.quotes || []).filter((q) => waitingQuote(q, today));
  if (openQ.length) {
    const oldest = openQ.reduce((m, q) => Math.min(m, +new Date(q.sent_at || q.created_at)), now);
    out.push({ key: 'quotes', title: t('h2_w_quotes'),
      meta: t('h2_w_quotes_m', { n: openQ.length, d: Math.max(0, Math.floor((now - oldest) / DAY)) }),
      b: t('h2_w_quotes_b'), to: '/quotes' });
  }
  const n = side?.overdue?.invoices?.length || 0;
  if (n) {
    out.push({ key: 'overdue', bad: true, title: t('h2_w_overdue'),
      meta: t('h2_w_overdue_m', { n, v: money(side.overdue.outstanding) }), b: t('h2_w_overdue_b'), to: '/overdue' });
  }
  if (unplanned) out.push({ key: 'unplanned', title: t('h2_w_unplanned'), meta: t('h2_w_unplanned_m', { n: unplanned }), b: t('h2_w_unplanned_b'), to: '/schedule?view=3w' });
  if (c.awaiting_invoice) {
    out.push({ key: 'bill', title: t('h2_w_bill'),
      meta: t(c.awaiting_invoice === 1 ? 'h2_w_bill_m_one' : 'h2_w_bill_m', { n: c.awaiting_invoice }),
      b: t('h2_w_bill_b'), to: '/projects?mode=simple' });
  }
  return out;
}
