import React, { useEffect, useState } from 'react';
import { AlertTriangle } from 'lucide-react';
import api from '../../api/client';
import LoadError from '../LoadError';
import { fmtEur, fmtEur0 } from '../../utils/money';
import { kleinView } from '../../utils/kleinLimit';

/** Turnover this year against the Kleinunternehmer limits. Information only:
 *  it never changes the tax status. `onlyWarnings` draws it just when a limit
 *  is near or passed (Übersicht). */
export default function KleinLimitCard({ year, t, onlyWarnings = false }) {
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(null);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let live = true;
    setData(null); setFailed(null);
    api.get(`/api/tax/kleinunternehmer?year=${year}`)
      .then((r) => { if (live) setData(r.data); })
      .catch((e) => { if (live) setFailed(e); });
    return () => { live = false; };
  }, [year, attempt]);

  if (failed && !onlyWarnings) {
    return <LoadError error={failed} title={t('b4t_error')} onRetry={() => setAttempt((a) => a + 1)} />;
  }
  const v = kleinView(data);
  if (!v || (onlyWarnings && !v.warn)) return null;
  return (
    <section className="card-lg" data-testid="klein-limit-card" data-warn={v.warn ? '1' : '0'}>
      <h2 className="text-xs uppercase font-bold text-ink-muted tracking-wider mb-2 flex items-center gap-1.5">
        {v.warn && <AlertTriangle size={14} className="text-amber-deep" aria-hidden="true" />}
        {t('b4t_title')}
      </h2>
      {v.bars.map((limit) => {
        const pct = Math.max(0, Math.min(100, (data.turnover / limit) * 100));
        const hot = data.turnover * 100 >= limit * data.near_pct;
        return (
          <div key={limit} className="mb-2">
            <p className="text-sm font-semibold text-ink">
              {t('b4t_line', { sum: fmtEur(data.turnover), limit: fmtEur0(limit), year })}
            </p>
            <div className="h-2 rounded-full bg-cream-soft overflow-hidden mt-1" aria-hidden="true">
              <div className={`h-full rounded-full ${hot ? 'bg-amber' : 'bg-teal'}`} style={{ width: `${pct}%` }} />
            </div>
          </div>
        );
      })}
      <div className="space-y-1.5 text-sm text-ink-soft">
        {v.notes.map((k) => (
          <p key={k} className={v.warn ? 'text-ink font-medium' : ''}>{t(k, { year })}</p>
        ))}
        {data.previous_over && (
          <p className="text-ink font-medium" data-testid="klein-limit-previous">
            {t('b4t_prev_over', { year: year - 1, sum: fmtEur(data.previous_turnover),
              limit: fmtEur0(data.limit_previous) })}
          </p>
        )}
        <p>{t('b4t_ask')}</p>
      </div>
      <p className="text-xs text-ink-muted mt-2">
        {t(`b4t_basis_${data.basis}`)} {t('b4t_missing')}
        {data.limits_known && ` ${t('b4t_warn_pct', { pct: data.near_pct })}`}
      </p>
    </section>
  );
}
