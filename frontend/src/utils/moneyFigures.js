/**
 * The money figures the overview screens show, defined once.
 *
 * Werkzeuge, Angebote, Aufträge, Projekte and Rechnungen each worked their
 * figures out for themselves, and the same pro was told four different
 * things about the same pile of work:
 *
 *   - Werkzeuge summed every tier of an offer (Basis + Standard + Premium,
 *     of which at most one can be won) and left drafts out; Angebote counted
 *     each offer once and kept drafts in.
 *   - Aufträge added the *net* total of sent quotes to the *gross* contract
 *     sum of accepted jobs, and labelled gross figures "netto".
 *   - Werkzeuge counted unpaid invoices from one endpoint and summed them
 *     from another, with a different idea of "unpaid".
 *
 * The rules now, for every screen that shows these figures:
 *
 *   **Every amount here is gross** — what the customer pays. That is the
 *   basis of `jobs.contract_amount` (the accepted quote's gross total), of
 *   the invoice figures (which sit next to a bank balance) and of the quote
 *   list. A net figure is never added to one of these. The two exceptions are
 *   labelled where they are shown: a calculation not yet turned into a quote
 *   has no VAT decided, and a maintenance contract's price is per visit, net.
 *
 *   **An offer counts once**, at the price of its dearest tier.
 *
 *   **"Offen" for quotes** is draft, sent, viewed and negotiating — the
 *   Offen tab of the quote list and `/api/jobs/counts` → `angebot`.
 *
 *   **Receivables** ("offen" for invoices) come from the server only:
 *   `/api/invoices/stats` → `pending_brutto` / `pending_count`, which uses
 *   the same definition as `/api/jobs/counts` → `rechnung`.
 */

/** Quote statuses still waiting on someone. */
export const OPEN_QUOTE = ['draft', 'sent', 'viewed', 'negotiating'];
/** Open and in the customer's hands. */
export const SENT_QUOTE = ['sent', 'viewed', 'negotiating'];

/** The job statuses each tab of Aufträge / Projekte holds. */
export const JOB_LIVE = ['accepted', 'scheduled', 'in_progress'];
export const JOB_PIPE = ['lead', 'quoted'];
export const JOB_DONE = ['completed'];

const num = (v) => Number(v || 0);

/** What a set of quotes is worth, gross: tiers of one offer are alternatives,
 *  so a group counts once, at its highest price. */
export function offerWorth(quotes) {
  const best = new Map();
  (quotes || []).forEach((q) => {
    const k = q.group_id || q.id;
    best.set(k, Math.max(best.get(k) || 0, num(q.gross_total)));
  });
  let sum = 0;
  best.forEach((v) => { sum += v; });
  return sum;
}

/** The open quotes, their number and their worth (gross). */
export function openQuoteFigures(quotes) {
  const list = (quotes || []).filter((q) => OPEN_QUOTE.includes(q.status));
  return { list, count: list.length, gross: offerWorth(list) };
}

/** What was billed on these jobs and what of it is unpaid, gross: issued
 *  documents only, a cancelled one and its Storno net to zero. */
export function billedOn(jobs, invoices) {
  const ids = new Set((jobs || []).map((j) => j.id));
  return (invoices || []).filter((i) => ids.has(i.job_id) && i.status !== 'draft')
    .reduce((s, i) => ({
      gross: s.gross + num(i.gross_total),
      open: s.open + (!i.cancelled_at && i.type !== 'storno' ? num(i.outstanding) : 0),
      n: s.n + 1,
    }), { gross: 0, open: 0, n: 0 });
}

/**
 * Aufträge / Projekte, the figures of the blue ring and the cards under it.
 *
 * `jobs` is the list as the page has it (already narrowed to one mode);
 * `quotes` is every quote of the pro. Returns the per-job worth functions
 * the cards use, so a card, the line under the pills and the ring cannot
 * disagree.
 */
export function jobPipeline(jobs, quotes) {
  const mine = new Set((jobs || []).map((j) => j.id));
  /* The open quote a pipeline job is waiting on: its dearest tier, the
     figure its offer counts at above. */
  const sentFor = {};
  const wonFor = {};
  for (const q of quotes || []) {
    if (!q.job_id || !mine.has(q.job_id)) continue;
    if (SENT_QUOTE.includes(q.status)
        && num(q.gross_total) >= num(sentFor[q.job_id]?.gross_total)) sentFor[q.job_id] = q;
    if (q.status === 'accepted' && !wonFor[q.job_id]) wonFor[q.job_id] = q;
  }
  /* What a won job is worth: the agreed amount, gross. An older acceptance
     path left contract_amount empty; the accepted quote's gross stands in.
     Approved change orders (`changes_gross`) come on top.
     (It used to be the quote's *net* total, beside gross contract sums.) */
  const worth = (j) => (num(j.contract_amount) || num(wonFor[j.id]?.gross_total)) + num(j.changes_gross);
  /* What a job still in the pipeline is worth: the offer it is waiting on. */
  const pipeWorth = (j) => num(sentFor[j.id]?.gross_total) || num(j.contract_amount);
  const amountOf = (j) => (JOB_PIPE.includes(j.status) ? pipeWorth(j) : worth(j));

  const amounts = { offered: 0, booked: 0, running: 0, done: 0 };
  const counts = { jobs: 0, projects: 0 };
  for (const j of jobs || []) {
    if (JOB_PIPE.includes(j.status)) amounts.offered += pipeWorth(j);
    else if (j.status === 'in_progress') amounts.running += worth(j);
    else if (j.status === 'accepted' || j.status === 'scheduled') amounts.booked += worth(j);
    else if (j.status === 'completed') amounts.done += worth(j);
    else continue;
    if (j.mode === 'project') counts.projects += 1; else counts.jobs += 1;
  }
  const total = amounts.offered + amounts.booked + amounts.running + amounts.done;
  return { amounts, total, counts, sentFor, wonFor, worth, pipeWorth, amountOf };
}
