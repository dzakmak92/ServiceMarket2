import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle, Eye, Download, Share2, Ban, CheckCircle2, CreditCard, Send, FolderOpen,
  FileText, Trash2, Banknote, Loader2,
} from 'lucide-react';
import api from '../../../api/client';
import LoadError from '../../../components/LoadError';
import { fmtEur } from '../../../utils/money';
import { Tag, LINE, SUNK } from '../arbeit/ui';
import { Steps, Sect, IconBtn, SBtn, STRONG } from './ui';
import { rowState, historySteps, nextMove } from './rechnungenLogic';
import { bare2, ddmm } from './format';

const METHODS = ['transfer', 'cash', 'card', 'other'];
export const methodLabel = (t, m) => (METHODS.includes(m) ? t(`myinv_method_${m}`) : (m || ''));

/** The VAT line's label: "USt 20 %" when every line carries the same rate,
 *  else plain "USt". Only a label — the figure is the server's vat_total. */
export function vatLabel(t, lines) {
  const rates = [...new Set((lines || []).map((l) => Number(l.vat_rate)).filter((r) => r > 0))];
  return rates.length === 1 ? t('rsr_vat_rate', { r: String(rates[0]).replace('.', ',') }) : t('rsr_vat');
}

/** History steps with their words, for <Steps>. */
export function viewSteps(steps, t) {
  return steps.map((s) => {
    const v = { key: s.key, state: s.state, title: t(s.title) };
    if (s.key === 'issued') v.date = ddmm(s.date);
    else if (s.key === 'due') { v.sub = t(s.sub); v.date = ddmm(s.date); }
    else if (s.key.startsWith('pay-')) {
      v.sub = [fmtEur(Math.abs(s.amount)), methodLabel(t, s.method)].filter(Boolean).join(' · ');
      v.date = ddmm(s.date);
    } else if (s.key.startsWith('rem-')) { v.sub = t('rsr_h_recorded'); v.date = ddmm(s.date); }
    else if (s.key === 'cancelled') v.date = s.date ? ddmm(s.date) : '';
    else if (s.key === 'next') {
      if (s.state === 'late') { v.sub = t('rsr_h_owed_now'); v.date = t('rsr_now'); }
      else { v.sub = t('rsr_h_waiting_level'); v.date = t('rsr_from', { d: ddmm(s.date) }); }
    } else if (s.key === 'wait') { v.sub = t('rsr_open_amount', { v: fmtEur(s.open) }); v.date = s.date ? t('rsr_until', { d: ddmm(s.date) }) : ''; }
    else if (s.key === 'draft') v.sub = t('myinv_draft_hint');
    return v;
  });
}

/** The path that finishes a draft: the job's editor, or the jobless one. */
export const draftHref = (inv) => (inv.job_id
  ? `/jobs/${inv.job_id}/invoice?invoice=${inv.id}` : `/invoices/${inv.id}/edit`);

/**
 * The panel beside the list: the selected invoice's amount, payments and
 * history, with the one move that takes it on and a way into its Akte.
 * Reads GET /api/invoices/{id} (payments, lines) and …/reminders; every
 * button calls the page's own action, the same the old card called.
 */
export default function DetailPanel({ inv, t, act, busy, ovRow, stamp }) {
  const [det, setDet] = useState(null);
  const [rem, setRem] = useState([]);
  const [failed, setFailed] = useState(null);
  const [again, setAgain] = useState(0);

  useEffect(() => {
    let live = true;
    Promise.all([
      api.get(`/api/invoices/${inv.id}`).then((r) => r.data),
      inv.status === 'draft' ? Promise.resolve([])
        : api.get(`/api/invoices/${inv.id}/reminders`).then((r) => r.data?.reminders || []),
    ]).then(([d, r]) => { if (live) { setDet(d); setRem(r); setFailed(null); } })
      .catch((e) => { if (live) setFailed(e); });
    return () => { live = false; };
  }, [inv.id, stamp, inv.status, again]);

  const s = rowState(inv);
  const move = nextMove(inv, { overdueRow: ovRow });
  const isDraft = s.key === 'draft';
  const brutto = Number(inv.brutto_total || 0);
  const netto = Number(inv.netto_total || 0);
  const vat = isDraft ? Math.round((brutto - netto) * 100) / 100 : Number(inv.vat_total || 0);
  const prior = Number(inv.prior_payments_gross || 0);
  // "Noch keine Zahlung" only once the payments were really read.
  const unread = !det && !isDraft;
  const payments = det?.payments || [];
  const paid = Number(inv.paid_total || 0);
  const pct = brutto > 0 ? Math.min(100, Math.round((paid / brutto) * 100)) : 0;
  const payable = !isDraft && s.key !== 'storno' && s.key !== 'cancelled' && s.key !== 'paid';
  const steps = viewSteps(historySteps(inv, { payments, reminders: rem, overdueRow: ovRow }), t);

  const tagText = s.key === 'overdue' ? t('rsr_late_days', { n: s.late }) : t(
    { draft: 'myinv_status_draft', sent: 'rsr_st_sent', partial: 'rsr_st_partial', paid: 'rsr_st_paid',
      storno: 'rsr_st_storno', cancelled: 'myinv_status_cancelled' }[s.key]);

  return (
    <div className="bg-paper rounded-2xl p-[18px] flex flex-col gap-3.5 min-w-0 max-h-[calc(100vh-96px)] overflow-y-auto overflow-x-hidden"
         style={{ border: `1px solid ${LINE}`, scrollbarWidth: 'thin' }} data-testid="rsr-detail">
      <div>
        <div className="flex items-center justify-between gap-2">
          {isDraft
            ? <span className="inline-flex items-center h-[22px] px-2 rounded-md text-[12px] font-semibold text-ink-muted" style={{ boxShadow: `inset 0 0 0 1px ${STRONG}` }}>{tagText}</span>
            : <Tag tone={s.tone}>{s.key === 'overdue' && <AlertTriangle size={13} className="inline mr-1 -mt-0.5" aria-hidden="true" />}{tagText}</Tag>}
          <span className="text-[13px] text-ink-muted whitespace-nowrap">
            {isDraft ? t('myinv_no_number_yet') : inv.due_date && s.key !== 'storno' && s.key !== 'cancelled' ? t('rsr_due_on', { d: ddmm(inv.due_date) }) : ''}
          </span>
        </div>
        <h2 className="font-headings font-bold text-[21px] leading-[26px] tracking-[-0.01em] text-ink mt-2 tabular-nums" data-testid="rsr-detail-number">
          {inv.invoice_number || t('rsr_draft_title')}
        </h2>
        <p className="text-[13px] leading-[18px] text-ink-muted mt-0.5 truncate">
          {[inv.customer_snapshot?.name, inv.job_title || (!inv.job_id ? t('rsr_external_invoice') : null)].filter(Boolean).join(' · ')}
        </p>
        {!isDraft && (
          <div className="flex flex-wrap items-center gap-1.5 mt-3" data-testid={`myinv-actions-${inv.id}`}>
            <IconBtn label={t('myinv_btn_preview')} onClick={() => act.preview(inv)} disabled={busy} data-testid={`myinv-preview-${inv.id}`}>
              {busy ? <Loader2 size={15} className="animate-spin" /> : <Eye size={15} />}
            </IconBtn>
            <IconBtn label={t('myinv_btn_download')} onClick={() => act.download(inv)} disabled={busy} data-testid={`myinv-download-${inv.id}`}>
              <Download size={15} />
            </IconBtn>
            <IconBtn label={t('myinv_btn_share')} onClick={() => act.share(inv)} disabled={busy} data-testid={`myinv-share-${inv.id}`}>
              <Share2 size={15} />
            </IconBtn>
            {s.key !== 'storno' && s.key !== 'cancelled' && (
              <IconBtn label={t('myinv_btn_storno')} onClick={() => act.storno(inv)} disabled={busy}
                       className="text-[#ab3c4a]" data-testid={`myinv-storno-${inv.id}`}>
                <Ban size={15} />
              </IconBtn>
            )}
            {payable && (
              <button type="button" onClick={() => act.markPaid(inv)} disabled={busy}
                      className="ml-auto inline-flex items-center gap-1 h-9 px-2 rounded-[10px] text-[12.5px] font-semibold whitespace-nowrap text-green-text hover:bg-green-pos/10 disabled:opacity-50"
                      data-testid={`myinv-paid-${inv.id}`}>
                <CheckCircle2 size={14} aria-hidden="true" />{t('myinv_btn_paid')}
              </button>
            )}
            {s.key === 'paid' && (
              <span className="ml-auto inline-flex items-center gap-1 text-[12.5px] font-semibold text-green-text">
                <CheckCircle2 size={14} aria-hidden="true" />{t('myinv_status_paid')}
              </span>
            )}
          </div>
        )}
      </div>

      <Sect label={t('rsr_amount')} right={<span className="font-medium">€</span>} testid="rsr-detail-amount">
        <dl className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 gap-y-[5px] text-[13.5px] leading-[19px]">
          <dt className="text-ink-muted">{t('rsr_net_label')}</dt><dd className="text-right tabular-nums font-medium">{bare2(netto)}</dd>
          <dt className="text-ink-muted">{vatLabel(t, det?.lines)}</dt><dd className="text-right tabular-nums font-medium">{bare2(vat)}</dd>
          <dt className="pt-1.5 mt-0.5 font-bold text-ink" style={{ borderTop: '2px solid #1a3a52' }}>{t('rsr_gross_label')}</dt>
          <dd className="pt-1.5 mt-0.5 text-right tabular-nums font-headings font-bold text-[16px] leading-5" style={{ borderTop: '2px solid #1a3a52' }}>{bare2(brutto)}</dd>
          {prior > 0.005 && (<>
            <dt className="text-ink-muted">{t('rsr_prior')}</dt><dd className="text-right tabular-nums font-medium">−{bare2(prior)}</dd>
            <dt className="font-semibold text-ink">{t('proinv_rest')}</dt><dd className="text-right tabular-nums font-semibold">{bare2(brutto - prior)}</dd>
          </>)}
        </dl>
      </Sect>

      <Sect label={t('rsr_payments')} testid="rsr-detail-payments"
            right={payable ? (
              <button type="button" onClick={() => act.addPayment(inv)} className="text-[13px] font-semibold text-teal hover:underline"
                      data-testid={`myinv-online-payment-${inv.id}`}>+ {t('rsr_payment_short')}</button>
            ) : null}>
        {failed ? <LoadError compact error={failed} onRetry={() => setAgain((n) => n + 1)} /> : unread ? (
          <p className="text-[13px] text-ink-muted">…</p>
        ) : payments.length > 0 ? (
          <>
            <dl className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 gap-y-[5px] text-[13.5px] leading-[19px]">
              {payments.map((p) => (
                <React.Fragment key={p.id}>
                  <dt className="text-ink-muted truncate">{ddmm(p.paid_on)} · {methodLabel(t, p.method)}</dt>
                  <dd className={`text-right tabular-nums font-medium ${Number(p.amount) < 0 ? 'text-[#ab3c4a]' : ''}`}>{bare2(p.amount)}</dd>
                </React.Fragment>
              ))}
            </dl>
            {s.key !== 'cancelled' && s.key !== 'storno' && (
              <>
                <div className="h-1.5 rounded-full overflow-hidden mt-2 mb-1" style={{ background: SUNK }} data-testid={`myinv-progress-${inv.id}`}>
                  <i className="block h-full bg-green-pos" style={{ width: `${pct}%` }} />
                </div>
                <p className="text-[12px] leading-4 text-ink-muted">
                  {t('rsr_paid_pct', { v: fmtEur(paid), p: pct })}
                  {s.open > 0.005 && <> · {t('rsr_still_open')} <b className="text-ink">{fmtEur(s.open)}</b></>}
                </p>
              </>
            )}
          </>
        ) : (
          <p className="text-[13px] text-ink-muted">{isDraft ? t('rsr_not_sent') : t('rsr_no_payment')}</p>
        )}
        {move.kind === 'refund' && (
          <div className="mt-2 rounded-[10px] p-2.5 text-[12.5px] text-ink" style={{ background: '#fbebcb' }} data-testid={`myinv-credit-${inv.id}`}>
            {t('myinv_credit_open', { v: fmtEur(paid) })}
          </div>
        )}
        {move.kind === 'storno_paid' && (
          <div className="mt-2 rounded-[10px] p-2.5 text-[12.5px] text-ink" style={{ background: '#fbebcb' }} data-testid={`myinv-storno-paid-${inv.id}`}>
            {t('myinv_storno_payment_check', { v: fmtEur(paid) })}
          </div>
        )}
      </Sect>

      <Sect label={t(s.key === 'overdue' || rem.length ? 'rsr_reminders' : 'rsr_history')} testid="rsr-detail-history">
        <Steps steps={steps} testid="rsr-detail-steps" />
      </Sect>

      <div className="sticky -bottom-[18px] -mx-[18px] -mb-[18px] mt-auto px-[18px] pt-3 pb-[18px] bg-paper flex gap-2 flex-wrap z-[2]"
           style={{ borderTop: `1px solid ${LINE}` }}>
        <MainAction inv={inv} move={move} t={t} act={act} busy={busy} className={isDraft ? 'flex-1 min-w-0' : 'w-full'} />
        {isDraft ? (
          <button type="button" onClick={() => act.deleteDraft(inv)} disabled={busy}
                  className="inline-flex items-center justify-center gap-1.5 h-10 px-3 rounded-[10px] text-[13.5px] font-semibold text-red-text hover:bg-red-warn/10 disabled:opacity-50"
                  data-testid={`myinv-delete-${inv.id}`}>
            <Trash2 size={15} aria-hidden="true" />{t('myinv_delete_draft')}
          </button>
        ) : (
          <SBtn onClick={() => act.openAkte(inv)} className="flex-none" data-testid={`myinv-open-${inv.id}`}>
            <FolderOpen size={17} aria-hidden="true" />{t('rsr_open')}
          </SBtn>
        )}
      </div>
    </div>
  );
}

/** The primary button for the next move. */
export function MainAction({ inv, move, t, act, busy, className = 'flex-1 min-w-0' }) {
  const cls = `inline-flex items-center justify-center gap-2 h-10 px-4 rounded-[10px] text-[14px] font-semibold whitespace-nowrap bg-teal text-paper hover:bg-teal-deep disabled:opacity-50 transition-colors duration-ui [&>svg]:shrink-0 ${className}`;
  if (move.kind === 'draft') {
    return (
      <Link to={draftHref(inv)} className={cls} data-testid={`myinv-continue-${inv.id}`}>
        <FileText size={16} aria-hidden="true" />{t(inv.job_id ? 'myinv_continue_draft' : 'myinv_finish_draft')}
      </Link>
    );
  }
  if (move.kind === 'remind' || move.kind === 'remind_wait') {
    return (
      <button type="button" onClick={() => act.openAkte(inv, 'mahnung')} className={cls} data-testid={`rsr-remind-${inv.id}`}>
        <Send size={16} aria-hidden="true" />{t(move.kind === 'remind' ? 'rsr_remind_send' : 'rsr_remind_view')}
      </button>
    );
  }
  if (move.kind === 'await') {
    return (
      <button type="button" onClick={() => act.addPayment(inv)} disabled={busy} className={cls} data-testid={`rsr-main-pay-${inv.id}`}>
        <CreditCard size={16} aria-hidden="true" />{t('myinv_payment_add')}
      </button>
    );
  }
  if (move.kind === 'refund') {
    return (
      <button type="button" onClick={() => act.refund(inv)} disabled={busy} className={cls} data-testid={`myinv-refund-${inv.id}`}>
        <Banknote size={16} aria-hidden="true" />{t('myinv_refund_add')}
      </button>
    );
  }
  if (move.kind === 'storno_paid') {
    return (
      <button type="button" onClick={() => act.addPayment(inv)} disabled={busy} className={cls}>
        <CreditCard size={16} aria-hidden="true" />{t('myinv_payments_view')}
      </button>
    );
  }
  return (
    <button type="button" onClick={() => act.preview(inv)} disabled={busy} className={cls} data-testid={`rsr-main-pdf-${inv.id}`}>
      <Eye size={16} aria-hidden="true" />{t('rsr_pdf_view')}
    </button>
  );
}
