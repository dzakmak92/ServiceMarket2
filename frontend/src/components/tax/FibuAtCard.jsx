import React, { useCallback, useEffect, useState } from 'react';
import { AlertCircle, FileDown, FileSpreadsheet, Info, Loader2, Settings } from 'lucide-react';
import api, { formatError } from '../../api/client';
import { downloadFile } from '../../utils/downloadFile';
import { KINDS, downloadPath, missing, onlyDigits, toForm } from '../../utils/fibuAt';

/* BMD and RZL import files, for Austrian businesses, next to the DATEV card.

   The accounts and tax codes are the adviser's; the form lists only what the
   selected year books, with the default where the vendor's documentation
   gives one. The downloads use what is saved, not what is on screen. */

function Field({ label, hint, value, onChange, testId, placeholder, max }) {
  return (
    <label className="text-xs text-ink-soft block">
      {label}
      <input className="sm-input w-full mt-0.5 text-sm" inputMode="numeric" value={value || ''}
             placeholder={placeholder || ''} data-testid={testId}
             onChange={(e) => onChange(onlyDigits(e.target.value, max))} />
      {hint && <span className="block text-[11px] text-ink-muted mt-0.5">{hint}</span>}
    </label>
  );
}

export default function FibuAtCard({ year, t }) {
  const [data, setData] = useState(null);
  const [form, setForm] = useState(null);
  const [loadError, setLoadError] = useState('');
  const [error, setError] = useState('');
  const [quarter, setQuarter] = useState('');
  const [busy, setBusy] = useState('');
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [renumber, setRenumber] = useState(false);

  const load = useCallback(async () => {
    setLoadError('');
    try {
      const { data: d } = await api.get('/api/tax/fibu-settings', { params: { year } });
      setData(d);
      setForm(toForm(d.settings));
      return true;
    } catch (e) {
      setLoadError(formatError(e));
      return false;
    }
  }, [year]);

  useEffect(() => { load(); }, [load]);

  const download = async (kind) => {
    setBusy(kind);
    setError('');
    const err = await downloadFile(downloadPath(kind, year, quarter), `${kind}-${year}.csv`);
    setBusy('');
    if (err) {
      setError(err);
      setOpen(true);
    }
  };

  const save = async () => {
    setSaving(true);
    setError('');
    setSaved(false);
    try {
      await api.put('/api/tax/fibu-settings', { ...form, renumber });
      setRenumber(false);
      if (await load()) setSaved(true);
    } catch (e) {
      setError(formatError(e));
    } finally {
      setSaving(false);
    }
  };

  const set = (k, v) => { setSaved(false); setForm((f) => ({ ...f, [k]: v })); };
  const setIn = (map, k, v) => {
    setSaved(false);
    setForm((f) => ({ ...f, [map]: { ...f[map], [k]: v } }));
  };

  const title = (
    <div className="flex items-center gap-2 mb-1">
      <FileSpreadsheet size={14} className="text-teal" />
      <p className="text-sm font-headings font-bold text-ink">{t('b5bm_title')}</p>
      {data?.saved && (
        <span className="ml-auto text-[10px] font-bold tracking-wide px-2 py-0.5 rounded-full bg-teal/10 text-teal uppercase"
              data-testid="fibu-system-badge">{data.settings.system}</span>
      )}
    </div>
  );

  if (!data || !form) {
    return (
      <div className="card-lg border-l-4 border-teal" data-testid="fibu-card">
        {title}
        {loadError ? (
          <div className="text-xs text-red-700" role="alert" data-testid="fibu-load-error">
            <p className="flex items-start gap-1"><AlertCircle size={12} className="mt-0.5 shrink-0" /> <span>{loadError}</span></p>
            <button type="button" onClick={load} className="btn-ghost text-xs mt-2">{t('b5bm_retry')}</button>
          </div>
        ) : (
          <p className="text-xs text-ink-muted flex items-center gap-1" data-testid="fibu-loading">
            <Loader2 size={12} className="animate-spin" /> {t('b5bm_loading')}
          </p>
        )}
      </div>
    );
  }

  const isRzl = form.system === 'rzl';
  const gaps = missing(form, data);
  const symbols = data.symbol_defaults[form.system];
  const nothing = data.treatments.length === 0 && data.categories.length === 0;

  return (
    <div className="card-lg border-l-4 border-teal" data-testid="fibu-card">
      {title}
      <p className="text-xs text-ink-muted mb-2">{t('b5bm_help')}</p>
      <p className="text-xs text-ink bg-amber/15 rounded-[8px] px-3 py-2 mb-3 flex items-start gap-1.5" data-testid="fibu-test-first">
        <Info size={13} className="mt-0.5 shrink-0" /> <span className="font-semibold">{t('b5bm_test_first')}</span>
      </p>

      {data.saved ? (
        <>
          <div className="flex items-center gap-2 mb-3 flex-wrap">
            <span className="text-xs text-ink-muted">{t('b5bm_period')}:</span>
            {['', 'Q1', 'Q2', 'Q3', 'Q4'].map((q) => (
              <button key={q || 'year'} type="button" onClick={() => setQuarter(q)} aria-pressed={quarter === q}
                      className={`px-3 py-1 rounded-[8px] text-xs font-semibold transition-colors ${quarter === q ? 'bg-teal text-paper' : 'bg-cream-soft text-ink-soft hover:bg-cream'}`}
                      data-testid={q ? `fibu-period-${q}` : 'fibu-period-full'}
              >{q || t('b5bm_year', { year })}</button>
            ))}
          </div>
          <p className="text-[11px] text-ink-muted mb-1.5">{t('b5bm_order')}</p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {KINDS.map((k, i) => (
              <button key={k} type="button" onClick={() => download(k)} disabled={!!busy}
                      className="btn-ghost inline-flex items-center gap-1.5 text-xs justify-start"
                      data-testid={`fibu-dl-${k}`}>
                {busy === k ? <Loader2 size={12} className="animate-spin" /> : <FileDown size={12} />}
                {i + 1}. {t(`b5bm_file_${k}`)}
              </button>
            ))}
          </div>
        </>
      ) : (
        <p className="text-xs text-ink-soft mb-1" data-testid="fibu-empty">{t('b5bm_not_set_up')}</p>
      )}

      <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open}
              className={`${data.saved ? 'btn-ghost' : 'btn-primary'} inline-flex items-center gap-1 text-xs mt-3`}
              data-testid="fibu-settings-toggle">
        <Settings size={12} /> {t(data.saved ? 'b5bm_settings' : 'b5bm_set_up')}
      </button>

      {error && (
        <p className="mt-3 text-xs text-red-700 flex items-start gap-1" role="alert" data-testid="fibu-error">
          <AlertCircle size={12} className="mt-0.5 shrink-0" /> <span className="min-w-0 break-words">{error}</span>
        </p>
      )}

      {open && (
        <div className="mt-3 space-y-4 border-t border-cream pt-3" data-testid="fibu-settings">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            <label className="text-xs text-ink-soft">
              {t('b5bm_system')}
              <select className="sm-input w-full mt-0.5 text-sm" value={form.system}
                      onChange={(e) => set('system', e.target.value)} data-testid="fibu-system">
                <option value="bmd">BMD</option>
                <option value="rzl">RZL</option>
              </select>
            </label>
            {!isRzl && (
              <label className="text-xs text-ink-soft">
                {t('b5bm_layout')}
                <select className="sm-input w-full mt-0.5 text-sm" value={form.layout}
                        onChange={(e) => set('layout', e.target.value)} data-testid="fibu-layout">
                  <option value="ntcs">BMD NTCS</option>
                  <option value="pr08">BMD 5.5 (PR08A)</option>
                </select>
              </label>
            )}
          </div>
          <p className="text-[11px] text-ink-muted" data-testid="fibu-format-note">
            {t(isRzl ? 'b5bm_note_rzl' : form.layout === 'ntcs' ? 'b5bm_note_ntcs' : 'b5bm_note_pr08')}
          </p>

          <div>
            <p className="text-xs font-semibold text-ink mb-1">{t('b5bm_accounts')}</p>
            <p className="text-[11px] text-ink-muted mb-2">{t('b5bm_accounts_help')}</p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              <Field label={t('b5bm_customer_start')} hint={t('b5bm_customer_start_hint')} value={form.customer_start}
                     onChange={(v) => set('customer_start', v)} testId="fibu-customer-start" />
              <Field label={t('b5bm_collective')} hint={t('b5bm_collective_hint')} value={form.collective}
                     onChange={(v) => set('collective', v)} testId="fibu-collective" />
              <Field label={t('b5bm_bank')} value={form.bank} onChange={(v) => set('bank', v)} testId="fibu-bank" />
              <Field label={t('b5bm_cash')} value={form.cash} onChange={(v) => set('cash', v)} testId="fibu-cash" />
            </div>
          </div>

          {nothing && <p className="text-[11px] text-ink-muted" data-testid="fibu-nothing">{t('b5bm_nothing', { year })}</p>}

          {data.treatments.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-ink mb-1">{t('b5bm_revenue_title')}</p>
              <p className="text-[11px] text-ink-muted mb-2">{t(isRzl ? 'b5bm_codes_help_rzl' : 'b5bm_codes_help_bmd')}</p>
              <div className="space-y-3">
                {data.treatments.map((x) => (
                  <fieldset key={x.key} className="border-t border-cream pt-2">
                    <legend className="text-xs text-ink pr-2">{x.label}</legend>
                    <div className={`grid gap-2 ${isRzl ? 'grid-cols-3' : 'grid-cols-2'}`}>
                      <Field label={t('b5bm_revenue')} value={form.revenue[x.key]} testId={`fibu-rev-${x.key}`}
                             onChange={(v) => setIn('revenue', x.key, v)} />
                      {isRzl ? (
                        <>
                          <Field label={t('b5bm_rzl_key')} value={form.rzl_keys[x.key]} max={2}
                                 placeholder={x.rzl_default === '%' ? t('b5bm_rate') : x.rzl_default}
                                 testId={`fibu-key-${x.key}`} onChange={(v) => setIn('rzl_keys', x.key, v)} />
                          <Field label={t('b5bm_rzl_special')} value={form.rzl_special[x.key]} max={2}
                                 placeholder={x.rzl_special_default}
                                 testId={`fibu-special-${x.key}`} onChange={(v) => setIn('rzl_special', x.key, v)} />
                        </>
                      ) : (
                        <Field label={t('b5bm_bmd_code')} value={form.bmd_codes[x.key]} max={2}
                               placeholder={x.bmd_default}
                               testId={`fibu-code-${x.key}`} onChange={(v) => setIn('bmd_codes', x.key, v)} />
                      )}
                    </div>
                  </fieldset>
                ))}
              </div>
            </div>
          )}

          {data.categories.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-ink mb-1">{t('b5bm_expense_title')}</p>
              <p className="text-[11px] text-ink-muted mb-2">{t('b5bm_expense_help')}</p>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                {data.categories.map((c) => (
                  <Field key={c} label={c} value={form.expense[c]} testId={`fibu-exp-${c}`}
                         onChange={(v) => setIn('expense', c, v)} />
                ))}
              </div>
            </div>
          )}

          <div>
            <p className="text-xs font-semibold text-ink mb-1">{t('b5bm_symbols')}</p>
            <div className="grid grid-cols-3 gap-2">
              {[['invoices', 'b5bm_sym_invoices'], ['bank', 'b5bm_bank'], ['cash', 'b5bm_cash']].map(([k, label]) => (
                <label key={k} className="text-xs text-ink-soft flex flex-col justify-end">
                  {t(label)}
                  <input className="sm-input w-full mt-0.5 text-sm uppercase" maxLength={2} placeholder={symbols[k]}
                         value={form.symbols[k] || ''} data-testid={`fibu-sym-${k}`}
                         onChange={(e) => setIn('symbols', k, e.target.value.replace(/[^A-Za-z0-9]/g, '').toUpperCase())} />
                </label>
              ))}
            </div>
          </div>

          {data.customer_accounts > 0 && (
            <label className="flex items-start gap-2 text-xs text-ink-soft">
              <input type="checkbox" className="mt-0.5" checked={renumber} data-testid="fibu-renumber"
                     onChange={(e) => { setSaved(false); setRenumber(e.target.checked); }} />
              <span>{t('b5bm_renumber', { n: data.customer_accounts })}</span>
            </label>
          )}

          {gaps.length > 0 && (
            <div className="text-[11px] text-ink-soft" data-testid="fibu-gaps">
              <p className="font-semibold">{t('b5bm_missing')}</p>
              <ul className="list-disc pl-4">
                {gaps.map((g) => <li key={g.key + (g.name || '')}>{t(g.key)}{g.name ? `: ${g.name}` : ''}</li>)}
              </ul>
            </div>
          )}

          <div className="flex items-center gap-2">
            <button type="button" className="btn-primary text-xs inline-flex items-center gap-1"
                    onClick={save} disabled={saving} data-testid="fibu-save">
              {saving && <Loader2 size={12} className="animate-spin" />} {t('b5bm_save')}
            </button>
            {saved && <span className="text-xs text-teal" role="status" data-testid="fibu-saved">{t('b5bm_saved')}</span>}
          </div>
        </div>
      )}

      <p className="text-[10px] text-ink-muted mt-3 leading-relaxed">{t('b5bm_note')}</p>
    </div>
  );
}
