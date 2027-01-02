import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { Ban, Check, FolderOpen, Pencil, Plus } from 'lucide-react';
import api from '../../../api/client';
import LoadError from '../../../components/LoadError';
import { API, CHANNEL, STATUS, errText, fmtDate, fmtDateTime, nf, pct, pl } from './lib';
import { Cancel, CampNav, Empty, Failed, Field, Modal, Seg, Tag, VStrip, showBelow } from './parts';

/**
 * Kampagnen (design screen 26): every campaign with its figures, the
 * selected one on the right with its funnel and what comes next.
 * Every number is counted from stored events, each business once.
 */
const FILTERS = [['alle', 'Alle'], ['draft', 'Entwurf'], ['scheduled', 'Geplant'], ['running', 'Läuft'],
  ['paused', 'Pausiert'], ['done', 'Abgeschlossen']];

export default function KampagnenPage() {
  const nav = useNavigate();
  const [data, setData] = useState(null);
  const [fil, setFil] = useState('alle');
  const [sel, setSel] = useState(null);
  const [creating, setCreating] = useState(false);
  const [failed, setFailed] = useState(null);
  const panel = useRef(null);
  const load = useCallback(() => api.get(API).then(({ data: d }) => {
    setData(d);
    setFailed(null);
    setSel((s) => s || d.campaigns.find((c) => c.status === 'running')?.id || d.campaigns[0]?.id || null);
  }).catch(setFailed), []);
  useEffect(() => { load(); }, [load]);

  const camps = data?.campaigns || [];
  const shown = camps.filter((c) => fil === 'alle' || c.display_status === fil);
  const count = (k) => camps.filter((c) => c.display_status === k).length;
  const T = data?.totals;
  const started = camps.filter((c) => c.status !== 'draft');
  const sum = (k) => started.reduce((a, c) => a + (c.funnel?.[k] || 0), 0);

  return (
    <div className="okamp" data-testid="kampagnen-page">
      <div className="page-h">
        <div><p className="meta">Brief, Postkarte und Anruf an Betriebe aus dem Prospector</p><h1>Kampagnen</h1></div>
        <div className="ph-actions">
          <CampNav on="kampagnen" blocked={data?.suppressions} />
          <button type="button" className="btn primary" onClick={() => setCreating(true)} data-testid="new-campaign">
            <Plus className="i" />Neue Kampagne</button>
        </div>
      </div>
      {!data ? (failed ? <Failed error={failed} onRetry={load} /> : <p className="meta">Lädt …</p>) : <><VStrip cls="s5" cells={[
        { l: 'Betriebe kontaktiert', v: nf(T?.contacted), n: `${T?.started ?? 0} Kampagnen` },
        { l: 'Vorschau besucht', v: nf(T?.visited), n: T?.visit_rate != null ? `${pct(T.visit_rate)} der Kontakte` : '' },
        { l: 'Termine', v: nf(T?.termin), n: '' },
        { l: 'Kunden gewonnen', v: nf(T?.customer), n: '', c: 'ok' },
        { l: 'Antwortquote', v: pct(T?.answer_rate), n: `${nf(T?.answered)} Antworten` },
      ]} />
      {!camps.length ? (
        <div className="kcard"><Empty title="Noch keine Kampagne"
          action={<button type="button" className="btn primary" onClick={() => setCreating(true)}><Plus className="i" />Neue Kampagne</button>}>
          Wählen Sie im Prospector Betriebe aus und übernehmen Sie sie mit „Zur Kampagne“ – oder legen Sie hier einen Entwurf an.
        </Empty></div>
      ) : (
        <div className="c26">
          <div className="tbl-wrap c26t">
            <div className="tbar">
              <Seg sm value={fil} onChange={setFil} label="Filter"
                items={FILTERS.map(([k, l]) => [k, l, k === 'alle' ? camps.length : count(k)])} />
              <span className="meta" style={{ margin: '0 0 0 auto' }}>Stand {fmtDate(new Date())}</span>
            </div>
            <table className="tbl ctbl">
              <colgroup><col /><col className="w-st" /><col className="w-dt" /><col className="w-n" /><col className="w-n" /><col className="w-n" /><col className="w-n" /><col className="w-c" /></colgroup>
              <thead><tr><th>Kampagne · Gebiet</th><th>Status</th><th>Gestartet</th><th className="r">Betriebe</th>
                <th className="r">Besuche</th><th className="r">Termine</th><th className="r">Kunden</th><th className="r">Antworten</th></tr></thead>
              <tbody>
                {shown.map((c) => {
                  const f = c.funnel || {};
                  const live = c.status !== 'draft';
                  const dash = <span className="mut">–</span>;
                  const st = STATUS[c.display_status] || STATUS.draft;
                  return (
                    <tr key={c.id} className={c.id === sel ? 'sel' : ''} tabIndex={0} data-testid={`camp-row-${c.code}`}
                      onClick={() => { setSel(c.id); showBelow(panel); }} onDoubleClick={() => nav(`/owner/kampagnen/${c.id}`)}
                      onKeyDown={(e) => { if (e.key === 'Enter') nav(`/owner/kampagnen/${c.id}`); }}>
                      <td><b>{c.name}</b><span className="sub">{c.area || c.code}</span></td>
                      <td><Tag l={st[0]} c={st[1]} /></td>
                      <td className={live ? '' : 'mut'}>{c.started_at ? fmtDate(c.started_at) : c.start_at ? `Start ${fmtDate(c.start_at)}` : '–'}</td>
                      <td className="r">{nf(c.n)}</td>
                      <td className="r">{live ? nf(f.visited) : dash}</td>
                      <td className="r">{live ? nf(f.termin) : dash}</td>
                      <td className="r">{live ? <b>{nf(f.customer)}</b> : dash}</td>
                      <td className="r">{live && f.contacted ? pct(Math.round((1000 * f.answered) / f.contacted) / 10) : dash}</td>
                    </tr>
                  );
                })}
              </tbody>
              {started.length > 0 && (
                <tfoot><tr><td colSpan={3}><b>Summe</b> · {started.length} gestartete Kampagnen</td>
                  <td className="r">{nf(sum('recipients'))}</td><td className="r">{nf(sum('visited'))}</td>
                  <td className="r">{nf(sum('termin'))}</td><td className="r">{nf(sum('customer'))}</td>
                  <td className="r">{pct(T?.answer_rate)}</td></tr></tfoot>
              )}
            </table>
            <p className="cap tnote">Antworten = Rückruf über die Vorschau-Seite, Antwort per Post, Telefon oder E-Mail – je Betrieb einmal gezählt. Besuche = Betriebe, die ihre Vorschau-Seite geöffnet haben.</p>
          </div>
          <aside className="cpan" ref={panel}>{sel && <Panel id={sel} row={camps.find((c) => c.id === sel)} />}</aside>
        </div>
      )}</>}
      {creating && <NewCampaign onClose={() => setCreating(false)} />}
    </div>
  );
}

function Panel({ id, row }) {
  const [failed, setFailed] = useState(null);
  const [again, setAgain] = useState(0);
  const [d, setD] = useState(null);
  useEffect(() => {
    let live = true;
    setD(null);
    setFailed(null);
    api.get(`${API}/${id}`).then(({ data }) => { if (live) setD(data); }).catch((e) => { if (live) setFailed(e); });
    return () => { live = false; };
  }, [id, again]);
  const c = d?.campaign || row;
  const f = d?.funnel || row?.funnel;
  const next = useMemo(() => (d ? nextItems(d) : []), [d]);
  if (!c) return null;
  const st = STATUS[c.display_status] || STATUS.draft;
  const chans = d ? [...new Set(d.steps.filter((s) => s.enabled).map((s) => CHANNEL[s.channel].l))].join(' + ') : '';
  const draft = c.status === 'draft';
  if (failed && !d) return <div className="cp-b"><LoadError compact error={failed} onRetry={() => setAgain((n) => n + 1)} /></div>;
  return (
    <>
      <div className="cp-h">
        <div className="tg"><Tag l={st[0]} c={st[1]} /><span className="lockchip">{c.country === 'DE' ? 'Deutschland' : c.country === 'AT' ? 'Österreich' : 'AT und DE'}</span></div>
        <h3>{c.name}</h3>
        <p className="meta">{nf(row?.n ?? d?.recipients?.length)} Betriebe{chans ? ` · ${chans}` : ''} · {c.started_at ? `gestartet ${fmtDate(c.started_at)}` : 'noch nicht gestartet'}{c.day != null ? ` · Tag ${c.day}` : ''}</p>
      </div>
      <div className="cp-b">
        {!draft && f ? (
          <>
            <div className="sl">Trichter <span className="cap">% von kontaktiert</span></div>
            <Funnel f={f} />
            <p className="cneg">Außerdem: {c.objections_erased || 0} Widersprüche (gesperrt und gelöscht){c.retention_deleted ? ` · ${c.retention_deleted} nach der Aufbewahrungsfrist gelöscht` : ''} · {f.unreachable || 0} nicht erreichbar · {f.no_interest || 0} kein Interesse</p>
          </>
        ) : (
          <><div className="sl">Noch nicht gestartet</div>
            <p className="meta">{d ? `${d.recipients.length} Empfänger · ${d.steps.filter((s) => s.enabled).length} Schritte` : '…'}</p></>
        )}
        <div className="sl" style={{ marginTop: 16 }}>{c.status === 'done' ? 'Ergebnis' : 'Als Nächstes'}</div>
        {d ? (
          <ul className="vsteps cnext">
            {next.map((s) => (
              <li key={s.key} className={s.cls}><span className="d">{s.cls === 'done' && <Check className="i s16" />}</span>
                <span className="n"><b>{s.t}</b>{s.s && <small>{s.s}</small>}</span><span className="w">{s.w}</span></li>
            ))}
          </ul>
        ) : <p className="meta">…</p>}
      </div>
      <div className="cp-f">
        <Link className="btn primary block" to={`/owner/kampagnen/${c.id}`} data-testid="open-campaign">
          {draft ? <Pencil className="i" /> : <FolderOpen className="i" />}{draft ? 'Entwurf öffnen' : 'Kampagne öffnen'}</Link>
        <p className="lgl"><Ban className="i s16" />Sperrliste gilt für alle Kampagnen: Betriebe mit Widerspruch werden nie kontaktiert.</p>
      </div>
    </>
  );
}

export function Funnel({ f }) {
  const base = f.contacted || 0;
  const rows = [['Kontaktiert', f.contacted], ['Vorschau besucht', f.visited], ['Antwort', f.answered], ['Termin', f.termin], ['Kunde', f.customer]];
  return (
    <div className="cfun">
      {rows.map(([l, v], i) => (
        <div className="cf" key={l}><span className="lb">{l}</span>
          <span className="tr"><i className={`s${i}`} style={{ width: `${base ? Math.max((100 * (v || 0)) / base, 1.2) : 1.2}%` }} /></span>
          <span className="nm"><b>{nf(v || 0)}</b>{i > 0 && <small>{base ? pct(Math.round((1000 * (v || 0)) / base) / 10) : '–'}</small>}</span></div>
      ))}
    </div>
  );
}

/* "Als Nächstes": open call-backs, appointments, letters to print, the next step. */
export function nextItems(d) {
  const out = [];
  const byId = Object.fromEntries(d.recipients.map((r) => [r.id, r]));
  if (d.campaign.status === 'done') {
    return [{ key: 'done', cls: 'done', t: 'Abgeschlossen', s: `${d.funnel.customer} ${d.funnel.customer === 1 ? 'Kunde' : 'Kunden'} · ${d.funnel.termin} ${d.funnel.termin === 1 ? 'Termin' : 'Termine'}`, w: fmtDate(d.campaign.finished_at) }];
  }
  if (d.todo.callbacks.length) {
    out.push({ key: 'cb', cls: 'now', t: `${d.todo.callbacks.length} Rückruf${d.todo.callbacks.length > 1 ? 'e' : ''} offen`,
      s: d.todo.callbacks.slice(0, 2).map((id) => byId[id]?.name).filter(Boolean).join(' · '), w: 'heute' });
  }
  d.todo.print.forEach((p) => out.push({ key: `p${p.n}`, cls: 'now', t: `${p.ids.length} ${p.channel === 'postcard' ? (p.ids.length === 1 ? 'Postkarte' : 'Postkarten') : (p.ids.length === 1 ? 'Brief' : 'Briefe')} drucken`,
    s: `Schritt ${p.n}`, w: 'jetzt' }));
  if (d.todo.calls.length) out.push({ key: 'calls', cls: 'now', t: `${d.todo.calls.length} ${d.todo.calls.length === 1 ? 'Anruf' : 'Anrufe'} fällig`, s: 'nur wo erlaubt', w: 'jetzt' });
  d.todo.termine.slice(0, 3).forEach((x) => out.push({ key: `t${x.id}`, cls: 'k', t: `Termin ${fmtDate(x.at, { year: undefined })}`, s: byId[x.id]?.name || '', w: fmtDateTime(x.at) }));
  if (d.next && !d.next.now) {
    out.push({ key: 'next', cls: 'k', t: `Schritt ${d.next.n}: ${CHANNEL[d.next.channel].l}`, s: `an bis zu ${pl(d.next.count, 'Betrieb', 'Betriebe')}`, w: d.next.date ? fmtDate(d.next.date) : 'nach dem Start' });
  }
  if (!out.length) out.push({ key: 'none', cls: 'k', t: d.campaign.status === 'draft' ? 'Empfänger, Nachricht und Ablauf prüfen, dann starten' : 'Gerade nichts zu tun', s: '', w: '' });
  return out;
}

function NewCampaign({ onClose }) {
  const nav = useNavigate();
  const [f, setF] = useState({ name: '', area: '', country: 'AT' });
  const [busy, setBusy] = useState(false);
  const go = async () => {
    setBusy(true);
    try {
      const { data } = await api.post(API, { name: f.name.trim(), area: f.area.trim() || null, country: f.country });
      nav(`/owner/kampagnen/${data.campaign.id}`);
    } catch (e) { toast.error(errText(e)); setBusy(false); }
  };
  return (
    <Modal title="Neue Kampagne" sub="Als Entwurf: Empfänger fügen Sie danach aus dem Prospector hinzu." onClose={onClose}
      foot={<><Cancel />
        <button type="button" className="btn primary" onClick={go} disabled={busy || !f.name.trim()} data-testid="create-campaign">Entwurf anlegen</button></>}>
      <div className="okform">
        <Field label="Name" htmlFor="nc-n"><input id="nc-n" value={f.name} maxLength={160} onChange={(e) => setF({ ...f, name: e.target.value })}
          placeholder="z. B. Malerbetriebe Linz, Jänner" /></Field>
        <Field label="Gebiet" htmlFor="nc-a" hint="Nur zur Übersicht."><input id="nc-a" value={f.area} maxLength={300}
          onChange={(e) => setF({ ...f, area: e.target.value })} placeholder="z. B. Linz, Wels, Eferding" /></Field>
        <Field label="Land" htmlFor="nc-c" hint="Bestimmt Datum und Uhrzeit der Schritte. Was erlaubt ist, gilt je Betrieb nach seinem eigenen Land.">
          <select id="nc-c" value={f.country} onChange={(e) => setF({ ...f, country: e.target.value })}>
            <option value="AT">Österreich</option><option value="DE">Deutschland</option></select></Field>
      </div>
    </Modal>
  );
}
