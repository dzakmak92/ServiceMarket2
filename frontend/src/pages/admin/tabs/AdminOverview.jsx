import React, { useState, useEffect, useCallback } from 'react';
import api, { formatError } from '../../../api/client';
import { useLang } from '../../../contexts/LangContext';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
} from 'recharts';
import { Users, Wrench, FileText, AlertTriangle, Loader2, MessageSquare, RefreshCw } from 'lucide-react';

function StatCard({ label, value, trend, negative, icon: Icon, testid }) {
  return (
    <div className="admin-stat" data-testid={testid}>
      <div className="flex items-center gap-2 mb-2">
        {Icon && <Icon size={12} className="text-ink-muted" />}
        <span className="admin-stat-label">{label}</span>
      </div>
      <div className="admin-stat-value">{value}</div>
      {trend && (
        <div className={`admin-stat-trend ${negative ? 'neg' : ''}`}>{trend}</div>
      )}
    </div>
  );
}

function relativeTime(iso, t) {
  if (!iso) return '';
  try {
    const d = new Date(iso);
    const ms = Date.now() - d.getTime();
    const s = Math.max(1, Math.floor(ms / 1000));
    if (s < 60) return `${s}s ${t('time_ago')}`;
    const m = Math.floor(s / 60);
    if (m < 60) return `${m}m ${t('time_ago')}`;
    const h = Math.floor(m / 60);
    if (h < 24) return `${h}h ${t('time_ago')}`;
    const days = Math.floor(h / 24);
    return `${days}d ${t('time_ago')}`;
  } catch {
    return '';
  }
}

/* Counts from /api/admin/stats, never defaults. The previous version fell
   back to `?? 0` when the request failed, so an unmounted route read as
   "0 users / €0 MRR" — a wrong answer that looked like a real one. A failed
   load now says so. Revenue and MRR are gone because no billing rail exists:
   there is nothing to chart, and a flat €0 line would imply there were. */
export default function AdminOverview() {
  const { t } = useLang();
  const [stats, setStats] = useState(null);
  const [signups, setSignups] = useState([]);
  const [activity, setActivity] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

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
  }, []);

  useEffect(() => { load(); }, [load]);

  if (loading) {
    return <div className="flex items-center justify-center py-12"><Loader2 size={28} className="text-teal animate-spin" /></div>;
  }

  if (error || !stats) {
    return (
      <div className="admin-panel text-center py-10" data-testid="overview-error">
        <AlertTriangle size={24} className="mx-auto mb-2 text-red-warn" />
        <p className="text-sm text-ink font-semibold">{t('adm_ov_load_error')}</p>
        {error && <p className="text-xs text-ink-muted mt-1">{error}</p>}
        <button onClick={load} className="btn-ghost text-sm mt-3 inline-flex items-center gap-1.5" data-testid="overview-retry">
          <RefreshCw size={13} /> {t('adm_retry')}
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="admin-stat-grid">
        <StatCard
          label={t('admin_active_pros')}
          value={stats.total_pros}
          trend={t('adm_ov_onboarded').replace('{n}', stats.onboarded_pros)}
          icon={Users}
          testid="stat-total-pros"
        />
        <StatCard
          label={t('adm_ov_active_jobs')}
          value={stats.active_jobs}
          trend={t('adm_ov_jobs_total').replace('{n}', stats.total_jobs)}
          icon={Wrench}
          testid="stat-active-jobs"
        />
        <StatCard
          label={t('adm_ov_invoices_30d')}
          value={stats.invoices_30d}
          trend={t('adm_ov_quotes_30d').replace('{n}', stats.quotes_30d)}
          icon={FileText}
          testid="stat-invoices"
        />
        <StatCard
          label={t('admin_pending_v_short')}
          value={stats.pending_verifications}
          trend={t('adm_ov_open_feedback').replace('{n}', stats.open_feedback)}
          icon={AlertTriangle}
          negative={stats.pending_verifications > 0}
          testid="stat-pending"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 items-start">
        <div className="admin-panel" data-testid="overview-signups-chart">
          <div className="mb-4">
            <h3 className="font-headings font-bold text-ink text-lg">{t('adm_ov_signups_title')}</h3>
            <p className="text-xs text-ink-muted">{t('adm_ov_signups_sub').replace('{n}', stats.new_pros_30d)}</p>
          </div>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={signups} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0e3c8" vertical={false} />
              <XAxis dataKey="month" stroke="#7d8a9a" fontSize={12} />
              <YAxis stroke="#7d8a9a" fontSize={12} allowDecimals={false} />
              <Tooltip contentStyle={{ background: 'white', border: '1px solid #efe2c5', borderRadius: 12, fontSize: 13 }} />
              <Bar dataKey="pros" name={t('adm_ov_signups_series')} fill="#2d6a7f" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="admin-panel" data-testid="overview-activity">
          <h3 className="font-headings font-bold text-ink text-lg mb-3">{t('admin_recent_activity')}</h3>
          {activity.length === 0 ? (
            <p className="text-center text-ink-muted text-sm py-6">{t('admin_no_activity')}</p>
          ) : (
            <ul className="divide-y divide-sm-border">
              {activity.map((e, i) => (
                <li key={i} className="flex items-center justify-between py-2.5 gap-3">
                  <span className={`w-7 h-7 rounded-lg flex items-center justify-center flex-shrink-0
                    ${e.kind === 'feedback' ? 'bg-amber/15 text-amber-deep' : 'bg-teal/10 text-teal'}`}>
                    {e.kind === 'feedback' ? <MessageSquare size={13} /> : <Users size={13} />}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm text-ink truncate">
                      <span className="text-ink-muted">{t(e.kind === 'feedback' ? 'adm_ov_ev_feedback' : 'adm_ov_ev_signup')}:</span> {e.label}
                    </p>
                    {e.detail && <p className="text-xs text-ink-muted truncate">{e.detail}</p>}
                  </div>
                  <span className="text-[11px] text-ink-muted flex-shrink-0 min-w-[60px] text-right">
                    {relativeTime(e.at, t)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <p className="text-xs text-ink-muted" data-testid="overview-no-billing">{t('adm_ov_no_billing')}</p>
    </div>
  );
}
