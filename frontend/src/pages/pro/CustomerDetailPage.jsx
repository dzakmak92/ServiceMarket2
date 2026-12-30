import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams, useNavigate } from 'react-router-dom';
import api, { formatError } from '../../api/client';
import { toast } from 'sonner';
import { useLang } from '../../contexts/LangContext';
import { statusLabel } from '../../utils/jobStatus';
import { fmtEur, fmtDate } from '../../utils/money';
import {
  ArrowLeft, Loader2, AlertCircle, Mail, Phone, MapPin, Building2, User,
  Briefcase, Receipt,
} from 'lucide-react';
import { useWide } from './arbeit/ui';
import { Dialog } from './kunden/ui';
import { CustomerEditForm, DeleteBox } from './kunden/CustomerEdit';
import KundeAkteDesk from './kunden/KundeAkteDesk';
import useCustomerFile from './kunden/useCustomerFile';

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
  /* The desk's Kundenakte reads jobs, invoices and /activity itself; the
     phone layout keeps its own two lists below. */
  const file = useCustomerFile(wide ? customerId : null);
  const [editing, setEditing] = useState(false);

  const [customer, setCustomer] = useState(null);
  const [vies, setVies] = useState(null);       // last VIES answer, this visit
  const [checking, setChecking] = useState(false);
  const [form, setForm] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [invoices, setInvoices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [confirmDelete, setConfirmDelete] = useState(false);

  const load = useCallback(async () => {
    setLoading(true); setError('');
    try {
      const { data } = await api.get(`/api/customers/${customerId}`);
      setCustomer(data);
      setForm({
        type: data.type || 'private',
        name: data.name || '',
        company_name: data.company_name || '',
        contact_person: data.contact_person || '',
        email: data.email || '',
        phone: data.phone || '',
        address: data.address || '',
        postal_code: data.postal_code || '',
        city: data.city || '',
        vat_id: data.vat_id || '',
        country: data.country || 'AT',
        is_bauleister: !!data.is_bauleister,
        notes: data.notes || '',
      });
      // Their history, from the list endpoints that already filter by customer.
      const [j, i] = await Promise.all([
        api.get('/api/jobs', { params: { customer_id: customerId, limit: 100 } })
          .catch(() => ({ data: { jobs: [] } })),
        api.get('/api/invoices', { params: { customer_id: customerId, limit: 100 } })
          .catch(() => ({ data: { invoices: [] } })),
      ]);
      setJobs(j.data.jobs || []);
      setInvoices(i.data.invoices || []);
    } catch (e) {
      setError(formatError(e));
    } finally {
      setLoading(false);
    }
  }, [customerId]);

  useEffect(() => { load(); }, [load]);

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  const save = async (e) => {
    e.preventDefault();
    setSaving(true); setError('');
    try {
      // Empty strings are sent as null so a field can be cleared. Omitting
      // them would make "delete this phone number" impossible — PATCH drops
      // what it is not sent.
      const body = Object.fromEntries(
        Object.entries(form).map(([k, v]) => [k, v === '' ? null : v]));
      const { data } = await api.patch(`/api/customers/${customerId}`, body);
      setCustomer(data);
      /* Saving redrew the header with the new name and changed nothing else,
         so on a page where the form is already filled in there was no way to
         tell a successful save from a press that did nothing. */
      toast.success(t('customer_saved'));
      setEditing(false);
    } catch (e2) {
      setError(formatError(e2));
    } finally { setSaving(false); }
  };

  /* Ask the EU's VIES register. "unavailable" is common (member-state
     registers go offline) and changes nothing on the record. */
  const checkVat = async () => {
    setChecking(true); setError(''); setVies(null);
    try {
      const { data } = await api.post(`/api/customers/${customerId}/check-vat`);
      setVies(data);
      if (data.customer) setCustomer(data.customer);
    } catch (e) {
      setError(formatError(e));
    } finally { setChecking(false); }
  };

  const remove = async () => {
    setSaving(true); setError('');
    try {
      await api.delete(`/api/customers/${customerId}`);
      navigate('/customers', { replace: true });
    } catch (e) {
      setError(formatError(e));
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-cream flex items-center justify-center">
        <Loader2 size={26} className="text-teal animate-spin" />
      </div>
    );
  }
  if (!customer || !form) {
    return (
      <div className="min-h-screen bg-cream p-6">
        <div className="card-lg text-center" data-testid="customer-detail-missing">
          <AlertCircle size={26} className="text-red-warn mx-auto mb-2" />
          <p className="text-ink">{error || t('customer_not_found')}</p>
          <Link to="/customers" className="btn-secondary mt-4 inline-flex">
            <ArrowLeft size={14} /> {t('customers')}
          </Link>
        </div>
      </div>
    );
  }

  const editForm = (
    <CustomerEditForm form={form} set={set} customer={customer} vies={vies} checking={checking}
                      onCheck={checkVat} onSave={save} saving={saving} t={t} lang={lang} bare={wide} />
  );
  const deleteBox = (
    <DeleteBox confirm={confirmDelete} setConfirm={setConfirmDelete} onRemove={remove}
               saving={saving} t={t} bare={wide} />
  );

  if (wide) {
    return (
      <div className="min-h-screen bg-cream pb-12">
        <KundeAkteDesk customer={customer} file={file} t={t} error={editing ? '' : error}
                       onEdit={() => { setError(''); setEditing(true); }}
                       onEstimate={() => navigate(`/estimate?customer=${customer.id}`)} />
        {editing && (
          <Dialog title={t('rsc_edit_title')} sub={customer.company_name || customer.name}
                  onClose={() => { setEditing(false); setConfirmDelete(false); }}
                  testid="customer-edit-dialog" t={t} wide>
            {error && (
              <div className="mb-3 flex items-start gap-2 text-[13px] text-red-warn" data-testid="customer-detail-error">
                <AlertCircle size={16} className="mt-0.5 shrink-0" /><span>{error}</span>
              </div>
            )}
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
        <Link to="/customers"
              className="text-sm text-ink-muted hover:text-ink inline-flex items-center gap-1 mb-3">
          <ArrowLeft size={14} /> {t('customers')}
        </Link>

        <div className="card-lg mb-4">
          <div className="flex items-start gap-3">
            <div className="text-teal mt-0.5">
              {customer.type === 'business' ? <Building2 size={20} /> : <User size={20} />}
            </div>
            <div className="min-w-0 flex-1">
              <h1 className="font-headings font-bold text-ink text-xl truncate">
                {customer.company_name || customer.name}
              </h1>
              <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm text-ink-muted">
                {customer.email && (
                  <a href={`mailto:${customer.email}`} className="flex items-center gap-1 hover:text-teal">
                    <Mail size={13} /> {customer.email}
                  </a>
                )}
                {customer.phone && (
                  <a href={`tel:${customer.phone}`} className="flex items-center gap-1 hover:text-teal">
                    <Phone size={13} /> {customer.phone}
                  </a>
                )}
                {(customer.city || customer.postal_code) && (
                  <span className="flex items-center gap-1">
                    <MapPin size={13} /> {[customer.postal_code, customer.city].filter(Boolean).join(' ')}
                  </span>
                )}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3 mt-4 pt-3 border-t border-cream-dark text-center">
            <div>
              <div className="font-headings font-bold text-ink">{customer.jobs_count ?? jobs.length}</div>
              <div className="text-[11px] text-ink-muted">{t('cust_jobs')}</div>
            </div>
            <div>
              <div className="font-headings font-bold text-ink" data-testid="customer-ltv">
                {fmtEur(customer.lifetime_value)}
              </div>
              <div className="text-[11px] text-ink-muted">{t('cust_lifetime_value')}</div>
            </div>
            <div>
              <div className="font-headings font-bold text-ink">{fmtDate(customer.last_job_at)}</div>
              <div className="text-[11px] text-ink-muted">{t('cust_last_job')}</div>
            </div>
          </div>
        </div>

        {error && (
          <div className="card mb-3 flex items-start gap-2 text-sm text-red-warn"
               data-testid="customer-detail-error">
            <AlertCircle size={16} className="mt-0.5 shrink-0" /><span>{error}</span>
          </div>
        )}

        {editForm}

        {jobs.length > 0 && (
          <div className="card-lg mb-4">
            <p className="text-xs uppercase font-bold text-ink-muted tracking-wider mb-2 flex items-center gap-1.5">
              <Briefcase size={12} /> {t('cust_jobs')}
            </p>
            <div className="divide-y divide-cream-dark" data-testid="customer-jobs">
              {jobs.map((j) => (
                <Link key={j.id} to={`/projects/${j.id}`}
                      className="flex items-center justify-between gap-3 py-2 group">
                  <span className="min-w-0 truncate text-sm text-ink group-hover:text-teal">
                    {j.job_number ? `${j.job_number} · ` : ''}{j.title}
                  </span>
                  <span className="text-xs text-ink-muted shrink-0">{statusLabel(j.status, t, j)}</span>
                </Link>
              ))}
            </div>
          </div>
        )}

        {invoices.length > 0 && (
          <div className="card-lg mb-4">
            <p className="text-xs uppercase font-bold text-ink-muted tracking-wider mb-2 flex items-center gap-1.5">
              <Receipt size={12} /> {t('invoices')}
            </p>
            <div className="divide-y divide-cream-dark" data-testid="customer-invoices">
              {invoices.map((i) => (
                <div key={i.id} className="flex items-center justify-between gap-3 py-2">
                  <span className="min-w-0 truncate text-sm text-ink">
                    {i.invoice_number || t('myinv_status_draft')} · {fmtDate(i.issue_date)}
                  </span>
                  <span className="text-sm text-ink shrink-0">{fmtEur(i.gross_total)}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {deleteBox}
      </div>
    </div>
  );
}
