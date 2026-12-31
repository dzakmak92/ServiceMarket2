import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Lock, LockOpen, Loader2, AlertCircle } from 'lucide-react';
import api, { formatError } from '../../api/client';
import { dayKey } from '../../utils/schedule';
import { fmtDate, fmtDateTime } from '../../utils/money';
import { lockablePeriods } from '../../utils/periodLocks';

/* Locked bookkeeping periods (W3-BOOKS, migration 108).

   The list of locks, a form to close an ended month or quarter, and the
   unlock step: it asks for an explicit confirmation and a reason, both kept
   with the lock. While a period is locked, nothing dated in it can be
   written; the server refuses it, this card only explains it. */

export function usePeriodLocks() {
  const [data, setData] = useState({ locks: [], history: [], available: true });
  // Nothing is known until the first answer: a screen must not read the
  // empty list as "no period is locked".
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const reload = useCallback(async () => {
    try {
      const r = await api.get('/api/tax/period-locks');
      setData(r.data || { locks: [], history: [] });
      setError('');
    } catch (e) {
      setError(formatError(e));
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => { reload(); }, [reload]);
  return { ...data, loading, error, reload };
}

export default function PeriodLocksCard({ year, t, state }) {
  const own = usePeriodLocks();
  const {
    locks = [], history = [], available, reload, loading, error: loadError,
  } = state || own;
  const [kind, setKind] = useState('quarter');
  const [number, setNumber] = useState('');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [unlocking, setUnlocking] = useState(null);
  const [reason, setReason] = useState('');
  const [confirmed, setConfirmed] = useState(false);
  const [showHistory, setShowHistory] = useState(false);

  const options = useMemo(
    () => lockablePeriods(kind, year, dayKey(new Date()), locks), [kind, year, locks]);
  useEffect(() => { setNumber(options.length ? String(options[options.length - 1].number) : ''); },
    [options]);

  const lock = async () => {
    if (!number) return;
    setBusy(true); setError('');
    try {
      await api.post('/api/tax/period-locks',
        { kind, year, number: Number(number), note: note.trim() || undefined });
      setNote('');
      await reload();
    } catch (e) {
      setError(formatError(e));
    } finally { setBusy(false); }
  };

  const unlock = async () => {
    if (!unlocking || !confirmed || reason.trim().length < 3) return;
    setBusy(true); setError('');
    try {
      await api.post(`/api/tax/period-locks/${unlocking.id}/unlock`,
        { confirm: true, reason: reason.trim() });
      setUnlocking(null); setReason(''); setConfirmed(false);
      await reload();
    } catch (e) {
      setError(formatError(e));
    } finally { setBusy(false); }
  };

  if (available === false) return null;

  return (
    <div className="card-lg" data-testid="tax-period-locks">
      <div className="flex items-center gap-2 mb-1">
        <Lock size={14} className="text-teal" />
        <p className="text-sm font-headings font-bold text-ink">{t('w3b_locks_title')}</p>
      </div>
      <p className="text-sm text-ink-muted mb-3">{t('w3b_locks_help')}</p>

      {error && (
        <div className="flex items-start gap-2 text-sm text-red-warn mb-3" role="alert"
             data-testid="tax-period-lock-error">
          <AlertCircle size={14} className="mt-0.5 shrink-0" /><span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="mb-3" data-testid="tax-period-locks-loading">
          <Loader2 size={14} className="animate-spin text-teal" /></div>
      ) : loadError ? (
        <div className="flex items-start gap-2 text-sm text-red-warn mb-3" role="alert"
             data-testid="tax-period-locks-load-error">
          <AlertCircle size={14} className="mt-0.5 shrink-0" />
          <span>{t('w3b_locks_load_error')} {loadError}{' '}
            <button type="button" className="underline" onClick={reload}>{t('w3b_retry')}</button>
          </span>
        </div>
      ) : locks.length === 0 ? (
        <p className="text-xs text-ink-muted mb-3" data-testid="tax-period-locks-empty">
          {t('w3b_locks_none')}</p>
      ) : (
        <ul className="space-y-2 mb-3">
          {locks.map((l) => (
            <li key={l.id} className="flex items-center justify-between gap-2 flex-wrap rounded-[10px] border border-sm-border px-3 py-2"
                data-testid="tax-period-lock-row">
              <div className="min-w-0">
                <p className="text-sm font-semibold text-ink flex items-center gap-1.5">
                  <Lock size={12} /> {l.label}
                  <span className="text-xs font-normal text-ink-muted">
                    ({fmtDate(l.start)} – {fmtDate(l.end)})</span>
                </p>
                <p className="text-[11px] text-ink-muted">
                  {t('w3b_locks_locked_on', { date: fmtDateTime(l.locked_at), by: l.locked_by || '—' })}
                  {l.note ? ` · ${l.note}` : ''}
                </p>
              </div>
              <button type="button" className="btn-ghost text-xs" disabled={busy}
                      onClick={() => { setUnlocking(l); setReason(''); setConfirmed(false); }}
                      data-testid="tax-period-unlock">
                <LockOpen size={12} /> {t('w3b_locks_unlock')}
              </button>
            </li>
          ))}
        </ul>
      )}

      {unlocking && (
        <div className="rounded-[10px] border border-amber-deep/40 bg-amber-deep/5 p-3 mb-3 space-y-2"
             data-testid="tax-period-unlock-confirm">
          <p className="text-sm text-ink font-semibold">
            {t('w3b_locks_unlock_title', { period: unlocking.label })}</p>
          <p className="text-xs text-ink-muted">{t('w3b_locks_unlock_warn')}</p>
          <input className="input w-full" value={reason} maxLength={500}
                 placeholder={t('w3b_locks_reason')}
                 onChange={(e) => setReason(e.target.value)} data-testid="tax-period-unlock-reason" />
          <label className="flex items-start gap-2 text-xs text-ink-muted">
            <input type="checkbox" checked={confirmed} className="mt-0.5"
                   onChange={(e) => setConfirmed(e.target.checked)}
                   data-testid="tax-period-unlock-check" />
            <span>{t('w3b_locks_unlock_confirm', { period: unlocking.label })}</span>
          </label>
          <div className="flex gap-2">
            <button type="button" className="btn-primary text-xs"
                    disabled={busy || !confirmed || reason.trim().length < 3}
                    onClick={unlock} data-testid="tax-period-unlock-do">
              {busy ? <Loader2 size={12} className="animate-spin" /> : <LockOpen size={12} />}
              {' '}{t('w3b_locks_unlock_do')}
            </button>
            <button type="button" className="btn-ghost text-xs" onClick={() => setUnlocking(null)}>
              {t('cancel')}</button>
          </div>
        </div>
      )}

      <div className="flex items-end gap-2 flex-wrap">
        <label className="block">
          <span className="text-xs text-ink-muted">{t('w3b_locks_kind')}</span>
          <select className="input" value={kind} onChange={(e) => setKind(e.target.value)}
                  data-testid="tax-period-lock-kind">
            <option value="quarter">{t('w3b_locks_quarter')}</option>
            <option value="month">{t('w3b_locks_month')}</option>
          </select>
        </label>
        <label className="block">
          <span className="text-xs text-ink-muted">{t('w3b_locks_period')}</span>
          <select className="input" value={number} onChange={(e) => setNumber(e.target.value)}
                  disabled={!options.length} data-testid="tax-period-lock-number">
            {!options.length && <option value="">{t('w3b_locks_nothing', { year })}</option>}
            {options.map((o) => <option key={o.number} value={o.number}>{o.label}</option>)}
          </select>
        </label>
        <label className="block flex-1 min-w-[160px]">
          <span className="text-xs text-ink-muted">{t('w3b_locks_note')}</span>
          <input className="input w-full" value={note} maxLength={500}
                 placeholder={t('w3b_locks_note_ph')} onChange={(e) => setNote(e.target.value)} />
        </label>
        <button type="button" className="btn-primary text-xs" onClick={lock}
                disabled={busy || !number || loading || !!loadError}
                data-testid="tax-period-lock-do">
          {busy ? <Loader2 size={12} className="animate-spin" /> : <Lock size={12} />}
          {' '}{t('w3b_locks_lock')}
        </button>
      </div>
      <p className="text-[11px] text-ink-muted mt-2">{t('w3b_locks_ended_only')}</p>

      {history.length > 0 && (
        <div className="mt-3">
          <button type="button" className="text-xs text-teal underline"
                  onClick={() => setShowHistory((s) => !s)} data-testid="tax-period-lock-history-toggle">
            {showHistory ? t('w3b_locks_history_hide') : t('w3b_locks_history_show', { n: history.length })}
          </button>
          {showHistory && (
            <ul className="mt-2 space-y-1" data-testid="tax-period-lock-history">
              {history.map((l) => (
                <li key={l.id} className="text-[11px] text-ink-muted">
                  {t('w3b_locks_history_line', {
                    period: l.label, locked: fmtDateTime(l.locked_at), lockedBy: l.locked_by || '—',
                    unlocked: fmtDateTime(l.unlocked_at), unlockedBy: l.unlocked_by || '—',
                    reason: l.unlock_reason || '' })}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
