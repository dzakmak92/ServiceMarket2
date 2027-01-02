import React, { useState, useEffect, useCallback } from 'react';
import api from '../../../api/client';
import { showError } from '../../../utils/showError';
import LoadError from '../../../components/LoadError';
import useUnsavedGuard from '../../../hooks/useUnsavedGuard';
import { useLang } from '../../../contexts/LangContext';
import { Loader2, AlertTriangle, Clock, Link2, CheckCircle2 } from 'lucide-react';
import { ACard, AdmHead, Loading, Seg } from '../ui';

/* Art. 12-22 requests from /data-rights and objections from /remove. Each
   carries the one-month deadline it was filed with (Art. 12(3)); open ones are
   sorted by it, and an overdue one is marked, because that is the only thing
   an operator must not miss here. */

const STATUSES = ['open', 'in_progress', 'answered', 'refused'];
const PILL = { open: 't-progress', in_progress: 't-info', answered: 't-ok', refused: 't-muted' };

const fmtDate = (v) => (v ? new Date(v).toLocaleDateString('de-AT') : '—');

function daysLeft(due) {
  return Math.ceil((new Date(due).getTime() - Date.now()) / 86400000);
}

function RequestCard({ r, onSave, t }) {
  const [status, setStatus] = useState(r.status);
  const [note, setNote] = useState(r.response_note || '');
  const [busy, setBusy] = useState(false);
  useUnsavedGuard(status !== r.status || note !== (r.response_note || ''));
  const pending = r.status === 'open' || r.status === 'in_progress';
  const left = daysLeft(r.due_at);
  const typeLabel = r.kind === 'removal' ? t('apr_kind_removal') : t(`dsr_type_${r.request_type}`);

  const save = async () => {
    setBusy(true);
    try { await onSave(r.id, { status, response_note: note }); } finally { setBusy(false); }
  };

  return (
    <div className="rq" data-testid={`privacy-request-${r.id}`}>
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div className="min-w-0">
          <p className="text-[14px] font-semibold">{typeLabel}</p>
          <p className="meta break-all">
            {r.name || r.business_name || '—'} · {r.email}
          </p>
        </div>
        <span className={`tag ${PILL[r.status] || 't-progress'}`}>{t(`apr_status_${r.status}`)}</span>
      </div>
      <div className="flex items-center gap-3 flex-wrap text-xs">
        <span className="text-[color:var(--d-ink-2)]">{t('apr_submitted', { date: fmtDate(r.submitted_at) })}</span>
        {pending ? (
          <span className={`inline-flex items-center gap-1 font-semibold ${r.overdue ? 'text-red-warn' : left <= 7 ? 'text-amber-deep' : 'text-ink-soft'}`}
                data-testid="privacy-request-due">
            {r.overdue ? <AlertTriangle size={12} /> : <Clock size={12} />}
            {r.overdue ? t('apr_overdue', { date: fmtDate(r.due_at) }) : t('apr_due_in', { date: fmtDate(r.due_at), days: left })}
          </span>
        ) : (
          <span className="text-ink-muted">{t('apr_closed_on', { date: fmtDate(r.answered_at) })}</span>
        )}
      </div>
      {r.kind === 'removal' && (r.ref_code || r.phone) && (
        <p className="text-xs text-ink-soft" data-testid="privacy-request-given">
          {r.ref_code && <span className="mr-3">{t('apr_ref', { ref: r.ref_code })}</span>}
          {r.phone && <span>{t('apr_phone', { phone: r.phone })}</span>}
        </p>
      )}
      {/* An objection that found no business on the Prospector list is not
          enforced by anything yet: the owner has to find it by hand. */}
      {r.kind === 'removal' && r.prospect_match === 'unmatched' && (
        <p className="flex items-start gap-1.5 text-xs font-semibold text-red-warn bg-red-50 rounded-lg p-2.5"
           data-testid="privacy-request-unmatched">
          <AlertTriangle size={13} className="shrink-0 mt-px" /> {t('apr_unmatched')}
        </p>
      )}
      {r.kind === 'removal' && r.prospect_match === 'matched' && (
        <p className="flex items-center gap-1.5 text-xs text-green-text" data-testid="privacy-request-matched">
          <Link2 size={12} /> {t('apr_matched', { refs: (r.matched_refs || []).join(', ') })}
        </p>
      )}
      {r.details && (
        <p className="text-[13px] whitespace-pre-wrap bg-[#fcf8f0] border border-[color:var(--d-line)] rounded-[10px] p-3">{r.details}</p>
      )}
      <div className="grid3">
        <select value={status} onChange={(e) => setStatus(e.target.value)} className="admin-input"
                aria-label={t('admin_th_status')} data-testid="privacy-request-status">
          {STATUSES.map((s) => <option key={s} value={s}>{t(`apr_status_${s}`)}</option>)}
        </select>
        <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={2} className="admin-input"
                  placeholder={t('apr_note_hint')} data-testid="privacy-request-note" />
        <button type="button" onClick={save} disabled={busy} className="btn primary"
                data-testid="privacy-request-save">
          {busy ? <Loader2 size={12} className="animate-spin" /> : null}
          {t('apr_save')}
        </button>
      </div>
    </div>
  );
}

export default function AdminPrivacyRequests({ flash }) {
  const { t } = useLang();
  const [filter, setFilter] = useState('pending');
  const [rows, setRows] = useState([]);
  const [meta, setMeta] = useState({ pending: 0, overdue: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  /* quiet: after a save, so that answers typed in the other requests stay. */
  const load = useCallback(async (quiet) => {
    if (!quiet) setLoading(true);
    setError(null);
    try {
      const { data } = await api.get('/api/privacy/admin/requests',
        { params: filter === 'all' ? {} : { status: filter } });
      setRows(data.requests || []);
      setMeta({ pending: data.pending || 0, overdue: data.overdue || 0 });
    } catch (e) {
      setError(e);
    } finally { setLoading(false); }
  }, [filter]);

  useEffect(() => { load(); }, [load]);

  const save = async (id, body) => {
    try {
      await api.patch(`/api/privacy/admin/requests/${id}`, body);
      flash?.(t('apr_saved'));
      await load(true);
    } catch (e) {
      showError(e);
    }
  };

  return (
    <div className="contents" data-testid="admin-privacy-requests">
      <AdmHead title={t('rsa_nav_privacy')} sub={t('apr_desc')} />
      <ACard title={t('apr_title')} testid="privacy-requests-card"
             right={(
               <span className="flex items-center gap-3 flex-wrap justify-end">
                 <span className="meta">{t('apr_counts', { pending: meta.pending, overdue: meta.overdue })}</span>
                 <Seg label={t('apr_title')} value={filter} onChange={setFilter}
                      options={['pending', 'all'].map((f) => ({ value: f, label: t(`apr_filter_${f}`), testid: `privacy-filter-${f}` }))} />
               </span>
             )}>
        {loading ? (
          <Loading />
        ) : error ? (
          <LoadError error={error} title={t('apr_load_error')} compact className="px-4" onRetry={() => load()} />
        ) : rows.length === 0 ? (
          <div className="acard-empty big" data-testid="privacy-requests-empty">
            <CheckCircle2 size={30} className="ico" />
            <div><b>{t('apr_empty')}</b><small>{t('rsa_privacy_deadline')}</small></div>
          </div>
        ) : (
          rows.map((r) => <RequestCard key={r.id} r={r} onSave={save} t={t} />)
        )}
      </ACard>
    </div>
  );
}
