import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { BellRing, Star } from 'lucide-react';
import api from '../../api/client';
import { fmtDate, fmtDateTime } from '../../utils/money';
import ReviewRequestDialog from './ReviewRequestDialog';
import VisitActions from './VisitActions';

/**
 * "Nachfassen" on Heute (phone and desk): maintenance visits to agree with
 * the customer, and accepted jobs whose customer can be asked for a review
 * (GET /api/followups). Gone when there is nothing; a failed load draws
 * nothing, as the readiness card: it is a hint, every row is also in its
 * contract or job file. `stamp`: loads again when it changes.
 */
export default function FollowupsCard({ t, stamp, className = '' }) {
  const [data, setData] = useState(null);
  const [asking, setAsking] = useState(null);
  const alive = useRef(true);
  const load = useCallback(() => api.get('/api/followups')
    .then((r) => { if (alive.current) setData(r.data); }).catch(() => {}), []);
  useEffect(() => { alive.current = true; load(); return () => { alive.current = false; }; }, [load, stamp]);

  const visits = data?.visits || [];
  const reviews = data?.reviews || [];
  if (!visits.length && !reviews.length && !asking) return null;
  const row = 'rounded-[10px] px-3 py-2.5 grid gap-2 border border-[#EFE3CC]';
  const head = 'flex items-center gap-2 font-headings font-bold text-[16px] text-ink';

  return (
    <section className={`bg-paper border border-[#E6D6B8] rounded-[16px] px-4 py-3.5 grid gap-3 min-w-0 ${className}`} data-testid="followups">
      {visits.length > 0 && (
        <div className="grid gap-2 min-w-0" data-testid="followups-visits">
          <h2 className={head}><BellRing size={17} className="text-teal shrink-0" aria-hidden="true" />{t('b5jo_fu_visits')}</h2>
          <ul className="grid gap-2 m-0 p-0 list-none">
            {visits.map((v) => (
              <li key={v.id} className={row} data-testid="followup-visit">
                <Link to={`/recurring?c=${v.contract_id}&view=akte`} className="tap-44 min-w-0">
                  <b className="block text-[13.5px] font-semibold text-ink truncate">{v.contract_title}</b>
                  <span className="block text-[12.5px] text-ink-muted truncate">
                    {[v.customer_name, v.scheduled_start ? fmtDateTime(v.scheduled_start) : fmtDate(v.visit_date)].filter(Boolean).join(' · ')}
                  </span>
                </Link>
                <VisitActions contractId={v.contract_id} jobId={v.id} t={t} onChanged={load} />
              </li>
            ))}
          </ul>
        </div>
      )}
      {reviews.length > 0 && (
        <div className="grid gap-2 min-w-0" data-testid="followups-reviews">
          <h2 className={head}><Star size={17} className="text-teal shrink-0" aria-hidden="true" />{t('b5jo_fu_reviews')}</h2>
          <ul className="grid gap-2 m-0 p-0 list-none">
            {reviews.map((j) => (
              <li key={j.id} className={row} data-testid="followup-review">
                <Link to={`/projects/${j.id}`} className="tap-44 min-w-0">
                  <b className="block text-[13.5px] font-semibold text-ink truncate">{j.title}</b>
                  <span className="block text-[12.5px] text-ink-muted truncate">
                    {[j.customer_name, t('b5jo_accepted_on', { d: fmtDate(j.abnahme_at) })].filter(Boolean).join(' · ')}
                  </span>
                </Link>
                <button type="button" className="btn-secondary h-10 px-3 text-[13px] justify-self-start" onClick={() => setAsking(j.id)}
                        data-testid="followup-ask">{t('b5jo_rev_ask')}</button>
              </li>
            ))}
          </ul>
        </div>
      )}
      {asking && <ReviewRequestDialog jobId={asking} t={t} onClose={() => { setAsking(null); load(); }} />}
    </section>
  );
}
