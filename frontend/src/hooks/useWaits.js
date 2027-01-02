import { useEffect, useMemo, useRef } from 'react';
import api from '../api/client';
import { useLang } from '../contexts/LangContext';
import { withoutDate } from '../utils/dayPlan';
import { fmtEur } from '../utils/money';
import { waitsOf } from '../utils/waits';
import useLoad from './useLoad';

/* One part may fail without taking the others with it. A 403 is not a
   failure: the account may not see that part, so there is nothing to miss. */
async function parts(requests) {
  const out = {};
  let error = null;
  await Promise.all(Object.entries(requests).map(async ([key, req]) => {
    try { out[key] = (await req).data; } catch (e) {
      out[key] = null;
      if (e?.response?.status !== 403) error = error || e;
    }
  }));
  return { ...out, error };
}

/**
 * "Wartet auf Sie" for the start page, phone and desk.
 *
 * @param jobs      the loaded jobs, null while unknown; counted again when they change
 * @param todayKey  'YYYY-MM-DD'
 * @returns { waits, ready, error, reload }  error: something is missing from the list
 */
export default function useWaits(jobs, todayKey) {
  const { t } = useLang();
  const side = useLoad(() => parts({
    counts: api.get('/api/jobs/counts'),
    quotes: api.get('/api/quotes', { params: { limit: 200 } }),
    overdue: api.get('/api/invoices/overdue'),
  }), []);
  const { data, loading, reload } = side;

  const known = useRef(null);
  useEffect(() => {
    if (jobs && known.current && known.current !== jobs) reload();
    known.current = jobs || known.current;
  }, [jobs, reload]);

  const waits = useMemo(() => waitsOf(data && { ...data, quotes: data.quotes?.quotes }, {
    unplanned: withoutDate(jobs || []).length, today: todayKey, t, money: fmtEur,
  }), [data, jobs, todayKey, t]);

  return { waits, ready: !!data, error: loading ? null : data?.error || null, reload };
}
