import React, { useCallback, useEffect, useState } from 'react';
import { Download, Loader2, RotateCcw, Search } from 'lucide-react';
import api, { apiBase } from '../../../api/client';
import LoadError from '../../../components/LoadError';
import { useLang } from '../../../contexts/LangContext';
import { ACard, AdmHead, Loading } from '../ui';
import { AUDIT_PAGE, actionFamilies, auditParams, auditQuery, auditTime, detailsLine } from '../security';

/* Protokoll (W3-ADMINSEC): every change made through an admin or owner
   route, newest first (services/admin_audit, migration 106). Filter by who,
   what, on what and when; the same filters export as CSV. Details carry no
   personal data or secrets: field names, short codes and ids only. */

const EMPTY = { actor: '', action: '', target_type: '', target_id: '', from: '', to: '' };

export default function AdminProtokoll() {
  const { t } = useLang();
  const [facets, setFacets] = useState(null);
  const [form, setForm] = useState(EMPTY);
  const [applied, setApplied] = useState(EMPTY);
  const [rows, setRows] = useState(null);
  const [total, setTotal] = useState(0);
  const [retention, setRetention] = useState(null);
  const [more, setMore] = useState(false);
  const [error, setError] = useState(null);

  const load = useCallback(async (filters, offset = 0) => {
    setError(null);
    try {
      const { data } = await api.get('/api/admin/audit', {
        params: { ...auditParams(filters, offset), limit: AUDIT_PAGE },
      });
      setRows((prev) => (offset && prev ? [...prev, ...data.entries] : data.entries));
      setTotal(data.total || 0);
      setRetention(data.retention_days ?? null);
    } catch (e) {
      setError(e);
      setRows((r) => r || []);
    }
  }, []);

  useEffect(() => {
    load(EMPTY);
    api.get('/api/admin/audit/facets').then(({ data }) => setFacets(data)).catch(() => setFacets({}));
  }, [load]);

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const apply = (e) => { e?.preventDefault(); setApplied(form); load(form); };
  const reset = () => { setForm(EMPTY); setApplied(EMPTY); load(EMPTY); };
  const loadMore = async () => { setMore(true); await load(applied, rows?.length || 0); setMore(false); };

  const actions = facets?.actions || [];
  const families = actionFamilies(actions);

  return (
    <div className="contents" data-testid="admin-protokoll">
      <AdmHead title={t('w3a_log_title')} sub={t('w3a_log_sub')}>
        <a className="admin-btn admin-btn-ghost admin-btn-sm" download
           href={`${apiBase}/api/admin/audit/export.csv${auditQuery(applied)}`} data-testid="audit-export">
          <Download size={13} />{t('w3a_log_csv')}
        </a>
      </AdmHead>
      {error && <LoadError error={error} compact onRetry={() => load(applied)} />}

      <ACard testid="audit-filters">
        <form className="flex flex-wrap items-end gap-2" onSubmit={apply}>
          <label className="flex flex-col text-[12px] gap-1">
            {t('w3a_log_actor')}
            <select className="admin-input" value={form.actor} onChange={set('actor')} data-testid="audit-f-actor">
              <option value="">{t('w3a_log_all')}</option>
              {(facets?.actors || []).map((a) => (
                <option key={a.id} value={a.id}>{a.name || a.email || a.id}</option>
              ))}
            </select>
          </label>
          <label className="flex flex-col text-[12px] gap-1">
            {t('w3a_log_action')}
            <select className="admin-input" value={form.action} onChange={set('action')} data-testid="audit-f-action">
              <option value="">{t('w3a_log_all')}</option>
              {families.length > 0 && (
                <optgroup label={t('w3a_log_families')}>
                  {families.map((f) => <option key={`f-${f}`} value={f}>{f}.*</option>)}
                </optgroup>
              )}
              <optgroup label={t('w3a_log_actions')}>
                {actions.map((a) => <option key={a.action} value={a.action}>{a.action} ({a.n})</option>)}
              </optgroup>
            </select>
          </label>
          <label className="flex flex-col text-[12px] gap-1">
            {t('w3a_log_target')}
            <select className="admin-input" value={form.target_type} onChange={set('target_type')} data-testid="audit-f-type">
              <option value="">{t('w3a_log_all')}</option>
              {(facets?.target_types || []).map((x) => (
                <option key={x.target_type} value={x.target_type}>{x.target_type}</option>
              ))}
            </select>
          </label>
          <label className="flex flex-col text-[12px] gap-1">
            {t('w3a_log_target_id')}
            <input className="admin-input w-40" value={form.target_id} onChange={set('target_id')}
                   data-testid="audit-f-target-id" />
          </label>
          <label className="flex flex-col text-[12px] gap-1">
            {t('w3a_log_from')}
            <input type="date" className="admin-input" value={form.from} onChange={set('from')} data-testid="audit-f-from" />
          </label>
          <label className="flex flex-col text-[12px] gap-1">
            {t('w3a_log_to')}
            <input type="date" className="admin-input" value={form.to} onChange={set('to')} data-testid="audit-f-to" />
          </label>
          <button type="submit" className="admin-btn admin-btn-sm" data-testid="audit-apply">
            <Search size={13} />{t('w3a_log_apply')}
          </button>
          <button type="button" className="admin-btn admin-btn-ghost admin-btn-sm" onClick={reset} data-testid="audit-reset">
            <RotateCcw size={13} />{t('w3a_log_reset')}
          </button>
        </form>
      </ACard>

      <ACard title={t('w3a_log_entries')} testid="audit-list"
             note={rows ? t('w3a_log_count', { n: rows.length, total }) : ''}>
        <p className="meta mb-2" data-testid="audit-retention">
          {retention ? t('w3a_log_retention', { n: retention }) : t('w3a_log_retention_keep')}
        </p>
        {rows === null ? <Loading /> : rows.length === 0 ? (
          <p className="acard-empty" data-testid="audit-empty">{t('w3a_log_empty')}</p>
        ) : (
          <table className="admin-table">
            <thead>
              <tr>
                <th>{t('w3a_log_when')}</th>
                <th>{t('w3a_log_actor')}</th>
                <th>{t('w3a_log_action')}</th>
                <th>{t('w3a_log_target')}</th>
                <th>{t('w3a_log_details')}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id} data-testid={`audit-row-${r.id}`}>
                  <td data-label={t('w3a_log_when')} className="whitespace-nowrap">{auditTime(r.created_at)}</td>
                  <td data-label={t('w3a_log_actor')}>
                    <span className="block truncate max-w-[200px]">{r.actor_name || r.actor_email || t('w3a_log_deleted')}</span>
                  </td>
                  <td data-label={t('w3a_log_action')}>
                    <code className="text-[12px]">{r.action}</code>
                    <small className="block text-[12px] lg:text-[11px] text-[color:var(--d-ink-2)]">{r.method} {r.route}</small>
                  </td>
                  <td data-label={t('w3a_log_target')}>
                    <span className="block">{r.target_type || '—'}</span>
                    {r.target_id && (
                      <button type="button" className="text-[12px] lg:text-[11px] underline font-mono truncate max-w-[180px] block min-h-[44px] lg:min-h-0"
                              title={t('w3a_log_filter_target')}
                              onClick={() => {
                                const f = { ...EMPTY, target_type: r.target_type || '', target_id: r.target_id };
                                setForm(f); setApplied(f); load(f);
                              }}>
                        {r.target_id}
                      </button>
                    )}
                  </td>
                  <td data-label={t('w3a_log_details')} className="text-[12px] break-words max-w-[320px]">
                    {detailsLine(r.details)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {rows && rows.length < total && (
          <button type="button" className="admin-btn admin-btn-ghost admin-btn-sm mt-2" onClick={loadMore}
                  disabled={more} data-testid="audit-more">
            {more && <Loader2 size={12} className="animate-spin" />}{t('w3a_log_more')}
          </button>
        )}
      </ACard>
    </div>
  );
}
