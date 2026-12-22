import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import api, { formatError } from '../../api/client';
import NumberField from '../../components/NumberField';
import { useLang } from '../../contexts/LangContext';
import { fmtEur, fmtDate } from '../../utils/money';
import { toast } from 'sonner';
import {
  Receipt, Plus, Trash2, Loader2, AlertCircle, ChevronLeft, CheckCircle2,
  FileText, Lock, Save,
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
 */

const KINDS = ['labor', 'material', 'travel', 'other'];
const TYPES = ['standard', 'abschlag', 'schluss'];

/** Round to the cent, as the server does per line. */
const cents = (v) => Math.round((v + Number.EPSILON) * 100) / 100;

/** A server line, in the shape this screen edits. */
const editable = (l, i) => ({
  key: l.id || `p${i}`,
  description: l.description || '',
  qty: Number(l.qty ?? 1),
  unit: l.unit || 'pcs',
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
  const { t } = useLang();
  const navigate = useNavigate();
  const { jobId } = useParams();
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
  const [terms, setTerms] = useState(14);
  const [note, setNote] = useState('');
  const [docDisc, setDocDisc] = useState(0);      // the accepted quote's document discount
  const [jobInvoices, setJobInvoices] = useState([]);
  const [abMode, setAbMode] = useState('percent');
  const [abValue, setAbValue] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');

  const type = invoice?.type || wantedType || 'standard';

  const adopt = (inv) => {
    setInvoice(inv);
    setLines((inv.lines || []).map(editable));
    setDirty(false);
  };

  useEffect(() => {
    (async () => {
      try {
        const [{ data: j }, { data: list }] = await Promise.all([
          api.get(`/api/jobs/${jobId}`),
          api.get(`/api/invoices?job_id=${jobId}&per_page=200`),
        ]);
        setJob(j?.job || j);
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
          setTerms(full.payment_terms_days || 14);
          return;
        }
        if (wantedType === 'abschlag') return;
        const { data: pv } = await api.get(`/api/jobs/${jobId}/invoice-preview`);
        setDocDisc(Number(pv.discount_pct) || 0);
        const picked = (pv.lines || []).filter((l) => (l.source_change_order_id
          ? !skip.has(`co-${l.source_change_order_id}`)
          : !skip.has('contract')));
        const rows = picked.map(editable).map((l) => ({ ...l, inherited: true }));
        if (matNet > 0) {
          rows.push({
            key: 'mat', description: t('job_bill_material'), qty: 1, unit: 'psch',
            unit_price: cents(matNet), kind: 'material', discount_pct: 0,
          });
        }
        setLines(rows);
      } catch (e) {
        setError(e?.response?.data?.detail || t('proinv_load_failed'));
      } finally { setLoading(false); }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [jobId]);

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

  /* For the Abschlag form: the contract, gross as the accepted quote wrote
     it, and what Abschläge have already asked for. */
  const contract = Number(job?.contract_amount || 0);
  const abschlaegeSoFar = jobInvoices
    .filter((i) => i.type === 'abschlag' && i.status !== 'draft' && !i.cancelled_at)
    .reduce((a, i) => a + Number(i.gross_total || 0), 0);
  /* Without a contract sum there is nothing to take a percentage of, and the
     server refuses one: the form shows only "Betrag", so it must send one. */
  const mode = contract > 0 ? abMode : 'amount';
  const abGross = abValue == null ? 0
    : mode === 'percent' ? cents(contract * abValue / 100) : abValue;

  const setLine = (i, key, val) => {
    setLines((arr) => arr.map((l, ix) => (ix === i ? { ...l, [key]: val } : l)));
    setDirty(true);
  };
  const addLine = () => {
    setLines((arr) => [...arr, {
      key: `n${arr.length}${Date.now()}`, description: '', qty: 1,
      unit: 'pcs', unit_price: 0, kind: 'labor',
    }]);
    setDirty(true);
  };
  const removeLine = (i) => {
    setLines((arr) => arr.filter((_, ix) => ix !== i));
    setDirty(true);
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

  /** Create the draft, inheriting from the accepted quote where there is one.
   *  A job with no quote gets an empty draft from the server, and the lines
   *  typed here are put on it. */
  const createDraft = async () => {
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
        && (a.unit || 'pcs') === (b.unit || 'pcs')
        && a.kind === b.kind
        && Math.abs(Number(a.discount_pct || 0) - Number(b.discount_pct || 0)) < 0.005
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
      adopt(inv);
    } catch (e) {
      setError(formatError(e) || t('proinv_draft_failed'));
    } finally { setBusy(''); }
  };

  /** An Abschlag is drawn up by the server from the contract, split across
   *  its VAT rates — the browser only says how much. */
  const createAbschlag = async () => {
    if (!abValue || abValue <= 0) return;
    setBusy('draft'); setError('');
    try {
      const { data } = await api.post(`/api/jobs/${jobId}/abschlag-invoice`,
        mode === 'percent' ? { percent: abValue } : { amount_gross: abValue });
      adopt(data);
    } catch (e) {
      setError(formatError(e) || t('proinv_draft_failed'));
    } finally { setBusy(''); }
  };

  const saveLines = async () => {
    const { data } = await api.put(`/api/invoices/${invoice.id}/lines`, { lines: payload() });
    adopt(data);
    return data;
  };

  const save = async () => {
    setBusy('save'); setError('');
    try { await saveLines(); toast.success(t('proinv_saved')); } catch (e) {
      setError(formatError(e) || t('proinv_draft_failed'));
    } finally { setBusy(''); }
  };

  /** Freeze it. The number is allocated here and the lines become immutable.
   *  Unsaved edits are saved first — issuing what was on screen, not what
   *  was last stored. */
  const issue = async () => {
    setBusy('issue'); setError('');
    try {
      if (dirty) await saveLines();
      const { data } = await api.post(`/api/invoices/${invoice.id}/issue`, {
        payment_terms_days: parseInt(terms, 10) || 14,
      });
      navigate(`/my-invoices?new=${data.id}`);
    } catch (e) {
      setError(formatError(e) || t('proinv_issue_failed'));
    } finally { setBusy(''); }
  };

  const remove = async () => {
    if (!window.confirm(t('proinv_delete_confirm'))) return;
    setBusy('delete'); setError('');
    try {
      await api.delete(`/api/invoices/${invoice.id}`);
      toast.success(t('proinv_deleted'));
      navigate(-1);
    } catch (e) {
      setError(formatError(e));
    } finally { setBusy(''); }
  };

  if (loading) return (
    <div className="min-h-screen bg-cream flex items-center justify-center">
      <Loader2 size={28} className="text-teal animate-spin" />
    </div>
  );

  const abschlagForm = type === 'abschlag' && !invoice;
  const title = type === 'abschlag' ? t('proinv_title_abschlag')
    : type === 'schluss' ? t('proinv_title_schluss') : t('proinv_create_title');

  return (
    <div className="min-h-screen bg-cream pb-24">
      <div className="page-container py-8 max-w-3xl">
        <button onClick={() => navigate(-1)} className="btn-ghost mb-4">
          <ChevronLeft size={14} /> {t('btn_back')}
        </button>

        <div className="flex items-start gap-3 mb-6">
          <Receipt size={28} className="text-teal" />
          <div>
            <h1 className="text-3xl font-headings font-bold text-ink" data-testid="proinv-title">
              {title}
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

        {/* ── Abschlag: how much of the contract ───────────────────── */}
        {abschlagForm && (
          <div className="card-lg mb-4" data-testid="proinv-abschlag-form">
            <p className="text-sm text-ink-muted mb-3">{t('proinv_abschlag_help')}</p>
            {contract > 0 ? (
              <p className="text-sm text-ink mb-3" data-testid="proinv-abschlag-contract">
                {t('proinv_abschlag_contract', { v: fmtEur(contract), a: fmtEur(abschlaegeSoFar) })}
              </p>
            ) : (
              <p className="text-sm text-ink mb-3">{t('proinv_abschlag_no_quote')}</p>
            )}
            <div className="flex gap-2 mb-3" role="radiogroup">
              {(contract > 0 ? ['percent', 'amount'] : ['amount']).map((m) => (
                <button key={m} type="button" role="radio" aria-checked={mode === m}
                        onClick={() => { setAbMode(m); setAbValue(null); }}
                        data-testid={`proinv-abschlag-mode-${m}`}
                        className={`px-3 py-1.5 rounded-[10px] border text-sm font-semibold
                                    ${mode === m ? 'bg-teal text-paper border-teal' : 'border-sm-border text-ink'}`}>
                  {t(m === 'percent' ? 'proinv_abschlag_percent' : 'proinv_abschlag_amount')}
                </button>
              ))}
            </div>
            <label className="text-[11px] text-ink-muted block">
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
            <p className="text-[10px] uppercase tracking-wider font-bold text-ink-muted">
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
                                 value={l.qty} data-testid={`proinv-qty-${i}`}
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
                                 value={l.unit_price} data-testid={`proinv-price-${i}`}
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
                  {l.vat_rate != null && (
                    <p className="text-[11px] text-ink-muted self-end pb-2">
                      {String(Number(l.vat_rate)).replace('.', ',')} % USt
                    </p>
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
              <p className="text-[10px] uppercase tracking-wider font-bold text-ink-muted">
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
            <p className="text-[11px] text-ink-muted mt-2">{t('proinv_vat_note')}</p>
          )}
        </div>
        )}

        {/* ── Step 2: terms, then draft ─────────────────────────────── */}
        {!invoice ? (
          <>
            {!abschlagForm && (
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
            )}
            {abschlagForm ? (
              <button onClick={createAbschlag}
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
                disabled={busy === 'draft'}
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
                     className="block text-[10px] uppercase tracking-wider font-bold text-ink-muted mb-1">
                {t('proinv_terms_days')}
              </label>
              <input id="proinv-terms" type="number" min="0" max="180"
                     className="input w-full sm:w-40" value={terms}
                     onChange={(e) => setTerms(e.target.value)} />
            </div>
            <div className="flex gap-2 mb-2">
              <button onClick={save} disabled={!!busy || !dirty}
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
            <button
              onClick={issue}
              disabled={!!busy || !payload().length}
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
