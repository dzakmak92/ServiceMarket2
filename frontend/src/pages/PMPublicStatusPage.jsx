import React, { useEffect, useMemo, useRef, useState, useCallback } from 'react';
import { PHASE_LABEL } from '../components/photos/photoLogic';
import { useParams } from 'react-router-dom';
import api, { apiBase, errorText } from '../api/client';
import { useLang } from '../contexts/LangContext';
import useBusy from '../hooks/useBusy';
import LoadError from '../components/LoadError';
import { coName, coNo } from '../utils/changeOrder';
import { discountEur, bottomDiscounts } from './pro/angebote/angeboteLogic';
import { fmtEur, fmtPct, fmtQty, fmtUnit, fmtDateLong as fmtDate } from '../utils/money';
import { groupTitles, oz } from '../utils/quoteTitles';
import {
  Loader2, AlertCircle, CheckCircle2, Clock, BookOpen, ShieldCheck,
  FileSignature, Receipt, Hammer, MapPin, Mail, Phone, Check, X, FileDown,
  Image as ImageIcon, Eye,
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
/* What the customer calls the job's state. Waiting for an answer is the
   quote's own section, so it only needs a word here. */
const STATE = {
  lead: 'qf_st_offer', quoted: 'qf_st_offer', accepted: 'qf_st_accepted', scheduled: 'qf_st_planned',
  in_progress: 'qf_st_running', completed: 'qf_st_done', invoiced: 'qf_st_done', closed: 'qf_st_done',
  cancelled: 'qf_st_cancelled',
};
const FINISHED = ['completed', 'invoiced', 'closed'];

const r2 = (x) => Math.round((x + Number.EPSILON) * 100) / 100;

/* A quote's totals for a choice of optional positions, added up exactly the
   way the recalc_quote_totals trigger does (VAT rounded per line, then the
   document discount). The server recomputes on acceptance and refuses if the
   two disagree, so this is what the customer is shown, not what binds them. */
function quoteTotals(q, picked, altPick = {}) {
  const d = 1 - Number(q.discount_pct || 0) / 100;
  let n = 0;
  let v = 0;
  (q.lines || []).forEach((l) => {
    /* Wave E P02 (migration 088): a Bedarfsposition is never in the total;
       of an Alternativposition group only the chosen line is. */
    if (l.contingent) return;
    if (l.alt_group) {
      const chosen = altPick[l.alt_group];
      if (chosen ? chosen !== String(l.id) : !l.is_selected) return;
    } else if (l.is_optional && !picked.has(String(l.id))) return;
    const net = Number(l.net_amount || 0);
    n += net;
    v += r2((net * Number(l.vat_rate || 0)) / 100);
  });
  const net = r2(n * d);
  const vat = r2(v * d);
  return { net, vat, gross: r2(net + vat), sum: r2(n) };
}

export default function PMPublicStatusPage() {
  const { shareToken } = useParams();
  const { t, lang } = useLang();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(null);
  const [name, setName] = useState('');
  const [note, setNote] = useState('');
  /* A refusal is shown at the button that caused it. It used to be one line
     at the very bottom of the page, below the Abnahme section, where a
     customer who pressed "Annehmen" at the top never scrolled to. */
  const [fail, setFail] = useState({ key: '', msg: '' });
  const [, once] = useBusy();
  const [notice, setNotice] = useState('');
  const [rejectingCo, setRejectingCo] = useState(null);
  const noticeRef = useRef(null);
  const [docs, setDocs] = useState([]);
  const failFor = (key) => (fail.key === key ? fail.msg : '');

  const load = useCallback(() => (
    api.get(`/api/portal/${shareToken}`)
      .then((r) => { setData(r.data); setError(null); return r.data; })
      .catch((e) => { setError(e); return null; })
      .finally(() => setLoading(false))
  ), [shareToken]);

  useEffect(() => { load(); }, [load]);
  // The message is at the top, the button that caused it far below.
  useEffect(() => { if (notice) noticeRef.current?.scrollIntoView({ block: 'center' }); }, [notice]);

  // Only what the business marked customer-visible; each link is minted for
  // this share token and expires (routes/upload_routes.portal_documents).
  useEffect(() => {
    api.get(`/api/portal/${shareToken}/documents`)
      .then((r) => setDocs(r.data?.documents || []))
      .catch(() => setDocs([]));
  }, [shareToken]);

  /* The server's sentences are German; a customer reading the page in
     another language gets the same meaning in theirs instead of a German
     line in an English page (or, before, an English one in a German page). */
  const portalError = (e) => {
    const status = e?.response?.status;
    const detail = e?.response?.data?.detail;
    if (!e?.response) return t('cp_portal_err_offline');
    if (lang === 'de' && typeof detail === 'string') return detail;
    if (status === 404) return t('portal_link_invalid');
    if (status === 409) return t('cp_portal_err_changed');
    return t('generic_error');
  };

  const act = (fn, key) => once(async () => {
    setBusy(key); setFail({ key: '', msg: '' }); setNotice('');
    try { await fn(); await load(); return true; }
    catch (e) {
      /* 409: the offer changed since this page loaded. Fetch the current
         version so the customer sees what they would now be agreeing to,
         then say why the click did nothing. */
      const now = e?.response?.status === 409 ? await load() : null;
      /* The card that was pressed may be gone with the old version: then the
         reason is said for the page, not beside a card nobody sees. */
      const stillThere = !now
        || (now.quotes || []).some((q) => key === `q${q.id}` && q.status !== 'accepted')
        || (now.change_orders || []).some((c) => key === `c${c.id}` && c.status === 'sent')
        || (key === 'abnahme' && !now.job?.abnahme_at);
      if (stillThere) setFail({ key, msg: portalError(e) });
      else setNotice(portalError(e));
      return false;
    }
    finally { setBusy(null); }
  });

  if (loading) return (
    <div className="min-h-screen bg-cream flex items-center justify-center">
      <Loader2 size={28} className="text-teal animate-spin" />
    </div>
  );

  if (!data) return (
    <div className="min-h-screen bg-cream flex items-center justify-center p-4">
      <div className="card-lg max-w-md text-center" data-testid="pm-public-not-found">
        {/* Only a 404 says the link is dead. Anything else is the connection
            or the server, and the same link works again in a moment. */}
        {error?.response?.status === 404 ? (
          <>
            <AlertCircle size={32} className="text-red-warn mx-auto mb-2" />
            <h1 className="font-headings font-bold text-ink text-xl">{t('portal_link_invalid_title')}</h1>
            <p className="text-sm text-ink-soft mt-1">{errorText(error, t('portal_link_invalid'))}</p>
          </>
        ) : <LoadError error={error} onRetry={load} className="!p-0 !border-0 !shadow-none !bg-transparent" />}
      </div>
    </div>
  );

  const job = data.job || {};
  const pro = data.pro || {};
  const progress = data.progress || {};
  const quotes = data.quotes || [];
  const declined = data.declined_quotes || [];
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
  const hasTasks = Number(progress.tasks_total || 0) > 0;
  const finished = FINISHED.includes(job.status);
  const closedText = t(job.status === 'cancelled' ? 'qf_p_cancelled' : 'qf_p_done');
  const abnahmeOpen = ABNAHME_JOB.includes(job.status);
  const canDecide = !jobClosed && ((!accepted && openQuotes.length > 0) || pendingCos.length > 0);
  const signer = name.trim();
  const decidedBy = (subject, id) => (data.decisions || [])
    .filter((d) => d.subject === subject && d.subject_id === String(id) && d.typed_name)
    .slice(-1)[0];

  // A binding yes needs a name and a second look at the amount. "Kunde" was
  // sent in place of an empty name, which recorded nobody.
  const hasName = (key) => {
    if (signer.length >= 2) return true;
    setFail({ key, msg: t('portal_name_needed') });
    document.getElementById('portal-name')?.focus();
    return false;
  };
  const confirmed = (key, number, amount, actKey) => {
    if (!hasName(actKey)) return false;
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
          <span className="ml-auto inline-flex items-center gap-1 text-[12px] uppercase font-bold tracking-wider text-ink-muted flex-shrink-0">
            <ShieldCheck size={11} /> {t('portal_secure')}
          </span>
        </div>
      </header>

      <main className="page-container py-6 max-w-3xl space-y-4">
        {data.preview && (
          <p className="card text-xs text-ink-soft flex items-start gap-1.5" data-testid="portal-preview-note">
            <Eye size={13} className="mt-0.5 shrink-0" /> {t('cp_portal_preview')}
          </p>
        )}
        {error && <LoadError error={error} onRetry={load} compact className="card" />}
        {notice && (
          <p ref={noticeRef} className="card text-[15px] text-ink flex items-start gap-2 border-teal/40" role="status"
             data-testid="portal-notice">
            <AlertCircle size={18} className="mt-0.5 shrink-0 text-teal" aria-hidden="true" /> <span>{notice}</span>
          </p>
        )}
        <div>
          <p className="text-xs uppercase font-bold text-ink-muted tracking-wider">
            {job.job_number}
          </p>
          <h1 className="text-3xl font-headings font-bold text-ink mt-1 break-words">{job.title}</h1>
          {(job.site_address || job.site_city) && (
            <p className="text-sm text-ink-muted mt-1 inline-flex items-center gap-1">
              <MapPin size={12} /> {job.site_address} {job.site_postal_code} {job.site_city}
            </p>
          )}
        </div>

        {/* The pro's own line for the customer, set on the job's share tab. */}
        {job.customer_status_note && (
          <section className="card-lg border-l-4 border-teal" data-testid="portal-status-note">
            <p className="text-[12px] uppercase font-bold text-ink-muted tracking-wider mb-1">
              {t('pa_portal_note_title')}
            </p>
            <p className="text-sm text-ink whitespace-pre-wrap">{job.customer_status_note}</p>
          </section>
        )}

        {/* Who is doing the work. A customer asked to approve money should not
            have to guess who is asking. */}
        <section className="card-lg" data-testid="portal-pro">
          <p className="text-[12px] uppercase font-bold text-ink-muted tracking-wider mb-2">
            {t('portal_your_pro')}
          </p>
          <p className="font-headings font-bold text-ink break-words">{pro.business_name || '—'}</p>
          <p className="text-sm text-ink-soft">
            {pro.business_address} {pro.business_postal_code} {pro.business_city}
          </p>
          {pro.vat_id && <p className="text-xs text-ink-muted mt-0.5">UID: {pro.vat_id}</p>}
          <div className="flex flex-wrap items-center gap-2 mt-3">
            {pro.email && (
              <a href={`mailto:${pro.email}`} className="btn-ghost text-[13px] min-h-[44px] break-all">
                <Mail size={11} /> {pro.email}
              </a>
            )}
            {pro.phone && (
              <a href={`tel:${pro.phone}`} className="btn-ghost text-[13px] min-h-[44px] break-all">
                <Phone size={11} /> {pro.phone}
              </a>
            )}
          </div>
        </section>

        <section className="card-lg" data-testid="portal-progress">
          {/* A job without steps has no percentage: a finished one stood at
              "0 %, 0/0 Schritte erledigt". It says its state instead. */}
          <div className="flex items-baseline justify-between gap-3">
            <p className="text-[12px] uppercase font-bold text-ink-muted tracking-wider">
              {t(hasTasks ? 'portal_progress' : 'qf_p_state')}
            </p>
            <p className="text-2xl font-headings font-bold text-ink" data-testid="portal-state">
              {hasTasks ? `${progress.pct || 0} %` : t(STATE[job.status] || 'qf_st_accepted')}
            </p>
          </div>
          {hasTasks && (
            <div className="h-2 bg-cream-deep rounded-full overflow-hidden mt-2">
              <div className="h-full bg-teal transition-all" style={{ width: `${progress.pct || 0}%` }} />
            </div>
          )}
          <p className="text-[13px] text-ink-soft mt-2 empty:hidden">
            {[
              hasTasks && `${progress.tasks_done || 0}/${progress.tasks_total || 0} ${t('portal_steps_done')}`,
              hasTasks && finished && t('qf_st_done'),
              job.status !== 'cancelled' && (finished
                ? job.completed_at && `${t('qf_p_finished')} ${fmtDate(job.completed_at)}`
                : job.started_at && job.status === 'in_progress' ? `${t('qf_p_started')} ${fmtDate(job.started_at)}`
                  : job.scheduled_start && `${t('starts_on')} ${fmtDate(job.scheduled_start)}`),
            ].filter(Boolean).join(' · ')}
          </p>
        </section>

        {jobClosed && (
          <p className="card-lg text-sm text-ink-soft" data-testid="portal-job-closed">
            {closedText}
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
              onChange={(e) => { setName(e.target.value); setFail({ key: '', msg: '' }); }}
              data-testid="portal-abnahme-name"
            />
            <p className="text-[12px] text-ink-muted mt-1.5">{t('portal_sign_hint')}</p>
          </section>
        )}

        {(openQuotes.length > 0 || accepted || expiredQuotes.length > 0 || declined.length > 0) && (
          <section className="space-y-3" data-testid="portal-quotes">
            <p className="text-[12px] uppercase font-bold text-ink-muted tracking-wider">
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
                disabled={!!accepted || jobClosed || !!q.blocked}
                error={failFor(`q${q.id}`)}
                /* What was on screen goes with the "yes": if the business
                   changed the offer since this page loaded, the server
                   refuses rather than binding the customer to a price they
                   never saw. The typed name is the signature. With optional
                   positions the choice goes too, and the server adds it up. */
                onAccept={(options, total, alternatives) => confirmed('portal_confirm_accept', q.quote_number, total, `q${q.id}`) && act(
                  () => api.post(`/api/portal/${shareToken}/quotes/${q.id}/accept`,
                    { name: signer, version: q.version, gross_total: Number(total),
                      ...(options ? { options } : {}),
                      ...(alternatives ? { alternatives } : {}) }),
                  `q${q.id}`)}
                onReject={async (reason) => {
                  const ok = await act(
                    () => api.post(`/api/portal/${shareToken}/quotes/${q.id}/reject`,
                                   { reason, name: signer || undefined }),
                    `q${q.id}`);
                  if (ok) setNotice(t('qf_p_rejected'));
                  return ok;
                }}
              />
            ))}
            {expiredQuotes.map((q) => <QuoteCard key={q.id} q={q} t={t} expired />)}
            {declined.map((q) => <DeclinedCard key={q.id} q={q} t={t} />)}
          </section>
        )}

        {pendingCos.length > 0 && (
          <section className="space-y-2" data-testid="portal-change-orders">
            <p className="text-[12px] uppercase font-bold text-ink-muted tracking-wider">
              {t('portal_extras_pending')}
            </p>
            {pendingCos.map((c) => (
              <div key={c.id} className="card-lg border-amber/40 bg-amber/5">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="font-semibold text-ink break-words">{[coName(c.co_number, t), c.title].filter(Boolean).join(' · ')}</p>
                    {c.description && (
                      <p className="text-sm text-ink-soft whitespace-pre-wrap mt-1">{c.description}</p>
                    )}
                  </div>
                  <CoPrice c={c} t={t} business={business} />
                </div>
                {!jobClosed && rejectingCo === c.id && <div className="mt-3">
                  <RejectPanel id={c.id} t={t} busy={busy === `c${c.id}`} prefix="portal-co-reject"
                    title={t('portal_co_reject_title').replace('{n}', coNo(c.co_number) || '')
                      .replace('{a}', fmtEur(business ? c.net_amount : (c.gross_amount ?? c.net_amount)))}
                    reasonLabel={t('portal_co_reject_reason')} confirmLabel={t('portal_co_reject_confirm')}
                    onCancel={() => setRejectingCo(null)}
                    onConfirm={async (reason) => {
                      if (!hasName(`c${c.id}`)) return;
                      const ok = await act(
                        () => api.post(`/api/portal/${shareToken}/change-orders/${c.id}/reject`,
                                       { name: signer, reason }),
                        `c${c.id}`);
                      if (ok) { setRejectingCo(null); setNotice(t('portal_co_rejected')); }
                    }} />
                </div>}
                {!jobClosed && rejectingCo !== c.id && <div className="flex gap-2 mt-3">
                  <button
                    className="btn-primary text-sm flex-1"
                    disabled={busy === `c${c.id}`}
                    onClick={() => confirmed('portal_confirm_approve', coNo(c.co_number),
                                             business ? c.net_amount : (c.gross_amount ?? c.net_amount),
                                             `c${c.id}`) && act(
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
                    onClick={() => hasName(`c${c.id}`) && setRejectingCo(c.id)}
                    data-testid={`portal-co-reject-${c.id}`}
                  >
                    <X size={14} /> {t('portal_decline')}
                  </button>
                </div>}
                <ErrorNote msg={failFor(`c${c.id}`)} />
              </div>
            ))}
          </section>
        )}

        {decidedCos.length > 0 && (
          <section className="card-lg" data-testid="portal-extras-decided">
            <p className="text-[12px] uppercase font-bold text-ink-muted tracking-wider mb-2">
              {t('portal_extras_decided')}
            </p>
            <ul className="space-y-1.5">
              {decidedCos.map((c) => (
                <li key={c.id} className="flex items-start justify-between gap-3 text-sm">
                  <span className="text-ink-soft min-w-0 break-words">
                    {[coName(c.co_number, t), c.title].filter(Boolean).join(' · ')}
                    {c.approved_by && (
                      <span className="block text-[12px] text-ink-muted">
                        {t('portal_decided_by').replace('{n}', c.approved_by)
                          .replace('{d}', c.decided_at ? fmtDate(c.decided_at) : '')}
                      </span>
                    )}
                  </span>
                  <span className="flex flex-wrap justify-end items-center gap-x-2 gap-y-1 whitespace-nowrap shrink-0 max-w-[45%]">
                    <span className="text-ink">{fmtEur(business ? c.net_amount : (c.gross_amount ?? c.net_amount))}</span>
                    <span className={`text-[12px] uppercase font-bold px-1.5 py-0.5 rounded-full ${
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
              <p className="text-[12px] uppercase font-bold text-ink-muted tracking-wider">
                {t('portal_invoices')}
              </p>
              {outstanding > 0 && (
                <span className="ml-auto text-xs text-amber-text font-semibold">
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

        {docs.length > 0 && <PortalDocuments docs={docs} t={t} />}

        {diary.length > 0 && (
          <section className="card-lg" data-testid="portal-diary">
            <div className="flex items-center gap-2 mb-2">
              <BookOpen size={14} className="text-teal" />
              <p className="text-[12px] uppercase font-bold text-ink-muted tracking-wider">
                {t('portal_diary')}
              </p>
            </div>
            <ul className="space-y-2.5">
              {diary.map((d, i) => (
                <li key={i} className="flex items-start gap-3">
                  <span className="text-[12px] text-ink-muted whitespace-nowrap mt-0.5 w-20 flex-shrink-0">
                    {fmtDate(d.entry_date)}
                  </span>
                  <span className="text-sm text-ink">{d.text}</span>
                </li>
              ))}
            </ul>
          </section>
        )}

        {/* Closed without one: the notice above already says all there is. */}
        {(job.abnahme_at || !jobClosed) && (
        <section className="card-lg" data-testid="portal-abnahme">
          <div className="flex items-center gap-2 mb-2">
            <FileSignature size={14} className="text-teal" />
            <p className="text-[12px] uppercase font-bold text-ink-muted tracking-wider">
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
              {t('portal_abnahme_not_yet')}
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
              <ErrorNote msg={failFor('abnahme')} />
            </>
          )}
        </section>
        )}

      </main>
    </div>
  );
}

/** A refusal, where it happened. */
function ErrorNote({ msg }) {
  if (!msg) return null;
  return (
    <p className="text-sm text-red-warn mt-2 flex items-start gap-1.5" role="alert" data-testid="portal-action-error">
      <AlertCircle size={14} className="mt-0.5 shrink-0" /> <span>{msg}</span>
    </p>
  );
}

/* A decline is a decision too: one tap on "Ablehnen" used to end an offer or a
   change order with no way back and no way to say why. Now a second step, with
   room for a reason the business is sent with the notice. */
function RejectPanel({ id, t, busy, title, reasonLabel, confirmLabel, prefix = 'portal-reject', onCancel, onConfirm }) {
  const [reason, setReason] = useState('');
  return (
    <div className="rounded-[10px] border border-sm-border bg-paper p-3" role="group" aria-labelledby={`${prefix}-h-${id}`}
         data-testid={`${prefix}-panel-${id}`}>
      <p id={`${prefix}-h-${id}`} className="text-sm font-semibold text-ink mb-2">{title}</p>
      <label htmlFor={`${prefix}-r-${id}`} className="block text-xs text-ink-soft mb-1">{reasonLabel}</label>
      <textarea id={`${prefix}-r-${id}`} className="input w-full" rows={2} maxLength={500}
                value={reason} onChange={(e) => setReason(e.target.value)}
                data-testid={`${prefix}-reason-${id}`} />
      <div className="flex gap-2 mt-2">
        <button className="btn-ghost !px-2 sm:flex-1" disabled={busy} onClick={onCancel}>{t('cp_portal_cancel')}</button>
        <button className="btn-secondary !px-2 flex-1" disabled={busy} onClick={() => onConfirm(reason.trim())}
                data-testid={`${prefix}-confirm-${id}`}>
          {busy ? <Loader2 size={14} className="animate-spin" /> : <><X size={14} className="shrink-0" /> {confirmLabel}</>}
        </button>
      </div>
    </div>
  );
}


/** One quote with its positions, so the customer sees what they are agreeing
    to rather than a single number at the bottom of a page. */
function QuoteCard({ q, t, accepted, expired, decision, disabled, busy, error, onAccept, onReject }) {
  const all = q.lines || [];
  const fixed = all.filter((l) => !l.is_optional && !l.contingent && !l.alt_group);
  const optional = all.filter((l) => l.is_optional && !l.contingent && !l.alt_group);
  /* Wave E P02: Alternativpositionen ("statt") as one choice per group, and
     Bedarfspositionen, which carry a binding unit price but no total. */
  const contingent = all.filter((l) => l.contingent);
  const altGroups = useMemo(() => {
    const m = new Map();
    (q.lines || []).filter((l) => l.alt_group).forEach((l) => {
      if (!m.has(l.alt_group)) m.set(l.alt_group, []);
      m.get(l.alt_group).push(l);
    });
    return [...m.entries()].filter(([, ls]) => ls.length > 1);
  }, [q.lines]);
  const [altPick, setAltPick] = useState(() => Object.fromEntries(altGroups.map(([g, ls]) => [
    g, String((ls.find((l) => l.is_selected) || ls[0]).id)])));
  const open = !accepted && !expired;
  /* Optional positions were filtered out unless the business had preselected
     them, so the customer never saw what else was on offer and could not
     choose it. Shown with a tick box now while the quote is open; once it is
     decided, what was chosen is what was agreed. */
  const [picked, setPicked] = useState(
    () => new Set(optional.filter((l) => l.is_selected).map((l) => String(l.id))));
  const [rejecting, setRejecting] = useState(false);
  /* "1,75 h × € 62,00 · −7,5 %": with what was added or taken off, or the
     amount beside it does not follow from the line. */
  const cut = bottomDiscounts(fixed, () => true);
  const calc = (l) => {
    const off = discountEur(l, q.lines || []);
    return [`${fmtQty(l.qty, l.unit, t, 3)} × ${fmtEur(l.unit_price)}`,
      Number(l.waste_factor) > 0 && `+${fmtPct(Number(l.waste_factor) * 100)} ${t('waste_factor')}`,
      Number(l.discount_pct) > 0 && cut.of(l) == null && (off != null ? `−${fmtEur(off)} ${t('est_discount')}` : `−${fmtPct(l.discount_pct)}`),
    ].filter(Boolean).join(' · ');
  };
  const shownOptional = open ? optional : optional.filter((l) => l.is_selected);
  const totals = open && (optional.length || altGroups.length) ? quoteTotals(q, picked, altPick)
    : { gross: Number(q.gross_total || 0), net: Number(q.net_total || 0) };
  /* The discounts as one amount, as the PDF prints them. */
  const sum = quoteTotals(q, picked, altPick);
  const docOff = Number(q.discount_pct || 0) > 0 ? r2(sum.sum - sum.net) : 0;
  const noVat = Number(totals.gross) === Number(totals.net);
  const toggle = (id) => setPicked((cur) => {
    const next = new Set(cur);
    if (next.has(id)) next.delete(id); else next.add(id);
    return next;
  });
  /* A quote from two or more trades, by Titel, as on its PDF (E23). */
  const titles = groupTitles(fixed, (l) => l.trade);
  const titleName = (trade) => {
    const name = t(`qt_title_${trade}`);
    return name === `qt_title_${trade}` ? trade : name;
  };
  const lineRow = (l, opt, num) => (
    <li key={l.id} className="flex items-start justify-between gap-3 py-2 text-sm">
      {opt && open ? (
        <label className="flex items-start gap-2.5 min-w-0 min-h-[44px] flex-1 cursor-pointer">
          <input type="checkbox" className="mt-0.5 h-5 w-5 accent-teal shrink-0"
                 checked={picked.has(String(l.id))} disabled={disabled || busy}
                 onChange={() => toggle(String(l.id))}
                 data-testid={`portal-option-${l.id}`} />
          <span className="text-ink min-w-0">
            {l.description}
            <span className="block text-[12px] text-ink-muted">
              {calc(l)}
            </span>
          </span>
        </label>
      ) : (
        <span className="text-ink min-w-0">
          {num && <span className="text-ink-muted tabular-nums mr-1.5">{num}</span>}
          {l.description}
          <span className="block text-[12px] text-ink-muted">
            {calc(l)}
          </span>
        </span>
      )}
      <span className={`whitespace-nowrap ${opt && open && !picked.has(String(l.id)) ? 'text-ink-muted' : 'text-ink'}`}>
        {opt && open ? '+ ' : ''}{fmtEur(cut.of(l) ?? l.net_amount)}
      </span>
    </li>
  );
  return (
    <div
      className={`card-lg ${accepted ? 'border-green-pos/40 bg-green-pos/5' : ''} ${expired ? 'opacity-75' : ''}`}
      data-testid={`portal-quote-${q.id}`}
    >
      {/* Stacked on a phone: the tier badge sat inside a squeezed title column
          and ran into the price and its VAT line beside it at 375px. */}
      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-2 sm:gap-3 mb-2">
        <div className="min-w-0">
          <p className="font-headings font-bold text-ink break-words">{q.title || t('quote')}</p>
          <p className="flex flex-wrap items-center gap-x-2 gap-y-1 mt-0.5">
            {q.tier && (
              <span className="text-[12px] uppercase font-bold px-2 py-0.5 rounded-full bg-cream-deep text-ink-soft">
                {t(TIER_LABEL[q.tier] || 'tier_standard')}
              </span>
            )}
            {q.quote_number && <span className="text-xs text-ink-muted font-mono">{q.quote_number}</span>}
          </p>
        </div>
        <div className="sm:text-right shrink-0">
          <p className="text-2xl font-headings font-bold text-ink" data-testid={`portal-quote-total-${q.id}`}>
            {fmtEur(totals.gross)}
          </p>
          {/* No tax in it (Kleinunternehmer, reverse charge): one amount and
              the sentence below, not "inkl. MwSt.". */}
          {!noVat && (
            <p className="text-[12px] text-ink-muted">
              {t('portal_incl_vat')} · {fmtEur(totals.net)} {t('portal_net')}
            </p>
          )}
        </div>
      </div>

      {noVat && q.vat_note && (
        <p className="text-[13px] text-ink-soft mb-3" data-testid={`portal-vat-note-${q.id}`}>{q.vat_note}</p>
      )}

      {/* Verbindlich or not, in the words the PDF prints (the clause comes
          from the server, services/kva_terms.py, in the language of the
          contract). A quote made before that existed has no clause and keeps
          the site-visit sentence it always had. */}
      {q.kva_clause ? (
        <p className={`text-xs rounded-[10px] p-2.5 mb-3 ${q.kva_clause.binding
             ? 'text-ink-soft bg-navy/[.05]' : 'text-amber-text bg-amber/10'}`}
           data-testid={q.kva_clause.binding ? 'portal-quote-binding' : 'portal-quote-nonbinding'}>
          <b>{q.kva_clause.label}:</b> {q.kva_clause.text}
        </p>
      ) : q.subject_to_site_visit && (
        <p className="text-xs text-amber-text bg-amber/10 rounded-[10px] p-2.5 mb-3" data-testid="portal-quote-nonbinding">
          {t('cp_portal_nonbinding')}
        </p>
      )}

      {q.intro && <p className="text-sm text-ink-soft mb-3">{q.intro}</p>}

      {fixed.length > 0 && !titles && (
        <ul className="divide-y divide-sm-border border-y border-sm-border mb-3">
          {fixed.map((l) => lineRow(l, false))}
        </ul>
      )}
      {titles && titles.map((g) => (
        <div key={g.trade} className="mb-3" data-testid={`portal-titel-${g.trade}`}>
          <p className="flex items-baseline justify-between gap-3 text-[12px] uppercase font-bold
                        text-ink-muted tracking-wider">
            <span>{g.n} · {titleName(g.trade)}</span>
            <span className="tabular-nums normal-case tracking-normal text-[12px] text-ink">
              {fmtEur(g.items.reduce((n, l) => n + Number(cut.of(l) ?? l.net_amount ?? 0), 0))}
            </span>
          </p>
          <ul className="divide-y divide-sm-border border-y border-sm-border mt-1">
            {g.items.map((l, i) => lineRow(l, false, oz(g.n, i + 1)))}
          </ul>
        </div>
      ))}

      {altGroups.map(([g, ls]) => (
        <fieldset key={g} className="mb-3" data-testid={`portal-alt-${g}`}>
          <legend className="text-[12px] uppercase font-bold text-ink-muted tracking-wider">
            {t('cp_portal_alt_title')}
          </legend>
          {open && <p className="text-[12px] text-ink-muted">{t('cp_portal_alt_hint')}</p>}
          <ul className="divide-y divide-sm-border border-y border-sm-border mt-1">
            {ls.filter((l) => open || String(l.id) === altPick[g]).map((l) => (
              <li key={l.id} className="flex items-start justify-between gap-3 py-2 text-sm">
                <label className="flex items-start gap-2.5 min-w-0 min-h-[44px] flex-1 cursor-pointer">
                  {open && (
                    <input type="radio" name={`alt-${q.id}-${g}`}
                           className="mt-0.5 h-5 w-5 accent-teal shrink-0"
                           checked={altPick[g] === String(l.id)} disabled={disabled || busy}
                           onChange={() => setAltPick((cur) => ({ ...cur, [g]: String(l.id) }))}
                           data-testid={`portal-alt-option-${l.id}`} />
                  )}
                  <span className="text-ink min-w-0">
                    {l.description}
                    <span className="block text-[12px] text-ink-muted">
                      {calc(l)}
                    </span>
                  </span>
                </label>
                <span className="whitespace-nowrap text-ink">{fmtEur(l.net_amount)}</span>
              </li>
            ))}
          </ul>
        </fieldset>
      ))}

      {contingent.length > 0 && (
        <div className="mb-3" data-testid={`portal-contingent-${q.id}`}>
          <p className="text-[12px] uppercase font-bold text-ink-muted tracking-wider">
            {t('cp_portal_contingent')}
          </p>
          <p className="text-[12px] text-ink-muted">{t('cp_portal_contingent_hint')}</p>
          <ul className="divide-y divide-sm-border border-y border-sm-border mt-1">
            {contingent.map((l) => (
              <li key={l.id} className="flex items-start justify-between gap-3 py-2 text-sm">
                <span className="text-ink min-w-0">{l.description}</span>
                <span className="whitespace-nowrap text-ink-muted">
                  {fmtEur(l.unit_price)} / {fmtUnit(l.unit, t)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {shownOptional.length > 0 && (
        <div className="mb-3" data-testid={`portal-optional-${q.id}`}>
          <p className="text-[12px] uppercase font-bold text-ink-muted tracking-wider">
            {t('cp_portal_optional')}
          </p>
          {open && <p className="text-[12px] text-ink-muted">{t('cp_portal_optional_hint')}</p>}
          <ul className="divide-y divide-sm-border border-y border-sm-border mt-1">
            {shownOptional.map((l) => lineRow(l, true))}
          </ul>
          {open && (
            <p className="text-sm text-ink font-semibold text-right mt-1.5">
              {t('cp_portal_total')}: {fmtEur(totals.gross)}
            </p>
          )}
        </div>
      )}

      {(cut.off > 0 || docOff > 0) && (
        <dl className="text-sm mb-3 grid gap-1" data-testid={`portal-sum-${q.id}`}>
          {[[t('disc_subtotal'), fmtEur(r2(sum.sum + cut.off))],
            cut.off > 0 && [cut.pct ? t('quote_doc_discount').replace('{pct}', fmtPct(cut.pct).replace(/\s*%$/, '')) : t('disc_line'), `−${fmtEur(cut.off)}`],
            docOff > 0 && [t('quote_doc_discount').replace('{pct}', fmtPct(q.discount_pct).replace(/\s*%$/, '')), `−${fmtEur(docOff)}`],
            [t('rsq_sum_net'), fmtEur(sum.net)],
          ].filter(Boolean).map(([k, v], i, a) => (
            <div key={k + v} className={`flex justify-between gap-3 ${i === a.length - 1 ? 'font-semibold text-ink' : 'text-ink-soft'}`}>
              <dt>{k}</dt><dd className="tabular-nums whitespace-nowrap">{v}</dd>
            </div>
          ))}
        </dl>
      )}

      {/* The assumptions travel with the price. They are the difference
          between an estimate and a fixed-price trap when the substrate turns
          out to be rotten, and the customer is the one who needs to read
          them before saying yes. */}
      {q.assumptions && (
        <div className="bg-cream-soft rounded-[10px] p-3 mb-3">
          <p className="text-[12px] uppercase font-bold text-ink-muted tracking-wider mb-1">
            {t('assumptions')}
          </p>
          <p className="text-xs text-ink-soft whitespace-pre-wrap">{q.assumptions}</p>
        </div>
      )}

      {q.exclusions && (
        <div className="bg-cream-soft rounded-[10px] p-3 mb-3" data-testid={`portal-exclusions-${q.id}`}>
          <p className="text-[12px] uppercase font-bold text-ink-muted tracking-wider mb-1">
            {t('quote_exclusions')}
          </p>
          <p className="text-xs text-ink-soft whitespace-pre-wrap">{q.exclusions}</p>
        </div>
      )}

      {/* The Förderklausel, in the words the PDF prints (buyer_vu-01). */}
      {q.funding_clause && (
        <p className="text-xs text-ink-soft bg-navy/[.05] rounded-[10px] p-2.5 mb-3"
           data-testid={`portal-funding-${q.id}`}>
          <b>{t('quote_funding_label')}:</b> {q.funding_clause}
        </p>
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
      ) : q.blocked === 'job_has_contract' ? (
        // The buttons used to be greyed out with no word on why.
        <p className="text-sm text-ink-soft inline-flex items-start gap-1.5" data-testid={`portal-quote-blocked-${q.id}`}>
          <AlertCircle size={14} className="mt-0.5 flex-shrink-0" /> {t('cp_portal_blocked')}
        </p>
      ) : rejecting ? (
        <RejectPanel id={q.id} t={t} busy={busy} title={t('cp_portal_reject_title')}
                     reasonLabel={t('cp_portal_reject_reason')} confirmLabel={t('cp_portal_reject_confirm')}
                     onCancel={() => setRejecting(false)}
                     onConfirm={async (reason) => { if (await onReject(reason)) setRejecting(false); }} />
      ) : (
        <div className="flex gap-2">
          <button
            className="btn-primary flex-1"
            disabled={disabled || busy}
            onClick={() => onAccept(optional.length ? [...picked] : null, totals.gross,
                                    altGroups.length ? altPick : null)}
            data-testid={`portal-accept-${q.id}`}
          >
            {busy ? <Loader2 size={14} className="animate-spin" />
                  : <><Check size={14} /> {t('portal_accept_quote')}</>}
          </button>
          <button className="btn-ghost" disabled={disabled || busy} onClick={() => setRejecting(true)}
                  data-testid={`portal-reject-${q.id}`}>
            <X size={14} /> {t('portal_decline')}
          </button>
        </div>
      )}
      <ErrorNote msg={error} />
    </div>
  );
}


/** An offer the customer turned down: it used to vanish from the page, which
    left them unsure whether the "no" had arrived. */
function DeclinedCard({ q, t }) {
  return (
    <div className="card-lg" data-testid={`portal-quote-declined-${q.id}`}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-headings font-bold text-ink-soft break-words">{q.title || t('quote')}</p>
          {q.quote_number && <p className="text-[12px] text-ink-muted font-mono">{q.quote_number}</p>}
        </div>
        <p className="font-headings font-bold text-ink-soft whitespace-nowrap">{fmtEur(q.gross_total)}</p>
      </div>
      <p className="text-sm text-red-text flex items-start gap-1.5 mt-2">
        <X size={15} className="mt-0.5 shrink-0" aria-hidden="true" />
        <span>
          {t('quote_status_rejected')}
          {q.decided_at && <span className="text-ink-muted"> · {fmtDate(q.decided_at)}</span>}
        </span>
      </p>
    </div>
  );
}


/** Photos and documents the business chose to share. Each link is signed for
    this page and runs out; nothing else in the job's files is listed. */
function PortalDocuments({ docs, t }) {
  const isImage = (d) => String(d.kind || '').startsWith('photo') || /\.(jpe?g|png|webp|gif|heic)$/i.test(d.filename || '');
  const photos = docs.filter((d) => isImage(d) && d.url);
  const files = docs.filter((d) => !(isImage(d) && d.url));
  return (
    <section className="card-lg" data-testid="portal-documents">
      <div className="flex items-center gap-2 mb-2">
        <ImageIcon size={14} className="text-teal" />
        <p className="text-[12px] uppercase font-bold text-ink-muted tracking-wider">
          {t('cp_portal_documents')}
        </p>
      </div>
      {photos.length > 0 && (
        <ul className="grid grid-cols-3 sm:grid-cols-4 gap-2 mb-2">
          {photos.map((d) => (
            <li key={d.id}>
              <a href={d.url} target="_blank" rel="noopener noreferrer" className="block">
                <img src={d.url} alt={d.caption || d.filename || ''} loading="lazy"
                     className="w-full aspect-square object-cover rounded-[8px] bg-cream-deep" />
              </a>
              {(PHASE_LABEL[d.kind] || d.caption) && (
                <p className="text-[12px] text-ink-muted mt-0.5 truncate">
                  {[PHASE_LABEL[d.kind] ? t(PHASE_LABEL[d.kind]) : null, d.caption].filter(Boolean).join(' · ')}
                </p>
              )}
            </li>
          ))}
        </ul>
      )}
      {files.length > 0 && (
        <ul className="space-y-1.5">
          {files.map((d) => (
            <li key={d.id} className="text-sm flex items-center gap-2 min-w-0">
              <FileDown size={13} className="text-ink-muted shrink-0" />
              {d.url ? (
                <a href={d.url} target="_blank" rel="noopener noreferrer" className="text-teal underline truncate">
                  {d.caption || d.filename}
                </a>
              ) : (
                <span className="text-ink-muted truncate">
                  {d.caption || d.filename} · {t('cp_portal_doc_unavailable')}
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}


/** One invoice: what it is, whether it is still to be paid, and how. */
function PortalInvoice({ i, t, shareToken }) {
  const status = i.cancelled ? 'cancelled'
    : i.type === 'storno' ? 'storno'
    : i.payment_state || 'unpaid';
  const pill = status === 'paid' ? 'bg-green-pos/15 text-green-text'
    : (status === 'cancelled' || status === 'storno') ? 'bg-cream-deep text-ink-muted'
    : 'bg-amber/15 text-amber-text';
  const pay = i.payable ? i.payment : null;
  return (
    <li className="py-2.5 text-sm" data-testid={`portal-invoice-${i.invoice_number}`}>
      <div className="flex items-center justify-between gap-2">
        <span className="font-mono text-[13px] text-ink-soft min-w-0">
          {i.invoice_number}
          <span className="ml-2 font-sans text-ink-muted inline-block">{fmtDate(i.issue_date)}</span>
        </span>
        <span className="flex items-center gap-2 whitespace-nowrap">
          <span className={`font-medium ${i.cancelled ? 'text-ink-muted line-through' : 'text-ink'}`}>
            {fmtEur(i.gross_total)}
          </span>
          <span className={`text-[12px] uppercase font-bold px-1.5 py-0.5 rounded-full ${pill}`}>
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
            className="inline-flex items-center gap-1 min-h-[44px] -my-2 lg:min-h-[28px] lg:my-0 text-[13px] text-teal underline"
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
              <figcaption className="text-[12px] text-ink-muted mt-1 max-w-[96px] mx-auto">{t('portal_inv_qr_hint')}</figcaption>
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
        <span className="block text-[12px] font-normal text-ink-muted">
          {business
            ? t('portal_net')
            : `${t('portal_incl_vat')} · ${fmtEur(c.net_amount)} ${t('portal_net')}`}
        </span>
      )}
    </p>
  );
}
