import React, { useEffect, useRef, useState } from 'react';
import api from '../../../api/client';
import useSheetModal from '../../../hooks/useSheetModal';
import useBusy from '../../../hooks/useBusy';
import useLoad from '../../../hooks/useLoad';
import LoadError from '../../../components/LoadError';
import { showError, focusFirstError } from '../../../utils/showError';
import NumberField from '../../../components/NumberField';
import { toast } from 'sonner';
import EInvoiceActions from '../../../components/pro/EInvoiceActions';
import { dayKey } from '../../../utils/schedule';
import { fmtEur, fmtDate as fmtDateShort } from '../../../utils/money';
import { waLink } from '../../../utils/phone';
import CashRegisterNotice from '../../../components/pro/CashRegisterNotice';
import { useProCountry } from '../../../components/pro/CustomerTaxFields';
import { lineGap, outstandingOf, termsOf } from './rechnungenLogic';
import {
  Loader2, Download, Share2, CheckCircle2, X, Banknote, Plus, Ban, Trash2, FileX, Globe, Trash, PlusCircle,
} from 'lucide-react';

/* The invoice dialogs: new external invoice, PDF preview, share, payments,
   mark as paid, refund and Storno. The list, the side panel, the
   Rechnung-Akte and the overdue page open the very same dialogs. */

const X44 = 'w-11 h-11 -mr-2 shrink-0 inline-flex items-center justify-center text-ink-muted hover:text-ink';

const MethodOptions = ({ t }) => ['transfer', 'cash', 'card', 'other']
  .map((m) => <option key={m} value={m}>{t(`myinv_method_${m}`)}</option>);

export function ExternalInvoiceModal({ onClose, onCreated, t }) {
  const { panel, dialogProps, close } = useSheetModal(true, onClose,
    { label: t('myinv_new_external'), typed: true });

  // Country empty: the server then takes the pro's own (a German pro's
  // customer was stored as "AT" by this prefill).
  const [customer, setCustomer] = useState({ name: '', address: '', postal_code: '', city: '', country: '', email: '' });
  // Possible duplicates the server found; nothing is merged without a choice.
  const [dupes, setDupes] = useState(null);
  /* Numbers, not the text of an <input type="number">: Chromium drops the
     comma there, so "1200,50" arrived as 120050. NumberField reads both
     conventions and hands back a number (or null). */
  const [items, setItems] = useState([{ description: '', qty: 1, unit_net: null, kind: 'labor' }]);
  /* The Leistungsdatum (and, for work over several days, the end of the
     Leistungszeitraum). Mandatory on an invoice and the date that decides
     the VAT period; without it issue() refuses the draft. */
  const [serviceStart, setServiceStart] = useState('');
  const [serviceEnd, setServiceEnd] = useState('');
  const [dueDays, setDueDays] = useState(14);
  const [note, setNote] = useState('');
  const [saving, once] = useBusy();
  const [checked, setChecked] = useState(false);

  const setItem = (i, patch) => setItems((arr) => arr.map((it, idx) => (idx === i ? { ...it, ...patch } : it)));
  const addItem = () => setItems((arr) => [...arr, { description: '', qty: 1, unit_net: null, kind: 'labor' }]);
  const removeItem = (i) => setItems((arr) => (arr.length > 1 ? arr.filter((_, idx) => idx !== i) : arr));

  const gaps = items.map((it) => lineGap({ ...it, unit_price: it.unit_net }));
  const bad = {
    name: checked && !customer.name.trim(),
    start: checked && !serviceStart,
    end: !!serviceEnd && !!serviceStart && serviceEnd < serviceStart,
  };

  const netTotal = items.reduce((s, it) => s + (Number(it.qty) || 0) * (Number(it.unit_net) || 0), 0);

  /* This posted `{source, customer, line_items:[{unit_net}], payment_due_days}`.
     The API takes `{customer_id, lines:[{unit_price}], payment_terms_days}`
     and Pydantic drops what it was not told about, so every field of this
     form was discarded: the call returned 201, the invoice had no customer,
     no lines and a total of 0.00, and the UI said it had been created. The
     exact trap the invoice editor's own docstring says was fixed there.

     There is also no `source` column anywhere in the backend — an invoice
     with no job is what "external" means here, and the list filter now says
     the same thing. */
  const submit = ({ useId = null, force = false } = {}) => once(async () => {
    setChecked(true);
    const open = gaps.some((g) => g && g !== 'blank');
    const refuse = !customer.name.trim() ? 'myinv_ext_err_name'
      : open ? 'myinv_err_lines'
        : gaps.every((g) => g === 'blank') ? 'myinv_ext_err_items'
          : !serviceStart ? 'myinv_ext_err_date'
            : bad.end ? 'inv_service_period_invalid' : null;
    if (refuse) { showError(t(refuse)); focusFirstError(panel); return; }
    /* The kind was forced to "other" on every line. It decides the
       labour/material split printed for § 35a EStG, so it is chosen here and
       can still be changed in the editor before issuing. */
    const lines = items
      .filter((_, i) => gaps[i] !== 'blank')
      .map((it, i) => ({
        position: i + 1,
        kind: it.kind || 'labor',
        description: it.description.trim(),
        qty: Number(it.qty),
        unit: 'Stk',
        unit_price: Number(it.unit_net),
      }));
    try {
      /* The invoice needs a customer row: `customer_id` is a foreign key and
         the issued invoice freezes that record into its snapshot. */
      let customerId = useId;
      if (!customerId) {
        let made;
        try {
          ({ data: made } = await api.post('/api/customers', {
            name: customer.name.trim(),
            address: customer.address || undefined,
            postal_code: customer.postal_code || undefined,
            city: customer.city || undefined,
            country: (customer.country || '').trim().toUpperCase() || undefined,
            email: customer.email || undefined,
            force: force || undefined,
          }));
        } catch (e) {
          /* The same name or email is already on file. This used to hand back
             that record silently, and the invoice went to whoever it was. */
          if (e?.response?.status === 409 && e.response.data?.candidates) {
            setDupes(e.response.data.candidates);
            return;
          }
          throw e;
        }
        customerId = made?.customer?.id || made?.id;
      }
      if (!customerId) throw new Error('customer');
      const { data: inv } = await api.post('/api/invoices', {
        customer_id: customerId,
        lines,
        service_date_start: serviceStart,
        service_date_end: serviceEnd && serviceEnd !== serviceStart ? serviceEnd : null,
        payment_terms_days: termsOf(dueDays),
        note: note.trim() || null,
      });
      /* A 201 is not proof — but a draft's header totals are always 0.00:
         they are computed by issue(), and there is no rollup trigger on
         invoice_lines. Guarding on net_total therefore rejected every
         invoice it had just created, leaving an orphan customer and an
         orphan draft behind on each attempt. Check the lines instead, which
         is what "did this actually save" means here. */
      const created = inv?.invoice || inv;
      if (!created?.id || !(created.lines || []).length) {
        showError(t('myinv_ext_err_generic'));
        return;
      }
      toast.success(t('myinv_ext_created'));
      onCreated(created.id);
    } catch (e) {
      showError(e, t('myinv_ext_err_generic'));
    }
  });

  return (
    <div className="fixed inset-0 z-[1000] flex items-center justify-center bg-ink/40 backdrop-blur-sm p-4" {...dialogProps} data-testid="external-modal">
      <div ref={panel} className="bg-paper rounded-[20px] shadow-2xl max-w-lg w-full max-h-[90vh] overflow-y-auto">
        <div className="px-5 py-3 border-b border-sm-border flex items-center justify-between sticky top-0 bg-paper z-10">
          <h3 className="font-headings font-bold text-ink text-base flex items-center gap-2">
            <Globe size={16} className="text-[#4f46e5]" /> {t('myinv_new_external')}
          </h3>
          <button type="button" onClick={close} className={X44} aria-label={t('myinv_storno_close')} data-testid="ext-close"><X size={18} /></button>
        </div>

        <div className="p-5 space-y-4">
          <p className="text-xs text-ink-muted">{t('myinv_ext_help')}</p>

          {/* Customer */}
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-ink-muted mb-2">{t('myinv_ext_customer')}</p>
            <input value={customer.name} onChange={(e) => setCustomer({ ...customer, name: e.target.value })} placeholder={t('myinv_ext_name')} aria-label={t('myinv_ext_name')} aria-invalid={bad.name || undefined} autoComplete="off" className="sm-input w-full mb-2 text-sm" data-testid="ext-customer-name" />
            <input value={customer.address} onChange={(e) => setCustomer({ ...customer, address: e.target.value })} placeholder={t('myinv_ext_address')} aria-label={t('myinv_ext_address')} className="sm-input w-full mb-2 text-sm" data-testid="ext-customer-address" />
            <div className="grid grid-cols-3 gap-2 mb-2">
              <input value={customer.postal_code} onChange={(e) => setCustomer({ ...customer, postal_code: e.target.value })} placeholder={t('myinv_ext_zip')} aria-label={t('myinv_ext_zip')} inputMode="numeric" className="sm-input text-sm" data-testid="ext-customer-postal" />
              <input value={customer.city} onChange={(e) => setCustomer({ ...customer, city: e.target.value })} placeholder={t('myinv_ext_city')} aria-label={t('myinv_ext_city')} className="sm-input text-sm col-span-2" data-testid="ext-customer-city" />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input value={customer.country} onChange={(e) => setCustomer({ ...customer, country: e.target.value.toUpperCase().slice(0, 2) })} placeholder="AT / DE" autoCapitalize="characters" className="sm-input text-sm" data-testid="ext-customer-country" />
              <input value={customer.email} onChange={(e) => setCustomer({ ...customer, email: e.target.value })} placeholder={t('myinv_ext_email')} aria-label={t('myinv_ext_email')} type="email" autoCapitalize="none" className="sm-input text-sm" data-testid="ext-customer-email" />
            </div>
          </div>

          {/* Line items */}
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-ink-muted mb-2">{t('myinv_ext_items')}</p>
            <div className="space-y-2">
              {items.map((it, i) => (
                <div key={i} className="space-y-1.5 border-b border-sm-border pb-2 last:border-0" data-testid={`ext-li-${i}`}>
                  <div className="flex items-center gap-2">
                    <input value={it.description} onChange={(e) => setItem(i, { description: e.target.value })} placeholder={t('myinv_ext_li_desc')} aria-label={t('myinv_ext_li_desc')} aria-invalid={(checked && gaps[i] === 'desc') || undefined} className="sm-input w-full text-sm flex-1" data-testid={`ext-li-desc-${i}`} />
                    <button onClick={() => removeItem(i)} className="w-11 h-11 -mr-2 shrink-0 inline-flex items-center justify-center text-ink-muted hover:text-red-warn" aria-label={t('remove')} data-testid={`ext-remove-line-${i}`}><Trash size={14} /></button>
                  </div>
                  <div className="grid grid-cols-[64px_minmax(0,1fr)_minmax(0,1fr)] gap-2">
                    <label className="text-xs text-ink-muted">
                      {t('inv_qty')}
                      <NumberField min={0} value={it.qty} onChange={(v) => setItem(i, { qty: v })} aria-invalid={(checked && gaps[i] === 'qty') || undefined} className="sm-input w-full text-sm" data-testid={`ext-li-qty-${i}`} />
                    </label>
                    <label className="text-xs text-ink-muted">
                      {t('myinv_ext_li_price')}
                      <NumberField money min={0} value={it.unit_net} onChange={(v) => setItem(i, { unit_net: v })} placeholder="0,00" aria-invalid={(checked && gaps[i] === 'price') || undefined} className="sm-input w-full text-sm" data-testid={`ext-li-price-${i}`} />
                    </label>
                    <label className="text-xs text-ink-muted">
                      {t('proinv_kind')}
                      <select value={it.kind} onChange={(e) => setItem(i, { kind: e.target.value })} className="sm-input w-full text-sm" data-testid={`ext-li-kind-${i}`}>
                        {['labor', 'material', 'travel', 'other'].map((k) => <option key={k} value={k}>{t(`kind_${k}`)}</option>)}
                      </select>
                    </label>
                  </div>
                  {checked && gaps[i] && gaps[i] !== 'blank' && (
                    <p className="text-xs text-red-text" role="alert" data-testid={`ext-li-gap-${i}`}>{t(`myinv_err_${gaps[i]}`)}</p>
                  )}
                </div>
              ))}
            </div>
            <button type="button" onClick={addItem} className="mt-2 tap-44 text-xs font-semibold text-teal flex items-center gap-1 hover:underline" data-testid="ext-add-line">
              <PlusCircle size={14} /> {t('myinv_ext_add_line')}
            </button>
          </div>

          {/* Leistungsdatum / Leistungszeitraum */}
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-ink-muted mb-2">{t('inv_service_date')}</p>
            <div className="grid grid-cols-2 gap-2">
              <label className="text-xs text-ink-muted">
                {t('inv_service_from')}
                <input type="date" required value={serviceStart} aria-invalid={bad.start || undefined} onChange={(e) => setServiceStart(e.target.value)} className="sm-input w-full text-sm" data-testid="ext-service-start" />
              </label>
              <label className="text-xs text-ink-muted">
                {t('inv_service_to')}
                <input type="date" value={serviceEnd} min={serviceStart || undefined} aria-invalid={bad.end || undefined} onChange={(e) => setServiceEnd(e.target.value)} className="sm-input w-full text-sm" data-testid="ext-service-end" />
              </label>
            </div>
            {bad.end && <p className="text-xs text-red-text mt-1" role="alert">{t('inv_service_period_invalid')}</p>}
            <p className="text-xs text-ink-muted mt-1">{t('inv_service_help')}</p>
          </div>

          {/* Due + note */}
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="text-xs font-semibold text-ink-soft">{t('myinv_ext_due_days')}</label>
              <input type="number" inputMode="numeric" min="0" max="180" aria-label={t('myinv_ext_due_days')} value={dueDays} onChange={(e) => setDueDays(e.target.value)} className="sm-input w-full text-sm" data-testid="ext-due-days" />
            </div>
            <div className="flex items-end">
              <div className="w-full text-right">
                <p className="text-xs text-ink-muted">{t('myinv_ext_net_total')}</p>
                <p className="text-lg font-headings font-bold text-ink" data-testid="ext-net-total">{fmtEur(netTotal)}</p>
              </div>
            </div>
          </div>
          <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={2} placeholder={t('myinv_ext_note')} className="sm-input w-full text-sm resize-none" data-testid="ext-note" />
          <p className="text-xs text-ink-muted">{t('myinv_ext_vat_note')}</p>
          {dupes && (
            <div className="rounded-[12px] border border-amber-text/40 p-3 space-y-2" data-testid="ext-dupes">
              <p className="text-[13px] font-bold text-ink">{t('cp_dupe_title')}</p>
              <p className="text-[12px] text-ink-muted">{t('cp_dupe_help')}</p>
              {dupes.map((c) => (
                <button key={c.id} type="button" disabled={saving}
                        onClick={() => { setDupes(null); submit({ useId: c.id }); }}
                        className="block w-full text-left rounded-[10px] border border-sm-border px-3 py-2 text-[13px]"
                        data-testid="ext-dupe-use">
                  <b>{t('cp_dupe_use', { name: c.company_name || c.name })}</b>
                  <span className="block text-[12px] text-ink-muted">
                    {[c.address, [c.postal_code, c.city].filter(Boolean).join(' '), c.email].filter(Boolean).join(' · ')}
                  </span>
                </button>
              ))}
              <button type="button" disabled={saving} className="btn-secondary w-full text-sm"
                      onClick={() => { setDupes(null); submit({ force: true }); }} data-testid="ext-dupe-force">
                {t('cp_dupe_force')}
              </button>
            </div>
          )}
        </div>

        <div className="px-5 py-3 border-t border-sm-border flex gap-2 sticky bottom-0 bg-paper">
          <button type="button" onClick={close} className="flex-1 min-h-[44px] border border-sm-border text-ink-soft text-sm py-2 rounded-[10px] hover:bg-cream-soft transition-colors" data-testid="ext-cancel">{t('btn_cancel') || 'Cancel'}</button>
          <button onClick={() => submit()} disabled={saving} className="flex-1 btn-primary text-sm py-2 rounded-[10px] disabled:opacity-50" data-testid="ext-submit">
            {saving ? <Loader2 size={14} className="animate-spin mx-auto" /> : t('myinv_ext_create_draft')}
          </button>
        </div>
      </div>
    </div>
  );
}


export function PreviewModal({ preview, onClose, onDownload, onShare, t }) {
  const { panel, dialogProps } = useSheetModal(true, onClose, { label: preview.invoice.invoice_number });

  return (
    <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-2 md:p-4" onClick={onClose} {...dialogProps} data-testid="myinv-preview-modal">
      <div ref={panel} className="bg-paper rounded-[14px] shadow-2xl w-full max-w-3xl max-h-[92vh] flex flex-col" onClick={(e) => e.stopPropagation()}>
        <div className="px-5 py-3 border-b border-sm-border flex items-center justify-between">
          <p className="font-mono text-sm text-ink">{preview.invoice.invoice_number}</p>
          <div className="flex items-center gap-1.5">
            <button onClick={onDownload} className="btn-ghost text-xs"><Download size={12} /> {t('myinv_btn_download')}</button>
            <button onClick={onShare} className="btn-primary text-xs"><Share2 size={12} /> {t('myinv_btn_share')}</button>
            <button type="button" onClick={onClose} className={X44} aria-label={t('myinv_storno_close')}><X size={16} /></button>
          </div>
        </div>
        {preview.invoice.status !== 'draft' && <EInvoiceActions invoice={preview.invoice} t={t} />}
        <iframe
          title={preview.invoice.invoice_number}
          src={preview.url}
          className="w-full flex-1 min-h-[60vh]"
          style={{ border: 'none' }}
        />
      </div>
    </div>
  );
}


export function ShareModal({ invoice, onClose, onDownload, t }) {
  const { panel, dialogProps } = useSheetModal(true, onClose, { label: t('myinv_share_title') });
  const [sending, once] = useBusy();

  /* The customer's portal link goes with it on both paths. Where a file
     cannot be attached (desktop, WhatsApp Web) the message used to carry only
     the number and the amount, so the customer got a figure and nothing to
     open or pay from. An invoice without a job has no portal. */
  const proCountry = useProCountry();
  const portal = invoice.share_token ? `${window.location.origin}/p/${invoice.share_token}` : '';
  const amount = fmtEur(invoice.brutto_total || 0);
  const shareText = portal
    ? t('cp_inv_share_text', { n: invoice.invoice_number, sum: amount, url: portal })
    : `${invoice.invoice_number} — ${amount}`;
  const shareWhatsapp = () => once(async () => {
    try {
      const r = await api.get(`/api/invoices/${invoice.id}/pdf`, { responseType: 'blob' });
      const file = new File([r.data], `${invoice.invoice_number}.pdf`, { type: 'application/pdf' });
      if (navigator.canShare && navigator.canShare({ files: [file] })) {
        await navigator.share({ title: invoice.invoice_number, text: shareText, files: [file] });
      } else {
        // Desktop: WhatsApp (Web) with the text, the portal link, and the
        // customer's number read with their own country.
        window.open(waLink(invoice.customer_phone, invoice.customer_country || proCountry || 'AT',
                           shareText), '_blank');
      }
      onClose();
    } catch (e) {
      // Closing the phone's share sheet is not an error; everything else is.
      if (e?.name !== 'AbortError') showError(e);
    }
  });

  return (
    <div className="fixed inset-0 bg-black/40 z-50 flex items-center justify-center p-4" onClick={onClose} {...dialogProps} data-testid="myinv-share-modal">
      <div ref={panel} className="bg-paper rounded-[14px] shadow-2xl w-full max-w-md" onClick={(e) => e.stopPropagation()}>
        <div className="px-5 py-4 border-b border-sm-border flex items-center justify-between">
          <h3 className="font-headings font-bold text-ink text-lg">{t('myinv_share_title')}</h3>
          <button type="button" onClick={onClose} className={X44} aria-label={t('myinv_storno_close')}><X size={16} /></button>
        </div>
        <div className="p-5 space-y-4">
          <p className="text-sm text-ink-soft">{invoice.invoice_number} · {amount}</p>

          {/* WhatsApp / native share */}
          <button
            onClick={shareWhatsapp}
            disabled={sending}
            className="w-full inline-flex items-center justify-center gap-2 py-3 rounded-[12px] bg-[#25D366] text-white font-semibold hover:opacity-90"
            data-testid="myinv-share-whatsapp"
          >
            {sending ? <Loader2 size={16} className="animate-spin" /> : <Share2 size={16} />} {t('myinv_share_whatsapp')}
          </button>

          {/* Download the PDF and send it however the pro likes */}
          <button
            onClick={() => { onDownload(invoice); onClose(); }}
            className="w-full btn-secondary"
            data-testid="myinv-share-download"
          >
            <Download size={14} /> {t('myinv_download') || 'Download PDF'}
          </button>
        </div>
        {/* The structured XML a business customer's bookkeeping can read in.
            Here as well as in the preview, which phones never open. */}
        {invoice.status !== 'draft' && <EInvoiceActions invoice={invoice} t={t} />}
      </div>
    </div>
  );
}


// ──────────────────────────────────────────────
// Payments modal — list/add/delete payments per invoice
// ──────────────────────────────────────────────
export function PaymentsModal({ invoice, onClose, reload, t }) {
  const { panel, dialogProps, close } = useSheetModal(true, onClose,
    { label: t('myinv_payments_title'), typed: true });

  const [busy, once] = useBusy();
  const [payments, setPayments] = useState(invoice.payments || []);
  const [failed, setFailed] = useState(null);
  const [paidTotal, setPaidTotal] = useState(Number(invoice.paid_total || 0));
  const [outstanding, setOutstanding] = useState(
    Number(invoice.outstanding ?? Math.max(0, Number(invoice.brutto_total || 0) - Number(invoice.paid_total || 0))),
  );
  const [amount, setAmount] = useState(outstanding > 0 ? outstanding : '');
  const [method, setMethod] = useState('transfer');
  const [note, setNote] = useState('');
  const [paidOn, setPaidOn] = useState(dayKey(new Date()));
  const refresh = (updated) => {
    setPayments(updated.payments || []);
    setPaidTotal(Number(updated.paid_total || 0));
    setOutstanding(Number(updated.outstanding ?? 0));
    setAmount(Number(updated.outstanding ?? 0) > 0 ? Number(updated.outstanding) : '');
  };
  /* A row from the list carries no payments, so the history was empty until
     something was added. Read once on open; the figures too, the list may be
     older than the last payment. */
  const live = useRef(true);
  const typed = useRef(false);
  const read = () => api.get(`/api/invoices/${invoice.id}`)
    .then(({ data }) => {
      if (!live.current) return;
      setFailed(null);
      setPayments(data.payments || []);
      setPaidTotal(Number(data.paid_total || 0));
      setOutstanding(Number(data.outstanding ?? 0));
      if (!typed.current) setAmount(Number(data.outstanding ?? 0) > 0 ? Number(data.outstanding) : '');
    })
    .catch((e) => { if (live.current) setFailed(e); });
  useEffect(() => {
    live.current = true;
    read();
    return () => { live.current = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [invoice.id]);

  /* The API takes `amount` and a plain date. This sent `amount_eur` and an
     ISO timestamp, the 422 was swallowed by a try with no catch, and
     "Zahlung speichern" did nothing at all — no payment, no message. */
  const tooMuch = Number(amount) > outstanding + 0.005;
  const add = () => once(async () => {
    if (!amount || Number(amount) <= 0 || tooMuch) return;
    try {
      await api.post(`/api/invoices/${invoice.id}/payments`, {
        amount: Number(amount),
        method,
        note: note.trim() || undefined,
        paid_on: paidOn || undefined,
      });
      // Closed, not refilled with the rest: a second tap on the same button
      // booked the rest as well.
      toast.success(t('myinv_payment_saved'));
      onClose();
      reload?.();
    } catch (e) {
      showError(e);
    }
  });

  const remove = (p) => once(async () => {
    if (!window.confirm(t('myinv_payment_delete_q', { v: fmtEur(p.amount) }))) return;
    try {
      await api.delete(`/api/invoices/${invoice.id}/payments/${p.id}`);
      toast.success(t('myinv_payment_deleted'));
      const { data } = await api.get(`/api/invoices/${invoice.id}`);
      refresh(data);
      reload?.();
    } catch (e) {
      showError(e);
    }
  });

  return (
    <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4" onClick={close} {...dialogProps} data-testid="myinv-payments-modal">
      <div ref={panel} className="bg-paper rounded-[14px] shadow-2xl w-full max-w-md max-h-[88vh] flex flex-col" onClick={(e) => e.stopPropagation()}>
        <div className="px-5 py-3 border-b border-sm-border flex items-center justify-between">
          <p className="font-mono text-sm text-ink">{invoice.invoice_number} · {t('myinv_payments_title')}</p>
          <button type="button" onClick={close} className={X44} aria-label={t('myinv_storno_close')}><X size={16} /></button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {/* Status summary */}
          <div className="grid grid-cols-1 min-[420px]:grid-cols-3 gap-2 [&>div]:flex [&>div]:items-baseline [&>div]:justify-between [&>div]:gap-2 min-[420px]:[&>div]:block">
            <div className="rounded-[10px] bg-cream-soft p-3"><p className="text-xs uppercase font-bold text-ink-muted">{t('myinv_brutto')}</p><p className="text-base font-headings font-bold text-ink">{fmtEur(invoice.brutto_total)}</p></div>
            <div className="rounded-[10px] bg-green-pos/10 p-3"><p className="text-xs uppercase font-bold text-ink-muted">{t('myinv_paid')}</p><p className="text-base font-headings font-bold text-green-text">{fmtEur(paidTotal)}</p></div>
            <div className={`rounded-[10px] p-3 ${outstanding > 0 ? 'bg-amber/10' : 'bg-cream-soft'}`}><p className="text-xs uppercase font-bold text-ink-muted">{t('myinv_outstanding')}</p><p className={`text-base font-headings font-bold ${outstanding > 0 ? 'text-amber-text' : 'text-ink-muted'}`}>{fmtEur(outstanding)}</p></div>
          </div>

          {/* No online payment link here: the pay-link API does not exist,
              and the old copy promised a 1 % surcharge on consumers, which
              EU law forbids (PSD2 Art. 62(4), § 270a BGB, § 56 ZaDiG). The
              customer pays by transfer with the invoice's GiroCode. */}

          {failed && <LoadError compact error={failed} onRetry={read} />}

          {/* Existing payments */}
          {payments.length > 0 && (
            <div>
              <p className="text-xs uppercase font-bold text-ink-muted tracking-wider mb-2">{t('myinv_payment_history')}</p>
              <ul className="space-y-1.5">
                {payments.map((p) => (
                  <li key={p.id} className="flex items-center justify-between rounded-[8px] bg-cream-soft px-2.5 py-1.5 text-sm" data-testid={`myinv-payment-${p.id}`}>
                    <div className="flex-1 min-w-0">
                      <p className="font-medium text-ink">{fmtEur(p.amount)} <span className="text-xs text-ink-muted uppercase ml-1">{['transfer', 'cash', 'card', 'other'].includes(p.method) ? t(`myinv_method_${p.method}`) : p.method}</span></p>
                      <p className="text-xs text-ink-muted">{p.paid_on ? fmtDateShort(p.paid_on) : ''} {p.note ? `· ${p.note}` : ''}</p>
                    </div>
                    <button type="button" onClick={() => remove(p)} disabled={busy} aria-label={t('myinv_payment_delete')} title={t('myinv_payment_delete')}
                            className="w-11 h-11 -my-1 -mr-2 shrink-0 inline-flex items-center justify-center text-ink-muted hover:text-red-warn" data-testid={`myinv-payment-delete-${p.id}`}><Trash2 size={16} /></button>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Add payment form */}
          {outstanding > 0 && (
            <div className="border-t border-sm-border pt-4 space-y-2">
              <p className="text-xs uppercase font-bold text-ink-muted tracking-wider">{t('myinv_payment_add')}</p>
              <div className="grid grid-cols-2 gap-2">
                <label className="block">
                  <span className="text-xs text-ink-muted">{t('myinv_payment_amount')}</span>
                  {/* NumberField, not type=number: a German "250,50" typed into
                      a number input arrives as 25050. */}
                  <NumberField money min={0} value={amount === '' ? null : Number(amount)}
                               onChange={(v) => { typed.current = true; setAmount(v ?? ''); }}
                               aria-invalid={tooMuch || undefined}
                               className="sm-input text-sm w-full" data-testid="myinv-payment-amount" />
                </label>
                <label className="block">
                  <span className="text-xs text-ink-muted">{t('myinv_payment_method')}</span>
                  <select value={method} onChange={(e) => setMethod(e.target.value)} className="sm-select text-sm w-full" data-testid="myinv-payment-method">
                    <MethodOptions t={t} />
                  </select>
                </label>
              </div>
              <CashRegisterNotice method={method} t={t} />
              <label className="block">
                <span className="text-xs text-ink-muted">{t('myinv_payment_date')}</span>
                <input type="date" value={paidOn} onChange={(e) => setPaidOn(e.target.value)} className="sm-input text-sm w-full" />
              </label>
              <input
                value={note}
                onChange={(e) => setNote(e.target.value)}
                placeholder={t('myinv_payment_note_ph')}
                aria-label={t('myinv_payment_note_ph')}
                maxLength={500}
                className="sm-input text-sm w-full"
                data-testid="myinv-payment-note"
              />
              {tooMuch && (
                <p className="text-xs text-red-text" data-testid="myinv-payment-too-much">
                  {t('myinv_payment_too_much', { v: fmtEur(outstanding) })}
                </p>
              )}
              <button onClick={add} disabled={busy || !amount || Number(amount) <= 0 || tooMuch} className="btn-primary text-sm w-full" data-testid="myinv-payment-save">
                {busy ? <Loader2 size={14} className="animate-spin" /> : <Plus size={14} />} {t('myinv_payment_save')}
              </button>
            </div>
          )}
          {outstanding < 0.01 && (
            <div className="rounded-[10px] bg-green-pos/10 border border-green-pos/30 p-3 text-center">
              <CheckCircle2 size={18} className="text-green-text mx-auto mb-1" />
              <p className="text-sm font-semibold text-green-text">{t('myinv_fully_paid')}</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}


// ──────────────────────────────────────────────
// Mark as paid — the whole open amount, with day and way of payment
// ──────────────────────────────────────────────
export function MarkPaidModal({ invoice, onClose, reload, t }) {
  const { panel, dialogProps } = useSheetModal(true, onClose, { label: t('overdue_mark_paid') });
  const [busy, once] = useBusy();
  const [method, setMethod] = useState('transfer');
  const [paidOn, setPaidOn] = useState(dayKey(new Date()));
  const open = outstandingOf(invoice);
  const number = invoice.invoice_number;

  const save = () => once(async () => {
    try {
      await api.post(`/api/invoices/${invoice.id}/payments`, {
        amount: open, method, paid_on: paidOn || undefined,
      });
      toast.success(t('myinv_paid_saved', { n: number, v: fmtEur(open) }));
      onClose();
      reload?.();
    } catch (e) { showError(e); }
  });

  return (
    <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4" onClick={onClose} {...dialogProps} data-testid="markpaid-modal">
      <div ref={panel} className="bg-paper rounded-[14px] shadow-2xl w-full max-w-md max-h-[88vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
        <div className="pl-5 pr-4 py-2 border-b border-sm-border flex items-center justify-between">
          <h3 className="font-headings font-bold text-ink text-base">{t('overdue_mark_paid')}</h3>
          <button type="button" onClick={onClose} className={X44} aria-label={t('myinv_storno_close')}><X size={16} /></button>
        </div>
        <div className="p-5 space-y-3">
          <div className="rounded-[10px] bg-cream-soft p-3">
            <p className="text-sm text-ink-soft break-words">{[number, invoice.customer_snapshot?.name || invoice.customer_name].filter(Boolean).join(' · ')}</p>
            <p className="text-lg font-headings font-bold text-ink" data-testid="markpaid-amount">{fmtEur(open)}</p>
          </div>
          <p className="text-xs text-ink-muted">{t('myinv_paid_full')} {t('myinv_paid_part')}</p>
          <div className="grid grid-cols-2 gap-2">
            <label className="block min-w-0">
              <span className="text-xs text-ink-muted">{t('myinv_payment_date')}</span>
              <input type="date" value={paidOn} onChange={(e) => setPaidOn(e.target.value)} className="sm-input text-sm w-full" data-testid="markpaid-date" />
            </label>
            <label className="block min-w-0">
              <span className="text-xs text-ink-muted">{t('myinv_payment_method')}</span>
              <select value={method} onChange={(e) => setMethod(e.target.value)} className="sm-select text-sm w-full" data-testid="markpaid-method">
                <MethodOptions t={t} />
              </select>
            </label>
          </div>
          <CashRegisterNotice method={method} t={t} />
          <div className="flex items-center gap-2 pt-1">
            <button type="button" onClick={onClose} className="btn-ghost text-sm flex-1 !px-3">{t('btn_cancel')}</button>
            <button type="button" onClick={save} disabled={busy || open < 0.01} className="btn-primary text-sm flex-1 !px-3" data-testid="markpaid-save">
              {busy ? <Loader2 size={14} className="animate-spin" /> : <CheckCircle2 size={14} />} {t('myinv_paid_save')}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}


// ──────────────────────────────────────────────
// Refund modal — "Rückzahlung erfassen" on a cancelled invoice
// ──────────────────────────────────────────────
export function RefundModal({ invoice, onClose, reload, t }) {
  const { panel, dialogProps, close } = useSheetModal(true, onClose,
    { label: t('myinv_refund_title'), typed: true });
  const [busy, once] = useBusy();
  const file = useLoad(() => api.get(`/api/invoices/${invoice.id}`).then((r) => r.data), [invoice.id]);
  const payments = file.data?.payments || [];
  const held = Number((file.data || invoice).paid_total || 0);
  const [amount, setAmount] = useState(Number(invoice.paid_total || 0));
  const [method, setMethod] = useState('transfer');
  const [note, setNote] = useState('');
  const [paidOn, setPaidOn] = useState(dayKey(new Date()));

  const tooMuch = Number(amount) > held + 0.005;
  const save = () => once(async () => {
    if (!amount || Number(amount) <= 0 || tooMuch) return;
    try {
      await api.post(`/api/invoices/${invoice.id}/refunds`, {
        amount: Number(amount),
        method,
        note: note.trim() || undefined,
        paid_on: paidOn || undefined,
      });
      // Always closed: refilled with the rest, the same button booked the
      // rest as refunded on a second tap.
      toast.success(t('myinv_refund_saved'));
      onClose();
      reload?.();
    } catch (e) {
      showError(e);
    }
  });

  return (
    <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4" onClick={close} {...dialogProps} data-testid="myinv-refund-modal">
      <div ref={panel} className="bg-paper rounded-[14px] shadow-2xl w-full max-w-md max-h-[88vh] flex flex-col" onClick={(e) => e.stopPropagation()}>
        <div className="px-5 py-3 border-b border-sm-border flex items-center justify-between">
          <p className="font-mono text-sm text-ink">{invoice.invoice_number} · {t('myinv_refund_title')}</p>
          <button type="button" onClick={close} className={X44} aria-label={t('myinv_storno_close')}><X size={16} /></button>
        </div>
        <div className="flex-1 overflow-y-auto p-5 space-y-3">
          <p className="text-xs text-ink-muted leading-relaxed">{t('myinv_refund_help')}</p>
          <div className="rounded-[10px] bg-amber/10 p-3">
            <p className="text-xs uppercase font-bold text-ink-muted">{t('myinv_refund_held')}</p>
            <p className="text-lg font-headings font-bold text-amber-text" data-testid="myinv-refund-held">{fmtEur(held)}</p>
          </div>
          {file.error && <LoadError compact error={file.error} onRetry={file.reload} />}
          {payments.length > 0 && (
            <ul className="space-y-1.5">
              {payments.map((p) => (
                <li key={p.id} className="flex items-center justify-between rounded-[8px] bg-cream-soft px-2.5 py-1.5 text-sm">
                  <span className={Number(p.amount) < 0 ? 'text-red-text font-medium' : 'text-ink font-medium'}>{fmtEur(p.amount)}</span>
                  <span className="text-xs text-ink-muted">{p.paid_on ? fmtDateShort(p.paid_on) : ''} {p.note ? `· ${p.note}` : ''}</span>
                </li>
              ))}
            </ul>
          )}
          {held > 0.005 && (
            <div className="border-t border-sm-border pt-3 space-y-2">
              <div className="grid grid-cols-2 gap-2">
                <label className="block">
                  <span className="text-xs text-ink-muted">{t('myinv_payment_amount')}</span>
                  <NumberField money min={0} value={amount === '' ? null : Number(amount)}
                               onChange={(v) => setAmount(v ?? '')}
                               aria-invalid={tooMuch || undefined}
                               className="sm-input text-sm w-full" data-testid="myinv-refund-amount" />
                </label>
                <label className="block">
                  <span className="text-xs text-ink-muted">{t('myinv_payment_method')}</span>
                  <select value={method} onChange={(e) => setMethod(e.target.value)} className="sm-select text-sm w-full">
                    <MethodOptions t={t} />
                  </select>
                </label>
              </div>
              <CashRegisterNotice method={method} t={t} />
              <label className="block">
                <span className="text-xs text-ink-muted">{t('myinv_payment_date')}</span>
                <input type="date" value={paidOn} onChange={(e) => setPaidOn(e.target.value)} className="sm-input text-sm w-full" />
              </label>
              <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={500}
                     placeholder={t('myinv_refund_note_ph')} aria-label={t('myinv_refund_note_ph')} className="sm-input text-sm w-full" />
              {tooMuch && (
                <p className="text-xs text-red-text">{t('myinv_refund_too_much', { v: fmtEur(held) })}</p>
              )}
              <button onClick={save} disabled={busy || !amount || Number(amount) <= 0 || tooMuch}
                      className="btn-primary text-sm w-full" data-testid="myinv-refund-save">
                {busy ? <Loader2 size={14} className="animate-spin" /> : <Banknote size={14} />} {t('myinv_refund_save')}
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}


// ──────────────────────────────────────────────
// Storno confirmation modal — Austrian compliance
// ──────────────────────────────────────────────
export function StornoModal({ invoice, onClose, reload, t }) {
  const [reason, setReason] = useState('');
  const [need, setNeed] = useState(false);
  const [busy, once] = useBusy();
  const [done, setDone] = useState(null);  // storno invoice number when complete

  const { panel, dialogProps, close } = useSheetModal(true, onClose,
    { label: t('myinv_storno_title'), dirty: !done && !!reason.trim() });

  const issue = () => once(async () => {
    // The reason is printed on the credit note; the server needs 3 letters.
    if (reason.trim().length < 3) { setNeed(true); focusFirstError(panel); return; }
    try {
      const { data } = await api.post(`/api/invoices/${invoice.id}/storno`, { reason: reason.trim() });
      setDone(data.invoice_number);
      reload?.();
    } catch (e) { showError(e); }
  });

  return (
    <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4" onClick={close} {...dialogProps} data-testid="myinv-storno-modal">
      <div ref={panel} className="bg-paper rounded-[14px] shadow-2xl w-full max-w-md p-5 max-h-[90vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-2 mb-2">
          <FileX size={18} className="text-red-warn" />
          <h3 className="font-headings font-bold text-ink">{t('myinv_storno_title')}</h3>
        </div>
        {done ? (
          <>
            <div className="rounded-[10px] bg-green-pos/10 border border-green-pos/30 p-3 mb-3">
              <p className="text-sm font-semibold text-green-text">{t('myinv_storno_issued')}</p>
              <p className="text-xs text-ink-muted mt-1">{t('myinv_storno_issued_help').replace('{n}', done)}</p>
            </div>
            {Number(invoice.paid_total || 0) > 0.005 && (
              <div className="rounded-[10px] bg-amber/10 border border-amber/30 p-3 mb-3" data-testid="myinv-storno-credit-hint">
                <p className="text-xs text-ink leading-relaxed">
                  {t('myinv_storno_credit_hint', { v: fmtEur(invoice.paid_total) })}
                </p>
              </div>
            )}
            <button onClick={onClose} className="btn-primary text-sm w-full">{t('myinv_storno_close')}</button>
          </>
        ) : (
          <>
            <p className="text-sm text-ink-muted mb-3">{t('myinv_storno_explainer')}</p>
            <div className="rounded-[10px] bg-amber/10 border border-amber/30 p-3 mb-3">
              <p className="text-xs text-ink leading-relaxed">{t('myinv_storno_warning')}</p>
            </div>
            <label className="block mb-3">
              <span className="text-xs text-ink-muted uppercase font-bold tracking-wider">{t('myinv_storno_reason')}</span>
              <textarea
                value={reason}
                onChange={(e) => { setReason(e.target.value); setNeed(false); }}
                aria-invalid={need || undefined}
                rows={2}
                maxLength={500}
                className="sm-textarea text-sm w-full mt-1"
                placeholder={t('myinv_storno_reason_ph')}
                data-testid="myinv-storno-reason"
              />
              {need && <span className="block text-xs text-red-text mt-1" role="alert">{t('myinv_storno_reason_need')}</span>}
            </label>
            <div className="flex items-center gap-2">
              <button type="button" onClick={close} className="btn-ghost text-sm flex-1">{t('btn_cancel')}</button>
              <button onClick={issue} disabled={busy} className="btn-primary text-sm flex-1 bg-red-warn hover:bg-red-warn/90" data-testid="myinv-storno-confirm">
                {busy ? <Loader2 size={14} className="animate-spin" /> : <Ban size={14} />} {t('myinv_storno_confirm_btn')}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
