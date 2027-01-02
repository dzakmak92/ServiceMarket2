import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Check, CheckCircle2, Eye, FileText, Layers, Loader2, Search, X } from 'lucide-react';
import api from '../../../api/client';
import LoadError from '../../../components/LoadError';
import useUnsavedGuard from '../../../hooks/useUnsavedGuard';
import { useLang } from '../../../contexts/LangContext';
import AdminPagination from '../../../components/admin/AdminPagination';
import AdminVerifications from './AdminVerifications';
import AdminWidgetFlags from './AdminWidgetFlags';
import { ACard, AdmHead, ATag, Loading, Seg } from '../ui';

/**
 * Gewerke & Freigaben (design screen 24c).
 *
 * "Warten auf Freigabe": Anträge auf ein anderes oder weiteres Gewerk (mit
 * Gewerbeschein) und die Firmendokumente, die ein Betrieb zur Prüfung
 * hochgeladen hat (früher der eigene Tab „Verifizierungen“).
 *
 * Darunter: welche Gewerke die Plattform kennt, was zuletzt entschieden
 * wurde, und je Betrieb die Kalkulationen (Gewerke) ein- und ausschalten.
 * Ein Tipp speichert sofort; ausgeschaltete Gewerke verschwinden aus der
 * Kalkulation und werden auch vom Server abgelehnt. „Nicht gewählt“ heißt:
 * der Betrieb hat noch kein Gewerk festgelegt und sieht keinen Katalog
 * (Migration 091).
 *
 * „Website-Rechner ohne Freigabe“ (Migration 100): eingeschaltete Widgets,
 * denen die Bestätigung der E-Mail, der geprüfte Gewerbeschein oder die
 * bestätigten Preise fehlen (AdminWidgetFlags).
 */
const LICENCE = { verified: 'rsa_lic_verified', pending: 'rsa_lic_pending', rejected: 'rsa_lic_rejected', missing: 'rsa_lic_missing', none: 'rsa_lic_missing' };

export default function AdminTrades({ flash, focusDocs }) {
  const { t } = useLang();
  const [catalog, setCatalog] = useState(null);
  const [pros, setPros] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [perPage, setPerPage] = useState(25);
  const [q, setQ] = useState('');
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(null);
  const [version, setVersion] = useState(0);
  const [nReq, setNReq] = useState(null);
  const [nDocs, setNDocs] = useState(null);
  const waitRef = useRef(null);

  const loadCatalog = useCallback(() => {
    api.get('/api/admin/trades').then((r) => { setCatalog(r.data); setFailed(false); }).catch(setFailed);
  }, []);
  useEffect(loadCatalog, [loadCatalog]);

  /* /admin?tab=verifications (the old tab) lands on the waiting list. */
  useEffect(() => {
    if (focusDocs && waitRef.current) waitRef.current.scrollIntoView({ block: 'start' });
  }, [focusDocs]);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ role: 'tradesperson', page, per_page: perPage });
      if (q.trim()) params.set('q', q.trim());
      const { data } = await api.get(`/api/admin/users?${params}`);
      setPros(data.users || []);
      setTotal(data.total || 0);
      setFailed(false);
    } catch (e) {
      setFailed(e);
    } finally { setLoading(false); }
  }, [page, perPage, q]);

  useEffect(() => {
    const id = setTimeout(load, q ? 250 : 0);
    return () => clearTimeout(id);
  }, [load, q]);

  const save = async (pro, next) => {
    const prev = pro.enabled_trades;
    setBusy(pro.id);
    setPros((list) => list.map((p) => (p.id === pro.id ? { ...p, enabled_trades: next, trades_custom: true } : p)));
    try {
      const { data } = await api.patch(`/api/admin/users/${pro.id}/trades`, { trades: next });
      setPros((list) => list.map((p) => (p.id === pro.id ? { ...p, ...data } : p)));
    } catch {
      setPros((list) => list.map((p) => (p.id === pro.id ? { ...p, enabled_trades: prev } : p)));
      flash?.(t('rsa_save_failed'));
    } finally { setBusy(null); }
  };

  const toggle = (pro, key) => {
    const on = pro.enabled_trades || [];
    const next = on.includes(key) ? on.filter((k) => k !== key) : [...on, key];
    save(pro, catalog.trades.map((tr) => tr.key).filter((k) => next.includes(k)));
  };

  const onDecided = () => { setVersion((v) => v + 1); load(); };
  const waiting = (nReq || 0) + (nDocs || 0);
  const counted = nReq !== null && nDocs !== null;

  return (
    <div className="contents" data-testid="admin-trades">
      <AdmHead title={t('rsa_nav_trades')} sub={t('rsa_trades_sub')} />

      <div ref={waitRef} style={{ scrollMarginTop: 80 }}>
        <ACard title={t('rsa_waiting_title')}
               note={counted ? `${waiting} · ${t('rsa_waiting_note')}` : ''} testid="admin-waiting">
          <div className="qlist">
            <TradeRequests flash={flash} onDecided={onDecided} fixed="pending" version={version} onCount={setNReq} />
            <AdminVerifications flash={flash} embedded onCount={setNDocs} />
          </div>
          {counted && waiting === 0 && (
            <div className="acard-empty big" data-testid="admin-waiting-empty">
              <CheckCircle2 className="ico" size={30} />
              <div><b>{t('rsa_waiting_none')}</b><small>{t('rsa_waiting_none_sub')}</small></div>
            </div>
          )}
        </ACard>
      </div>

      <AdminWidgetFlags />

      <div className="adm-2 even">
        <ACard title={t('rsa_trades_platform')} note={catalog ? t('rsa_n_trades', { n: catalog.trades.length }) : ''}
               testid="admin-trade-catalog">
          {!catalog ? (failed ? <LoadError error={failed} compact onRetry={loadCatalog} /> : <Loading />) : (
            <>
              {/* Twenty trades as rows made a card longer than the page; as
                  tags they read at a glance. Each is switched per business below. */}
              <div className="acard-b">
                <p className="meta mb-2">{t('rsa_trade_row_hint')}</p>
                <div className="flex flex-wrap gap-1.5">
                  {catalog.trades.map((tr) => <ATag key={tr.key} tone="neutral">{tr.label}</ATag>)}
                </div>
              </div>
              <p className="acard-empty"><Layers size={16} />{t('rsa_trades_platform_note')}</p>
            </>
          )}
        </ACard>
        <TradeRequests flash={flash} onDecided={onDecided} version={version} />
      </div>

      <ACard title={t('rsa_switch_title')} note={t('rsa_switch_note')} testid="admin-trade-switches">
        <div className="acard-tb">
          <label className="input search">
            <Search size={16} aria-hidden="true" />
            <input value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }}
                   placeholder={t('rsa_search_pros')} aria-label={t('rsa_search_pros')} data-testid="admin-trades-search" />
          </label>
          <span className="meta total">{t('rsa_n_businesses', { n: total })}</span>
        </div>
        {failed ? (
          <LoadError error={failed} title={t('rsa_list_error')} compact className="px-4" onRetry={() => { loadCatalog(); load(); }} />
        ) : loading || !catalog ? (
          <Loading />
        ) : pros.length === 0 ? (
          <p className="acard-empty">{t('rsa_no_pros')}</p>
        ) : (
          <>
            <ul>
              {pros.map((pro) => {
                const on = pro.enabled_trades || [];
                return (
                  <li key={pro.id} className="trow" data-testid={`admin-trades-row-${pro.id}`}>
                    <div className="fl">
                      <b className="truncate">{pro.business_name || pro.name}</b>
                      <small className="truncate">{pro.business_name ? `${pro.name} · ` : ''}{pro.email}</small>
                      <small className="flex items-center gap-1.5 flex-wrap mt-1">
                        <span>{t('rsa_n_of_m_on', { n: on.length, m: catalog.trades.length })}</span>
                        {!pro.trades_custom && <ATag tone="neutral">{t('rsa_not_chosen')}</ATag>}
                        {pro.licence_status && <span>· {t('rsa_licence')}: {t(LICENCE[pro.licence_status] || 'rsa_lic_missing')}</span>}
                        {busy === pro.id && <Loader2 size={11} className="animate-spin text-teal" />}
                      </small>
                    </div>
                    <div className="tchips">
                      {catalog.trades.map((tr) => {
                        const enabled = on.includes(tr.key);
                        return (
                          <button key={tr.key} type="button" onClick={() => toggle(pro, tr.key)}
                                  aria-pressed={enabled} data-testid={`admin-trade-${pro.id}-${tr.key}`}
                                  className={`tchip ${enabled ? 'on' : ''}`}>
                            {enabled && <Check size={12} strokeWidth={3} aria-hidden="true" />}
                            {tr.label}
                          </button>
                        );
                      })}
                    </div>
                  </li>
                );
              })}
            </ul>
            <AdminPagination page={page} perPage={perPage} total={total}
                             onPageChange={setPage} onPerPageChange={setPerPage} />
          </>
        )}
      </ACard>
    </div>
  );
}


/* Anträge auf ein anderes oder weiteres Gewerk, mit Gewerbeschein.
   `fixed="pending"`: the open ones, as rows with the decision buttons, inside
   the waiting card. Without it: a card of its own with the status filter
   (Freigegeben / Abgelehnt / Alle / Offen), "Zuletzt entschieden". */
function TradeRequests({ flash, onDecided, fixed, version = 0, onCount }) {
  const { t } = useLang();
  const [status, setStatus] = useState(fixed || 'approved');
  const [rows, setRows] = useState(null);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(null);
  const [notes, setNotes] = useState({});
  useUnsavedGuard(Object.values(notes).some((n) => n.trim()));
  /* As in the design: one request is open for a decision (the first, or the
     one picked with "Prüfen"); the others wait in a line below it. */
  const [activeId, setActiveId] = useState(null);

  const load = useCallback(async () => {
    try {
      const { data } = await api.get(`/api/admin/trade-requests?status=${status}`);
      setRows(data.requests || []);
      setFailed(false);
      if (onCount) onCount((data.requests || []).length);
    } catch (e) { setFailed(e); if (onCount) onCount(0); }
  }, [status, onCount]);
  useEffect(() => { setRows(null); load(); }, [load, version]);

  const decide = async (r, approve) => {
    if (!approve && !(notes[r.id] || '').trim()) {
      flash?.(t('rsa_decline_needs_reason'));
      return;
    }
    setBusy(r.id);
    try {
      await api.post(`/api/admin/trade-requests/${r.id}/decide`, { approve, note: notes[r.id] || null });
      flash?.(approve ? t('rsa_trade_approved') : t('rsa_trade_declined'));
      setNotes((n) => ({ ...n, [r.id]: '' }));
      onDecided?.();
    } catch {
      flash?.(t('rsa_decide_failed'));
    } finally { setBusy(null); }
  };

  const names = (r, list) => list.map((k) => r.labels?.[k] || k).join(', ') || '—';
  const date = (v) => (v ? new Date(v).toLocaleDateString('de-AT') : '');
  const STATUS = { pending: ['rsa_st_pending', 'warn'], approved: ['rsa_st_approved', 'ok'],
                   declined: ['rsa_st_declined', 'muted'], withdrawn: ['rsa_st_withdrawn', 'neutral'] };
  const doc = (r) => (r.licence_url ? (
    <a href={r.licence_url} target="_blank" rel="noreferrer" className="btn quiet"
       data-testid={`admin-trade-licence-${r.id}`}>
      <Eye size={16} aria-hidden="true" /> {t('rsa_view_licence')}
    </a>
  ) : r.source === 'invite'
    ? <span className="meta px-2">{t('w2h_no_licence_invite')}</span>
    : <span className="meta text-[color:var(--d-bad)] px-2">{t('rsa_licence_unavailable')}</span>);

  if (fixed) {
    if (failed) return <LoadError error={failed} title={t('rsa_requests_error')} compact className="px-4" onRetry={load} />;
    if (rows === null) return <Loading />;
    return (
      <div data-testid="admin-trade-requests">
        {rows.map((r) => {
          const picked = activeId && rows.some((x) => x.id === activeId) ? activeId : rows[0]?.id;
          const active = r.id === picked;
          return (
            <div key={r.id} className={`q-item ${active ? 'mine' : ''}`} data-testid={`admin-trade-request-${r.id}`}>
              <span className="ico-box"><FileText size={16} /></span>
              <div className="min-w-0">
                <b className="truncate">{r.business_name || r.user_name}{r.user_email ? ` · ${r.user_email}` : ''}</b>
                <div className="meta">
                  {t('rsa_trade_change')}: {names(r, r.current_trades)} → <span className="font-semibold text-[color:var(--d-ink)]">{names(r, r.requested_trades)}</span> · {date(r.created_at)}
                  {r.note && <> · „{r.note}“</>}
                </div>
                {r.source === 'invite' && (
                  <div className="meta font-semibold" data-testid={`admin-trade-invite-${r.id}`}>{t('w2h_trade_from_invite')}</div>
                )}
              </div>
              <div className="qa">
                {doc(r)}
                {active ? (
                  <>
                    <button type="button" disabled={busy === r.id} onClick={() => decide(r, false)}
                            data-testid={`admin-trade-decline-${r.id}`} className="btn secondary">
                      <X size={14} /> {t('rsa_decline')}
                    </button>
                    <button type="button" disabled={busy === r.id} onClick={() => decide(r, true)}
                            data-testid={`admin-trade-approve-${r.id}`} className="btn primary">
                      {busy === r.id ? <Loader2 size={14} className="animate-spin" /> : <Check size={14} />} {t('rsa_approve')}
                    </button>
                  </>
                ) : (
                  <button type="button" className="btn secondary" onClick={() => setActiveId(r.id)}
                          data-testid={`admin-trade-pick-${r.id}`}>{t('rsa_check')}</button>
                )}
              </div>
              {active && (
                <div className="qx">
                  <label className="input">
                    <input value={notes[r.id] || ''} onChange={(e) => setNotes((n) => ({ ...n, [r.id]: e.target.value }))}
                           placeholder={t('rsa_reason_ph')} aria-label={t('rsa_reason')} data-testid={`admin-trade-note-${r.id}`} />
                  </label>
                  <span className="meta">{t('rsa_reason_hint')}</span>
                </div>
              )}
            </div>
          );
        })}
      </div>
    );
  }

  return (
    <ACard title={t('rsa_decided_title')} testid="admin-trade-history"
           right={(
             <Seg label={t('rsa_decided_title')} value={status} onChange={setStatus}
                  options={['approved', 'declined', 'all', 'pending'].map((s) => ({
                    value: s, label: t(s === 'all' ? 'rsa_all' : STATUS[s][0]), testid: `admin-trade-filter-${s}`,
                  }))} />
           )}>
      {failed ? (
        <LoadError error={failed} title={t('rsa_requests_error')} compact className="px-4" onRetry={load} />
      ) : rows === null ? (
        <Loading />
      ) : rows.length === 0 ? (
        <p className="acard-empty">{t('rsa_no_requests')}</p>
      ) : (
        rows.slice(0, 50).map((r) => {
          const [lbl, tone] = STATUS[r.status] || [r.status, 'neutral'];
          return (
            <div key={r.id} className="frow" data-testid={`admin-trade-request-${r.id}`}>
              <div className="fl">
                <b className="truncate">{r.business_name || r.user_name}</b>
                <small>{date(r.decided_at || r.created_at)} · {t('rsa_requested')}: {names(r, r.requested_trades)}{r.source === 'invite' ? ` · ${t('w2h_trade_from_invite')}` : ''}</small>
                {r.decision_note && <small>{t('rsa_decision')}: {r.decision_note}</small>}
              </div>
              <div className="fc">
                {r.licence_url && (
                  <a href={r.licence_url} target="_blank" rel="noreferrer" className="btn quiet sm" aria-label={t('rsa_view_licence')}>
                    <Eye size={14} />
                  </a>
                )}
                <ATag tone={tone}>{t(lbl)}</ATag>
              </div>
            </div>
          );
        })
      )}
    </ACard>
  );
}
