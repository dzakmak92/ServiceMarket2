import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import api, { formatError } from '../../api/client';
import NumberField from '../../components/NumberField';
import { useLang } from '../../contexts/LangContext';
import { fmtEur } from '../../utils/money';
import {
  Receipt, Plus, Trash2, Loader2, AlertCircle, ChevronLeft, CheckCircle2,
  FileText, Lock, CalendarDays,
} from 'lucide-react';

/**
 * Raise an invoice for a job.
 *
 * This screen existed and could not work. It fetched
 * `/api/invoices/draft-from-project/{id}` and `/api/invoices/draft-from-job/{id}`
 * — neither is mounted — so the draft never loaded and the page rendered an
 * error card. Had it loaded, the create call sent `line_items` with
 * `unit_net`, `homeowner_id` and `payment_due_days` where the API takes
 * `lines` with `unit_price`, `customer_id` and `payment_terms_days`; Pydantic
 * drops unknown fields, so it would have created an empty, customer-less
 * draft and reported success. And nothing here — or anywhere else in the
 * frontend — ever called `/issue`, so no invoice could ever get a number.
 *
 * Two things it deliberately no longer does.
 *
 * **It does not compute VAT.** It used to apply a flat 20 % to every line.
 * That is exactly what the Postgres rewrite exists to stop: an invoice mixing
 * 20 % labour with 10 % material or a §13b position is defective if it shows
 * one rate. The server resolves the treatment per line and returns the
 * figures; this screen displays them.
 *
 * **It does not build the lines from scratch when there is a quote.**
 * `POST /jobs/{id}/draft-invoice` inherits every accepted position with its
 * `kind` and `tax_treatment` intact — which is what keeps the §35a split
 * honest — and pulls in approved Nachträge, flipping them to `invoiced` so
 * they cannot be billed twice. Re-typing that in the browser would throw all
 * of it away.
 */

const KINDS = ['labor', 'material', 'travel', 'other'];

/** A timestamp as the local calendar day, for an <input type="date">. */
const dayOf = (ts) => {
  if (!ts) return '';
  const d = new Date(ts);
  return Number.isNaN(d.getTime()) ? '' : d.toLocaleDateString('sv-SE');
};

/* The rates per country, as tax_rules.RATES has them. Only for labelling
   the choice: the server resolves the rate from the treatment. */
const RATES = {
  AT: { standard: 20, reduced: 10, reduced_alt: 13 },
  DE: { standard: 19, reduced: 7 },
};
const RC = 'reverse_charge_13b';

/** Reverse charge for Bauleistungen (AT § 19 Abs. 1a, DE § 13b) needs a
    business customer in the pro's own country; a Kleinunternehmer charges
    no VAT at all. The customer's Bauleister flag is the remaining condition,
    and it can be set from this screen. */
const rcPossible = (p, c) => {
  if (!p || !c || p.is_kleinunternehmer || c.type !== 'business') return false;
  const country = (p.invoice_country || 'AT').toUpperCase();
  return (c.country || country).toUpperCase() === country;
};

/** The job's customer arrives as a JSON string from one endpoint and an
    object from others. */
const parseCustomer = (c) => {
  if (!c) return null;
  if (typeof c === 'object') return c;
  try { return JSON.parse(c); } catch { return null; }
};

/* Where each missing mandatory field is fixed. Supplier data lives in
   Settings, recipient data on the customer, the rest on this screen. */
const SUPPLIER_CODES = ['supplier_name', 'supplier_address', 'supplier_vat_id', 'supplier_tax_id'];
const CUSTOMER_CODES = ['customer_name', 'customer_address', 'customer_vat_id'];

/** Round to the cent, as the server does per line. */
const cents = (v) => Math.round((v + Number.EPSILON) * 100) / 100;

export default function ProInvoiceEditorPage() {
  const { t, lang } = useLang();
  const navigate = useNavigate();
  const { jobId } = useParams();

  const [job, setJob] = useState(null);
  const [lines, setLines] = useState([]);
  const [invoice, setInvoice] = useState(null);   // the draft, once created
  const [terms, setTerms] = useState(14);
  const [note, setNote] = useState('');
  const [docDisc, setDocDisc] = useState(0);      // the accepted quote's document discount
  /* The Leistungsdatum, or the start and end of a Leistungszeitraum. It is a
     mandatory invoice field and it decides the VAT period, and there was no
     way to enter it: every invoice printed the lead date or the issue date. */
  const [serviceStart, setServiceStart] = useState('');
  const [serviceEnd, setServiceEnd] = useState('');
  /* What issue() would refuse over, from GET /readiness — the same check the
     server runs, so the button cannot disagree with it. */
  const [readiness, setReadiness] = useState(null);
  /* Who issues and who receives: they decide which tax treatments a line may
     have. Reverse charge for Bauleistungen could not be chosen anywhere, so a
     Bauleister customer was billed VAT the pro was not allowed to charge. */
  const [pro, setPro] = useState(null);
  const [customer, setCustomer] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    (async () => {
      try {
        const [{ data: j }, { data: pv }, { data: p }] = await Promise.all([
          api.get(`/api/jobs/${jobId}`),
          api.get(`/api/jobs/${jobId}/invoice-preview`),
          api.get('/api/profile/pro'),
        ]);
        const cust = parseCustomer(j.customer);
        setJob(j);
        setPro(p);
        setCustomer(cust);
        // Reverse charge is not optional where it applies, so it starts on
        // for every standard-rated line when the customer is a Bauleister.
        const rcOn = rcPossible(p, cust) && cust.is_bauleister;
        setDocDisc(Number(pv.discount_pct) || 0);
        // Prefilled from the work dates only. The lead date is when the
        // customer called, not when the work was done.
        setServiceStart(dayOf(j.started_at || j.scheduled_start));
        const end = dayOf(j.completed_at || j.scheduled_end);
        setServiceEnd(end && end !== dayOf(j.started_at || j.scheduled_start) ? end : '');
        setLines((pv.lines || []).map((l, i) => ({
          key: `p${i}`,
          description: l.description || '',
          qty: Number(l.qty ?? 1),
          unit: l.unit || 'pcs',
          unit_price: Number(l.unit_price ?? 0),
          kind: l.kind || 'labor',
          /* Kept from the quote / Nachtrag. Mapping only the five editable
             fields dropped them here, before the payload ever saw them: a
             15 % line discount and a 10 % material rate came back as full
             price at 20 %, and the quote link was gone. */
          discount_pct: Number(l.discount_pct ?? 0),
          ...(rcOn && (!l.tax_treatment || l.tax_treatment === 'standard')
            ? { tax_treatment: RC, vat_rate: undefined }
            : { tax_treatment: l.tax_treatment || undefined, vat_rate: l.vat_rate ?? undefined }),
          source_quote_line_id: l.source_quote_line_id || undefined,
          source_change_order_id: l.source_change_order_id || undefined,
          inherited: true,
        })));
        /* Resume this job's open draft instead of offering a new one. The
           missing-fields card links away to Settings or the customer; coming
           back used to show "create draft" again, which made a second draft
           (or nothing, the Nachträge being marked invoiced by the first), and
           the first one could not be issued from anywhere. */
        const { data: open } = await api.get('/api/invoices',
          { params: { job_id: jobId, status: 'draft', limit: 1 } });
        const draftId = open?.invoices?.[0]?.id;
        if (draftId) {
          const [{ data: d }, { data: r }] = await Promise.all([
            api.get(`/api/invoices/${draftId}`),
            api.get(`/api/invoices/${draftId}/readiness`).catch(() => ({ data: null })),
          ]);
          setInvoice(d);
          setReadiness(r);
          setServiceStart(d.service_date_start || '');
          setServiceEnd(d.service_date_end || '');
          if (d.payment_terms_days) setTerms(d.payment_terms_days);
          setNote(d.note || '');
        }
      } catch (e) {
        setError(e?.response?.data?.detail || t('proinv_load_failed'));
      } finally { setLoading(false); }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [jobId]);

  /* Net only before the draft exists. The VAT depends on the treatment the
     server resolves per line — country, customer type, Bauleistung — and
     guessing it here would put a number on the screen that the issued invoice
     then contradicts.

     The document discount is applied the way issue() applies it: per line,
     each rounded to the cent. Showing the plain sum of the lines as the net
     had this screen say € 610,00 for a quote with 10 % off, and the invoice it
     created came to € 549,00. Line discounts come first, as on the PDF. */
  const disc = invoice ? Number(invoice.discount_pct) || 0 : docDisc;
  const keep = 1 - disc / 100;

  const totals = useMemo(() => {
    // Before the draft: from the lines on screen.
    if (!invoice) {
      const nets = lines.map((l) => cents((Number(l.qty) || 0) * (Number(l.unit_price) || 0)
        * (1 - (Number(l.discount_pct) || 0) / 100)));
      return {
        subtotal: nets.reduce((a, n) => a + n, 0),
        net: nets.reduce((a, n) => a + cents(n * keep), 0),
        gross: null,
      };
    }
    const ls = invoice.lines || [];
    const subtotal = ls.reduce((a, l) => a + Number(l.net_amount || 0), 0);
    // Issued: the server's own totals.
    if (invoice.status !== 'draft') {
      return { subtotal, net: Number(invoice.net_total), gross: Number(invoice.gross_total) };
    }
    // A draft's net_total/gross_total are still zero in the database (issue()
    // computes them), but its per-line figures are real generated columns.
    const net = ls.reduce((a, l) => a + cents(Number(l.net_amount || 0) * keep), 0);
    const vat = ls.reduce((a, l) => a + cents(Number(l.vat_amount || 0) * keep), 0);
    return { subtotal, net, gross: net + vat };
  }, [invoice, lines, keep]);

  const setLine = (i, key, val) =>
    setLines((arr) => arr.map((l, ix) => (ix === i ? { ...l, [key]: val } : l)));
  const addLine = () =>
    setLines((arr) => [...arr, {
      key: `n${arr.length}${Date.now()}`, description: '', qty: 1,
      unit: 'pcs', unit_price: 0, kind: 'labor',
    }]);
  const removeLine = (i) => setLines((arr) => arr.filter((_, ix) => ix !== i));

  const country = (pro?.invoice_country || 'AT').toUpperCase();
  const rates = RATES[country] || RATES.AT;
  const rcAllowed = rcPossible(pro, customer) && !!customer?.is_bauleister;
  const treatmentOptions = [...Object.keys(rates), ...(rcAllowed ? [RC] : [])];
  const treatmentLabel = (k) => (k === RC
    ? t('inv_vat_reverse_charge')
    // 'zero' is not offered, but a 0 % Nachtrag arrives with it.
    : t('inv_vat_rate', { rate: k === 'zero' ? 0 : rates[k] }));
  /** The treatment a line shows: its own, or the one its rate implies. */
  const treatmentOf = (l) => {
    if (l.tax_treatment) return l.tax_treatment;
    const r = Number(l.vat_rate);
    return Object.keys(rates).find((k) => rates[k] === r) || 'standard';
  };
  /* The rate is cleared with the treatment so the server derives it: an
     explicit 20 % left on a line switched to reverse charge or to 10 %
     would contradict the treatment beside it. */
  const setTreatment = (i, value) =>
    setLines((arr) => arr.map((l, ix) => (ix === i
      ? { ...l, tax_treatment: value, vat_rate: undefined } : l)));

  const [savingBau, setSavingBau] = useState(false);
  /** Mark the customer as Bauleister (or not) and switch the lines with it. */
  const toggleBauleister = async (on) => {
    setSavingBau(true); setError('');
    try {
      const { data } = await api.patch(`/api/customers/${customer.id}`, { is_bauleister: on });
      setCustomer(data?.customer || (data?.id ? data : { ...customer, is_bauleister: on }));
      setLines((arr) => arr.map((l) => {
        const tr = treatmentOf(l);
        if (on && tr === 'standard') return { ...l, tax_treatment: RC, vat_rate: undefined };
        if (!on && tr === RC) return { ...l, tax_treatment: 'standard', vat_rate: undefined };
        return l;
      }));
    } catch (e) {
      setError(formatError(e));
    } finally { setSavingBau(false); }
  };

  /* Everything the line carries, not only the fields this screen edits.
     A PUT replaces the whole set, so any field left out of the payload was
     silently reset to its default: adding one line to an invoice inherited
     from an accepted quote wiped every per-line discount (a 15% line went
     back to full price), re-taxed the 10% material positions at 20%, and
     dropped every `source_quote_line_id`, which is the audit link back to
     the offer the customer signed. */
  const payload = () => lines
    .filter((l) => l.description.trim())
    .map((l, i) => {
      const out = {
        position: i + 1,
        description: l.description.trim(),
        qty: Number(l.qty) || 1,
        unit: l.unit || 'pcs',
        unit_price: Number(l.unit_price) || 0,
        kind: l.kind,
        discount_pct: Number(l.discount_pct) || 0,
      };
      /* Only sent when the line has one: null would ask the server to
         re-resolve, and undefined leaves its own decision alone. */
      if (l.tax_treatment) out.tax_treatment = l.tax_treatment;
      if (l.vat_rate != null && l.vat_rate !== '') out.vat_rate = Number(l.vat_rate);
      if (l.source_quote_line_id) out.source_quote_line_id = l.source_quote_line_id;
      if (l.source_change_order_id) out.source_change_order_id = l.source_change_order_id;
      return out;
    });

  const loadReadiness = async (id) => {
    try {
      const { data } = await api.get(`/api/invoices/${id}/readiness`);
      setReadiness(data);
    } catch { setReadiness(null); }
  };

  const periodInvalid = !!(serviceStart && serviceEnd && serviceEnd < serviceStart);

  /** The draft's header: dates, terms, note. Saved with the draft and again
      whenever a date changes, so what the PDF prints is what is on screen. */
  const saveHeader = async (id) => {
    const { data } = await api.patch(`/api/invoices/${id}`, {
      service_date_start: serviceStart || null,
      service_date_end: serviceEnd || null,
      payment_terms_days: parseInt(terms, 10) || 14,
      note: note.trim() || null,
    });
    return data;
  };

  const saveDates = async () => {
    if (!invoice || invoice.status !== 'draft' || periodInvalid) return;
    try {
      setInvoice(await saveHeader(invoice.id));
      await loadReadiness(invoice.id);
    } catch (e) {
      setError(formatError(e));
    }
  };

  /** Create the draft, inheriting from the accepted quote where there is one. */
  const createDraft = async () => {
    setBusy('draft'); setError('');
    try {
      const { data } = await api.post(`/api/jobs/${jobId}/draft-invoice`);
      /* Only replace the positions when the pro actually changed them —
         otherwise the server's inherited lines, which carry tax_treatment and
         source_quote_line_id, would be thrown away and rebuilt without them.
         Now that the payload carries those fields, replacing is safe; the
         check is kept because not issuing a PUT at all is still better.

         This used to test only `!l.inherited` and the line count. An
         inherited line keeps `inherited: true` however much you edit it, and
         editing does not change the count — so changing a unit price from
         1000 to 500 left `edited` false, the PUT was skipped, and the invoice
         billed the original figure. The screen said € 500,00 and the customer
         was charged € 1.000,00, silently. Compare the values instead. */
      const before = new Map((data.lines || []).map((l) => [String(l.position), l]));
      const same = (a, b) => b
        && String(a.description || '').trim() === String(b.description || '').trim()
        // Within rounding: the server stores numeric columns, the preview
        // sends floats (qty × Verschnitt), and 11.000000000000002 is not an edit.
        && Math.abs(Number(a.qty) - Number(b.qty)) < 0.0005
        && Math.abs(Number(a.unit_price) - Number(b.unit_price)) < 0.005
        && (a.unit || 'pcs') === (b.unit || 'pcs')
        && a.kind === b.kind
        && Math.abs(Number(a.discount_pct || 0) - Number(b.discount_pct || 0)) < 0.005
        && (!a.tax_treatment || a.tax_treatment === b.tax_treatment)
        && (a.vat_rate == null || b.vat_rate == null
          || Math.abs(Number(a.vat_rate) - Number(b.vat_rate)) < 0.005);
      const mine = payload();
      const edited = mine.length !== (data.lines || []).length
        || mine.some((l) => !same(l, before.get(String(l.position))));
      let inv = data;
      if (edited) {
        const { data: replaced } =
          await api.put(`/api/invoices/${data.id}/lines`, { lines: payload() });
        inv = replaced;
      }
      setInvoice(inv);
      // The note and terms were collected here and never sent. A failure
      // here leaves the draft in place (it exists now), so it is reported
      // rather than retried by creating a second one.
      try {
        setInvoice(await saveHeader(data.id));
      } catch (e) {
        setError(formatError(e));
      }
      await loadReadiness(data.id);
    } catch (e) {
      setError(formatError(e) || t('proinv_draft_failed'));
    } finally { setBusy(''); }
  };

  /** Freeze it. The number is allocated here and the lines become immutable. */
  const issue = async () => {
    setBusy('issue'); setError('');
    try {
      const { data } = await api.post(`/api/invoices/${invoice.id}/issue`, {
        payment_terms_days: parseInt(terms, 10) || 14,
        service_date_start: serviceStart || null,
        service_date_end: serviceEnd || null,
      });
      navigate(`/my-invoices?new=${data.id}`);
    } catch (e) {
      setError(formatError(e) || t('proinv_issue_failed'));
      // A 422 names what is missing; refresh the list beside the button too.
      loadReadiness(invoice.id);
    } finally { setBusy(''); }
  };

  if (loading) return (
    <div className="min-h-screen bg-cream flex items-center justify-center">
      <Loader2 size={28} className="text-teal animate-spin" />
    </div>
  );

  return (
    <div className="min-h-screen bg-cream pb-24">
      <div className="page-container py-8 max-w-3xl">
        <button onClick={() => navigate(-1)} className="btn-ghost mb-4">
          <ChevronLeft size={14} /> {t('btn_back')}
        </button>

        <div className="flex items-start gap-3 mb-6">
          <Receipt size={28} className="text-teal" />
          <div>
            <h1 className="text-3xl font-headings font-bold text-ink">
              {t('proinv_create_title')}
            </h1>
            <p className="text-ink-muted text-sm">{job?.title} · {job?.job_number}</p>
          </div>
        </div>

        {error && (
          <div className="card-lg mb-4 flex items-start gap-3 border-red-warn/40"
               data-testid="proinv-error-card">
            <AlertCircle size={18} className="text-red-warn mt-0.5 flex-shrink-0" />
            <p className="text-sm text-ink">{error}</p>
          </div>
        )}

        {/* ── Recipient: who the invoice is addressed to ─────────────── */}
        {customer && (
          <div className="card-lg mb-4" data-testid="proinv-customer">
            <p className="text-[10px] uppercase tracking-wider font-bold text-ink-muted mb-1">
              {t('inv_recipient')}
            </p>
            <p className="text-sm text-ink font-semibold">{customer.company_name || customer.name}</p>
            <p className="text-xs text-ink-muted">
              {[customer.address, [customer.postal_code, customer.city].filter(Boolean).join(' '), customer.country]
                .filter(Boolean).join(' · ')}
              {customer.vat_id ? ` · ${customer.vat_id}` : ''}
            </p>
            {pro?.is_kleinunternehmer && (
              <p className="text-[11px] text-ink-muted mt-2">{t('inv_vat_kleinunternehmer')}</p>
            )}
            {!invoice && rcPossible(pro, customer) && (
              <label className="flex items-start gap-2 mt-3 text-sm text-ink cursor-pointer">
                <input type="checkbox" className="mt-1" checked={!!customer.is_bauleister}
                       disabled={savingBau}
                       onChange={(e) => toggleBauleister(e.target.checked)}
                       data-testid="proinv-bauleister" />
                <span>
                  {t('inv_bauleister_label')}
                  <span className="block text-[11px] text-ink-muted">
                    {t(country === 'DE' ? 'inv_bauleister_help_de' : 'inv_bauleister_help_at')}
                  </span>
                </span>
              </label>
            )}
          </div>
        )}

        {/* ── Step 1: the positions ─────────────────────────────────── */}
        <div className="card-lg mb-4">
          <div className="flex items-center justify-between mb-3">
            <p className="text-[10px] uppercase tracking-wider font-bold text-ink-muted">
              {t('proinv_lines')}
            </p>
            {!invoice && (
              <button onClick={addLine} className="btn-ghost text-xs"
                      data-testid="proinv-add-line">
                <Plus size={12} /> {t('proinv_add_line')}
              </button>
            )}
          </div>

          {lines.length === 0 && !invoice && (
            <p className="text-sm text-ink-muted py-3">{t('proinv_no_lines')}</p>
          )}

          <div className="space-y-3">
            {(invoice ? invoice.lines : lines).map((l, i) => (
              invoice ? (
                <div key={l.id} className="flex items-start justify-between gap-3 text-sm
                                           border-b border-sm-border pb-2 last:border-0">
                  <span className="text-ink min-w-0">
                    {l.description}
                    <span className="block text-[11px] text-ink-muted">
                      {Number(l.qty)} {l.unit} × {fmtEur(l.unit_price)}
                      {Number(l.discount_pct) > 0 && ` − ${String(Number(l.discount_pct)).replace('.', ',')} %`}
                      {' · '}{t(`kind_${l.kind}`)}
                      {' · '}{l.tax_treatment === RC ? t('inv_vat_reverse_charge_short') : `${Number(l.vat_rate)}% USt`}
                    </span>
                  </span>
                  <span className="text-ink whitespace-nowrap">{fmtEur(l.net_amount)}</span>
                </div>
              ) : (
                <div key={l.key} className="space-y-2 border-b border-sm-border pb-3 last:border-0">
                  <div className="flex items-center gap-2">
                    <input
                      className="input flex-1"
                      value={l.description}
                      onChange={(e) => setLine(i, 'description', e.target.value)}
                      placeholder={t('description')}
                      aria-label={t('description')}
                      data-testid={`proinv-desc-${i}`}
                    />
                    <button onClick={() => removeLine(i)}
                            className="p-2 text-ink-muted hover:text-red-warn"
                            aria-label={t('remove')} title={t('remove')}>
                      <Trash2 size={16} />
                    </button>
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                    <label className="text-[11px] text-ink-muted">
                      {t('qty')}
                      <NumberField min={0} className="input w-full mt-0.5"
                                   value={l.qty}
                                   onChange={(v) => setLine(i, 'qty', v ?? '')} />
                    </label>
                    <label className="text-[11px] text-ink-muted">
                      {t('unit')}
                      <input className="input w-full mt-0.5" value={l.unit}
                             onChange={(e) => setLine(i, 'unit', e.target.value)} />
                    </label>
                    <label className="text-[11px] text-ink-muted">
                      {t('unit_price')}
                      <NumberField min={0} className="input w-full mt-0.5"
                                   value={l.unit_price}
                                   onChange={(v) => setLine(i, 'unit_price', v ?? '')} />
                    </label>
                    {/* Inherited lines can carry a discount from the accepted
                        quote. Without a field it was invisible and the totals
                        looked like an arithmetic mistake. */}
                    <label className="text-[11px] text-ink-muted">
                      {t('line_discount_short')}
                      <NumberField min={0} max={100} className="input w-full mt-0.5"
                                   value={l.discount_pct}
                                   data-testid={`proinv-line-discount-${i}`}
                                   onChange={(v) => setLine(i, 'discount_pct', v ?? '')} />
                    </label>
                    {/* `kind` drives the §35a labour/material split on the
                        printed invoice. It defaulted to labour everywhere,
                        which overstates what a German customer may deduct —
                        so it is an explicit choice here. */}
                    <label className="text-[11px] text-ink-muted">
                      {t('proinv_kind')}
                      <select className="input w-full mt-0.5" value={l.kind}
                              onChange={(e) => setLine(i, 'kind', e.target.value)}>
                        {KINDS.map((k) => <option key={k} value={k}>{t(`kind_${k}`)}</option>)}
                      </select>
                    </label>
                    {/* The tax treatment, per line: a reduced rate, or reverse
                        charge for a Bauleistung. A Kleinunternehmer has no
                        choice to make; the server zero-rates every line. */}
                    {!pro?.is_kleinunternehmer && (
                      <label className="text-[11px] text-ink-muted">
                        {t('inv_vat_label')}
                        <select className="input w-full mt-0.5" value={treatmentOf(l)}
                                onChange={(e) => setTreatment(i, e.target.value)}
                                data-testid={`proinv-vat-${i}`}>
                          {(treatmentOptions.includes(treatmentOf(l))
                            ? treatmentOptions : [...treatmentOptions, treatmentOf(l)])
                            .map((k) => (
                              <option key={k} value={k}>
                                {rates[k] != null || k === RC || k === 'zero' ? treatmentLabel(k) : k}
                              </option>
                            ))}
                        </select>
                      </label>
                    )}
                  </div>
                </div>
              )
            ))}
          </div>

          {disc > 0 && (
            <div className="mt-4 pt-3 border-t border-sm-border space-y-1 text-sm text-ink-muted"
                 data-testid="proinv-discount">
              <div className="flex items-center justify-between">
                <span>{t('proinv_subtotal')}</span>
                <span className="tabular-nums">{fmtEur(totals.subtotal)}</span>
              </div>
              <div className="flex items-center justify-between">
                <span>{t('proinv_doc_discount', { pct: String(disc).replace('.', ',') })}</span>
                <span className="tabular-nums">{fmtEur(totals.net - totals.subtotal)}</span>
              </div>
            </div>
          )}
          <div className={`flex items-center justify-between ${disc > 0 ? 'mt-1' : 'mt-4 pt-3 border-t border-sm-border'}`}>
            <span className="text-sm text-ink-muted">{t('proinv_net_total')}</span>
            <span className="text-xl font-headings font-bold text-ink">
              {fmtEur(totals.net)}
            </span>
          </div>
          {invoice && totals.gross !== null && (
            <div className="flex items-center justify-between mt-1">
              <span className="text-sm text-ink-muted">{t('proinv_gross_total')}</span>
              <span className="text-xl font-headings font-bold text-ink">
                {fmtEur(totals.gross)}
              </span>
            </div>
          )}
          {!invoice && (
            <p className="text-[11px] text-ink-muted mt-2">{t('proinv_vat_note')}</p>
          )}
          {/* The sentences the invoice will carry for its treatments, so the
              reverse-charge citation can be checked before issuing. */}
          {invoice && (invoice.legal_notes || []).length > 0 && (
            <div className="mt-3 space-y-1" data-testid="proinv-legal-notes">
              {invoice.legal_notes.map((n) => (
                <p key={n} className="text-[11px] italic text-ink-muted">{n}</p>
              ))}
            </div>
          )}
        </div>

        {/* ── Leistungsdatum / Leistungszeitraum ───────────────────── */}
        {(!invoice || invoice.status === 'draft') && (
          <div className="card-lg mb-4" data-testid="proinv-service-dates">
            <p className="text-[10px] uppercase tracking-wider font-bold text-ink-muted mb-2 flex items-center gap-1">
              <CalendarDays size={12} /> {t('inv_service_date')}
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <label className="text-[11px] text-ink-muted">
                {t('inv_service_from')}
                <input type="date" className="input w-full mt-0.5" value={serviceStart}
                       onChange={(e) => setServiceStart(e.target.value)} onBlur={saveDates}
                       data-testid="proinv-service-start" />
              </label>
              <label className="text-[11px] text-ink-muted">
                {t('inv_service_to')}
                <input type="date" className="input w-full mt-0.5" value={serviceEnd}
                       min={serviceStart || undefined}
                       onChange={(e) => setServiceEnd(e.target.value)} onBlur={saveDates}
                       data-testid="proinv-service-end" />
              </label>
            </div>
            <p className="text-[11px] text-ink-muted mt-2">{t('inv_service_help')}</p>
            {periodInvalid && (
              <p className="text-xs text-red-warn mt-1" role="alert">{t('inv_service_period_invalid')}</p>
            )}
          </div>
        )}

        {/* ── Step 2: terms, then draft ─────────────────────────────── */}
        {!invoice ? (
          <>
            <div className="card-lg mb-4">
              <label htmlFor="proinv-terms"
                     className="block text-[10px] uppercase tracking-wider font-bold text-ink-muted mb-1">
                {t('proinv_terms_days')}
              </label>
              <input id="proinv-terms" type="number" min="0" max="180"
                     className="input w-full sm:w-40" value={terms}
                     onChange={(e) => setTerms(e.target.value)} />
              <label htmlFor="proinv-note"
                     className="block text-[10px] uppercase tracking-wider font-bold text-ink-muted mb-1 mt-3">
                {t('notes')}
              </label>
              <textarea id="proinv-note" rows={2} className="input w-full"
                        value={note} onChange={(e) => setNote(e.target.value)} />
            </div>
            <button
              onClick={createDraft}
              disabled={busy === 'draft' || !payload().length || periodInvalid}
              className="btn-primary w-full"
              data-testid="proinv-create-draft"
            >
              {busy === 'draft'
                ? <Loader2 size={16} className="animate-spin" />
                : <><FileText size={16} /> {t('proinv_create_draft')}</>}
            </button>
          </>
        ) : (
          <>
            {/* A draft has no number and no legal effect. Say so, because the
                difference decides whether the customer can be sent it. */}
            <div className="card-lg mb-4 border-amber/40 bg-amber/5 flex items-start gap-3"
                 data-testid="proinv-draft-notice">
              <AlertCircle size={16} className="text-amber-deep mt-0.5 flex-shrink-0" />
              <div>
                <p className="text-sm font-semibold text-ink">{t('proinv_draft_title')}</p>
                <p className="text-xs text-ink-muted mt-0.5">{t('proinv_draft_help')}</p>
              </div>
            </div>
            {/* What the server would refuse over, said before the click.
                Issuing used to succeed with no UID, no recipient and no
                Leistungsdatum, and an issued invoice cannot be corrected. */}
            {readiness && readiness.blocked && (
              <div className="card-lg mb-4 border-red-warn/40 flex items-start gap-3" data-testid="proinv-blocked">
                <AlertCircle size={16} className="text-red-warn mt-0.5 flex-shrink-0" />
                <p className="text-sm text-ink">
                  {t('inv_blocked_site_abroad', { site: readiness.site_country || '?', home: country })}
                </p>
              </div>
            )}
            {readiness && readiness.missing.length > 0 && (
              <div className="card-lg mb-4 border-red-warn/40" data-testid="proinv-missing">
                <p className="text-sm font-semibold text-ink">{t('inv_missing_title')}</p>
                <ul className="mt-2 space-y-1 text-sm text-ink list-disc pl-5">
                  {readiness.missing.map((m) => {
                    const key = `inv_missing_${m.code}`;
                    const label = t(key) === key ? (lang === 'de' ? m.de : m.en) : t(key);
                    return (
                      <li key={m.code} data-testid={`proinv-missing-${m.code}`}>
                        {label}
                        {SUPPLIER_CODES.includes(m.code) && (
                          <> · <Link to="/settings?tab=invoice_details" className="underline text-teal">{t('inv_fix_in_settings')}</Link></>
                        )}
                        {CUSTOMER_CODES.includes(m.code) && job?.customer_id && (
                          <> · <Link to={`/customers/${job.customer_id}`} className="underline text-teal">{t('inv_fix_customer')}</Link></>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </div>
            )}
            <button
              onClick={issue}
              disabled={busy === 'issue' || periodInvalid || (readiness && !readiness.ready)}
              className="btn-primary w-full"
              data-testid="proinv-issue"
            >
              {busy === 'issue'
                ? <Loader2 size={16} className="animate-spin" />
                : <><Lock size={16} /> {t('proinv_issue')}</>}
            </button>
            <p className="text-[11px] text-ink-muted text-center mt-2 inline-flex items-center gap-1 w-full justify-center">
              <CheckCircle2 size={11} /> {t('proinv_issue_help')}
            </p>
          </>
        )}
      </div>
    </div>
  );
}
