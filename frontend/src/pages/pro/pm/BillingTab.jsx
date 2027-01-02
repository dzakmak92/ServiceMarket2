import React, { useEffect, useState, useCallback } from 'react';
import { toast } from 'sonner';
import NumberField from '../../../components/NumberField';
import { Link } from 'react-router-dom';
import api, { formatError, errorText } from '../../../api/client';
import { fmtEur } from '../../../utils/money';
import {
  Loader2, Plus, Trash2, Send, FileSignature, Receipt, Check, AlertCircle, ArrowRight, Clock,
  Calculator,
} from 'lucide-react';


const CO_BADGE = {
  draft: 'bg-ink-muted/15 text-ink-muted',
  sent: 'bg-amber/15 text-amber-deep',
  approved: 'bg-green-pos/15 text-green-text',
  rejected: 'bg-red-warn/15 text-red-text',
  invoiced: 'bg-teal/15 text-teal',
};

export default function BillingTab({ projectId, t }) {
  const [cos, setCos] = useState([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState('');

  /* Change orders only. This loaded them in one Promise.all with
     /jobs/{id}/payments, which the API does not have: the 404 rejected the
     pair, both lists stayed empty, and the only Send button for a Nachtrag
     was never drawn. The endpoint also answers `{change_orders: [...]}`, not
     a bare list. Payment requests are gone from this tab — a partial payment
     is an Abschlagsrechnung, raised from the invoice screen. */
  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get(`/api/jobs/${projectId}/change-orders`);
      setCos(Array.isArray(data) ? data : (data?.change_orders || []));
      setErr('');
    } catch (e) {
      setErr(formatError(e));
    } finally { setLoading(false); }
  }, [projectId]);

  useEffect(() => { load(); }, [load]);

  if (loading) return <div className="flex justify-center py-10"><Loader2 className="text-teal animate-spin" /></div>;

  return (
    <div className="space-y-6" data-testid="pm-billing-tab">
      {err && <div className="card-lg bg-red-warn/5 border border-red-warn/30 text-red-text text-sm flex items-center gap-2"><AlertCircle size={14} /> {err}</div>}
      <AbschlagSection projectId={projectId} t={t} />
      <ChangeOrdersSection projectId={projectId} cos={cos} reload={load} setErr={setErr} t={t} />
    </div>
  );
}

/* ── Abschlag ─────────────────────────────────────────────────
   Where "Zahlungsanfragen" used to be. That form posted to a route the API
   never had, answered "Not Found" and threw away what was typed. Asking the
   customer for part of the money on a contract is an Abschlagsrechnung — a
   real invoice with a number and a payment QR, which the Schlussrechnung
   later deducts — so this opens one. */
function AbschlagSection({ projectId, t }) {
  return (
    <div className="card-lg" data-testid="pm-abschlag">
      <h3 className="font-headings font-bold text-ink text-base flex items-center gap-2 mb-1">
        <Receipt size={16} className="text-teal" /> {t('pm_abschlag_title')}
      </h3>
      <p className="text-sm text-ink-muted mb-3">{t('pm_abschlag_help')}</p>
      <Link to={`/jobs/${projectId}/invoice?type=abschlag`} className="btn-primary text-xs"
            data-testid="pm-abschlag-open">
        <Receipt size={12} /> {t('pm_abschlag_cta')} <ArrowRight size={12} />
      </Link>
    </div>
  );
}

/* ── Change Orders ─────────────────────────────────────────── */
function ChangeOrdersSection({ projectId, cos, reload, setErr, t }) {
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState('');
  const [desc, setDesc] = useState('');
  const [items, setItems] = useState([{ description: '', qty: 1, unit_net: '' }]);
  const [busy, setBusy] = useState(false);

  const net = items.reduce((s, it) => s + (parseFloat(it.qty) || 0) * (parseFloat(it.unit_net) || 0), 0);

  const addItem = () => setItems((a) => [...a, { description: '', qty: 1, unit_net: '' }]);
  const setItem = (i, k, v) => setItems((a) => a.map((it, idx) => (idx === i ? { ...it, [k]: v } : it)));
  const rmItem = (i) => setItems((a) => a.filter((_, idx) => idx !== i));

  const create = async () => {
    setErr('');
    if (!title.trim()) { setErr(t('pm_co_need_title')); return; }
    const clean = items.filter((it) => it.description.trim() && (parseFloat(it.unit_net) || 0) > 0)
      .map((it) => ({ description: it.description.trim(), qty: parseFloat(it.qty) || 1, unit_net: parseFloat(it.unit_net) || 0 }));
    if (!clean.length) { setErr(t('pm_co_need_item')); return; }
    setBusy(true);
    try {
      /* No vat_rate: the server takes it from the pro's country rules. A
         hard-coded 20 billed German Nachträge at Austrian VAT. */
      await api.post(`/api/jobs/${projectId}/change-orders`, { title: title.trim(), description: desc.trim(), items: clean });
      setTitle(''); setDesc(''); setItems([{ description: '', qty: 1, unit_net: '' }]); setOpen(false);
      await reload();
    } catch (e) { setErr(errorText(e, t('generic_error'))); }
    finally { setBusy(false); }
  };

  const del = async (id) => { setErr(''); try { await api.delete(`/api/jobs/${projectId}/change-orders/${id}`); await reload(); } catch (e) { setErr(formatError(e)); } };
  const send = async (id) => { setErr(''); try { await api.post(`/api/jobs/${projectId}/change-orders/${id}/send`); toast.success(t('cd_co_sent')); await reload(); } catch (e) { setErr(formatError(e)); } };

  return (
    <div className="card-lg" data-testid="pm-changeorders">
      <div className="flex items-center justify-between gap-2 mb-1">
        <h3 className="font-headings font-bold text-ink text-base flex items-center gap-2"><FileSignature size={16} className="text-teal" /> {t('pm_co_title')}</h3>
        <div className="flex flex-wrap justify-end gap-1.5">
          {/* Wave E P02 (calc_tool-13): priced from the catalogue, like a quote. */}
          <Link to={`/estimate?job=${projectId}&nachtrag=1`} className="btn-secondary text-xs"
                data-testid="pm-co-estimate"><Calculator size={12} /> {t('pm_co_estimate')}</Link>
          <button onClick={() => setOpen((o) => !o)} className="btn-primary text-xs" data-testid="pm-co-new-toggle"><Plus size={12} /> {t('pm_co_new')}</button>
        </div>
      </div>
      <p className="text-sm text-ink-muted mb-4">{t('pm_co_help')}</p>

      {open && (
        <div className="rounded-[12px] border border-sm-border bg-cream-soft p-3 mb-4 space-y-2" data-testid="pm-co-form">
          <input className="sm-input text-sm w-full" placeholder={t('pm_co_title_ph')} value={title} onChange={(e) => setTitle(e.target.value)} data-testid="pm-co-title" />
          <textarea rows={2} className="sm-textarea text-sm w-full" placeholder={t('pm_co_desc_ph')} value={desc} onChange={(e) => setDesc(e.target.value)} data-testid="pm-co-desc" />
          {items.map((it, i) => (
            <div key={i} className="grid grid-cols-12 gap-1.5 items-center">
              <input className="sm-input text-xs col-span-6" placeholder={t('pm_co_item_desc')} value={it.description} onChange={(e) => setItem(i, 'description', e.target.value)} data-testid={`pm-co-item-desc-${i}`} />
              {/* NumberField, not type="number": Chromium drops the comma there, so "2,5" was 25 and "1200,50" was 120050. */}
              <NumberField min={0} className="sm-input text-xs col-span-2" placeholder={t('pm_co_item_qty')} value={it.qty === '' ? null : Number(it.qty)} onChange={(v) => setItem(i, 'qty', v ?? '')} data-testid={`pm-co-item-qty-${i}`} />
              <NumberField min={0} className="sm-input text-xs col-span-3" placeholder={t('pm_co_item_price')} value={it.unit_net === '' ? null : Number(it.unit_net)} onChange={(v) => setItem(i, 'unit_net', v ?? '')} data-testid={`pm-co-item-price-${i}`} />
              <button onClick={() => rmItem(i)} className="text-ink-muted hover:text-red-warn col-span-1 flex justify-center" data-testid={`pm-co-item-rm-${i}`}><Trash2 size={13} /></button>
            </div>
          ))}
          <div className="flex items-center justify-between">
            <button onClick={addItem} className="btn-ghost text-xs" data-testid="pm-co-add-item"><Plus size={11} /> {t('pm_co_add_item')}</button>
            <p className="text-sm font-headings font-bold text-ink">{t('pm_co_net')}: {fmtEur(net)}</p>
          </div>
          <div className="flex justify-end">
            <button onClick={create} disabled={busy} className="btn-primary text-xs" data-testid="pm-co-create">{busy ? <Loader2 size={12} className="animate-spin" /> : <Check size={12} />} {t('pm_co_create')}</button>
          </div>
        </div>
      )}

      {cos.length === 0 ? (
        <p className="text-xs text-ink-muted italic py-2">{t('pm_co_empty')}</p>
      ) : (
        <div className="space-y-2">
          {cos.map((co) => (
            <div key={co.id} className="rounded-[10px] border border-sm-border p-3" data-testid={`pm-co-${co.id}`}>
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <div className="min-w-0">
                  <p className="font-headings font-bold text-ink text-sm truncate">{co.co_number ? `${co.co_number} · ` : ''}{co.title}</p>
                  {/* The columns are net_amount and vat_rate; net_total and
                      brutto_total do not exist on a change order. */}
                  <p className="text-xs text-ink-muted">{fmtEur(co.net_amount)} {t('pm_co_net').toLowerCase()} · {fmtEur(Number(co.net_amount || 0) * (1 + Number(co.vat_rate ?? 20) / 100))} {t('billing_incl_vat') || 'incl. VAT'}</p>
                </div>
                <span className={`text-[10px] uppercase font-bold px-2 py-0.5 rounded-full ${CO_BADGE[co.status] || ''}`} data-testid={`pm-co-status-${co.id}`}>{t(`pm_co_status_${co.status}`)}</span>
              </div>
              {co.status === 'rejected' && co.client_note && <p className="text-[11px] text-red-warn mt-1">"{co.client_note}"</p>}
              <div className="flex gap-2 mt-2 flex-wrap">
                {co.status === 'draft' && (
                  <>
                    <button onClick={() => send(co.id)} className="btn-primary text-xs py-1.5" data-testid={`pm-co-send-${co.id}`}><Send size={11} /> {t('pm_co_send')}</button>
                    <button onClick={() => del(co.id)} className="btn-ghost text-xs py-1.5 text-red-warn" data-testid={`pm-co-delete-${co.id}`}><Trash2 size={11} /> {t('pm_co_delete')}</button>
                  </>
                )}
                {co.status === 'sent' && <span className="text-[11px] text-amber-deep inline-flex items-center gap-1 py-1.5"><Clock size={11} /> {t('pm_co_waiting')}</span>}
                {co.status === 'approved' && (
                  <Link to={`/invoice-from-project/${projectId}?co=${co.id}`} className="btn-primary text-xs py-1.5" data-testid={`pm-co-invoice-${co.id}`}><Receipt size={11} /> {t('pm_co_to_invoice')} <ArrowRight size={11} /></Link>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
