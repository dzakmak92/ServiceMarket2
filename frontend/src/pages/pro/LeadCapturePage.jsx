import React, { useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { toast } from 'sonner';
import api from '../../api/client';
import useBusy from '../../hooks/useBusy';
import useUnsavedGuard from '../../hooks/useUnsavedGuard';
import { showError, focusFirstError } from '../../utils/showError';
import { plzMode } from './kunden/contact';
import { useLang } from '../../contexts/LangContext';
import { Loader2, ClipboardPaste, AlertCircle, Check, Wand2 } from 'lucide-react';
import { parseLead } from '../../utils/leadParse';

export { parseLead };

// Phone first: it is where most leads arrive. MyHammer was both first and
// the default, so every lead typed in by hand was filed as a MyHammer lead.
const SOURCES = ['phone', 'whatsapp', 'email', 'referral', 'walk_in', 'repeat', 'web', 'myhammer', 'manual'];
const URGENCY = ['emergency', 'urgent', 'normal', 'scheduled'];

const EMPTY = {
  title: '', description: '', category: '', mode: 'simple',
  source: 'manual', urgency: 'normal',
  site_address: '', site_postal_code: '', site_city: '',
  customer: { name: '', email: '', phone: '', address: '', postal_code: '', city: '', type: 'private' },
};

export default function LeadCapturePage() {
  const { t } = useLang();
  const navigate = useNavigate();
  const [search] = useSearchParams();
  const [pasted, setPasted] = useState('');
  /* `?mode=project` from "Neues Projekt" on Projekte starts as a project. */
  const [start] = useState(() => (['project', 'recurring'].includes(search.get('mode'))
    ? { ...EMPTY, mode: search.get('mode') } : EMPTY));
  const [form, setForm] = useState(start);
  const [saving, once] = useBusy();
  const [error, setError] = useState('');
  const [parsed, setParsed] = useState(false);

  const dirty = useMemo(() => !!pasted.trim() || JSON.stringify(form) !== JSON.stringify(start), [pasted, form, start]);
  const leave = useUnsavedGuard(dirty);

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));
  const setCust = (k, v) => setForm((f) => ({ ...f, customer: { ...f.customer, [k]: v } }));

  const applyParse = () => {
    const p = parseLead(pasted);
    setForm((f) => ({
      ...f,
      title: p.title || f.title,
      description: p.description || f.description,
      site_postal_code: p.customer.postal_code || f.site_postal_code,
      site_city: p.customer.city || f.site_city,
      site_address: p.customer.address || f.site_address,
      // A pasted MyHammer notification says so; anything else keeps the
      // source the pro chose.
      source: /my-?hammer/i.test(pasted) ? 'myhammer' : f.source,
      customer: { ...f.customer, ...p.customer },
    }));
    setParsed(true);
  };

  const submit = (e) => {
    e.preventDefault();
    if (form.title.trim().length < 3 || !form.customer.name.trim()) return;
    once(send);
  };
  const send = async () => {
    setError('');
    try {
      const payload = {
        title: form.title.trim(),
        description: form.description || undefined,
        category: form.category || undefined,
        mode: form.mode,
        source: form.source,
        urgency: form.urgency,
        // Found in the pasted text; the person may have corrected it since.
        site_address: (form.site_address && form.customer.address) || undefined,
        site_postal_code: (form.site_postal_code && form.customer.postal_code) || undefined,
        site_city: (form.site_city && form.customer.city) || undefined,
        customer: Object.fromEntries(
          Object.entries(form.customer).filter(([, v]) => v !== '' && v != null)
        ),
      };
      const { data } = await api.post('/api/jobs/from-lead', payload);
      leave();
      const jobId = data?.job?.id || data?.id;
      /* A near match is reported, never merged: a new record was made, and
         the job card's "Ändern" swaps it for the existing one if it is the
         same person after all. */
      if (data?.possible_duplicate) {
        toast(t('cp_lead_near', { name: data.possible_duplicate.name }), { duration: 9000 });
      }
      /* An enquiry lands in the Anfragen inbox, opened on the one just
         typed in (kalkulieren, ablehnen from there). A project or a
         maintenance contract started here opens its job page, as before. */
      const status = data?.job?.status || data?.status;
      if (jobId && status === 'lead' && form.mode === 'simple') {
        navigate(`/anfragen/${jobId}`);
        return;
      }
      navigate(jobId ? `/projects/${jobId}` : '/projects');
    } catch (e2) {
      setError(showError(e2, t('lead_err_capture')));
      focusFirstError();
    }
  };

  const ready = form.title.trim().length >= 3 && form.customer.name.trim().length > 0;

  return (
    <div className="min-h-screen bg-cream pb-24">
      <div className="max-w-2xl mx-auto px-4 pt-6">
        <h1 className="font-headings font-bold text-ink text-2xl">
          {t('capture_lead') || 'Anfrage erfassen'}
        </h1>
        <p className="text-sm text-ink-muted mb-4">
          {t('capture_lead_sub')
            || 'Anfrage aus MyHammer, WhatsApp oder E-Mail einfügen — Kunde und Auftrag entstehen in einem Schritt.'}
        </p>

        <div className="card-lg mb-4">
          <label className="text-sm font-medium text-ink flex items-center gap-2 mb-2">
            <ClipboardPaste size={16} className="text-teal" />
            {t('paste_lead') || 'Anfrage hier einfügen'}
          </label>
          <textarea className="input w-full" rows={5} value={pasted}
                    onChange={(e) => setPasted(e.target.value)}
                    placeholder={'Name: Maria Gruber\nTel: +43 664 1112233\nBetreff: Bad sanieren\n1210 Wien'}
                    data-testid="lead-paste" />
          <button type="button" className="btn-secondary w-full mt-2 flex items-center justify-center gap-2"
                  onClick={applyParse} disabled={!pasted.trim()} data-testid="lead-parse">
            <Wand2 size={15} />{t('extract_fields') || 'Felder übernehmen'}
          </button>
          {parsed && (
            <p className="text-xs text-ink-muted mt-2 flex items-start gap-1">
              <Check size={13} className="mt-0.5 text-green-text shrink-0" />
              {t('lead_parse_note')
                || 'Vorschlag — bitte prüfen. Nicht erkannte Felder bleiben leer.'}
            </p>
          )}
        </div>

        {/* Every field is labelled, and the label is tied to its input with
            htmlFor/id. This form had none: it was placeholders only, with the
            required marker appended *inside* the placeholder — so the one cue
            that a field is mandatory disappeared the moment the user typed a
            character, and a screen reader announced nothing at all. */}
        <form onSubmit={submit} className="card-lg space-y-3" data-testid="lead-form">
          <Field id="lead-title-f" label={t('job_title')} required>
            <input id="lead-title-f" className="input w-full" required minLength={3}
                   value={form.title} onChange={(e) => set('title', e.target.value)}
                   data-testid="lead-title" />
          </Field>

          <div className="grid grid-cols-2 gap-3">
            <Field id="lead-source-f" label={t('lead_source')}>
              <select id="lead-source-f" className="input w-full" value={form.source}
                      onChange={(e) => set('source', e.target.value)}>
                {SOURCES.map((s) => <option key={s} value={s}>{t(`source_${s}`)}</option>)}
              </select>
            </Field>
            <Field id="lead-urgency-f" label={t('lead_urgency')}>
              <select id="lead-urgency-f" className="input w-full" value={form.urgency}
                      onChange={(e) => set('urgency', e.target.value)}>
                {URGENCY.map((u) => <option key={u} value={u}>{t(`urgency_${u}`)}</option>)}
              </select>
            </Field>
          </div>

          <Field id="lead-mode-f" label={t('lead_mode')}>
            <select id="lead-mode-f" className="input w-full" value={form.mode}
                    onChange={(e) => set('mode', e.target.value)}>
              <option value="simple">{t('mode_simple')}</option>
              <option value="project">{t('mode_project')}</option>
              <option value="recurring">{t('mode_recurring')}</option>
            </select>
          </Field>

          <div className="pt-2 border-t border-cream-dark">
            <p className="text-sm font-medium text-ink mb-2">{t('customer')}</p>
            <Field id="lead-cust-name-f" label={t('name')} required>
              <input id="lead-cust-name-f" className="input w-full" required
                     value={form.customer.name}
                     onChange={(e) => setCust('name', e.target.value)}
                     data-testid="lead-customer-name" />
            </Field>
            <div className="grid grid-cols-2 gap-3 mt-2">
              <Field id="lead-cust-email-f" label={t('email')}>
                <input id="lead-cust-email-f" className="input w-full" type="email"
                       value={form.customer.email}
                       onChange={(e) => setCust('email', e.target.value)} />
              </Field>
              <Field id="lead-cust-phone-f" label={t('phone')}>
                <input id="lead-cust-phone-f" className="input w-full" type="tel"
                       value={form.customer.phone}
                       onChange={(e) => setCust('phone', e.target.value)} />
              </Field>
            </div>
            <div className="mt-2">
              <Field id="lead-cust-street-f" label={t('pr_addr_street')}>
                <input id="lead-cust-street-f" className="input w-full" autoComplete="off"
                       value={form.customer.address}
                       onChange={(e) => setCust('address', e.target.value)}
                       data-testid="lead-customer-street" />
              </Field>
            </div>
            <div className="grid grid-cols-3 gap-3 mt-2">
              <Field id="lead-cust-plz-f" label={t('postal_code')}>
                <input id="lead-cust-plz-f" className="input w-full" inputMode={plzMode('AT')}
                       value={form.customer.postal_code}
                       onChange={(e) => setCust('postal_code', e.target.value)} />
              </Field>
              <div className="col-span-2">
                <Field id="lead-cust-city-f" label={t('city')}>
                  <input id="lead-cust-city-f" className="input w-full"
                         value={form.customer.city}
                         onChange={(e) => setCust('city', e.target.value)} />
                </Field>
              </div>
            </div>
          </div>

          <Field id="lead-desc-f" label={t('description')}>
            <textarea id="lead-desc-f" className="input w-full" rows={3}
                      value={form.description}
                      onChange={(e) => set('description', e.target.value)} />
          </Field>

          {error && (
            <div role="alert" className="flex items-start gap-2 text-sm text-red-warn" data-testid="lead-error">
              <AlertCircle size={16} className="mt-0.5 shrink-0" /><span>{error}</span>
            </div>
          )}
          <button type="submit" className="btn-primary w-full" disabled={saving || !ready}
                  data-testid="lead-save">
            {saving ? <Loader2 size={16} className="animate-spin mx-auto" />
                    : (t('create_job') || 'Kunde und Auftrag anlegen')}
          </button>
          {/* The endpoint reuses an existing customer when one matches, so
              capturing a repeat lead does not fork the customer record. */}
          <p className="text-xs text-ink-muted text-center">
            {t('lead_dedupe_note') || 'Bestehende Kunden werden erkannt und nicht doppelt angelegt.'}
          </p>
        </form>
      </div>
    </div>
  );
}

/** A label bound to its control, with the required marker outside the input
    so it survives the user typing. */
function Field({ id, label, required, children }) {
  return (
    <div>
      <label htmlFor={id} className="block text-xs font-medium text-ink-soft mb-1">
        {label}{required && <span className="text-red-warn ml-0.5" aria-hidden="true">*</span>}
      </label>
      {children}
    </div>
  );
}
