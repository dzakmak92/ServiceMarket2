import React, { useCallback, useEffect, useState } from 'react';
import { Check, FileText, Loader2, Search, X } from 'lucide-react';
import api from '../../../api/client';
import AdminPagination from '../../../components/admin/AdminPagination';

/**
 * Kalkulationen je Handwerker freischalten, passend zum Gewerbeschein.
 *
 * Eine Zeile je Profi, acht Schalter (die sieben Gewerke des Katalogs und
 * Folierung). Ein Tipp speichert sofort; was der Profi sieht, ändert sich
 * beim nächsten Laden der Kalkulation. „Nicht gewählt“ heißt: der Betrieb hat
 * noch kein Gewerk festgelegt und sieht keinen Katalog (Migration 091).
 *
 * Darüber die Anträge: ein Betrieb ändert sein Gewerk nur mit Gewerbeschein,
 * der Admin sieht das Dokument und gibt frei oder lehnt ab.
 */
const LICENCE = { verified: 'geprüft', pending: 'in Prüfung', rejected: 'abgelehnt', missing: 'fehlt', none: 'fehlt' };

export default function AdminTrades({ flash }) {
  const [catalog, setCatalog] = useState(null);
  const [pros, setPros] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [perPage, setPerPage] = useState(25);
  const [q, setQ] = useState('');
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(null);

  useEffect(() => {
    api.get('/api/admin/trades').then((r) => setCatalog(r.data)).catch(() => setFailed(true));
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ role: 'tradesperson', page, per_page: perPage });
      if (q.trim()) params.set('q', q.trim());
      const { data } = await api.get(`/api/admin/users?${params}`);
      setPros(data.users || []);
      setTotal(data.total || 0);
      setFailed(false);
    } catch {
      setFailed(true);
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
      flash?.('Speichern fehlgeschlagen');
    } finally { setBusy(null); }
  };

  const toggle = (pro, key) => {
    const on = pro.enabled_trades || [];
    const next = on.includes(key) ? on.filter((k) => k !== key) : [...on, key];
    save(pro, catalog.trades.map((t) => t.key).filter((k) => next.includes(k)));
  };

  return (
    <div className="space-y-4" data-testid="admin-trades">
      <TradeRequests flash={flash} onDecided={load} />
      <div className="admin-panel">
        <h2 className="font-headings font-bold text-ink text-base">Kalkulationen freischalten</h2>
        <p className="text-xs text-ink-muted mt-1 max-w-2xl">
          Je Handwerker die Gewerke einschalten, für die ein Gewerbeschein vorliegt. Ein Tipp speichert sofort.
          Ausgeschaltete Gewerke verschwinden aus der Kalkulation und werden auch vom Server abgelehnt.
        </p>
        <label className="mt-3 flex items-center gap-2 rounded-xl border border-sm-border bg-paper px-3 py-2 max-w-md">
          <Search size={14} className="text-ink-muted" aria-hidden="true" />
          <input value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }}
                 placeholder="Name, Firma, E-Mail, Ort…" aria-label="Handwerker suchen"
                 className="flex-1 min-w-0 bg-transparent text-sm text-ink outline-none" data-testid="admin-trades-search" />
        </label>
      </div>

      <div className="admin-panel">
        {failed ? (
          <p className="text-sm text-red-text py-6 text-center">Die Liste konnte nicht geladen werden.</p>
        ) : loading || !catalog ? (
          <div className="flex justify-center py-10"><Loader2 size={22} className="text-teal animate-spin" /></div>
        ) : pros.length === 0 ? (
          <p className="text-sm text-ink-muted py-6 text-center">Keine Handwerker gefunden.</p>
        ) : (
          <>
            <ul className="divide-y divide-sm-border">
              {pros.map((pro) => {
                const on = pro.enabled_trades || [];
                return (
                  <li key={pro.id} className="py-3 grid gap-2 md:grid-cols-[minmax(0,240px)_1fr] md:items-center"
                      data-testid={`admin-trades-row-${pro.id}`}>
                    <div className="min-w-0">
                      <p className="font-bold text-ink text-sm truncate">{pro.business_name || pro.name}</p>
                      <p className="text-xs text-ink-muted truncate">
                        {pro.business_name ? `${pro.name} · ` : ''}{pro.email}
                      </p>
                      <p className="text-[11px] text-ink-muted mt-0.5 flex items-center gap-1.5">
                        <span>{on.length} von {catalog.trades.length} an</span>
                        {!pro.trades_custom && <span className="rounded-full bg-cream-deep px-1.5 py-[1px] font-semibold">Nicht gewählt</span>}
                        {pro.licence_status && <span>· Gewerbeschein: {LICENCE[pro.licence_status] || pro.licence_status}</span>}
                        {busy === pro.id && <Loader2 size={11} className="animate-spin text-teal" />}
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {catalog.trades.map((tr) => {
                        const enabled = on.includes(tr.key);
                        return (
                          <button key={tr.key} type="button" onClick={() => toggle(pro, tr.key)}
                                  aria-pressed={enabled} data-testid={`admin-trade-${pro.id}-${tr.key}`}
                                  className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1.5 text-xs font-bold transition-colors
                                              ${enabled ? 'bg-teal text-paper' : 'border border-sm-border text-ink-muted bg-paper'}`}>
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
      </div>
    </div>
  );
}


/* Anträge auf ein anderes oder weiteres Gewerk, mit Gewerbeschein. */
function TradeRequests({ flash, onDecided }) {
  const [status, setStatus] = useState('pending');
  const [rows, setRows] = useState(null);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(null);
  const [notes, setNotes] = useState({});

  const load = useCallback(async () => {
    try {
      const { data } = await api.get(`/api/admin/trade-requests?status=${status}`);
      setRows(data.requests || []);
      setFailed(false);
    } catch { setFailed(true); }
  }, [status]);
  useEffect(() => { setRows(null); load(); }, [load]);

  const decide = async (r, approve) => {
    if (!approve && !(notes[r.id] || '').trim()) {
      flash?.('Bitte eine Begründung für die Ablehnung eintragen');
      return;
    }
    setBusy(r.id);
    try {
      await api.post(`/api/admin/trade-requests/${r.id}/decide`, { approve, note: notes[r.id] || null });
      flash?.(approve ? 'Gewerk freigegeben' : 'Antrag abgelehnt');
      await load();
      onDecided?.();
    } catch {
      flash?.('Entscheidung fehlgeschlagen');
    } finally { setBusy(null); }
  };

  const names = (r, list) => list.map((k) => r.labels?.[k] || k).join(', ') || '—';
  const STATUS = { pending: 'Offen', approved: 'Freigegeben', declined: 'Abgelehnt', withdrawn: 'Zurückgezogen' };

  return (
    <div className="admin-panel" data-testid="admin-trade-requests">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-headings font-bold text-ink text-base">Anträge auf Gewerk-Änderung</h2>
        <div className="flex gap-1" role="tablist">
          {['pending', 'approved', 'declined', 'all'].map((s) => (
            <button key={s} type="button" role="tab" aria-selected={status === s} onClick={() => setStatus(s)}
                    className={`rounded-full px-2.5 py-1 text-xs font-bold ${status === s ? 'bg-ink text-paper' : 'border border-sm-border text-ink-muted'}`}>
              {s === 'all' ? 'Alle' : STATUS[s]}
            </button>
          ))}
        </div>
      </div>
      <p className="text-xs text-ink-muted mt-1 max-w-2xl">
        Erst den Gewerbeschein öffnen und prüfen, ob er die beantragten Gewerke abdeckt. Freigeben setzt die Gewerke
        des Betriebs auf die beantragte Liste; der Betrieb wird benachrichtigt.
      </p>
      {failed ? (
        <p className="text-sm text-red-text py-4 text-center">Die Anträge konnten nicht geladen werden.</p>
      ) : rows === null ? (
        <div className="flex justify-center py-6"><Loader2 size={20} className="text-teal animate-spin" /></div>
      ) : rows.length === 0 ? (
        <p className="text-sm text-ink-muted py-4 text-center">Keine Anträge.</p>
      ) : (
        <ul className="divide-y divide-sm-border mt-2">
          {rows.map((r) => (
            <li key={r.id} className="py-3 grid gap-2 md:grid-cols-[minmax(0,260px)_1fr_auto] md:items-start"
                data-testid={`admin-trade-request-${r.id}`}>
              <div className="min-w-0">
                <p className="font-bold text-ink text-sm truncate">{r.business_name || r.user_name}</p>
                <p className="text-xs text-ink-muted truncate">{r.user_email}</p>
                <p className="text-[11px] text-ink-muted mt-0.5">
                  {new Date(r.created_at).toLocaleDateString('de-AT')} · {STATUS[r.status] || r.status}
                </p>
              </div>
              <div className="text-sm min-w-0">
                <p><span className="text-ink-muted">Bisher:</span> {names(r, r.current_trades)}</p>
                <p><span className="text-ink-muted">Beantragt:</span> <b>{names(r, r.requested_trades)}</b></p>
                {r.note && <p className="text-xs text-ink-soft mt-1">„{r.note}“</p>}
                {r.decision_note && <p className="text-xs text-ink-soft mt-1">Entscheidung: {r.decision_note}</p>}
                {r.licence_url ? (
                  <a href={r.licence_url} target="_blank" rel="noreferrer"
                     className="inline-flex items-center gap-1 text-xs font-bold text-teal mt-1">
                    <FileText size={12} aria-hidden="true" /> Gewerbeschein öffnen
                  </a>
                ) : <p className="text-xs text-red-text mt-1">Gewerbeschein nicht abrufbar</p>}
              </div>
              {r.status === 'pending' && (
                <div className="flex flex-col gap-1.5 md:w-56">
                  <input value={notes[r.id] || ''} onChange={(e) => setNotes((n) => ({ ...n, [r.id]: e.target.value }))}
                         placeholder="Begründung (bei Ablehnung)" aria-label="Begründung"
                         className="rounded-lg border border-sm-border bg-paper px-2 py-1 text-xs" />
                  <div className="flex gap-1.5">
                    <button type="button" disabled={busy === r.id} onClick={() => decide(r, true)}
                            data-testid={`admin-trade-approve-${r.id}`}
                            className="flex-1 inline-flex items-center justify-center gap-1 rounded-full bg-teal text-paper px-2.5 py-1.5 text-xs font-bold">
                      {busy === r.id ? <Loader2 size={12} className="animate-spin" /> : <Check size={12} />} Freigeben
                    </button>
                    <button type="button" disabled={busy === r.id} onClick={() => decide(r, false)}
                            data-testid={`admin-trade-decline-${r.id}`}
                            className="flex-1 inline-flex items-center justify-center gap-1 rounded-full border border-sm-border text-ink px-2.5 py-1.5 text-xs font-bold">
                      <X size={12} /> Ablehnen
                    </button>
                  </div>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
