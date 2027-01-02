import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import api, { formatError } from '../../api/client';
import LoadError from '../../components/LoadError';
import useUnsavedGuard from '../../hooks/useUnsavedGuard';
import useBusy from '../../hooks/useBusy';
import { showError, focusFirstError } from '../../utils/showError';
import { lineGap, termsOf } from './rechnungen/rechnungenLogic';
import NumberField from '../../components/NumberField';
import CashRegisterNotice from '../../components/pro/CashRegisterNotice';
import { isValidIban, lookupBankFromIban } from '../../utils/ibanBicLookup';
import { useLang } from '../../contexts/LangContext';
import useIsBoss from '../../hooks/useIsBoss';
import { fmtEur, fmtDate, fmtNum } from '../../utils/money';
import { jobWorth } from '../../utils/jobWorth';
import { UnitField } from './angebote/LineFields';
import { toast } from 'sonner';
import './rechnungen/rechnungen.css';
import {
  Plus, Trash2, Loader2, AlertCircle, ChevronLeft, CheckCircle2,
  FileText, Lock, Save, CalendarDays, Eye,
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
 *
 * **It resumes the draft that exists.** "Weiter bearbeiten" landed here and
 * drew up a fresh draft every time, so a job collected duplicates and the one
 * the pro had been working on was never the one on screen. A job's open draft
 * is now loaded, stays editable, and can be saved, issued or deleted.
 *
 * Three kinds of invoice come through here, chosen by `?type=`:
 *   - `standard` — the whole job;
 *   - `abschlag` — a share of the contract, by percentage or amount, drawn up
 *     by the server across the contract's VAT rates;
 *   - `schluss`  — the whole job again, minus every Abschlag, each with its
 *     own net and VAT. The server picks it by itself when Abschläge exist.
 * `?skip=` and `?mat=` carry what the billing step left unticked or added, so
 * the parts the pro chose there are the parts that end up on the invoice.
 *
 * **A draft with no job comes through here too**, as `/invoices/:id/edit`.
 * "Neue externe Rechnung" on Meine Rechnungen creates one, and it used to
 * have no screen at all: its only action was an "Ausstellen" button that
 * posted an empty body, and issue() refuses an invoice with no
 * Leistungsdatum, so the draft could only ever be deleted. It now gets the
 * same lines, VAT choice, dates, readiness list and confirmation as any other.
 *
 * **Issuing asks first.** The number is allocated and the document frozen,
 * so the button opens a summary — recipient, Leistungsdatum, net, VAT, gross,
 * due date — with a PDF preview of the draft, and only "verbindlich
 * ausstellen" there issues it.
 *
 * **A job that already has its invoice shows that invoice.** Going back to
 * this screen after issuing opened an empty "Neue Kundenrechnung", and a
 * second invoice for the same visit was issued without a word. Now the
 * issued one is shown with "Rechnung ansehen"; a further invoice is a
 * deliberate choice ("Zusätzliche Rechnung trotzdem ausstellen"), and the
 * server refuses it (409 job_already_invoiced) unless that choice is sent as
 * `confirm_additional`. A draft carrying only Nachträge approved after the
 * final invoice is the normal way to bill them and needs no confirmation.
 *
 * **No bank account, no silent invoice.** The PDF prints the IBAN and the
 * GiroCode frozen at issue; without an account the customer has no way to
 * pay and the issued document can never be given one. The confirmation asks
 * for the IBAN right here, or for an explicit "ohne Bankverbindung".
 */

const KINDS = ['labor', 'material', 'travel', 'other'];
const TYPES = ['standard', 'abschlag', 'schluss'];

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

/** A server line, in the shape this screen edits. */
const editable = (l, i) => ({
  key: l.id || `p${i}`,
  description: l.description || '',
  /* The server keeps three places; 38 × 1,08 came as 41,040000000000006. */
  qty: Math.round(Number(l.qty ?? 1) * 1000) / 1000,
  unit: l.unit || 'Stk',
  unit_price: Number(l.unit_price ?? 0),
  kind: l.kind || 'labor',
  /* Kept from the quote / Nachtrag. Mapping only the five editable fields
     dropped them here, before the payload ever saw them: a 15 % line
     discount and a 10 % material rate came back as full price at 20 %, and
     the quote link was gone. */
  discount_pct: Number(l.discount_pct ?? 0),
  tax_treatment: l.tax_treatment || undefined,
  vat_rate: l.vat_rate ?? undefined,
  source_quote_line_id: l.source_quote_line_id || undefined,
  source_change_order_id: l.source_change_order_id || undefined,
});

export default function ProInvoiceEditorPage() {
  const boss = useIsBoss();
  const { t, lang } = useLang();
  const navigate = useNavigate();
  /* One of the two: a job's invoice, or a draft that has no job. */
  const { jobId, invoiceId } = useParams();
  const [search] = useSearchParams();
  const wantedType = TYPES.includes(search.get('type')) ? search.get('type') : null;
  const wantedId = search.get('invoice');
  /* What the billing step left out ("contract", "co-<id>") and the material
     overrun it ticked, as a net amount. */
  const skip = useMemo(() => new Set((search.get('skip') || '').split(',').filter(Boolean)),
    [search]);
  const matNet = Number(search.get('mat')) || 0;

  const [job, setJob] = useState(null);
  const [lines, setLines] = useState([]);
  const [invoice, setInvoice] = useState(null);   // the draft, once there is one
  const [dirty, setDirty] = useState(false);      // draft lines edited since the last save
  const [headDirty, setHeadDirty] = useState(false);  // dates, terms or note not saved yet
  const [checked, setChecked] = useState(false);  // a save was refused: mark what is missing
  const [terms, setTerms] = useState(14);
  const [note, setNote] = useState('');
  const [docDisc, setDocDisc] = useState(0);      // the accepted quote's document discount
  const [jobInvoices, setJobInvoices] = useState([]);
  const [abMode, setAbMode] = useState('percent');
  const [abValue, setAbValue] = useState(null);
  /* Wave E P02 (calc_tool-12): the accepted quote's Zahlungsplan, so an
     instalment is drawn up under its name and share with one tap. */
  const [plan, setPlan] = useState([]);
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
  const [loadError, setLoadError] = useState(null);
  const [, once] = useBusy();
  const leave = useUnsavedGuard(dirty || headDirty);
  /* The card at the top is off the screen when the thumb is at the issue
     button, so every error is also said where it is seen. */
  const fail = (e, fallback) => setError(showError(e, fallback));
  /** A change to the header fields; saved when the field is left. */
  const headEdits = useRef(0);
  const head = (set) => (e) => { headEdits.current += 1; set(e.target.value); setHeadDirty(true); };
  /* The summary shown between "Ausstellen" and the real issue. */
  const [confirming, setConfirming] = useState(false);
  /* The pro chose to bill a job again that already has its invoice. */
  const [additional, setAdditional] = useState(false);
  /* The server's 409 job_already_invoiced, if issuing ran into it. */
  const [conflict, setConflict] = useState(null);
  /* The IBAN asked for in the confirmation when the profile has none. */
  const [bankForm, setBankForm] = useState({ holder: '', iban: '' });
  const [bankBusy, setBankBusy] = useState(false);
  const [bankMsg, setBankMsg] = useState('');
  const [noBankOk, setNoBankOk] = useState(false);

  /* With an Abschlag issued and no final invoice yet, the invoice for the job
     is the Schlussrechnung, as the server makes it (_invoice_type_for). */
  const standing = jobInvoices.filter((i) => i.status !== 'draft' && !i.cancelled_at);
  const isFinal = standing.some((i) => i.type === 'abschlag')
    && !standing.some((i) => i.type === 'standard' || i.type === 'schluss');
  const type = invoice?.type
    || (isFinal && wantedType !== 'abschlag' ? 'schluss' : wantedType || 'standard');

  /** The server's answer as the new state. `keepHead`: only the lines were
   *  saved, so dates still in the fields are not put back to the old ones. */
  const adopt = (inv, keepHead = false) => {
    setInvoice(inv);
    setLines((inv.lines || []).map(editable));
    setDirty(false);
    setChecked(false);
    if (inv.status === 'draft' && !keepHead) {
      setServiceStart(inv.service_date_start || '');
      setServiceEnd(inv.service_date_end || '');
      if (inv.note != null) setNote(inv.note || '');
    }
  };

  /** A draft with no job: the invoice, its customer and the pro. A draft that
   *  does belong to a job is sent to that job's editor, which knows its
   *  contract, Abschläge and Nachträge. */
  const loadJobless = async () => {
    const [{ data: inv }, { data: p }] = await Promise.all([
      api.get(`/api/invoices/${invoiceId}`),
      api.get('/api/profile/pro'),
    ]);
    if (inv.job_id) {
      navigate(`/jobs/${inv.job_id}/invoice?invoice=${inv.id}`, { replace: true });
      return;
    }
    if (inv.status !== 'draft') {
      navigate(`/my-invoices?q=${encodeURIComponent(inv.invoice_number || '')}`, { replace: true });
      return;
    }
    setPro(p);
    if (inv.customer_id) {
      const { data: c } = await api.get(`/api/customers/${inv.customer_id}`);
      setCustomer(parseCustomer(c?.customer || c));
    }
    adopt(inv);
    setTerms(inv.payment_terms_days ?? 14);
    loadReadiness(inv.id);
  };

  const loadAll = async () => {
      setLoading(true); setLoadError(null); setError('');
      if (!jobId) {
        try { await loadJobless(); } catch (e) { setLoadError(e); } finally { setLoading(false); }
        return;
      }
      let known = false;
      try {
        const [{ data: j }, { data: list }, { data: p }] = await Promise.all([
          api.get(`/api/jobs/${jobId}`),
          api.get(`/api/invoices?job_id=${jobId}&per_page=200`),
          api.get('/api/profile/pro'),
        ]);
        const jj = j?.job || j;
        const cust = parseCustomer(jj.customer);
        known = true;
        setJob(jj);
        setPro(p);
        setCustomer(cust);
        // Prefilled from the work dates only. The lead date is when the
        // customer called, not when the work was done.
        const workStart = dayOf(jj.started_at || jj.scheduled_start);
        const workEnd = dayOf(jj.completed_at || jj.scheduled_end);
        setServiceStart(workStart);
        setServiceEnd(workEnd && workEnd !== workStart ? workEnd : '');
        const all = list?.invoices || [];
        setJobInvoices(all);
        /* The open draft, if there is one: the one asked for by id, else one
           of the type asked for, else any. A Schlussrechnung asked for may
           still be sitting as a plain draft from before the Abschläge. */
        const drafts = all.filter((i) => i.status === 'draft');
        const draft = wantedId ? drafts.find((d) => d.id === wantedId)
          : wantedType ? (drafts.find((d) => d.type === wantedType)
            || (wantedType !== 'abschlag' && drafts.find((d) => d.type !== 'abschlag')))
            : drafts[0];
        if (draft) {
          const { data: full } = await api.get(`/api/invoices/${draft.id}`);
          adopt(full);
          setTerms(full.payment_terms_days ?? 14);
          loadReadiness(full.id);
          return;
        }
        if (wantedType === 'abschlag') return;
        const { data: pv } = await api.get(`/api/jobs/${jobId}/invoice-preview`);
        setDocDisc(Number(pv.discount_pct) || 0);
        const picked = (pv.lines || []).filter((l) => (l.source_change_order_id
          ? !skip.has(`co-${l.source_change_order_id}`)
          : !skip.has('contract')));
        // Reverse charge is not optional where it applies, so it starts on
        // for every standard-rated line when the customer is a Bauleister.
        const rcOn = rcPossible(p, cust) && cust?.is_bauleister;
        const rows = picked.map(editable).map((l) => ({
          ...l,
          inherited: true,
          ...(rcOn && (!l.tax_treatment || l.tax_treatment === 'standard')
            ? { tax_treatment: RC, vat_rate: undefined } : {}),
        }));
        if (matNet > 0) {
          rows.push({
            key: 'mat', description: t('job_bill_material'), qty: 1, unit: 'psch',
            unit_price: cents(matNet), kind: 'material', discount_pct: 0,
          });
        }
        setLines(rows);
      } catch (e) {
        /* Only an answer about this job ("nichts zu verrechnen") leaves the
           form open. Without one the empty form would read as a job with no
           positions, and a second draft could be made beside the first. */
        const st = e?.response?.status;
        if (known && st >= 400 && st < 500) setError(formatError(e));
        else setLoadError(e);
      } finally { setLoading(false); }
  };
  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [jobId, invoiceId]);

  /* Net only before the draft exists or while it has unsaved edits. The VAT
     depends on the treatment the server resolves per line — country,
     customer type, Bauleistung — and guessing it here would put a number on
     the screen that the issued invoice then contradicts.

     The document discount is applied the way issue() applies it: per line,
     each rounded to the cent. Showing the plain sum of the lines as the net
     had this screen say € 610,00 for a quote with 10 % off, and the invoice it
     created came to € 549,00. Line discounts come first, as on the PDF. */
  const disc = invoice ? Number(invoice.discount_pct) || 0 : docDisc;
  const keep = 1 - disc / 100;

  const totals = useMemo(() => {
    if (!invoice || dirty) {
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
    // A draft's net_total/gross_total are still zero in the database (issue()
    // computes them), but its per-line figures are real generated columns.
    const net = ls.reduce((a, l) => a + cents(Number(l.net_amount || 0) * keep), 0);
    const vat = ls.reduce((a, l) => a + cents(Number(l.vat_amount || 0) * keep), 0);
    return { subtotal, net, gross: cents(net + vat) };
  }, [invoice, dirty, lines, keep]);

  /* What a Schlussrechnung will take off, as the server would at issue. */
  const prior = invoice?.type === 'schluss' ? (invoice.prior_abschlaege || []) : [];
  const priorGross = prior.reduce((a, p) => a + Number(p.gross || 0), 0);

  /* For the Abschlag form: the contract with its approved Nachträge, gross,
     as the job page shows it, and what Abschläge have already asked for. */
  const contract = Number(job?.contract_amount) > 0 ? jobWorth(job) : 0;
  const withChanges = Number(job?.changes_gross) > 0;
  const abschlaegeSoFar = jobInvoices
    .filter((i) => i.type === 'abschlag' && i.status !== 'draft' && !i.cancelled_at)
    .reduce((a, i) => a + Number(i.gross_total || 0), 0);
  /* Without a contract sum there is nothing to take a percentage of, and the
     server refuses one: the form shows only "Betrag", so it must send one. */
  const mode = contract > 0 ? abMode : 'amount';
  const abGross = abValue == null ? 0
    : mode === 'percent' ? cents(contract * abValue / 100) : abValue;

  /* Any change after the summary was shown makes it stale. */
  useEffect(() => { setConfirming(false); }, [dirty, serviceStart, serviceEnd, terms, note]);
  /* It opens below the fold on a phone; bring it to where the thumb is. */
  useEffect(() => {
    if (confirming) document.getElementById('proinv-confirm-title')?.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }, [confirming]);

  const setLine = (i, key, val) => {
    setLines((arr) => arr.map((l, ix) => (ix === i ? { ...l, [key]: val } : l)));
    setDirty(true);
  };
  const addLine = () => {
    setLines((arr) => [...arr, {
      key: `n${arr.length}${Date.now()}`, description: '', qty: 1,
      unit: 'Stk', unit_price: null, kind: 'labor',
    }]);
    setDirty(true);
  };
  const removeLine = (i) => {
    setLines((arr) => arr.filter((_, ix) => ix !== i));
    setDirty(true);
  };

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
  const setTreatment = (i, value) => {
    setLines((arr) => arr.map((l, ix) => (ix === i
      ? { ...l, tax_treatment: value, vat_rate: undefined } : l)));
    setDirty(true);
  };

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
      setDirty(true);
    } catch (e) {
      fail(e);
    } finally { setSavingBau(false); }
  };

  /* Everything the line carries, not only the fields this screen edits.
     A PUT replaces the whole set, so any field left out of the payload was
     silently reset to its default: adding one line to an invoice inherited
     from an accepted quote wiped every per-line discount (a 15% line went
     back to full price), re-taxed the 10% material positions at 20%, and
     dropped every `source_quote_line_id`, which is the audit link back to
     the offer the customer signed. */
  const gaps = lines.map(lineGap);
  const payload = () => lines
    .filter((_, i) => gaps[i] !== 'blank')
    .map((l, i) => {
      const out = {
        position: i + 1,
        description: l.description.trim(),
        qty: Number(l.qty),
        unit: l.unit || 'Stk',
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

  /** A line with a price and no text is in the total on screen; leaving it
   *  out of the payload took that money off the invoice without a word. */
  const linesOk = () => {
    setChecked(true);
    if (!gaps.some((g) => g && g !== 'blank')) return true;
    setError(showError(t('myinv_err_lines')));
    focusFirstError();
    return false;
  };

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
    const edits = headEdits.current;
    const { data } = await api.patch(`/api/invoices/${id}`, {
      service_date_start: serviceStart || null,
      service_date_end: serviceEnd || null,
      payment_terms_days: termsOf(terms),
      note: note.trim() || null,
    });
    // A field changed while this was on its way is not saved yet.
    if (headEdits.current === edits) setHeadDirty(false);
    return data;
  };

  const saveDates = async () => {
    if (!invoice || invoice.status !== 'draft' || periodInvalid || !headDirty) return;
    // At once: the same tap that leaves the field may leave the page, and
    // the question would be about something already on its way.
    setHeadDirty(false);
    try {
      setInvoice(await saveHeader(invoice.id));
      await loadReadiness(invoice.id);
    } catch (e) {
      setHeadDirty(true);
      fail(e);
    }
  };

  /** Create the draft, inheriting from the accepted quote where there is one.
   *  A job with no quote gets an empty draft from the server, and the lines
   *  typed here are put on it. */
  const createDraft = () => once(async () => {
    if (!linesOk()) return;
    setBusy('draft'); setError('');
    try {
      const { data } = await api.post(
        `/api/jobs/${jobId}/draft-invoice?invoice_type=${type === 'schluss' ? 'schluss' : 'standard'}`);
      /* Only replace the positions when the pro actually changed them —
         otherwise the server's inherited lines, which carry tax_treatment and
         source_quote_line_id, would be thrown away and rebuilt without them.

         Compared by value: an inherited line keeps `inherited: true` however
         much it is edited, and changing a unit price from 1000 to 500 once
         left the invoice billing the original figure while the screen said
         € 500,00. */
      const before = new Map((data.lines || []).map((l) => [String(l.position), l]));
      const same = (a, b) => b
        && String(a.description || '').trim() === String(b.description || '').trim()
        // Within rounding: the server stores numeric columns, the preview
        // sends floats (qty × Verschnitt), and 11.000000000000002 is not an edit.
        && Math.abs(Number(a.qty) - Number(b.qty)) < 0.0005
        && Math.abs(Number(a.unit_price) - Number(b.unit_price)) < 0.005
        && (a.unit || 'Stk') === (b.unit || 'Stk')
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
          await api.put(`/api/invoices/${data.id}/lines`, { lines: mine });
        inv = replaced;
      }
      // The note, terms and dates were collected here and never sent. A
      // failure here leaves the draft in place (it exists now), so it is
      // reported rather than retried by creating a second one.
      try {
        inv = { ...inv, ...(await saveHeader(inv.id)) };
      } catch (e) {
        fail(e);
      }
      adopt(inv);
      await loadReadiness(inv.id);
    } catch (e) {
      fail(e, t('proinv_draft_failed'));
    } finally { setBusy(''); }
  });

  useEffect(() => {
    if (!jobId || type !== 'abschlag') return undefined;
    let live = true;
    api.get(`/api/jobs/${jobId}/payment-plan`)
      .then(({ data }) => { if (live) setPlan(data?.steps || []); })
      .catch(() => {});
    return () => { live = false; };
  }, [jobId, type]);

  /** An Abschlag is drawn up by the server from the contract, split across
   *  its VAT rates — the browser only says how much. */
  const createAbschlag = (step = null) => once(async () => {
    if (step == null && (!abValue || abValue <= 0)) return;
    setBusy('draft'); setError('');
    try {
      const { data } = await api.post(`/api/jobs/${jobId}/abschlag-invoice`,
        step != null ? { plan_step: step }
          : mode === 'percent' ? { percent: abValue } : { amount_gross: abValue });
      adopt(data);
      await loadReadiness(data.id);
    } catch (e) {
      fail(e, t('proinv_draft_failed'));
    } finally { setBusy(''); }
  });

  const saveLines = async () => {
    const { data } = await api.put(`/api/invoices/${invoice.id}/lines`, { lines: payload() });
    adopt(data, true);
    return data;
  };

  const save = () => once(async () => {
    if (!linesOk()) return;
    setBusy('save'); setError('');
    try {
      let d = invoice;
      if (dirty) d = await saveLines();
      if (!periodInvalid) setInvoice(await saveHeader(invoice.id));
      toast.success(t('proinv_saved'));
      loadReadiness(d.id);
    } catch (e) {
      fail(e, t('proinv_draft_failed'));
    } finally { setBusy(''); }
  });

  /** Step one of issuing: save what is on screen, then show what would be
   *  issued. The figures in the summary are the server's, from the saved
   *  lines, so they are the ones the PDF will carry. */
  const askIssue = () => once(async () => {
    if (!linesOk()) return;
    setBusy('issue'); setError('');
    try {
      if (dirty) await saveLines();
      setInvoice(await saveHeader(invoice.id));
      const { data } = await api.get(`/api/invoices/${invoice.id}/readiness`);
      setReadiness(data);
      if (data.ready) setConfirming(true);
      else {
        setTimeout(() => document.getElementById('proinv-missing')
          ?.scrollIntoView({ block: 'center', behavior: 'smooth' }), 50);
      }
    } catch (e) {
      fail(e, t('proinv_issue_failed'));
    } finally { setBusy(''); }
  });

  /** An invoice as PDF: the draft as the customer would get it, or one
   *  already issued on this job (served as archived). */
  const openPdf = async (id) => {
    const win = window.open('', '_blank');
    try {
      const r = await api.get(`/api/invoices/${id}/pdf`, { responseType: 'blob' });
      const url = URL.createObjectURL(new Blob([r.data], { type: 'application/pdf' }));
      if (win) win.location.href = url; else window.open(url, '_blank');
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (e) {
      if (win) win.close();
      fail(e);
    }
  };

  const previewPdf = () => openPdf(invoice.id);

  /** Save the account typed into the confirmation to the profile, so this
   *  invoice — and every later one — prints it with a GiroCode. */
  const saveBank = async () => {
    const iban = bankForm.iban.replace(/\s/g, '').toUpperCase();
    if (!isValidIban(iban)) { setBankMsg(t('proinv_bank_invalid')); return; }
    setBankBusy(true); setBankMsg('');
    try {
      const body = { bank_iban: iban };
      const holder = bankForm.holder.trim() || pro?.business_name || '';
      if (holder) body.bank_account_holder = holder;
      const match = lookupBankFromIban(iban);
      if (match?.bic && !pro?.bank_bic) body.bank_bic = match.bic;
      if (match?.name && !pro?.bank_name) body.bank_name = match.name;
      await api.patch('/api/profile/pro', body);
      setPro((p) => ({ ...(p || {}), ...body }));
      toast.success(t('proinv_bank_saved'));
      await loadReadiness(invoice.id);
    } catch (e) {
      setBankMsg(formatError(e));
    } finally { setBankBusy(false); }
  };

  /** Freeze it. The number is allocated here and the lines become immutable.
   *  Unsaved edits are saved first — issuing what was on screen, not what
   *  was last stored. */
  const issue = () => once(async () => {
    setBusy('issue'); setError('');
    try {
      if (dirty) await saveLines();
      const { data } = await api.post(`/api/invoices/${invoice.id}/issue`, {
        payment_terms_days: termsOf(terms),
        service_date_start: serviceStart || null,
        service_date_end: serviceEnd || null,
        /* Only after the summary said which invoice this one would sit
           beside, and the pro pressed the button that says so. */
        ...(dup ? { confirm_additional: true } : {}),
      });
      leave();
      navigate(`/my-invoices?new=${data.id}`);
    } catch (e) {
      const d = e?.response?.data?.detail;
      if (e?.response?.status === 409 && d?.code === 'job_already_invoiced') {
        /* Issued from elsewhere meanwhile: show it and ask again. */
        setConflict(d);
        setBusy('');
        return;
      }
      fail(e, t('proinv_issue_failed'));
      /* No connection or a server fault: the summary stays, "Verbindlich
         ausstellen" can be tapped again. A refusal names what is missing, so
         the list beside the button is refreshed and shown instead. */
      const st = e?.response?.status;
      if (st >= 400 && st < 500) { setConfirming(false); loadReadiness(invoice.id); }
    } finally { setBusy(''); }
  });

  const remove = () => once(async () => {
    if (!window.confirm(t('proinv_delete_confirm'))) return;
    setBusy('delete'); setError('');
    try {
      await api.delete(`/api/invoices/${invoice.id}`);
      toast.success(t('proinv_deleted'));
      leave();
      if (jobId) navigate(-1); else navigate('/my-invoices');
    } catch (e) {
      fail(e);
    } finally { setBusy(''); }
  });

  if (loading) return (
    <div className="min-h-screen bg-cream flex items-center justify-center">
      <Loader2 size={28} className="text-teal animate-spin" />
    </div>
  );

  if (loadError || (!jobId && !invoice)) return (
    <div className="min-h-screen bg-cream pb-24 rsr-ed">
      <div className="px-4 md:px-6 xl:px-8 py-5 lg:py-6 max-w-3xl mx-auto">
        <Link to="/my-invoices" className="tap-44 inline-flex items-center gap-1.5 text-[13px] font-semibold text-teal mb-3"><ChevronLeft size={16} /> {t('side_invoices')}</Link>
        <LoadError error={loadError} title={jobId ? t('proinv_load_failed') : t('rsr_akte_failed')} onRetry={loadAll} />
      </div>
    </div>
  );

  /* The invoices that already bill this job in full. */
  const issuedFinal = jobInvoices.filter((i) => i.status !== 'draft' && i.status !== 'cancelled'
    && !i.cancelled_at && (i.type === 'standard' || i.type === 'schluss'));
  /* Nachträge approved after the final invoice are billed on their own. */
  const onlyNachtraege = lines.length > 0 && lines.every((l) => l.source_change_order_id);
  const showExisting = !!jobId && !invoice && issuedFinal.length > 0 && !additional
    && !onlyNachtraege && type !== 'abschlag';
  /* The invoice this draft would duplicate, as readiness or a 409 said. */
  const dup = conflict || readiness?.already_invoiced || null;
  const bankMissing = !!(readiness?.warnings || []).some((w) => w.code === 'supplier_bank');
  /* Settings sends the pro back here once the missing field is filled in. */
  const here = invoice
    ? (jobId ? `/jobs/${jobId}/invoice?invoice=${invoice.id}` : `/invoices/${invoice.id}/edit`)
    : '';
  const settingsLink = `/settings?tab=invoice_details${here ? `&return=${encodeURIComponent(here)}` : ''}`;

  /* What stands in the way, beside the issue button. With the dates the wrong
     way round the server has none yet and would say "fehlt: Leistungsdatum"
     about a field that is filled in. */
  const missing = [
    ...(periodInvalid ? [{ code: 'period' }] : []),
    ...(readiness?.missing || []).filter((m) => !(periodInvalid && m.code === 'service_date')),
  ];
  const abschlagForm = type === 'abschlag' && !invoice;
  const title = type === 'abschlag' ? t('proinv_title_abschlag')
    : type === 'schluss' ? t('proinv_title_schluss')
      : !jobId ? t('proinv_title_external') : t('proinv_create_title');
  /* Where the customer's missing fields are fixed. */
  const customerId = invoice?.customer_id || job?.customer_id;
  const custName = customer?.company_name || customer?.name || '';
  const fmtDay = (d) => (d ? fmtDate(d) : '—');

  /* The job is billed already: show what was issued, not an empty form. */
  if (showExisting) return (
    <div className="min-h-screen bg-cream pb-24 rsr-ed">
      <div className="px-4 md:px-6 xl:px-8 py-5 lg:py-6 max-w-3xl mx-auto">
        <nav className="flex items-center gap-1.5 text-[13px] leading-[18px] mb-1.5" data-testid="proinv-crumb">
          <button onClick={() => navigate(-1)} className="tap-44 inline-flex items-center gap-1 font-semibold text-teal hover:underline">
            <ChevronLeft size={16} /> {t('btn_back')}
          </button>
          <span className="text-ink-muted" aria-hidden="true">·</span>
          <Link to="/my-invoices" className="tap-44 font-semibold text-teal hover:underline">{t('side_invoices')}</Link>
        </nav>
        <div className="mb-5">
          <h1 className="font-headings font-bold text-[26px] lg:text-[28px] leading-[34px] text-ink" data-testid="proinv-title">
            {t('proinv_already_title')}
          </h1>
          <p className="text-ink-muted text-[14px] mt-1">{`${job?.title || ''} · ${job?.job_number || ''}`}</p>
        </div>
        {error && (
          <div className="card-lg mb-4 flex items-start gap-3 border-red-warn/40" data-testid="proinv-error-card">
            <AlertCircle size={18} className="text-red-warn mt-0.5 flex-shrink-0" />
            <p className="text-sm text-ink">{error}</p>
          </div>
        )}
        <div className="card-lg mb-4" data-testid="proinv-already">
          <ul className="space-y-3">
            {issuedFinal.map((i) => (
              <li key={i.id} className="flex flex-wrap items-center justify-between gap-2"
                  data-testid={`proinv-already-${i.id}`}>
                <span className="text-sm text-ink">
                  <span className="font-mono font-semibold">{i.invoice_number}</span>
                  {' · '}{fmtDay(i.issue_date)}{' · '}{fmtEur(i.gross_total)}
                </span>
                <span className="flex gap-2">
                  <button type="button" onClick={() => openPdf(i.id)} className="btn-ghost text-xs"
                          data-testid={`proinv-already-pdf-${i.id}`}>
                    <Eye size={12} /> {t('proinv_already_pdf')}
                  </button>
                  <Link to={`/my-invoices?q=${encodeURIComponent(i.invoice_number || '')}`}
                        className="btn-secondary text-xs" data-testid={`proinv-already-view-${i.id}`}>
                    <FileText size={12} /> {t('proinv_already_view')}
                  </Link>
                </span>
              </li>
            ))}
          </ul>
          <p className="text-xs text-ink-muted mt-4">{t('proinv_already_help')}</p>
        </div>
        <button type="button" onClick={() => setAdditional(true)} className="btn-ghost text-sm"
                data-testid="proinv-additional">
          <Plus size={14} /> {t('proinv_issue_additional')}
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-cream pb-24 rsr-ed">
      <div className="px-4 md:px-6 xl:px-8 py-5 lg:py-6 max-w-3xl mx-auto">
        <nav className="flex items-center gap-1.5 text-[13px] leading-[18px] mb-1.5" data-testid="proinv-crumb">
          <button onClick={() => navigate(-1)} className="tap-44 inline-flex items-center gap-1 font-semibold text-teal hover:underline">
            <ChevronLeft size={16} /> {t('btn_back')}
          </button>
          <span className="text-ink-muted" aria-hidden="true">·</span>
          <Link to="/my-invoices" className="tap-44 font-semibold text-teal hover:underline">{t('side_invoices')}</Link>
        </nav>
        <div className="mb-5">
          {invoice?.status === 'draft' && (
            <span className="inline-flex items-center h-[22px] px-2 rounded-md text-[12px] font-semibold text-ink-muted mb-2"
                  style={{ boxShadow: 'inset 0 0 0 1px #9c8866' }}>{t('myinv_status_draft')}</span>
          )}
          <h1 className="font-headings font-bold text-[26px] lg:text-[28px] leading-[34px] text-ink" data-testid="proinv-title">
            {title}
          </h1>
          <p className="text-ink-muted text-[14px] mt-1">
            {jobId ? `${job?.title || ''} · ${job?.job_number || ''}` : t('proinv_external_sub')}
          </p>
        </div>

        {error && (
          <div className="card-lg mb-4 flex items-start gap-3 border-red-warn/40"
               data-testid="proinv-error-card">
            <AlertCircle size={18} className="text-red-warn mt-0.5 flex-shrink-0" />
            <p className="text-sm text-ink">{error}</p>
          </div>
        )}

        {/* Beside an invoice that already bills this job: say which. */}
        {jobId && issuedFinal.length > 0 && (!invoice || invoice.status === 'draft') && (
          <div className="card-lg mb-4 border-amber/40 bg-amber/5 flex items-start gap-3"
               data-testid="proinv-beside">
            <AlertCircle size={16} className="text-amber-deep mt-0.5 flex-shrink-0" />
            <p className="text-sm text-ink">
              {t(onlyNachtraege ? 'proinv_already_nachtrag' : 'proinv_already_beside',
                { n: issuedFinal.map((i) => i.invoice_number).join(', ') })}
            </p>
          </div>
        )}

        {/* ── Recipient: who the invoice is addressed to ─────────────── */}
        {customer && (
          <div className="card-lg mb-4" data-testid="proinv-customer">
            <p className="text-xs uppercase tracking-wider font-bold text-ink-muted mb-1">
              {t('inv_recipient')}
            </p>
            <p className="text-sm text-ink font-semibold">{customer.company_name || customer.name}</p>
            <p className="text-xs text-ink-muted">
              {[customer.address, [customer.postal_code, customer.city].filter(Boolean).join(' '), customer.country]
                .filter(Boolean).join(' · ')}
              {customer.vat_id ? ` · ${customer.vat_id}` : ''}
            </p>
            {pro?.is_kleinunternehmer && (
              <p className="text-xs text-ink-muted mt-2">{t('inv_vat_kleinunternehmer')}</p>
            )}
            {!invoice && rcPossible(pro, customer) && (
              <label className="flex items-start gap-2 mt-3 text-sm text-ink cursor-pointer">
                <input type="checkbox" className="mt-1" checked={!!customer.is_bauleister}
                       disabled={savingBau}
                       onChange={(e) => toggleBauleister(e.target.checked)}
                       data-testid="proinv-bauleister" />
                <span>
                  {t('inv_bauleister_label')}
                  <span className="block text-xs text-ink-muted">
                    {t(country === 'DE' ? 'inv_bauleister_help_de' : 'inv_bauleister_help_at')}
                  </span>
                </span>
              </label>
            )}
          </div>
        )}

        {/* ── Abschlag: how much of the contract ───────────────────── */}
        {abschlagForm && (
          <div className="card-lg mb-4" data-testid="proinv-abschlag-form">
            <p className="text-sm text-ink-muted mb-3">{t('proinv_abschlag_help')}</p>
            {contract > 0 ? (
              <p className="text-sm text-ink mb-3" data-testid="proinv-abschlag-contract">
                {t(withChanges ? 'proinv_abschlag_contract_co' : 'proinv_abschlag_contract', { v: fmtEur(contract), a: fmtEur(abschlaegeSoFar) })}
              </p>
            ) : (
              <p className="text-sm text-ink mb-3">{t('proinv_abschlag_no_quote')}</p>
            )}
            {plan.some((p) => !p.final) && (
              <div className="mb-3" data-testid="proinv-abschlag-plan">
                <p className="text-xs font-bold uppercase tracking-wider text-ink-muted mb-1">
                  {t('proinv_plan_title')}
                </p>
                <ul className="space-y-1.5">
                  {plan.map((p) => (
                    <li key={p.step} className="flex items-center justify-between gap-2 text-sm">
                      <span className="min-w-0">
                        {p.label} · {fmtNum(p.pct, Number.isInteger(Number(p.pct)) ? 0 : 2)} % · {fmtEur(p.gross)}
                        <span className="block text-xs text-ink-muted">{p.due_label}</span>
                      </span>
                      {p.final ? (
                        <span className="text-xs text-ink-muted shrink-0">{t('proinv_plan_final')}</span>
                      ) : p.billed ? (
                        <span className="text-xs text-green-text shrink-0">{t('proinv_plan_billed')}</span>
                      ) : (
                        <button type="button" className="btn-secondary text-xs shrink-0"
                                disabled={busy === 'draft'}
                                onClick={() => createAbschlag(p.step)}
                                data-testid={`proinv-abschlag-plan-${p.step}`}>
                          {t('proinv_plan_draft')}
                        </button>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <div className="flex gap-2 mb-3" role="radiogroup">
              {(contract > 0 ? ['percent', 'amount'] : ['amount']).map((m) => (
                <button key={m} type="button" role="radio" aria-checked={mode === m}
                        onClick={() => { setAbMode(m); setAbValue(null); }}
                        data-testid={`proinv-abschlag-mode-${m}`}
                        className={`px-3 min-h-[44px] lg:min-h-0 py-1.5 rounded-[10px] border text-sm font-semibold
                                    ${mode === m ? 'bg-teal text-paper border-teal' : 'border-sm-border text-ink'}`}>
                  {t(m === 'percent' ? 'proinv_abschlag_percent' : 'proinv_abschlag_amount')}
                </button>
              ))}
            </div>
            <label className="text-xs text-ink-muted block">
              {t(mode === 'percent' ? 'proinv_abschlag_percent' : 'proinv_abschlag_amount')}
              <NumberField min={0} max={mode === 'percent' ? 100 : undefined}
                           className="input w-full sm:w-48 mt-0.5" value={abValue}
                           data-testid="proinv-abschlag-value"
                           onChange={(v) => setAbValue(v)} />
            </label>
            {abValue > 0 && mode === 'percent' && (
              <p className="text-sm text-ink mt-2" data-testid="proinv-abschlag-preview">
                ≈ {fmtEur(abGross)} {t('proinv_abschlag_gross')}
              </p>
            )}
          </div>
        )}

        {/* ── Step 1: the positions ─────────────────────────────────── */}
        {!abschlagForm && (
        <div className="card-lg mb-4">
          <div className="flex items-center justify-between mb-3">
            <p className="text-xs uppercase tracking-wider font-bold text-ink-muted">
              {t('proinv_lines')}
            </p>
            <button onClick={addLine} className="btn-ghost text-xs"
                    data-testid="proinv-add-line">
              <Plus size={12} /> {t('proinv_add_line')}
            </button>
          </div>

          {lines.length === 0 && (
            <p className="text-sm text-ink-muted py-3" data-testid="proinv-no-lines">
              {invoice || !job?.contract_amount ? t('proinv_empty_draft_help') : t('proinv_no_lines')}
            </p>
          )}

          <div className="space-y-3">
            {lines.map((l, i) => (
              <div key={l.key} className="space-y-2 border-b border-sm-border pb-3 last:border-0">
                <div className="flex items-center gap-2">
                  <input
                    className="input flex-1"
                    value={l.description}
                    onChange={(e) => setLine(i, 'description', e.target.value)}
                    placeholder={t('description')}
                    aria-label={t('description')}
                    aria-invalid={(checked && gaps[i] === 'desc') || undefined}
                    data-testid={`proinv-desc-${i}`}
                  />
                  <button onClick={() => removeLine(i)}
                          className="w-11 h-11 -mr-2 shrink-0 inline-flex items-center justify-center text-ink-muted hover:text-red-warn"
                          aria-label={t('remove')} title={t('remove')}>
                    <Trash2 size={16} />
                  </button>
                </div>
                {checked && gaps[i] && gaps[i] !== 'blank' && (
                  <p className="text-xs text-red-text" role="alert" data-testid={`proinv-gap-${i}`}>{t(`myinv_err_${gaps[i]}`)}</p>
                )}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                  <label className="text-xs text-ink-muted">
                    {t('qty')}
                    <NumberField min={0} className="input w-full mt-0.5"
                                 value={l.qty} data-testid={`proinv-qty-${i}`}
                                 aria-invalid={(checked && gaps[i] === 'qty') || undefined}
                                 onChange={(v) => setLine(i, 'qty', v)} />
                  </label>
                  <label className="text-xs text-ink-muted">
                    {t('unit')}
                    <UnitField className="input w-full mt-0.5" value={l.unit} t={t}
                               data-testid={`proinv-unit-${i}`}
                               onChange={(v) => setLine(i, 'unit', v)} />
                  </label>
                  <label className="text-xs text-ink-muted">
                    {t('unit_price')}
                    <NumberField money min={0} className="input w-full mt-0.5" placeholder="0,00"
                                 value={l.unit_price} data-testid={`proinv-price-${i}`}
                                 aria-invalid={(checked && gaps[i] === 'price') || undefined}
                                 onChange={(v) => setLine(i, 'unit_price', v)} />
                  </label>
                  {/* Inherited lines can carry a discount from the accepted
                      quote. Without a field it was invisible and the totals
                      looked like an arithmetic mistake. */}
                  <label className="text-xs text-ink-muted">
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
                  <label className="text-xs text-ink-muted">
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
                    <label className="text-xs text-ink-muted">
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
            <span className="text-xl font-headings font-bold text-ink" data-testid="proinv-net">
              {fmtEur(totals.net)}
            </span>
          </div>
          {totals.gross !== null && (
            <div className="flex items-center justify-between mt-1">
              <span className="text-sm text-ink-muted">{t('proinv_gross_total')}</span>
              <span className="text-xl font-headings font-bold text-ink" data-testid="proinv-gross">
                {fmtEur(totals.gross)}
              </span>
            </div>
          )}
          {/* The Abschläge this Schlussrechnung deducts. Each is taken off
              with its own net and VAT on the PDF; here the gross is enough to
              see what the customer still owes. */}
          {prior.length > 0 && totals.gross !== null && (
            <div className="mt-3 pt-3 border-t border-sm-border space-y-1 text-sm"
                 data-testid="proinv-deductions">
              <p className="text-xs uppercase tracking-wider font-bold text-ink-muted">
                {t('proinv_deduct_title')}
              </p>
              {prior.map((p) => (
                <div key={p.invoice_id} className="flex items-center justify-between text-ink-muted">
                  <span>{t('proinv_deduct_row', { n: p.invoice_number, d: fmtDate(p.issue_date) })}</span>
                  <span className="tabular-nums">−{fmtEur(p.gross)}</span>
                </div>
              ))}
              <div className="flex items-center justify-between font-bold text-ink pt-1">
                <span>{t('proinv_rest')}</span>
                <span className="tabular-nums" data-testid="proinv-rest">
                  {fmtEur(cents(totals.gross - priorGross))}
                </span>
              </div>
            </div>
          )}
          {(totals.gross === null) && (
            <p className="text-xs text-ink-muted mt-2">{t('proinv_vat_note')}</p>
          )}
          {/* The sentences the invoice will carry for its treatments, so the
              reverse-charge citation can be checked before issuing. */}
          {invoice && (invoice.legal_notes || []).length > 0 && (
            <div className="mt-3 space-y-1" data-testid="proinv-legal-notes">
              {invoice.legal_notes.map((n) => (
                <p key={n} className="text-xs italic text-ink-muted">{n}</p>
              ))}
            </div>
          )}
        </div>
        )}

        {/* ── Leistungsdatum / Leistungszeitraum ───────────────────── */}
        {(!invoice || invoice.status === 'draft') && (
          <div className="card-lg mb-4" data-testid="proinv-service-dates">
            <p className="text-xs uppercase tracking-wider font-bold text-ink-muted mb-2 flex items-center gap-1">
              <CalendarDays size={12} /> {t('inv_service_date')}
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <label className="text-xs text-ink-muted">
                {t('inv_service_from')}
                <input type="date" className="input w-full mt-0.5" value={serviceStart}
                       onChange={head(setServiceStart)} onBlur={saveDates}
                       data-testid="proinv-service-start" />
              </label>
              <label className="text-xs text-ink-muted">
                {t('inv_service_to')}
                <input type="date" className="input w-full mt-0.5" value={serviceEnd}
                       min={serviceStart || undefined}
                       aria-invalid={periodInvalid || undefined}
                       onChange={head(setServiceEnd)} onBlur={saveDates}
                       data-testid="proinv-service-end" />
              </label>
            </div>
            <p className="text-xs text-ink-muted mt-2">{t('inv_service_help')}</p>
            {periodInvalid && (
              <p className="text-xs text-red-warn mt-1" role="alert">{t('inv_service_period_invalid')}</p>
            )}
          </div>
        )}


        {/* ── Step 2: terms, then draft ─────────────────────────────── */}
        {!invoice ? (
          <>
            {!abschlagForm && (
              <div className="card-lg mb-4">
                <label htmlFor="proinv-terms"
                       className="block text-xs uppercase tracking-wider font-bold text-ink-muted mb-1">
                  {t('proinv_terms_days')}
                </label>
                <input id="proinv-terms" type="number" inputMode="numeric" min="0" max="180"
                       className="input w-full sm:w-40" value={terms}
                       onChange={head(setTerms)} />
                <label htmlFor="proinv-note"
                       className="block text-xs uppercase tracking-wider font-bold text-ink-muted mb-1 mt-3">
                  {t('notes')}
                </label>
                <textarea id="proinv-note" rows={2} className="input w-full"
                          value={note} onChange={head(setNote)} />
              </div>
            )}
            {abschlagForm ? (
              <button onClick={() => createAbschlag()}
                      disabled={busy === 'draft' || !abValue || abValue <= 0}
                      className="btn-primary w-full" data-testid="proinv-abschlag-create">
                {busy === 'draft'
                  ? <Loader2 size={16} className="animate-spin" />
                  : <><FileText size={16} /> {t('proinv_abschlag_create')}</>}
              </button>
            ) : (
              /* Allowed with no positions at all: a job with no quote gets an
                 empty draft to fill in, which is better than an English
                 "Nothing to invoice" and a dead end. */
              <button
                onClick={createDraft}
                disabled={busy === 'draft' || periodInvalid}
                className="btn-primary w-full"
                data-testid="proinv-create-draft"
              >
                {busy === 'draft'
                  ? <Loader2 size={16} className="animate-spin" />
                  : <><FileText size={16} /> {t('proinv_create_draft')}</>}
              </button>
            )}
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
            <div className="card-lg mb-4">
              <label htmlFor="proinv-terms"
                     className="block text-xs uppercase tracking-wider font-bold text-ink-muted mb-1">
                {t('proinv_terms_days')}
              </label>
              <input id="proinv-terms" type="number" inputMode="numeric" min="0" max="180"
                     className="input w-full sm:w-40" value={terms}
                     onChange={head(setTerms)} onBlur={saveDates} />
              <label htmlFor="proinv-note"
                     className="block text-xs uppercase tracking-wider font-bold text-ink-muted mb-1 mt-3">
                {t('notes')}
              </label>
              <textarea id="proinv-note" rows={2} className="input w-full"
                        value={note} onChange={head(setNote)} onBlur={saveDates} />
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
            {missing.length > 0 && (
              <div id="proinv-missing" className="card-lg mb-4 border-red-warn/40" data-testid="proinv-missing">
                <p className="text-sm font-semibold text-ink">{t('inv_missing_title')}</p>
                <ul className="mt-2 space-y-1 text-sm text-ink list-disc pl-5">
                  {missing.map((m) => {
                    if (m.code === 'period') return <li key={m.code} data-testid="proinv-missing-period">{t('inv_service_period_invalid')}</li>;
                    const key = `inv_missing_${m.code}`;
                    const label = t(key) === key ? (lang === 'de' ? m.de : m.en) : t(key);
                    return (
                      <li key={m.code} data-testid={`proinv-missing-${m.code}`}>
                        {label}
                        {boss && SUPPLIER_CODES.includes(m.code) && (
                          <> · <Link to={settingsLink} className="max-lg:inline-flex max-lg:items-center max-lg:min-h-[44px] underline text-teal"
                                     data-testid={`proinv-fix-${m.code}`}>
                            {/* An Austrian Kleinunternehmer has no UID: the
                                fix is the switch beside the UID field. */}
                            {t(m.code === 'supplier_vat_id' ? 'inv_fix_vat_or_ku' : 'inv_fix_in_settings')}
                          </Link></>
                        )}
                        {CUSTOMER_CODES.includes(m.code) && customerId && (
                          <> · <Link to={`/customers/${customerId}`} state={{ fixFor: window.location.pathname }} className="max-lg:inline-flex max-lg:items-center max-lg:min-h-[44px] underline text-teal">{t('inv_fix_customer')}</Link></>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </div>
            )}
            {/* No account on file: the issued PDF would carry no IBAN and no
                GiroCode, for good. Asked for here, where it still helps. */}
            {bankMissing && (
              <div className="card-lg mb-4 border-amber/40 bg-amber/5" data-testid="proinv-bank-missing">
                <p className="text-sm font-semibold text-ink flex items-center gap-2">
                  <AlertCircle size={16} className="text-amber-deep flex-shrink-0" />
                  {t('proinv_bank_missing_title')}
                </p>
                <p className="text-xs text-ink-muted mt-1">{t('proinv_bank_missing_help')}</p>
                {!boss && <p className="text-xs text-ink mt-2" data-testid="proinv-bank-ask-owner">{t('b5st_bank_owner')}</p>}
                {boss && <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 mt-3">
                  <label className="text-xs text-ink-muted">
                    {t('proinv_bank_holder')}
                    <input className="input w-full mt-0.5" value={bankForm.holder}
                           placeholder={pro?.business_name || ''}
                           onChange={(e) => setBankForm((f) => ({ ...f, holder: e.target.value }))}
                           data-testid="proinv-bank-holder" />
                  </label>
                  <label className="text-xs text-ink-muted">
                    {t('proinv_bank_iban')}
                    <input className="input w-full mt-0.5 font-mono" value={bankForm.iban}
                           autoCapitalize="characters" autoCorrect="off" autoComplete="off" spellCheck={false}
                           placeholder={country === 'DE' ? 'DE89 3704 0044 0532 0130 00' : 'AT61 1904 3002 3457 3201'}
                           onChange={(e) => setBankForm((f) => ({ ...f, iban: e.target.value.toUpperCase() }))}
                           data-testid="proinv-bank-iban" />
                  </label>
                </div>}
                {bankMsg && <p className="text-xs text-red-warn mt-1" role="alert">{bankMsg}</p>}
                {boss && <div className="flex flex-wrap items-center gap-3 mt-3">
                  <button type="button" onClick={saveBank} disabled={bankBusy || !bankForm.iban.trim()}
                          className="btn-secondary text-sm" data-testid="proinv-bank-save">
                    {bankBusy ? <Loader2 size={14} className="animate-spin" /> : <Save size={14} />}
                    {t('proinv_bank_save')}
                  </button>
                  <Link to={settingsLink} className="tap-44 text-xs underline text-teal">{t('proinv_bank_settings')}</Link>
                </div>}
                <label className="flex items-start gap-2 mt-3 text-xs text-ink cursor-pointer">
                  <input type="checkbox" className="mt-0.5" checked={noBankOk}
                         onChange={(e) => setNoBankOk(e.target.checked)} data-testid="proinv-bank-skip" />
                  <span>{t('proinv_bank_skip')}</span>
                </label>
                {noBankOk && <CashRegisterNotice method="cash" t={t} />}
              </div>
            )}
            <div className="flex gap-2 mb-2">
              <button onClick={save} disabled={!!busy || !(dirty || headDirty)}
                      className="btn-secondary flex-1" data-testid="proinv-save">
                {busy === 'save' ? <Loader2 size={16} className="animate-spin" />
                  : <><Save size={16} /> {t('proinv_save_changes')}</>}
              </button>
              <button onClick={remove} disabled={!!busy}
                      className="btn-ghost text-red-warn" data-testid="proinv-delete">
                {busy === 'delete' ? <Loader2 size={16} className="animate-spin" />
                  : <><Trash2 size={16} /> {t('proinv_delete_draft')}</>}
              </button>
            </div>
            {!confirming ? (
              <button
                onClick={askIssue}
                disabled={!!busy || !payload().length || periodInvalid
                  || (!dirty && readiness && !readiness.ready)}
                className="btn-primary w-full"
                data-testid="proinv-issue"
              >
                {busy === 'issue'
                  ? <Loader2 size={16} className="animate-spin" />
                  : <><Lock size={16} /> {t('proinv_issue')}</>}
              </button>
            ) : (
              /* The last look. Everything here is what the server holds now,
                 and none of it can be changed once the number is allocated. */
              <div className="card-lg border-teal/50" role="alertdialog"
                   aria-labelledby="proinv-confirm-title" data-testid="proinv-confirm">
                <p id="proinv-confirm-title" className="font-headings font-bold text-ink text-base">
                  {t('proinv_confirm_title')}
                </p>
                <dl className="mt-3 space-y-1 text-sm">
                  {[
                    [t('inv_recipient'), custName || '—', 'customer'],
                    [t('inv_service_date'), `${fmtDay(serviceStart)}${serviceEnd ? ` – ${fmtDay(serviceEnd)}` : ''}`, 'date'],
                    [t('proinv_net_total'), fmtEur(totals.net), 'net'],
                    ...(totals.gross !== null ? [
                      [t('proinv_confirm_vat'), fmtEur(cents(totals.gross - totals.net)), 'vat'],
                      [t('proinv_gross_total'), fmtEur(totals.gross), 'gross', true],
                    ] : []),
                    [t('proinv_terms_days'), String(termsOf(terms)), 'terms'],
                  ].map(([k, v, id, strong]) => (
                    <div key={id} className="flex items-baseline justify-between gap-3">
                      <dt className={`min-w-0 ${strong ? 'text-ink font-semibold' : 'text-ink-muted'}`}>{k}</dt>
                      <dd className={`text-right tabular-nums ${id === 'customer' ? 'min-w-0 break-words' : 'shrink-0 whitespace-nowrap'} ${strong ? 'text-ink font-bold' : 'text-ink'}`}
                          data-testid={`proinv-confirm-${id}`}>{v}</dd>
                    </div>
                  ))}
                </dl>
                {dup && (
                  <p className="text-sm text-ink mt-3 rounded-[10px] border border-amber/50 bg-amber/10 px-3 py-2"
                     role="alert" data-testid="proinv-confirm-dup">
                    {t('proinv_dup_warning', {
                      n: dup.invoice_number, d: fmtDay(dup.issue_date), v: fmtEur(Number(dup.gross_total || 0)),
                    })}
                  </p>
                )}
                <p className="text-[12px] text-ink-muted mt-3">{t('proinv_confirm_help')}</p>
                <button type="button" onClick={previewPdf} disabled={!!busy}
                        className="btn-ghost text-sm mt-2" data-testid="proinv-confirm-preview">
                  <Eye size={14} /> {t('proinv_confirm_preview')}
                </button>
                <div className="flex gap-2 mt-3">
                  <button type="button" onClick={() => setConfirming(false)} disabled={!!busy}
                          className="btn-secondary flex-1" data-testid="proinv-confirm-back">
                    {t('btn_back')}
                  </button>
                  <button type="button" onClick={issue} disabled={!!busy || (bankMissing && !noBankOk)}
                          className="btn-primary flex-1" data-testid="proinv-confirm-issue">
                    {busy === 'issue' ? <Loader2 size={16} className="animate-spin" />
                      : <><Lock size={16} /> {t(dup ? 'proinv_issue_additional' : 'proinv_confirm_issue')}</>}
                  </button>
                </div>
              </div>
            )}
            <p className="text-xs text-ink-muted text-center mt-2 inline-flex items-center gap-1 w-full justify-center">
              <CheckCircle2 size={11} /> {t('proinv_issue_help')}
            </p>
          </>
        )}
      </div>
    </div>
  );
}
