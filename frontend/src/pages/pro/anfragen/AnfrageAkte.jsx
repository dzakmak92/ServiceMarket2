import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import {
  Ban, Calculator, FolderOpen, Loader2, Mail, MapPin, Phone, RotateCcw, UserRound, Users, X, XCircle,
} from 'lucide-react';
import api, { formatError } from '../../../api/client';
import useEscapeKey from '../../../hooks/useEscapeKey';
import { moneyLocale } from '../../../utils/money';
import { statusLabel } from '../../../utils/jobStatus';
import { Box, KV, Tag, Btn, LINE } from '../arbeit/ui';
import { STATUS_TONE } from '../arbeit/JobAkte';
import {
  sourceBadge, priceState, canPrefill, matchKeys, addressLine, telHref, mailHref, receivedAt,
} from './anfragenLogic';
import { ageText, rangeText } from './format';

const dt = (v) => (v ? new Date(v).toLocaleString(moneyLocale(), {
  day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
}) : '');
const hostOf = (origin) => {
  try { return new URL(origin).host; } catch { return ''; }
};

/**
 * The Anfrage-Akte: everything one enquiry carried, in plain words, and the
 * moves that take it on — Kalkulieren (the calculator opened with the same
 * Leistung and answers, attached to this job), Ablehnen (with a reason),
 * Kunde zusammenführen when it looks like an existing customer, and the full
 * job page. A declined one can be opened again ("Wieder öffnen"); an open
 * one filed as spam ("Als Spam markieren", undone with "Kein Spam" in the
 * Spam tab). Who did what, and when, is listed under "Verlauf". Read from GET /api/jobs/{id}/inquiry. Opening it on purpose
 * marks the lead seen (POST /seen), once: `marksSeen(lead)` says whether
 * this visit counts (the row a desk opens by itself does not, until the
 * Betrieb clicks it).
 */
export default function AnfrageAkte({ jobId, t, onSeen, onChanged, backTo, marksSeen }) {
  const [a, setA] = useState(null);
  const [failed, setFailed] = useState(null);
  const [dialog, setDialog] = useState(null);       // 'decline' | 'merge'
  const [busy, setBusy] = useState(false);
  const seenSent = useRef(false);

  const load = useCallback(async () => {
    try {
      const { data } = await api.get(`/api/jobs/${jobId}/inquiry`);
      setA(data);
      setFailed(null);
      return data;
    } catch (e) {
      setFailed(e?.response?.status === 404 ? 'missing' : 'error');
      return null;
    }
  }, [jobId]);

  useEffect(() => {
    seenSent.current = false;
    setA(null);
    load();
  }, [jobId, load]);

  /* Seen: once the Akte is on screen AND the visit counts as opening it.
     Re-checked when the visit changes (the auto-opened row clicked). */
  const counts = !!(a && a.id === jobId && (marksSeen ? marksSeen(a) : a.is_new));
  useEffect(() => {
    if (!counts || seenSent.current) return undefined;
    let live = true;
    seenSent.current = true;
    api.post(`/api/jobs/${jobId}/seen`)
      .then(() => { if (live) setA((cur) => (cur ? { ...cur, is_new: false } : cur)); onSeen?.(jobId); })
      .catch(() => { seenSent.current = false; });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [counts, jobId]);

  if (failed) {
    return (
      <div className="p-6 grid gap-3 justify-items-start" data-testid="anf-akte-failed">
        <p className="text-[13.5px] text-ink-muted">{t(failed === 'missing' ? 'anf_missing' : 'anf_akte_failed')}</p>
        <div className="flex gap-2 flex-wrap">
          {failed === 'error' && <Btn type="button" onClick={load}>{t('anf_retry')}</Btn>}
          {backTo && <Btn as={Link} to={backTo}>{t('anf_back')}</Btn>}
        </div>
      </div>
    );
  }
  if (!a) {
    return (
      <div className="flex justify-center py-16" data-testid="anf-akte-loading">
        <Loader2 size={22} className="text-teal animate-spin" />
      </div>
    );
  }

  const isLead = a.status === 'lead';
  const spam = !!a.spam_at;
  const declined = a.status === 'cancelled' && !!a.declined_at && !spam;
  const badge = sourceBadge(a);
  const c = a.contact || {};
  const tel = telHref(c.phone);
  const mail = mailHref(c.email);
  const addr = addressLine(c);
  const price = priceState(a.estimate);
  const web = a.origin?.kind === 'website_calculator';
  const viaForm = a.origin?.kind === 'website_contact';
  const site = web || viaForm ? hostOf(a.origin?.page_origin) : '';
  const when = a.origin?.received_at || receivedAt(a);
  const prefill = canPrefill(a.estimate);
  const calcTo = `/estimate?job=${encodeURIComponent(a.id)}&from=anfrage`;
  const merge = isLead ? a.merge_suggestion : null;

  const afterMerge = async () => {
    setDialog(null);
    await load();
    onChanged?.('merged');
  };
  const afterDecline = async () => {
    setDialog(null);
    await load();
    onChanged?.('declined');
  };

  /* Wieder öffnen, Als Spam markieren, Kein Spam: one POST each. A 402
     (Kein Spam at the trial's limit) is shown by the paywall the client
     opens; the toast only says it did not happen. */
  const move = async (url, doneKey, change) => {
    if (busy) return false;
    setBusy(true);
    try {
      await api.post(url);
      await load();
      onChanged?.(change);
      if (doneKey) toast.success(t(doneKey));
      return true;
    } catch (e) {
      if (e?.response?.status !== 402) toast.error(formatError(e));
      return false;
    } finally {
      setBusy(false);
    }
  };
  const reopen = () => move(`/api/jobs/${a.id}/reopen`, 'w2c_reopened_done', 'reopened');
  const markSpam = async () => {
    const id = a.id;
    if (!(await move(`/api/jobs/${id}/spam`, null, 'spam'))) return;
    toast(t('w2c_spam_done'), {
      duration: 6000,
      action: {
        label: t('undo'),
        onClick: async () => {
          try {
            await api.post(`/api/jobs/${id}/unspam`);
            if (id === jobId) await load();
            onChanged?.('unspam');
          } catch (e) {
            if (e?.response?.status !== 402) toast.error(formatError(e));
          }
        },
      },
    });
  };
  const unspam = () => move(`/api/jobs/${a.id}/unspam`, 'w2c_unspam_done', 'unspam');

  return (
    <div className="grid gap-4 p-4 sm:p-5 xl:p-6" data-testid="anf-akte" data-id={a.id}>
      <header className="grid gap-3">
        <span className="flex items-center gap-2 flex-wrap">
          <Tag tone={badge.tone} testid="anf-akte-source">{t(badge.key)}</Tag>
          {a.is_new && <Tag tone="now" testid="anf-akte-new">{t('anf_new')}</Tag>}
          {spam
            ? <Tag tone="muted" testid="anf-akte-status">{t(a.spam_auto ? 'w2c_spam_auto' : 'w2c_spam')}</Tag>
            : declined
              ? <Tag tone="muted" testid="anf-akte-status">{t('anf_declined')}</Tag>
              : !isLead && <Tag tone={STATUS_TONE[a.status]} testid="anf-akte-status">{statusLabel(a.status, t, a)}</Tag>}
          {a.job_number && <span className="text-[12.5px] text-ink-muted tabular-nums">{a.job_number}</span>}
        </span>
        <div className="min-w-0">
          <h2 className="font-headings font-bold text-[22px] sm:text-[24px] leading-[30px] text-ink" data-testid="anf-akte-title">
            {a.leistung?.label || a.title}
          </h2>
          <p className="text-[13.5px] text-ink-muted mt-0.5" data-testid="anf-akte-origin">
            {web
              ? t('anf_origin_web', { d: dt(when) })
              : viaForm
                ? t('w1c_origin_contact', { d: dt(when) })
                : t('anf_origin_other', { s: t(badge.key), d: dt(when) })}
            {site && <> · <span className="whitespace-nowrap">{site}</span></>}
            {a.reference && (
              <> · <span className="whitespace-nowrap" data-testid="anf-akte-reference"
                         title={t('anf_reference_hint')}>{t('anf_reference', { r: a.reference })}</span></>
            )}
            {when && <span className="text-ink-muted"> · {ageText(when, t)}</span>}
          </p>
        </div>
        {(isLead || !(declined || spam)) && (
          <div className="flex flex-wrap gap-2" data-testid="anf-actions">
            {isLead && (
              <Btn as={Link} to={calcTo} primary data-testid="anf-calc">
                <Calculator size={17} aria-hidden="true" />{t('anf_calc')}
              </Btn>
            )}
            <Btn as={Link} to={`/projects/${a.id}`} data-testid="anf-open">
              <FolderOpen size={17} aria-hidden="true" />{t('ar_open_file')}
            </Btn>
            {isLead && (
              <Btn type="button" onClick={() => setDialog('decline')} data-testid="anf-decline"
                   className="text-[#ab3c4a]">
                <XCircle size={17} aria-hidden="true" />{t('anf_decline')}
              </Btn>
            )}
            {isLead && (
              <Btn type="button" onClick={markSpam} disabled={busy} data-testid="anf-spam">
                <Ban size={17} aria-hidden="true" />{t('w2c_spam_mark')}
              </Btn>
            )}
          </div>
        )}
        {isLead && !prefill && (
          <p className="text-[12.5px] text-ink-muted" data-testid="anf-calc-hint">{t('anf_calc_hint_empty')}</p>
        )}
      </header>

      {declined && (
        <Box title={t('anf_declined_title')} testid="anf-declined">
          <KV k={t('anf_declined_on')} v={dt(a.declined_at)} />
          <p className="text-[13.5px] text-ink mt-1">{a.decline_reason || t('anf_no_reason')}</p>
          <div className="flex flex-wrap gap-2 mt-3">
            <Btn type="button" primary onClick={reopen} disabled={busy} data-testid="anf-reopen">
              <RotateCcw size={17} aria-hidden="true" />{t('w2c_reopen')}
            </Btn>
            <Btn as={Link} to={`/projects/${a.id}`}>
              <FolderOpen size={17} aria-hidden="true" />{t('ar_open_file')}
            </Btn>
          </div>
        </Box>
      )}

      {spam && (
        <Box title={t('w2c_spam_title')} testid="anf-spam-box">
          <KV k={t('w2c_spam_on')} v={dt(a.spam_at)} />
          <p className="text-[13.5px] text-ink mt-1">{t(a.spam_auto ? 'w2c_spam_auto_body' : 'w2c_spam_body')}</p>
          <div className="flex flex-wrap gap-2 mt-3">
            <Btn type="button" primary onClick={unspam} disabled={busy} data-testid="anf-unspam">
              <RotateCcw size={17} aria-hidden="true" />{t('w2c_unspam')}
            </Btn>
          </div>
        </Box>
      )}

      {merge && (
        <section className="rounded-xl p-4 grid gap-2" data-testid="anf-merge"
                 style={{ background: '#fbebcb', border: '1px solid #e9c98a' }}>
          <b className="text-[14px] text-[#5c3c08] flex items-center gap-2">
            <Users size={16} aria-hidden="true" />{t('anf_merge_title')}
          </b>
          <p className="text-[13.5px] text-[#5c3c08]">
            {t('anf_merge_body', { name: merge.name, how: matchKeys(merge.match).map((k) => t(k)).join(' + ') || t('anf_match_similar') })}
          </p>
          <div className="flex flex-wrap gap-2 mt-1">
            <Btn type="button" onClick={() => setDialog('merge')} data-testid="anf-merge-open">{t('anf_merge_do')}</Btn>
            <Btn as={Link} to={`/customers/${merge.customer_id}`}>{t('anf_merge_view')}</Btn>
          </div>
        </section>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4 items-start">
        <Box title={<><UserRound size={16} aria-hidden="true" />{t('anf_contact')}</>} testid="anf-contact"
             right={a.customer?.id ? <Link to={`/customers/${a.customer.id}`} className="text-teal font-semibold">{t('anf_customer_card')}</Link> : null}>
          <p className="text-[15px] font-semibold text-ink" data-testid="anf-contact-name">{c.name || a.customer?.name || '—'}</p>
          <ul className="grid gap-1.5 mt-2 text-[14px]">
            {c.phone && (
              <li className="flex items-center gap-2 min-w-0">
                <Phone size={15} className="text-ink-muted shrink-0" aria-hidden="true" />
                {tel ? <a href={tel} className="text-teal font-semibold truncate" data-testid="anf-tel">{c.phone}</a> : <span>{c.phone}</span>}
              </li>
            )}
            {c.email && (
              <li className="flex items-center gap-2 min-w-0">
                <Mail size={15} className="text-ink-muted shrink-0" aria-hidden="true" />
                {mail ? <a href={mail} className="text-teal font-semibold truncate" data-testid="anf-mail">{c.email}</a> : <span className="truncate">{c.email}</span>}
              </li>
            )}
            {addr && (
              <li className="flex items-start gap-2 min-w-0">
                <MapPin size={15} className="text-ink-muted shrink-0 mt-0.5" aria-hidden="true" />
                <span data-testid="anf-address">{addr}</span>
              </li>
            )}
            {!c.phone && !c.email && (
              <li className="text-[13px] text-ink-muted">{t('anf_no_contact')}</li>
            )}
          </ul>
        </Box>

        <Box title={t('anf_price')} testid="anf-price">
          {price.kind === 'shown' && (
            <>
              <p className="font-headings font-semibold text-[22px] text-ink tabular-nums" data-testid="anf-price-range">
                {rangeText(price.low, price.high)} <span className="text-[13px] font-medium text-ink-muted">{t('qv_gross')}</span>
              </p>
              <p className="text-[12.5px] text-ink-muted mt-1">
                {price.at ? t('anf_price_shown_at', { d: dt(price.at) }) : t('anf_price_shown')}
              </p>
            </>
          )}
          {price.kind === 'unknown' && (
            <>
              <p className="font-headings font-semibold text-[22px] text-ink tabular-nums" data-testid="anf-price-range">
                {rangeText(price.low, price.high)} <span className="text-[13px] font-medium text-ink-muted">{t('qv_gross')}</span>
              </p>
              <p className="text-[12.5px] text-ink-muted mt-1" data-testid="anf-price-unknown">{t('anf_price_unknown')}</p>
            </>
          )}
          {(price.kind === 'shown' || price.kind === 'unknown') && price.rough && (
            <p className="text-[13px] font-medium text-ink mt-1.5" data-testid="anf-price-rough">{t('anf_price_rough')}</p>
          )}
          {price.kind === 'visit' && (
            <p className="text-[14px] text-ink" data-testid="anf-price-visit">{t('anf_price_visit')}</p>
          )}
          {price.kind === 'none' && viaForm && (
            <p className="text-[13.5px] text-ink-muted" data-testid="anf-price-contact">{t('w1c_price_contact')}</p>
          )}
          {price.kind === 'none' && (
            <p className="text-[13.5px] text-ink-muted" data-testid="anf-price-none">{t('anf_price_none')}</p>
          )}
          {isLead && price.kind !== 'none' && (
            <p className="text-[12.5px] text-ink-muted mt-2">{t('anf_price_next')}</p>
          )}
        </Box>
      </div>

      <Box title={t('anf_request')} testid="anf-request">
        {a.message ? (
          <p className="text-[14px] text-ink whitespace-pre-line" data-testid="anf-message">{a.message}</p>
        ) : (
          <p className="text-[13px] text-ink-muted">{t('anf_no_message')}</p>
        )}
        {(a.answers || []).length > 0 && (
          <div className="mt-3" data-testid="anf-answers">
            <h5 className="text-[12px] font-semibold uppercase tracking-[0.04em] text-ink-muted mb-1">{t('anf_answers')}</h5>
            {a.answers.map((x) => <Answer key={x.key} x={x} />)}
          </div>
        )}
        {(a.customer_answers || []).length > 0 && (
          <div className="mt-3" data-testid="anf-customer-answers">
            <h5 className="text-[12px] font-semibold uppercase tracking-[0.04em] text-ink-muted mb-1">{t('anf_about_customer')}</h5>
            {a.customer_answers.map((x) => <Answer key={x.key} x={x} />)}
          </div>
        )}
      </Box>

      {(a.consent || web || viaForm) && (
        <Box title={t('anf_consent')} testid="anf-consent">
          {a.consent?.given ? (
            <>
              <p className="text-[13.5px] text-ink">{t('anf_consent_at', { d: dt(a.consent.at) })}</p>
              {a.consent.text && (
                <details className="mt-1.5 text-[12.5px] text-ink-muted">
                  <summary className="cursor-pointer text-teal font-semibold">{t('anf_consent_text')}</summary>
                  <p className="mt-1.5 whitespace-pre-line">{a.consent.text}</p>
                  {a.consent.version && <p className="mt-1">{t('anf_consent_version', { v: a.consent.version })}</p>}
                </details>
              )}
            </>
          ) : (
            <p className="text-[13px] text-ink-muted">{t('anf_consent_none')}</p>
          )}
        </Box>
      )}

      {(a.history || []).length > 0 && (
        <Box title={t('w2c_history')} testid="anf-history">
          <ul className="grid gap-1.5 text-[13.5px]">
            {a.history.map((h, i) => (
              <li key={`${h.action}-${h.at}-${i}`} className="flex flex-wrap items-baseline gap-x-2" data-testid="anf-history-row">
                <b className="font-semibold text-ink">{t(`w2c_ev_${h.action}`)}</b>
                <span className="text-ink-muted">
                  {dt(h.at)}{' · '}{h.by_name || t(h.action === 'auto_spam' ? 'w2c_ev_by_system' : 'w2c_ev_by_unknown')}
                </span>
                {h.note && <span className="w-full text-[12.5px] text-ink-muted">{h.note}</span>}
              </li>
            ))}
          </ul>
        </Box>
      )}

      {dialog === 'decline' && (
        <DeclineDialog a={a} t={t} onClose={() => setDialog(null)} onDone={afterDecline} onUndone={async () => { await load(); onChanged?.('reopened'); }} />
      )}
      {dialog === 'merge' && merge && (
        <MergeDialog a={a} merge={merge} t={t} onClose={() => setDialog(null)} onDone={afterMerge} />
      )}
    </div>
  );
}

function Answer({ x }) {
  return (
    <div className="flex items-baseline justify-between gap-3 py-1.5 text-[13.5px]" style={{ borderTop: `1px solid ${LINE}` }}>
      <span className="min-w-0 text-ink-muted">{x.label}</span>
      <span className="text-ink font-semibold text-right">{x.value_label ?? String(x.value ?? '—')}</span>
    </div>
  );
}

/* ── dialogs ──────────────────────────────────────────────────────── */

function Dialog({ title, sub, onClose, children, testid, t }) {
  useEscapeKey(true, onClose);
  return (
    <div className="fixed inset-0 z-[90] grid place-items-center bg-[rgba(26,58,82,.28)] p-4"
         onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div role="dialog" aria-modal="true" aria-labelledby={`${testid}-h`} data-testid={testid}
           className="w-full max-w-[420px] rounded-[14px] bg-paper border border-sm-border shadow-xl p-4">
        <div className="flex items-start gap-2 mb-3">
          <div className="min-w-0 flex-1">
            <h2 id={`${testid}-h`} className="font-headings font-bold text-[17px] leading-snug text-ink">{title}</h2>
            {sub && <p className="text-[12.5px] text-ink-muted mt-0.5">{sub}</p>}
          </div>
          <button type="button" onClick={onClose} aria-label={t('ui_close')}
                  className="w-8 h-8 grid place-items-center rounded-lg hover:bg-cream-soft text-ink-muted"><X size={16} /></button>
        </div>
        {children}
      </div>
    </div>
  );
}

function DeclineDialog({ a, t, onClose, onDone, onUndone }) {
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const ref = useRef(null);
  useEffect(() => { ref.current?.focus(); }, []);
  const save = async () => {
    setBusy(true);
    try {
      await api.post(`/api/jobs/${a.id}/decline`, { reason: reason.trim() || null });
      /* Undo for a few seconds: the same as "Wieder öffnen". */
      toast.success(t('anf_declined_done'), {
        duration: 6000,
        action: {
          label: t('undo'),
          onClick: async () => {
            try {
              await api.post(`/api/jobs/${a.id}/reopen`);
              await onUndone?.();
            } catch (err) {
              toast.error(formatError(err));
            }
          },
        },
      });
      onDone();
    } catch (e) {
      toast.error(formatError(e));
      setBusy(false);
    }
  };
  return (
    <Dialog title={t('anf_decline_title')} sub={[a.contact?.name || a.customer?.name, a.leistung?.label || a.title].filter(Boolean).join(' · ')}
            onClose={onClose} testid="anf-decline-dialog" t={t}>
      <label className="grid gap-1 text-[12.5px] font-semibold text-ink-muted">
        {t('anf_decline_reason')}
        <textarea ref={ref} rows={3} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)}
                  className="input text-[14px]" placeholder={t('anf_decline_ph')} data-testid="anf-decline-reason" />
      </label>
      <p className="text-[12px] text-ink-muted mt-2">{t('anf_decline_note')}</p>
      <div className="flex justify-end gap-2 mt-4">
        <button type="button" className="btn-ghost text-sm min-h-[40px] px-3" onClick={onClose}>{t('ui_cancel')}</button>
        <button type="button" className="btn-primary text-sm min-h-[40px] px-4" disabled={busy}
                onClick={save} data-testid="anf-decline-save">{t('anf_decline')}</button>
      </div>
    </Dialog>
  );
}

function MergeDialog({ a, merge, t, onClose, onDone }) {
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true);
    try {
      const { data } = await api.post(`/api/jobs/${a.id}/merge-customer`, { customer_id: merge.customer_id });
      toast.success(t(data?.deleted_customer_id ? 'anf_merge_done_deleted' : 'anf_merge_done', { name: merge.name }));
      onDone();
    } catch (e) {
      toast.error(formatError(e));
      setBusy(false);
    }
  };
  return (
    <Dialog title={t('anf_merge_q', { name: merge.name })} onClose={onClose} testid="anf-merge-dialog" t={t}>
      <p className="text-[13.5px] text-ink">{t('anf_merge_explain', { name: merge.name, typed: a.contact?.name || a.customer?.name || '' })}</p>
      <div className="flex justify-end gap-2 mt-4">
        <button type="button" className="btn-ghost text-sm min-h-[40px] px-3" onClick={onClose}>{t('ui_cancel')}</button>
        <button type="button" className="btn-primary text-sm min-h-[40px] px-4" disabled={busy}
                onClick={save} data-testid="anf-merge-save">{t('anf_merge_do')}</button>
      </div>
    </Dialog>
  );
}
