import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AlertCircle, Check, Clock, FileText, Loader2, Lock, PenLine } from 'lucide-react';
import api from '../../api/client';
import { uploadFile, uploadErrorMessage } from '../../utils/upload';
import { showError } from '../../utils/showError';
import useBusy from '../../hooks/useBusy';
import useUnsavedGuard from '../../hooks/useUnsavedGuard';
import LoadError from '../LoadError';
import TradeMark from '../TradeMark';
import { fmtDate } from '../../utils/money';

const LINE = '#e6d6b8';
const BOX = 'bg-paper rounded-2xl px-[18px] py-4';

/**
 * Ihr Gewerk (migration 091). A business sees only the catalogue of its own
 * trade. It picks the trade once (at onboarding, or here if it never did);
 * after that a change is a request with the Gewerbeschein, decided by an
 * admin. This card shows the locked trades, the first choice when there is
 * none, and the request with its status.
 *
 * Drawn as the "Gewerk" box of the Einstellungen design (screen 21): the
 * locked trade with its mark, "Änderung beantragen", the three steps of a
 * request and the open request with its status.
 */
export default function TradeLockCard({ t, onChanged, onLoaded }) {
  /* Tells the page whether a request is open (the "Antrag" tag in its list). */
  const loadedRef = useRef(onLoaded);
  loadedRef.current = onLoaded;
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(null);
  const [picked, setPicked] = useState([]);
  const [asking, setAsking] = useState(false);
  const [file, setFile] = useState(null);
  const [note, setNote] = useState('');
  const [busy, once] = useBusy();
  useUnsavedGuard(asking && !!(file || note.trim()));
  const [error, setError] = useState('');
  const fileInput = useRef(null);

  const load = useCallback(async () => {
    try {
      const r = await api.get('/api/profile/trades');
      setData(r.data);
      loadedRef.current?.(r.data);
      setPicked(r.data.enabled.filter((k) => k !== 'folierung'));
      setFailed(null);
    } catch (e) {
      setFailed(e);
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  const label = (k) => t(`trade_${k}`);
  const toggle = (k) => setPicked((p) => (p.includes(k) ? p.filter((x) => x !== k) : [...p, k]));

  const chooseFirst = () => once(async () => {
    setError('');
    try {
      const r = await api.post('/api/profile/trades/initial', { trades: picked });
      setData(r.data);
      loadedRef.current?.(r.data);
      onChanged?.();
    } catch (e) {
      setError(showError(e, t('generic_error')));
    }
  });

  const sendRequest = () => once(async () => {
    if (!file) { setError(t('trade_lock_need_licence')); return; }
    if (file.type !== 'application/pdf' && !file.type.startsWith('image/')) {
      setError(t('onboarding_doc_type_error')); return;
    }
    setError('');
    try {
      const up = await uploadFile(file, { kind: 'document' });
      await api.post('/api/profile/trade-requests', {
        trades: picked, licence_ref: up.storage_ref, note: note.trim() || null,
      });
      setAsking(false); setFile(null); setNote('');
      await load();
    } catch (e) {
      setError(showError(e.response ? e : uploadErrorMessage(e, t), e.response && t('generic_error')));
    }
  });

  const withdraw = (id) => once(async () => {
    setError('');
    try {
      await api.delete(`/api/profile/trade-requests/${id}`);
      await load();
    } catch (e) {
      setError(showError(e, t('generic_error')));
    }
  });

  const boxStyle = { border: `1px solid ${LINE}` };
  const heading = (right) => (
    <h2 className="flex items-center justify-between gap-3 mb-3 text-[13px] leading-[18px] font-semibold text-ink-muted">
      <span>{t('trade_lock_title')}</span>{right}
    </h2>
  );

  if (failed) {
    return (
      <section className={BOX} style={boxStyle} data-testid="trade-lock-card">
        {heading(null)}
        <LoadError compact error={failed} title={t('trade_lock_load_failed')} onRetry={load} />
      </section>
    );
  }
  if (!data) {
    return (
      <section className={`${BOX} flex justify-center py-8`} style={boxStyle} data-testid="trade-lock-card">
        <Loader2 size={20} className="animate-spin text-teal" />
      </section>
    );
  }

  const offered = data.offered.map((o) => o.key);
  /* A trade taken from an invite (migration 102): the business never filed
     a request with its Gewerbeschein; we confirm it. Worded as that, without
     the three steps of a request. */
  const fromInvite = data.pending?.source === 'invite';
  const current = data.enabled.filter((k) => k !== 'folierung');
  const last = data.requests.find((r) => r.status !== 'pending');
  const sameAsNow = picked.length === current.length && picked.every((k) => current.includes(k));
  const chip = (k, on, onClick) => (
    <button key={k} type="button" onClick={onClick} aria-pressed={on}
            data-testid={`trade-lock-pick-${k}`}
            className={`tap-44 inline-flex items-center gap-1 h-9 lg:h-8 px-3 rounded-[8px] text-[13px] font-semibold transition-colors
              ${on ? 'bg-[#d9e7eb] text-teal-deep' : 'bg-paper text-ink-soft hover:bg-[#f7ead2]'}`}
            style={{ border: `1px solid ${on ? '#9fc0cb' : LINE}` }}>
      {on && <Check size={13} strokeWidth={3} aria-hidden="true" />}
      {label(k)}
    </button>
  );
  const lockedTag = (
    <span className="inline-flex items-center gap-1 h-[22px] px-2 rounded-md text-[12px] font-semibold text-ink-muted"
          style={{ boxShadow: 'inset 0 0 0 1px #9c8866' }}>
      <Lock size={12} aria-hidden="true" /> {t('rse_trade_locked')}
    </span>
  );
  const steps = [
    ['rse_trade_step1', 'rse_trade_step1_sub'],
    ['rse_trade_step2', 'rse_trade_step2_sub'],
    ['rse_trade_step3', 'rse_trade_step3_sub'],
  ];

  return (
    <section className={BOX} style={boxStyle} data-testid="trade-lock-card">
      {heading(data.chosen ? lockedTag : null)}

      {!data.chosen ? (
        <>
          <p className="text-[14px] leading-5 text-ink-soft">{t('trade_lock_first_hint')}</p>
          <div className="flex flex-wrap gap-2 mt-3">{offered.map((k) => chip(k, picked.includes(k), () => toggle(k)))}</div>
          <p className="text-[13px] text-ink-muted mt-3 flex items-start gap-1.5">
            <Lock size={13} className="shrink-0 mt-0.5" aria-hidden="true" /> {t('trade_lock_first_warn')}
          </p>
          <button type="button" className="btn-primary mt-3" disabled={busy || picked.length === 0}
                  onClick={chooseFirst} data-testid="trade-lock-choose">
            {busy ? <Loader2 size={14} className="animate-spin" /> : <Check size={14} />} {t('trade_lock_choose')}
          </button>
        </>
      ) : (
        <>
          <div className="flex flex-col sm:flex-row gap-4 sm:items-start">
            <div className="flex gap-4 items-start flex-1 min-w-0">
              <span className="w-[52px] h-[52px] rounded-xl bg-[#d9e7eb] text-teal-deep grid place-items-center shrink-0" aria-hidden="true">
                {current[0] ? <TradeMark trade={current[0]} size={28} /> : <Lock size={24} />}
              </span>
              <div className="min-w-0">
                <h3 className="font-headings font-semibold text-[19px] leading-6 text-ink" data-testid="trade-lock-current">
                  {current.length === 0
                    ? <span className="text-[14px] font-medium text-ink-muted">{t('trade_lock_none')}</span>
                    : current.map(label).join(' · ')}
                </h3>
                <p className="text-[13px] leading-[18px] text-ink-muted mt-0.5">{t('trade_lock_hint')}</p>
              </div>
            </div>
            {!data.pending && !asking && (
              <div className="flex flex-col sm:items-end gap-1 shrink-0">
                <button type="button" className="btn-ghost" onClick={() => { setAsking(true); setPicked(current); }}
                        data-testid="trade-lock-ask">
                  <PenLine size={15} aria-hidden="true" /> {t('trade_lock_ask')}
                </button>
                <span className="text-[12px] text-ink-muted">{t('rse_trade_only_licence')}</span>
              </div>
            )}
          </div>

          {!fromInvite && <ol className="grid grid-cols-1 md:grid-cols-3 gap-2.5 mt-4" data-testid="rse-trade-steps">
            {steps.map(([h, sub], i) => (
              <li key={h} className="rounded-xl px-3 py-2.5 text-[12.5px] leading-[17px] text-ink-muted" style={boxStyle}>
                <b className="flex items-center gap-2 text-[13.5px] font-semibold text-ink mb-0.5">
                  <i className="not-italic w-5 h-5 rounded-full bg-ink text-paper grid place-items-center text-[12px]">{i + 1}</i>
                  {t(h)}
                </b>
                {t(sub)}
              </li>
            ))}
          </ol>}

          {data.pending ? (
            <div className="mt-3 rounded-xl px-3.5 py-3 flex flex-wrap items-center gap-3"
                 style={{ border: '1px solid #f0d9a8', background: '#fdf8ef' }} data-testid="trade-lock-pending">
              <span className="w-9 h-9 rounded-[8px] grid place-items-center bg-[#f8e1e4] text-[#ab3c4a] shrink-0" aria-hidden="true">
                <FileText size={16} />
              </span>
              <div className="flex-1 min-w-[200px]">
                {fromInvite ? (
                  <>
                    <p className="text-[14px] font-semibold text-ink" data-testid="trade-lock-invite">
                      {t('w2h_trade_invite_title', {
                        trades: data.pending.requested_trades.filter((k) => !(data.pending.current_trades || []).includes(k)).map(label).join(', '),
                      })}
                    </p>
                    <p className="text-[12.5px] text-ink-muted break-words">{t('w2h_trade_invite_text')}</p>
                  </>
                ) : (
                  <>
                    <p className="text-[14px] font-semibold text-ink">
                      {t('rse_trade_request_of', { date: fmtDate(data.pending.created_at) })}{' '}
                      {data.pending.requested_trades.map(label).join(', ')}
                    </p>
                    {data.pending.note && <p className="text-[12.5px] text-ink-muted break-words">{data.pending.note}</p>}
                  </>
                )}
              </div>
              <span className="inline-flex items-center gap-1.5 h-[24px] px-2 rounded-md text-[12px] font-semibold bg-[#fbebcb] text-[#8a5a10]">
                <Clock size={13} aria-hidden="true" /> {t('trade_lock_pending')}
              </span>
              <button type="button" className="btn-ghost text-xs" disabled={busy}
                      onClick={() => withdraw(data.pending.id)} data-testid="trade-lock-withdraw">
                {t('trade_lock_withdraw')}
              </button>
            </div>
          ) : !asking ? (
            <>
              {last && last.status === 'declined' && (
                <p className="mt-3 text-sm text-red-warn" data-testid="trade-lock-declined">
                  {t(last.source === 'invite' ? 'w2h_trade_invite_declined' : 'trade_lock_declined')}{last.decision_note ? `: ${last.decision_note}` : '.'}
                </p>
              )}
              {last && last.status === 'approved' && (
                <p className="mt-3 text-sm text-green-text">{t('trade_lock_approved')}</p>
              )}
            </>
          ) : (
            <div className="mt-3 rounded-xl p-3.5 space-y-3" style={{ border: '1px solid #9c8866' }} data-testid="trade-lock-form">
              <p className="text-[14px] font-semibold text-ink">{t('trade_lock_ask')}</p>
              <p className="text-[13px] text-ink-soft">{t('trade_lock_form_hint')}</p>
              <div className="flex flex-wrap gap-2">{offered.map((k) => chip(k, picked.includes(k), () => toggle(k)))}</div>
              <label className="flex flex-wrap items-center gap-2 text-sm cursor-pointer">
                <span className="btn-ghost text-xs"><FileText size={13} /> {t('trade_lock_licence')}</span>
                <span className="text-ink-muted truncate min-w-0">{file ? file.name : t('trade_lock_licence_none')}</span>
                <input ref={fileInput} type="file" accept="application/pdf,image/*" className="sr-only"
                       onChange={(e) => setFile(e.target.files?.[0] || null)} data-testid="trade-lock-licence" />
              </label>
              <textarea value={note} onChange={(e) => setNote(e.target.value)} maxLength={1000} rows={2}
                        className="sm-textarea" placeholder={t('trade_lock_note')} aria-label={t('trade_lock_note')} />
              <div className="flex flex-wrap gap-2">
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
    </section>
  );
}
