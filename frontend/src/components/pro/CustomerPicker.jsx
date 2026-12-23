import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { X, Search, Loader2, Plus, AlertCircle, MapPin } from 'lucide-react';
import useSheetModal from '../../hooks/useSheetModal';
import api, { formatError } from '../../api/client';
import CustomerTaxFields, { useProCountry } from './CustomerTaxFields';

const EMPTY = {
  type: 'private', name: '', company_name: '', email: '', phone: '',
  address: '', postal_code: '', city: '', country: '', vat_id: '', is_bauleister: false,
};

const label = (c) => c.company_name || c.name || '—';
const place = (c) => [c.postal_code, c.city].filter(Boolean).join(' ');

/**
 * Choose who a quote or a job is for, or add them, without leaving the screen.
 *
 * "Kunde wählen" and "Ändern" on the job card used to open the plain customer
 * list, and nothing there ever wrote the choice back to the job — and the
 * estimator took a customer only from a `?customer=` link. So the default way
 * of writing a quote produced one addressed to nobody, and the invoice drawn
 * from it later had no recipient either. This sheet is the one way to choose,
 * used by both.
 *
 * `onPick(customer)` gets the full record. `onNone`, when given, adds a way to
 * go on without one — the estimator allows a quote that is assigned later.
 */
export default function CustomerPicker({
  t, lang, onClose, onPick, onNone, mode = 'existing', current = null, title, busy = false,
}) {
  const { panel, dialogProps } = useSheetModal(true, onClose, { label: title || t('cp_title') });
  const proCountry = useProCountry();
  const [q, setQ] = useState('');
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(mode === 'new');
  const [form, setForm] = useState(EMPTY);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  // A possible duplicate the server found: the pro decides, nothing merges.
  const [dupes, setDupes] = useState(null);
  const errRef = useRef(null);

  useEffect(() => {
    let live = true;
    setLoading(true);
    const id = setTimeout(() => {
      api.get('/api/customers', { params: { q, limit: 30 } })
        .then(({ data }) => { if (live) setItems(data.customers || []); })
        .catch((e) => { if (live) setError(formatError(e)); })
        .finally(() => { if (live) setLoading(false); });
    }, 220);
    return () => { live = false; clearTimeout(id); };
  }, [q]);

  useEffect(() => {
    if (error || dupes) errRef.current?.scrollIntoView?.({ block: 'nearest' });
  }, [error, dupes]);

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  const create = async (force = false) => {
    if (!form.name.trim()) return;
    setSaving(true); setError(''); setDupes(null);
    try {
      const payload = Object.fromEntries(Object.entries({
        ...form, country: form.country || proCountry || 'AT',
      }).filter(([, v]) => v !== '' && v !== null && v !== false));
      if (force) payload.force = true;
      const { data } = await api.post('/api/customers', payload);
      onPick(data.customer || data);
    } catch (e) {
      if (e?.response?.status === 409 && e.response.data?.candidates) {
        setDupes(e.response.data.candidates);
      } else {
        setError(formatError(e));
      }
    } finally { setSaving(false); }
  };

  const row = 'flex items-center gap-3 w-full min-h-[52px] px-3 py-2 rounded-2xl border '
    + 'border-sm-border bg-paper text-left disabled:opacity-50';

  return (
    <div className="fixed inset-0 z-[60] bg-ink/40 flex items-end md:items-center justify-center"
         {...dialogProps} onClick={onClose} data-testid="customer-picker">
      <div ref={panel} onClick={(e) => e.stopPropagation()}
           className="w-full max-w-md bg-cream rounded-t-[22px] md:rounded-[22px] p-4
                      pb-[calc(16px+env(safe-area-inset-bottom))] grid gap-3
                      max-h-[88vh] overflow-y-auto">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="font-headings font-bold text-[17px] text-ink">{title || t('cp_title')}</p>
            {current && (
              <p className="text-[12.5px] text-ink-muted truncate">
                {t('cp_current', { name: label(current) })}
                {' · '}
                <Link to={`/customers/${current.id}`} className="underline">{t('cp_edit_data')}</Link>
              </p>
            )}
          </div>
          <button type="button" onClick={onClose} aria-label={t('cookie_close')}
                  className="w-9 h-9 rounded-xl grid place-items-center text-ink-muted"><X size={18} /></button>
        </div>

        <div className="flex gap-2" role="tablist">
          <button type="button" role="tab" aria-selected={!creating}
                  className={!creating ? 'chip-active' : 'chip'}
                  onClick={() => { setCreating(false); setDupes(null); }} data-testid="cp-tab-existing">
            {t('cp_existing')}
          </button>
          <button type="button" role="tab" aria-selected={creating}
                  className={creating ? 'chip-active' : 'chip'}
                  onClick={() => setCreating(true)} data-testid="cp-tab-new">
            <Plus size={13} className="inline -mt-0.5" /> {t('cp_new')}
          </button>
        </div>

        <div ref={errRef}>
          {error && (
            <p className="flex items-start gap-2 text-[13px] text-red-warn" data-testid="cp-error">
              <AlertCircle size={15} className="mt-0.5 shrink-0" />{error}
            </p>
          )}
          {dupes && (
            <div className="rounded-2xl border border-amber-text/40 bg-paper p-3 grid gap-2"
                 data-testid="cp-duplicates">
              <p className="text-[13px] text-ink font-bold">{t('cp_dupe_title')}</p>
              <p className="text-[12px] text-ink-muted">{t('cp_dupe_help')}</p>
              {dupes.map((c) => (
                <button key={c.id} type="button" className={row} disabled={busy}
                        onClick={() => onPick(c)} data-testid="cp-dupe-use">
                  <span className="min-w-0">
                    <b className="block text-[14px] text-ink truncate">{t('cp_dupe_use', { name: label(c) })}</b>
                    <small className="block text-[12px] text-ink-muted truncate">
                      {[c.address, place(c), c.email, c.phone].filter(Boolean).join(' · ')}
                    </small>
                  </span>
                </button>
              ))}
              <button type="button" className="btn-secondary w-full !text-[13px]" disabled={saving}
                      onClick={() => create(true)} data-testid="cp-dupe-force">
                {t('cp_dupe_force')}
              </button>
            </div>
          )}
        </div>

        {!creating ? (
          <>
            <div className="flex items-center gap-2 rounded-[10px] border border-rule bg-row pl-3 pr-2 h-[42px]">
              <Search size={15} className="shrink-0 text-ink-muted" />
              <input value={q} onChange={(e) => setQ(e.target.value)} autoFocus
                     placeholder={t('search_customers') || 'Name, Firma, E-Mail, Telefon, Ort…'}
                     className="min-w-0 flex-1 bg-transparent text-[13px] text-ink outline-none"
                     data-testid="cp-search" />
            </div>
            <div className="grid gap-2" data-testid="cp-list">
              {loading && <Loader2 size={18} className="animate-spin text-ink-muted mx-auto" />}
              {!loading && !items.length && (
                <p className="text-[13px] text-ink-muted text-center py-3">
                  {q ? t('no_results') : t('no_customers_yet')}
                </p>
              )}
              {!loading && items.map((c) => (
                <button key={c.id} type="button" className={row} disabled={busy}
                        onClick={() => onPick(c)} data-testid="cp-row">
                  <span className="min-w-0 flex-1">
                    <b className="block text-[14px] text-ink truncate">{label(c)}</b>
                    <small className="flex items-center gap-1 text-[12px] text-ink-muted truncate">
                      {place(c) && <MapPin size={11} className="shrink-0" />}
                      {[place(c), c.email || c.phone].filter(Boolean).join(' · ') || ' '}
                    </small>
                  </span>
                  {current && String(current.id) === String(c.id) && (
                    <span className="text-[11px] font-bold text-green-pos">{t('cp_selected')}</span>
                  )}
                </button>
              ))}
            </div>
          </>
        ) : (
          <form className="grid gap-3" onSubmit={(e) => { e.preventDefault(); create(false); }}
                data-testid="cp-form">
            <div className="flex gap-2">
              {['private', 'business'].map((kind) => (
                <button key={kind} type="button" onClick={() => set('type', kind)}
                        className={form.type === kind ? 'chip-active' : 'chip'}>
                  {kind === 'private' ? (t('private') || 'Privat') : (t('business') || 'Firma')}
                </button>
              ))}
            </div>
            <input className="input w-full" required placeholder={`${t('name') || 'Name'} *`}
                   value={form.name} onChange={(e) => set('name', e.target.value)} data-testid="cp-name" />
            {form.type === 'business' && (
              <input className="input w-full" placeholder={t('company_name') || 'Firmenname'}
                     value={form.company_name} onChange={(e) => set('company_name', e.target.value)} />
            )}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <input className="input" type="email" placeholder={t('email') || 'E-Mail'}
                     value={form.email} onChange={(e) => set('email', e.target.value)} />
              <input className="input" type="tel" placeholder={t('phone') || 'Telefon'}
                     value={form.phone} onChange={(e) => set('phone', e.target.value)} />
            </div>
            <input className="input w-full" placeholder={t('address') || 'Adresse'}
                   value={form.address} onChange={(e) => set('address', e.target.value)} />
            <div className="grid grid-cols-3 gap-3">
              <input className="input" placeholder={t('postal_code') || 'PLZ'}
                     value={form.postal_code} onChange={(e) => set('postal_code', e.target.value)} />
              <input className="input col-span-2" placeholder={t('city') || 'Ort'}
                     value={form.city} onChange={(e) => set('city', e.target.value)} />
            </div>
            <CustomerTaxFields form={{ ...form, country: form.country || proCountry || 'AT' }}
                               set={set} t={t} lang={lang} />
            <button type="submit" className="btn-primary w-full" disabled={saving || busy || !form.name.trim()}
                    data-testid="cp-save">
              {saving ? <Loader2 size={16} className="animate-spin mx-auto" /> : t('cp_save_pick')}
            </button>
          </form>
        )}

        {onNone && (
          <button type="button" onClick={onNone} disabled={busy}
                  className="text-[12.5px] font-bold text-ink-muted underline py-2"
                  data-testid="cp-none">
            {t('cp_none')}
          </button>
        )}
      </div>
    </div>
  );
}
