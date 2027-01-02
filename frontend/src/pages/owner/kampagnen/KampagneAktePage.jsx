import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { toast } from 'sonner';
import {
  Ban, CalendarDays, Check, ChevronLeft, Clock, Download, FileText, Flag, Mail, MailX, Map as MapIcon, Monitor, Pause, Pencil, Phone,
  Play, Plus, Repeat, Send, UserPlus, Users,
} from 'lucide-react';
import api from '../../../api/client';
import LoadError from '../../../components/LoadError';
import {
  API, CHANNEL, REASON, STATUS, canInvite, errText, fmtDate, fmtDateTime, fmtWhen, inviteOpen, nf, openInviteUntil, pct, pl, reach, returned,
} from './lib';
import { Cancel, Empty, Failed, Field, Modal, Seg, Tag, VStrip, showBelow } from './parts';
import useBusy from '../../../hooks/useBusy';
import useUnsavedGuard from '../../../hooks/useUnsavedGuard';
import AkteProfile, { copyText, recTag } from './AkteProfile';
import { MessageTab, PrintButton, ScheduleTab, StartDialog } from './AkteTabs';
import { nextItems } from './KampagnenPage';
import BuildQueueDialog from './BuildQueueDialog';

// The bulk preview queue is started by the demo_build_queue job, which must
// run every few minutes (Vercel Pro). Off while it is not scheduled.
const BUILD_QUEUE_ON = false;

/**
 * One campaign as a file (design screens 27, 27b, 27c and 28): Empfänger,
 * Nachricht, Ablauf, Verlauf; the selected business on the right. A draft
 * is edited here and started; a running campaign shows what is due (letters
 * to print, calls, call-backs) and logs every outcome.
 */
const TABS = ['empfaenger', 'nachricht', 'ablauf', 'verlauf'];

export default function KampagneAktePage() {
  const { id } = useParams();
  const nav = useNavigate();
  const [sp, setSp] = useSearchParams();
  const tab = TABS.includes(sp.get('tab')) ? sp.get('tab') : 'empfaenger';
  const [d, setD] = useState(null);
  const [err, setErr] = useState(null);
  const [tpl, setTpl] = useState(null);
  const [sel, setSel] = useState(sp.get('r'));
  const [fil, setFil] = useState('alle');
  const [start, setStart] = useState(false);
  const [rename, setRename] = useState(null);
  const [adding, setAdding] = useState(false);
  const [builds, setBuilds] = useState(false);
  const details = useRef(null);
  const [busy, once] = useBusy();
  /* Unsaved texts by template: they survive another step, business or tab. */
  const [texts, setTexts] = useState({});
  useUnsavedGuard(changedTexts(texts, tpl?.templates).length > 0);

  const load = useCallback(() => api.get(`${API}/${id}`).then(({ data }) => { setD(data); setErr(null); })
    .catch((e) => setErr(e?.response?.status === 404 ? 'Diese Kampagne gibt es nicht (mehr).' : e)), [id]);
  const loadTpl = useCallback(() => api.get(`${API}/templates`).then(({ data }) => setTpl(data)).catch((e) => toast.error(errText(e))), []);
  useEffect(() => { load(); loadTpl(); }, [load, loadTpl]);

  const setTab = (k) => { const n = new URLSearchParams(sp); n.set('tab', k); setSp(n, { replace: true }); };
  const visible = useMemo(() => (d?.recipients || []).filter((r) => r.state !== 'removed'), [d]);
  const list = useMemo(() => filterRecs(visible, fil, d), [visible, fil, d]);
  const rec = visible.find((r) => r.id === sel) || list[0] || visible[0] || null;
  const step = (dir) => {
    const L = list.length ? list : visible;
    const i = L.findIndex((r) => r.id === rec?.id);
    const n = L[(i + dir + L.length) % L.length];
    if (n) setSel(n.id);
  };

  if (err && typeof err !== 'string' && !d) return <div className="okamp"><Failed error={err} onRetry={load} /></div>;
  if (typeof err === 'string') return <div className="okamp"><Empty title={err} action={<Link className="btn secondary" to="/owner/kampagnen">Zu den Kampagnen</Link>} /></div>;
  if (!d) return <div className="okamp"><p className="meta">Lädt …</p></div>;
  const c = d.campaign;
  const draft = c.status === 'draft';
  const st = STATUS[c.display_status] || STATUS.draft;
  const chans = [...new Set(d.steps.filter((s) => s.enabled).map((s) => CHANNEL[s.channel].l))].join(' + ');
  const blocked = visible.filter((r) => r.do_not_contact).length;
  const life = (what) => once(async () => {
    if (what === 'finish' && !window.confirm('Kampagne abschließen? Danach geht kein Schritt mehr raus.')) return;
    try { const { data } = await api.post(`${API}/${c.id}/${what}`); setD(data); } catch (e) { toast.error(errText(e)); }
  });
  const del = async () => {
    if (!window.confirm('Entwurf löschen?')) return;
    try { await api.delete(`${API}/${c.id}`); nav('/owner/kampagnen'); } catch (e) { toast.error(errText(e)); }
  };
  const saveName = async () => {
    try { const { data } = await api.patch(`${API}/${c.id}`, { name: rename.name.trim(), area: rename.area.trim() || null }); setD(data); setRename(null); }
    catch (e) { toast.error(errText(e)); }
  };

  const nx = nextItems(d)[0];
  const sum = draft ? [
    { l: 'Empfänger', i: Users, v: nf(visible.length), n: blocked ? `${blocked} gesperrt` : '' },
    { l: 'mit Postanschrift', i: FileText, v: nf(visible.filter((r) => reach(r).letter).length), n: `von ${visible.length}` },
    { l: 'mit Telefon', i: Phone, v: nf(visible.filter((r) => r.phone && !r.do_not_contact).length), n: `Anruf erlaubt: ${visible.filter((r) => reach(r).phone).length}` },
    { l: 'Vorschau-Seiten', i: Monitor, v: `${visible.filter((r) => r.demo_id).length} / ${visible.length}`, n: 'bereit', c: visible.every((r) => r.demo_id || r.do_not_contact) ? 'ok' : '' },
    { l: 'Nächster Schritt', i: Send, v: c.start_at ? fmtDateTime(c.start_at) : 'Start festlegen', n: d.next ? `${CHANNEL[d.next.channel].l} an bis zu ${d.next.count}` : '', c: 'nx' },
  ] : [
    { l: 'Kontaktiert', i: Send, v: nf(d.funnel.contacted), n: `von ${d.funnel.recipients}` },
    { l: 'Vorschau besucht', i: Monitor, v: nf(d.funnel.visited), n: pct(d.funnel.visit_rate) },
    { l: 'Antworten', i: Mail, v: nf(d.funnel.answered), n: `${pct(d.funnel.answer_rate)} Antwortquote` },
    { l: 'Termine · Kunden', i: CalendarDays, v: `${d.funnel.termin} · ${d.funnel.customer}`, n: d.todo.termine.length ? `${d.todo.termine.length} offen` : '' },
    c.status === 'done'
      ? { l: 'Abgeschlossen', i: Check, v: fmtDate(c.finished_at), n: '', c: 'nx' }
      : { l: 'Nächster Schritt', i: Flag, v: nx?.t || '–', n: nx?.s || '', c: 'nx' },
  ];
  const doneSteps = d.steps.filter((s) => s.enabled && (s.counts.done || 0) > 0).length;
  const todoN = d.todo.callbacks.length + d.todo.calls.length + d.todo.print.reduce((a, p) => a + p.ids.length, 0);
  const cells = [
    { k: 'empfaenger', l: 'Empfänger', I: Users, st: draft ? (visible.length ? 'done' : 'now') : todoN ? 'now' : 'done',
      stl: draft ? (visible.length ? 'bereit' : 'fehlt') : todoN ? `${todoN} zu tun` : 'aktuell',
      s: `${pl(visible.length, 'Betrieb', 'Betriebe')}${blocked ? ` · ${blocked} gesperrt` : ''}${d.todo.callbacks.length ? ` · ${pl(d.todo.callbacks.length, 'Rückruf', 'Rückrufe')} offen` : ''}` },
    { k: 'nachricht', l: 'Nachricht', I: Mail, st: d.steps.every((s) => !s.enabled || s.template_id) ? 'done' : 'now',
      stl: draft ? 'Texte' : 'im Einsatz', s: `${d.steps.filter((s) => s.enabled).length} Texte · ${chans || '–'}` },
    { k: 'ablauf', l: 'Ablauf', I: Repeat, st: draft ? (c.start_at ? 'done' : 'now') : 'done',
      stl: draft ? (c.start_at ? 'geplant' : 'Start fehlt') : `${doneSteps} von ${d.steps.filter((s) => s.enabled).length} gelaufen`,
      s: `${d.steps.length} Schritte · Tag ${d.steps.map((s) => s.day_offset).join(', ')}` },
    { k: 'verlauf', l: 'Verlauf', I: Clock, st: 'info', stl: draft ? 'Entwurf' : c.status === 'done' ? 'abgeschlossen' : c.day != null ? `Tag ${c.day}` : 'geplant', s: `${d.events_total} Einträge` },
  ];

  return (
    <div className="okamp" data-testid="kampagne-akte">
      <Link className="crumbline" to="/owner/kampagnen"><ChevronLeft className="i s16" />Kampagnen <span>· Akte</span></Link>
      <div className="akh">
        <div className="akh-t">
          <div className="tg"><Tag l={c.day != null && c.status === 'running' ? `läuft · Tag ${c.day}` : st[0]} c={st[1]} /><span className="docno">{c.code}</span></div>
          {rename ? (
            <div className="okacts" style={{ margin: '4px 0' }}>
              <input className="okin" style={{ maxWidth: 380 }} value={rename.name} onChange={(e) => setRename({ ...rename, name: e.target.value })} aria-label="Name" maxLength={160} />
              <input className="okin" style={{ maxWidth: 320 }} value={rename.area} onChange={(e) => setRename({ ...rename, area: e.target.value })} aria-label="Gebiet" placeholder="Gebiet" maxLength={300} />
              <button type="button" className="btn primary sm" onClick={saveName} disabled={!rename.name.trim()}>Speichern</button>
              <button type="button" className="btn secondary sm" onClick={() => setRename(null)}>Abbrechen</button>
            </div>
          ) : (
            <div className="ttl"><h1>{c.name}{visible.length ? ` · ${pl(visible.length, 'Betrieb', 'Betriebe')}` : ''}</h1>
              {c.status !== 'done' && <button className="iconbtn sm" type="button" aria-label="Namen ändern" onClick={() => setRename({ name: c.name, area: c.area || '' })}><Pencil className="i s16" /></button>}</div>
          )}
          <p className="meta">{c.area ? `${c.area} · ` : ''}{visible.length} Empfänger · {chans || 'keine Schritte'} · {c.started_at ? `gestartet ${fmtDate(c.started_at)}` : `angelegt ${fmtDate(c.created_at)}`}</p>
        </div>
        <div className="ph-actions">
          {draft && <button className="btn secondary" type="button" onClick={del}>Entwurf löschen</button>}
          {BUILD_QUEUE_ON && c.status !== 'done' && <button className="btn secondary" type="button" onClick={() => setBuilds(true)} data-testid="build-queue-open">
            <Monitor className="i" />Vorschauen bauen</button>}
          {draft && <button className="btn primary" type="button" onClick={() => setStart(true)} data-testid="start"><Send className="i" />Kampagne starten</button>}
          {c.status === 'running' && <button className="btn secondary" type="button" disabled={busy} onClick={() => life('pause')} data-testid="pause"><Pause className="i" />Pausieren</button>}
          {c.status === 'paused' && <button className="btn primary" type="button" disabled={busy} onClick={() => life('resume')} data-testid="resume"><Play className="i" />Fortsetzen</button>}
          {(c.status === 'running' || c.status === 'paused') && <button className="btn secondary" type="button" disabled={busy} onClick={() => life('finish')}><Check className="i" />Abschließen</button>}
        </div>
      </div>
      <VStrip cls="s5 aksum" cells={sum} />
      <div className="akst" role="tablist" aria-label="Akte">
        {cells.map((x) => (
          <button type="button" key={x.k} role="tab" aria-selected={tab === x.k} className={`akc ${x.st} ${tab === x.k ? 'on' : ''}`}
            onClick={() => setTab(x.k)} data-testid={`tab-${x.k}`}>
            <span className="st">{x.st === 'done' && <Check className="i" />}{x.stl}</span>
            <b><x.I className="i s16" />{x.l}</b><span className="s">{x.s}</span>
          </button>
        ))}
      </div>
      <div className="akg">
        <div className="aksheet">
          {tab === 'empfaenger' && <Recipients d={d} list={list} all={visible} fil={fil} setFil={setFil} sel={rec?.id} setSel={(x) => { setSel(x); showBelow(details); }}
            onAdd={() => setAdding(true)} setData={setD} onChanged={load} />}
          {tab === 'nachricht' && <div className="tpad"><MessageTab d={d} rec={rec} onStep={step} templates={tpl?.templates} variables={tpl?.variables}
            texts={texts} setTexts={setTexts} reloadTemplates={loadTpl} onChanged={load} /></div>}
          {tab === 'ablauf' && <div className="tpad"><ScheduleTab d={d} templates={tpl?.templates} onChanged={load} setData={setD} /></div>}
          {tab === 'verlauf' && <Log cid={c.id} total={d.events_total} draft={draft} />}
        </div>
        <aside className="akr" ref={details}>
          {rec ? <AkteProfile d={d} rec={rec} list={list.length ? list : visible} onStep={step} onChanged={load} site={window.location.origin} />
            : <section className="akbox"><Empty title="Noch keine Empfänger">Im Prospector Betriebe auswählen und „Zur Kampagne“ wählen.</Empty></section>}
        </aside>
      </div>
      {start && <StartDialog d={d} onClose={() => setStart(false)} onReload={load} onStarted={(x) => { setD(x); setStart(false); }} />}
      {builds && <BuildQueueDialog cid={c.id} onClose={() => setBuilds(false)} onChanged={load} />}
      {adding && <AddDialog cid={c.id} onClose={() => setAdding(false)} onAdded={(x) => { setD(x); setAdding(false); }} />}
    </div>
  );
}

/* Templates whose text here differs from the saved one. */
export const changedTexts = (texts, templates) => (templates || []).filter((t) => texts[t.id]
  && (texts[t.id].subject !== (t.subject || '') || texts[t.id].body !== t.body));

function filterRecs(rs, fil, d) {
  if (!d || fil === 'alle') return rs;
  const todo = new Set([...d.todo.callbacks, ...d.todo.calls, ...d.todo.print.flatMap((p) => p.ids)]);
  const F = {
    todo: (r) => todo.has(r.id),
    visited: (r) => r.visits > 0,
    callback: (r) => r.state === 'callback',
    termin: (r) => r.state === 'termin',
    customer: (r) => r.state === 'customer',
    open: (r) => r.state === 'active' && !r.replied_at && !r.callback_at,
    ended: (r) => ['no_interest', 'unreachable', 'ended'].includes(r.state) || r.do_not_contact,
    hint: (r) => r.ready.state !== 'ready',
  };
  return rs.filter(F[fil] || (() => true));
}

const lastTxt = (r) => {
  const e = r.last;
  if (!e) return ['–', ''];
  return [fmtWhen(e.created_at), e.body || ''];
};

/* "Einladung" in a recipient row: the same invite link as the file on the
   right ("Einladungslink kopieren"), made and copied in one click — only
   while no invite is open. An open invite is replaced only from the file,
   after a question: a click here must not kill the link the business
   already has. */
function RowInvite({ c, r, onChanged }) {
  const [busy, setBusy] = useState(false);
  if (inviteOpen(r)) {
    return <span title={`Einladung offen bis ${fmtDate(r.invite_expires_at)}`} data-testid={`row-invite-open-${r.id}`}>
      <Tag l="Einladung offen" c="t-progress" /></span>;
  }
  const go = async (e) => {
    e.stopPropagation();
    setBusy(true);
    try {
      const { data } = await api.post(`${API}/${c.id}/recipients/${r.id}/invite`);
      await copyText(data.url);
      onChanged();
    } catch (err) {
      // Opened meanwhile (another tab): say so, replace only from the file.
      const until = openInviteUntil(err);
      toast.error(until ? `Eine Einladung ist schon offen bis ${fmtDate(until)} – ersetzen nur beim Betrieb im Bereich „Einladung“.` : errText(err));
      if (until) onChanged();
    } finally { setBusy(false); }
  };
  return (
    <button type="button" className="btn quiet sm" style={{ height: 24, padding: '0 6px', marginLeft: 4 }} disabled={busy} onClick={go}
      title="Einladungslink erstellen und kopieren" data-testid={`row-invite-${r.id}`}><UserPlus className="i s16" />Einladung</button>
  );
}

function Recipients({ d, list, all, fil, setFil, sel, setSel, onAdd, setData, onChanged }) {
  const c = d.campaign;
  const draft = c.status === 'draft';
  const count = (k) => filterRecs(all, k, d).length;
  const filters = draft
    ? [['alle', 'Alle', all.length], ['hint', 'Mit Hinweis', count('hint')]]
    : [['alle', 'Alle', all.length], ['todo', 'Zu tun', count('todo')], ['visited', 'Vorschau besucht', count('visited')],
      ['callback', 'Rückruf', count('callback')], ['termin', 'Termin', count('termin')], ['customer', 'Kunde', count('customer')],
      ['open', 'Ohne Antwort', count('open')], ['ended', 'Beendet', count('ended')]];
  const Ch = ({ on, I, t }) => <span className={on ? 'on' : 'off'} title={t}><I className="i" /></span>;
  return (
    <>
      <div className="aksh">
        <div><h3>Empfänger <span className="cnt">{all.length}</span></h3>
          <p className="meta">{draft ? 'Aus dem Prospector · Antippen zeigt die Details' : `endet je Betrieb bei ${['Widerspruch', ...c.end_on.map((k) => ({ termin: 'Termin', customer: 'Kunde', no_interest: 'Kein Interesse' }[k]))].join(', ')}`}</p></div>
        <div className="ph-actions">
          <Link className="btn quiet sm" to="/prospector"><MapIcon className="i s16" />Im Prospector auswählen</Link>
          {c.status !== 'done' && <button className="btn secondary sm" type="button" onClick={onAdd} data-testid="add-rec"><Plus className="i s16" />Betrieb hinzufügen</button>}
          {!draft && <a className="btn secondary sm" href={`${API}/${c.id}/export.csv`}><Download className="i s16" />Export</a>}
        </div>
      </div>
      {!draft && (d.todo.print.length > 0 || d.todo.calls.length > 0 || d.todo.callbacks.length > 0) && c.status === 'running' && (
        <div className="okwarn" style={{ margin: '0 16px 10px', alignItems: 'center', flexWrap: 'wrap' }} data-testid="todo-bar">
          <b>Zu tun:</b>
          {d.todo.callbacks.length > 0 && <span>{d.todo.callbacks.length} Rückruf{d.todo.callbacks.length > 1 ? 'e' : ''} gewünscht</span>}
          {d.todo.calls.length > 0 && <span>· {pl(d.todo.calls.length, 'Anruf', 'Anrufe')} fällig</span>}
          {d.todo.print.map((p) => {
            const s = d.steps.find((x) => x.n === p.n);
            return s ? <PrintButton key={p.n} cid={c.id} step={s} onPrinted={setData} /> : null;
          })}
        </div>
      )}
      <div className="tbar" style={{ padding: '0 16px 10px' }}><Seg sm value={fil} onChange={setFil} label="Filter" items={filters} /></div>
      {!list.length ? <Empty title={all.length ? 'Kein Betrieb in diesem Filter' : 'Noch keine Empfänger'}>
        {all.length ? null : 'Im Prospector Betriebe auswählen und „Zur Kampagne“ wählen.'}</Empty> : (
        <div className="rtwrap"><table className="tbl rtab">
          {draft ? (
            <>
              <colgroup><col className="c-b" /><col className="c-k" /><col className="c-n" /><col className="c-c" /><col className="c-e" /><col className="c-s" /></colgroup>
              <thead><tr><th>Betrieb · Inhaber · Ort</th><th>Telefon · E-Mail</th><th title="Website-Note von 100">Website</th><th>Kanal</th><th>Einwilligung</th><th>Status</th></tr></thead>
              <tbody>
                {list.filter((r) => !r.do_not_contact).map((r) => {
                  const ok = reach(r);
                  return (
                    <tr key={r.id} className={r.id === sel ? 'sel' : ''} tabIndex={0} onClick={() => setSel(r.id)} onKeyDown={(e) => { if (e.key === 'Enter') setSel(r.id); }} data-testid={`rec-${r.id}`}>
                      <td><b>{r.name}</b><span className="sub">{r.owner_name || <span className="wtx">Inhaber unbekannt</span>} · {r.city || '–'}</span></td>
                      <td><span className="tnum">{r.phone || '–'}</span><span className="sub">{r.email || <i className="mut">keine E-Mail</i>}</span></td>
                      <td><span className={`note ${r.web_score == null ? 'bad' : r.web_score < 40 ? 'bad' : r.web_score < 60 ? 'warn' : 'ok'}`}>{r.web_score ?? 'keine'}</span></td>
                      <td><span className="kch"><Ch on={ok.letter} I={FileText} t={ok.letter ? 'Brief' : REASON.no_address} />
                        <Ch on={ok.email} I={Mail} t={ok.email ? 'E-Mail' : REASON[r.rules.email.code] || 'keine E-Mail'} />
                        <Ch on={ok.phone} I={Phone} t={ok.phone ? 'Anruf' : REASON[r.rules.phone.code] || 'keine Nummer'} /></span></td>
                      <td>{r.consent_email_at || r.consent_phone_at ? <Tag l="ja" c="t-ok" /> : <Tag l="keine" c="t-neutral" />}</td>
                      <td>{recTag(r, true)}</td>
                    </tr>
                  );
                })}
              </tbody>
              {list.some((r) => r.do_not_contact) && (
                <tbody className="blk">
                  {list.filter((r) => r.do_not_contact).map((r) => (
                    <tr key={r.id} onClick={() => setSel(r.id)}><td><b>{r.name}</b><span className="sub">{r.city} · {r.country}</span></td>
                      <td colSpan={4} className="wrap"><span className="bl"><Ban className="i s16" />Sperrliste · Widerspruch – wird nie kontaktiert</span></td>
                      <td><Tag l="gesperrt" c="t-bad" /></td></tr>
                  ))}
                </tbody>
              )}
            </>
          ) : (
            <>
              <colgroup><col className="c-b" /><col className="c-s2" /><col className="c-n" /><col className="c-e" /><col /></colgroup>
              <thead><tr><th>Betrieb · Ort</th><th>Status</th><th>Vorschau</th><th>Einwilligung</th><th>Zuletzt</th></tr></thead>
              <tbody>
                {list.map((r) => {
                  const [w, b] = lastTxt(r);
                  return (
                    <tr key={r.id} className={r.id === sel ? 'sel' : ''} tabIndex={0} onClick={() => setSel(r.id)} onKeyDown={(e) => { if (e.key === 'Enter') setSel(r.id); }} data-testid={`rec-${r.id}`}>
                      <td><b>{r.name}</b><span className="sub">{r.city || '–'}</span></td>
                      {/* wraps: the status tag, Konto, Rücklauf and the invite button must all stay visible */}
                      <td className="wrap tags">{recTag(r, false)}
                        {r.user_id && <Tag l="Konto" c="t-ok" />}
                        {returned(r) && !r.do_not_contact && <span title={REASON.letter_returned}><Tag l={<><MailX className="i s16" style={{ verticalAlign: -3 }} /> Rücklauf</>} c="t-bad" /></span>}
                        {canInvite(r) && c.status !== 'done' && <RowInvite c={c} r={r} onChanged={onChanged} />}</td>
                      <td className="r">{r.visits ? `${r.visits}×` : <span className="mut">–</span>}</td>
                      <td>{r.consent_email_at || r.consent_phone_at ? <Tag l="ja" c="t-ok" /> : <Tag l="keine" c="t-neutral" />}</td>
                      <td className="wrap"><span>{w}</span><span className="sub">{b.length > 70 ? `${b.slice(0, 70)} …` : b}</span></td>
                    </tr>
                  );
                })}
              </tbody>
            </>
          )}
        </table></div>
      )}
      <div className="aknote"><span>Brief geht an alle mit Postanschrift. E-Mail nur, wenn eingeschaltet, und nur an die Adresse mit Einwilligung. Anruf nur mit Einwilligung, in Österreich und in Deutschland{d.de_presumed_phone ? ' (deutsche Betriebe: mutmaßliche Einwilligung eingeschaltet, Anlass wird protokolliert)' : ''}.</span>
        <span>Ein Widerspruch über den Link im Brief sperrt den Betrieb und löscht seine Daten.</span></div>
    </>
  );
}

const FEED = [['alle', 'Alle'], ['answers', 'Antworten'], ['calls', 'Anrufe'], ['steps', 'Versand'], ['outcomes', 'Ergebnisse']];
const KIND_ICON = { letter_printed: FileText, email_sent: Mail, call: Phone, visit: Monitor, callback: Phone, reply: Mail, termin: CalendarDays,
  customer: Check, no_interest: Flag, unreachable: Flag, returned: MailX, note: Pencil, state: Flag, campaign: Clock, step_skipped: Clock };

function Log({ cid, total, draft }) {
  const [k, setK] = useState('alle');
  const [rows, setRows] = useState(null);
  const [failed, setFailed] = useState(null);
  const [again, setAgain] = useState(0);
  useEffect(() => {
    setRows(null);
    setFailed(null);
    api.get(`${API}/${cid}/events`, { params: { kind: k === 'alle' ? undefined : k } })
      .then(({ data }) => setRows(data.events)).catch(setFailed);
  }, [cid, k, total, again]);
  return (
    <>
      <div className="aksh"><div><h3>Verlauf</h3><p className="meta">{draft ? 'Was mit diesem Entwurf passiert ist · ab dem Start kommen Briefe, Besuche, Rückrufe und Anrufe dazu' : 'Jeder Schritt, jeder Besuch der Vorschau-Seite und jedes Ergebnis'}</p></div>
        <Seg sm value={k} onChange={setK} label="Filter" items={FEED} /></div>
      <div className="tpad" style={{ paddingTop: 4 }}>
        {failed ? <LoadError compact error={failed} onRetry={() => setAgain((n) => n + 1)} /> : !rows ? <p className="meta">Lädt …</p> : !rows.length ? <p className="meta">Noch keine Einträge.</p> : (
          <div className="akfeed">
            {rows.map((e) => {
              const I = KIND_ICON[e.kind] || Clock;
              return (
                <div className={`fi ${['callback', 'reply', 'termin', 'customer'].includes(e.kind) ? 'k' : ''}`} key={e.id}>
                  <span className="ico-box"><I className="i s16" /></span>
                  <div><b>{e.body}</b>{(e.business || e.by_name) && <p className="meta">{[e.business, e.by_name].filter(Boolean).join(' · ')}</p>}</div>
                  <span className="w">{fmtWhen(e.created_at)}</span>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </>
  );
}

function AddDialog({ cid, onClose, onAdded }) {
  const [q, setQ] = useState('');
  const [rows, setRows] = useState([]);
  const [pick, setPick] = useState([]);
  useEffect(() => {
    if (q.trim().length < 2) { setRows([]); return undefined; }
    const t = setTimeout(() => {
      api.get('/api/prospector/list', { params: { q: q.trim(), per_page: 12, sort: 'newest' } })
        .then(({ data }) => setRows(data.rows)).catch((e) => toast.error(errText(e)));
    }, 300);
    return () => clearTimeout(t);
  }, [q]);
  const [busy, once] = useBusy();
  const go = () => once(async () => {
    try {
      const { data } = await api.post(`${API}/${cid}/recipients`, { prospect_ids: pick });
      const a = data.added;
      toast.success(`${a.added} hinzugefügt${a.blocked ? ` · ${a.blocked} gesperrt` : ''}${a.already ? ` · ${a.already} schon dabei` : ''}`);
      onAdded(data);
    } catch (e) { toast.error(errText(e)); }
  });
  return (
    <Modal title="Betrieb hinzufügen" sub="Suche im Prospector. Gesperrte Betriebe werden nicht übernommen." onClose={onClose} testid="add-dialog"
      foot={<><Cancel />
        <button type="button" className="btn primary" disabled={busy || !pick.length} onClick={go}>{pick.length || ''} Hinzufügen</button></>}>
      <div className="okform">
        <Field label="Name, Ort oder Telefon" htmlFor="ad-q"><input id="ad-q" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="mindestens 2 Zeichen" /></Field>
        {rows.map((r) => (
          <label className="check okrad" key={r.id}>
            <input type="checkbox" checked={pick.includes(r.id)} disabled={r.do_not_contact}
              onChange={(e) => setPick((p) => (e.target.checked ? [...p, r.id] : p.filter((x) => x !== r.id)))} />
            <span><b>{r.name}</b><small>{[r.city, r.country, r.do_not_contact ? 'gesperrt' : null].filter(Boolean).join(' · ')}</small></span>
          </label>
        ))}
      </div>
    </Modal>
  );
}
