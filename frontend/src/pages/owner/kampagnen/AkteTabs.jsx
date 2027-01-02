import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import {
  AlertTriangle, Ban, CalendarDays, Check, ChevronLeft, ChevronRight, FileText, Image as Postcard, Mail, Pencil, Phone,
  Plus, Printer, Trash2,
} from 'lucide-react';
import api from '../../../api/client';
import {
  API, AUDIENCE, CHANNEL, END_OPTIONS, PROBLEM, errText, fmtDate, fmtDateTime, fmtDay, fromLocalInput, nextStart, pl, toLocalInput,
} from './lib';
import useBusy from '../../../hooks/useBusy';
import { Cancel, Field, Modal, RulesBox, SenderDialog, Seg, Tag } from './parts';

const ICON = { letter: FileText, postcard: Postcard, email: Mail, call: Phone };
const CHP = { letter: 'brief', postcard: 'brief', email: 'mail', call: 'call' };

export const editable = (c) => c.status === 'draft' || c.status === 'paused';

export function stepBody(s) {
  return {
    day_offset: Number(s.day_offset) || 0, channel: s.channel, template_id: s.template_id || null,
    template_b_id: s.template_b_id || null, audience: s.audience || 'all',
    send_time: (s.send_time || '08:30').slice(0, 5), enabled: s.enabled !== false,
  };
}

export async function putSteps(cid, steps) {
  const { data } = await api.put(`${API}/${cid}/steps`, { steps: steps.map(stepBody) });
  return data;
}

const reachable = (s) => (s.counts?.due || 0) + (s.counts?.later || 0) + (s.counts?.wait || 0);

/* ── Nachricht ─────────────────────────────────────────────────────── */

export function MessageTab({ d, rec, onStep, templates, variables, texts, setTexts, reloadTemplates, onChanged }) {
  const c = d.campaign;
  const steps = d.steps;
  const [n, setN] = useState(steps[0]?.n || null);
  const step = steps.find((s) => s.n === n) || steps[0];
  const tplId = step ? ((rec?.variant === 'B' && step.template_b_id) || step.template_id) : null;
  const tpl = templates?.find((t) => t.id === tplId);
  const draft = tpl ? texts[tpl.id] || { subject: tpl.subject || '', body: tpl.body } : null;
  const setDraft = (x) => setTexts((all) => ({ ...all, [tpl.id]: x }));
  const [busy, once] = useBusy();
  const [pv, setPv] = useState(null);
  const box = useRef(null);
  useEffect(() => {
    if (!rec || !tplId) { setPv(null); return undefined; }
    let live = true;
    api.get(`${API}/${c.id}/preview`, { params: { rid: rec.id, template_id: tplId } })
      .then(({ data }) => { if (live) setPv(data); }).catch(() => { if (live) setPv(null); });
    return () => { live = false; };
  }, [c.id, rec, tplId, templates]);
  if (!step) return <p className="meta">Noch kein Schritt im Ablauf.</p>;
  const dirty = draft && tpl && (draft.subject !== (tpl.subject || '') || draft.body !== tpl.body);
  const insert = (v) => {
    const el = box.current;
    const tok = `{{${v}}}`;
    if (!el) return;
    const a = el.selectionStart ?? draft.body.length;
    const b = el.selectionEnd ?? a;
    const body = draft.body.slice(0, a) + tok + draft.body.slice(b);
    setDraft({ ...draft, body });
    requestAnimationFrame(() => { el.focus(); el.selectionStart = el.selectionEnd = a + tok.length; });
  };
  const save = () => once(async () => {
    try {
      await api.patch(`${API}/templates/${tpl.id}`, { subject: draft.subject || null, body: draft.body });
      toast.success('Vorlage gespeichert');
      await reloadTemplates();
    } catch (e) { toast.error(errText(e)); }
  });
  const choose = async (field, id) => {
    try {
      await putSteps(c.id, steps.map((s) => (s.n === step.n ? { ...s, [field]: id || null } : s)));
      onChanged();
    } catch (e) { toast.error(errText(e)); }
  };
  const mine = (templates || []).filter((t) => t.channel === step.channel);
  const withSubject = step.channel !== 'call';
  return (
    <>
      <div className="akm-h">
        <Seg value={step.n} onChange={setN} label="Schritt"
          items={steps.map((s) => [s.n, <>{React.createElement(ICON[s.channel], { className: 'i s16' })}{CHANNEL[s.channel].l}</>, `Tag ${s.day_offset}`])} />
        <Link className="btn quiet sm" to="/owner/kampagnen/vorlagen">Alle Vorlagen <ChevronRight className="i s16" /></Link>
      </div>
      <div className="akm2">
        <div className="ed2">
          <div className="okform" style={{ gap: 10 }}>
            <div className="row2">
              <Field label="Vorlage" htmlFor="m-a">
                <select id="m-a" value={step.template_id || ''} disabled={!editable(c)} onChange={(e) => choose('template_id', e.target.value)}>
                  {!step.template_id && <option value="">– keine –</option>}
                  {mine.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
                </select></Field>
              <Field label="Version B" htmlFor="m-b" hint="geht an jeden zweiten Betrieb">
                <select id="m-b" value={step.template_b_id || ''} disabled={!editable(c)} onChange={(e) => choose('template_b_id', e.target.value)}>
                  <option value="">keine</option>
                  {mine.filter((t) => t.id !== step.template_id).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
                </select></Field>
            </div>
            {!editable(c) && <p className="cap">Vorlage tauschen: Kampagne pausieren. Den Text selbst können Sie jederzeit ändern.</p>}
            {rec?.variant === 'B' && step.template_b_id && <p className="cap">Dieser Betrieb bekommt Version B.</p>}
          </div>
          {draft && (
            <>
              {withSubject && (
                <div className="fld2" style={{ marginTop: 10 }}><label htmlFor="m-s">{step.channel === 'email' ? 'Betreff' : 'Betreffzeile'}</label>
                  <div className="input"><input id="m-s" value={draft.subject} maxLength={300} onChange={(e) => setDraft({ ...draft, subject: e.target.value })} /></div></div>
              )}
              <div className="ed" style={{ marginTop: 10 }}>
                <div className="tb"><span className="cap">Einfügen:</span>
                  {variables?.map((v) => <code key={v.name} className="var" role="button" tabIndex={0} title={v.help}
                    onClick={() => insert(v.name)} onKeyDown={(e) => { if (e.key === 'Enter') insert(v.name); }}>{v.name}</code>)}</div>
                <textarea ref={box} className="tx okta" rows={14} value={draft.body} spellCheck={false} aria-label="Text"
                  onChange={(e) => setDraft({ ...draft, body: e.target.value })} data-testid="tpl-body" />
                <div className="ft"><span>{step.channel === 'call' ? 'Leitfaden – wird nicht verschickt' : '+ Datenschutzhinweis und Widerspruchs-Link'}</span><span>{draft.body.length} Zeichen</span></div>
              </div>
              <div className="okacts" style={{ marginTop: 8, alignItems: 'center' }}>
                <button type="button" className="btn primary sm" disabled={!dirty || busy} onClick={save} data-testid="tpl-save">Text speichern</button>
                {dirty && <button type="button" className="btn secondary sm" onClick={() => setDraft({ subject: tpl.subject || '', body: tpl.body })}>Verwerfen</button>}
                {tpl?.used_in?.length > 1 && <span className="cap">Gilt für alle Kampagnen mit dieser Vorlage: {tpl.used_in.join(', ')}</span>}
              </div>
            </>
          )}
        </div>
        <div className="pv2">
          <div className="pvh"><b>Vorschau für</b>
            {rec && (
              <span className="rsw">
                <button type="button" onClick={() => onStep(-1)} aria-label="Vorheriger Betrieb"><ChevronLeft className="i s16" /></button>
                <span>{rec.name}</span>
                <button type="button" onClick={() => onStep(1)} aria-label="Nächster Betrieb"><ChevronRight className="i s16" /></button>
              </span>
            )}</div>
          {dirty && <p className="cap" style={{ margin: '4px 0' }}>Die Vorschau zeigt den gespeicherten Text.</p>}
          {!rec ? <p className="meta">Noch keine Empfänger.</p> : !pv ? <p className="meta">…</p> : <Preview pv={pv} rec={rec} channel={step.channel} />}
        </div>
      </div>
    </>
  );
}

function Preview({ pv, rec, channel }) {
  const mark = (t) => t.split(/(\{\{\s*[a-z_]+\s*\}\})/g).map((x, i) => (/^\{\{/.test(x) ? <span className="miss" key={i}>{x}</span> : x));
  return (
    <div className="mprev" data-testid="preview">
      {pv.missing.length > 0 && <div className="okbad" style={{ marginBottom: 8 }}><AlertTriangle className="i s16" />
        <span>Unbekannte oder leere Variablen: {pv.missing.join(', ')} – so würde der Text nicht verschickt.</span></div>}
      {channel === 'email' && (
        <div className="mh">
          <div><span>Von</span>{pv.from || '–'}</div>
          <div><span>Antwort an</span>{pv.reply_to || <i className="mut">kein Absender-E-Mail eingetragen</i>}</div>
          <div><span>An</span>{pv.to || <i className="mut">keine Adresse mit Einwilligung – geht an niemanden</i>}</div>
          {!pv.email_enabled && <div><span>Versand</span><i className="mut">E-Mail-Versand für Kampagnen ist ausgeschaltet</i></div>}
          <div><span>Betreff</span><b>{pv.subject}</b></div>
        </div>
      )}
      {(channel === 'letter' || channel === 'postcard') && (
        <div className="mh">
          <div><span>An</span>{[rec.name, rec.owner_name && `z. H. ${rec.owner_name}`, rec.street || rec.address, [rec.postal_code, rec.city].filter(Boolean).join(' ')].filter(Boolean).join(', ')}</div>
          {pv.subject && <div><span>Betreff</span><b>{pv.subject}</b></div>}
          <div><span>QR-Code</span>{pv.url}</div>
        </div>
      )}
      <div className="mb"><div className="okpre">{mark(pv.body)}</div>
        {pv.footer && <div className="okfoot">{pv.footer}</div>}</div>
    </div>
  );
}

/* ── Ablauf ────────────────────────────────────────────────────────── */

export function ScheduleTab({ d, templates, onChanged, setData }) {
  const c = d.campaign;
  const can = editable(c);
  const [edit, setEdit] = useState(null);
  const [sender, setSender] = useState(false);
  const [startDlg, setStartDlg] = useState(false);
  const steps = d.steps;
  const tName = (id) => templates?.find((t) => t.id === id)?.name || '–';
  const save = async (list) => {
    try { setData(await putSteps(c.id, list)); return true; } catch (e) { toast.error(errText(e)); return false; }
  };
  const del = (s) => { if (window.confirm(`Schritt ${s.n} löschen?`)) save(steps.filter((x) => x.n !== s.n)); };
  const toggle = (s) => save(steps.map((x) => (x.n === s.n ? { ...x, enabled: !x.enabled } : x)));
  const setEnd = async (k, on) => {
    const end = on ? [...new Set([...c.end_on, k])] : c.end_on.filter((x) => x !== k);
    try { const { data } = await api.patch(`${API}/${c.id}`, { end_on: end }); setData(data); } catch (e) { toast.error(errText(e)); }
  };
  const who = (s) => {
    if (s.channel === 'email') {
      if (!d.email_enabled) return ['ausgeschaltet', 'E-Mail-Versand ist in den Regeln aus'];
      if (d.email_block_reason) return ['gesperrt', 'kein eigener Kampagnen-Absender eingerichtet (CAMPAIGN_MAIL_FROM)'];
      return d.mailer ? ['von Hand', `mit „E-Mails jetzt senden“, frühestens ab ${String(s.send_time).slice(0, 5)} Uhr am Tag des Schritts, nur an bestätigte Adressen`] : ['nicht eingerichtet', 'E-Mail-Versand fehlt auf dem Server'];
    }
    if (s.channel === 'call') return ['Sie rufen an', 'erscheint unter „Zu tun“'];
    return ['Sie drucken', 'und geben ihn in die Post'];
  };
  const ends = END_OPTIONS.filter(([k]) => c.end_on.includes(k)).map(([, l]) => l);
  const running = c.status !== 'draft';
  return (
    <>
      <div className="akab-h">
        <div><h3>Ablauf</h3>
          <p className="meta">{c.start_at ? <>Start <b>{fmtDateTime(c.start_at)}</b></> : 'Start noch nicht festgelegt'} · endet je Betrieb bei {[...ends, 'Widerspruch'].join(', ')}</p></div>
        {(c.status === 'draft' || c.display_status === 'scheduled') && (
          <button className="btn secondary sm" type="button" onClick={() => setStartDlg(true)}><CalendarDays className="i s16" />{c.start_at ? 'Start ändern' : 'Start festlegen'}</button>
        )}
      </div>
      <ol className="chain akchain">
        {steps.filter((s) => s.enabled).map((s) => {
          const done = running && (s.counts.done || 0) > 0 && !(s.counts.due || 0);
          return (
            <li key={s.n} className={done ? 'done' : s.counts.due ? 'cur' : ''}><span className="dot">{done && <Check className="i" />}</span>
              <b>Tag {s.day_offset} · {CHANNEL[s.channel].l}</b><small>{s.date ? fmtDay(s.date) : '–'}</small></li>
          );
        })}
      </ol>
      <div className="stt">
        <div className="stt-h"><span>Tag</span><span>Kanal und Vorlage</span><span>Wer</span><span>An wen</span><span /></div>
        {steps.map((s) => {
          const I = ICON[s.channel];
          const [w1, w2] = who(s);
          const cnt = s.counts || {};
          return (
            <div className={`str ${s.enabled ? '' : 'off'}`} key={s.n} data-testid={`step-${s.n}`}>
              <span className="sn"><b>{s.enabled ? s.n : ''}</b></span>
              <div className="c-d"><b>Tag {s.day_offset}</b><small>{s.date ? fmtDay(s.date) : 'nach dem Start'}</small></div>
              <div className="c-k"><span className={`chp ${CHP[s.channel]}`}><I className="i s16" />{CHANNEL[s.channel].l}</span>
                <div><b>{tName(s.template_id)}</b>{s.template_b_id ? <small>B: {tName(s.template_b_id)}</small> : !s.enabled ? <small>aus</small> : null}</div></div>
              <div className="c-w"><b>{w1}</b><small>{w2}</small></div>
              <div className="c-t"><b>{running ? `${cnt.done || 0} erledigt` : `bis zu ${reachable(s)}`}</b><small>{AUDIENCE[s.audience][0]}{cnt.skip ? ` · ${cnt.skip} übersprungen` : ''}</small></div>
              <div className="c-x">
                {can ? (
                  <>
                    {!s.enabled && <button className="btn secondary sm" type="button" onClick={() => toggle(s)}>Einschalten</button>}
                    <button className="iconbtn" type="button" aria-label={`Schritt ${s.n} bearbeiten`} onClick={() => setEdit(s)}><Pencil className="i s16" /></button>
                    <button className="iconbtn" type="button" aria-label={`Schritt ${s.n} löschen`} onClick={() => del(s)}><Trash2 className="i s16" /></button>
                  </>
                ) : running && (cnt.due ? <Tag l={`${cnt.due} fällig`} c="t-progress" /> : cnt.done ? <Tag l="gelaufen" c="t-ok" /> : null)}
              </div>
              {running && (
                <div className="c-r"><StepCounts s={s} />{(s.channel === 'letter' || s.channel === 'postcard') && cnt.due > 0 && c.status === 'running' && (
                  <PrintButton cid={c.id} step={s} onPrinted={setData} />)}</div>
              )}
            </div>
          );
        })}
        {can && <button className="addst" type="button" onClick={() => setEdit({ n: null, day_offset: (steps[steps.length - 1]?.day_offset || 0) + 7, channel: 'letter', audience: 'no_reply', enabled: true, send_time: '08:30' })}>
          <Plus className="i s16" />Schritt hinzufügen</button>}
      </div>
      <div className="akab-g">
        <div className="box"><h4>Einstellungen</h4>
          <dl className="okkv">
            <dt>Start</dt><dd>{c.start_at ? fmtDateTime(c.start_at) : '–'}</dd>
            <dt>Absender</dt><dd>{d.settings_ok ? 'eingetragen' : <span style={{ color: 'var(--bad)' }}>fehlt</span>} · <button type="button" className="btn quiet sm" style={{ height: 22, padding: '0 4px' }} onClick={() => setSender(true)}>ändern</button></dd>
            <dt>E-Mail-Versand</dt><dd>{!d.email_enabled ? 'ausgeschaltet – E-Mail-Schritte werden übersprungen' : d.mailer ? 'eingeschaltet' : 'eingeschaltet, aber auf dem Server nicht eingerichtet – E-Mail-Schritte warten'}</dd>
            <dt>Anrufe Deutschland</dt><dd>{d.de_presumed_phone ? 'mutmaßliche Einwilligung zählt (mit Anlass im Protokoll)' : 'nur mit Einwilligung'}</dd>
            <dt>Antworten</dt><dd>Rückruf-Formular auf der Vorschau-Seite · Sie bekommen eine Benachrichtigung</dd>
            <dt>Vorschau-Seiten</dt><dd>online, solange sie im Prospector liegen (60 Tage ab Hochladen)</dd>
          </dl></div>
        <div className="box"><h4>Kampagne endet je Betrieb bei</h4>
          <div className="endl">
            {END_OPTIONS.map(([k, l]) => (
              <label className="check" key={k}><input type="checkbox" checked={c.end_on.includes(k)} disabled={c.status === 'done'}
                onChange={(e) => setEnd(k, e.target.checked)} /> <span>{l}</span></label>
            ))}
            <label className="check"><input type="checkbox" checked disabled /> <span>Widerspruch <small>immer</small></span></label>
          </div></div>
      </div>
      <RulesBox d={d} onChanged={onChanged} />
      <div className="sperr"><Ban className="i s16" /><span><b>Sperrliste</b> · vor jedem Schritt und vor jedem Druck abgeglichen. Betriebe mit Widerspruch werden nie kontaktiert – in keiner Kampagne.</span></div>
      <p className="lgnote">Erstkontakt per adressiertem Brief. E-Mail nur, wenn Sie den E-Mail-Versand einschalten, und dann nur mit Einwilligung (AT § 174 TKG, DE § 7 UWG) an die Adresse, für die sie erteilt wurde. Anrufe nur mit Einwilligung – in Österreich und in Deutschland; mutmaßliche Einwilligung bei deutschen Betrieben nur, wenn Sie sie einschalten, und jeder solche Anruf wird mit seinem Anlass protokolliert. Jeder Brief trägt den Hinweis nach Art. 14 und Art. 21 DSGVO mit dem Widerspruchs-Link.</p>
      {edit && <StepDialog step={edit} steps={steps} templates={templates} onClose={() => setEdit(null)}
        onSave={async (s) => {
          const list = s.n == null ? [...steps, s] : steps.map((x) => (x.n === s.n ? s : x));
          if (await save(list)) setEdit(null);
        }} />}
      {sender && <SenderDialog onClose={() => setSender(false)} onSaved={onChanged} />}
      {startDlg && <StartAtDialog d={d} onClose={() => setStartDlg(false)} onSaved={(x) => { setData(x); setStartDlg(false); }} />}
    </>
  );
}

export function StepCounts({ s }) {
  const c = s.counts || {};
  const parts = [['done', 'erledigt'], ['unclear', 'Versand unklar'], ['due', 'fällig'], ['wait', 'warten auf Vorschau'], ['later', 'später'],
    ['skip', 'übersprungen'], ['ended', 'beendet'], ['blocked', 'gesperrt']].filter(([k]) => c[k]);
  return <span className="okstepcnt">{parts.map(([k, l]) => <span key={k}><b>{c[k]}</b> {l}</span>)}</span>;
}

/* Opens the letters of one step for printing, then asks to confirm them as
   sent: only the businesses that were in the printed batch are marked. */
export function PrintButton({ cid, step, onPrinted, label }) {
  const [ids, setIds] = useState(null);
  const n = step.due_ids.length;
  const word = step.channel === 'postcard' ? (n === 1 ? 'Postkarte' : 'Postkarten') : (n === 1 ? 'Brief' : 'Briefe');
  const open = () => {
    const batch = [...step.due_ids];
    window.open(`${API}/${cid}/print?step=${step.n}&rids=${batch.join(',')}`, '_blank', 'noopener');
    setIds(batch);
  };
  const [busy, once] = useBusy();
  const confirm = () => once(async () => {
    try {
      const { data } = await api.post(`${API}/${cid}/steps/${step.n}/printed`, { recipient_ids: ids });
      const p = data.printed;
      toast.success(`${p.marked} als versendet eingetragen${p.refused.length ? ` · ${p.refused.length} nicht (z. B. Widerspruch inzwischen)` : ''}`);
      setIds(null);
      onPrinted(data);
    } catch (e) { toast.error(errText(e)); }
  });
  if (ids) {
    return (
      <span className="okacts" style={{ alignItems: 'center' }}>
        <span className="cap">{ids.length} gedruckt und in die Post gegeben?</span>
        <button type="button" className="btn primary sm" disabled={busy} onClick={confirm} data-testid={`printed-${step.n}`}>Ja, als versendet eintragen</button>
        <button type="button" className="btn secondary sm" onClick={() => setIds(null)}>Noch nicht</button>
      </span>
    );
  }
  return <button type="button" className="btn secondary sm" onClick={open} data-testid={`print-${step.n}`}><Printer className="i s16" />{label || `${n} ${word} drucken`}</button>;
}

function StepDialog({ step, templates, onClose, onSave }) {
  const [busy, once] = useBusy();
  const [s, setS] = useState({ ...step, send_time: String(step.send_time || '08:30').slice(0, 5) });
  const mine = (templates || []).filter((t) => t.channel === s.channel);
  const set = (k) => (e) => setS((x) => ({ ...x, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value }));
  const setCh = (e) => {
    const ch = e.target.value;
    const first = (templates || []).find((t) => t.channel === ch && t.is_standard) || (templates || []).find((t) => t.channel === ch);
    setS((x) => ({ ...x, channel: ch, template_id: first?.id || null, template_b_id: null }));
  };
  useEffect(() => { if (!s.template_id && mine[0]) setS((x) => ({ ...x, template_id: mine[0].id })); }, [mine, s.template_id]);
  return (
    <Modal title={step.n ? `Schritt ${step.n}` : 'Neuer Schritt'} onClose={onClose} testid="step-dialog"
      foot={<><Cancel />
        <button type="button" className="btn primary" onClick={() => once(() => onSave(s))} disabled={busy || !s.template_id}>Übernehmen</button></>}>
      <div className="okform">
        <div className="row2">
          <Field label="Tag" htmlFor="st-d" hint="Tage nach dem Start"><input id="st-d" type="number" min={0} max={365} value={s.day_offset} onChange={set('day_offset')} /></Field>
          <Field label="Kanal" htmlFor="st-c"><select id="st-c" value={s.channel} onChange={setCh}>
            {Object.entries(CHANNEL).map(([k, v]) => <option key={k} value={k}>{v.l}</option>)}</select></Field>
        </div>
        <Field label="Vorlage" htmlFor="st-t"><select id="st-t" value={s.template_id || ''} onChange={set('template_id')}>
          {mine.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select></Field>
        <Field label="Version B (optional)" htmlFor="st-b"><select id="st-b" value={s.template_b_id || ''} onChange={set('template_b_id')}>
          <option value="">keine</option>{mine.filter((t) => t.id !== s.template_id).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select></Field>
        <Field label="An wen" htmlFor="st-a"><select id="st-a" value={s.audience} onChange={set('audience')}>
          {Object.entries(AUDIENCE).map(([k, v]) => <option key={k} value={k}>{v[1]}</option>)}</select></Field>
        {s.channel === 'email' && <Field label="Uhrzeit" htmlFor="st-h" hint="Am Tag des Schritts geht er mit „E-Mails jetzt senden“ erst ab dieser Uhrzeit raus; ein überfälliger Schritt geht sofort raus."><input id="st-h" type="time" value={s.send_time} onChange={set('send_time')} /></Field>}
        <label className="check"><input type="checkbox" checked={s.enabled !== false} onChange={set('enabled')} /> <span>eingeschaltet</span></label>
        <p className="cap">{s.channel === 'email' ? 'Geht nur an Betriebe mit Einwilligung für E-Mail.' : s.channel === 'call' ? 'Erscheint nur bei Betrieben, bei denen der Anruf erlaubt ist (Österreich: mit Einwilligung).' : 'Geht an alle mit Postanschrift und Vorschau-Seite – außer bei Widerspruch.'}</p>
      </div>
    </Modal>
  );
}

function StartAtDialog({ d, onClose, onSaved }) {
  const [at, setAt] = useState(toLocalInput(d.campaign.start_at || nextStart()));
  const save = async () => {
    try { const { data } = await api.patch(`${API}/${d.campaign.id}`, { start_at: fromLocalInput(at) }); onSaved(data); } catch (e) { toast.error(errText(e)); }
  };
  return (
    <Modal title="Start" onClose={onClose}
      foot={<><Cancel /><button type="button" className="btn primary" onClick={save}>Speichern</button></>}>
      <Field label="Datum und Uhrzeit" htmlFor="sa-at" hint="Tag 0 der Kampagne. Die Tage der Schritte zählen ab diesem Datum."><input id="sa-at" type="datetime-local" value={at} onChange={(e) => setAt(e.target.value)} /></Field>
    </Modal>
  );
}

/* "Kampagne starten": the start, what step 1 does, and what still blocks. */
export function StartDialog({ d, onClose, onStarted, onReload }) {
  const c = d.campaign;
  const [at, setAt] = useState(toLocalInput(c.start_at || nextStart()));
  const [busy, setBusy] = useState(false);
  const [sender, setSender] = useState(false);
  const problems = d.problems.filter((p) => p !== 'no_start');
  const noDemo = d.recipients.filter((r) => !r.do_not_contact && r.ready.hints.includes('no_demo')).length;
  const mailSteps = d.steps.filter((s) => s.enabled && s.channel === 'email').length;
  const plan = useMemo(() => d.steps.filter((s) => s.enabled), [d.steps]);
  const go = async () => {
    setBusy(true);
    try {
      const { data } = await api.post(`${API}/${c.id}/start`, { start_at: fromLocalInput(at) });
      toast.success('Kampagne gestartet');
      onStarted(data);
    } catch (e) { toast.error(errText(e)); setBusy(false); }
  };
  return (
    <Modal title="Kampagne starten" sub={c.name} onClose={onClose} wide testid="start-dialog"
      foot={<><Cancel />
        <button type="button" className="btn primary" onClick={go} disabled={busy || problems.length > 0} data-testid="start-go">Starten</button></>}>
      <div className="okform">
        {problems.length > 0 && (
          <div className="okbad"><AlertTriangle className="i s16" /><div><b>Noch nicht startbereit</b>
            <ul>{problems.map((p) => <li key={p}>{PROBLEM[p] || p}{p === 'no_sender' && <> · <button type="button" className="btn quiet sm" style={{ height: 20, padding: '0 4px' }} onClick={() => setSender(true)}>eintragen</button></>}</li>)}</ul></div></div>
        )}
        <Field label="Start (Tag 0)" htmlFor="sd-at"><input id="sd-at" type="datetime-local" value={at} onChange={(e) => setAt(e.target.value)} /></Field>
        <div>
          <div className="sl" style={{ marginBottom: 4 }}>Was dann passiert</div>
          <ul className="vsteps cnext">
            {plan.map((s) => (
              <li key={s.n} className="k"><span className="d" /><span className="n"><b>Tag {s.day_offset}: {CHANNEL[s.channel].l}</b>
                <small>bis zu {reachable(s)} Betriebe · {AUDIENCE[s.audience][1]}</small></span><span className="w">{CHANNEL[s.channel].s}</span></li>
            ))}
          </ul>
        </div>
        {noDemo > 0 && <div className="okwarn"><AlertTriangle className="i s16" /><span>{noDemo === 1 ? '1 Betrieb hat' : `${pl(noDemo, 'Betrieb', 'Betriebe')} haben`} noch keine Vorschau-Seite – der Brief wartet, bis sie im Prospector hochgeladen ist.</span></div>}
        {mailSteps > 0 && !d.mailer && <div className="okwarn"><AlertTriangle className="i s16" /><span>E-Mail-Versand ist nicht eingerichtet: E-Mail-Schritte gehen erst raus, wenn er eingerichtet ist.</span></div>}
        <p className="cap">Briefe drucken Sie selbst: Sie erscheinen ab ihrem Tag unter „Zu tun“. Vor jedem Druck wird die Sperrliste noch einmal abgeglichen.</p>
      </div>
      {sender && <SenderDialog onClose={() => setSender(false)} onSaved={onReload} />}
    </Modal>
  );
}
