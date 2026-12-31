import React, { useCallback, useEffect, useState } from 'react';
import { Loader2 } from 'lucide-react';
import api, { formatError } from '../../../api/client';
import PeriodList, { TermList } from '../../../components/billing/PeriodList';
import { Box } from '../arbeit/ui';

const BTN = 'inline-flex items-center gap-1.5 h-9 px-3 rounded-[10px] text-[13px] font-semibold text-ink bg-paper border border-[#9c8866] hover:bg-[#fcf6ea] disabled:opacity-60';

/**
 * Billing by month or quarter of one Wartungsvertrag (package B4-ABO): the
 * agreed prices, what is due, and every period with its invoice. Hidden for
 * a contract that was always billed per visit.
 */
export default function PeriodBilling({ c, t }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState('');
  const url = `/api/recurring/${c.id}/billing`;

  const load = useCallback(async () => {
    try {
      const r = await api.get(url);
      setData(r.data);
      setError('');
    } catch (e) { setError(formatError(e)); }
  }, [url]);
  // Again when the contract itself changed under the open screen.
  useEffect(() => { load(); }, [load, c.billing, c.price_per_month, c.active, c.starts_on, c.ends_on]);

  const act = async (what, fn) => {
    setBusy(what);
    let failed = '';
    try { await fn(); } catch (e) { failed = formatError(e); }
    await load();
    setError(failed);
    setBusy('');
  };

  if (!data && !error) return c.billing === 'per_visit' ? null : <Loader2 size={18} className="text-teal animate-spin" />;
  if (!data) return c.billing === 'per_visit' ? null : <p className="text-[13px] text-red-warn" role="alert">{error}</p>;
  if (c.billing === 'per_visit' && !data.periods.length && !data.terms.length) return null;
  const unpriced = c.billing !== 'per_visit' && c.price_per_month == null && !data.terms.some((x) => x.future);

  return (
    <Box title={t('b4a_box_title')} testid="contract-periods">
      {error && <p className="text-[13px] text-red-warn mb-2" role="alert" data-testid="contract-periods-error">{error}</p>}
      {unpriced
        ? <p className="text-[13px] text-[#7a4a10]" data-testid="contract-periods-unpriced">{t('b4a_unpriced')}</p>
        : <p className="text-[12.5px] text-ink-muted mb-2">{t('b4a_rules')}</p>}
      {(!unpriced || data.periods.length > 0) && (
        <PeriodList billing={data} t={t} busy={busy} btnClass={BTN} testid="contract-periods-list"
                    onDrafts={() => act('drafts', () => api.post(`${url}/drafts`))}
                    onRedraft={(p) => act(p.id, () => api.post(`${url}/periods/${p.id}/redraft`))} />
      )}
      {data.terms.length > 0 && (
        <div className="mt-3">
          <b className="block text-[13px] font-semibold text-ink mb-1">{t('b4a_history')}</b>
          <TermList terms={data.terms} t={t} busy={busy} btnClass={BTN} testid="contract-terms"
                    onRemove={(x) => act(x.id, () => api.delete(`${url}/terms/${x.id}`))} />
        </div>
      )}
    </Box>
  );
}
