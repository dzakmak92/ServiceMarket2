import React, { useCallback, useEffect, useState } from 'react';
import { Check, Loader2, Share2, X } from 'lucide-react';
import { toast } from 'sonner';
import useSheetModal from '../../../hooks/useSheetModal';
import api, { formatError } from '../../../api/client';
import { fmtEur, fmtNum } from '../../../utils/money';
import { Tag } from '../arbeit/ui';
import { groups, listText, packText, unitText } from './listText.js';

/**
 * What to buy for a calculation, rounded up to whole packs.
 *
 *   `positions`  the calculator's ticked positions, not saved yet
 *   `jobId`      a job: the list of what it was calculated as
 *   `onTaken`    with a jobId: the rows can be put on the job's own list
 *
 * For the business only. The prices are a guide from German online shops and
 * say so; nothing here changes the quote.
 */
const HEAD = { betrieb: 'mat_g_buy', offen: 'mat_g_open', kunde: 'mat_g_customer' };
const num = (v) => fmtNum(v, 2);

export default function MaterialListSheet({ t, positions, jobId, onTaken, onClose }) {
  const { panel, dialogProps } = useSheetModal(true, onClose, { label: t('mat_title') });
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [off, setOff] = useState({});               // rows the pro unticked, by id
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setError('');
    try {
      const { data: d } = jobId
        ? await api.get(`/api/jobs/${jobId}/materials/calculated`)
        : await api.post('/api/estimate/materials', { positions });
      setData(d);
      setOff(Object.fromEntries(d.lines.filter((r) => r.supply === 'kunde').map((r) => [r.id, true])));
    } catch (e) { setError(formatError(e)); }
  }, [jobId, positions]);
  useEffect(() => { load(); }, [load]);

  const rows = data?.lines || [];
  const priced = rows.filter((r) => r.supply === 'betrieb' && r.cost_net != null).length;
  const wanted = rows.filter((r) => !r.added && !off[r.id]);

  const share = async () => {
    const text = listText(rows, num, t('mat_title'), { offen: t('mat_g_open'), kunde: t('mat_g_customer') });
    try {
      if (navigator.share) await navigator.share({ text });
      else { await navigator.clipboard.writeText(text); toast.success(t('mat_copied')); }
    } catch (e) { if (e?.name !== 'AbortError') toast.error(t('mat_copy_failed')); }
  };

  const take = async () => {
    setBusy(true); setError('');
    try {
      const { data: r } = await api.post(`/api/jobs/${jobId}/materials/calculated`, { ids: wanted.map((x) => x.id) });
      toast.success(t('mat_taken', { n: r.added }));
      await onTaken();
      onClose();
    } catch (e) { setError(formatError(e)); setBusy(false); }
  };

  return (
    <div className="fixed inset-0 z-[90] bg-ink/40 flex items-end md:items-center justify-center"
         {...dialogProps} onClick={onClose} data-testid="material-sheet">
      <div ref={panel} onClick={(e) => e.stopPropagation()}
           className="w-full max-w-xl bg-cream rounded-t-[22px] md:rounded-[22px] max-h-[88vh] flex flex-col text-left overflow-hidden">
        <div className="flex items-start justify-between gap-3 px-4 pt-4 pb-3">
          <div className="min-w-0">
            <p className="font-headings font-bold text-[18px] leading-6 text-ink">{t('mat_title')}</p>
            <p className="mt-0.5 text-[12.5px] leading-[17px] text-ink-muted">{t('mat_sub')}</p>
          </div>
          <button type="button" onClick={onClose} aria-label={t('cookie_close')} data-testid="mat-close"
                  className="w-11 h-11 -mt-2 -mr-2 shrink-0 rounded-xl grid place-items-center text-ink-muted"><X size={18} /></button>
        </div>

        <div className="flex-1 overflow-y-auto px-4 pb-4">
          {!data && !error && <Loader2 size={20} className="animate-spin text-teal mx-auto my-8" />}
          {error && (
            <p role="alert" className="text-[13px] text-red-warn py-3" data-testid="mat-error">
              {error} {!data && <button type="button" onClick={load} className="underline font-semibold">{t('ui_retry')}</button>}
            </p>
          )}
          {data && !rows.length && (
            <p className="text-[13.5px] leading-5 text-ink-muted py-4" data-testid="mat-empty">
              {t(data.covered.length || data.missing.length ? 'mat_none_needed' : 'mat_no_calc')}
            </p>
          )}
          {groups(rows).map((g) => (
            <section key={g.supply} className="mb-4" data-testid={`mat-group-${g.supply}`}>
              <h3 className="text-[13px] font-semibold text-ink mb-1.5">{t(HEAD[g.supply])}</h3>
              <ul className="rounded-2xl border border-sm-border bg-paper divide-y divide-sm-border">
                {g.rows.map((r) => <Row key={r.id} r={r} t={t} pick={!!onTaken} on={!off[r.id]}
                                         onToggle={() => setOff((o) => ({ ...o, [r.id]: !o[r.id] }))} />)}
              </ul>
            </section>
          ))}
          {data?.missing.length > 0 && rows.length > 0 && (
            <p className="text-[12.5px] leading-[17px] text-amber-text">{t('mat_missing', { n: data.missing.length })}</p>
          )}
        </div>

        {rows.length > 0 && (
          <div className="border-t border-sm-border bg-paper px-4 pt-3 pb-[calc(14px+env(safe-area-inset-bottom))] grid gap-2.5">
            {data.cost_net > 0 && (
              <p className="flex items-baseline justify-between gap-3 text-[13.5px] text-ink">
                <span className="min-w-0">{t('mat_guide', { a: priced, b: priced + data.unpriced })}
                  <small className="block text-[12px] leading-4 text-ink-muted">
                    {t('mat_guide_sub')}
                  </small>
                </span>
                <b className="text-[17px] tabular-nums whitespace-nowrap" data-testid="mat-cost">{fmtEur(data.cost_net)}</b>
              </p>
            )}
            <div className="flex gap-2">
              <button type="button" onClick={share} className={`${onTaken ? 'btn-ghost' : 'btn-primary flex-1'} min-h-[44px]`} data-testid="mat-share">
                <Share2 size={15} />{t('mat_share')}
              </button>
              {onTaken && (
                <button type="button" onClick={take} disabled={busy || !wanted.length} className="btn-primary flex-1 min-h-[44px]" data-testid="mat-take">
                  {busy ? <Loader2 size={15} className="animate-spin" /> : <Check size={15} />}
                  {wanted.length ? t('mat_take', { n: wanted.length }) : t('mat_all_there')}
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function Row({ r, t, pick, on, onToggle }) {
  const body = (
    <>
      <span className="min-w-0 flex-1">
        <b className="block text-[14px] leading-[19px] font-semibold text-ink break-words">{r.name}</b>
        <span className="block text-[13px] leading-[18px] text-ink">{packText(r, num)}</span>
        <span className="block text-[12px] leading-4 text-ink-muted break-words">
          {r.packs.length > 0 && `${t('mat_need', { v: `${num(r.amount)} ${unitText(r.unit)}` })}. `}{r.why.join('; ')}
        </span>
      </span>
      <span className="shrink-0 text-right">
        {r.cost_net != null && <span className="block text-[13px] tabular-nums text-ink-muted">{fmtEur(r.cost_net)}</span>}
        {r.estimated && <Tag tone="warn" className="!h-[19px] !text-[12px] lg:text-[11.5px]">{t('mat_estimated')}</Tag>}
      </span>
    </>
  );
  const cls = 'flex items-start gap-3 w-full px-3 py-2.5 text-left';
  if (!pick) return <li className={cls} data-testid="mat-row">{body}</li>;
  return (
    <li data-testid="mat-row">
      <label className={`${cls} ${r.added ? 'opacity-60' : 'cursor-pointer'}`}>
        <input type="checkbox" className="w-5 h-5 mt-0.5 shrink-0 accent-teal" checked={r.added || on} disabled={r.added} onChange={onToggle} />
        {body}
      </label>
    </li>
  );
}
