import React, { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, Loader2, Search } from 'lucide-react';
import api from '../../../api/client';
import LoadError from '../../../components/LoadError';
import { useLang } from '../../../contexts/LangContext';
import { ACard, AdmHead, ATag, Loading } from '../ui';
import { SECTION_KEYS, usageSummary } from '../../../utils/planLogic';
import { fmtEur } from '../../../utils/money';
import AboPanel from './AboPanel';

/* Pläne (go-live package P5): every business with its plan, status, trial
   end, usage per section and held website enquiries; activate a plan,
   extend a trial, end a plan; the businesses' plan requests. Every action
   is recorded on the server (plan_events: who, when, what). Admin only:
   the routes answer 403 to anyone else. */

const fmtDate = (v) => (v ? new Date(v).toLocaleDateString('de-AT') : '—');
const TONE = { trial: 'info', active: 'ok', ended: 'warn' };
const errText = (e, fallback) => (typeof e?.response?.data?.detail === 'string' ? e.response.data.detail : fallback);

function BusinessRow({ b, plans, onAction, onAbo, labels, t }) {
  // Preselect what the business asked for, else its active plan, else the first plan.
  const firstPick = () => {
    if (b.open_request && plans.some((p) => p.key === b.open_request)) return b.open_request;
    return b.status === 'active' ? b.plan : plans[0]?.key || 'solo';
  };
  const [pick, setPick] = useState(firstPick);
  useEffect(() => { setPick(firstPick()); }, [b.open_request, b.status, b.plan]); // eslint-disable-line react-hooks/exhaustive-deps
  const [days, setDays] = useState(14);
  const [busy, setBusy] = useState('');
  const run = async (what, fn) => {
    setBusy(what);
    try { await fn(); } finally { setBusy(''); }
  };
  return (
    <tr data-testid={`plan-row-${b.pro_id}`}>
      <td data-label={t('rsa_th_business')}>
        <b className="font-semibold">{b.business_name || b.owner_name || '—'}</b>
        <small className="block text-[12px] text-[color:var(--d-ink-2)] truncate max-w-[220px]">{b.email}</small>
      </td>
      <td data-label={t('w1t_adm_plan')}>
        <span className="block">{b.plan_name}</span>
        <ATag tone={b.unlimited ? 'muted' : TONE[b.status] || 'neutral'} testid={`plan-status-${b.pro_id}`}>
          {b.unlimited ? t('w1t_adm_admin') : t(`w1t_status_${b.status}_tag`)}
        </ATag>
        {b.abo && (
          <small className="block text-[12px] text-ink-soft mt-1" data-testid={`plan-abo-line-${b.pro_id}`}>
            {t('b4a_adm_line', { v: fmtEur(b.abo.price_month) })}
            {b.abo.ends_on ? ` · ${t('b4a_adm_line_end', { d: fmtDate(b.abo.ends_on) })}` : ''}
          </small>
        )}
        {b.repeat_of && (
          <small className="block text-[12px] text-amber-deep mt-1" data-testid={`plan-repeat-${b.pro_id}`}>
            {t('w1t_adm_repeat', { name: b.repeat_of })}</small>
        )}
        {b.open_request && (
          <small className="block text-[12px] text-amber-deep mt-1">{t('w1t_adm_wants', { plan: b.open_request_name || b.open_request })}</small>
        )}
      </td>
      <td data-label={t('w1t_adm_trial_end')} className="text-ink-soft">
        {b.status === 'trial' ? fmtDate(b.trial_ends_at) : b.status === 'ended' ? fmtDate(b.ended_since) : '—'}
      </td>
      <td data-label={t('w1t_adm_usage')} className="text-[12px] text-ink-soft max-w-[260px]">
        {usageSummary(b.usage, labels) || '—'}
        {b.held_enquiries > 0 && (
          <small className="block font-semibold text-amber-deep">{t('w1t_adm_held', { n: b.held_enquiries })}</small>
        )}
      </td>
      <td>
        <div className="flex flex-col gap-1.5 items-stretch min-w-[220px]">
          <div className="flex gap-1.5">
            <select className="admin-input flex-1" value={pick} onChange={(e) => setPick(e.target.value)}
                    aria-label={t('w1t_adm_plan')} data-testid={`plan-pick-${b.pro_id}`}>
              {plans.map((p) => <option key={p.key} value={p.key}>{p.name}</option>)}
            </select>
            <button type="button" className="admin-btn admin-btn-sm" disabled={!!busy}
                    onClick={() => run('activate', () => onAction(b, 'activate', { plan: pick }))}
                    data-testid={`plan-activate-${b.pro_id}`}>
              {busy === 'activate' && <Loader2 size={12} className="animate-spin" />}{t('w1t_adm_activate')}
            </button>
          </div>
          <div className="flex gap-1.5">
            <input type="number" min={1} max={365} className="admin-input w-20" value={days}
                   onChange={(e) => setDays(e.target.value)} aria-label={t('w1t_adm_days')}
                   data-testid={`plan-days-${b.pro_id}`} />
            <button type="button" className="admin-btn admin-btn-ghost admin-btn-sm" disabled={!!busy || b.status === 'active'}
                    onClick={() => run('extend', () => onAction(b, 'extend', { days: Number(days) }))}
                    data-testid={`plan-extend-${b.pro_id}`}>
              {busy === 'extend' && <Loader2 size={12} className="animate-spin" />}{t('w1t_adm_extend')}
            </button>
            <button type="button" className="admin-btn admin-btn-ghost admin-btn-sm" disabled={!!busy || b.status === 'ended'}
                    onClick={() => {
                      if (window.confirm([t('w1t_adm_end_confirm', { name: b.business_name || b.email }),
                        b.abo && !b.abo.ended ? t('b4a_adm_end_confirm') : null].filter(Boolean).join(' '))) {
                        run('end', () => onAction(b, 'end'));
                      }
                    }}
                    data-testid={`plan-end-${b.pro_id}`}>
              {t('w1t_adm_end')}
            </button>
          </div>
          <button type="button" className="admin-btn admin-btn-ghost admin-btn-sm" onClick={() => onAbo(b)}
                  data-testid={`plan-abo-${b.pro_id}`}>{t(b.abo ? 'b4a_adm_open' : 'b4a_adm_open_new')}</button>
        </div>
      </td>
    </tr>
  );
}

export default function AdminPlans({ flash }) {
  const { t } = useLang();
  const [rows, setRows] = useState(null);
  const [plans, setPlans] = useState([]);
  const [requests, setRequests] = useState(null);
  const [q, setQ] = useState('');
  const [aboOf, setAboOf] = useState(null);
  const [error, setError] = useState(null);

  const labels = Object.fromEntries(SECTION_KEYS.map((s) => [s, t(`w1t_sec_${s}`)]));

  const load = useCallback(async (query = '') => {
    setError(null);
    try {
      const [b, r] = await Promise.all([
        api.get('/api/admin/plans', { params: query ? { q: query } : {} }),
        api.get('/api/admin/plan-requests', { params: { status: 'open' } }),
      ]);
      setRows(b.data.businesses || []);
      setPlans(b.data.plans || []);
      setRequests(r.data.requests || []);
    } catch (e) {
      setError(e);
      setRows((x) => x || []);
      setRequests((x) => x || []);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const onAction = async (b, what, body) => {
    try {
      const url = what === 'activate' ? `/api/admin/plans/${b.pro_id}/activate`
        : what === 'extend' ? `/api/admin/plans/${b.pro_id}/extend`
          : `/api/admin/plans/${b.pro_id}/end`;
      const { data } = await api.post(url, body || {});
      const name = b.business_name || b.email;
      flash?.(what === 'activate' ? t('w1t_adm_done_activate', { name, n: data.released || 0 })
        : what === 'extend' ? t('w1t_adm_done_extend', { name, date: fmtDate(data.trial_ends_at) })
          : t('w1t_adm_done_end', { name }));
      load(q);
    } catch (e) {
      flash?.(errText(e, t('w1t_adm_failed')));
    }
  };

  const done = async (r) => {
    try {
      await api.post(`/api/admin/plan-requests/${r.id}/done`);
      flash?.(t('w1t_adm_request_done'));
      load(q);
    } catch (e) {
      flash?.(errText(e, t('w1t_adm_failed')));
    }
  };

  const aboRow = (rows || []).find((b) => b.pro_id === aboOf);

  return (
    <div className="contents" data-testid="admin-plans">
      <AdmHead title={t('w1t_adm_title')} sub={t('w1t_adm_sub')} />
      {error && <LoadError error={error} title={t('w1t_load_error')} compact onRetry={() => load(q)} />}

      <ACard title={t('w1t_adm_requests')} testid="plan-requests-card">
        {requests === null ? <Loading /> : requests.length === 0 ? (
          <div className="acard-empty" data-testid="plan-requests-empty">
            <CheckCircle2 size={22} className="ico" /><div><b>{t('w1t_adm_no_requests')}</b></div>
          </div>
        ) : (
          <ul className="divide-y divide-[color:var(--d-line)]">
            {requests.map((r) => (
              <li key={r.id} className="py-2.5 flex items-center gap-3 flex-wrap" data-testid={`plan-request-${r.id}`}>
                <span className="flex-1 min-w-[200px]">
                  <b className="font-semibold">{r.business_name || r.email}</b>
                  <small className="block text-[12px] text-[color:var(--d-ink-2)]">
                    {t('w1t_adm_request_line', { plan: r.plan_name, date: fmtDate(r.created_at) })}
                  </small>
                </span>
                <button type="button" className="admin-btn admin-btn-ghost admin-btn-sm" onClick={() => done(r)}
                        data-testid={`plan-request-done-${r.id}`}>{t('w1t_adm_mark_done')}</button>
              </li>
            ))}
          </ul>
        )}
      </ACard>

      {aboRow && (
        <AboPanel key={aboRow.pro_id} business={aboRow} plans={plans} onClose={() => setAboOf(null)} onChanged={() => load(q)} />
      )}

      <ACard title={t('w1t_adm_businesses')} testid="plan-businesses-card"
             right={(
               <form className="flex items-center gap-1.5" onSubmit={(e) => { e.preventDefault(); load(q.trim()); }}>
                 <input className="admin-input" value={q} onChange={(e) => setQ(e.target.value)}
                        placeholder={t('w1t_adm_search')} aria-label={t('w1t_adm_search')} data-testid="plan-search" />
                 <button type="submit" className="admin-btn admin-btn-ghost admin-btn-sm min-w-[44px] lg:min-w-0" aria-label={t('w1t_adm_search')}>
                   <Search size={13} />
                 </button>
               </form>
             )}>
        {rows === null ? <Loading /> : rows.length === 0 ? (
          <p className="acard-empty" data-testid="plan-businesses-empty">{t('w1t_adm_no_businesses')}</p>
        ) : (
          <table className="admin-table">
            <thead>
              <tr>
                <th>{t('rsa_th_business')}</th>
                <th>{t('w1t_adm_plan')}</th>
                <th>{t('w1t_adm_trial_end')}</th>
                <th>{t('w1t_adm_usage')}</th>
                <th className="text-right">{t('admin_th_actions')}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((b) => (
                <BusinessRow key={b.pro_id} b={b} plans={plans} onAction={onAction} labels={labels} t={t}
                             onAbo={(x) => setAboOf(aboOf === x.pro_id ? null : x.pro_id)} />
              ))}
            </tbody>
          </table>
        )}
      </ACard>
    </div>
  );
}
