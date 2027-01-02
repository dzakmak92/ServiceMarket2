import React, { createContext, useContext, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { X } from 'lucide-react';
import api from '../../../api/client';
import useSheetModal from '../../../hooks/useSheetModal';
import LoadError from '../../../components/LoadError';
import { API, errText } from './lib';
import './kampagnen.css';

export const Tag = ({ l, c = 't-neutral', icon: I }) => (
  <span className={`tag ${c}`}>{I && <I className="i s16" />}{l}</span>
);

/* The value strip under the page title (design: vstrip / aksum). */
export function VStrip({ cells, cls = '' }) {
  return (
    <div className={`vstrip ${cls}`}>
      {cells.map((c) => (
        <div className={`vs ${c.c || ''}`} key={c.l}>
          <span className="l">{c.i && <c.i className="i s16" />}{c.l}</span>
          <span className="v"><b>{c.v}</b>{c.n != null && c.n !== '' && <span>{c.n}</span>}</span>
        </div>
      ))}
    </div>
  );
}

export function Seg({ items, value, onChange, sm = false, label, full = false }) {
  return (
    <div className={`seg${sm ? ' sm' : ''}${full ? ' full' : ''}`} role="group" aria-label={label}>
      {items.map(([k, l, n]) => (
        <button type="button" key={k} className={k === value ? 'on' : ''} aria-pressed={k === value}
          onClick={() => onChange(k)} data-testid={`seg-${k}`}>
          {l}{n != null && <span className="cnt">{n}</span>}
        </button>
      ))}
    </div>
  );
}

/* Kampagnen | Vorlagen | Sperrliste — the switch on the list and templates pages. */
export function CampNav({ on, blocked }) {
  const nav = useNavigate();
  const go = (k) => {
    if (k === 'kampagnen') nav('/owner/kampagnen');
    else if (k === 'vorlagen') nav('/owner/kampagnen/vorlagen');
    else nav('/prospector?tab=compliance');
  };
  return <Seg value={on} onChange={go} label="Bereich"
    items={[['kampagnen', 'Kampagnen'], ['vorlagen', 'Vorlagen'], ['sperr', 'Sperrliste', blocked ?? null]]} />;
}

const CloseContext = createContext(null);
/* "Abbrechen" of a Modal: asks like the X does once something was typed. */
export const Cancel = ({ children = 'Abbrechen' }) => (
  <button type="button" className="btn secondary" onClick={useContext(CloseContext)}>{children}</button>
);

/* A small dialog in the campaign style. Back, Escape and the backdrop close
   it, and ask first once something was typed. */
export function Modal({ title, sub, onClose, children, foot, wide = false, testid }) {
  const { panel: box, close } = useSheetModal(true, onClose, { typed: true });
  useEffect(() => {
    box.current?.querySelector('input, textarea, select, button.primary')?.focus();
  }, [box]);
  // Enter in a one-line field does what the main button does.
  const onEnter = (e) => {
    if (e.key !== 'Enter' || e.nativeEvent.isComposing || !e.target.matches('input:not([type=checkbox]):not([type=radio]):not([type=search])')) return;
    e.preventDefault();
    e.currentTarget.querySelector(':scope > .okm-f .btn.primary:not(:disabled)')?.click();
  };
  return (
    <CloseContext.Provider value={close}>
    <div className="okamp okm" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) close(); }}>
      <div className={`okm-box${wide ? ' wide' : ''}`} role="dialog" aria-modal="true" aria-label={title} ref={box} onKeyDown={onEnter} data-testid={testid}>
        <div className="okm-h"><div><h3>{title}</h3>{sub && <p className="meta">{sub}</p>}</div>
          <button type="button" className="iconbtn" onClick={close} aria-label="Schließen"><X className="i s16" /></button></div>
        <div className="okm-b">{children}</div>
        {foot && <div className="okm-f">{foot}</div>}
      </div>
    </div>
    </CloseContext.Provider>
  );
}

export const Field = ({ label, children, hint, htmlFor }) => (
  <div className="okf">
    <label htmlFor={htmlFor}>{label}</label>
    {children}
    {hint && <small>{hint}</small>}
  </div>
);

/* Absender: name, company, postal address (for the letter), phone, e-mail. */
export function SenderDialog({ onClose, onSaved }) {
  const [failed, setFailed] = useState(null);
  const [f, setF] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    api.get(`${API}/settings`).then(({ data }) => setF(data)).catch(setFailed);
  }, []);
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }));
  const save = async () => {
    setBusy(true);
    try {
      const { data } = await api.put(`${API}/settings`, {
        sender_name: f.sender_name, sender_company: f.sender_company, sender_address: f.sender_address,
        sender_email: f.sender_email, sender_phone: f.sender_phone,
      });
      toast.success('Absender gespeichert');
      onSaved?.(data);
      onClose();
    } catch (e) { toast.error(errText(e)); } finally { setBusy(false); }
  };
  return (
    <Modal title="Absender" sub="Steht im Briefkopf, in der Rücksendeangabe und auf der Vorschau-Seite." onClose={onClose}
      testid="sender-dialog"
      foot={<><Cancel />
        <button type="button" className="btn primary" onClick={save} disabled={busy || !f}>Speichern</button></>}>
      {failed ? <LoadError compact error={failed} /> : !f ? <p className="meta">Lädt …</p> : (
        <div className="okform">
          <Field label="Name" htmlFor="snd-n"><input id="snd-n" value={f.sender_name || ''} onChange={set('sender_name')} maxLength={120} /></Field>
          <Field label="Firma" htmlFor="snd-c"><input id="snd-c" value={f.sender_company || ''} onChange={set('sender_company')} maxLength={160} /></Field>
          <Field label="Postanschrift" htmlFor="snd-a" hint="Pflicht für den Brief: Straße, PLZ und Ort, eine Angabe je Zeile.">
            <textarea id="snd-a" rows={3} value={f.sender_address || ''} onChange={set('sender_address')} maxLength={300} /></Field>
          <Field label="Telefon" htmlFor="snd-p"><input id="snd-p" value={f.sender_phone || ''} onChange={set('sender_phone')} maxLength={60} /></Field>
          <Field label="E-Mail" htmlFor="snd-e" hint="Antworten auf Kampagnen-E-Mails gehen an diese Adresse.">
            <input id="snd-e" type="email" value={f.sender_email || ''} onChange={set('sender_email')} maxLength={200} /></Field>
          <p className="cap" data-testid="sender-campaign-from">
            {f.campaign_sender
              ? <>Kampagnen-E-Mails gehen von <b>{f.campaign_sender}</b> raus (eigener Absender, CAMPAIGN_MAIL_FROM); Antworten an die Adresse oben.</>
              : f.email_block_reason}
          </p>
          {!f.mailer && <p className="cap">E-Mail-Versand ist auf diesem Server nicht eingerichtet: E-Mail-Schritte gehen erst raus, wenn er eingerichtet ist.</p>}
        </div>
      )}
    </Modal>
  );
}

/* Regeln: the two switches of the campaign settings (both off by default,
   migration 096) and the explicit "send now" for e-mail steps. They hold
   for every campaign. Reading a campaign never sends anything. Without the
   campaign sender (CAMPAIGN_MAIL_FROM, migration 105) the e-mail switch
   cannot be turned on, and the box says why. */
export function RulesBox({ d, onChanged }) {
  const [busy, setBusy] = useState(false);
  const blocked = !d.email_enabled && !!d.email_block_reason;
  const flip = async (key, on, question) => {
    let q = question;
    if (on && key === 'email_enabled') {
      // Steps whose day passed while e-mail was off would be due at once:
      // say how many before the switch goes on.
      try {
        const { data: b } = await api.get(`${API}/email-backlog`);
        q += b.mails
          ? `\n\nSofort fällig wären ${b.mails} E-Mail${b.mails === 1 ? '' : 's'} an ${b.businesses} Betrieb${b.businesses === 1 ? '' : 'e'} in ${b.campaigns} Kampagne${b.campaigns === 1 ? '' : 'n'}. Jeder Betrieb bekommt höchstens eine Kampagnen-E-Mail pro Tag; weitere fällige Schritte folgen an den nächsten Tagen.`
          : '\n\nIm Moment wäre keine E-Mail sofort fällig.';
      } catch (e) { toast.error(errText(e)); return; }
    }
    if (on && !window.confirm(q)) return;
    setBusy(true);
    try {
      await api.put(`${API}/settings`, { [key]: on });
      toast.success(on ? 'Eingeschaltet' : 'Ausgeschaltet');
      onChanged?.();
    } catch (e) { toast.error(errText(e)); } finally { setBusy(false); }
  };
  const sendNow = async () => {
    setBusy(true);
    try {
      const { data } = await api.post(`${API}/tick`);
      toast.success(data.sent ? `${data.sent} E-Mail${data.sent === 1 ? '' : 's'} gesendet` : 'Keine E-Mail fällig');
      if (data.unclear) toast.warning(`${data.unclear} E-Mail${data.unclear === 1 ? '' : 's'}: Versand unklar – bitte in der Akte prüfen`);
      if (data.more) toast.message('Nicht alle fälligen E-Mails passten in diesen Lauf – bitte noch einmal „E-Mails jetzt senden“.');
      onChanged?.();
    } catch (e) { toast.error(errText(e)); } finally { setBusy(false); }
  };
  return (
    <div className="box okrules" data-testid="rules-box"><h4>Regeln für alle Kampagnen</h4>
      <div className="endl">
        <label className="check"><input type="checkbox" checked={!!d.email_enabled} disabled={busy || blocked} data-testid="rule-email"
          onChange={(e) => flip('email_enabled', e.target.checked,
            'E-Mail-Schritte einschalten? E-Mails gehen dann nur an Betriebe mit bestätigter Einwilligung, an die Adresse, für die sie erteilt und bestätigt wurde. Betriebe mit offener Einwilligung bekommen beim nächsten „E-Mails jetzt senden“ einmal den Bestätigungslink; E-Mail-Schritte gehen an sie erst nach ihrem Klick.')} />
          <span>E-Mail-Schritte senden <small>Aus: jeder E-Mail-Schritt wird übersprungen, auch kein Bestätigungslink geht raus, und das Rückruf-Formular der Vorschau-Seite bietet keine E-Mail-Einwilligung an. An: nur mit Einwilligung, die über den Link an genau diese Adresse bestätigt wurde (Double-Opt-in); Absender ist die eigene Kampagnen-Adresse, Antworten gehen an Ihre Absender-E-Mail.</small></span></label>
        {(blocked || (d.email_enabled && d.email_block_reason)) && (
          <p className="cap" role="status" data-testid="rule-email-blocked">{d.email_block_reason}</p>
        )}
        <label className="check"><input type="checkbox" checked={!!d.de_presumed_phone} disabled={busy} data-testid="rule-de-phone"
          onChange={(e) => flip('de_presumed_phone', e.target.checked,
            'Mutmaßliche Einwilligung für Anrufe bei deutschen Betrieben einschalten? Jeder solche Anruf braucht dann einen konkreten Anlass, der protokolliert wird.')} />
          <span>Mutmaßliche Einwilligung für Anrufe bei deutschen Betrieben <small>Aus: deutsche Betriebe werden wie österreichische nur mit Einwilligung angerufen. An: ein Anruf ohne Einwilligung ist möglich, aber nur mit konkretem Anlass, der mit dem Anruf protokolliert wird (§ 7 UWG).</small></span></label>
      </div>
      {d.email_enabled && !d.email_block_reason && d.mailer && d.campaign?.status === 'running' && (
        <div className="okacts" style={{ marginTop: 8 }}>
          <button type="button" className="btn secondary sm" disabled={busy} onClick={sendNow} data-testid="rule-send-now">E-Mails jetzt senden</button>
          <span className="cap">E-Mails gehen nur raus, wenn Sie hier auf „E-Mails jetzt senden“ klicken – es gibt keinen automatischen Versand. Gesendet werden die fälligen Schritte dieser Kampagne; offene Bestätigungslinks gehen dabei zuerst raus. Jeder Schritt geht höchstens einmal an einen Betrieb, und ein Betrieb bekommt höchstens eine Kampagnen-E-Mail pro Tag.</span>
        </div>
      )}
    </div>
  );
}

/* In one column the details stand far below the list: bring them to the eye
   after a tap. Beside the list (desktop) nothing moves. */
export function showBelow(ref) {
  if (!window.matchMedia('(max-width: 1100px)').matches) return;
  setTimeout(() => ref.current?.scrollIntoView({ block: 'start', behavior: 'smooth' }), 60);
}

export const Empty = ({ title, children, action }) => (
  <div className="okempty"><b>{title}</b>{children && <p className="meta">{children}</p>}{action}</div>
);

/* In place of a page or list that could not be loaded. */
export const Failed = ({ error, onRetry, title }) => <LoadError error={error} onRetry={onRetry} title={title} className="max-w-xl" />;

export const Crumb = ({ to = '/owner/kampagnen', children }) => (
  <Link className="crumbline" to={to}>{children}</Link>
);
