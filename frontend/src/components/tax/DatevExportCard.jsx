import React, { useCallback, useEffect, useState } from 'react';
import { FileDown, FileSpreadsheet, Loader2, AlertCircle, Settings } from 'lucide-react';
import api from '../../api/client';
import LoadError from '../LoadError';
import useUnsavedGuard from '../../hooks/useUnsavedGuard';
import { showError } from '../../utils/showError';
import { downloadFile } from '../../utils/downloadFile';

/* The DATEV card on the tax reports tab.

   The Buchungsstapel needs the accountant's choices — chart of accounts,
   Berater-/Mandantennummer and, for Austrian invoices, the revenue accounts —
   so the settings sit next to the download. The form lists only the tax
   classes the selected year actually books to, with the default each would
   use, so a German pro on SKR03 has nothing to fill in. */
export default function DatevExportCard({ year, t }) {
  const [quarter, setQuarter] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(null);
  const [classes, setClasses] = useState([]);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [loadError, setLoadError] = useState(null);
  const [touched, setTouched] = useState(false);
  useUnsavedGuard(touched);

  const load = useCallback(async () => {
    setLoadError(null);
    try {
      const { data } = await api.get('/api/tax/datev-settings', { params: { year } });
      const s = data.settings || {};
      setForm({
        skr: s.skr || '03',
        berater: s.berater ?? '',
        mandant: s.mandant ?? '',
        debitor: s.debitor || '10000',
        accounts: { ...(s.accounts || {}) },
      });
      setClasses(data.classes || []);
      setTouched(false);
    } catch (e) {
      setLoadError(e);
    }
  }, [year]);

  useEffect(() => { load(); }, [load]);

  const download = async () => {
    setBusy(true);
    setError('');
    const q = quarter ? `&quarter=${quarter.slice(1)}` : '';
    const err = await downloadFile(`/api/tax/exports/datev.csv?year=${year}${q}`,
      `EXTF_Buchungsstapel_${year}.csv`);
    setBusy(false);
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
      const accounts = Object.fromEntries(
        Object.entries(form.accounts).filter(([, v]) => String(v || '').trim()));
      await api.put('/api/tax/datev-settings', {
        skr: form.skr,
        berater: form.berater === '' ? null : Number(form.berater),
        mandant: form.mandant === '' ? null : Number(form.mandant),
        debitor: String(form.debitor || '10000').trim(),
        accounts,
      });
      setSaved(true);
      await load();
    } catch (e) {
      setError(showError(e));
    } finally {
      setSaving(false);
    }
  };

  const set = (k, v) => { setSaved(false); setTouched(true); setForm((f) => ({ ...f, [k]: v })); };
  const setAcct = (k, v) => {
    setSaved(false); setTouched(true);
    setForm((f) => ({ ...f, accounts: { ...f.accounts, [k]: v.replace(/[^0-9]/g, '') } }));
  };
  const hasAt = classes.some((c) => c.key.startsWith('AT:'));

  return (
    <div className="card-lg border-l-4 border-teal" data-testid="datev-export-card">
      <div className="flex items-center gap-2 mb-1">
        <FileSpreadsheet size={14} className="text-teal" />
        <p className="text-sm font-headings font-bold text-ink">{t('tax_datev_title')}</p>
        <span className="ml-auto text-xs font-bold tracking-wide px-2 py-0.5 rounded-full bg-teal/10 text-teal uppercase">EXTF 700</span>
      </div>
      <p className="text-xs text-ink-muted mb-3">{t('einv_datev_help')}</p>

      <div className="flex items-center gap-2 mb-3 flex-wrap">
        <span className="text-xs text-ink-muted">{t('tax_datev_period')}:</span>
        {['', 'Q1', 'Q2', 'Q3', 'Q4'].map((q) => (
          <button
            key={q || 'year'}
            type="button"
            onClick={() => setQuarter(q)}
            className={`px-3 min-h-[44px] md:min-h-0 py-1 rounded-[8px] text-xs font-semibold transition-colors ${quarter === q ? 'bg-teal text-paper' : 'bg-cream-soft text-ink-soft hover:bg-cream'}`}
            data-testid={q ? `datev-period-${q}` : 'datev-period-full'}
          >{q || t('tax_datev_full_year').replace('{y}', year)}</button>
        ))}
      </div>

      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={download}
          disabled={busy}
          className="btn-primary inline-flex items-center gap-1 text-xs"
          data-testid="datev-full-export-btn"
        >
          {busy ? <Loader2 size={12} className="animate-spin" /> : <FileDown size={12} />} {t('tax_datev_btn_full')}
        </button>
        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          className="btn-ghost inline-flex items-center gap-1 text-xs"
          data-testid="datev-settings-toggle"
          aria-expanded={open}
        >
          <Settings size={12} /> {t('einv_datev_settings')}
        </button>
      </div>

      {error && (
        <p className="mt-3 text-xs text-red-text flex items-start gap-1" role="alert" data-testid="datev-error">
          <AlertCircle size={12} className="mt-0.5 shrink-0" /> <span>{error}</span>
        </p>
      )}

      {open && !form && loadError && <LoadError compact error={loadError} onRetry={load} className="mt-3" />}
      {open && form && (
        <div className="mt-3 space-y-3 border-t border-cream pt-3" data-testid="datev-settings">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            <label className="text-xs text-ink-soft">
              {t('einv_datev_skr')}
              <select className="sm-input w-full mt-0.5 text-sm" value={form.skr}
                      onChange={(e) => set('skr', e.target.value)} data-testid="datev-skr">
                <option value="03">SKR03</option>
                <option value="04">SKR04</option>
              </select>
            </label>
            <label className="text-xs text-ink-soft">
              {t('einv_datev_debitor')}
              <input className="sm-input w-full mt-0.5 text-sm" inputMode="numeric" value={form.debitor}
                     onChange={(e) => set('debitor', e.target.value.replace(/[^0-9]/g, ''))}
                     data-testid="datev-debitor" />
            </label>
            <label className="text-xs text-ink-soft">
              {t('einv_datev_berater')}
              <input className="sm-input w-full mt-0.5 text-sm" inputMode="numeric" value={form.berater}
                     onChange={(e) => set('berater', e.target.value.replace(/[^0-9]/g, ''))}
                     data-testid="datev-berater" />
            </label>
            <label className="text-xs text-ink-soft">
              {t('einv_datev_mandant')}
              <input className="sm-input w-full mt-0.5 text-sm" inputMode="numeric" value={form.mandant}
                     onChange={(e) => set('mandant', e.target.value.replace(/[^0-9]/g, ''))}
                     data-testid="datev-mandant" />
            </label>
          </div>
          <p className="text-xs text-ink-muted">{t('einv_datev_empty_hint')}</p>

          <div>
            <p className="text-xs font-semibold text-ink mb-1">{t('einv_datev_accounts')}</p>
            {hasAt && <p className="text-xs text-ink-muted mb-2">{t('einv_datev_accounts_help')}</p>}
            {classes.length === 0 && <p className="text-xs text-ink-muted">{t('einv_datev_no_classes')}</p>}
            <div className="space-y-1.5">
              {classes.map((c) => (
                <label key={c.key} className="flex items-center gap-2 text-xs text-ink-soft">
                  <span className="flex-1 min-w-0">
                    {c.label} <span className="text-ink-muted">({c.key.split(':')[0]})</span>
                  </span>
                  <input
                    className="sm-input w-24 text-sm"
                    inputMode="numeric"
                    value={form.accounts[c.key] || ''}
                    placeholder={c.default || ''}
                    onChange={(e) => setAcct(c.key, e.target.value)}
                    data-testid={`datev-acct-${c.key}`}
                    aria-label={c.label}
                  />
                </label>
              ))}
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button type="button" className="btn-primary text-xs inline-flex items-center gap-1"
                    onClick={save} disabled={saving} data-testid="datev-settings-save">
              {saving && <Loader2 size={12} className="animate-spin" />} {t('einv_datev_save')}
            </button>
            {saved && <span className="text-xs text-teal" data-testid="datev-settings-saved">{t('einv_datev_saved')}</span>}
          </div>
        </div>
      )}

      <p className="text-xs text-ink-muted mt-3 leading-relaxed">{t('einv_datev_note')}</p>
    </div>
  );
}
