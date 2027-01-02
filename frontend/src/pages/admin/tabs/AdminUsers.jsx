import React, { useState, useEffect, useCallback } from 'react';
import api from '../../../api/client';
import { useLang } from '../../../contexts/LangContext';
import { Eye, Ban, Loader2 } from 'lucide-react';
import AdminPagination from '../../../components/admin/AdminPagination';
import { ACard, AdmHead, AdmToolbar, Loading } from '../ui';

export default function AdminUsers({ flash }) {
  const { t } = useLang();
  const [users, setUsers] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [perPage, setPerPage] = useState(25);
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({ role: 'all' });
  const [search, setSearch] = useState('');
  const [year, setYear] = useState(null);
  const [acting, setActing] = useState(null);
  const [openId, setOpenId] = useState(null);

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (filters.role && filters.role !== 'all') params.set('role', filters.role);
      if (search) params.set('q', search);
      if (year) params.set('year', year);
      params.set('page', page);
      params.set('per_page', perPage);
      const { data } = await api.get(`/api/admin/users?${params.toString()}`);
      setUsers(data.users || []);
      setTotal(data.total || 0);
    } finally { setLoading(false); }
  }, [filters, search, year, page, perPage]);

  useEffect(() => { fetchData(); }, [fetchData]);

  const toggleBan = async (uId, currentlyBanned, name) => {
    const action = currentlyBanned ? t('admin_unban_confirm') : t('admin_ban_confirm');
    if (!window.confirm(action.replace('{name}', name))) return;
    setActing(uId);
    try {
      await api.patch(`/api/admin/users/${uId}/ban`, { banned: !currentlyBanned });
      flash(currentlyBanned ? t('admin_unbanned_msg') : t('admin_banned_msg'));
      await fetchData();
    } catch {
      flash(t('error_generic'));
    } finally { setActing(null); }
  };

  return (
    <>
      <AdmHead title={t('rsa_nav_users')} sub={t('rsa_users_sub')} />
      <ACard className="p-0" testid="users-panel">
      <AdmToolbar
        t={t}
        filters={[
          { key: 'role', label: t('admin_th_role'), options: [
            { value: 'all', label: t('rsa_all') },
            { value: 'tradesperson', label: t('rsa_role_tradesperson') },
          ] },
        ]}
        values={filters}
        onChange={(k, v) => { setFilters({ ...filters, [k]: v }); setPage(1); }}
        search={{ placeholder: t('rsa_search_users'), value: search, onChange: (v) => { setSearch(v); setPage(1); } }}
        showYear
        yearValue={year}
        onYearChange={(v) => { setYear(v); setPage(1); }}
        totalLabel={t('rsa_n_users', { n: total })}
        onReset={() => { setFilters({ role: 'all' }); setSearch(''); setYear(null); setPage(1); }}
      />
        {loading ? (
          <Loading />
        ) : (
          <div>
            {users.length === 0 && <p className="acard-empty" data-testid="users-empty">{t('rsa_no_users')}</p>}
            <table className="admin-table">
              <thead>
                <tr>
                  <th>{t('rsa_th_business')}</th>
                  <th>{t('email')}</th>
                  <th>{t('admin_th_role')}</th>
                  <th>{t('admin_th_country')}</th>
                  <th>{t('admin_th_status')}</th>
                  <th className="text-right">{t('admin_th_actions')}</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <React.Fragment key={u.id}>
                  <tr data-testid={`user-row-${u.id}`}>
                    <td data-label={t('name')}><b className="font-semibold">{u.business_name || u.name}</b>{u.business_name && <small className="block text-[12px] text-[color:var(--d-ink-2)]">{u.name}</small>}</td>
                    <td className="text-ink-soft truncate max-w-[200px]" data-label={t('email')}>{u.email}</td>
                    <td data-label={t('admin_th_role')}><span className="admin-tag">{u.role === 'tradesperson' ? t('rsa_role_tradesperson') : u.role}</span></td>
                    <td className="text-ink-soft" data-label={t('admin_th_country')}>{u.country || '—'}</td>
                    <td data-label={t('admin_th_status')}>
                      <span className={`status-pill ${u.banned ? 'status-cancelled' : 'status-active'}`}>
                        {u.banned ? t('admin_status_banned') : t('admin_status_active')}
                      </span>
                    </td>
                    <td>
                      <div className="flex items-center gap-2 justify-end">
                        <button
                          className="admin-btn admin-btn-ghost admin-btn-sm"
                          onClick={() => setOpenId(openId === u.id ? null : u.id)}
                          data-testid={`user-view-${u.id}`}
                        >
                          <Eye size={12} /> {openId === u.id ? t('btn_close') : t('btn_view_short')}
                        </button>
                        <button
                          onClick={() => toggleBan(u.id, !!u.banned, u.name)}
                          disabled={acting === u.id}
                          className={`admin-btn admin-btn-sm ${u.banned ? 'admin-btn-ghost' : 'admin-btn-danger'}`}
                          data-testid={`user-ban-${u.id}`}
                        >
                          {acting === u.id ? <Loader2 size={12} className="animate-spin" /> : <Ban size={12} />}
                          {u.banned ? t('admin_unban') : t('admin_ban')}
                        </button>
                      </div>
                    </td>
                  </tr>
                  {openId === u.id && (
                    <tr className="bg-[#fcf8f0]" data-testid={`user-detail-${u.id}`}>
                      <td colSpan="6" className="p-4">
                        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-sm">
                          <div><p className="text-[12px] lg:text-[10px] uppercase text-ink-muted font-bold">{t('admin_user_id')}</p><p className="text-ink font-mono text-xs">{u.id}</p></div>
                          <div><p className="text-[12px] lg:text-[10px] uppercase text-ink-muted font-bold">{t('admin_user_city')}</p><p className="text-ink">{u.city || '—'}</p></div>
                          <div><p className="text-[12px] lg:text-[10px] uppercase text-ink-muted font-bold">{t('admin_user_phone')}</p><p className="text-ink">{u.phone || '—'}</p></div>
                          <div><p className="text-[12px] lg:text-[10px] uppercase text-ink-muted font-bold">{t('admin_user_lang')}</p><p className="text-ink uppercase">{u.lang || '—'}</p></div>
                          <div><p className="text-[12px] lg:text-[10px] uppercase text-ink-muted font-bold">{t('admin_user_created')}</p><p className="text-ink text-xs">{u.created_at ? new Date(u.created_at).toLocaleDateString() : '—'}</p></div>
                          <div><p className="text-[12px] lg:text-[10px] uppercase text-ink-muted font-bold">{t('admin_user_last_login')}</p><p className="text-ink text-xs">{u.last_login_at ? new Date(u.last_login_at).toLocaleString() : '—'}</p></div>
                          <div><p className="text-[12px] lg:text-[10px] uppercase text-ink-muted font-bold">{t('admin_user_onboard')}</p><p className="text-ink">{u.onboarding_complete ? '✓' : '—'}</p></div>
                          <div><p className="text-[12px] lg:text-[10px] uppercase text-ink-muted font-bold">{t('admin_user_email_v')}</p><p className="text-ink">{u.is_email_verified ? '✓' : '—'}</p></div>
                        </div>
                        <UserOrigin userId={u.id} t={t} />
                      </td>
                    </tr>
                  )}
                  </React.Fragment>
                ))}
              </tbody>
            </table>
            <AdminPagination
              page={page}
              perPage={perPage}
              total={total}
              onPageChange={setPage}
              onPerPageChange={setPerPage}
            />
          </div>
        )}
      </ACard>
    </>
  );
}

/* Where the business came from (migration 102): the prospect, campaign and
   invite that opened the account, the demo kept for its website, and what it
   did with each pre-filled field at onboarding. Nothing is shown for an
   account that was not opened through an invite. */
const fmtD = (v) => (v ? new Date(v).toLocaleDateString() : '—');
const RESULT_KEYS = ['company_name', 'address', 'postal_code', 'city', 'country', 'phone', 'website'];

export function UserOrigin({ userId, t }) {
  const [h, setH] = useState(undefined);
  const [linked, setLinked] = useState(null);
  const [failed, setFailed] = useState(false);
  const [n, setN] = useState(0);
  useEffect(() => {
    let live = true;
    setFailed(false);
    api.get(`/api/admin/users/${userId}/handover`)
      .then(({ data }) => { if (live) { setH(data.handover); setLinked(data.linked_prospect || null); } })
      .catch(() => { if (live) { setH(undefined); setFailed(true); } });
    return () => { live = false; };
  }, [userId, n]);
  /* A failed load is not "no invite": say so, with a retry. */
  if (failed) {
    return (
      <div className="mt-4 border-t border-sm-border pt-3 text-sm text-red-warn" role="alert" data-testid={`user-origin-failed-${userId}`}>
        {t('w2h_origin_failed')}{' '}
        <button type="button" className="underline font-semibold" onClick={() => setN((x) => x + 1)}>{t('ui_retry')}</button>
      </div>
    );
  }
  /* Linked by hand in the Prospector (or before migration 102): only that. */
  if (!h) {
    if (!linked) return null;
    return (
      <div className="mt-4 border-t border-sm-border pt-3 text-sm" data-testid={`user-origin-linked-${userId}`}>
        <p className="text-[12px] lg:text-[11px] uppercase text-ink-muted font-bold mb-1">{t('w2h_origin_title')}</p>
        <p className="text-ink text-xs">{t('w2h_origin_hand_linked', { name: linked.name || linked.ref_code || '—', date: fmtD(linked.linked_at) })}</p>
      </div>
    );
  }
  const res = h.result || {};
  const changed = res.changed_to || {};
  const tr = h.trade_request;
  const label = (k) => (h.trade_labels || {})[k] || (tr?.labels || {})[k] || k;
  return (
    <div className="mt-4 border-t border-sm-border pt-3 text-sm" data-testid={`user-origin-${userId}`}>
      <p className="text-[12px] lg:text-[11px] uppercase text-ink-muted font-bold mb-2">{t('w2h_origin_title')}</p>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div><p className="text-[12px] lg:text-[10px] uppercase text-ink-muted font-bold">{t('w2h_origin_campaign')}</p>
          <p className="text-ink">{h.campaign ? `${h.campaign.code} · ${h.campaign.name}` : t('w2h_origin_no_campaign')}</p></div>
        <div><p className="text-[12px] lg:text-[10px] uppercase text-ink-muted font-bold">{t('w2h_origin_prospect')}</p>
          <p className="text-ink">{h.prospect ? h.prospect.name : (h.prospect_ref || '—')}</p></div>
        <div><p className="text-[12px] lg:text-[10px] uppercase text-ink-muted font-bold">{t('w2h_origin_invited')}</p>
          <p className="text-ink text-xs">{fmtD(h.invite_created_at)}</p></div>
        <div><p className="text-[12px] lg:text-[10px] uppercase text-ink-muted font-bold">{t('w2h_origin_linked')}</p>
          <p className="text-ink text-xs">{fmtD(h.linked_at)}</p></div>
        <div><p className="text-[12px] lg:text-[10px] uppercase text-ink-muted font-bold">{t('w2h_origin_demo')}</p>
          <p className="text-ink text-xs">{h.demo ? `${h.demo.title || '—'}${h.demo.kept ? ` · ${t('w2h_origin_demo_kept')}` : ''}` : '—'}</p></div>
        <div><p className="text-[12px] lg:text-[10px] uppercase text-ink-muted font-bold">{t('w2h_origin_trades')}</p>
          <p className="text-ink text-xs">{h.trades?.length ? h.trades.map(label).join(', ') : '—'}
            {tr ? ` · ${t(`w2h_trade_req_${tr.status}`)}` : ''}</p></div>
      </div>
      <table className="mt-3 text-xs" data-testid={`user-origin-prefill-${userId}`}>
        <tbody>
          {RESULT_KEYS.filter((k) => h.prefill?.[k]).map((k) => (
            <tr key={k}>
              <td className="pr-3 text-ink-muted">{t(`w2h_field_${k}`)}</td>
              <td className="pr-3 text-ink">{h.prefill[k]}{changed[k] ? ` → ${changed[k]}` : ''}</td>
              <td className="font-semibold">{h.confirmed_at ? t(`w2h_res_${res[k] || 'unconfirmed'}`) : t('w2h_res_open')}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
