import React, { useState, useEffect, useCallback } from 'react';
import api, { formatError } from '../../../api/client';
import { useLang } from '../../../contexts/LangContext';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
} from 'recharts';
import { Users, AlertTriangle, MessageSquare, RefreshCw, ShieldCheck, ChevronRight, EyeOff, Wrench } from 'lucide-react';
import { ACard, ATag, Loading } from '../ui';
import {
  waitingCount, waitingNames, planGroups, planPrice, businessState,
} from '../sections';

function relativeTime(iso, lang) {
  if (!iso) return '';
  try {
    const s = Math.round((new Date(iso).getTime() - Date.now()) / 1000);
    const rtf = new Intl.RelativeTimeFormat(lang || 'de', { numeric: 'auto', style: 'short' });
    const a = Math.abs(s);
    if (a < 60) return rtf.format(s, 'second');
    if (a < 3600) return rtf.format(Math.round(s / 60), 'minute');
    if (a < 86400) return rtf.format(Math.round(s / 3600), 'hour');
    return rtf.format(Math.round(s / 86400), 'day');
  } catch {
    return '';
  }
}

const STATE_TONE = { active: 'ok', setup: 'warn', banned: 'bad' };

/* Counts from /api/admin/stats, never defaults. A failed load says so
   rather than reading as "0 users". Revenue, MRR and businesses per package
   are not shown because no billing rail exists: the design's "Monatlich €"
   and package counts have nothing behind them yet. */
export default function AdminOverview({ go }) {
  const { t, lang } = useLang();
  const [stats, setStats] = useState(null);
  const [signups, setSignups] = useState([]);
  const [activity, setActivity] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  /* Secondary panels: each fails on its own and never blocks the figures. */
  const [requests, setRequests] = useState(null);
  const [docs, setDocs] = useState(null);
  const [newest, setNewest] = useState(null);
  const [catalog, setCatalog] = useState(null);
  const [privacy, setPrivacy] = useState(null);
  const [setup, setSetup] = useState(null);

  const load = useCallback(() => {
    setLoading(true);
    setError('');
    Promise.all([
      api.get('/api/admin/stats'),
      api.get('/api/admin/signups'),
      api.get('/api/admin/recent-activity?limit=8'),
    ])
      .then(([s, g, a]) => {
        setStats(s.data);
        setSignups(g.data.series || []);
        setActivity(a.data.events || []);
      })
      .catch((e) => { setStats(null); setError(formatError(e)); })
      .finally(() => setLoading(false));
    api.get('/api/admin/trade-requests?status=pending').then((r) => setRequests(r.data.requests || [])).catch(() => setRequests([]));
    api.get('/api/admin/verifications').then((r) => setDocs(r.data.pros || [])).catch(() => setDocs([]));
    api.get('/api/admin/users?role=tradesperson&per_page=7').then((r) => setNewest(r.data)).catch(() => setNewest({ users: [], total: 0, failed: true }));
    api.get('/api/owner/catalog').then((r) => setCatalog(r.data)).catch(() => setCatalog({ failed: true }));
    api.get('/api/privacy/admin/requests', { params: { status: 'pending' } })
      .then((r) => setPrivacy({ pending: r.data.pending || 0, overdue: r.data.overdue || 0 }))
      .catch(() => setPrivacy(null));
    api.get('/api/admin/setup').then((r) => setSetup(r.data)).catch(() => setSetup(null));
  }, []);

  useEffect(() => { load(); }, [load]);

  if (loading) return <Loading label={t('rsa_loading')} />;

  if (error || !stats) {
    return (
      <ACard testid="overview-error">
        <div className="acard-b text-center py-8">
          <AlertTriangle size={24} className="mx-auto mb-2 text-red-warn" />
          <p className="text-sm font-semibold">{t('adm_ov_load_error')}</p>
          {error && <p className="meta mt-1">{error}</p>}
          <button type="button" onClick={load} className="btn secondary sm mt-3" data-testid="overview-retry">
            <RefreshCw size={13} /> {t('adm_retry')}
          </button>
        </div>
      </ACard>
    );
  }

  const waiting = waitingCount(requests, docs);
  const names = waitingNames(requests, docs);
  const fb = Number(stats.open_feedback || 0);

  const figs = [
    { key: 'pros', testid: 'stat-total-pros', label: t('rsa_k_pros'), value: stats.total_pros,
      sub: t('rsa_k_pros_sub', { n: stats.onboarded_pros }), to: 'users' },
    { key: 'jobs', testid: 'stat-active-jobs', label: t('adm_ov_active_jobs'), value: stats.active_jobs,
      sub: t('adm_ov_jobs_total').replace('{n}', stats.total_jobs) },
    { key: 'inv', testid: 'stat-invoices', label: t('rsa_k_invoices'), value: stats.invoices_30d,
      sub: t('adm_ov_quotes_30d').replace('{n}', stats.quotes_30d) },
    { key: 'wait', testid: 'stat-pending', label: t('rsa_k_waiting'), value: requests && docs ? waiting : '…',
      sub: fb > 0 ? `${t('rsa_k_waiting_sub')} · ${t('adm_ov_open_feedback').replace('{n}', fb)}` : t('rsa_k_waiting_sub'),
      tone: waiting > 0 ? 'warn' : '', to: 'trades' },
  ];

  const plans = planGroups(catalog).flatMap((g) => g.items || []);

  return (
    <>
      <div className="vstrip" aria-label={t('rsa_figures')}>
        {figs.map((f) => {
          const inner = (
            <>
              <span className="l">{f.label}</span>
              <span className="n"><b>{f.value}</b><small>{f.sub}</small></span>
            </>
          );
          return f.to ? (
            <button key={f.key} type="button" className={`v ${f.tone || ''}`} onClick={() => go?.(f.to)} data-testid={f.testid}>{inner}</button>
          ) : (
            <div key={f.key} className={`v ${f.tone || ''}`} data-testid={f.testid}>{inner}</div>
          );
        })}
      </div>

      {setup && (setup.missing_required > 0 || setup.jobs?.problems > 0) && (
        <button type="button" className="adm-todo bad" onClick={() => go?.('setup')} data-testid="overview-setup">
          <Wrench size={16} />
          <span className="grow">
            {setup.missing_required > 0 && <b>{t('b4s_ov_missing', { n: setup.missing_required })}</b>}
            {setup.missing_required > 0 && setup.jobs?.problems > 0 && ' · '}
            {setup.jobs?.problems > 0 && <b>{t('b4s_ov_jobs', { n: setup.jobs.problems })}</b>}
          </span>
          <span className="go">{t('rsa_open')}<ChevronRight size={16} /></span>
        </button>
      )}
      {waiting > 0 && (
        <button type="button" className="adm-todo" onClick={() => go?.('trades')} data-testid="overview-approvals">
          <ShieldCheck size={16} />
          <span className="grow">
            <b>{t('rsa_approvals_waiting', { n: waiting })}</b>
            {names.shown.length > 0 && ` · ${names.shown.join(', ')}${names.more ? ` ${t('rsa_and_more', { n: names.more })}` : ''}`}
          </span>
          <span className="go">{t('rsa_review')}<ChevronRight size={16} /></span>
        </button>
      )}
      {privacy && privacy.pending > 0 && (
        <button type="button" className={`adm-todo ${privacy.overdue ? 'bad' : ''}`} onClick={() => go?.('privacy')}
                data-testid="overview-privacy">
          <EyeOff size={16} />
          <span className="grow">
            <b>{t('rsa_privacy_waiting', { n: privacy.pending })}</b>
            {privacy.overdue > 0 ? ` · ${t('rsa_privacy_overdue', { n: privacy.overdue })}` : ` · ${t('rsa_privacy_deadline')}`}
          </span>
          <span className="go">{t('rsa_open')}<ChevronRight size={16} /></span>
        </button>
      )}

      <div className="adm-2">
        <ACard title={t('rsa_biz_title')} note={t('rsa_newest_first')} testid="overview-businesses">
          {!newest ? <Loading /> : newest.failed ? (
            <p className="errbox">{t('rsa_load_error')}</p>
          ) : newest.users.length === 0 ? (
            <p className="acard-empty">{t('rsa_no_businesses')}</p>
          ) : (
            <table className="adm-t">
              <colgroup><col /><col className="hide-sm" style={{ width: 130 }} /><col style={{ width: 120 }} /></colgroup>
              <thead><tr>
                <th>{t('rsa_th_business')}</th>
                <th className="hide-sm">{t('rsa_th_since')}</th>
                <th>{t('admin_th_status')}</th>
              </tr></thead>
              <tbody>
                {newest.users.map((u) => {
                  const st = businessState(u);
                  return (
                    <tr key={u.id}>
                      <td><b>{u.business_name || u.name || u.email}</b><small>{[u.city, u.business_name ? u.name : u.email].filter(Boolean).join(' · ')}</small></td>
                      <td className="hide-sm">{u.created_at ? new Date(u.created_at).toLocaleDateString('de-AT') : '—'}</td>
                      <td><ATag tone={STATE_TONE[st]}>{t(`rsa_state_${st}`)}</ATag></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
          <button type="button" className="acard-f" onClick={() => go?.('users')} data-testid="overview-all-businesses">
            {t('rsa_all_businesses', { n: newest?.total ?? stats.total_pros })}<ChevronRight size={14} />
          </button>
        </ACard>

        <ACard title={t('rsa_plans')} note={t('rsa_plans_note')} testid="overview-plans">
          {!catalog ? <Loading /> : catalog.failed ? (
            <p className="errbox">{t('rsa_load_error')}</p>
          ) : (
            <ul className="plsum">
              {plans.map((p) => (
                <li key={p.key}>
                  <span className="pn"><b>{p.name}</b><small>{p.unit}</small></span>
                  <span className={`pp ${p.price === 0 ? 'free' : ''}`}>{p.price === 0 ? t('rsa_free') : planPrice(p)}</span>
                </li>
              ))}
            </ul>
          )}
          <p className="plsum-t" data-testid="overview-no-billing">{t('adm_ov_no_billing')}</p>
          <button type="button" className="acard-f" onClick={() => go?.('pakete')} data-testid="overview-to-plans">
            {t('rsa_nav_pakete')}<ChevronRight size={14} />
          </button>
        </ACard>
      </div>

      <div className="adm-2 even">
        <ACard title={t('adm_ov_signups_title')} note={t('adm_ov_signups_sub').replace('{n}', stats.new_pros_30d)}
               testid="overview-signups-chart">
          <div className="acard-b">
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={signups} margin={{ top: 6, right: 6, left: -24, bottom: 0 }}>
                <CartesianGrid stroke="#E6D6B8" vertical={false} />
                <XAxis dataKey="month" stroke="#4F6478" fontSize={12} tickLine={false} axisLine={{ stroke: '#E6D6B8' }} />
                <YAxis stroke="#4F6478" fontSize={12} allowDecimals={false} tickLine={false} axisLine={false} />
                <Tooltip cursor={{ fill: '#F7EAD2' }} contentStyle={{ background: 'white', border: '1px solid #E6D6B8', borderRadius: 10, fontSize: 13 }} />
                <Bar dataKey="pros" name={t('adm_ov_signups_series')} fill="#2D6A7F" radius={[4, 4, 0, 0]} maxBarSize={36} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ACard>

        <ACard title={t('admin_recent_activity')} testid="overview-activity">
          {activity.length === 0 ? (
            <p className="acard-empty">{t('admin_no_activity')}</p>
          ) : (
            <ul>
              {activity.map((e, i) => (
                <li key={i} className="frow" style={{ gridTemplateColumns: '28px minmax(0,1fr) auto', minHeight: 52 }}>
                  <span className={`w-7 h-7 rounded-lg flex items-center justify-center ${e.kind === 'feedback' ? 'bg-[#fbebcb] text-[#8a5a10]' : 'bg-[#d9e7eb] text-teal-deep'}`}>
                    {e.kind === 'feedback' ? <MessageSquare size={13} /> : <Users size={13} />}
                  </span>
                  <span className="fl">
                    <b className="truncate">{e.label}</b>
                    <small className="truncate">{t(e.kind === 'feedback' ? 'adm_ov_ev_feedback' : 'adm_ov_ev_signup')}{e.detail ? ` · ${e.detail}` : ''}</small>
                  </span>
                  <span className="meta whitespace-nowrap">{relativeTime(e.at, lang)}</span>
                </li>
              ))}
            </ul>
          )}
        </ACard>
      </div>
    </>
  );
}
