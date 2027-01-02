import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useLocation, useParams, useNavigate } from 'react-router-dom';
import api, { formatError } from '../../api/client';
import { toast } from 'sonner';
import { useLang } from '../../contexts/LangContext';
import LoadError from '../../components/LoadError';
import useBusy from '../../hooks/useBusy';
import useUnsavedGuard from '../../hooks/useUnsavedGuard';
import { showError, focusFirstError } from '../../utils/showError';
import { fmtEur, fmtDate } from '../../utils/money';
import {
  ArrowLeft, Loader2, AlertCircle, Mail, Phone, MapPin, Building2, User,
  BarChart3, CircleAlert, History,
} from 'lucide-react';
import { useWide, FigGrid } from './arbeit/ui';
import { Dialog } from './kunden/ui';
import { CustomerEditForm, DeleteBox } from './kunden/CustomerEdit';
import KundeAkteDesk from './kunden/KundeAkteDesk';
import useCustomerFile from './kunden/useCustomerFile';
import ContactStrip from './kunden/ContactStrip';
import { FileTimeline, Points, useFileView } from './kunden/FileView';
import { FILE_TABS, yearBars } from './kunden/kundenLogic';
import ListBack from './kunden/ListBack';
import { YearBars, MainContact } from './kunden/CustomerBits';
import { addressLine, mapsHref } from './kunden/contact';

const HEAD = 'text-xs uppercase font-bold text-ink-muted tracking-wider mb-2 flex items-center gap-1.5';

const formOf = (c) => ({
  type: c.type || 'private',
  name: c.name || '',
  company_name: c.company_name || '',
  contact_person: c.contact_person || '',
  email: c.email || '',
  phone: c.phone || '',
  address: c.address || '',
  postal_code: c.postal_code || '',
  city: c.city || '',
  vat_id: c.vat_id || '',
  country: c.country || 'AT',
  is_bauleister: !!c.is_bauleister,
  notes: c.notes || '',
});

/**
 * One customer: the record, their history, and the ability to correct it.
 *
 * GET, PATCH and DELETE on /api/customers/{id} have all existed and none of
 * them was called from anywhere. A customer could be created and after that
 * never touched — a typo in a UID went in permanently, an address that
 * changed could not be updated, and a duplicate created before the dedupe
 * check was tightened could not be got rid of.
 *
 * The UID is the field that makes this more than tidiness: §13b reverse
 * charge on construction work turns on it, so a wrong one is a wrong invoice.
 *
 * Deletion is soft, and says so. Invoices hold a foreign key to this row and
 * carry a seven-to-ten year retention obligation, so "delete" here means
 * "stop showing me this customer", not "erase them" — and a user who is not
 * told that has been misled about what the button did.
 */
export default function CustomerDetailPage() {
  const { customerId } = useParams();
  const navigate = useNavigate();
  const { t, lang } = useLang();
  const wide = useWide();
  const file = useCustomerFile(customerId);
  const view = useFileView(file, t);
  const bars = useMemo(() => yearBars(file.act?.paid_by_year || [], view.year), [file.act, view.year]);
  const [fileTab, setFileTab] = useState('all');
  /* "beim Kunden ergänzen" on an invoice draft: after saving, back to it. */
  const { fixFor: fix = null, fromList } = useLocation().state || {};
  const [editing, setEditing] = useState(!!fix);

  const [customer, setCustomer] = useState(null);
  const [vies, setVies] = useState(null);       // last VIES answer, this visit
  const [checking, setChecking] = useState(false);
  const [form, setForm] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, once] = useBusy();
  const [loadError, setLoadError] = useState(null);
  const [error, setError] = useState('');
  const [confirmDelete, setConfirmDelete] = useState(false);

  const load = useCallback(async () => {
    setLoading(true); setLoadError(null);
    try {
      const { data } = await api.get(`/api/customers/${customerId}`);
      setCustomer(data);
      setForm(formOf(data));
    } catch (e) {
      setLoadError(e);
    } finally {
      setLoading(false);
    }
  }, [customerId]);

  useEffect(() => { load(); }, [load]);

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  const dirty = useMemo(() => !!customer && !!form
    && JSON.stringify(form) !== JSON.stringify(formOf(customer)), [customer, form]);
  const leave = useUnsavedGuard(dirty);

  const save = (e) => {
    e.preventDefault();
    once(async () => {
      setError('');
      try {
        // Empty strings are sent as null so a field can be cleared. Omitting
        // them would make "delete this phone number" impossible — PATCH drops
        // what it is not sent.
        const body = Object.fromEntries(
          Object.entries(form).map(([k, v]) => [k, v === '' ? null : v]));
        const { data } = await api.patch(`/api/customers/${customerId}`, body);
        leave();
        setCustomer(data);
        setForm(formOf(data));
        /* Saving redrew the header with the new name and changed nothing else,
           so on a page where the form is already filled in there was no way to
           tell a successful save from a press that did nothing. */
        toast.success(t('customer_saved'));
        setEditing(false);
        if (fix) navigate(-1);
      } catch (e2) {
        setError(showError(e2));
        focusFirstError();
      }
    });
  };

  /* Ask the EU's VIES register. "unavailable" is common (member-state
     registers go offline) and changes nothing on the record. */
  const checkVat = async () => {
    setChecking(true); setVies(null);
    try {
      const { data } = await api.post(`/api/customers/${customerId}/check-vat`);
      setVies(data);
      if (data.customer) setCustomer(data.customer);
    } catch (e) {
      showError(e);
    } finally { setChecking(false); }
  };

  const remove = () => once(async () => {
    try {
      await api.delete(`/api/customers/${customerId}`);
      leave();
      if (fromList) navigate(-1); else navigate('/customers', { replace: true });
    } catch (e) {
      showError(e);
    }
  });

  if (loading) {
    return (
      <div className="min-h-screen bg-cream flex items-center justify-center">
        <Loader2 size={26} className="text-teal animate-spin" />
      </div>
    );
  }
  if (loadError && loadError.response?.status !== 404) {
    return (
      <div className="min-h-screen bg-cream p-4 pt-6">
        <LoadError error={loadError} title={t('kd_cust_failed')} onRetry={load} className="max-w-3xl mx-auto" />
      </div>
    );
  }
  if (!customer || !form) {
    return (
      <div className="min-h-screen bg-cream p-6">
        <div className="card-lg text-center" data-testid="customer-detail-missing">
          <AlertCircle size={26} className="text-red-warn mx-auto mb-2" />
          <p className="text-ink">{loadError ? formatError(loadError) : t('customer_not_found')}</p>
          <ListBack className="btn-secondary mt-4 inline-flex">
            <ArrowLeft size={14} /> {t('customers')}
          </ListBack>
        </div>
      </div>
    );
  }

  const editForm = (
    <CustomerEditForm form={form} set={set} customer={customer} vies={vies} checking={checking}
                      onCheck={checkVat} onSave={save} saving={saving} error={error} t={t} lang={lang} bare={wide} />
  );
  const deleteBox = (
    <DeleteBox confirm={confirmDelete} setConfirm={setConfirmDelete} onRemove={remove}
               saving={saving} t={t} bare={wide} />
  );

  const backToInvoice = fix && (
    <Link to={fix} onClick={(e) => { e.preventDefault(); navigate(-1); }} data-testid="customer-back-invoice"
          className="inline-flex items-center gap-1 min-h-[44px] text-sm font-semibold text-teal">
      <ArrowLeft size={15} /> {t('settings_back_to_invoice')}
    </Link>
  );

  if (wide) {
    return (
      <div className="min-h-screen bg-cream pb-12">
        {fix && <div className="px-6 xl:px-8 max-w-[1500px] mx-auto">{backToInvoice}</div>}
        <KundeAkteDesk customer={customer} file={file} t={t}
                       onEdit={() => { setError(''); setEditing(true); }}
                       onEstimate={() => navigate(`/estimate?customer=${customer.id}`)} />
        {editing && (
          <Dialog title={t('rsc_edit_title')} sub={customer.company_name || customer.name}
                  onClose={() => { setEditing(false); setConfirmDelete(false); setError(''); setForm(formOf(customer)); }}
                  testid="customer-edit-dialog" t={t} wide dirty={dirty}>
            {editForm}
            <div className="mt-5 pt-4 border-t border-cream-dark">{deleteBox}</div>
          </Dialog>
        )}
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-cream pb-28">
      <div className="max-w-3xl mx-auto px-4 pt-6">
        {backToInvoice || (
          <ListBack data-testid="kakte-back"
                    className="text-sm text-ink-muted hover:text-ink inline-flex items-center gap-1 min-h-[44px] pr-3 -mt-2">
            <ArrowLeft size={14} /> {t('customers')}
          </ListBack>
        )}

        <div className="card-lg mb-4">
          <div className="flex items-start gap-3">
            <div className="text-teal mt-0.5">
              {customer.type === 'business' ? <Building2 size={20} /> : <User size={20} />}
            </div>
            <div className="min-w-0 flex-1">
              <h1 className="font-headings font-bold text-ink text-xl break-words" data-testid="kakte-name">
                {customer.company_name || customer.name}
              </h1>
              <div className="mt-1 text-sm text-ink-muted [&>a]:flex [&>a]:items-center [&>a]:gap-1.5 [&>a]:min-h-[44px] [&_svg]:shrink-0">
                {customer.email && (
                  <a href={`mailto:${customer.email}`} className="hover:text-teal">
                    <Mail size={13} /> <span className="min-w-0 break-all">{customer.email}</span>
                  </a>
                )}
                {customer.phone && (
                  <a href={`tel:${customer.phone}`} className="hover:text-teal">
                    <Phone size={13} /> {customer.phone}
                  </a>
                )}
                {addressLine(customer) && (
                  <a href={mapsHref(customer)} target="_blank" rel="noreferrer" className="hover:text-teal"
                     data-testid="customer-address">
                    <MapPin size={13} /> <span className="min-w-0 break-words">{addressLine(customer)}</span>
                  </a>
                )}
              </div>
            </div>
          </div>

          {(customer.contact_person || (customer.company_name && customer.name !== customer.company_name)) && (
            <MainContact c={customer} t={t} className="mt-2" />
          )}

          <ContactStrip c={customer} t={t} onEstimate={() => navigate(`/estimate?customer=${customer.id}`)} className="mt-3 -mx-2" />

          <div className="mt-4">
            {!file.loading && !file.act
              ? <LoadError compact error={file.error} title={t('kd_figs_failed')} onRetry={file.reload} />
              : <FigGrid testid="kakte-strip" items={view.strip} stacked />}
          </div>

          <div className="grid grid-cols-3 gap-3 mt-4 pt-3 border-t border-cream-dark text-center">
            <div>
              <div className="font-headings font-bold text-ink">{customer.jobs_count ?? file.jobs.length}</div>
              <div className="text-[12px] leading-4 text-ink-muted">{t('cust_jobs')}</div>
            </div>
            <div>
              <div className="font-headings font-bold text-ink" data-testid="customer-ltv">
                {fmtEur(customer.lifetime_value)}
              </div>
              <div className="text-[12px] leading-4 text-ink-muted">{t('cust_lifetime_value')}</div>
            </div>
            <div>
              <div className="font-headings font-bold text-ink">{fmtDate(customer.last_job_at)}</div>
              <div className="text-[12px] leading-4 text-ink-muted">{t('cust_last_job')}</div>
            </div>
          </div>
        </div>

        {view.points.length > 0 && (
          <div className="card-lg mb-4" data-testid="kakte-points">
            <p className={HEAD}><CircleAlert size={12} /> {t('rsc_points')}</p>
            <Points points={view.points} loading={file.loading} t={t} />
          </div>
        )}

        {bars.some((b) => b.paid > 0) && (
          <div className="card-lg mb-4" data-testid="kakte-years">
            <p className={HEAD}><BarChart3 size={12} /> {t('rsc_by_year')}</p>
            <p className="text-[12px] text-ink-muted mb-2">{t('rsc_by_year_sub')} · €</p>
            <YearBars bars={bars} />
          </div>
        )}

        {editForm}

        <div className="card-lg mb-4 !px-4">
          <p className={HEAD}><History size={12} /> {t('rsc_file')}</p>
          <div className="-mx-4 flex gap-2 overflow-x-auto px-4 py-2" style={{ scrollbarWidth: 'none' }}
               role="tablist" data-testid="kakte-tab">
            {FILE_TABS.map((k) => (
              <button key={k} type="button" role="tab" aria-selected={fileTab === k} onClick={() => setFileTab(k)}
                      data-testid={`kakte-tab-${k}`}
                      className={`${fileTab === k ? 'chip-active' : 'chip'} shrink-0 whitespace-nowrap`}>
                {t(`rsc_ft_${k}`)}
                {k !== 'all' && view.counts[k] > 0 && <span className="ml-1.5 tabular-nums opacity-80">{view.counts[k]}</span>}
              </button>
            ))}
          </div>
          {file.error && <LoadError compact error={file.error} title={t('kd_file_failed')} onRetry={file.reload} />}
          {file.loading
            ? <div className="flex justify-center py-8"><Loader2 size={22} className="text-teal animate-spin" /></div>
            : !file.failed && <FileTimeline events={view.events} tab={fileTab} t={t} phone />}
        </div>

        {deleteBox}
      </div>
    </div>
  );
}
