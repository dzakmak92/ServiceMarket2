import { useCallback, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import api, { formatError } from '../api/client';
import { refusalFrom } from '../utils/planLogic';

/**
 * Start / Finish / Invoice, in one place.
 *
 * The day view owned this and the week and month views did not. Both of them
 * rendered `<JobSheet>` without an `onPrimary`, and `onPrimary?.(…)` swallowed
 * the tap — so two of the three calendars showed a full-width "Start" button
 * that made no request, gave no error, and left the sheet sitting there. A
 * button that does nothing is worse than no button, because the pro believes
 * the job has started.
 *
 * `appt.ask` (the small buttons in a list): asks before a job is finished.
 * With tasks still open it asks everywhere.
 *
 * @param t          the translator
 * @param onChanged  (appt, nextStatus) after the server has agreed. Null as
 *                   the status means "the server refused — your copy of this
 *                   job is stale, refetch." May return a promise: the
 *                   job stays locked until its new copy is on screen.
 * @returns act(appt, action), with `act.busy`: { [job id]: action } of the
 *          requests under way. A second tap for the same job is dropped: on
 *          a slow line it finished the job twice and made two drafts.
 */
export default function useJobAction({ t, onChanged }) {
  const navigate = useNavigate();
  const lock = useRef(new Set());
  const [busy, setBusy] = useState({});

  const run = useCallback(async (appt, action) => {
    /* Finishing draws up the invoice and opens it. Two steps that are one
       decision — and split across two screens, the second is the one that
       gets forgotten. The server does both in the right order and does not
       roll the completion back if the billing fails: the work really is
       finished, so the job stays completed and says why it could not be
       billed. Here that means the pro lands on the calendar with a message
       rather than on an invoice that does not exist. */
    if (action === 'complete') {
      const open = await api.get(`/api/jobs/${appt.id}/tasks`)
        .then((r) => (r.data?.tasks || []).filter((x) => x.column_key !== 'done').length).catch(() => 0);
      const q = [
        open ? t(open === 1 ? 'job_finish_open_one' : 'job_finish_open', { n: open }) : null,
        t('job_finish_q', { title: appt.title || t('nav_jobs_one') }),
      ].filter(Boolean).join(' ');
      if ((open || appt.ask) && !window.confirm(q)) return;
      try {
        const { data } = await api.post(`/api/jobs/${appt.id}/complete`);
        const shown = onChanged?.(appt, data?.job?.status || 'completed');
        if (data?.invoice?.id) {
          toast.success(t('job_done_toast'));
          navigate(`/jobs/${appt.id}/invoice`);
        } else if (data?.invoice_error) toast.warning(data.invoice_error);
        // Completed, but the trial's Rechnungen are used up: the same
        // explanation a refused create gets.
        const refusal = data?.plan_refusal
          ? refusalFrom({ response: { status: 402, data: data.plan_refusal } }) : null;
        if (refusal && typeof window !== 'undefined') {
          window.dispatchEvent(new CustomEvent('sm:paywall', { detail: refusal }));
          window.dispatchEvent(new Event('sm:plan-refresh'));
        }
        await shown;
        return;
      } catch (err) {
        const stale = err?.response?.status === 409;
        toast.error(stale ? t('day_status_refused') : formatError(err));
        await onChanged?.(appt, null);
        return;
      }
    }

    const next = action === 'start' ? 'in_progress' : 'completed';
    try {
      await api.patch(`/api/jobs/${appt.id}/status`, { status: next });
      toast.success(t(action === 'start' ? 'job_started_toast' : 'job_finished_toast'));
      await onChanged?.(appt, next);
    } catch (err) {
      /* A 409 means the sheet was offering a move the job had already moved
         past — someone finished it on another device, or it was cancelled
         while the sheet was open. Saying so is not enough: the calendar
         behind the sheet is still drawing the old status, so it has to be
         refetched or the same dead button is there to press again. */
      const stale = err?.response?.status === 409;
      toast.error(stale ? t('day_status_refused') : formatError(err));
      await onChanged?.(appt, null);
    }
  }, [navigate, onChanged, t]);

  const latest = useRef(run);
  latest.current = run;

  const act = useCallback(async (appt, action) => {
    if (!appt) return;
    /* Invoicing is a different screen, not a status flip: the pro has lines
       to check and a total to agree before anything is issued. */
    if (action === 'invoice') { navigate(`/jobs/${appt.id}/invoice`); return; }
    if (lock.current.has(appt.id)) return;
    lock.current.add(appt.id);
    setBusy((b) => ({ ...b, [appt.id]: action }));
    try {
      await latest.current(appt, action);
    } finally {
      lock.current.delete(appt.id);
      setBusy((b) => { const rest = { ...b }; delete rest[appt.id]; return rest; });
    }
  }, [navigate]);

  return useMemo(() => Object.assign((appt, action) => act(appt, action), { busy }), [act, busy]);
}
