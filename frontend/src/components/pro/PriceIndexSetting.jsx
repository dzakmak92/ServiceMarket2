import React, { useEffect, useState } from 'react';
import { BarChart3, Loader2 } from 'lucide-react';
import api from '../../api/client';
import { showError } from '../../utils/showError';
import LoadError from '../LoadError';
import { useLang } from '../../contexts/LangContext';

/**
 * The opt-in for the pooled price index (cov-11, migration 086).
 *
 * Off by default, and saved the moment it is switched, so there is never a
 * state where the screen says one thing and the database another. Switching
 * it off rebuilds the index straight away (PUT /api/profile/pro/price-index).
 */
export default function PriceIndexSetting() {
  const { t } = useLang();
  const [on, setOn] = useState(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(null);
  const [tries, setTries] = useState(0);
  const [error, setError] = useState('');
  const [saved, setSaved] = useState('');

  useEffect(() => {
    let live = true;
    setFailed(null);
    api.get('/api/profile/pro/price-index')
      .then(({ data }) => { if (live) setOn(!!data.opt_in); })
      .catch((e) => { if (live) setFailed(e); });
    return () => { live = false; };
  }, [tries]);

  const toggle = async (next) => {
    setBusy(true); setError(''); setSaved('');
    try {
      const { data } = await api.put('/api/profile/pro/price-index', { opt_in: next });
      setOn(!!data.opt_in);
      setSaved(data.opt_in ? t('pi_saved_on') : t('pi_saved_off'));
    } catch (e) {
      setError(showError(e, t('generic_error')));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="card-md mb-6" data-testid="settings-price-index">
      <div className="flex items-start gap-3 mb-3">
        <BarChart3 size={16} className="text-teal flex-shrink-0 mt-0.5" />
        <div>
          <h3 className="font-semibold text-ink text-sm">{t('pi_title')}</h3>
          <p className="text-[12px] text-ink-muted mt-0.5 leading-relaxed">{t('pi_body')}</p>
        </div>
      </div>
      {failed && <LoadError compact error={failed} onRetry={() => setTries((n) => n + 1)} />}
      <label className="flex items-center gap-2 min-h-[44px] lg:min-h-0 text-sm text-ink cursor-pointer">
        <input type="checkbox" checked={!!on} disabled={on === null || busy}
               onChange={(e) => toggle(e.target.checked)}
               data-testid="settings-price-index-toggle" />
        {t('pi_toggle')}
        {busy && <Loader2 size={14} className="animate-spin text-ink-muted" />}
      </label>
      {saved && <p className="text-[12px] text-green-pos mt-2" role="status">{saved}</p>}
      {error && <p className="text-[12px] text-red-warn mt-2" role="alert">{error}</p>}
    </section>
  );
}
