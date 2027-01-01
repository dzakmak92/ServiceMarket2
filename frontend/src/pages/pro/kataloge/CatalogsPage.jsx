import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import { AlertCircle, ArrowLeft, FileUp, Loader2, Percent, Plus, RotateCw, Trash2 } from 'lucide-react';
import api, { formatError } from '../../../api/client';
import { useLang } from '../../../contexts/LangContext';
import NumberField from '../../../components/NumberField';
import SkeletonList from '../../../components/motion/SkeletonList';
import { fmtDate, fmtNum } from '../../../utils/money';
import { Tag } from '../arbeit/ui';
import { SetBox } from '../einstellungen/ui';
import ImportPanel, { Reasons } from './ImportPanel';
import DiscountPanel from './DiscountPanel';

/**
 * Artikelkataloge (/settings/artikelkataloge): the wholesalers' catalogues.
 *
 * One box per supplier with its price date, how many articles it has and the
 * business's own Aufschlag; under it the import (ImportPanel) or the discount
 * groups (DiscountPanel). The files are read in the browser (src/datanorm);
 * the server gets rows. Articles are picked with ArticlePicker in the
 * calculation, the quote and the material list of a job.
 *
 * API: backend/routes/catalog_routes.py.
 */

const BTN = 'inline-flex items-center justify-center gap-1.5 min-h-[40px] px-3 rounded-[10px] border '
  + 'border-sm-border bg-paper text-[13px] font-semibold text-ink hover:bg-cream-soft disabled:opacity-50';

function NewCatalog({ t, onDone, onCancel, busy, setBusy }) {
  const [name, setName] = useState('');
  const [pct, setPct] = useState(null);
  const [error, setError] = useState('');
  const save = async (e) => {
    e.preventDefault();
    if (!name.trim() || busy) return;
    setBusy(true); setError('');
    try {
      const { data } = await api.post('/api/catalogs', { supplier: name.trim(), markup_pct: pct });
      onDone(data);
    } catch (err) { setError(formatError(err)); } finally { setBusy(false); }
  };
  return (
    <SetBox title={t('b5da_new_title')} testid="cat-new">
      <form onSubmit={save} className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_170px]">
        <label className="grid gap-1 text-[12.5px] font-semibold text-ink-muted">
          {t('b5da_supplier')}
          <input className="input" value={name} maxLength={120} autoFocus required placeholder={t('b5da_supplier_ph')}
                 onChange={(e) => setName(e.target.value)} data-testid="cat-new-name" />
        </label>
        <label className="grid gap-1 text-[12.5px] font-semibold text-ink-muted">
          {t('b5da_markup')}
          <NumberField className="input" min={0} max={500} value={pct} onChange={setPct} data-testid="cat-new-markup" />
        </label>
        <p className="sm:col-span-2 text-[12.5px] leading-[17px] text-ink-muted">{t('b5da_markup_hint')}</p>
        {error && <p role="alert" className="sm:col-span-2 text-[13px] text-red-warn">{error}</p>}
        <div className="sm:col-span-2 flex flex-wrap gap-2">
          <button type="submit" className="btn-primary" disabled={busy || !name.trim()} data-testid="cat-new-save">
            {busy ? <Loader2 size={16} className="animate-spin" /> : <Plus size={16} />}{t('b5da_create')}
          </button>
          {onCancel && <button type="button" className="btn-ghost" onClick={onCancel}>{t('cancel')}</button>}
        </div>
      </form>
    </SetBox>
  );
}

function CatalogBox({ c, t, limits, others, open, setOpen, reload }) {
  const [pct, setPct] = useState(c.markup_pct);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const last = c.last_import;
  const skipped = last ? Object.values(last.report || {}).reduce((a, b) => a + b, 0) : 0;

  const savePct = async () => {
    if (pct === c.markup_pct) return;
    setError('');
    try {
      await api.patch(`/api/catalogs/${c.id}`, { markup_pct: pct });
      toast.success(t('b5da_saved')); reload(true);
    } catch (e) { setError(formatError(e)); }
  };
  const remove = async () => {
    if (!window.confirm(t('b5da_delete_confirm', { s: c.supplier, n: fmtNum(c.article_count) }))) return;
    setBusy('delete'); setError('');
    try {
      await api.delete(`/api/catalogs/${c.id}`);
      toast.success(t('b5da_deleted', { s: c.supplier })); reload(true);
    } catch (e) { setError(formatError(e)); setBusy(''); }
  };
  const giveUp = async () => {
    if (!window.confirm(t(c.running.mode === 'update' ? 'b5da_discard_confirm_update' : 'b5da_discard_confirm'))) return;
    setBusy('discard'); setError('');
    try { await api.delete(`/api/catalogs/${c.id}/imports/${c.running.id}`); reload(true); } catch (e) { setError(formatError(e)); }
    setBusy('');
  };

  return (
    <SetBox testid={`cat-${c.id}`}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="font-headings font-bold text-[17px] leading-6 text-ink break-words">{c.supplier}</h2>
          <p className="text-[13px] text-ink-muted" data-testid={`cat-${c.id}-facts`}>
            {c.article_count
              ? [t('b5da_n_articles', { n: fmtNum(c.article_count) }),
                c.price_date && t('b5da_price_date', { d: fmtDate(c.price_date) }),
                c.imported_at && t('b5da_imported', { d: fmtDate(c.imported_at) })].filter(Boolean).join(' · ')
              : t('b5da_no_articles')}
          </p>
        </div>
        {c.running && open !== 'import' && <Tag tone="warn" testid={`cat-${c.id}-running`}>{t('b5da_unfinished')}</Tag>}
      </div>

      {c.running && open !== 'import' && (
        <div className="mt-3 rounded-[12px] bg-[#fbebcb] text-[#7a4a10] px-3 py-2.5 text-[13px] leading-[18px]">
          <p>{t('b5da_unfinished_text', { a: c.running.next_seq, b: c.running.total_batches })}</p>
          <div className="flex flex-wrap gap-x-4 gap-y-1 mt-1.5 font-semibold">
            <button type="button" className="underline min-h-[32px]" onClick={() => setOpen('import')} data-testid={`cat-${c.id}-resume`}>{t('b5da_resume')}</button>
            <button type="button" className="underline min-h-[32px]" onClick={giveUp} disabled={!!busy} data-testid={`cat-${c.id}-discard`}>{t('b5da_discard')}</button>
          </div>
        </div>
      )}

      <div className="mt-3 flex flex-wrap items-end gap-2">
        <label className="grid gap-1 text-[12.5px] font-semibold text-ink-muted w-[128px]">
          {t('b5da_markup')}
          <NumberField className="input !h-10" min={0} max={500} value={pct} onChange={setPct} onBlur={savePct}
                       data-testid={`cat-${c.id}-markup`} />
        </label>
        <button type="button" className={BTN} aria-expanded={open === 'import'} data-testid={`cat-${c.id}-import`}
                onClick={() => setOpen(open === 'import' ? '' : 'import')}>
          <FileUp size={15} aria-hidden="true" />{t(c.article_count ? 'b5da_import_again' : 'b5da_import')}
        </button>
        {(c.article_count > 0 || last) && (
          <button type="button" className={BTN} aria-expanded={open === 'discounts'} data-testid={`cat-${c.id}-discounts`}
                  onClick={() => setOpen(open === 'discounts' ? '' : 'discounts')}>
            <Percent size={15} aria-hidden="true" />{t('b5da_discounts')}
          </button>
        )}
        <button type="button" className={`${BTN} text-red-warn sm:ml-auto`} onClick={remove} disabled={!!busy} data-testid={`cat-${c.id}-delete`}>
          {busy === 'delete' ? <Loader2 size={15} className="animate-spin" /> : <Trash2 size={15} aria-hidden="true" />}{t('b5da_delete')}
        </button>
      </div>
      {error && <p role="alert" className="mt-2 text-[13px] text-red-warn">{error}</p>}

      {open === 'import' && <ImportPanel c={c} t={t} limits={limits} others={others} onDone={() => { setOpen(''); reload(true); }} onClose={() => { setOpen(''); reload(true); }} />}
      {open === 'discounts' && <DiscountPanel c={c} t={t} />}

      {last && !open && (
        <div className="mt-3 pt-3 text-[12.5px] leading-[18px] text-ink-muted" style={{ borderTop: '1px solid #e6d6b8' }}>
          <p data-testid={`cat-${c.id}-last`}>
            {t('b5da_last_import', { d: fmtDate(last.finished_at), a: fmtNum(last.added), c: fmtNum(last.changed), r: fmtNum(last.removed) })}
            {last.not_found > 0 && ` ${t('b5da_last_not_found', { n: fmtNum(last.not_found) })}`}
          </p>
          {skipped > 0 && (
            <details className="mt-1">
              <summary className="cursor-pointer font-semibold min-h-[28px]">{t('b5da_notes_n', { n: fmtNum(skipped) })}</summary>
              <Reasons t={t} report={last.report} />
            </details>
          )}
        </div>
      )}
    </SetBox>
  );
}

export default function CatalogsPage() {
  const { t } = useLang();
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [adding, setAdding] = useState(false);
  const [open, setOpen] = useState({ id: '', what: '' });
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (quiet) => {
    if (!quiet) { setData(null); setError(''); }
    try { setData((await api.get('/api/catalogs')).data); setError(''); } catch (e) { setError(formatError(e)); }
  }, []);
  useEffect(() => { load(); }, [load]);

  const cats = data?.catalogs || [];
  const created = async (c) => {
    setAdding(false); await load(true); setOpen({ id: c.id, what: 'import' });
  };

  return (
    <div className="min-h-screen bg-cream pb-32 md:pb-24" data-testid="catalogs-page">
      <div className="page-container py-6 max-w-3xl">
        <Link to="/settings" className="inline-flex items-center gap-1.5 text-sm text-ink-muted hover:text-ink mb-3" data-testid="cat-back">
          <ArrowLeft size={15} />{t('rch_back')}
        </Link>
        <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
          <div className="min-w-0">
            <h1 className="text-3xl font-headings font-bold text-ink break-words">{t('b5da_title')}</h1>
            <p className="text-ink-muted text-sm mt-1">{t('b5da_subtitle')}</p>
          </div>
          {cats.length > 0 && !adding && (
            <button type="button" className="btn-primary" onClick={() => setAdding(true)}
                    disabled={cats.length >= data.limits.catalogs} data-testid="cat-add">
              <Plus size={16} />{t('b5da_add')}
            </button>
          )}
        </div>

        {error && (
          <div role="alert" className="card mb-4 flex items-start gap-3" data-testid="cat-error">
            <AlertCircle size={18} className="text-red-warn shrink-0 mt-0.5" />
            <p className="flex-1 min-w-0 text-[13.5px] text-ink">{t('b5da_load_failed')} {error}</p>
            <button type="button" className={BTN} onClick={() => load()} data-testid="cat-retry"><RotateCw size={14} />{t('ui_retry')}</button>
          </div>
        )}
        {!data && !error && <SkeletonList rows={3} testId="cat-loading" />}

        {data && (
          <div className="grid gap-4">
            {!cats.length && !adding && (
              <div className="card-lg hover:shadow-none text-center" data-testid="cat-empty">
                <p className="font-headings font-bold text-[17px] text-ink">{t('b5da_empty_title')}</p>
                <p className="text-[13.5px] leading-5 text-ink-muted mt-1.5 max-w-md mx-auto">{t('b5da_empty_text')}</p>
                <button type="button" className="btn-primary mt-4" onClick={() => setAdding(true)} data-testid="cat-empty-add">
                  <Plus size={16} />{t('b5da_add')}
                </button>
              </div>
            )}
            {adding && <NewCatalog t={t} busy={busy} setBusy={setBusy} onDone={created} onCancel={() => setAdding(false)} />}
            {cats.map((c) => (
              <CatalogBox key={`${c.id}-${c.markup_pct}`} c={c} t={t} limits={data.limits} others={data.used - c.article_count} reload={load}
                          open={open.id === c.id ? open.what : ''} setOpen={(what) => setOpen({ id: c.id, what })} />
            ))}
            {cats.length > 0 && (
              <p className="text-[12.5px] text-ink-muted mx-1" data-testid="cat-used">
                {t('b5da_used', { n: fmtNum(data.used), max: fmtNum(data.limits.articles) })}
              </p>
            )}
            <details className="card text-[13px] leading-5 text-ink-muted" data-testid="cat-formats">
              <summary className="cursor-pointer font-semibold text-ink min-h-[28px]">{t('b5da_formats')}</summary>
              <ul className="list-disc pl-5 mt-2 grid gap-1.5">
                {[1, 2, 3, 4, 5, 6].map((n) => <li key={n}>{t(`b5da_formats_${n}`, { n: fmtNum(data.limits.long_text) })}</li>)}
              </ul>
            </details>
          </div>
        )}
      </div>
    </div>
  );
}
