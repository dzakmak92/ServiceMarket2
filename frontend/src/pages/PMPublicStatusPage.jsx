import React, { useEffect, useState, useCallback } from 'react';
import { useParams } from 'react-router-dom';
import api, { apiBase } from '../api/client';
import { useLang } from '../contexts/LangContext';
import { fmtEur, fmtDateLong as fmtDate } from '../utils/money';
import {
  Loader2, AlertCircle, CheckCircle2, Clock, BookOpen, ShieldCheck,
  FileSignature, Receipt, Hammer, MapPin, Mail, Phone, Check, X, FileDown,
} from 'lucide-react';

/**
 * What the customer sees.
 *
 * The only screen in the product addressed to the person paying, reached by a
 * link with no login. It was written against the marketplace's payload and
 * read `data.title`, `data.progress_pct`, `data.pro`, `data.change_orders`,
 * `data.payments`, `data.financials` and `data.diary_recent` — none of which
 * the API returned — and never touched `data.quotes` at all. So the customer
 * could not see who was doing their work, what it would cost, or say yes:
 * `POST /api/portal/{token}/quotes/{id}/accept` was mounted, correct, and had
 * no caller anywhere in the frontend. Acceptance could only be recorded by the
 * tradesperson on the customer's behalf.
 *
 * Everything below reads the shape `get_by_share_token` actually returns.
 */


const TIER_LABEL = { basic: 'tier_basic', standard: 'tier_standard', premium: 'tier_premium' };

// Mirrors services/decisions.py.
const CLOSED_JOB = ['cancelled', 'closed'];
const ABNAHME_JOB = ['in_progress', 'completed', 'invoiced'];

export default function PMPublicStatusPage() {
  const { shareToken } = useParams();
  const { t } = useLang();
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(null);
  const [name, setName] = useState('');
  const [note, setNote] = useState('');

  const load = useCallback(() => (
    api.get(`/api/portal/${shareToken}`)
      .then((r) => { setData(r.data); setError(''); })
      .catch((e) => setError(e?.response?.data?.detail || t('portal_link_invalid')))
      .finally(() => setLoading(false))
  ), [shareToken, t]);

  useEffect(() => { load(); }, [load]);

  const act = async (fn, key) => {
    setBusy(key);
    try { await fn(); await load(); }
    catch (e) {
      /* 409: the offer changed since this page loaded. Fetch the current
         version so the customer sees what they would now be agreeing to,
         then say why the click did nothing. */
      if (e?.response?.status === 409) await load();
      setError(e?.response?.data?.detail || t('generic_error'));
    }
    finally { setBusy(null); }
  };

  if (loading) return (
    <div className="min-h-screen bg-cream flex items-center justify-center">
      <Loader2 size={28} className="text-teal animate-spin" />
    </div>
  );

  if (!data) return (
    <div className="min-h-screen bg-cream flex items-center justify-center p-4">
      <div className="card-lg max-w-md text-center" data-testid="pm-public-not-found">
        <AlertCircle size={32} className="text-red-warn mx-auto mb-2" />
        <h1 className="font-headings font-bold text-ink text-xl">{t('portal_link_invalid_title')}</h1>
        <p className="text-sm text-ink-muted mt-1">{error}</p>
      </div>
    </div>
  );

  const job = data.job || {};
  const pro = data.pro || {};
  const progress = data.progress || {};
  const quotes = data.quotes || [];
  const cos = data.change_orders || [];
  const invoices = data.invoices || [];
  const diary = data.diary || [];

  // A private customer sees gross prices (PAngV / PrAG); a business, net.
  const business = data.customer_type === 'business';
  const accepted = quotes.find((q) => q.status === 'accepted');
  const openQuotes = quotes.filter((q) => q.status !== 'accepted' && q.status !== 'expired');
  const expiredQuotes = quotes.filter((q) => q.status === 'expired');
  const pendingCos = cos.filter((c) => c.status === 'sent');
  // The server refuses these anyway; the page should not offer them first.
  const jobClosed = CLOSED_JOB.includes(job.status);
  const abnahmeOpen = ABNAHME_JOB.includes(job.status);
  const canDecide = !jobClosed && ((!accepted && openQuotes.length > 0) || pendingCos.length > 0);
  const signer = name.trim();
  const decidedBy = (subject, id) => (data.decisions || [])
    .filter((d) => d.subject === subject && d.subject_id === String(id) && d.typed_name)
    .slice(-1)[0];

  // A binding yes needs a name and a second look at the amount. "Kunde" was
  // sent in place of an empty name, which recorded nobody.
  const hasName = () => {
    if (signer.length >= 2) return true;
    setError(t('portal_name_needed'));
    document.getElementById('portal-name')?.focus();
    return false;
  };
  const confirmed = (key, number, amount) => {
    if (!hasName()) return false;
    return window.confirm(t(key).replace('{n}', number || '').replace('{a}', fmtEur(amount)));
  };
  const decidedCos = cos.filter((c) => c.status !== 'sent');
  // Only what can actually be paid: a cancelled invoice and its Storno both
  // carried an "outstanding" amount and were added up as if they were owed.
  const outstanding = invoices
    .filter((i) => i.payable !== false && !i.cancelled && i.type !== 'storno')
    .reduce((s, i) => s + Number(i.outstanding || 0), 0);

  return (
    <div className="min-h-screen bg-cream pb-16" data-testid="pm-public-page">
      <header className="bg-paper border-b border-sm-border py-3">
        <div className="page-container max-w-3xl flex items-center gap-2">
          <Hammer size={18} className="text-teal" />
          <p className="text-sm font-headings font-bold text-ink truncate">
            {pro.business_name || 'ServiceMarket'}
          </p>
          <span className="ml-auto inline-flex items-center gap-1 text-[10px] uppercase font-bold tracking-wider text-ink-muted flex-shrink-0">
            <ShieldCheck size={11} /> {t('portal_secure')}
          </span>
        </div>
      </header>

      <main className="page-container py-6 max-w-3xl space-y-4">
        <div>
          <p className="text-xs uppercase font-bold text-ink-muted tracking-wider">
            {job.job_number}
          </p>
          <h1 className="text-3xl font-headings font-bold text-ink mt-1">{job.title}</h1>
          {(job.site_address || job.site_city) && (
            <p className="text-sm text-ink-muted mt-1 inline-flex items-center gap-1">
              <MapPin size={12} /> {job.site_address} {job.site_postal_code} {job.site_city}
            </p>
          )}
        </div>

        {/* The pro's own line for the customer, set on the job's share tab. */}
        {job.customer_status_note && (
          <section className="card-lg border-l-4 border-teal" data-testid="portal-status-note">
            <p className="text-[10px] uppercase font-bold text-ink-muted tracking-wider mb-1">
              {t('pa_portal_note_title')}
            </p>
            <p className="text-sm text-ink whitespace-pre-wrap">{job.customer_status_note}</p>
          </section>
        )}

        {/* Who is doing the work. A customer asked to approve money should not
            have to guess who is asking. */}
        <section className="card-lg" data-testid="portal-pro">
          <p className="text-[10px] uppercase font-bold text-ink-muted tracking-wider mb-2">
            {t('portal_your_pro')}
          </p>
          <p className="font-headings font-bold text-ink">{pro.business_name || '—'}</p>
          <p className="text-sm text-ink-soft">
            {pro.business_address} {pro.business_postal_code} {pro.business_city}
          </p>
          {pro.vat_id && <p className="text-xs text-ink-muted mt-0.5">UID: {pro.vat_id}</p>}
          <div className="flex flex-wrap items-center gap-2 mt-3">
            {pro.email && (
              <a href={`mailto:${pro.email}`} className="btn-ghost text-xs">
                <Mail size={11} /> {pro.email}
              </a>
            )}
            {pro.phone && (
              <a href={`tel:${pro.phone}`} className="btn-ghost text-xs">
                <Phone size={11} /> {pro.phone}
              </a>
            )}
          </div>
        </section>

        <section className="card-lg" data-testid="portal-progress">
          <div className="flex items-baseline justify-between">
            <p className="text-[10px] uppercase font-bold text-ink-muted tracking-wider">
              {t('portal_progress')}
            </p>
            <p className="text-2xl font-headings font-bold text-ink">{progress.pct || 0}%</p>
          </div>
          <div className="h-2 bg-cream-deep rounded-full overflow-hidden mt-2">
            <div className="h-full bg-teal transition-all" style={{ width: `${progress.pct || 0}%` }} />
          </div>
          <p className="text-xs text-ink-muted mt-2">
            {progress.tasks_done || 0}/{progress.tasks_total || 0} {t('portal_steps_done')}
            {job.scheduled_start && ` · ${t('starts_on')} ${fmtDate(job.scheduled_start)}`}
          </p>
        </section>

        {jobClosed && (
          <p className="card-lg text-sm text-ink-soft" data-testid="portal-job-closed">
            {t('portal_job_closed')}
          </p>
        )}

        {/* One name for every decision on the page: it is the signature, kept
            with time, address and browser as the record of who agreed. */}
        {(canDecide || (abnahmeOpen && !job.abnahme_at)) && (
          <section className="card-lg" data-testid="portal-sign">
            <label htmlFor="portal-name" className="block text-xs font-medium text-ink-soft mb-1">
              {t('portal_your_name')}<span className="text-red-warn ml-0.5" aria-hidden="true">*</span>
            </label>
            <input
              id="portal-name"
              className="input w-full"
              value={name}
              autoComplete="name"
              onChange={(e) => { setName(e.target.value); setError(''); }}
              data-testid="portal-abnahme-name"
            />
            <p className="text-[11px] text-ink-muted mt-1.5">{t('portal_sign_hint')}</p>
          </section>
        )}

        {(openQuotes.length > 0 || accepted || expiredQuotes.length > 0) && (
          <section className="space-y-3" data-testid="portal-quotes">
            <p className="text-[10px] uppercase font-bold text-ink-muted tracking-wider">
              {t('portal_your_quote')}
            </p>
            {accepted && (
              <QuoteCard q={accepted} t={t} accepted decision={decidedBy('quote', accepted.id)} />
            )}
            {openQuotes.map((q) => (
              <QuoteCard
                key={q.id}
                q={q}
                t={t}
                busy={busy === `q${q.id}`}
                disabled={!!accepted || jobClosed}
                /* What was on screen goes with the "yes": if the business
                   changed the offer since this page loaded, the server
                   refuses rather than binding the customer to a price they
                   never saw. The typed name is the signature. */
                onAccept={() => confirmed('portal_confirm_accept', q.quote_number, q.gross_total) && act(
                  () => api.post(`/api/portal/${shareToken}/quotes/${q.id}/accept`,
                    { name: signer, version: q.version, gross_total: Number(q.gross_total) }),
                  `q${q.id}`)}
                onReject={() => act(
                  () => api.post(`/api/portal/${shareToken}/quotes/${q.id}/reject`,
                                 { reason: '', name: signer || undefined }),
                  `q${q.id}`)}
              />
            ))}
            {expiredQuotes.map((q) => <QuoteCard key={q.id} q={q} t={t} expired />)}
          </section>
        )}

        {pendingCos.length > 0 && (
          <section className="space-y-2" data-testid="portal-change-orders">
            <p className="text-[10px] uppercase font-bold text-ink-muted tracking-wider">
              {t('portal_extras_pending')}
            </p>
            {pendingCos.map((c) => (
              <div key={c.id} className="card-lg border-amber/40 bg-amber/5">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="font-semibold text-ink">{c.co_number} · {c.title}</p>
                    {c.description && (
                      <p className="text-sm text-ink-soft whitespace-pre-wrap mt-1">{c.description}</p>
                    )}
                  </div>
                  <CoPrice c={c} t={t} business={business} />
                </div>
                {!jobClosed && <div className="flex gap-2 mt-3">
                  <button
                    className="btn-primary text-sm flex-1"
                    disabled={busy === `c${c.id}`}
                    onClick={() => confirmed('portal_confirm_approve', c.co_number,
                                             business ? c.net_amount : (c.gross_amount ?? c.net_amount)) && act(
                      () => api.post(`/api/portal/${shareToken}/change-orders/${c.id}/approve`,
                                     { name: signer }),
                      `c${c.id}`)}
                    data-testid={`portal-co-approve-${c.id}`}
                  >
                    <Check size={14} /> {t('portal_approve')}
                  </button>
                  <button
                    className="btn-ghost text-sm"
                    disabled={busy === `c${c.id}`}
                    onClick={() => hasName() && act(
                      () => api.post(`/api/portal/${shareToken}/change-orders/${c.id}/reject`,
                                     { name: signer }),
                      `c${c.id}`)}
                    data-testid={`portal-co-reject-${c.id}`}
                  >
                    <X size={14} /> {t('portal_decline')}
                  </button>
                </div>}
              </div>
            ))}
          </section>
        )}

        {decidedCos.length > 0 && (
          <section className="card-lg" data-testid="portal-extras-decided">
            <p className="text-[10px] uppercase font-bold text-ink-muted tracking-wider mb-2">
              {t('portal_extras_decided')}
            </p>
            <ul className="space-y-1.5">
              {decidedCos.map((c) => (
                <li key={c.id} className="flex items-center justify-between gap-2 text-sm">
                  <span className="text-ink-soft truncate">
                    {c.co_number} · {c.title}
                    {c.approved_by && (
                      <span className="block text-[11px] text-ink-muted">
                        {t('portal_decided_by').replace('{n}', c.approved_by)
                          .replace('{d}', c.decided_at ? fmtDate(c.decided_at) : '')}
                      </span>
                    )}
                  </span>
                  <span className="flex items-center gap-2 whitespace-nowrap">
                    <span className="text-ink">{fmtEur(business ? c.net_amount : (c.gross_amount ?? c.net_amount))}</span>
                    <span className={`text-[9px] uppercase font-bold px-1.5 py-0.5 rounded-full ${
                      c.status === 'rejected'
                        ? 'bg-red-warn/15 text-red-text'
                        : 'bg-green-pos/15 text-green-text'}`}>
                      {t(`pm_co_status_${c.status}`)}
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          </section>
        )}

        {invoices.length > 0 && (
          <section className="card-lg" data-testid="portal-invoices">
            <div className="flex items-center gap-2 mb-2 flex-wrap">
              <Receipt size={14} className="text-teal" />
              <p className="text-[10px] uppercase font-bold text-ink-muted tracking-wider">
                {t('portal_invoices')}
              </p>
              {outstanding > 0 && (
                <span className="ml-auto text-xs text-amber-deep font-semibold">
                  {t('portal_outstanding')}: {fmtEur(outstanding)}
                </span>
              )}
            </div>
            <ul className="divide-y divide-sm-border">
              {invoices.map((i) => (
                <PortalInvoice key={i.id || i.invoice_number} i={i} t={t} shareToken={shareToken} />
              ))}
            </ul>
          </section>
        )}

        {diary.length > 0 && (
          <section className="card-lg" data-testid="portal-diary">
            <div className="flex items-center gap-2 mb-2">
              <BookOpen size={14} className="text-teal" />
              <p className="text-[10px] uppercase font-bold text-ink-muted tracking-wider">
                {t('portal_diary')}
              </p>
            </div>
            <ul className="space-y-2.5">
              {diary.map((d, i) => (
                <li key={i} className="flex items-start gap-3">
                  <span className="text-[11px] text-ink-muted whitespace-nowrap mt-0.5 w-20 flex-shrink-0">
                    {fmtDate(d.entry_date)}
                  </span>
                  <span className="text-sm text-ink">{d.text}</span>
                </li>
              ))}
            </ul>
          </section>
        )}

        <section className="card-lg" data-testid="portal-abnahme">
          <div className="flex items-center gap-2 mb-2">
            <FileSignature size={14} className="text-teal" />
            <p className="text-[10px] uppercase font-bold text-ink-muted tracking-wider">
              {t('portal_abnahme_title')}
            </p>
          </div>
          {job.abnahme_at ? (
            <p className="text-sm text-green-text inline-flex items-center gap-1.5">
              <CheckCircle2 size={14} />
              {t('portal_abnahme_signed')} {fmtDate(job.abnahme_at)}
              {job.abnahme_signed_by && ` · ${job.abnahme_signed_by}`}
            </p>
          ) : !abnahmeOpen ? (
            // Only on work that has started: an Abnahme sets the warranty
            // start, and the button used to work on a job nobody had begun.
            <p className="text-sm text-ink-muted" data-testid="portal-abnahme-not-yet">
              {jobClosed ? t('portal_job_closed') : t('portal_abnahme_not_yet')}
            </p>
          ) : (
            <>
              <p className="text-sm text-ink-soft mb-3">{t('portal_abnahme_hint')}</p>
              <label htmlFor="portal-note" className="block text-xs font-medium text-ink-soft mb-1">
                {t('portal_abnahme_note')}
              </label>
              <textarea
                id="portal-note"
                className="input w-full mb-3"
                rows={2}
                value={note}
                onChange={(e) => setNote(e.target.value)}
              />
              <button
                className="btn-primary w-full"
                disabled={signer.length < 2 || busy === 'abnahme'}
                onClick={() => act(
                  () => api.post(`/api/portal/${shareToken}/abnahme`,
                                 { name: signer, note: note.trim() || undefined }),
                  'abnahme')}
                data-testid="portal-abnahme-submit"
              >
                {busy === 'abnahme'
                  ? <Loader2 size={14} className="animate-spin" />
                  : <><Check size={14} /> {t('portal_abnahme_confirm')}</>}
              </button>
            </>
          )}
        </section>

        {error && (
          <p className="text-sm text-red-warn text-center" data-testid="portal-error">{error}</p>
        )}
      </main>
    </div>
  );
}

/** One quote with its positions, so the customer sees what they are agreeing
    to rather than a single number at the bottom of a page. */
function QuoteCard({ q, t, accepted, expired, decision, disabled, busy, onAccept, onReject }) {
  const lines = (q.lines || []).filter((l) => l.is_selected || !l.is_optional);
  return (
    <div
      className={`card-lg ${accepted ? 'border-green-pos/40 bg-green-pos/5' : ''} ${expired ? 'opacity-75' : ''}`}
      data-testid={`portal-quote-${q.id}`}
    >
      <div className="flex items-start justify-between gap-3 mb-2">
        <div className="min-w-0">
          <p className="font-headings font-bold text-ink">
            {q.title || t('quote')}
            {q.tier && (
              <span className="ml-2 text-[10px] uppercase font-bold px-2 py-0.5 rounded-full bg-cream-deep text-ink-soft">
                {t(TIER_LABEL[q.tier] || 'tier_standard')}
              </span>
            )}
          </p>
          {q.quote_number && <p className="text-xs text-ink-muted font-mono">{q.quote_number}</p>}
        </div>
        <div className="text-right whitespace-nowrap">
          <p className="text-2xl font-headings font-bold text-ink">{fmtEur(q.gross_total)}</p>
          <p className="text-[10px] text-ink-muted">
            {t('portal_incl_vat')} · {fmtEur(q.net_total)} {t('portal_net')}
          </p>
        </div>
      </div>

      {q.intro && <p className="text-sm text-ink-soft mb-3">{q.intro}</p>}

      {lines.length > 0 && (
        <ul className="divide-y divide-sm-border border-y border-sm-border mb-3">
          {lines.map((l) => (
            <li key={l.id} className="flex items-start justify-between gap-3 py-2 text-sm">
              <span className="text-ink min-w-0">
                {l.description}
                <span className="block text-[11px] text-ink-muted">
                  {Number(l.qty)} {l.unit} × {fmtEur(l.unit_price)}
                </span>
              </span>
              <span className="text-ink whitespace-nowrap">{fmtEur(l.net_amount)}</span>
            </li>
          ))}
        </ul>
      )}

      {/* The assumptions travel with the price. They are the difference
          between an estimate and a fixed-price trap when the substrate turns
          out to be rotten, and the customer is the one who needs to read
          them before saying yes. */}
      {q.assumptions && (
        <div className="bg-cream-soft rounded-[10px] p-3 mb-3">
          <p className="text-[10px] uppercase font-bold text-ink-muted tracking-wider mb-1">
            {t('assumptions')}
          </p>
          <p className="text-xs text-ink-soft whitespace-pre-wrap">{q.assumptions}</p>
        </div>
      )}

      {q.valid_until && (
        <p className="text-xs text-ink-muted mb-3 inline-flex items-center gap-1">
          <Clock size={11} /> {t('valid_until')} {fmtDate(q.valid_until)}
        </p>
      )}

      {accepted ? (
        <p className="text-sm text-green-text inline-flex items-center gap-1.5 flex-wrap">
          <CheckCircle2 size={14} /> {t('portal_quote_accepted')}
          {decision && (
            <span className="text-ink-muted">
              {t('portal_decided_by').replace('{n}', decision.typed_name)
                .replace('{d}', fmtDate(decision.decided_at))}
            </span>
          )}
        </p>
      ) : expired ? (
        // Shown, not hidden: a quote that vanished looked withdrawn.
        <p className="text-sm text-ink-muted inline-flex items-center gap-1.5" data-testid={`portal-quote-expired-${q.id}`}>
          <Clock size={14} className="flex-shrink-0" />
          <span><span className="font-semibold">{t('portal_quote_expired')}</span> · {t('portal_quote_expired_hint')}</span>
        </p>
      ) : (
        <div className="flex gap-2">
          <button
            className="btn-primary flex-1"
            disabled={disabled || busy}
            onClick={onAccept}
            data-testid={`portal-accept-${q.id}`}
          >
            {busy ? <Loader2 size={14} className="animate-spin" />
                  : <><Check size={14} /> {t('portal_accept_quote')}</>}
          </button>
          <button className="btn-ghost" disabled={disabled || busy} onClick={onReject}>
            <X size={14} /> {t('portal_decline')}
          </button>
        </div>
      )}
    </div>
  );
}


/** One invoice: what it is, whether it is still to be paid, and how. */
function PortalInvoice({ i, t, shareToken }) {
  const status = i.cancelled ? 'cancelled'
    : i.type === 'storno' ? 'storno'
    : i.payment_state || 'unpaid';
  const pill = status === 'paid' ? 'bg-green-pos/15 text-green-text'
    : (status === 'cancelled' || status === 'storno') ? 'bg-cream-deep text-ink-muted'
    : 'bg-amber/15 text-amber-deep';
  const pay = i.payable ? i.payment : null;
  return (
    <li className="py-2.5 text-sm" data-testid={`portal-invoice-${i.invoice_number}`}>
      <div className="flex items-center justify-between gap-2">
        <span className="font-mono text-xs text-ink-soft truncate">
          {i.invoice_number}
          <span className="ml-2 font-sans text-ink-muted">{fmtDate(i.issue_date)}</span>
        </span>
        <span className="flex items-center gap-2 whitespace-nowrap">
          <span className={`font-medium ${i.cancelled ? 'text-ink-muted line-through' : 'text-ink'}`}>
            {fmtEur(i.gross_total)}
          </span>
          <span className={`text-[9px] uppercase font-bold px-1.5 py-0.5 rounded-full ${pill}`}>
            {t(`myinv_status_${status}`)}
          </span>
        </span>
      </div>
      <div className="flex items-center gap-3 flex-wrap mt-1 text-xs">
        {i.payable && i.due_date && (
          <span className="text-ink-muted">{t('portal_inv_due', { date: fmtDate(i.due_date) })}</span>
        )}
        {i.id && (
          <a
            href={`${apiBase}/api/portal/${shareToken}/invoices/${i.id}/pdf`}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 text-teal underline"
            data-testid={`portal-invoice-pdf-${i.invoice_number}`}
          >
            <FileDown size={12} /> {t('portal_inv_pdf')}
          </a>
        )}
      </div>
      {pay && (
        <div className="mt-2 rounded-[10px] bg-cream-soft p-3 flex flex-col sm:flex-row gap-3 sm:items-start" data-testid="portal-invoice-payment">
          <dl className="text-xs grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-0.5 min-w-0 flex-1">
            <dt className="text-ink-muted">{t('portal_inv_amount')}</dt>
            <dd className="text-ink font-semibold">{fmtEur(pay.amount)}</dd>
            <dt className="text-ink-muted">{t('portal_inv_holder')}</dt>
            <dd className="text-ink break-words">{pay.account_holder}</dd>
            <dt className="text-ink-muted">IBAN</dt>
            <dd className="text-ink font-mono break-all">{pay.iban}</dd>
            {pay.bic && (<><dt className="text-ink-muted">BIC</dt><dd className="text-ink font-mono break-all">{pay.bic}</dd></>)}
            <dt className="text-ink-muted">{t('portal_inv_reference')}</dt>
            <dd className="text-ink font-mono break-all">{pay.reference}</dd>
          </dl>
          {pay.qr && (
            <figure className="flex-shrink-0 text-center self-center sm:self-start">
              <img src={pay.qr} alt={t('portal_inv_qr_alt')} className="w-24 h-24 bg-paper rounded" />
              <figcaption className="text-[10px] text-ink-muted mt-1 max-w-[96px] mx-auto">{t('portal_inv_qr_hint')}</figcaption>
            </figure>
          )}
        </div>
      )}
    </li>
  );
}


/** A Nachtrag's price the way this customer has to be shown it. */
function CoPrice({ c, t, business }) {
  const gross = c.gross_amount ?? c.net_amount;
  // No VAT on it (Kleinunternehmer, reverse charge): "inkl. MwSt." would
  // state a tax that is not there, so the amount stands alone.
  const noVat = !(Number(c.vat_rate) > 0);
  return (
    <p className="font-headings font-bold text-ink whitespace-nowrap text-right" data-testid={`portal-co-price-${c.id}`}>
      {fmtEur(business ? c.net_amount : gross)}
      {!(noVat && !business) && (
        <span className="block text-[10px] font-normal text-ink-muted">
          {business
            ? t('portal_net')
            : `${t('portal_incl_vat')} · ${fmtEur(c.net_amount)} ${t('portal_net')}`}
        </span>
      )}
    </p>
  );
}
