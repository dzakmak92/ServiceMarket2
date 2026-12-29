/**
 * Kalkulation overview (desktop): the open calculations (calc drafts,
 * utils/calcDrafts) and the quotes that were made from a calculation, as
 * one list with an Akte beside it. Pure, so it can be tested with node.
 *
 * A quote made by the estimator says so in `ai_sources`: the catalogue
 * version first (`estimation_catalogue/<v>`), then the job keys
 * (routes/estimate_routes.py, quote/multi, append, change-order).
 */

export const isCalcQuote = (q) => Array.isArray(q?.ai_sources)
  && q.ai_sources.some((s) => String(s).startsWith('estimation_catalogue/'));

const jobOfInst = (k) => String(k || '').split('#')[0];

/** What a draft holds: positions ticked, priced, still without a quantity. */
export function draftCounts(d) {
  if (d?.kind !== 'estimate') return { n: null, priced: 0, unpriced: 0 };
  const picked = Object.values(d?.payload?.picked || {}).filter((p) => p && p.checked !== false);
  const priced = picked.filter((p) => p.est).length;
  return { n: picked.length, priced, unpriced: picked.length - priced };
}

/** The positions of a draft in the order they were added: key, job, label. */
export function draftPositions(d, jobsByKey) {
  return Object.entries(d?.payload?.picked || {})
    .filter(([, p]) => p && p.checked !== false)
    .map(([k, p]) => {
      const job = jobsByKey?.get?.(jobOfInst(k)) || null;
      const base = job?.label || job?.label_de || jobOfInst(k);
      return { key: k, job, state: p, label: p.label ? `${base} · ${p.label}` : base };
    });
}

/** The title a quote made from these positions would get: the first
 *  position, "+ n" for the rest (estimate_routes, quote/multi). */
export function draftTitle(d, jobsByKey) {
  const pos = draftPositions(d, jobsByKey);
  if (!pos.length) return d?.title || '';
  const first = pos[0].job?.label || pos[0].job?.label_de || d?.title || '';
  return pos.length > 1 ? `${first} + ${pos.length - 1}` : first;
}

export const customerName = (c) => (c ? (c.company_name || c.name || '') : '');

/** Draft tag: ready (every position priced), quantities missing, or empty. */
export function draftTag(d) {
  const c = draftCounts(d);
  if (c.n === null) return { tone: 'info', key: 'rsk_tag_open' };
  if (!c.n) return { tone: 'muted', key: 'rsk_tag_empty' };
  if (c.unpriced) return { tone: 'warn', key: 'rsk_tag_qty' };
  return { tone: 'info', key: 'rsk_tag_open' };
}

const QUOTE_TAG = {
  draft: ['muted', 'rsk_q_draft'],
  sent: ['info', 'rsk_q_sent'],
  viewed: ['info', 'rsk_q_viewed'],
  negotiating: ['info', 'rsk_q_viewed'],
  accepted: ['ok', 'rsk_q_accepted'],
  rejected: ['bad', 'rsk_q_rejected'],
  declined: ['bad', 'rsk_q_rejected'],
  expired: ['warn', 'rsk_q_expired'],
  superseded: ['muted', 'rsk_q_superseded'],
};
export function quoteTag(q) {
  const [tone, key] = QUOTE_TAG[q?.status] || ['muted', 'rsk_q_draft'];
  return { tone, key };
}

const time = (iso) => new Date(iso || 0).getTime() || 0;

/** Both lists, newest first: drafts by last change, quotes by creation. */
export function overviewRows(drafts, quotes) {
  const open = (drafts || []).slice().sort((a, b) => time(b.updatedAt) - time(a.updatedAt))
    .map((d) => ({ kind: 'draft', id: `d:${d.id}`, draft: d, at: d.updatedAt }));
  const quoted = (quotes || []).filter(isCalcQuote)
    .sort((a, b) => time(b.created_at) - time(a.created_at))
    .map((q) => ({ kind: 'quote', id: `q:${q.id}`, quote: q, at: q.created_at }));
  return { open, quoted };
}

const fold = (s) => String(s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');

/** Search over title, customer, place and number. */
export function rowMatches(row, query, title = '') {
  const q = fold(query).trim();
  if (!q) return true;
  const hay = row.kind === 'draft'
    ? [title, row.draft?.title, customerName(row.draft?.payload?.customer),
      row.draft?.payload?.customer?.city, row.draft?.payload?.customer?.postal_code]
    : [row.quote?.title, row.quote?.customer_name, row.quote?.quote_number, row.quote?.job_number];
  return q.split(/\s+/).every((w) => hay.some((h) => fold(h).includes(w)));
}

/** The four figures above the list. `now` decides the month. */
export function figures(drafts, quotes, now = new Date()) {
  const est = (drafts || []);
  const counts = est.map(draftCounts);
  const withPrice = counts.filter((c) => c.n === null || (c.n > 0 && !c.unpriced)).length;
  const value = est.reduce((s, d) => s + (Number(d.net) || 0), 0);
  const y = now.getFullYear(), m = now.getMonth();
  const month = (quotes || []).filter(isCalcQuote).filter((q) => {
    const d = new Date(q.created_at);
    return d.getFullYear() === y && d.getMonth() === m;
  });
  return {
    open: est.length,
    withPrice,
    waiting: est.length - withPrice,
    value,
    monthCount: month.length,
    monthNet: month.reduce((s, q) => s + (Number(q.net_total) || 0), 0),
  };
}

/**
 * The chain Anfrage → Kalkulation → Angebot → Auftrag → Rechnung, as far as
 * the app knows it. States: done, cur, todo, none (not known / not used).
 * `sub` is a translation key with params, or a plain string in `text`.
 */
export function chainOf(row) {
  if (row.kind === 'draft') {
    const d = row.draft;
    const c = draftCounts(d);
    const fromAnfrage = String(d?.id || '').startsWith('anf_');
    return [
      { key: 'anfrage', state: fromAnfrage ? 'done' : d?.jobId ? 'done' : 'none',
        sub: fromAnfrage ? ['rsk_ch_from_enquiry'] : d?.jobId ? ['rsk_ch_job'] : ['rsk_ch_none'] },
      { key: 'kalkulation', state: 'cur',
        sub: c.n === null ? ['rsk_ch_open'] : c.unpriced ? ['rsk_ch_qty', { n: c.unpriced }]
          : ['rsk_ch_pos', { n: c.n }] },
      { key: 'angebot', state: 'todo', sub: ['rsk_ch_on_take'] },
      { key: 'auftrag', state: 'todo', sub: null },
      { key: 'rechnung', state: 'todo', sub: null },
    ];
  }
  const q = row.quote || {};
  const accepted = q.status === 'accepted';
  const lost = ['rejected', 'declined', 'expired'].includes(q.status);
  return [
    { key: 'anfrage', state: 'none', sub: null },
    { key: 'kalkulation', state: 'done', sub: ['rsk_ch_done'] },
    { key: 'angebot', state: accepted ? 'done' : lost ? 'late' : 'cur', sub: [quoteTag(q).key] },
    { key: 'auftrag', state: accepted ? (q.job_paid ? 'done' : 'cur') : 'todo', sub: null },
    { key: 'rechnung', state: q.job_paid ? 'done' : 'todo', sub: q.job_paid ? ['rsk_ch_paid'] : null },
  ];
}

/** The five little segments in a list row (done, now, todo, none). */
export const segsOf = (row) => chainOf(row).map((s) => s.state);

/** Which trade the "new calculation" opens: the last one used here if it is
 *  still offered, else the first chosen at onboarding, else the first. */
export function startTrade(meta, last, folAllowed = false) {
  const trades = meta?.trades || [];
  const known = (k) => trades.some((x) => x.key === k) || (k === 'folierung' && folAllowed);
  if (last && known(last)) return last;
  const chosen = (meta?.chosen_trades || []).find((k) => trades.some((x) => x.key === k));
  return chosen || trades[0]?.key || (folAllowed ? 'folierung' : null);
}
