import React, { useState } from 'react';
import { FileArchive, FileDown, Loader2, AlertCircle } from 'lucide-react';
import api, { formatError } from '../../api/client';
import { downloadFile } from '../../utils/downloadFile';
import { exportFileName, exportParams } from '../../utils/periodLocks';

/* The accountant ZIP (W3-BOOKS): for one month, quarter or year the
   archived invoice PDFs, the receipts and CSV journals. The CSV layout is
   our own, documented in the ZIP's LIESMICH.txt — it is not a BMD, RZL or
   DATEV import format, and the card says so.

   The server stores the ZIP and answers with a short-lived link: receipt
   photos make it bigger than a function may answer directly. Where no
   storage is configured (a local setup) it answers 503 storage_unavailable
   and the card asks for the ZIP itself. */

const MONTHS = Array.from({ length: 12 }, (_, i) => i + 1);

function startDownload(url, name) {
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.rel = 'noopener';
  document.body.appendChild(a);
  a.click();
  a.remove();
}

export default function AccountantExportCard({ year, t, isDE }) {
  const [kind, setKind] = useState('quarter');
  const [number, setNumber] = useState('1');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [link, setLink] = useState(null);

  const download = async () => {
    setBusy(true); setError(''); setLink(null);
    const params = exportParams(kind, number, year);
    const name = exportFileName(kind, number, year);
    try {
      const r = await api.get('/api/tax/exports/accountant', { params });
      setLink({ url: r.data.url, name: r.data.filename || name });
      startDownload(r.data.url, r.data.filename || name);
    } catch (e) {
      const detail = e?.response?.data?.detail;
      if (e?.response?.status === 503 && detail?.code === 'storage_unavailable') {
        const q = new URLSearchParams(params).toString();
        const err = await downloadFile(`/api/tax/exports/accountant.zip?${q}`, name);
        if (err) setError(err);
      } else {
        setError(formatError(e));
      }
    } finally {
      setBusy(false);
    }
  };

  const choices = kind === 'month' ? MONTHS : [1, 2, 3, 4];

  return (
    <div className="card-lg border-l-4 border-teal" data-testid="accountant-export-card">
      <div className="flex items-center gap-2 mb-1">
        <FileArchive size={14} className="text-teal" />
        <p className="text-sm font-headings font-bold text-ink">{t('w3b_export_title')}</p>
        <span className="ml-auto text-xs font-bold tracking-wide px-2 py-0.5 rounded-full bg-cream-soft text-ink-soft uppercase">
          {t('w3b_export_badge')}</span>
      </div>
      <p className="text-xs text-ink-muted mb-1">{t('w3b_export_help')}</p>
      <p className="text-xs text-amber-text mb-3" data-testid="accountant-export-generic">
        {t('w3b_export_generic')}{!isDE && ` ${t('b5bm_zip_hint')}`}</p>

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

      <p className="text-xs text-ink-muted mt-2">{t('w3b_export_size')}</p>

      {link && !error && (
        <p className="mt-2 text-xs text-ink-muted" data-testid="accountant-export-link">
          {t('w3b_export_ready')}{' '}
          <a href={link.url} download={link.name} rel="noopener" className="tap-44 text-teal underline break-all">
            {link.name}</a>
        </p>
      )}

      {error && (
        <p className="mt-3 text-xs text-red-text flex items-start gap-1" role="alert"
           data-testid="accountant-export-error">
          <AlertCircle size={12} className="mt-0.5 shrink-0" /> <span>{error}</span>
        </p>
      )}
    </div>
  );
}
