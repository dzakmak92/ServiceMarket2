import React, { useEffect, useState } from 'react';
import { Loader2, Percent } from 'lucide-react';
import api, { errorText } from '../../api/client';
import NumberField from '../NumberField';
import { useLang } from '../../contexts/LangContext';

/**
 * The business's default Skonto (Wave E P02, calc_tool-11, migration 088).
 *
 * New quotes start with it and print it under Konditionen; each quote can
 * change or remove it, and the invoice drawn from an accepted quote takes
 * the quote's. Both fields empty switches it off.
 */
export default function SkontoSetting() {
  const { t } = useLang();
  const [pct, setPct] = useState(null);
  const [days, setDays] = useState(null);
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [saved, setSaved] = useState('');

  useEffect(() => {
    let live = true;
    api.get('/api/profile/pro/skonto')
      .then(({ data }) => {
        if (!live) return;
        setPct(data.skonto_pct == null ? null : Number(data.skonto_pct));
        setDays(data.skonto_days == null ? null : Number(data.skonto_days));
      })
      .catch(() => {})
      .finally(() => { if (live) setLoaded(true); });
    return () => { live = false; };
  }, []);

  const save = async () => {
    setBusy(true); setError(''); setSaved('');
    const on = pct > 0 && days > 0;
    try {
      const { data } = await api.put('/api/profile/pro/skonto', {
        skonto_pct: on ? pct : null, skonto_days: on ? Math.round(days) : null });
      setPct(data.skonto_pct == null ? null : Number(data.skonto_pct));
      setDays(data.skonto_days == null ? null : Number(data.skonto_days));
      setSaved(on ? t('skonto_saved_on') : t('skonto_saved_off'));
    } catch (e) {
      setError(errorText(e, t('generic_error')));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="card-md mb-6" data-testid="settings-skonto">
      <div className="flex items-start gap-3 mb-3">
        <Percent size={16} className="text-teal flex-shrink-0 mt-0.5" />
        <div>
          <h3 className="font-semibold text-ink text-sm">{t('skonto_title')}</h3>
          <p className="text-[11px] text-ink-muted mt-0.5 leading-relaxed">{t('skonto_body')}</p>
        </div>
      </div>
      <div className="flex flex-wrap items-end gap-3">
        <label className="block">
          <span className="block text-[11px] text-ink-muted mb-1">{t('quote_skonto_pct')}</span>
          <NumberField className="input text-sm !w-24" min={0} max={99} value={pct}
                       disabled={!loaded || busy} onChange={setPct}
                       data-testid="settings-skonto-pct" />
        </label>
        <label className="block">
          <span className="block text-[11px] text-ink-muted mb-1">{t('quote_skonto_days')}</span>
          <NumberField className="input text-sm !w-24" min={0} max={180} value={days}
                       disabled={!loaded || busy} onChange={setDays}
                       data-testid="settings-skonto-days" />
        </label>
        <button type="button" className="btn-secondary !min-h-[40px]" onClick={save}
                disabled={!loaded || busy} data-testid="settings-skonto-save">
          {busy ? <Loader2 size={14} className="animate-spin" /> : t('save')}
        </button>
      </div>
      {saved && <p className="text-[11px] text-green-pos mt-2" role="status">{saved}</p>}
      {error && <p className="text-[11px] text-red-warn mt-2" role="alert">{error}</p>}
    </section>
  );
}
