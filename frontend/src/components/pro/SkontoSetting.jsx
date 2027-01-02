import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Loader2, Percent } from 'lucide-react';
import api from '../../api/client';
import { focusFirstError, showError } from '../../utils/showError';
import useBusy from '../../hooks/useBusy';
import useUnsavedGuard from '../../hooks/useUnsavedGuard';
import LoadError from '../LoadError';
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
  const [busy, once] = useBusy();
  const [failed, setFailed] = useState(null);
  const [stored, setStored] = useState({ pct: null, days: null });
  const box = useRef(null);
  const [error, setError] = useState('');
  const [saved, setSaved] = useState('');

  const num = (v) => (v == null ? null : Number(v));
  const show = (data) => {
    const now = { pct: num(data.skonto_pct), days: num(data.skonto_days) };
    setStored(now); setPct(now.pct); setDays(now.days); setLoaded(true);
  };
  const load = useCallback(() => {
    setFailed(null);
    api.get('/api/profile/pro/skonto').then(({ data }) => show(data)).catch(setFailed);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => { load(); }, [load]);
  useUnsavedGuard(loaded && (pct !== stored.pct || days !== stored.days));

  const lack = !(pct > 0) && days > 0 ? 'pct' : pct > 0 && !(days > 0) ? 'days' : null;
  const edit = (set) => (v) => { set(v); setSaved(''); setError(''); };
  const save = () => once(async () => {
    setError(''); setSaved('');
    /* One number without the other switched Skonto off, unasked. */
    if (lack) { setError(t(`sf_skonto_${lack}`)); focusFirstError(box); return; }
    const on = pct > 0;
    try {
      const { data } = await api.put('/api/profile/pro/skonto', {
        skonto_pct: on ? pct : null, skonto_days: on ? Math.round(days) : null });
      show(data);
      setSaved(on ? t('skonto_saved_on') : t('skonto_saved_off'));
    } catch (e) {
      setError(showError(e, t('generic_error')));
    }
  });

  return (
    <section ref={box} className="card-md mb-6" data-testid="settings-skonto">
      <div className="flex items-start gap-3 mb-3">
        <Percent size={16} className="text-teal flex-shrink-0 mt-0.5" />
        <div>
          <h3 className="font-semibold text-ink text-sm">{t('skonto_title')}</h3>
          <p className="text-[12.5px] text-ink-muted mt-0.5 leading-relaxed">{t('skonto_body')}</p>
        </div>
      </div>
      {failed && <LoadError compact error={failed} onRetry={load} />}
      <div className="flex flex-wrap items-end gap-3">
        <label className="block">
          <span className="block text-[12.5px] text-ink-muted mb-1">{t('quote_skonto_pct')}</span>
          <NumberField className="input text-sm !w-24" min={0} max={99} value={pct}
                       disabled={!loaded || busy} onChange={edit(setPct)} aria-invalid={!!error && lack === 'pct'}
                       data-testid="settings-skonto-pct" />
        </label>
        <label className="block">
          <span className="block text-[12.5px] text-ink-muted mb-1">{t('quote_skonto_days')}</span>
          <NumberField className="input text-sm !w-24" min={0} max={180} value={days}
                       disabled={!loaded || busy} onChange={edit(setDays)} aria-invalid={!!error && lack === 'days'}
                       data-testid="settings-skonto-days" />
        </label>
        <button type="button" className="btn-secondary !min-h-[40px]" onClick={save}
                disabled={!loaded || busy} data-testid="settings-skonto-save">
          {busy ? <Loader2 size={14} className="animate-spin" /> : t('save')}
        </button>
      </div>
      {saved && <p className="text-[12.5px] text-green-pos mt-2" role="status">{saved}</p>}
      {error && <p className="text-[12.5px] text-red-warn mt-2" role="alert">{error}</p>}
    </section>
  );
}
