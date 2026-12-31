import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronRight, Clock, Receipt } from 'lucide-react';
import api from '../../../api/client';
import useIsBoss from '../../../hooks/useIsBoss';
import { cardRows } from './readiness';

/**
 * "Bereit zum Rechnungen schreiben" on Heute (phone and desk).
 *
 * Lists only what is still missing before the business can write a
 * complete invoice, each row a link to where it is fixed. The server
 * decides what is missing (GET /api/profile/pro/readiness); the card is
 * gone once nothing required is missing. A failed load draws nothing:
 * the checklist is a hint, not a gate. Only for the owner: office staff
 * cannot fill in what is missing.
 */
export default function ReadyToInvoiceCard({ t, className = '' }) {
  const [data, setData] = useState(null);
  const boss = useIsBoss();

  useEffect(() => {
    if (!boss) return undefined;
    let alive = true;
    api.get('/api/profile/pro/readiness')
      .then((r) => { if (alive) setData(r.data); })
      .catch(() => {});
    return () => { alive = false; };
  }, [boss]);

  const rows = cardRows(data);
  if (!rows.length) return null;

  return (
    <section className={`bg-paper border border-[#E6D6B8] rounded-[16px] px-4 py-3.5 ${className}`}
             data-testid="ready-to-invoice">
      <h2 className="flex items-center gap-2 font-headings font-bold text-[16px] text-ink">
        <Receipt size={17} className="text-teal shrink-0" aria-hidden="true" />
        {t('w1s_ready_title')}
      </h2>
      <p className="text-[12.5px] text-ink-muted mt-0.5">{t('w1s_ready_sub')}</p>
      <ul className="m-0 mt-2 p-0 list-none grid gap-1">
        {rows.map((r) => (
          <li key={r.key}>
            <Link to={r.to} data-testid={`ready-item-${r.key}`}
                  className="flex items-center gap-2.5 rounded-[10px] px-2 py-2 hover:bg-cream-soft">
              {r.waiting
                ? <Clock size={15} className="text-amber-text shrink-0" aria-hidden="true" />
                : <span className="w-[15px] h-[15px] rounded-full border-2 border-[#C9B48E] shrink-0" aria-hidden="true" />}
              <span className="min-w-0 flex-1 text-[13.5px] text-ink">
                {t(r.label)}
                {r.optional && <span className="ml-1.5 text-[12px] text-ink-muted">({t('w1s_optional')})</span>}
              </span>
              <ChevronRight size={16} className="text-ink-muted shrink-0" aria-hidden="true" />
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
