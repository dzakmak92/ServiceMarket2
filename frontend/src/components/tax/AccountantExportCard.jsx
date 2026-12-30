import React, { useState } from 'react';
import { FileArchive, FileDown, Loader2, AlertCircle } from 'lucide-react';
import { downloadFile } from '../../utils/downloadFile';

/* The accountant ZIP (W3-BOOKS): for one month, quarter or year the
   archived invoice PDFs, the receipts and CSV journals. The CSV layout is
   our own, documented in the ZIP's LIESMICH.txt — it is not a BMD, RZL or
   DATEV import format, and the card says so. */

const MONTHS = Array.from({ length: 12 }, (_, i) => i + 1);

export default function AccountantExportCard({ year, t }) {
  const [kind, setKind] = useState('quarter');
  const [number, setNumber] = useState('1');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const download = async () => {
    setBusy(true); setError('');
    let q = '';
    let slug = String(year);
    if (kind === 'month') {
      q = `&month=${number}`;
      slug = `${year}-${String(number).padStart(2, '0')}`;
    } else if (kind === 'quarter') {
      q = `&quarter=${number}`;
      slug = `${year}-Q${number}`;
    }
    const err = await downloadFile(`/api/tax/exports/accountant.zip?year=${year}${q}`,
      `Buchhaltung-${slug}.zip`);
    setBusy(false);
    if (err) setError(err);
  };

  const choices = kind === 'month' ? MONTHS : [1, 2, 3, 4];

  return (
    <div className="card-lg border-l-4 border-teal" data-testid="accountant-export-card">
      <div className="flex items-center gap-2 mb-1">
        <FileArchive size={14} className="text-teal" />
        <p className="text-sm font-headings font-bold text-ink">{t('w3b_export_title')}</p>
        <span className="ml-auto text-[10px] font-bold tracking-wide px-2 py-0.5 rounded-full bg-cream-soft text-ink-soft uppercase">
          {t('w3b_export_badge')}</span>
      </div>
      <p className="text-xs text-ink-muted mb-1">{t('w3b_export_help')}</p>
      <p className="text-[11px] text-amber-deep mb-3" data-testid="accountant-export-generic">
        {t('w3b_export_generic')}</p>

      <div className="flex items-end gap-2 flex-wrap">
        <label className="block">
          <span className="text-xs text-ink-muted">{t('w3b_locks_kind')}</span>
          <select className="input" value={kind}
                  onChange={(e) => { setKind(e.target.value); setNumber('1'); }}
                  data-testid="accountant-export-kind">
            <option value="quarter">{t('w3b_locks_quarter')}</option>
            <option value="month">{t('w3b_locks_month')}</option>
            <option value="year">{t('w3b_export_year', { year })}</option>
          </select>
        </label>
        {kind !== 'year' && (
          <label className="block">
            <span className="text-xs text-ink-muted">{t('w3b_locks_period')}</span>
            <select className="input" value={number} onChange={(e) => setNumber(e.target.value)}
                    data-testid="accountant-export-number">
              {choices.map((n) => (
                <option key={n} value={n}>
                  {kind === 'quarter' ? `Q${n}/${year}` : `${String(n).padStart(2, '0')}/${year}`}
                </option>
              ))}
            </select>
          </label>
        )}
        <button type="button" className="btn-primary inline-flex items-center gap-1 text-xs"
                onClick={download} disabled={busy} data-testid="accountant-export-btn">
          {busy ? <Loader2 size={12} className="animate-spin" /> : <FileDown size={12} />}
          {' '}{t('w3b_export_btn')}
        </button>
      </div>

      {error && (
        <p className="mt-3 text-xs text-red-700 flex items-start gap-1" role="alert"
           data-testid="accountant-export-error">
          <AlertCircle size={12} className="mt-0.5 shrink-0" /> <span>{error}</span>
        </p>
      )}
    </div>
  );
}
