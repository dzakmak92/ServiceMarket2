import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { toast } from 'sonner';
import { ChevronLeft, Download, Lock, Pencil, Plus, Trash2, Unlock } from 'lucide-react';
import api from '../../../api/client';
import { Cancel, Empty, Failed, Field, Modal, Tag, VStrip } from '../kampagnen/parts';
import {
  API, BLOCKER_TEXT, ENTRY_STATE, HOLDER, MINUTE_STEPS, STATUS, billBlockers, errText, euro, fmtDate, minutesLabel, monthLabel,
  todayIso,
} from './lib';
import SiteDialog, { DnsDialog } from './SiteDialog';
import './websites.css';

/**
 * One website: its record (business, prospect and demo, host, domain, who
 * holds domain and DNS, the DNS records before any change, version, dates)
 * and its minutes log month by month. Each month shows the included minutes
 * used, the billable minutes rounded up to 15-minute steps, the amount net
 * at the catalogue price, and entries over the allowance that still need
 * the customer's approval. A month marked "abgerechnet" is locked.
 */
export default function WebsiteAktePage() {
  const { id } = useParams();
  const nav = useNavigate();
  const [d, setD] = useState(null);
  const [err, setErr] = useState(null);      // a failed request, or a text when the site is gone
  const [editing, setEditing] = useState(false);
  const [dns, setDns] = useState(false);
  const [entry, setEntry] = useState(null);
  const [billing, setBilling] = useState(null);

  const load = useCallback(() => api.get(`${API}/${id}`).then(({ data }) => { setD(data); setErr(null); })
    .catch((e) => setErr(e?.response?.status === 404 ? 'Diese Website gibt es nicht (mehr).' : e)), [id]);
  useEffect(() => { load(); }, [load]);

  if (err && typeof err !== 'string' && !d) return <div className="okamp"><Failed error={err} onRetry={load} /></div>;
  if (typeof err === 'string') return <div className="okamp"><Empty title={err} action={<Link className="btn secondary" to="/owner/websites">Zu den Websites</Link>} /></div>;
  if (!d) return <div className="okamp"><p className="meta">Lädt …</p></div>;
  const s = d.site;
  const t = d.terms;
  const cur = d.months[0];
  const st = STATUS[s.status] || STATUS.geplant;

  const del = async () => {
    if (!window.confirm('Website mit ihrem Änderungsprotokoll löschen?')) return;
    try { await api.delete(`${API}/${s.id}`); nav('/owner/websites'); } catch (e) { toast.error(errText(e)); }
  };
  const act = async (fn) => { try { const { data } = await fn(); setD(data); } catch (e) { toast.error(errText(e)); } };

  return (
    <div className="okamp owebs" data-testid="website-akte">
      <Link className="crumbline" to="/owner/websites"><ChevronLeft className="i s16" />Websites</Link>
      <div className="page-h">
        <div>
          <p className="meta">{s.business_name || s.prospect_name || 'ohne Betrieb'}{s.business_erased ? ' (Konto gelöscht)' : ''}</p>
          <h1>{s.name} <Tag l={st[0]} c={st[1]} /></h1>
        </div>
        <div className="ph-actions">
          <button type="button" className="btn secondary" onClick={() => setEditing(true)} data-testid="site-edit"><Pencil className="i" />Bearbeiten</button>
          <button type="button" className="btn primary" onClick={() => setEntry({})} data-testid="entry-new"><Plus className="i" />Änderung eintragen</button>
        </div>
      </div>
      <VStrip cls="s5" cells={[
        { l: `Inklusive ${monthLabel(cur.month)}`, v: `${cur.included_minutes} / ${cur.allowance_minutes ?? '?'}`, n: 'Min.' },
        { l: 'Abrechenbar', v: minutesLabel(cur.billable_minutes), n: '15-Min.-Schritte' },
        { l: 'Betrag netto', v: euro(cur.amount_net), n: t.hourly_price != null ? `${euro(t.hourly_price)} ${t.unit || ''}` : '' },
        { l: 'Ohne Freigabe', v: minutesLabel(cur.unapproved_minutes), n: cur.needs_approval ? `${cur.needs_approval} Einträge` : '', c: cur.needs_approval ? 'warn' : '' },
        { l: 'Livegang', v: fmtDate(s.live_on), n: s.ended_on ? `Ende ${fmtDate(s.ended_on)}` : '' },
      ]} />
      {t.problems?.length > 0 && (
        <div className="okbad" style={{ marginBottom: 12 }}>
          <span>Mein Katalog: {t.problem_texts.join(' ')} Ohne diese Angaben wird kein Betrag berechnet und kein Monat abgerechnet.</span>
        </div>
      )}
      <div className="owebs-grid">
        <div className="owebs-main">
          {d.months.map((m) => (
            <Month key={m.month} m={m} site={s}
              onEdit={(e) => setEntry(e)} onBill={() => setBilling(m)}
              onUnbill={() => window.confirm(`Abrechnung für ${monthLabel(m.month)} aufheben (etwa nach einem Storno)? Die Einträge sind danach wieder änderbar.`)
                && act(() => api.delete(`${API}/${s.id}/months/${m.month}/bill`))}
              onApprove={(e, v) => act(() => api.patch(`${API}/${s.id}/entries/${e.id}`, { approved: v }))}
              onDelete={(e) => window.confirm('Eintrag löschen?') && act(() => api.delete(`${API}/${s.id}/entries/${e.id}`))} />
          ))}
          <p className="cap">Laut Mein Katalog: {t.allowance_text || `${t.allowance_minutes ?? '?'} Minuten pro Monat inklusive`}. Darüber: {t.hourly_name || 'Stundensatz'} {t.hourly_price != null ? `${euro(t.hourly_price)} ${t.unit || ''}` : '(kein Preis)'}{t.term ? ` – ${t.term}` : ''}. Die ersten Minuten eines Monats sind inklusive (nach Datum); was darüber liegt, wird nur mit Freigabe des Kunden abgerechnet.</p>
        </div>
        <aside className="owebs-side">
          <div className="box">
            <h4>Stammdaten</h4>
            <dl className="owebs-dl">
              <dt>Betrieb</dt><dd>{s.business_name || s.business_email || '–'}</dd>
              <dt>Prospector</dt><dd>{s.prospect_id ? <Link to={`/prospector?p=${s.prospect_id}`}>{s.prospect_name}</Link> : '–'}</dd>
              <dt>Aus Demo</dt><dd>{s.demo_title || (s.source_demo_id ? 'Demo' : '–')}</dd>
              <dt>Hosting</dt><dd>{s.host || '–'}</dd>
              <dt>Domain</dt><dd>{s.domain || '–'}</dd>
              <dt>Domain gehört</dt><dd>{HOLDER[s.domain_owner] || 'unbekannt'}</dd>
              <dt>DNS verwaltet</dt><dd>{HOLDER[s.dns_owner] || 'unbekannt'}</dd>
              <dt>Version</dt><dd>{s.published_version || '–'}</dd>
              <dt>Livegang</dt><dd>{fmtDate(s.live_on)}</dd>
              <dt>Ende</dt><dd>{fmtDate(s.ended_on)}</dd>
            </dl>
            {s.notes && <p className="okpre owebs-notes">{s.notes}</p>}
          </div>
          <div className="box">
            <h4>DNS-Stand vor der Änderung
              <button type="button" className="btn quiet sm" onClick={() => setDns(true)} data-testid="dns-edit">{s.dns_snapshot ? 'Ändern' : 'Erfassen'}</button></h4>
            {s.dns_snapshot ? (
              <><pre className="owebs-pre">{s.dns_snapshot}</pre>
                <p className="cap">festgehalten {fmtDate(s.dns_snapshot_at)}</p></>
            ) : <p className="okwarn">Noch nicht erfasst. Vor jeder DNS-Änderung MX, SPF, DKIM und DMARC festhalten.</p>}
            {d.dns_history?.length > 0 && (
              <details className="owebs-hist" data-testid="dns-history">
                <summary>Frühere Stände ({d.dns_history.length})</summary>
                {d.dns_history.map((h) => (
                  <div key={`${h.replaced_at}${h.snapshot.length}`}>
                    <p className="cap">festgehalten {fmtDate(h.taken_at)}, ersetzt {fmtDate(h.replaced_at)}{h.replaced_by_name ? ` von ${h.replaced_by_name}` : ''}</p>
                    <pre className="owebs-pre">{h.snapshot}</pre>
                  </div>
                ))}
              </details>
            )}
          </div>
          <button type="button" className="btn quiet sm" onClick={del} data-testid="site-delete"><Trash2 className="i s16" />Website löschen</button>
        </aside>
      </div>
      {editing && <SiteDialog site={s} onClose={() => setEditing(false)} onSaved={(x) => { setD(x); setEditing(false); }} />}
      {dns && <DnsDialog site={s} onClose={() => setDns(false)} onSaved={(x) => { setD(x); setDns(false); }} />}
      {entry && <EntryDialog site={s} entry={entry} onClose={() => setEntry(null)} onSaved={(x) => { setD(x); setEntry(null); }} />}
      {billing && <BillDialog site={s} m={billing} onClose={() => setBilling(null)} onSaved={(x) => { setD(x); setBilling(null); }} />}
    </div>
  );
}

function Month({ m, site, onEdit, onBill, onUnbill, onApprove, onDelete }) {
  const locked = !!m.billed;
  const blockers = billBlockers(m);
  return (
    <section className="kcard owebs-month" data-testid={`month-${m.month}`}>
      <div className="owebs-mh">
        <div>
          <h3>{monthLabel(m.month)} {locked && <Tag l={`abgerechnet · ${m.billed.invoice_no}`} c="t-ok" icon={Lock} />}</h3>
          <p className="meta">
            {minutesLabel(m.total_minutes)} gesamt · inklusive {m.included_minutes} von {m.allowance_minutes ?? '?'} Min. ·
            abrechenbar {minutesLabel(m.billable_minutes)} · <b>{euro(m.amount_net)} netto</b>
            {m.unapproved_minutes > 0 && <span className="owebs-warn"> · {minutesLabel(m.unapproved_minutes)} ohne Freigabe – nicht abgerechnet</span>}
          </p>
          {locked && <p className="cap">Abgerechnet am {fmtDate(m.billed.billed_at)}{m.billed.billed_by_name ? ` von ${m.billed.billed_by_name}` : ''} zu {euro(m.billed.hourly_price)} {m.billed.price_unit || ''}.</p>}
        </div>
        <div className="okacts">
          {m.total_minutes > 0 && <a className="btn secondary sm" href={`${API}/${site.id}/months/${m.month}/export.csv`} data-testid={`csv-${m.month}`}><Download className="i s16" />CSV</a>}
          {locked
            ? <button type="button" className="btn quiet sm" onClick={onUnbill} data-testid={`unbill-${m.month}`}><Unlock className="i s16" />Abrechnung aufheben</button>
            : <button type="button" className="btn secondary sm" onClick={onBill} disabled={blockers.length > 0} data-testid={`bill-${m.month}`}
              title={blockers.map((b) => BLOCKER_TEXT[b]).join(' · ')}>
              <Lock className="i s16" />Als abgerechnet markieren</button>}
        </div>
      </div>
      {m.entries.length ? (
        <div className="tbl-wrap owebs-tw">
          <table className="tbl">
            <thead><tr><th>Datum</th><th className="r">Minuten</th><th>Was geändert</th><th>Wer beauftragt</th><th>Freigabe</th><th>Stand</th><th /></tr></thead>
            <tbody>
              {m.entries.map((e) => {
                const es = ENTRY_STATE[e.state] || ENTRY_STATE.included;
                return (
                  <tr key={e.id} data-testid={`entry-${e.id}`}>
                    <td>{fmtDate(e.work_date)}</td>
                    <td className="r">{e.minutes}{e.state !== 'included' && e.included_minutes > 0 && <span className="sub">{e.included_minutes} inkl.</span>}</td>
                    <td className="wrap">{e.what}</td>
                    <td className="wrap">{e.requested_by || <span className="meta">–</span>}</td>
                    <td>
                      <label className="check owebs-ok"><input type="checkbox" checked={!!e.approved} disabled={locked}
                        onChange={(ev) => onApprove(e, ev.target.checked)} aria-label="Kunde hat bezahlte Arbeit freigegeben" /><span>{e.approved ? 'ja' : 'nein'}</span></label>
                    </td>
                    <td><Tag l={es[0]} c={es[1]} /></td>
                    <td className="r">
                      {!locked && <>
                        <button type="button" className="iconbtn" onClick={() => onEdit(e)} aria-label="Bearbeiten"><Pencil className="i s16" /></button>
                        <button type="button" className="iconbtn" onClick={() => onDelete(e)} aria-label="Löschen"><Trash2 className="i s16" /></button>
                      </>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : <p className="meta owebs-none">Keine Änderungen in diesem Monat.</p>}
    </section>
  );
}

function EntryDialog({ site, entry, onClose, onSaved }) {
  const isNew = !entry.id;
  const [f, setF] = useState({
    work_date: entry.work_date || todayIso(), minutes: entry.minutes || 15, what: entry.what || '',
    requested_by: entry.requested_by || '', approved: !!entry.approved,
  });
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }));
  const save = async () => {
    setBusy(true);
    const body = { work_date: f.work_date, minutes: Number(f.minutes), what: f.what, requested_by: f.requested_by || null, approved: f.approved };
    try {
      const { data } = isNew ? await api.post(`${API}/${site.id}/entries`, body)
        : await api.patch(`${API}/${site.id}/entries/${entry.id}`, body);
      onSaved(data);
    } catch (e) { toast.error(errText(e)); setBusy(false); }
  };
  return (
    <Modal title={isNew ? 'Änderung eintragen' : 'Eintrag bearbeiten'} onClose={onClose} testid="entry-dialog"
      sub="In 15-Minuten-Schritten. Was über die Inklusivminuten hinausgeht, wird nur mit Freigabe des Kunden abgerechnet."
      foot={<><Cancel />
        <button type="button" className="btn primary" onClick={save} disabled={busy || !f.what.trim() || !f.work_date} data-testid="entry-save">Speichern</button></>}>
      <div className="okform">
        <div className="row2">
          <Field label="Datum" htmlFor="en-d"><input id="en-d" type="date" value={f.work_date} max={todayIso()} onChange={set('work_date')} /></Field>
          <Field label="Minuten" htmlFor="en-m">
            <select id="en-m" value={f.minutes} onChange={set('minutes')} data-testid="entry-minutes">
              {MINUTE_STEPS.map((n) => <option key={n} value={n}>{minutesLabel(n)}</option>)}
            </select></Field>
        </div>
        <Field label="Was wurde geändert" htmlFor="en-w"><textarea id="en-w" rows={3} value={f.what} maxLength={4000} onChange={set('what')} data-testid="entry-what" /></Field>
        <Field label="Wer hat es beauftragt" htmlFor="en-r"><input id="en-r" value={f.requested_by} maxLength={200} onChange={set('requested_by')} /></Field>
        <label className="check"><input type="checkbox" checked={f.approved} onChange={(e) => setF((x) => ({ ...x, approved: e.target.checked }))} data-testid="entry-approved" />
          <span>Kunde hat bezahlte Arbeit freigegeben</span></label>
      </div>
    </Modal>
  );
}

function BillDialog({ site, m, onClose, onSaved }) {
  const [no, setNo] = useState('');
  const [busy, setBusy] = useState(false);
  const accept = m.unapproved_minutes > 0;
  const [ok, setOk] = useState(!accept);
  const save = async () => {
    setBusy(true);
    try {
      const { data } = await api.post(`${API}/${site.id}/months/${m.month}/bill`, { invoice_no: no.trim(), accept_unapproved: accept && ok });
      toast.success(`${monthLabel(m.month)} abgerechnet`);
      onSaved(data);
    } catch (e) { toast.error(errText(e)); setBusy(false); }
  };
  return (
    <Modal title={`${monthLabel(m.month)} als abgerechnet markieren`} onClose={onClose} testid="bill-dialog"
      sub="Die Rechnung stellen Sie aus Ihrem eigenen Betrieb in der App aus; hier tragen Sie deren Nummer ein. Solange der Monat abgerechnet ist, lassen sich seine Einträge nicht ändern; „Abrechnung aufheben“ öffnet ihn wieder (etwa nach einem Storno)."
      foot={<><Cancel />
        <button type="button" className="btn primary" onClick={save} disabled={busy || !no.trim() || !ok} data-testid="bill-save">Abgerechnet</button></>}>
      <div className="okform">
        <p className="meta">{minutesLabel(m.billable_minutes)} abrechenbar · <b>{euro(m.amount_net)} netto</b> · {m.included_minutes} von {m.allowance_minutes} Min. inklusive</p>
        <Field label="Rechnungsnummer" htmlFor="bl-n"><input id="bl-n" value={no} maxLength={60} onChange={(e) => setNo(e.target.value)} data-testid="bill-no" /></Field>
        {accept && (
          <label className="check"><input type="checkbox" checked={ok} onChange={(e) => setOk(e.target.checked)} data-testid="bill-accept" />
            <span>{minutesLabel(m.unapproved_minutes)} ohne Freigabe des Kunden werden nicht abgerechnet. Sie bleiben unberechnet, solange der Monat abgerechnet ist; nachholen geht nur, wenn Sie die Abrechnung aufheben.</span></label>
        )}
      </div>
    </Modal>
  );
}
