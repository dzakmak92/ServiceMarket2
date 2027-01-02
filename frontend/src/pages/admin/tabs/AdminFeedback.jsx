import React, { useState, useEffect, useCallback } from 'react';
import { useLang } from '../../../contexts/LangContext';
import useSheetModal from '../../../hooks/useSheetModal';
import api, { formatError } from '../../../api/client';
import AdminPagination from '../../../components/admin/AdminPagination';
import { ACard, AdmHead, AdmToolbar, Loading } from '../ui';
import { MessageSquare, Lightbulb, AlertOctagon, CheckCircle, X } from 'lucide-react';

const KIND_META = {
  feedback: { icon: MessageSquare, label: 'rsa_fb_kind_feedback', tone: 'bg-[#d9e7eb] text-[#1f4d5e]' },
  feature:  { icon: Lightbulb, label: 'rsa_fb_kind_feature', tone: 'bg-[#fbebcb] text-[#8a5a10]' },
  issue:    { icon: AlertOctagon, label: 'rsa_fb_kind_issue', tone: 'bg-[#f8e1e4] text-[#ab3c4a]' },
};

const STATUS_META = {
  open:         { label: 'rsa_fb_st_open', tone: 't-progress' },
  in_progress:  { label: 'rsa_fb_st_in_progress', tone: 't-info' },
  resolved:     { label: 'rsa_fb_st_resolved', tone: 't-ok' },
  closed:       { label: 'rsa_fb_st_closed', tone: 't-muted' },
};

function StatusPill({ status }) {
  const { t } = useLang();
  const m = STATUS_META[status] || STATUS_META.open;
  return <span className={`tag ${m.tone}`}>{t(m.label)}</span>;
}

function DetailDrawer({ item, onClose, onUpdate }) {
  const { t } = useLang();
  const [status, setStatus] = useState(item.status);
  const [response, setResponse] = useState(item.admin_response || '');
  const [busy, setBusy] = useState(false);
  const dirty = status !== item.status || response !== (item.admin_response || '');
  const { panel, dialogProps, close } = useSheetModal(true, onClose, { label: item.subject, dirty });
  const submit = async () => {
    setBusy(true);
    try {
      await onUpdate(item.id, { status, admin_response: response });
      onClose();
    } catch {
      /* onUpdate has shown the error; keep the drawer open with the text */
    } finally { setBusy(false); }
  };
  return (
    <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4" data-testid="feedback-detail">
      <div ref={panel} {...dialogProps} className="dlg bg-paper rounded-2xl max-w-2xl w-full p-5 max-h-[85vh] overflow-auto">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2">
            <h3 className="font-headings font-bold text-ink text-lg">{item.subject}</h3>
            <StatusPill status={item.status} />
          </div>
          <button type="button" onClick={close} aria-label={t('btn_close')} className="tap-44 p-1 rounded hover:bg-cream-deep" data-testid="feedback-detail-close">
            <X size={16} />
          </button>
        </div>
        <p className="text-xs text-ink-muted mb-3">
          {item.user_name} · {item.user_email} · {t((KIND_META[item.kind] || KIND_META.feedback).label)}
          {item.rating && ` · ${'★'.repeat(item.rating)}${'☆'.repeat(5 - item.rating)}`}
        </p>
        <p className="text-sm text-ink-soft whitespace-pre-wrap mb-4 bg-cream-soft p-3 rounded-lg">{item.message}</p>

        <div className="space-y-3">
          <div>
            <label className="text-[13px] font-semibold text-[color:var(--d-ink-2)] block mb-1">{t('admin_th_status')}</label>
            <select
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              className="admin-input w-full"
              data-testid="feedback-status-select"
            >
              {Object.entries(STATUS_META).map(([k, m]) => <option key={k} value={k}>{t(m.label)}</option>)}
            </select>
          </div>
          <div>
            <label className="text-[13px] font-semibold text-[color:var(--d-ink-2)] block mb-1">{t('adm_response')}</label>
            <textarea
              value={response}
              onChange={(e) => setResponse(e.target.value)}
              rows={4}
              className="admin-input w-full"
              placeholder={t('adm_response_hint')}
              data-testid="feedback-response"
            />
          </div>
        </div>

        <div className="flex justify-end gap-2 mt-4">
          <button type="button" onClick={close} disabled={busy} className="btn secondary">{t('btn_cancel')}</button>
          <button
            onClick={submit}
            disabled={busy}
            className="btn primary"
            data-testid="feedback-save"
          >{busy ? t('rsa_saving') : t('rsa_save_changes')}</button>
        </div>
      </div>
    </div>
  );
}

export default function AdminFeedback({ flash }) {
  const { t } = useLang();
  const [items, setItems] = useState([]);
  const [counts, setCounts] = useState({});
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [perPage, setPerPage] = useState(25);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState('');

  const [filters, setFilters] = useState({ kind: 'all', status: 'all' });
  const [search, setSearch] = useState('');
  const [year, setYear] = useState(null);

  const load = useCallback(() => {
    setLoading(true);
    const params = new URLSearchParams();
    if (filters.kind && filters.kind !== 'all') params.set('kind', filters.kind);
    if (filters.status && filters.status !== 'all') params.set('status', filters.status);
    if (search) params.set('q', search);
    if (year) params.set('year', year);
    params.set('page', page);
    params.set('per_page', perPage);
    setError('');
    api.get(`/api/admin/feedback?${params.toString()}`)
      .then((r) => {
        setItems(r.data.items || []);
        setCounts(r.data.counts || {});
        setTotal(r.data.total || 0);
      })
      // A failed load must not read as "no feedback yet".
      .catch((e) => { setItems([]); setError(formatError(e)); })
      .finally(() => setLoading(false));
  }, [filters, search, year, page, perPage]);

  useEffect(() => { load(); }, [load]);

  const update = async (id, payload) => {
    try {
      await api.patch(`/api/admin/feedback/${id}`, payload);
      flash?.(t('adm_fb_saved'));
      load();
    } catch (e) {
      flash?.(formatError(e));
      throw e;
    }
  };

  return (
    <>
      <AdmHead title={t('rsa_nav_feedback')} sub={t('rsa_feedback_sub')} />
      <ACard testid="feedback-panel">
      <AdmToolbar
        t={t}
        filters={[
          { key: 'kind', label: t('rsa_fb_kind'), options: [
            { value: 'all', label: t('rsa_all'), count: counts.all },
            { value: 'feedback', label: t('rsa_fb_kind_feedback'), count: counts.feedback },
            { value: 'feature', label: t('rsa_fb_kind_feature'), count: counts.feature },
            { value: 'issue', label: t('rsa_fb_kind_issue'), count: counts.issue },
          ] },
          { key: 'status', label: t('admin_th_status'), options: [
            { value: 'all', label: t('rsa_all') },
            { value: 'open', label: t('rsa_fb_st_open'), count: counts.status_open },
            { value: 'in_progress', label: t('rsa_fb_st_in_progress'), count: counts.status_in_progress },
            { value: 'resolved', label: t('rsa_fb_st_resolved'), count: counts.status_resolved },
            { value: 'closed', label: t('rsa_fb_st_closed'), count: counts.status_closed },
          ] },
        ]}
        values={filters}
        onChange={(k, v) => { setFilters({ ...filters, [k]: v }); setPage(1); }}
        search={{ placeholder: t('rsa_search_feedback'), value: search, onChange: (v) => { setSearch(v); setPage(1); } }}
        showYear
        yearValue={year}
        onYearChange={(v) => { setYear(v); setPage(1); }}
        totalLabel={t('rsa_n_results', { n: total })}
        onReset={() => { setFilters({ kind: 'all', status: 'all' }); setSearch(''); setYear(null); setPage(1); }}
      />

      {loading ? (
        <Loading />
      ) : error ? (
        <div className="errbox" data-testid="feedback-error">
          <p className="font-semibold">{t('adm_err_load')}</p>
          <p className="meta mt-1">{error}</p>
        </div>
      ) : items.length === 0 ? (
        <div className="acard-empty big" data-testid="feedback-empty">
          <MessageSquare size={30} className="ico" />
          <div><b>{t('adm_no_feedback')}</b></div>
        </div>
      ) : (
        <>
          <ul>
            {items.map((i) => {
              const meta = KIND_META[i.kind] || KIND_META.feedback;
              const Icon = meta.icon;
              return (
                <li key={i.id}>
                  <button type="button" className="fbrow" onClick={() => setSelected(i)} data-testid={`feedback-row-${i.id}`}>
                    <span className={`ico-box ${meta.tone}`} title={t(meta.label)}><Icon size={14} /></span>
                    <span className="min-w-0 flex-1">
                      <span className="flex items-center gap-2 flex-wrap">
                        <b className="font-semibold text-[14px] truncate">{i.subject}</b>
                        <StatusPill status={i.status} />
                      </span>
                      <span className="meta block truncate">{i.user_name} · {new Date(i.created_at).toLocaleDateString('de-AT')}</span>
                      <span className="block text-[13px] text-[color:var(--d-ink)] mt-1 line-clamp-2">{i.message}</span>
                    </span>
                    {i.admin_response && <CheckCircle size={14} className="text-[color:var(--d-ok)] flex-shrink-0 mt-1" aria-label={t('rsa_fb_answered')} />}
                  </button>
                </li>
              );
            })}
          </ul>
          <AdminPagination
            page={page}
            perPage={perPage}
            total={total}
            onPageChange={setPage}
            onPerPageChange={setPerPage}
          />
        </>
      )}
      </ACard>

      {selected && <DetailDrawer item={selected} onClose={() => setSelected(null)} onUpdate={update} />}
    </>
  );
}
