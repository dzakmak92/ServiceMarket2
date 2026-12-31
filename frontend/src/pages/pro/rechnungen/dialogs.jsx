import React, { useEffect, useState } from 'react';
import api, { formatError } from '../../../api/client';
import useEscapeKey from '../../../hooks/useEscapeKey';
import NumberField from '../../../components/NumberField';
import { toast } from 'sonner';
import EInvoiceActions from '../../../components/pro/EInvoiceActions';
import { dayKey } from '../../../utils/schedule';
import { fmtEur, fmtDate as fmtDateShort, moneyLocale } from '../../../utils/money';
import { waLink } from '../../../utils/phone';
import CashRegisterNotice from '../../../components/pro/CashRegisterNotice';
import { useProCountry } from '../../../components/pro/CustomerTaxFields';
import {
  Loader2, Download, Share2, CheckCircle2, X, Banknote, Plus, Ban, Trash2, FileX, Globe, Trash, PlusCircle,
} from 'lucide-react';

/* The invoice dialogs: new external invoice, PDF preview, share, payments,
   refund and Storno. Moved here unchanged from MyInvoicesPage.jsx so the
   list, the side panel and the Rechnung-Akte open the very same dialogs. */

export function ExternalInvoiceModal({ onClose, onCreated, t }) {
  /* Escape closes it — nothing on this page did before. */
  useEscapeKey(true, onClose);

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
  const [saving, setSaving] = useState(false);

  const setItem = (i, patch) => setItems((arr) => arr.map((it, idx) => (idx === i ? { ...it, ...patch } : it)));
  const addItem = () => setItems((arr) => [...arr, { description: '', qty: 1, unit_net: null, kind: 'labor' }]);
  const removeItem = (i) => setItems((arr) => (arr.length > 1 ? arr.filter((_, idx) => idx !== i) : arr));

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
  const submit = async ({ useId = null, force = false } = {}) => {
    if (!customer.name.trim()) { toast.error(t('myinv_ext_err_name')); return; }
    if (!serviceStart) { toast.error(t('myinv_ext_err_date')); return; }
    if (serviceEnd && serviceEnd < serviceStart) { toast.error(t('inv_service_period_invalid')); return; }
    /* The kind was forced to "other" on every line. It decides the
       labour/material split printed for § 35a EStG, so it is chosen here and
       can still be changed in the editor before issuing. */
    const lines = items
      .filter((it) => it.description.trim() && Number(it.unit_net) > 0)
      .map((it, i) => ({
        position: i + 1,
        kind: it.kind || 'labor',
        description: it.description.trim(),
        qty: Number(it.qty) || 1,
        unit: 'Stk',
        unit_price: Number(it.unit_net),
      }));
    if (lines.length === 0) { toast.error(t('myinv_ext_err_items')); return; }
    setSaving(true);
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
        payment_terms_days: Number(dueDays) || 14,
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
        toast.error(t('myinv_ext_err_generic'));
        return;
      }
      toast.success(t('myinv_ext_created'));
      onCreated(created.id);
    } catch (e) {
      toast.error(formatError(e) || t('myinv_ext_err_generic'));
    } finally { setSaving(false); }
  };

  return (
    <div className="fixed inset-0 z-[1000] flex items-center justify-center bg-ink/40 backdrop-blur-sm p-4" data-testid="external-modal">
      <div className="bg-paper rounded-[20px] shadow-2xl max-w-lg w-full max-h-[90vh] overflow-y-auto">
        <div className="px-5 py-3 border-b border-sm-border flex items-center justify-between sticky top-0 bg-paper z-10">
          <h3 className="font-headings font-bold text-ink text-base flex items-center gap-2">
            <Globe size={16} className="text-[#4f46e5]" /> {t('myinv_new_external')}
          </h3>
          <button onClick={onClose} className="p-1 text-ink-muted hover:text-ink" data-testid="ext-close"><X size={18} /></button>
        </div>

        <div className="p-5 space-y-4">
          <p className="text-xs text-ink-muted">{t('myinv_ext_help')}</p>

          {/* Customer */}
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wider text-ink-muted mb-2">{t('myinv_ext_customer')}</p>
            <input value={customer.name} onChange={(e) => setCustomer({ ...customer, name: e.target.value })} placeholder={t('myinv_ext_name')} className="sm-input w-full mb-2 text-sm" data-testid="ext-customer-name" />
            <input value={customer.address} onChange={(e) => setCustomer({ ...customer, address: e.target.value })} placeholder={t('myinv_ext_address')} className="sm-input w-full mb-2 text-sm" data-testid="ext-customer-address" />
            <div className="grid grid-cols-3 gap-2 mb-2">
              <input value={customer.postal_code} onChange={(e) => setCustomer({ ...customer, postal_code: e.target.value })} placeholder={t('myinv_ext_zip')} className="sm-input text-sm" data-testid="ext-customer-postal" />
              <input value={customer.city} onChange={(e) => setCustomer({ ...customer, city: e.target.value })} placeholder={t('myinv_ext_city')} className="sm-input text-sm col-span-2" data-testid="ext-customer-city" />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input value={customer.country} onChange={(e) => setCustomer({ ...customer, country: e.target.value.toUpperCase().slice(0, 2) })} placeholder="AT / DE" className="sm-input text-sm" data-testid="ext-customer-country" />
              <input value={customer.email} onChange={(e) => setCustomer({ ...customer, email: e.target.value })} placeholder={t('myinv_ext_email')} className="sm-input text-sm" data-testid="ext-customer-email" />
            </div>
          </div>

          {/* Line items */}
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wider text-ink-muted mb-2">{t('myinv_ext_items')}</p>
            <div className="space-y-2">
              {items.map((it, i) => (
                <div key={i} className="space-y-1.5 border-b border-sm-border pb-2 last:border-0" data-testid={`ext-li-${i}`}>
                  <div className="flex items-center gap-2">
                    <input value={it.description} onChange={(e) => setItem(i, { description: e.target.value })} placeholder={t('myinv_ext_li_desc')} aria-label={t('myinv_ext_li_desc')} className="sm-input w-full text-sm flex-1" data-testid={`ext-li-desc-${i}`} />
                    <button onClick={() => removeItem(i)} className="p-2 text-ink-muted hover:text-red-warn" aria-label={t('remove')} data-testid={`ext-remove-line-${i}`}><Trash size={14} /></button>
                  </div>
                  <div className="grid grid-cols-[64px_minmax(0,1fr)_minmax(0,1fr)] gap-2">
                    <label className="text-[10px] text-ink-muted">
                      {t('inv_qty')}
                      <NumberField min={0} value={it.qty} onChange={(v) => setItem(i, { qty: v })} className="sm-input w-full text-sm" data-testid={`ext-li-qty-${i}`} />
                    </label>
                    <label className="text-[10px] text-ink-muted">
                      {t('myinv_ext_li_price')}
                      <NumberField min={0} value={it.unit_net} onChange={(v) => setItem(i, { unit_net: v })} placeholder="0,00" className="sm-input w-full text-sm" data-testid={`ext-li-price-${i}`} />
                    </label>
                    <label className="text-[10px] text-ink-muted">
                      {t('proinv_kind')}
                      <select value={it.kind} onChange={(e) => setItem(i, { kind: e.target.value })} className="sm-input w-full text-sm" data-testid={`ext-li-kind-${i}`}>
                        {['labor', 'material', 'travel', 'other'].map((k) => <option key={k} value={k}>{t(`kind_${k}`)}</option>)}
                      </select>
                    </label>
                  </div>
                </div>
              ))}
            </div>
            <button onClick={addItem} className="mt-2 text-xs font-semibold text-teal flex items-center gap-1 hover:underline" data-testid="ext-add-line">
              <PlusCircle size={14} /> {t('myinv_ext_add_line')}
            </button>
          </div>

          {/* Leistungsdatum / Leistungszeitraum */}
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wider text-ink-muted mb-2">{t('inv_service_date')}</p>
            <div className="grid grid-cols-2 gap-2">
              <label className="text-[11px] text-ink-muted">
                {t('inv_service_from')}
                <input type="date" required value={serviceStart} onChange={(e) => setServiceStart(e.target.value)} className="sm-input w-full text-sm" data-testid="ext-service-start" />
              </label>
              <label className="text-[11px] text-ink-muted">
                {t('inv_service_to')}
                <input type="date" value={serviceEnd} min={serviceStart || undefined} onChange={(e) => setServiceEnd(e.target.value)} className="sm-input w-full text-sm" data-testid="ext-service-end" />
              </label>
            </div>
            <p className="text-[10px] text-ink-muted mt-1">{t('inv_service_help')}</p>
          </div>

          {/* Due + note */}
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="text-[11px] font-semibold text-ink-soft">{t('myinv_ext_due_days')}</label>
              <input type="number" min="0" max="90" value={dueDays} onChange={(e) => setDueDays(e.target.value)} className="sm-input w-full text-sm" data-testid="ext-due-days" />
            </div>
            <div className="flex items-end">
              <div className="w-full text-right">
                <p className="text-[11px] text-ink-muted">{t('myinv_ext_net_total')}</p>
                <p className="text-lg font-headings font-bold text-ink" data-testid="ext-net-total">{fmtEur(netTotal)}</p>
              </div>
            </div>
          </div>
          <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={2} placeholder={t('myinv_ext_note')} className="sm-input w-full text-sm resize-none" data-testid="ext-note" />
          <p className="text-[10px] text-ink-muted">{t('myinv_ext_vat_note')}</p>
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
          <button onClick={onClose} className="flex-1 border border-sm-border text-ink-soft text-sm py-2 rounded-[10px] hover:bg-cream-soft transition-colors" data-testid="ext-cancel">{t('btn_cancel') || 'Cancel'}</button>
          <button onClick={() => submit()} disabled={saving} className="flex-1 btn-primary text-sm py-2 rounded-[10px] disabled:opacity-50" data-testid="ext-submit">
            {saving ? <Loader2 size={14} className="animate-spin mx-auto" /> : t('myinv_ext_create_draft')}
          </button>
        </div>
      </div>
    </div>
  );
}


export function PreviewModal({ preview, onClose, onDownload, onShare, t }) {
  /* Escape closes it — nothing on this page did before. */
  useEscapeKey(true, onClose);

  return (
    <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-2 md:p-4" onClick={onClose} data-testid="myinv-preview-modal">
      <div className="bg-paper rounded-[14px] shadow-2xl w-full max-w-3xl max-h-[92vh] flex flex-col" onClick={(e) => e.stopPropagation()}>
        <div className="px-5 py-3 border-b border-sm-border flex items-center justify-between">
          <p className="font-mono text-sm text-ink">{preview.invoice.invoice_number}</p>
          <div className="flex items-center gap-1.5">
            <button onClick={onDownload} className="btn-ghost text-xs"><Download size={12} /> {t('myinv_btn_download')}</button>
            <button onClick={onShare} className="btn-primary text-xs"><Share2 size={12} /> {t('myinv_btn_share')}</button>
            <button onClick={onClose} className="p-1.5 text-ink-muted hover:text-ink" aria-label="close"><X size={16} /></button>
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
  /* Escape closes it — nothing on this page did before. */
  useEscapeKey(true, onClose);

  const [sending, setSending] = useState(false);

  /* The customer's portal link goes with it on both paths. Where a file
     cannot be attached (desktop, WhatsApp Web) the message used to carry only
     the number and the amount, so the customer got a figure and nothing to
     open or pay from. An invoice without a job has no portal. */
  const proCountry = useProCountry();
  const portal = invoice.share_token ? `${window.location.origin}/p/${invoice.share_token}` : '';
  const amount = new Intl.NumberFormat(moneyLocale(), { style: 'currency', currency: 'EUR' })
    .format(invoice.brutto_total || 0);
  const shareText = portal
    ? t('cp_inv_share_text', { n: invoice.invoice_number, sum: amount, url: portal })
    : `${invoice.invoice_number} — ${amount}`;
  const shareWhatsapp = async () => {
    setSending(true);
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
      // user cancelled native share — silent
    } finally { setSending(false); }
  };

  return (
    <div className="fixed inset-0 bg-black/40 z-50 flex items-center justify-center p-4" onClick={onClose} data-testid="myinv-share-modal">
      <div className="bg-paper rounded-[14px] shadow-2xl w-full max-w-md" onClick={(e) => e.stopPropagation()}>
        <div className="px-5 py-4 border-b border-sm-border flex items-center justify-between">
          <h3 className="font-headings font-bold text-ink text-lg">{t('myinv_share_title')}</h3>
          <button onClick={onClose} className="p-1 text-ink-muted hover:text-ink" aria-label="close"><X size={16} /></button>
        </div>
        <div className="p-5 space-y-4">
          <p className="text-sm text-ink-soft">{invoice.invoice_number} · €{invoice.brutto_total.toFixed(2)}</p>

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
  /* Escape closes it — nothing on this page did before. */
  useEscapeKey(true, onClose);

  const [busy, setBusy] = useState(false);
  const [payments, setPayments] = useState(invoice.payments || []);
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
     something was added. Read once on open. */
  useEffect(() => {
    let live = true;
    api.get(`/api/invoices/${invoice.id}`)
      .then(({ data }) => { if (live) setPayments(data.payments || []); })
      .catch(() => {});
    return () => { live = false; };
  }, [invoice.id]);

  /* The API takes `amount` and a plain date. This sent `amount_eur` and an
     ISO timestamp, the 422 was swallowed by a try with no catch, and
     "Zahlung speichern" did nothing at all — no payment, no message. */
  const tooMuch = Number(amount) > outstanding + 0.005;
  const add = async () => {
    if (!amount || Number(amount) <= 0 || tooMuch) return;
    setBusy(true);
    try {
      const { data } = await api.post(`/api/invoices/${invoice.id}/payments`, {
        amount: Number(amount),
        method,
        note: note.trim() || undefined,
        paid_on: paidOn || undefined,
      });
      refresh(data);
      setNote('');
      toast.success(t('myinv_payment_saved'));
      if (reload) await reload();
    } catch (e) {
      toast.error(formatError(e));
    } finally { setBusy(false); }
  };

  const remove = async (pid) => {
    setBusy(true);
    try {
      await api.delete(`/api/invoices/${invoice.id}/payments/${pid}`);
      const { data } = await api.get(`/api/invoices/${invoice.id}`);
      refresh(data);
      if (reload) await reload();
    } catch (e) {
      toast.error(formatError(e));
    } finally { setBusy(false); }
  };

  return (
    <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4" onClick={onClose} data-testid="myinv-payments-modal">
      <div className="bg-paper rounded-[14px] shadow-2xl w-full max-w-md max-h-[88vh] flex flex-col" onClick={(e) => e.stopPropagation()}>
        <div className="px-5 py-3 border-b border-sm-border flex items-center justify-between">
          <p className="font-mono text-sm text-ink">{invoice.invoice_number} · {t('myinv_payments_title')}</p>
          <button onClick={onClose} className="p-1.5 text-ink-muted hover:text-ink"><X size={16} /></button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {/* Status summary */}
          <div className="grid grid-cols-3 gap-2">
            <div className="rounded-[10px] bg-cream-soft p-3"><p className="text-[10px] uppercase font-bold text-ink-muted">{t('myinv_brutto')}</p><p className="text-lg font-headings font-bold text-ink">{fmtEur(invoice.brutto_total)}</p></div>
            <div className="rounded-[10px] bg-green-pos/10 p-3"><p className="text-[10px] uppercase font-bold text-ink-muted">{t('myinv_paid')}</p><p className="text-lg font-headings font-bold text-green-text">{fmtEur(paidTotal)}</p></div>
            <div className={`rounded-[10px] p-3 ${outstanding > 0 ? 'bg-amber/10' : 'bg-cream-soft'}`}><p className="text-[10px] uppercase font-bold text-ink-muted">{t('myinv_outstanding')}</p><p className={`text-lg font-headings font-bold ${outstanding > 0 ? 'text-amber-deep' : 'text-ink-muted'}`}>{fmtEur(outstanding)}</p></div>
          </div>

          {/* No online payment link here: the pay-link API does not exist,
              and the old copy promised a 1 % surcharge on consumers, which
              EU law forbids (PSD2 Art. 62(4), § 270a BGB, § 56 ZaDiG). The
              customer pays by transfer with the invoice's GiroCode. */}

          {/* Existing payments */}
          {payments.length > 0 && (
            <div>
              <p className="text-[10px] uppercase font-bold text-ink-muted tracking-wider mb-2">{t('myinv_payment_history')}</p>
              <ul className="space-y-1.5">
                {payments.map((p) => (
                  <li key={p.id} className="flex items-center justify-between rounded-[8px] bg-cream-soft px-2.5 py-1.5 text-sm" data-testid={`myinv-payment-${p.id}`}>
                    <div className="flex-1 min-w-0">
                      <p className="font-medium text-ink">{fmtEur(p.amount)} <span className="text-[10px] text-ink-muted uppercase ml-1">{['transfer', 'cash', 'card', 'other'].includes(p.method) ? t(`myinv_method_${p.method}`) : p.method}</span></p>
                      <p className="text-[11px] text-ink-muted">{p.paid_on ? fmtDateShort(p.paid_on) : ''} {p.note ? `· ${p.note}` : ''}</p>
                    </div>
                    <button onClick={() => remove(p.id)} disabled={busy} className="text-ink-muted hover:text-red-warn" data-testid={`myinv-payment-delete-${p.id}`}><Trash2 size={12} /></button>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Add payment form */}
          {outstanding > 0 && (
            <div className="border-t border-sm-border pt-4 space-y-2">
              <p className="text-[10px] uppercase font-bold text-ink-muted tracking-wider">{t('myinv_payment_add')}</p>
              <div className="grid grid-cols-2 gap-2">
                <label className="block">
                  <span className="text-[11px] text-ink-muted">{t('myinv_payment_amount')}</span>
                  {/* NumberField, not type=number: a German "250,50" typed into
                      a number input arrives as 25050. */}
                  <NumberField min={0} value={amount === '' ? null : Number(amount)}
                               onChange={(v) => setAmount(v ?? '')}
                               className="sm-input text-sm w-full" data-testid="myinv-payment-amount" />
                </label>
                <label className="block">
                  <span className="text-[11px] text-ink-muted">{t('myinv_payment_method')}</span>
                  <select value={method} onChange={(e) => setMethod(e.target.value)} className="sm-select text-sm w-full" data-testid="myinv-payment-method">
                    <option value="transfer">{t('myinv_method_transfer')}</option>
                    <option value="cash">{t('myinv_method_cash')}</option>
                    <option value="card">{t('myinv_method_card')}</option>
                    <option value="other">{t('myinv_method_other')}</option>
                  </select>
                </label>
              </div>
              <CashRegisterNotice method={method} t={t} />
              <label className="block">
                <span className="text-[11px] text-ink-muted">{t('myinv_payment_date')}</span>
                <input type="date" value={paidOn} onChange={(e) => setPaidOn(e.target.value)} className="sm-input text-sm w-full" />
              </label>
              <input
                value={note}
                onChange={(e) => setNote(e.target.value)}
                placeholder={t('myinv_payment_note_ph')}
                className="sm-input text-sm w-full"
                data-testid="myinv-payment-note"
              />
              {tooMuch && (
                <p className="text-[11px] text-red-text" data-testid="myinv-payment-too-much">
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
// Refund modal — "Rückzahlung erfassen" on a cancelled invoice
// ──────────────────────────────────────────────
export function RefundModal({ invoice, onClose, reload, t }) {
  useEscapeKey(true, onClose);

  const [busy, setBusy] = useState(false);
  const [held, setHeld] = useState(Number(invoice.paid_total || 0));
  const [payments, setPayments] = useState([]);
  const [amount, setAmount] = useState(Number(invoice.paid_total || 0));
  const [method, setMethod] = useState('transfer');
  const [note, setNote] = useState('');
  const [paidOn, setPaidOn] = useState(dayKey(new Date()));

  useEffect(() => {
    let live = true;
    api.get(`/api/invoices/${invoice.id}`)
      .then(({ data }) => {
        if (!live) return;
        setPayments(data.payments || []);
        setHeld(Number(data.paid_total || 0));
      })
      .catch(() => {});
    return () => { live = false; };
  }, [invoice.id]);

  const tooMuch = Number(amount) > held + 0.005;
  const save = async () => {
    if (!amount || Number(amount) <= 0 || tooMuch) return;
    setBusy(true);
    try {
      const { data } = await api.post(`/api/invoices/${invoice.id}/refunds`, {
        amount: Number(amount),
        method,
        note: note.trim() || undefined,
        paid_on: paidOn || undefined,
      });
      setPayments(data.payments || []);
      const left = Number(data.paid_total || 0);
      setHeld(left);
      setAmount(left > 0 ? left : '');
      setNote('');
      toast.success(t('myinv_refund_saved'));
      if (reload) await reload();
      if (left <= 0.005) onClose();
    } catch (e) {
      toast.error(formatError(e));
    } finally { setBusy(false); }
  };

  return (
    <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4" onClick={onClose} data-testid="myinv-refund-modal">
      <div className="bg-paper rounded-[14px] shadow-2xl w-full max-w-md max-h-[88vh] flex flex-col" onClick={(e) => e.stopPropagation()}>
        <div className="px-5 py-3 border-b border-sm-border flex items-center justify-between">
          <p className="font-mono text-sm text-ink">{invoice.invoice_number} · {t('myinv_refund_title')}</p>
          <button onClick={onClose} className="p-1.5 text-ink-muted hover:text-ink" aria-label={t('myinv_storno_close')}><X size={16} /></button>
        </div>
        <div className="flex-1 overflow-y-auto p-5 space-y-3">
          <p className="text-xs text-ink-muted leading-relaxed">{t('myinv_refund_help')}</p>
          <div className="rounded-[10px] bg-amber/10 p-3">
            <p className="text-[10px] uppercase font-bold text-ink-muted">{t('myinv_refund_held')}</p>
            <p className="text-lg font-headings font-bold text-amber-deep" data-testid="myinv-refund-held">{fmtEur(held)}</p>
          </div>
          {payments.length > 0 && (
            <ul className="space-y-1.5">
              {payments.map((p) => (
                <li key={p.id} className="flex items-center justify-between rounded-[8px] bg-cream-soft px-2.5 py-1.5 text-sm">
                  <span className={Number(p.amount) < 0 ? 'text-red-text font-medium' : 'text-ink font-medium'}>{fmtEur(p.amount)}</span>
                  <span className="text-[11px] text-ink-muted">{p.paid_on ? fmtDateShort(p.paid_on) : ''} {p.note ? `· ${p.note}` : ''}</span>
                </li>
              ))}
            </ul>
          )}
          {held > 0.005 && (
            <div className="border-t border-sm-border pt-3 space-y-2">
              <div className="grid grid-cols-2 gap-2">
                <label className="block">
                  <span className="text-[11px] text-ink-muted">{t('myinv_payment_amount')}</span>
                  <NumberField min={0} value={amount === '' ? null : Number(amount)}
                               onChange={(v) => setAmount(v ?? '')}
                               className="sm-input text-sm w-full" data-testid="myinv-refund-amount" />
                </label>
                <label className="block">
                  <span className="text-[11px] text-ink-muted">{t('myinv_payment_method')}</span>
                  <select value={method} onChange={(e) => setMethod(e.target.value)} className="sm-select text-sm w-full">
                    <option value="transfer">{t('myinv_method_transfer')}</option>
                    <option value="cash">{t('myinv_method_cash')}</option>
                    <option value="card">{t('myinv_method_card')}</option>
                    <option value="other">{t('myinv_method_other')}</option>
                  </select>
                </label>
              </div>
              <CashRegisterNotice method={method} t={t} />
              <label className="block">
                <span className="text-[11px] text-ink-muted">{t('myinv_payment_date')}</span>
                <input type="date" value={paidOn} onChange={(e) => setPaidOn(e.target.value)} className="sm-input text-sm w-full" />
              </label>
              <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={500}
                     placeholder={t('myinv_refund_note_ph')} className="sm-input text-sm w-full" />
              {tooMuch && (
                <p className="text-[11px] text-red-text">{t('myinv_refund_too_much', { v: fmtEur(held) })}</p>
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
  /* Escape closes it — nothing on this page did before. */
  useEscapeKey(true, onClose);

  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(null);  // storno invoice number when complete

  const issue = async () => {
    setBusy(true);
    try {
      const { data } = await api.post(`/api/invoices/${invoice.id}/storno`, { reason });
      setDone(data.invoice_number);
      if (reload) await reload();
    } finally { setBusy(false); }
  };

  return (
    <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4" onClick={onClose} data-testid="myinv-storno-modal">
      <div className="bg-paper rounded-[14px] shadow-2xl w-full max-w-md p-5" onClick={(e) => e.stopPropagation()}>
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
              <span className="text-[11px] text-ink-muted uppercase font-bold tracking-wider">{t('myinv_storno_reason')}</span>
              <textarea
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                rows={2}
                maxLength={500}
                className="sm-textarea text-sm w-full mt-1"
                placeholder={t('myinv_storno_reason_ph')}
                data-testid="myinv-storno-reason"
              />
            </label>
            <div className="flex items-center gap-2">
              <button onClick={onClose} className="btn-ghost text-sm flex-1">{t('btn_cancel')}</button>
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
