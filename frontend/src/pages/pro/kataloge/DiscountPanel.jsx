import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { toast } from 'sonner';
import { Check, Loader2 } from 'lucide-react';
import api from '../../../api/client';
import LoadError from '../../../components/LoadError';
import useUnsavedGuard from '../../../hooks/useUnsavedGuard';
import { showError } from '../../../utils/showError';
import NumberField from '../../../components/NumberField';
import SkeletonList from '../../../components/motion/SkeletonList';
import { fmtNum } from '../../../utils/money';

/* The discount groups of a catalogue: what the supplier's file says and what
   the business enters itself. An own discount wins; clearing it takes the
   file's again. Drawn 100 at a time: a wholesaler has hundreds of groups. */

const STEP = 100;

export default function DiscountPanel({ c, t }) {
  const [rows, setRows] = useState(null);
  const [edits, setEdits] = useState({});
  const [q, setQ] = useState('');
  const [shown, setShown] = useState(STEP);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [failed, setFailed] = useState(null);

  const load = useCallback(async () => {
    setRows(null); setFailed(null);
    try { setRows((await api.get(`/api/catalogs/${c.id}/discounts`)).data.discounts); } catch (e) { setFailed(e); setRows([]); }
  }, [c.id]);
  useEffect(() => { load(); }, [load]);

  const hits = useMemo(() => {
    const s = q.trim().toLowerCase();
    return (rows || []).filter((r) => !s || r.code.toLowerCase().includes(s) || (r.label || '').toLowerCase().includes(s));
  }, [rows, q]);
  const changed = Object.entries(edits).filter(([code, v]) => v !== (rows || []).find((r) => r.code === code)?.own_pct);
  useUnsavedGuard(changed.length > 0);

  const save = async () => {
    setBusy(true); setError('');
    try {
      const { data } = await api.put(`/api/catalogs/${c.id}/discounts`, { items: changed.map(([code, own_pct]) => ({ code, own_pct })) });
      setRows(data.discounts); setEdits({}); toast.success(t('b5da_saved'));
    } catch (e) { setError(showError(e)); } finally { setBusy(false); }
  };

  return (
    <div className="mt-4 pt-4 grid grid-cols-[minmax(0,1fr)] gap-3" style={{ borderTop: '1px solid #e6d6b8' }} data-testid="cat-discount-panel">
      <p className="text-[13px] leading-[18px] text-ink-muted">{t('b5da_discounts_hint')}</p>
      {error && (
        <p role="alert" className="text-[13px] text-red-warn">{error}</p>
      )}
      {failed && <LoadError compact error={failed} onRetry={load} />}
      {!rows && <SkeletonList rows={3} />}
      {rows && !rows.length && !failed && <p className="text-[13px] text-ink-muted" data-testid="cat-discounts-empty">{t('b5da_discounts_empty')}</p>}
      {rows?.length > 8 && (
        <input className="input" value={q} placeholder={t('b5da_discounts_find')} aria-label={t('b5da_discounts_find')}
               onChange={(e) => { setQ(e.target.value); setShown(STEP); }} data-testid="cat-discounts-find" />
      )}
      {rows?.length > 0 && (
        <div className="max-h-[420px] overflow-y-auto -mx-1 px-1">
          {hits.slice(0, shown).map((r) => (
            <div key={r.code} className="grid grid-cols-[minmax(0,1fr)_104px] items-center gap-3 py-2 border-b border-sm-border last:border-b-0"
                 data-testid={`cat-discount-${r.code}`}>
              <div className="min-w-0">
                <p className="text-[13.5px] font-semibold text-ink break-words">{r.code}{r.label ? ` · ${r.label}` : ''}</p>
                <p className="text-[12.5px] text-ink-muted">
                  {t('b5da_n_articles', { n: fmtNum(r.articles) })} · {r.file_pct == null ? t('b5da_file_none') : t('b5da_file_pct', { p: fmtNum(r.file_pct, 2) })}
                </p>
              </div>
              <span className="flex items-center gap-1.5">
                <NumberField className="input !h-10 !px-2.5 text-right" min={0} max={99.99} aria-label={`${t('b5da_own_pct')} ${r.code}`}
                             value={r.code in edits ? edits[r.code] : r.own_pct} onChange={(v) => setEdits((e) => ({ ...e, [r.code]: v }))} />
                <span className="text-[13px] text-ink-muted">%</span>
              </span>
            </div>
          ))}
          {hits.length > shown && (
            <button type="button" className="w-full min-h-[42px] text-[13px] font-semibold text-teal" onClick={() => setShown(shown + STEP)}>
              {t('b5da_more', { n: fmtNum(hits.length - shown) })}
            </button>
          )}
          {!hits.length && <p className="py-3 text-[13px] text-ink-muted">{t('no_results')}</p>}
        </div>
      )}
      {rows?.length > 0 && (
        <div>
          <button type="button" className="btn-primary" disabled={!changed.length || busy} onClick={save} data-testid="cat-discounts-save">
            {busy ? <Loader2 size={16} className="animate-spin" /> : <Check size={16} />}{t('save')}
          </button>
        </div>
      )}
    </div>
  );
}
