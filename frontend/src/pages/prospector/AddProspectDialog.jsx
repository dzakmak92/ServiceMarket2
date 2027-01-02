import React, { useState } from 'react';
import { X } from 'lucide-react';
import api from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import useSheetModal from '../../hooks/useSheetModal';
import useBusy from '../../hooks/useBusy';
import { showError } from '../../utils/showError';

/* Adding a business by hand. The country is a required, visible choice:
   it used to be copied silently from the current filter, and the country
   decides which contact rules apply (calls need consent in Austria). */

const EMPTY = { name: '', category_key: '', country: '', street: '', postal_code: '', city: '', phone: '', email: '', website: '', notes: '' };

const inputCls = 'rsp-in mt-1 block !h-10 !text-[13.5px]';

export default function AddProspectDialog({ meta, defaultCategory, onClose, onCreated }) {
  const { t } = useLang();
  const { panel, dialogProps, close: ask } = useSheetModal(true, onClose, { label: t('pr_add_title'), typed: true });
  const [f, setF] = useState({ ...EMPTY, category_key: defaultCategory || '' });
  const [busy, once] = useBusy();
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const ready = f.name.trim().length >= 2 && f.category_key && f.country;

  const save = (e) => { e.preventDefault(); if (ready) once(send); };
  const send = async () => {
    try {
      const body = Object.fromEntries(Object.entries(f).map(([k, v]) => [k, typeof v === 'string' ? (v.trim() || null) : v]));
      const { data } = await api.post('/api/prospector', body);
      onCreated(data.id);
    } catch (err) { showError(err); }
  };

  return (
    <div className="fixed inset-0 z-[1200] bg-ink/30 flex items-end sm:items-center justify-center p-0 sm:p-4" onClick={ask}>
      <form ref={panel} {...dialogProps} onSubmit={save} onClick={(e) => e.stopPropagation()} data-testid="add-prospect-dialog"
        className="bg-paper w-full sm:max-w-[520px] max-h-[92dvh] overflow-y-auto rounded-t-[16px] sm:rounded-[16px] shadow-2xl p-5 space-y-3 border border-[#e6d6b8]">
        <div className="flex items-center justify-between">
          <h2 className="font-headings font-bold text-ink text-[20px] leading-6">{t('pr_add_title')}</h2>
          <button type="button" onClick={ask} className="tap-44 w-9 h-9 rounded-full hover:bg-cream-deep flex items-center justify-center text-ink-soft" aria-label={t('rsp_close')}><X size={18} /></button>
        </div>
        <label className="block text-[12px] text-ink-soft">{t('pr_add_name')} *
          <input value={f.name} onChange={set('name')} required minLength={2} maxLength={300} className={inputCls} data-testid="add-name" autoFocus />
        </label>
        <div className="grid grid-cols-2 gap-2.5">
          <label className="block text-[12px] text-ink-soft">{t('pr_add_trade')} *
            <select value={f.category_key} onChange={set('category_key')} required className={inputCls} data-testid="add-trade">
              <option value="">–</option>
              {(meta?.categories || []).map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
            </select>
          </label>
          <label className="block text-[12px] text-ink-soft">{t('pr_add_country')} *
            <select value={f.country} onChange={set('country')} required className={inputCls} data-testid="add-country">
              <option value="">{t('pr_add_country_pick')}</option>
              <option value="AT">{t('pr_country_at')}</option>
              <option value="DE">{t('pr_country_de')}</option>
            </select>
          </label>
        </div>
        <label className="block text-[12px] text-ink-soft">{t('pr_addr_street')}
          <input value={f.street} onChange={set('street')} maxLength={200} className={inputCls} data-testid="add-street" />
        </label>
        <div className="grid grid-cols-[110px_1fr] gap-2.5">
          <label className="block text-[12px] text-ink-soft">{t('pr_addr_postal')}
            <input value={f.postal_code} onChange={set('postal_code')} maxLength={10} inputMode="numeric" className={inputCls} data-testid="add-postal" />
          </label>
          <label className="block text-[12px] text-ink-soft">{t('pr_addr_city')}
            <input value={f.city} onChange={set('city')} maxLength={120} className={inputCls} data-testid="add-city" />
          </label>
        </div>
        <div className="grid grid-cols-2 gap-2.5">
          <label className="block text-[12px] text-ink-soft">{t('pr_add_phone')}
            <input value={f.phone} onChange={set('phone')} maxLength={60} inputMode="tel" className={inputCls} />
          </label>
          <label className="block text-[12px] text-ink-soft">{t('pr_add_email')}
            <input value={f.email} onChange={set('email')} maxLength={200} type="email" className={inputCls} />
          </label>
        </div>
        <label className="block text-[12px] text-ink-soft">{t('pr_add_website')}
          <input value={f.website} onChange={set('website')} maxLength={500} placeholder="https://" className={inputCls} />
        </label>
        <p className="text-[11.5px] text-ink-muted">{t('pr_add_hint')}</p>
        <div className="flex justify-end gap-2 pt-1">
          <button type="button" onClick={ask} className="rsp-btn">{t('pr_cancel')}</button>
          <button type="submit" disabled={!ready || busy} data-testid="add-save"
            className="rsp-btn primary">{t('pr_add_save')}</button>
        </div>
      </form>
    </div>
  );
}
