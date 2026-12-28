import React, { useState, useEffect, useCallback } from 'react';
import api from '../../../api/client';
import { useLang } from '../../../contexts/LangContext';
import { Loader2, ShieldCheck, AlertTriangle, Clock, Link2 } from 'lucide-react';

/* Art. 12-22 requests from /data-rights and objections from /remove. Each
   carries the one-month deadline it was filed with (Art. 12(3)); open ones are
   sorted by it, and an overdue one is marked, because that is the only thing
   an operator must not miss here. */

const STATUSES = ['open', 'in_progress', 'answered', 'refused'];
const PILL = { open: 'status-open', in_progress: 'status-in_progress', answered: 'status-done', refused: 'status-cancelled' };

const fmtDate = (v) => (v ? new Date(v).toLocaleDateString('de-AT') : '—');

function daysLeft(due) {
  return Math.ceil((new Date(due).getTime() - Date.now()) / 86400000);
}

function RequestCard({ r, onSave, t }) {
  const [status, setStatus] = useState(r.status);
  const [note, setNote] = useState(r.response_note || '');
  const [busy, setBusy] = useState(false);
  const pending = r.status === 'open' || r.status === 'in_progress';
  const left = daysLeft(r.due_at);
  const typeLabel = r.kind === 'removal' ? t('apr_kind_removal') : t(`dsr_type_${r.request_type}`);

  const save = async () => {
    setBusy(true);
    try { await onSave(r.id, { status, response_note: note }); } finally { setBusy(false); }
  };

  return (
    <div className="admin-card p-4 space-y-3" data-testid={`privacy-request-${r.id}`}>
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div className="min-w-0">
          <p className="text-sm font-semibold text-ink">{typeLabel}</p>
          <p className="text-xs text-ink-muted break-all">
            {r.name || r.business_name || '—'} · {r.email}
          </p>
        </div>
        <span className={`status-pill ${PILL[r.status] || 'status-pending'}`}>{t(`apr_status_${r.status}`)}</span>
      </div>
      <div className="flex items-center gap-3 flex-wrap text-xs">
        <span className="text-ink-muted">{t('apr_submitted', { date: fmtDate(r.submitted_at) })}</span>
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
        <p className="text-sm text-ink-soft whitespace-pre-wrap bg-cream-soft rounded-lg p-3">{r.details}</p>
      )}
      <div className="grid gap-2 sm:grid-cols-[180px_1fr_auto] items-start">
        <select value={status} onChange={(e) => setStatus(e.target.value)} className="admin-input"
                aria-label={t('admin_th_status')} data-testid="privacy-request-status">
          {STATUSES.map((s) => <option key={s} value={s}>{t(`apr_status_${s}`)}</option>)}
        </select>
        <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={2} className="admin-input"
                  placeholder={t('apr_note_hint')} data-testid="privacy-request-note" />
        <button onClick={save} disabled={busy} className="admin-btn admin-btn-primary admin-btn-sm"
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
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true); setError('');
    try {
      const { data } = await api.get('/api/privacy/admin/requests',
        { params: filter === 'all' ? {} : { status: filter } });
      setRows(data.requests || []);
      setMeta({ pending: data.pending || 0, overdue: data.overdue || 0 });
    } catch (e) {
      setError(e.response?.data?.detail || t('apr_load_error'));
    } finally { setLoading(false); }
  }, [filter, t]);

  useEffect(() => { load(); }, [load]);

  const save = async (id, body) => {
    try {
      await api.patch(`/api/privacy/admin/requests/${id}`, body);
      flash?.(t('apr_saved'));
      load();
    } catch (e) {
      flash?.(e.response?.data?.detail || t('apr_load_error'));
    }
  };

  return (
    <div className="space-y-4" data-testid="admin-privacy-requests">
      <div className="flex items-start gap-3">
        <ShieldCheck size={18} className="text-teal mt-0.5 shrink-0" />
        <div>
          <p className="text-sm font-semibold text-ink">{t('apr_title')}</p>
          <p className="text-xs text-ink-muted">{t('apr_desc')}</p>
        </div>
      </div>
      <div className="flex items-center gap-2 flex-wrap">
        {['pending', 'all'].map((f) => (
          <button key={f} onClick={() => setFilter(f)}
                  className={`admin-btn admin-btn-sm ${filter === f ? 'admin-btn-primary' : 'admin-btn-ghost'}`}
                  data-testid={`privacy-filter-${f}`}>
            {t(`apr_filter_${f}`)}
          </button>
        ))}
        <span className="text-xs text-ink-muted">
          {t('apr_counts', { pending: meta.pending, overdue: meta.overdue })}
        </span>
      </div>
      {loading ? (
        <div className="py-10 text-center"><Loader2 className="animate-spin inline text-ink-muted" size={18} /></div>
      ) : error ? (
        <p className="text-sm text-red-warn">{error}</p>
      ) : rows.length === 0 ? (
        <p className="text-sm text-ink-muted py-6 text-center" data-testid="privacy-requests-empty">{t('apr_empty')}</p>
      ) : (
        <div className="space-y-3">
          {rows.map((r) => <RequestCard key={r.id} r={r} onSave={save} t={t} />)}
        </div>
      )}
    </div>
  );
}
