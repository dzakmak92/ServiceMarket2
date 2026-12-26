import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AlertCircle, Check, Clock, FileText, Loader2, Lock } from 'lucide-react';
import api, { formatError } from '../../api/client';
import { uploadFile, uploadErrorMessage } from '../../utils/upload';

/**
 * Ihr Gewerk (migration 091). A business sees only the catalogue of its own
 * trade. It picks the trade once (at onboarding, or here if it never did);
 * after that a change is a request with the Gewerbeschein, decided by an
 * admin. This card shows the locked trades, the first choice when there is
 * none, and the request with its status.
 */
export default function TradeLockCard({ t, onChanged }) {
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);
  const [picked, setPicked] = useState([]);
  const [asking, setAsking] = useState(false);
  const [file, setFile] = useState(null);
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const fileInput = useRef(null);

  const load = useCallback(async () => {
    try {
      const r = await api.get('/api/profile/trades');
      setData(r.data);
      setPicked(r.data.enabled.filter((k) => k !== 'folierung'));
      setFailed(false);
    } catch {
      setFailed(true);
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  const label = (k) => t(`trade_${k}`);
  const toggle = (k) => setPicked((p) => (p.includes(k) ? p.filter((x) => x !== k) : [...p, k]));

  const chooseFirst = async () => {
    setBusy(true); setError('');
    try {
      const r = await api.post('/api/profile/trades/initial', { trades: picked });
      setData(r.data);
      onChanged?.();
    } catch (e) {
      setError(formatError(e) || t('generic_error'));
    } finally { setBusy(false); }
  };

  const sendRequest = async () => {
    if (!file) { setError(t('trade_lock_need_licence')); return; }
    if (file.type !== 'application/pdf' && !file.type.startsWith('image/')) {
      setError(t('onboarding_doc_type_error')); return;
    }
    setBusy(true); setError('');
    try {
      const up = await uploadFile(file, { kind: 'document' });
      await api.post('/api/profile/trade-requests', {
        trades: picked, licence_ref: up.storage_ref, note: note.trim() || null,
      });
      setAsking(false); setFile(null); setNote('');
      await load();
    } catch (e) {
      setError(e.response ? (formatError(e) || t('generic_error')) : uploadErrorMessage(e, t));
    } finally { setBusy(false); }
  };

  const withdraw = async (id) => {
    setBusy(true); setError('');
    try {
      await api.delete(`/api/profile/trade-requests/${id}`);
      await load();
    } catch (e) {
      setError(formatError(e) || t('generic_error'));
    } finally { setBusy(false); }
  };

  if (failed) {
    return (
      <div className="card-lg" data-testid="trade-lock-card">
        <h2 className="font-headings font-bold text-ink text-lg">{t('trade_lock_title')}</h2>
        <p className="text-sm text-red-warn mt-2" role="alert">{t('trade_lock_load_failed')}</p>
        <button type="button" className="btn-ghost mt-2 text-sm" onClick={load}>{t('ui_retry')}</button>
      </div>
    );
  }
  if (!data) {
    return (
      <div className="card-lg flex justify-center py-8" data-testid="trade-lock-card">
        <Loader2 size={20} className="animate-spin text-teal" />
      </div>
    );
  }

  const offered = data.offered.map((o) => o.key);
  const current = data.enabled.filter((k) => k !== 'folierung');
  const last = data.requests.find((r) => r.status !== 'pending');
  const sameAsNow = picked.length === current.length && picked.every((k) => current.includes(k));
  const chip = (k, on, onClick) => (
    <button key={k} type="button" onClick={onClick} aria-pressed={on}
            data-testid={`trade-lock-pick-${k}`}
            className={`inline-flex items-center gap-1 px-3 py-1.5 rounded-full text-sm border transition-colors
              ${on ? 'border-teal bg-teal/10 text-teal font-medium' : 'border-sm-border bg-paper text-ink-soft hover:bg-cream-soft'}`}>
      {on && <Check size={13} strokeWidth={3} aria-hidden="true" />}
      {label(k)}
    </button>
  );

  return (
    <div className="card-lg" data-testid="trade-lock-card">
      <h2 className="font-headings font-bold text-ink text-lg">{t('trade_lock_title')}</h2>

      {!data.chosen ? (
        <>
          <p className="text-sm text-ink-soft mt-1">{t('trade_lock_first_hint')}</p>
          <div className="flex flex-wrap gap-2 mt-3">{offered.map((k) => chip(k, picked.includes(k), () => toggle(k)))}</div>
          <p className="text-xs text-ink-muted mt-3 flex items-start gap-1.5">
            <Lock size={13} className="shrink-0 mt-0.5" aria-hidden="true" /> {t('trade_lock_first_warn')}
          </p>
          <button type="button" className="btn-primary mt-3" disabled={busy || picked.length === 0}
                  onClick={chooseFirst} data-testid="trade-lock-choose">
            {busy ? <Loader2 size={14} className="animate-spin" /> : <Check size={14} />} {t('trade_lock_choose')}
          </button>
        </>
      ) : (
        <>
          <p className="text-sm text-ink-soft mt-1">{t('trade_lock_hint')}</p>
          <ul className="flex flex-wrap gap-2 mt-3" data-testid="trade-lock-current">
            {current.length === 0 && <li className="text-sm text-ink-muted">{t('trade_lock_none')}</li>}
            {current.map((k) => (
              <li key={k} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-sm font-medium bg-cream-deep text-ink">
                <Lock size={12} aria-hidden="true" /> {label(k)}
              </li>
            ))}
          </ul>

          {data.pending ? (
            <div className="mt-4 rounded-xl border border-amber-300 bg-amber-50 p-3" data-testid="trade-lock-pending">
              <p className="text-sm font-semibold text-ink flex items-center gap-1.5">
                <Clock size={14} aria-hidden="true" /> {t('trade_lock_pending')}
              </p>
              <p className="text-sm text-ink-soft mt-1">
                {t('trade_lock_requested')}: {data.pending.requested_trades.map(label).join(', ')}
                {' · '}{new Date(data.pending.created_at).toLocaleDateString()}
              </p>
              <button type="button" className="btn-ghost text-xs mt-2" disabled={busy}
                      onClick={() => withdraw(data.pending.id)} data-testid="trade-lock-withdraw">
                {t('trade_lock_withdraw')}
              </button>
            </div>
          ) : !asking ? (
            <>
              {last && last.status === 'declined' && (
                <p className="mt-3 text-sm text-red-warn" data-testid="trade-lock-declined">
                  {t('trade_lock_declined')}{last.decision_note ? `: ${last.decision_note}` : '.'}
                </p>
              )}
              {last && last.status === 'approved' && (
                <p className="mt-3 text-sm text-teal">{t('trade_lock_approved')}</p>
              )}
              <button type="button" className="btn-ghost mt-3 text-sm" onClick={() => { setAsking(true); setPicked(current); }}
                      data-testid="trade-lock-ask">
                {t('trade_lock_ask')}
              </button>
            </>
          ) : (
            <div className="mt-4 rounded-xl border border-sm-border p-3 space-y-3" data-testid="trade-lock-form">
              <p className="text-sm text-ink-soft">{t('trade_lock_form_hint')}</p>
              <div className="flex flex-wrap gap-2">{offered.map((k) => chip(k, picked.includes(k), () => toggle(k)))}</div>
              <label className="flex items-center gap-2 text-sm cursor-pointer">
                <span className="btn-ghost text-xs py-1.5 px-3"><FileText size={13} /> {t('trade_lock_licence')}</span>
                <span className="text-ink-muted truncate">{file ? file.name : t('trade_lock_licence_none')}</span>
                <input ref={fileInput} type="file" accept="application/pdf,image/*" className="sr-only"
                       onChange={(e) => setFile(e.target.files?.[0] || null)} data-testid="trade-lock-licence" />
              </label>
              <textarea value={note} onChange={(e) => setNote(e.target.value)} maxLength={1000} rows={2}
                        className="sm-input" placeholder={t('trade_lock_note')} aria-label={t('trade_lock_note')} />
              <div className="flex gap-2">
                <button type="button" className="btn-primary" onClick={sendRequest}
                        disabled={busy || picked.length === 0 || sameAsNow || !file} data-testid="trade-lock-send">
                  {busy ? <Loader2 size={14} className="animate-spin" /> : null} {t('trade_lock_send')}
                </button>
                <button type="button" className="btn-ghost" onClick={() => { setAsking(false); setError(''); }}>
                  {t('cancel')}
                </button>
              </div>
            </div>
          )}
        </>
      )}

      {error && (
        <p className="mt-3 flex items-start gap-1.5 text-xs text-red-warn" role="alert">
          <AlertCircle size={14} className="shrink-0 mt-0.5" /> {error}
        </p>
      )}
    </div>
  );
}
