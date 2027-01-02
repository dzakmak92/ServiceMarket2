import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ChevronLeft, Download, Link2, MoreHorizontal, AlertTriangle, Send, Copy, Check, Mail, Undo2,
  Eye, Ban, CheckCircle2, CreditCard, Landmark, Loader2, FileText, Banknote, Phone,
} from 'lucide-react';
import api from '../../../api/client';
import LoadError from '../../../components/LoadError';
import useBusy from '../../../hooks/useBusy';
import useOverlay from '../../../hooks/useOverlay';
import { showError } from '../../../utils/showError';
import EInvoiceActions from '../../../components/pro/EInvoiceActions';
import DocumentMailPanel from '../../../components/pro/DocumentMailPanel';
import SendDocumentDialog from '../../../components/pro/SendDocumentDialog';
import { fmtEur, fmtDateLong, fmtQty } from '../../../utils/money';
import { Tag, LINE, SUNK } from '../arbeit/ui';
import { Steps, FlowBar, KontoRow, SBtn, STRONG } from './ui';
import {
  normalizeRow, snap, rowState, historySteps, nextMove, flowSteps,
} from './rechnungenLogic';
import { stage, reminderText, reminderMailto } from './dunning';
import { viewSteps, vatLabel, methodLabel, draftHref, MainAction } from './DetailPanel';
import { bare2, ddmm, ddmmyyyy } from './format';
import OwnerLink from '../../../components/OwnerLink';

const DOC_TITLE = {
  standard: 'rsr_doc_standard', abschlag: 'rsr_doc_abschlag', schluss: 'rsr_doc_schluss',
  storno: 'rsr_doc_storno', correction: 'rsr_doc_standard',
};

/**
 * The Rechnung-Akte: one invoice opened (/my-invoices?rg=<id>), as the design
 * draws screen 17 — where it stands in the job's chain, the document itself,
 * and beside it the next step, the account sheet, the payments and the
 * reminders.
 *
 * The document on the left is drawn from what the server froze at issue
 * (snapshots, lines, totals). It is a reading view: the PDF — one click
 * away — is the invoice, with every mandatory note, the per-rate VAT bands,
 * the deductions and the GiroCode.
 */
export default function RechnungAkte({ id, t, act, stamp, backTo, focus }) {
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(null);
  const [mailStamp, setMailStamp] = useState(0);
  const [menu, setMenu] = useState(false);
  const menuRef = useRef(null);

  const load = useCallback(async () => {
    setFailed(null);
    let gap = null;  // what could not be read besides the invoice itself
    const miss = (empty) => (e) => { gap = e; return empty; };
    try {
      const { data: det } = await api.get(`/api/invoices/${id}`);
      const [list, rem, ovl, job, pro] = await Promise.all([
        det.customer_id
          ? api.get('/api/invoices', { params: { customer_id: det.customer_id, per_page: 200 } })
            .then((r) => r.data?.invoices || []).catch(() => [])
          : Promise.resolve([]),
        det.status === 'draft' ? Promise.resolve([])
          : api.get(`/api/invoices/${id}/reminders`).then((r) => r.data?.reminders || []).catch(miss([])),
        api.get('/api/invoices/overdue').then((r) => r.data?.invoices || []).catch(miss([])),
        det.job_id ? api.get(`/api/jobs/${det.job_id}`).then((r) => r.data).catch(() => null) : Promise.resolve(null),
        api.get('/api/profile/pro').then((r) => r.data).catch(() => null),
      ]);
      const row = list.find((r) => r.id === id) || {};
      setData({
        det, rem, job, pro, gap,
        inv: { ...normalizeRow({ ...row, ...det, customer_name: row.customer_name }), payments: det.payments || [] },
        ovRow: ovl.find((r) => r.id === id) || null,
      });
    } catch (e) {
      setFailed(e);
    }
  }, [id]);
  useEffect(() => { load(); }, [load, stamp]);

  useOverlay(menu, () => setMenu(false), { lock: false });
  useEffect(() => {
    if (!menu) return undefined;
    const off = (e) => { if (menuRef.current && !menuRef.current.contains(e.target)) setMenu(false); };
    document.addEventListener('mousedown', off);
    return () => document.removeEventListener('mousedown', off);
  }, [menu]);

  useEffect(() => {
    if (data && focus === 'mahnung') document.getElementById('rsr-next')?.scrollIntoView({ block: 'center' });
  }, [data, focus]);

  const crumb = (
    <Link to={backTo} className="tap-44 inline-flex items-center gap-1.5 text-[13px] leading-[18px] font-semibold text-teal mb-1.5"
          data-testid="rsr-akte-back">
      <ChevronLeft size={16} aria-hidden="true" />{t('side_invoices')}
      {data?.inv && <span className="font-medium text-ink-muted">· {data.inv.invoice_number || t('myinv_status_draft')}</span>}
    </Link>
  );

  if (failed && !data) {
    return (
      <Shell>{crumb}<div data-testid="rsr-akte-failed"><LoadError error={failed} onRetry={load} title={t('rsr_akte_failed')} className="mt-4" /></div></Shell>
    );
  }
  if (!data) {
    return <Shell>{crumb}<div className="flex justify-center py-20"><Loader2 size={24} className="text-teal animate-spin" /></div></Shell>;
  }

  const { inv, det, rem, job, pro, ovRow } = data;
  const s = rowState(inv);
  const move = nextMove(inv, { overdueRow: ovRow });
  const cust = snap(det.customer_snapshot);
  const custName = cust.company_name || cust.name || inv.customer_snapshot?.name || '';
  const addr = [cust.address, [cust.postal_code, cust.city].filter(Boolean).join(' ')].filter(Boolean).join(', ');
  const title = inv.job_title || t(DOC_TITLE[inv.type] || 'rsr_doc_standard');
  const isDraft = s.key === 'draft';
  const tagText = s.key === 'overdue' ? t('rsr_late_days', { n: s.late }) : t(
    { draft: 'myinv_status_draft', sent: 'rsr_st_sent', partial: 'rsr_st_partial', paid: 'rsr_st_paid',
      storno: 'rsr_st_storno', cancelled: 'myinv_status_cancelled' }[s.key]);
  const flow = flowSteps(inv, { job }).map((f) => ({
    ...f,
    label: t(f.label),
    sub: f.sub ? t(f.sub, { d: ddmm(f.date) }) : f.key === 'job' ? f.ref : f.date ? ddmm(f.date) : '',
  }));
  const steps = viewSteps(historySteps(inv, { payments: inv.payments, reminders: rem, overdueRow: ovRow }), t);
  const reload = async () => { await act.reload(); };
  const gapError = failed || data.gap;
  const payable = !isDraft && s.key !== 'storno' && s.key !== 'cancelled' && s.key !== 'paid';

  return (
    <Shell>
      {crumb}
      <div className="flex justify-between items-end gap-5 mb-4 flex-wrap" data-testid="rsr-akte">
        <div className="min-w-0">
          {isDraft
            ? <span className="inline-flex items-center h-[22px] px-2 rounded-md text-[12px] font-semibold text-ink-muted" style={{ boxShadow: `inset 0 0 0 1px ${STRONG}` }}>{tagText}</span>
            : <Tag tone={s.tone} testid="rsr-akte-tag">{s.key === 'overdue' && <AlertTriangle size={13} className="inline mr-1 -mt-0.5" aria-hidden="true" />}{tagText}</Tag>}
          <h1 className="font-headings font-bold text-[24px] lg:text-[28px] leading-[34px] text-ink mt-2" data-testid="rsr-akte-title">{title}</h1>
          <p className="text-[14px] leading-5 text-ink-muted mt-1">
            {inv.customer_id
              ? <Link to={`/customers/${inv.customer_id}`} className="font-semibold text-teal hover:underline">{custName}</Link>
              : custName}
            {addr && <> · {addr}</>}
            {inv.invoice_number && <> · <span className="font-medium tabular-nums">{inv.invoice_number}</span></>}
            {' · '}{t('rsr_gross_suffix', { v: fmtEur(inv.brutto_total) })}
          </p>
        </div>
        {!isDraft && (
          <div className="flex items-center gap-2">
            <SBtn onClick={() => act.preview(inv)} data-testid="rsr-akte-pdf"><Download size={17} aria-hidden="true" />{t('rsr_pdf')}</SBtn>
            <SBtn onClick={() => act.share(inv)} data-testid="rsr-akte-share"><Link2 size={17} aria-hidden="true" />{t('rsr_link')}</SBtn>
            <div className="relative" ref={menuRef}>
              <SBtn onClick={() => setMenu((m) => !m)} aria-label={t('rsr_more_actions')} aria-expanded={menu}
                    className="px-3" data-testid="rsr-akte-more">
                <MoreHorizontal size={18} aria-hidden="true" />
              </SBtn>
              {menu && (
                <div className="absolute right-0 top-12 lg:top-11 w-[240px] lg:w-[260px] bg-paper rounded-[10px] p-1.5 z-20"
                     style={{ border: `1px solid ${LINE}`, boxShadow: '0 1px 2px rgba(26,58,82,.06), 0 12px 32px -12px rgba(26,58,82,.22)' }}
                     role="menu" data-testid="rsr-akte-menu">
                  <MenuItem icon={Eye} onClick={() => { setMenu(false); act.preview(inv); }}>{t('myinv_btn_preview')}</MenuItem>
                  <MenuItem icon={Download} onClick={() => { setMenu(false); act.download(inv); }} testid="rsr-akte-download">{t('myinv_btn_download')}</MenuItem>
                  {payable && (
                    <MenuItem icon={CheckCircle2} onClick={() => { setMenu(false); act.markPaid(inv); }} testid="rsr-akte-markpaid">{t('myinv_btn_paid')}</MenuItem>
                  )}
                  {s.key !== 'storno' && s.key !== 'cancelled' && (
                    <MenuItem icon={Ban} danger onClick={() => { setMenu(false); act.storno(inv); }} testid="rsr-akte-storno">{t('rsr_storno_menu')}</MenuItem>
                  )}
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {gapError && <LoadError compact error={gapError} onRetry={load} className="mb-3" />}

      <FlowBar steps={flow} testid="rsr-akte-flow" />

      <div className="grid gap-5 items-start grid-cols-1 lg:grid-cols-[minmax(0,1fr)_320px] xl:grid-cols-[minmax(0,1fr)_360px]">
        <div className="min-w-0 order-2 lg:order-1">
          <Paper inv={inv} det={det} cust={cust} custName={custName} t={t} overdue={s.key === 'overdue'} />
          {!isDraft && (
            <p className="text-[12.5px] text-ink-muted mt-3 flex items-center gap-1.5 flex-wrap">
              {t('rsr_paper_note')}
              <button type="button" onClick={() => act.preview(inv)} className="tap-44 font-semibold text-teal hover:underline" data-testid="rsr-akte-pdf2">
                {t('rsr_pdf_view')}
              </button>
            </p>
          )}
        </div>

        <aside className="flex flex-col gap-4 min-w-0 order-1 lg:order-2 lg:sticky lg:top-20">
          <NextCard inv={inv} s={s} move={move} ovRow={ovRow} pro={pro} t={t} act={act}
                    reload={async () => { await load(); await reload(); setMailStamp((n) => n + 1); }} />

          <section className="bg-paper rounded-2xl px-[18px] py-4" style={{ border: `1px solid ${LINE}` }} data-testid="rsr-akte-konto">
            <h4 className="flex items-center justify-between text-[13px] font-semibold text-ink-muted mb-1">
              {t('rsr_konto')}
              <span className="inline-flex items-center h-[22px] px-2 rounded-md text-[12px] font-semibold text-ink-muted" style={{ boxShadow: `inset 0 0 0 1px ${STRONG}` }}>{t('rsr_brutto')}</span>
            </h4>
            <KontoRow k={t(inv.type === 'storno' ? 'rsr_f_credit' : 'rsr_f_invoice')} v={fmtEur(inv.brutto_total)} />
            {!isDraft && <KontoRow kind="sub" k={t('rsr_vat_of', { l: vatLabel(t, det.lines) })} v={fmtEur(det.vat_total)} />}
            {Number(det.prior_payments_gross || 0) > 0.005 && (
              <KontoRow k={t('rsr_prior')} v={`− ${fmtEur(det.prior_payments_gross)}`} />
            )}
            {(inv.payments || []).map((p) => (
              <KontoRow key={p.id} k={`${ddmm(p.paid_on)} ${methodLabel(t, p.method)}`}
                        v={Number(p.amount) < 0 ? `+ ${fmtEur(-Number(p.amount))}` : `− ${fmtEur(p.amount)}`} />
            ))}
            {s.key === 'cancelled' || s.key === 'storno'
              ? <KontoRow kind="tot" k={t(s.key === 'cancelled' ? 'myinv_status_cancelled' : 'rsr_st_storno')} v="–" />
              : isDraft ? null
                : <KontoRow kind="tot" k={t(s.open > 0.005 ? 'rsr_open_label' : 'rsr_saldo')} v={fmtEur(s.open)} testid="rsr-akte-open" />}
          </section>

          <section className="bg-paper rounded-2xl px-[18px] py-4" style={{ border: `1px solid ${LINE}` }} data-testid="rsr-akte-payments">
            <h4 className="flex items-center justify-between text-[13px] font-semibold text-ink-muted mb-2.5">
              {t('rsr_payments')}
              {(payable || (inv.payments || []).length > 0) && !isDraft && (
                <button type="button" onClick={() => act.addPayment(inv)} className="tap-44 font-semibold text-teal hover:underline"
                        data-testid="rsr-akte-addpay">
                  {payable ? `+ ${t('myinv_payment_add')}` : t('myinv_payments_view')}
                </button>
              )}
            </h4>
            {(inv.payments || []).length > 0 ? (
              <dl className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 gap-y-[5px] text-[13.5px] leading-[19px]">
                {inv.payments.map((p) => (
                  <React.Fragment key={p.id}>
                    <dt className="text-ink-muted min-w-0 truncate">{ddmm(p.paid_on)} · {methodLabel(t, p.method)}{p.note ? ` · ${p.note}` : ''}</dt>
                    <dd className={`text-right tabular-nums font-medium ${Number(p.amount) < 0 ? 'text-[#ab3c4a]' : ''}`}>{fmtEur(p.amount)}</dd>
                  </React.Fragment>
                ))}
              </dl>
            ) : (
              <div className="flex gap-2.5 items-start rounded-[10px] px-3 py-2.5 text-[13px] leading-[18px]" style={{ background: SUNK }}>
                <Landmark size={16} className="mt-px shrink-0 text-ink-muted" aria-hidden="true" />
                <span>{isDraft ? t('rsr_not_sent') : t('rsr_no_payment')}
                  {!isDraft && inv.invoice_number && <span className="block text-ink-muted">{t('rsr_no_payment_hint', { n: inv.invoice_number, v: fmtEur(s.open) })}</span>}
                </span>
              </div>
            )}
          </section>

          {!isDraft && (
            <DocumentMailPanel kind="invoice" id={inv.id} t={t} refresh={mailStamp}
                               enabled={s.key !== 'cancelled' && !inv.cancelled_at} />
          )}

          <section className="bg-paper rounded-2xl px-[18px] py-4" style={{ border: `1px solid ${LINE}` }} data-testid="rsr-akte-history">
            <h4 className="flex items-center justify-between text-[13px] font-semibold text-ink-muted mb-2.5">
              {t(s.key === 'overdue' || rem.length ? 'rsr_reminders' : 'rsr_history')}
              {ovRow?.last_reminder_undoable && ovRow?.last_reminder_id && (
                <UndoReminder inv={inv} ovRow={ovRow} t={t} reload={async () => { await load(); await reload(); }} />
              )}
            </h4>
            <Steps steps={steps} testid="rsr-akte-steps" />
          </section>

          {!isDraft && (
            <section className="bg-paper rounded-2xl overflow-hidden" style={{ border: `1px solid ${LINE}` }} data-testid="rsr-akte-einv">
              <h4 className="text-[13px] font-semibold text-ink-muted px-[18px] pt-4 pb-1">{t('rsr_einvoice')}</h4>
              <EInvoiceActions invoice={inv} t={t} stacked />
            </section>
          )}
        </aside>
      </div>
    </Shell>
  );
}

function Shell({ children }) {
  return (
    <div className="min-h-screen bg-cream pb-28 md:pb-12">
      <div className="px-4 md:px-6 xl:px-8 py-5 lg:py-6 max-w-[1500px] mx-auto">{children}</div>
    </div>
  );
}

function MenuItem({ icon: Icon, children, danger, onClick, testid }) {
  return (
    <button type="button" role="menuitem" onClick={onClick} data-testid={testid}
            className={`flex w-full items-center gap-2.5 px-2.5 h-11 lg:h-10 rounded-lg text-left text-[14px] font-medium hover:bg-[#f7ead2] ${danger ? 'text-[#ab3c4a]' : 'text-ink'}`}>
      <Icon size={16} aria-hidden="true" />{children}
    </button>
  );
}

function UndoReminder({ inv, ovRow, t, reload }) {
  const [busy, once] = useBusy();
  const undo = () => once(async () => {
    try { await api.delete(`/api/invoices/${inv.id}/reminders/${ovRow.last_reminder_id}`); await reload(); }
    catch (e) { showError(e); }
  });
  return (
    <button type="button" onClick={undo} disabled={busy} className="tap-44 inline-flex items-center gap-1 font-semibold text-ink-soft underline"
            data-testid={`overdue-undo-${inv.id}`}>
      <Undo2 size={12} aria-hidden="true" />{t('overdue_undo')}
    </button>
  );
}

/* ── the dark card: the one next step ─────────────────────────────────── */

function NextCard({ inv, s, move, ovRow, pro, t, act, reload }) {
  const [copied, setCopied] = useState(false);
  const [showText, setShowText] = useState(false);
  const [busy, once] = useBusy();
  const [err, setErr] = useState('');
  const [channel, setChannel] = useState('other');
  // The level the dialog was opened for: a reload after the send must not
  // change it (a new level would reload the dialog as a fresh form).
  const [mailing, setMailing] = useState(null);

  const btnP = 'inline-flex items-center gap-2 h-11 lg:h-10 px-4 rounded-[10px] text-[14px] font-semibold whitespace-nowrap bg-cream text-teal-deep hover:bg-paper disabled:opacity-60';
  const btnQ = 'inline-flex items-center gap-1.5 h-11 lg:h-10 px-2 rounded-[10px] text-[14px] font-semibold whitespace-nowrap text-cream hover:underline';

  let kicker = t('rsr_next_kicker');
  let head;
  let body;
  let buttons;
  let extra = null;

  if (move.kind === 'remind' || move.kind === 'remind_wait') {
    const r = { ...ovRow, customer_name: ovRow?.customer_name || inv.customer_snapshot?.name };
    const st = stage(r);
    const opts = { t, pro, fmtEur, fmtDate: fmtDateLong, origin: window.location.origin };
    const text = reminderText(r, opts);
    const copy = async () => {
      try { await navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 2500); }
      catch { setShowText(true); }
    };
    const markSent = () => once(async () => {
      setErr('');
      try {
        await api.post(`/api/invoices/${inv.id}/reminders`, { level: st.key, channel });
        await reload();
      } catch (e) { setErr(showError(e)); }
    });
    kicker = `${t('rsr_next_kicker')} · ${t('rsr_level_n', { n: ['reminder', 'first', 'second'].indexOf(st.key) + 1 })}`;
    head = move.kind === 'remind' ? t('rsr_send_level', { l: t(`overdue_stage_${st.key}`) })
      : t('rsr_next_level_from', { l: t(`overdue_stage_${st.next}`), d: ddmm(st.opensOn) });
    body = move.kind === 'remind' ? t('rsr_remind_body', { v: fmtEur(ovRow?.outstanding ?? s.open), n: ovRow?.days_overdue ?? s.late })
      : t('overdue_resend_hint', { level: t(`overdue_stage_${st.key}`) });
    buttons = (
      <>
        {move.kind === 'remind' && (
          <button type="button" onClick={markSent} disabled={busy || !ovRow} className={btnP} title={t('overdue_mark_sent_hint')}
                  data-testid={`overdue-sent-${inv.id}`}>
            {busy ? <Loader2 size={16} className="animate-spin" /> : <Send size={16} aria-hidden="true" />}{t('overdue_mark_sent')}
          </button>
        )}
        <button type="button" onClick={copy} disabled={!ovRow} className={move.kind === 'remind' ? btnQ : btnP} data-testid={`overdue-copy-${inv.id}`}>
          {copied ? <Check size={15} aria-hidden="true" /> : <Copy size={15} aria-hidden="true" />}{copied ? t('overdue_copied') : t('overdue_copy')}
        </button>
        {ovRow && (
          <button type="button" onClick={() => setMailing(st.key)} className={btnQ} data-testid={`rsr-remind-platform-${inv.id}`}>
            <Send size={15} aria-hidden="true" />{t('w2d_send')}
          </button>
        )}
        {ovRow?.customer_email && (
          <a href={reminderMailto(r, opts)} onClick={() => setChannel('email')} className={btnQ} data-testid={`rsr-remind-mail-${inv.id}`}>
            <Mail size={15} aria-hidden="true" />{t('overdue_email')}
          </a>
        )}
        {ovRow?.customer_phone && (
          <a href={`tel:${ovRow.customer_phone}`} className={btnQ}><Phone size={15} aria-hidden="true" />{t('overdue_call')}</a>
        )}
        <button type="button" onClick={() => setShowText((v) => !v)} aria-expanded={showText}
                className="basis-full min-h-[44px] lg:min-h-0 text-left text-[13px] font-semibold text-cream/80 underline underline-offset-2 hover:text-cream px-2" data-testid={`rsr-remind-text-${inv.id}`}>
          {t(showText ? 'rsr_text_hide' : 'rsr_text_show')}
        </button>
      </>
    );
    extra = (
      <>
        {showText && (
          <pre className="mt-3 whitespace-pre-wrap break-words rounded-[10px] bg-cream text-ink p-3 text-[12.5px] leading-[18px] font-sans max-h-72 overflow-y-auto"
               data-testid={`rsr-remind-preview-${inv.id}`}>{text}</pre>
        )}
        {pro && !pro.bank_iban && !pro.has_bank_account && (
          <p className="mt-3 text-[12.5px] text-[#d9e7eb]" data-testid="overdue-no-bank">
            {t('overdue_no_bank')}{' '}
            <OwnerLink to={`/settings?tab=invoice_details&return=${encodeURIComponent(`/my-invoices?rg=${inv.id}`)}`} className="underline text-cream font-semibold">
              {t('inv_fix_in_settings')}
            </OwnerLink>
          </p>
        )}
        {err && <p className="mt-2 text-[12.5px] text-[#fbd5da]" role="alert">{err}</p>}
        <p className="mt-3 text-xs leading-4 text-[#c9dce2]">{t('overdue_legal_note')}</p>
        {mailing && (
          <SendDocumentDialog kind="reminder" id={inv.id} level={mailing} t={t}
                              onClose={() => setMailing(null)} onSent={() => { reload(); }} />
        )}
      </>
    );
  } else if (move.kind === 'await') {
    head = t('rsr_next_await');
    body = t('rsr_next_await_body', { v: fmtEur(s.open), d: ddmmyyyy(inv.due_date) });
    buttons = (
      <>
        <button type="button" onClick={() => act.addPayment(inv)} className={btnP} data-testid={`rsr-akte-pay-${inv.id}`}>
          <CreditCard size={16} aria-hidden="true" />{t('myinv_payment_add')}
        </button>
        <button type="button" onClick={() => act.markPaid(inv)} className={btnQ} data-testid={`rsr-akte-paid-${inv.id}`}>
          <CheckCircle2 size={15} aria-hidden="true" />{t('myinv_btn_paid')}
        </button>
      </>
    );
  } else if (move.kind === 'paid') {
    kicker = t('rsr_done');
    head = t('rsr_next_paid');
    body = t('rsr_next_paid_body');
    buttons = (
      <button type="button" onClick={() => act.download(inv)} className={btnP}>
        <Download size={16} aria-hidden="true" />{t('myinv_btn_download')}
      </button>
    );
  } else if (move.kind === 'refund') {
    head = t('myinv_refund_add');
    body = t('myinv_credit_open', { v: fmtEur(s.paid) });
    buttons = (
      <button type="button" onClick={() => act.refund(inv)} className={btnP} data-testid={`myinv-refund-${inv.id}`}>
        <Banknote size={16} aria-hidden="true" />{t('myinv_refund_add')}
      </button>
    );
  } else if (move.kind === 'storno_paid') {
    head = t('rsr_st_storno');
    body = t('myinv_storno_payment_check', { v: fmtEur(s.paid) });
    buttons = (
      <button type="button" onClick={() => act.addPayment(inv)} className={btnP}>
        <CreditCard size={16} aria-hidden="true" />{t('myinv_payments_view')}
      </button>
    );
  } else if (move.kind === 'draft') {
    head = t('rsr_next_draft');
    body = t('myinv_draft_hint');
    buttons = (
      <Link to={draftHref(inv)} className={btnP} data-testid={`myinv-continue-${inv.id}`}>
        <FileText size={16} aria-hidden="true" />{t(inv.job_id ? 'myinv_continue_draft' : 'myinv_finish_draft')}
      </Link>
    );
  } else {
    kicker = t('rsr_done');
    head = t(move.kind === 'storno' ? 'rsr_next_storno' : 'rsr_next_cancelled');
    body = t(move.kind === 'storno' ? 'rsr_next_storno_body' : 'rsr_next_cancelled_body');
    buttons = <MainAction inv={inv} move={move} t={t} act={act} className="" />;
  }

  return (
    <section id="rsr-next" className="rounded-2xl px-5 py-[18px] bg-teal-deep text-cream" data-testid="rsr-akte-next" data-kind={move.kind}>
      <p className="text-[12px] leading-4 font-semibold text-[#c9dce2]">{kicker}</p>
      <h3 className="font-headings font-bold text-[20px] leading-[26px] text-white mt-1.5 mb-1.5">{head}</h3>
      {body && <p className="text-[13px] leading-[18px] text-[#d9e7eb] mb-3.5">{body}</p>}
      <div className="flex gap-1.5 flex-wrap">{buttons}</div>
      {extra}
    </section>
  );
}

/* ── the document ─────────────────────────────────────────────────────── */

function Paper({ inv, det, cust, custName, t, overdue }) {
  const pro = snap(det.pro_snapshot);
  const lines = det.lines || [];
  const isDraft = det.status === 'draft';
  const initials = (pro.business_name || '').split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase();
  const proLine = [
    [pro.business_address, [pro.business_postal_code, pro.business_city].filter(Boolean).join(' ')].filter(Boolean).join(', '),
    pro.phone, pro.vat_id ? `${t('rsr_uid')} ${pro.vat_id}` : null,
  ].filter(Boolean).join(' · ');
  const prior = Number(det.prior_payments_gross || 0);
  const sd = det.service_date_start;
  const ed = det.service_date_end;
  const typeTitle = t(DOC_TITLE[det.type] || 'rsr_doc_standard');
  return (
    <div className="relative bg-white rounded-[10px] px-5 sm:px-7 py-6 text-[13px] leading-[19px] text-ink"
         style={{ border: `1px solid ${LINE}`, boxShadow: `6px 6px 0 -1px #f4e7cf, 6px 6px 0 0 ${LINE}` }}
         data-testid="rsr-akte-paper">
      {!isDraft && (
        <>
          <div className="flex justify-between gap-4 pb-3" style={{ borderBottom: '2px solid #1a3a52' }}>
            <div className="min-w-0">
              <b className="block font-headings font-bold text-[16px] leading-5">{pro.business_name || ''}</b>
              <small className="block text-xs leading-4 text-ink-muted">{proLine}</small>
            </div>
            {initials && (
              <span className="w-9 h-9 rounded-lg grid place-items-center font-headings font-bold text-[13px] shrink-0"
                    style={{ border: '1.5px solid #1a3a52' }} aria-hidden="true">{initials}</span>
            )}
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-[1fr_auto] gap-4 my-4">
            <div>
              {custName}
              {cust.contact_person && <><br />{cust.contact_person}</>}
              {cust.address && <><br />{cust.address}</>}
              {(cust.postal_code || cust.city) && <><br />{[cust.postal_code, cust.city].filter(Boolean).join(' ')}</>}
            </div>
            <div className="text-[12px] leading-[18px] sm:text-right text-ink-muted">
              {det.issue_date && <>{t('rsr_p_date')} <b className="font-medium text-ink">{ddmmyyyy(det.issue_date)}</b><br /></>}
              {sd && <>{t('rsr_p_service')} <b className="font-medium text-ink">{ddmmyyyy(sd)}{ed && ed !== sd ? ` – ${ddmmyyyy(ed)}` : ''}</b><br /></>}
              {inv.job_number && <>{t('rsr_p_job')} <b className="font-medium text-ink tabular-nums">{inv.job_number}</b><br /></>}
              {det.due_date && <>{t('rsr_p_due')} <b className="font-medium text-ink">{ddmmyyyy(det.due_date)}</b></>}
            </div>
          </div>
        </>
      )}
      <div className="flex items-baseline gap-2.5 mb-1.5 flex-wrap">
        <h2 className="font-headings font-bold text-[21px] leading-[26px]">{typeTitle}</h2>
        <span className="font-headings font-semibold text-[21px] leading-[26px] tabular-nums">{det.invoice_number || `(${t('myinv_status_draft')})`}</span>
        {overdue && (
          <span className="ml-auto -rotate-[4deg] px-2 py-0.5 rounded text-[12px] font-bold uppercase tracking-[0.06em] text-[#ab3c4a]"
                style={{ border: '2px solid #c14655' }} data-testid="rsr-akte-stamp">{t('rsr_st_overdue')}</span>
        )}
      </div>
      {inv.job_title && <p className="text-ink-muted mb-2.5">{inv.job_title}</p>}

      <div className="overflow-x-auto">
        <table className="w-full border-collapse mt-1" data-testid="rsr-akte-lines">
          <thead>
            <tr className="text-xs leading-4 font-semibold text-ink-muted" style={{ background: SUNK }}>
              <th className="text-left px-1.5 py-2 w-10" style={{ borderBottom: `1px solid ${STRONG}` }}>{t('rsr_p_pos')}</th>
              <th className="text-left px-1.5 py-2" style={{ borderBottom: `1px solid ${STRONG}` }}>{t('rsr_p_desc')}</th>
              <th className="text-right px-1.5 py-2 whitespace-nowrap" style={{ borderBottom: `1px solid ${STRONG}` }}>{t('rsr_p_qty')}</th>
              <th className="text-right px-1.5 py-2 whitespace-nowrap hidden sm:table-cell" style={{ borderBottom: `1px solid ${STRONG}` }}>{t('rsr_p_unit_price')}</th>
              <th className="text-right px-1.5 py-2 whitespace-nowrap" style={{ borderBottom: `1px solid ${STRONG}` }}>{t('rsr_p_sum')}</th>
            </tr>
          </thead>
          <tbody>
            {lines.map((l, i) => (
              <tr key={l.id || i} className="align-top">
                <td className="px-1.5 py-2.5" style={{ borderBottom: `1px solid ${LINE}` }}>{i + 1}</td>
                <td className="px-1.5 py-2.5 break-words" style={{ borderBottom: `1px solid ${LINE}` }}>
                  {l.description}
                  {/* The unit price has no column on a phone. */}
                  <span className="sm:hidden block text-xs text-ink-muted tabular-nums" data-testid="rsr-line-unit">
                    {t('rsr_p_unit_price')} {fmtEur(l.unit_price)}
                  </span>
                </td>
                <td className="px-1.5 py-2.5 text-right whitespace-nowrap tabular-nums" style={{ borderBottom: `1px solid ${LINE}` }}>
                  {fmtQty(l.qty, l.unit, t)}
                </td>
                <td className="px-1.5 py-2.5 text-right whitespace-nowrap tabular-nums hidden sm:table-cell" style={{ borderBottom: `1px solid ${LINE}` }}>{bare2(l.unit_price)}</td>
                <td className="px-1.5 py-2.5 text-right whitespace-nowrap tabular-nums" style={{ borderBottom: `1px solid ${LINE}` }}>{bare2(l.net_amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {!isDraft && (
        <div className="ml-auto w-full sm:w-[300px] mt-3 tabular-nums" data-testid="rsr-akte-totals">
          <div className="flex justify-between px-2 py-1.5"><span>{t('rsr_p_net')}</span><span>{fmtEur(det.net_total)}</span></div>
          <div className="flex justify-between px-2 py-1.5"><span>{vatLabel(t, lines)}</span><span>{fmtEur(det.vat_total)}</span></div>
          <div className="flex justify-between px-2 pt-2.5 pb-1.5 mt-1 font-headings font-bold text-[17px] leading-[26px]" style={{ borderTop: '2px solid #1a3a52' }}>
            <span>{t('rsr_p_gross')}</span><span>{fmtEur(det.gross_total)}</span>
          </div>
          {prior > 0.005 && (
            <>
              <div className="flex justify-between px-2 py-1.5 text-ink-muted"><span>{t('rsr_prior')}</span><span>− {fmtEur(prior)}</span></div>
              <div className="flex justify-between px-2 py-1.5 font-bold"><span>{t('proinv_rest')}</span><span>{fmtEur(Number(det.gross_total) - prior)}</span></div>
            </>
          )}
        </div>
      )}
      {(det.legal_notes || []).map((n) => <p key={n} className="text-xs italic text-ink-muted mt-2">{n}</p>)}

      {!isDraft && det.due_date && (
        <div className="mt-4 rounded-[10px] px-4 py-3 text-[12px] leading-[17px]" style={{ border: `1px solid ${LINE}`, background: '#fffcf6' }}
             data-testid="rsr-akte-payline">
          <b className="block text-[12.5px]">{t('rsr_p_payable', { d: ddmmyyyy(det.due_date) })}</b>
          {pro.bank_iban
            ? <>IBAN {pro.bank_iban}{pro.bank_bic ? ` · BIC ${pro.bank_bic}` : ''} · {t('rsr_p_reference')} <span className="tabular-nums">{det.invoice_number}</span><br />{t('rsr_p_qr_on_pdf')}</>
            : <span className="text-ink-muted">{t(pro.has_bank_account ? 'b5st_iban_on_pdf' : 'rsr_p_no_iban')}</span>}
        </div>
      )}
      {isDraft && <p className="text-[12.5px] text-ink-muted mt-3">{t('myinv_draft_hint')}</p>}
    </div>
  );
}

