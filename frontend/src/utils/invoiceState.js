/**
 * What an invoice on a job is, for the job screens.
 *
 * Pure, so the node test can load it without a bundler.
 */

/* The invoice that bills the job as such: a standard or Schlussrechnung,
   issued and not cancelled. An Abschlag bills part of it and leaves the rest
   open; a Storno cancels. The server's rule is the same
   (backend/repositories/jobs.py BILLING_STATUS_SQL). */
export const billsJob = (inv) => !!inv
  && (inv.type === 'standard' || inv.type === 'schluss')
  && inv.status !== 'draft' && inv.status !== 'cancelled' && !inv.cancelled_at;

/* The invoice's state in words. The job's billing step printed the raw enum
   — "RG-2026-0016 · issued" — beside an invoice that had been paid. Returns
   a translation key from the myinv_status_* set. */
export function invoiceWordKey(inv) {
  if (inv.type === 'storno') return 'myinv_status_storno';
  if (inv.cancelled_at || inv.status === 'cancelled') return 'myinv_status_cancelled';
  if (inv.status === 'draft') return 'myinv_status_draft';
  return ['paid', 'partial', 'overdue', 'unpaid'].includes(inv.payment_state)
    ? `myinv_status_${inv.payment_state}` : 'myinv_status_issued';
}
