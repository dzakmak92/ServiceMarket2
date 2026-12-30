import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { Plus } from 'lucide-react';
import api from '../../../api/client';
import { Empty, Seg, Tag, VStrip } from '../kampagnen/parts';
import { API, HOLDER, STATUS, STATUS_ORDER, errText, fmtDate, minutesLabel, monthLabel } from './lib';
import SiteDialog from './SiteDialog';
import './websites.css';

/**
 * Websites: every customer site ServiceMarket runs, with where it is
 * hosted, who holds domain and DNS, and this month's minutes against the
 * allowance in the owner catalogue. Owner only.
 */
export default function WebsitesPage() {
  const nav = useNavigate();
  const [data, setData] = useState(null);
  const [err, setErr] = useState(null);
  const [fil, setFil] = useState('alle');
  const [q, setQ] = useState('');
  const [creating, setCreating] = useState(false);

  const load = useCallback(() => {
    const params = {};
    if (fil !== 'alle') params.status = fil;
    if (q.trim()) params.q = q.trim();
    return api.get(API, { params }).then(({ data: d }) => { setData(d); setErr(null); })
      .catch((e) => { setErr(errText(e)); toast.error(errText(e)); });
  }, [fil, q]);
  useEffect(() => { const h = setTimeout(load, q ? 250 : 0); return () => clearTimeout(h); }, [load, q]);

  const sites = data?.sites || [];
  const counts = data?.counts || {};
  const terms = data?.terms;
  const allowance = terms?.allowance_minutes;
  const open = (id) => nav(`/owner/websites/${id}`);

  return (
    <div className="okamp owebs" data-testid="websites-page">
      <div className="page-h">
        <div><p className="meta">Kunden-Websites: Hosting, Domain, DNS und das Änderungsprotokoll</p><h1>Websites</h1></div>
        <div className="ph-actions">
          <button type="button" className="btn primary" onClick={() => setCreating(true)} data-testid="new-site">
            <Plus className="i" />Neue Website</button>
        </div>
      </div>
      {!data && !err && <p className="meta" data-testid="sites-loading">Lädt …</p>}
      {err && !data && (
        <div className="kcard" data-testid="sites-error"><Empty title="Die Websites konnten nicht geladen werden"
          action={<button type="button" className="btn secondary" onClick={() => { setErr(null); load(); }}>Erneut versuchen</button>}>
          {err}
        </Empty></div>
      )}
      {data && <VStrip cls="s5" cells={STATUS_ORDER.map((k) => ({ l: STATUS[k][0], v: counts[k] ?? 0, n: '', c: k === 'live' ? 'ok' : '' }))} />}
      {err && data && <div className="okwarn" style={{ marginBottom: 12 }}><span>Aktualisieren fehlgeschlagen: {err}. Angezeigt wird der letzte Stand.</span></div>}
      {terms && terms.problems?.length > 0 && (
        <div className="okwarn" style={{ marginBottom: 12 }}>
          <span>Mein Katalog: {terms.problem_texts.join(' ')} Ohne diese Angaben wird kein Monat abgerechnet.</span>
        </div>
      )}
      {!data ? null : !data.total ? (
        <div className="kcard"><Empty title="Noch keine Website"
          action={<button type="button" className="btn primary" onClick={() => setCreating(true)}><Plus className="i" />Neue Website</button>}>
          Legen Sie eine Website an, sobald ein Betrieb eine bestellt hat – auch schon im Status „geplant“. Eine Website mit Prospector-Betrieb schützt dessen Demo vor der Löschung nach 60 Tagen.
        </Empty></div>
      ) : (
        <div className="tbl-wrap">
          <div className="tbar">
            <Seg sm value={fil} onChange={setFil} label="Status"
              items={[['alle', 'Alle', data?.total ?? null], ...STATUS_ORDER.map((k) => [k, STATUS[k][0], counts[k] ?? null])]} />
            <input className="okin owebs-q" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Suchen: Domain, Betrieb, Hosting"
              aria-label="Suchen" data-testid="sites-search" />
          </div>
          <table className="tbl">
            <thead><tr><th>Website · Betrieb</th><th>Status</th><th>Hosting</th><th>Domain / DNS</th><th>Livegang</th>
              <th className="r">Diesen Monat</th><th>Zuletzt abgerechnet</th></tr></thead>
            <tbody>
              {sites.map((s) => (
                <tr key={s.id} tabIndex={0} onClick={() => open(s.id)} onKeyDown={(e) => { if (e.key === 'Enter') open(s.id); }}
                  data-testid={`site-row-${s.id}`} className="owebs-row">
                  <td><b>{s.name}</b><span className="sub">{s.business_name || s.prospect_name || '–'}{s.business_erased ? ' (Konto gelöscht)' : ''}</span></td>
                  <td><Tag l={STATUS[s.status]?.[0] || s.status} c={STATUS[s.status]?.[1]} /></td>
                  <td className="wrap">{s.host || <span className="meta">–</span>}</td>
                  <td className="wrap">{s.domain_owner ? `Domain: ${HOLDER[s.domain_owner]}` : 'Domain: ?'}<span className="sub">{s.dns_owner ? `DNS: ${HOLDER[s.dns_owner]}` : 'DNS: ?'}</span></td>
                  <td>{fmtDate(s.live_on)}</td>
                  <td className="r">
                    <span className={allowance != null && s.minutes_this_month > allowance ? 'owebs-over' : ''}>
                      {minutesLabel(s.minutes_this_month)}</span>
                    {allowance != null && <span className="sub">von {allowance} inklusive</span>}
                    {s.open_unapproved > 0 && <span className="sub owebs-warn">{s.open_unapproved} ohne Freigabe</span>}
                  </td>
                  <td>{s.last_billed_month ? monthLabel(s.last_billed_month) : <span className="meta">–</span>}</td>
                </tr>
              ))}
              {data && !sites.length && <tr><td colSpan={7} className="meta">Keine Website für diesen Filter.</td></tr>}
            </tbody>
          </table>
          {terms && !terms.problems?.length && (
            <p className="cap tnote">Laut Mein Katalog: {terms.allowance_minutes} Minuten Änderungen pro Monat inklusive; darüber {terms.hourly_name} – {terms.hourly_price != null ? `${terms.hourly_price.toLocaleString('de-AT', { minimumFractionDigits: 2 })} € ${terms.unit || ''}` : 'ohne Preis'}{terms.term ? `, ${terms.term}` : ''}.</p>
          )}
        </div>
      )}
      {creating && <SiteDialog onClose={() => setCreating(false)} onSaved={(d) => { setCreating(false); open(d.site.id); }} />}
    </div>
  );
}
