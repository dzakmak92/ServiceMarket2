import React, { useEffect, useState } from 'react';
import { History, Loader2, Trash2 } from 'lucide-react';
import api, { formatError } from '../../api/client';
import { fmtDate, fmtDateTime, fmtEur } from '../../utils/money';
import { historyChanges } from '../../utils/periodLocks';

/* The "Verlauf" of an expense (W3-BOOKS, migration 108): every create,
   change and delete with who, when and the values before and after, as the
   database recorded it. Read-only — the history cannot be edited. */

const MONEY = new Set(['net_amount', 'vat_amount', 'gross_amount']);

function show(field, value, t) {
  if (value === null || value === undefined || value === '') return '—';
  if (MONEY.has(field)) return fmtEur(value);
  if (field === 'expense_date') return fmtDate(value);
  if (field === 'vat_rate') return `${Number(value)}%`;
  if (typeof value === 'boolean') return value ? t('w3b_yes') : t('w3b_no');
  if (field === 'storage_ref') return t('w3b_hist_receipt_file');
  return String(value);
}

function Changes({ entry, t }) {
  const rows = historyChanges(entry);
  if (!rows.length) return null;
  return (
    <ul className="mt-1 space-y-0.5">
      {rows.map((c) => (c.note ? (
        <li key={c.field} className="text-[11px] text-ink-muted">
          <span className="text-ink-soft">{t(`w3b_hist_job_${c.note}`)}</span>
        </li>
      ) : (
        <li key={c.field} className="text-[11px] text-ink-muted">
          <span className="text-ink-soft">{t(`w3b_field_${c.field}`)}:</span>{' '}
          {entry.action === 'updated' && (
            <><span className="line-through">{show(c.field, c.before, t)}</span>{' → '}</>
          )}
          <span className="text-ink">
            {show(c.field, entry.action === 'deleted' ? c.before : c.after, t)}</span>
        </li>
      )))}
    </ul>
  );
}

export function ExpenseHistoryPanel({ expenseId, t }) {
  const [rows, setRows] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => {
    let live = true;
    api.get(`/api/tax/expenses/${expenseId}/history`)
      .then((r) => { if (live) setRows(r.data.history || []); })
      .catch((e) => { if (live) setError(formatError(e)); });
    return () => { live = false; };
  }, [expenseId]);

  if (error) return <p className="text-xs text-red-warn mt-2" role="alert">{error}</p>;
  if (!rows) return <Loader2 size={14} className="animate-spin text-teal mt-2" />;
  if (!rows.length) {
    return (
      <p className="text-xs text-ink-muted mt-2" data-testid="tax-expense-history-empty">
        {t('w3b_hist_empty')}</p>
    );
  }
  return (
    <ol className="mt-2 border-l-2 border-cream pl-3 space-y-2" data-testid="tax-expense-history">
      {rows.map((h) => (
        <li key={h.id}>
          <p className="text-xs text-ink">
            <span className="font-semibold">
              {h.baseline ? t('w3b_hist_baseline') : t(`w3b_hist_${h.action}`)}</span>
            {h.receipt_changed && h.action === 'updated' && (
              <span className="ml-1 text-amber-deep">· {t('w3b_hist_receipt_changed')}</span>)}
            <span className="text-ink-muted"> · {fmtDateTime(h.at)} · {h.by || t('w3b_hist_system')}</span>
          </p>
          <Changes entry={h} t={t} />
        </li>
      ))}
    </ol>
  );
}

export function DeletedExpensesCard({ year, t, refreshKey }) {
  const [rows, setRows] = useState([]);
  const [open, setOpen] = useState(false);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let live = true;
    api.get('/api/tax/expenses-deleted', { params: { year } })
      .then((r) => { if (live) { setRows(r.data.deleted || []); setError(''); } })
      .catch((e) => { if (live) { setRows([]); setError(formatError(e)); } });
    return () => { live = false; };
  }, [year, refreshKey, attempt]);

  if (error) {
    return (
      <div className="card-lg" data-testid="tax-expense-deleted-error">
        <p className="text-xs text-red-warn" role="alert">
          {t('w3b_deleted_error')} {error}{' '}
          <button type="button" className="underline" onClick={() => setAttempt((a) => a + 1)}>
            {t('w3b_retry')}</button>
        </p>
      </div>
    );
  }
  if (!rows.length) return null;
  return (
    <div className="card-lg" data-testid="tax-expense-deleted">
      <button type="button" className="flex items-center gap-2 text-sm font-semibold text-ink w-full text-left"
              onClick={() => setOpen((o) => !o)} aria-expanded={open}
              data-testid="tax-expense-deleted-toggle">
        <Trash2 size={14} className="text-ink-muted" />
        {t('w3b_deleted_title', { n: rows.length })}
      </button>
      <p className="text-[11px] text-ink-muted mt-0.5">{t('w3b_deleted_help')}</p>
      {open && (
        <ul className="mt-2 space-y-2">
          {rows.map((d) => (
            <li key={d.id} className="border-t border-cream pt-2" data-testid="tax-expense-deleted-row">
              <p className="text-xs text-ink">
                <span className="font-semibold">{d.before?.vendor || t('tax_unknown_vendor')}</span>
                {' · '}{fmtDate(d.before?.expense_date)}{' · '}{fmtEur(d.before?.gross_amount)}
              </p>
              <p className="text-[11px] text-ink-muted">
                {t('w3b_deleted_by', { date: fmtDateTime(d.at), by: d.by || t('w3b_hist_system') })}
              </p>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function HistoryToggle({ open, onClick, t }) {
  return (
    <button type="button" className="btn-ghost text-xs" onClick={onClick} aria-expanded={open}
            data-testid="tax-expense-history-toggle">
      <History size={12} /> {t('w3b_hist_button')}
    </button>
  );
}
