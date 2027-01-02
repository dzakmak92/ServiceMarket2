import api, { formatError } from '../api/client';
import { fmtEur } from './money';

/**
 * From a calculation to the document. The calculator's button and "Angebot
 * anlegen" in the list of started calculations both come through here: the
 * list used to build its own, shorter request, and the quote came out
 * without Nachlass, surcharge, binding and customer.
 *
 * `request` is what the cards report (EstimateCards, `request`): positions,
 * opts and whether everything in it is priced. `target` says where it goes:
 * { jobId, into, nachtrag, customerId }.
 */
export async function sendCalculation(request, target, lang) {
  const { positions, opts = {} } = request;
  const { jobId, into, nachtrag, customerId } = target || {};
  const priced = { positions, lang, expected_lines_net: opts.expected ?? null, expected_net: opts.expectedNet ?? null };
  if (into) {
    const { data } = await api.post(`/api/estimate/quote/${into}/append`, priced);
    return { kind: 'into', quote: data.quote, added: data.added_net };
  }
  const levers = { one_visit: !!opts.oneVisit, work_time: opts.workTime || null };
  if (nachtrag) {
    const { data } = await api.post('/api/estimate/change-order',
      { ...priced, ...levers, job_id: jobId, same_site: !!opts.sameSite });
    return { kind: 'nachtrag', changeOrder: data.change_order };
  }
  const { data } = await api.post('/api/estimate/quote/multi', {
    ...priced, ...levers, job_id: jobId || null, customer_id: customerId || null,
    kva_binding: !!opts.binding,
  });
  return { kind: 'quote', quote: data?.quotes?.[0] || null };
}

/** What to say once positions are on a draft quote or a Nachtrag is there. What
 *  was added can be less than the bar showed: the quote's setup is shared. */
export const doneText = (out, t) => (out.kind === 'into'
  ? `${t('est_into_done')} + ${fmtEur(out.added)} ${t('cd_net')}` : t('est_nachtrag_done'));

/** A 409 because the price moved: both figures, else null. */
export function priceChanged(e, t) {
  const d = e?.response?.data?.detail;
  if (e?.response?.status !== 409 || d?.code !== 'price_changed') return null;
  return t('est_price_changed', { new: fmtEur(d.actual), old: fmtEur(d.expected) });
}

export const sendError = (e, t) => priceChanged(e, t) || formatError(e) || t('est_err_multi');

/** Where a started calculation opens again, with what it was for. */
export function draftAddress(d) {
  const q = new URLSearchParams({ draft: d.id });
  if (d.jobId) q.set('job', d.jobId);
  const target = d.payload?.target;
  if (target?.into) q.set('into', target.into);
  if (target?.nachtrag) q.set('nachtrag', '1');
  return `/estimate/${d.trade}?${q}`;
}
