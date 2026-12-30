import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { X } from 'lucide-react';
import api from '../../../api/client';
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

/* A small dialog in the campaign style. Escape and the backdrop close it. */
export function Modal({ title, sub, onClose, children, foot, wide = false, testid }) {
  const box = useRef(null);
  useEffect(() => {
    const k = (e) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', k);
    const f = box.current?.querySelector('input, textarea, select, button.primary');
    f?.focus();
    return () => window.removeEventListener('keydown', k);
  }, [onClose]);
  return (
    <div className="okamp okm" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className={`okm-box${wide ? ' wide' : ''}`} role="dialog" aria-modal="true" aria-label={title} ref={box} data-testid={testid}>
        <div className="okm-h"><div><h3>{title}</h3>{sub && <p className="meta">{sub}</p>}</div>
          <button type="button" className="iconbtn" onClick={onClose} aria-label="Schließen"><X className="i s16" /></button></div>
        <div className="okm-b">{children}</div>
        {foot && <div className="okm-f">{foot}</div>}
      </div>
    </div>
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
  const [f, setF] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    api.get(`${API}/settings`).then(({ data }) => setF(data)).catch((e) => toast.error(errText(e)));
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
      foot={<><button type="button" className="btn secondary" onClick={onClose}>Abbrechen</button>
        <button type="button" className="btn primary" onClick={save} disabled={busy || !f}>Speichern</button></>}>
      {!f ? <p className="meta">Lädt …</p> : (
        <div className="okform">
          <Field label="Name" htmlFor="snd-n"><input id="snd-n" value={f.sender_name || ''} onChange={set('sender_name')} maxLength={120} /></Field>
          <Field label="Firma" htmlFor="snd-c"><input id="snd-c" value={f.sender_company || ''} onChange={set('sender_company')} maxLength={160} /></Field>
          <Field label="Postanschrift" htmlFor="snd-a" hint="Pflicht für den Brief: Straße, PLZ und Ort, eine Angabe je Zeile.">
            <textarea id="snd-a" rows={3} value={f.sender_address || ''} onChange={set('sender_address')} maxLength={300} /></Field>
          <Field label="Telefon" htmlFor="snd-p"><input id="snd-p" value={f.sender_phone || ''} onChange={set('sender_phone')} maxLength={60} /></Field>
          <Field label="E-Mail" htmlFor="snd-e"><input id="snd-e" type="email" value={f.sender_email || ''} onChange={set('sender_email')} maxLength={200} /></Field>
          {!f.mailer && <p className="cap">E-Mail-Versand ist auf diesem Server nicht eingerichtet: E-Mail-Schritte gehen erst raus, wenn er eingerichtet ist.</p>}
        </div>
      )}
    </Modal>
  );
}

export const Empty = ({ title, children, action }) => (
  <div className="okempty"><b>{title}</b>{children && <p className="meta">{children}</p>}{action}</div>
);

export const Crumb = ({ to = '/owner/kampagnen', children }) => (
  <Link className="crumbline" to={to}>{children}</Link>
);
