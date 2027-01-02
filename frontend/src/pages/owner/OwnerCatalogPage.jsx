import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { toast } from 'sonner';
import {
  AlertTriangle, Ban, BookOpen, Calculator, CalendarDays, Check, ClipboardList, Clock, Copy, FileSpreadsheet, FileText, GanttChart,
  Globe, Inbox, Link2, Lock, Monitor, PenLine, Percent, Receipt, Repeat, RotateCcw, Ruler, Save, Send,
  ShieldCheck, Star, Tag, Timer, Truck, Users, Wrench, X,
} from 'lucide-react';
import api, { formatError } from '../../api/client';
import LoadError from '../../components/LoadError';
import useUnsavedGuard from '../../hooks/useUnsavedGuard';
import './owner-catalog.css';

/**
 * Mein Katalog — what the platform sells to trade businesses (owner only).
 *
 * Variant A "Preisleiter" of the design: Website, Solo and Team on their own,
 * then Solo Plus and Team Plus, the only packages with the Anfragen-Rechner.
 * Every feature has its own row; the three Anfragen-Rechner rows are amber.
 * The catalogue is backend/data/owner_catalog.json merged with the owner's
 * edits (GET /api/owner/catalog); the editor on the right saves price,
 * Laufzeit, Stand and offer text per item (PUT /api/owner/catalog/items/:key).
 *
 * There is no billing behind it yet, so customer counts and revenue are shown
 * as "–", never as example figures. The page is the owner's own German
 * price list, so its copy is German only.
 */

const KLAD = ['website', 'solo', 'team', 'solo_plus', 'team_plus'];
const KPLUS = ['solo_plus', 'team_plus'];
const KPKG = { solo_plus: ['solo', 'website'], team_plus: ['team', 'website'] };
const ADD = ['google_profil', 'lokal'];
const KSHORT = { google_profil: 'Google-Profil einrichten', erreichbar: 'Telefon-Assistent', online_zahlung: 'Online-Zahlung' };
const GSHORT = { software: 'Software', sichtbar: 'Website', pakete: 'Plus', zusatz: 'Zusatzleistung', geplant: 'In Vorbereitung' };
const KONE = {
  explorer: 'Alles aus „Team“ zum Ausprobieren', website: 'Bessere Website aus der Demo-Seite',
  solo: 'Büro-Software für Ihren Betrieb', team: 'Solo + Projekte + Mitarbeiter',
  solo_plus: 'Solo + Website + Anfragen-Rechner', team_plus: 'Team + Website + Anfragen-Rechner',
  google_profil: 'Profil anlegen, Leistungen, Fotos, Link', lokal: 'Google-Profil pflegen, Beiträge, Bericht',
};
const KLO = { website: 'nur Website, ohne Rechner', solo: 'Büro-Software', team: 'Solo + Projekte + Mitarbeiter' };
const KSETUP = { website: 'Erstellung gratis', solo: '–', team: '–', solo_plus: 'Einrichtung gratis', team_plus: 'Einrichtung gratis' };

/* One feature per row. Values per ladder column: 1 yes, 0 no, 'w' missing today. */
const KFEAT = [
  { i: Ruler, t: 'Kalkulation mit eigenem Gewerk', s: 'Aufmaß, eigene Sätze und Pakete', v: [0, 1, 1, 1, 1] },
  { i: FileText, t: 'Angebote', s: 'mit Annahme-Link für den Kunden', v: [0, 1, 1, 1, 1] },
  { i: ClipboardList, t: 'Aufträge', s: 'Arbeitsauftrag, Tagebuch, Zeiten, Fotos', v: [0, 1, 1, 1, 1] },
  { i: Receipt, t: 'Rechnungen', s: 'Teil- und Schlussrechnung, Mahnstufen', v: [0, 1, 1, 1, 1] },
  { i: Send, t: 'E-Rechnung', s: 'XRechnung und ebInterface', v: [0, 1, 1, 1, 1] },
  { i: CalendarDays, t: 'Kalender', s: 'Termine, Besichtigungen, Abnahmen', v: [0, 1, 1, 1, 1] },
  { i: Repeat, t: 'Wartung', s: 'Verträge, Besuche, Erinnerung an den Kunden', v: [0, 1, 1, 1, 1] },
  { i: Percent, t: 'Steuer-Übersicht', s: 'USt-Zahlen, DATEV-Export der Erlöse', v: [0, 1, 1, 1, 1] },
  { i: FileSpreadsheet, t: 'Dateien für BMD und RZL', s: 'Österreich · noch ohne echten Import getestet', v: [0, 1, 1, 1, 1] },
  { i: BookOpen, t: 'Artikelkataloge vom Großhandel', s: 'DATANORM 4/5 oder CSV, Artikel suchen', v: [0, 1, 1, 1, 1] },
  { i: Star, t: 'Bewertungsanfrage nach Auftrag', s: 'per Klick, nie von selbst', v: [0, 1, 1, 1, 1] },
  { i: Users, t: 'Kunden', s: 'Kartei mit ganzem Verlauf', v: [0, 1, 1, 1, 1] },
  { i: GanttChart, t: 'Projekte', s: 'Bauzeitplan, Nachträge, Abnahme', v: [0, 0, 1, 0, 1] },
  { i: Truck, t: 'Mitarbeiter planen', s: 'Aufträge zuteilen, Stunden je Person', v: [0, 0, 1, 0, 1] },
  { i: Lock, t: 'Eigene Logins je Mitarbeiter', s: 'Büro und Monteur, bis 25 Personen', v: [0, 0, 1, 0, 1] },
  { i: Globe, t: 'Website aus der Demo-Seite', s: 'bis 5 Unterseiten', v: [1, 0, 0, 1, 1] },
  { i: Link2, t: 'Domain und Hosting', s: 'auf den Namen des Betriebs, SSL', v: [1, 0, 0, 1, 1] },
  { i: ShieldCheck, t: 'Impressum und Datenschutz', s: 'fertig eingerichtet', v: [1, 0, 0, 1, 1] },
  { i: PenLine, t: 'Änderungen', s: '60 Minuten pro Monat', v: [1, 0, 0, 1, 1] },
  { i: Calculator, t: 'Sofort-Preis auf der Website', s: 'aus dem Katalog des eigenen Gewerks', v: [0, 0, 0, 1, 1], calc: true },
  { i: Inbox, t: 'Anfrage landet in „Anfragen“', s: 'fertig mit Maßen und Kontakt', v: [0, 0, 0, 1, 1], calc: true },
];

/* Default offer texts (the design's); anything saved replaces them. */
const KTXT = {
  website: 'Ihre neue Website entsteht aus der Vorschau, die Sie schon kennen: bis 5 Unterseiten, Hosting mit SSL, eine eigene Domain auf Ihren Namen, Impressum und Datenschutzerklärung, dazu 60 Minuten Änderungen pro Monat. {{preis_website}} € im Monat, monatlich kündbar – die Erstellung übernehmen wir. Den Sofort-Preis für Ihre Kunden gibt es mit Solo Plus oder Team Plus.',
  solo: 'Die Büro-Software für Ihren Betrieb: Kalkulation mit Ihrem Gewerk, Angebote mit Annahme-Link, Aufträge, Rechnungen mit Mahnstufen, Kalender und Steuer-Übersicht. 39 € im Monat, monatlich kündbar.',
  team: 'Alles aus „Solo“ und dazu Projekte mit Bauzeitplan, Nachträgen und Abnahme sowie eigene Logins für Ihre Mitarbeiter mit Stunden je Person. 69 € im Monat, monatlich kündbar.',
  solo_plus: 'Ihre neue Website und die Büro-Software „Solo“ in einem: Ihre Kunden rechnen auf der Website in einer Minute einen Sofort-Preis aus, die Anfrage landet fertig in Ihrem Büro – mit Maßen, Wunsch und Kontakt. Daraus machen Sie mit einem Klick das Angebot. {{preis_solo_plus}} € im Monat, monatlich kündbar, Einrichtung gratis.',
  team_plus: 'Ihre neue Website und die Büro-Software „Team“ in einem: Ihre Kunden rechnen auf der Website einen Sofort-Preis aus, die Anfrage landet fertig in Ihrem Büro. Dazu Projekte mit Bauzeitplan, Nachträgen und Abnahme sowie eigene Logins für Ihre Mitarbeiter. 169 € im Monat, monatlich kündbar, Einrichtung gratis.',
};

/* Market ranges for the anchor scale (the catalogue's market research). */
const KRANGE = {
  website: { min: 20, max: 170, lo: [25, 40], ty: [80, 150], l: 'Website-Abos' },
  solo: { min: 20, max: 120, ty: [39.9, 74.9], l: 'Branchen-Einstieg' },
  team: { min: 40, max: 130, ty: [63, 109.9], l: 'Mitbewerber' },
  solo_plus: { min: 60, max: 260, ty: [115, 240], l: 'Software + Website getrennt' },
  team_plus: { min: 60, max: 260, ty: [115, 240], l: 'Software + Website getrennt' },
  erreichbar: { min: 40, max: 160, ty: [59, 149], l: 'Mitbewerber' },
};
const KTIME = { google_profil: 'ca. 1,5 h', einrichtung: 'ca. 3 h', import: 'ca. 2 h', schulung: '2 h + 30 Min. Vorbereitung', domain: 'ca. 30 Min.' };
const TERMS = ['monatlich kündbar', 'monatlich kündbar, Preis 24 Monate fest'];

const nf = (v, d = 0) => new Intl.NumberFormat('de-AT', { minimumFractionDigits: d, maximumFractionDigits: d }).format(v);
const eur0 = (v) => `€ ${nf(v, v % 1 ? 2 : 0)}`;
const eur = (v) => `€ ${nf(v, 2)}`;
const pc = (a, b) => `${nf(b ? (a / b) * 100 : 0, 0)} %`;
const plain = (s) => (s || '').replace(/\s*\(.*\)\s*$/, '');
const upper = (s) => { const m = (s || '').match(/(\d+(?:,\d+)?)\s*(?:€|\$)/); return m ? parseFloat(m[1].replace(',', '.')) : 0; };
const kName = (i) => KSHORT[i.key] || i.name;
const isMonthly = (i) => /Monat/.test(i.unit || '') && i.price > 0;

function kStatus(s) {
  s = s || '';
  if (s === 'bereit') return { t: 'bereit', c: 't-ok' };
  if (/^bereit – /.test(s)) return { t: 'App umstellen', c: 't-progress', d: s.replace(/^bereit – /, '') };
  if (/^teilweise/.test(s)) return { t: 'teilweise', c: 't-progress', d: s.replace(/^teilweise\s*–\s*/, '') };
  if (/^bereit, sobald/.test(s)) return { t: 'teilweise', c: 't-progress', d: s.replace(/^bereit, sobald/, 'Bereit, sobald') };
  if (s === 'Dienstleistung') return { t: 'Dienstleistung', c: 't-info' };
  if (/^geplant/.test(s)) return { t: 'nicht verkaufen', c: 't-bad', d: s.replace(/^geplant\s*–\s*/, ''), off: true };
  return { t: s.length > 24 ? `${s.slice(0, 22)}…` : s, c: 't-neutral', d: s.length > 24 ? s : undefined };
}

const StatusTag = ({ status }) => { const st = kStatus(status); return <span className={`tag ${st.c}`}>{st.t}</span>; };
const Rec = () => <span className="rec"><Star size={12} strokeWidth={2.2} />Empfohlen</span>;

/* Costs: the catalogue's own_costs; hosting for the website and the
   calculator's running cost are not in it yet and are marked as estimates. */
function costsFor(item, own) {
  const sw = { l: 'Software: Hosting, Speicher, E-Mail', v: plain(own.software_per_customer_month) || '–', n: upper(own.software_per_customer_month) };
  const wb = { l: 'Website: Hosting und Domain', v: 'ca. € 3,75', n: 3.75, est: true };
  const rq = { l: 'Anfragen-Rechner: Rechenzeit, Formular', v: 'ca. € 0,50', n: 0.5, est: true };
  const once = [
    own.demo_page_build && ['Demo-Seite bauen', plain(own.demo_page_build)],
    own.letter_at && ['Brief AT', plain(own.letter_at)],
    own.letter_de && ['Brief DE', plain(own.letter_de)],
    own.sales_time && ['Verkauf', plain(own.sales_time)],
  ].filter(Boolean);
  const M = {
    explorer: { m: [{ ...sw, l: 'Hosting, Speicher, E-Mail · 1 Monat' }], note: 'Der Gratis-Monat kostet Sie die Software-Kosten eines Monats – gewollt als Einstieg. Danach Solo oder Team, die Daten bleiben.' },
    solo: { m: [sw] }, team: { m: [sw] },
    website: { m: [wb], once: [...once, ['Livegang, heute von Hand', 'ca. 1 h']] },
    solo_plus: { m: [sw, wb, rq], once: [['Einrichtung gratis (sonst € 290)', 'ca. 3 h'], ...once] },
    team_plus: { m: [sw, wb, rq], once: [['Einrichtung gratis (sonst € 290)', 'ca. 3 h'], ...once] },
    lokal: { m: [{ l: 'Ihre Zeit: ca. 2 h im Monat', v: '–', n: 0 }] },
    erreichbar: { m: [{ l: 'Nummer, SMS, KI', v: 'ca. € 18–28', n: 28, est: true }] },
    gewerk: { m: [{ l: 'kein Mehraufwand', v: '€ 0,00', n: 0 }], once: [['Gewerbeschein prüfen und freigeben', 'ca. 10 Min.']] },
  };
  return M[item.key] || null;
}

function Costs({ item, own }) {
  const C = costsFor(item, own);
  if (!C) {
    return (
      <div className="costs">
        <div className="cr h"><span>Ihr Aufwand je Auftrag</span><span>Schätzung</span></div>
        <div className="cr"><span>Zeit</span><span>{KTIME[item.key] || '–'}</span></div>
        <div className="cr sub"><span>Material- und Fremdkosten</span><span>keine</span></div>
      </div>
    );
  }
  const mc = C.m.reduce((s, r) => s + r.n, 0);
  const marg = isMonthly(item) ? item.price - mc : null;
  const est = C.m.some((r) => r.est);
  return (
    <>
      <div className="costs">
        <div className="cr h"><span>Ihre Kosten pro Monat</span><span>{est ? 'Schätzung' : 'laut Kostendaten'}</span></div>
        {C.m.map((r) => <div className="cr" key={r.l}><span>{r.l}</span><span>{r.v}</span></div>)}
        {marg != null && (
          <div className="cr m"><span>Bleibt Ihnen pro Monat</span><span>ca. {eur(marg)} · {pc(marg, item.price)}</span></div>
        )}
      </div>
      {C.once && <p className="hint" style={{ marginTop: 6 }}>Einmalig je Neukunde: {C.once.map((r) => `${r[0]} ${r[1]}`).join(' · ')}</p>}
      {est && <p className="hint" style={{ marginTop: 4 }}>Website-Hosting und Rechner: Schätzung, noch nicht in Ihren Kostendaten.</p>}
      {C.note && <p className="hint" style={{ marginTop: 4 }}>{C.note}</p>}
    </>
  );
}

function Scale({ item }) {
  const R = KRANGE[item.key];
  if (!R || item.price == null) return null;
  const x = (v) => `${(((v - R.min) / (R.max - R.min)) * 100).toFixed(1)}%`;
  const w = (a, b) => `${(((b - a) / (R.max - R.min)) * 100).toFixed(1)}%`;
  const ticks = R.lo ? [R.lo[0], R.ty[1]] : [R.ty[0], R.ty[1]];
  const me = Math.min(R.max, Math.max(R.min, item.price));
  return (
    <div className="scale" aria-hidden="true">
      <span className="ax" />
      {R.lo && <span className="bd lo" style={{ left: x(R.lo[0]), width: w(R.lo[0], R.lo[1]) }} />}
      <span className="bd ty" style={{ left: x(R.ty[0]), width: w(R.ty[0], R.ty[1]) }} />
      <span className="me" style={{ left: x(me) }}><b>Ihr Preis {eur0(item.price)}</b></span>
      {ticks.map((v) => <span key={v} className="tk" style={{ left: x(v) }}>{eur0(v)}</span>)}
    </div>
  );
}

const sel = (key, cur) => (key === cur ? 'sel' : '');
const keyAct = (fn) => (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); fn(); } };

function Cell({ v }) {
  if (v === 1) return <span className="y" aria-label="enthalten"><Check size={17} strokeWidth={2.6} /></span>;
  if (v === 'w') return <span className="w">fehlt noch</span>;
  return <span className="n" aria-label="nicht enthalten">–</span>;
}

function Ladder({ byKey, cur, pick }) {
  const its = KLAD.map((k) => byKey[k]).filter(Boolean);
  const sc = (k) => `${sel(k, cur)} ${KPLUS.includes(k) ? 'pl' : ''}`;
  const sum = (k) => KPKG[k].reduce((s, x) => s + (byKey[x]?.price || 0), 0);
  const ex = byKey.explorer;
  return (
    <div className="kscroll">
      <table className="klad" data-testid="katalog-ladder">
        <colgroup><col className="c0" />{its.map((i) => <col key={i.key} />)}</colgroup>
        <thead>
          <tr className="grp">
            <th />
            <th colSpan={3}>Einzeln buchbar</th>
            <th colSpan={2} className="pl"><Calculator size={13} />Plus · mit Anfragen-Rechner</th>
          </tr>
          <tr className="hd">
            <th className="c0h">
              {ex && (
                <button type="button" className={`kexp ${sel('explorer', cur)}`} onClick={() => pick('explorer')}
                        aria-label="Explorer bearbeiten" data-testid="katalog-explorer">
                  <b><Timer size={14} />Explorer</b>
                  <small><em>{ex.price === 0 ? '1 Monat gratis' : eur0(ex.price)}</em></small>
                  <small>alles aus „Team“ zum Testen</small>
                  <StatusTag status={ex.status} />
                </button>
              )}
              <span>Was ist drin?</span>
            </th>
            {its.map((i) => (
              <th key={i.key} className={`lc ${sc(i.key)}`} tabIndex={0} role="button" aria-pressed={i.key === cur}
                  aria-label={`${i.name} bearbeiten`} onClick={() => pick(i.key)} onKeyDown={keyAct(() => pick(i.key))}
                  data-testid={`katalog-col-${i.key}`}>
                <div className="lr">{i.recommended ? <Rec /> : '\u00a0'}</div>
                <b className="ln">{i.name}</b>
                <span className="lp"><b>{i.price == null ? 'offen' : eur0(i.price)}</b><small>pro Monat</small></span>
                <span className="lo">{KPKG[i.key] ? `einzeln ${eur0(sum(i.key))}, ohne Rechner` : KLO[i.key]}</span>
                <span className="ls"><StatusTag status={i.status} /></span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {KFEAT.map((r) => {
            const Icon = r.i;
            return (
              <tr key={r.t} className={r.calc ? 'calc' : undefined}>
                <th scope="row">
                  <div className="fw"><span className="fi"><Icon size={16} strokeWidth={1.8} /></span>
                    <span className="ft"><b>{r.t}</b><small>{r.s}</small></span></div>
                </th>
                {r.v.map((v, c) => (
                  <td key={KLAD[c]} className={sc(KLAD[c])} onClick={() => pick(KLAD[c])}><Cell v={v} /></td>
                ))}
              </tr>
            );
          })}
          <tr>
            <th scope="row">
              <div className="fw"><span className="fi"><Clock size={16} strokeWidth={1.8} /></span>
                <span className="ft"><b>Laufzeit</b><small>Website-Preis 24 Monate fest</small></span></div>
            </th>
            {its.map((i) => (
              <td key={i.key} className={`${sc(i.key)} tx`} onClick={() => pick(i.key)}>{(i.term || '–').split(', ')[0]}</td>
            ))}
          </tr>
          <tr>
            <th scope="row">
              <div className="fw"><span className="fi"><Wrench size={16} strokeWidth={1.8} /></span>
                <span className="ft"><b>Erstellung, Einrichtung</b><small>Einrichtung einzeln € 290</small></span></div>
            </th>
            {its.map((i) => (
              <td key={i.key} className={`${sc(i.key)} tx`} onClick={() => pick(i.key)}>{KSETUP[i.key]}</td>
            ))}
          </tr>
        </tbody>
      </table>
    </div>
  );
}

function Mini({ item, cur, pick }) {
  const st = kStatus(item.status);
  const unit = item.price == null ? '' : ` ${(item.unit || '').replace(/^pro Monat.*/, '/ Monat')}`;
  return (
    <div className={`kz2 ${sel(item.key, cur)} ${st.off ? 'off' : ''}`} tabIndex={0} role="button"
         aria-pressed={item.key === cur} aria-label={`${item.name} bearbeiten`}
         onClick={() => pick(item.key)} onKeyDown={keyAct(() => pick(item.key))} data-testid={`katalog-item-${item.key}`}>
      <span className="nm">{kName(item)}</span>
      <span className="pr">{item.price == null ? 'Preis offen' : eur0(item.price)}<small>{unit}</small></span>
    </div>
  );
}

/* Text fields hold the file's value until the owner changes them. */
const draftOf = (i) => ({
  price: i.price == null ? '' : nf(i.price, i.price % 1 ? 2 : 0).replace(/\./g, ''),
  term: i.term || '',
  status: i.status || '',
  offer_text: i.offer_text || KTXT[i.key] || '',
});
const isChanged = (d, i) => { const base = draftOf(i); return Object.keys(base).some((f) => d[f] !== base[f]); };
const parsePrice = (s) => {
  const t = String(s || '').trim().replace(/\s|€/g, '').replace(/\./g, '').replace(',', '.');
  if (!t) return null;
  const n = Number(t);
  return Number.isFinite(n) ? n : NaN;
};

function Editor({ item, vat, byKey, own, seen, draft, setDraft, onSave, onReset, saving }) {
  const st = kStatus(draft.status);
  const priceN = parsePrice(draft.price);
  const live = { ...item, price: Number.isNaN(priceN) ? item.price : priceN };
  const dirty = isChanged(draft, item);
  const changed = item.overridden || [];
  const sum = KPKG[item.key] ? KPKG[item.key].reduce((s, x) => s + (byKey[x]?.price || 0), 0) : 0;
  const [a, b] = KPKG[item.key] ? KPKG[item.key].map((k) => byKey[k]) : [];
  const set = (f) => (e) => setDraft({ ...draft, [f]: e.target.value });
  const off = kStatus(item.status).off;
  const [editStatus, setEditStatus] = useState(false);

  const copy = async () => {
    try { await navigator.clipboard.writeText(draft.offer_text); toast.success('Text kopiert.'); }
    catch { toast.error('Kopieren ging nicht – bitte den Text markieren.'); }
  };

  return (
    <aside className="ked" aria-label="Paket bearbeiten" data-testid="katalog-editor">
      <div className="eh">
        <div className="k">
          <span>{GSHORT[item.gkey] || 'Paket'} · Paket bearbeiten</span>
          <span className="kek"><span className={`tag ${st.c}`}>{st.t}</span></span>
        </div>
        <h3>{item.name}{item.recommended && <Rec />}</h3>
        {KONE[item.key] && <p className="kone">{KONE[item.key]}</p>}
      </div>
      <div className="eb">
        <div className="f3">
          <div className="fld">
            <label htmlFor="okat-price">Preis (netto){changed.includes('price') && <span className="chg">geändert</span>}</label>
            <div className="input">
              <input id="okat-price" inputMode="decimal" value={draft.price} onChange={set('price')} placeholder="offen"
                     data-testid="katalog-price" />
              <span className="unit">€</span>
            </div>
            <span className="hint">
              {Number.isNaN(priceN) ? 'Bitte eine Zahl eingeben'
                : priceN !== (item.default?.price ?? null)
                  ? `Vorschlag ${item.default?.price == null ? 'offen' : eur0(item.default.price)}`
                  : `${(item.unit || 'Einheit').replace(/ und Betrieb$/, '')} · Vorschlag`}
            </span>
          </div>
          <div className="fld">
            <label htmlFor="okat-term">Laufzeit{changed.includes('term') && <span className="chg">geändert</span>}</label>
            <div className="input">
              <input id="okat-term" list="okat-terms" value={draft.term} onChange={set('term')} placeholder="ohne Bindung"
                     data-testid="katalog-term" />
            </div>
            <datalist id="okat-terms">{TERMS.map((x) => <option key={x} value={x} />)}</datalist>
            <span className="hint">{item.setup_note || vat}</span>
          </div>
        </div>

        <div className={`rule ${st.d ? 'warn' : 'ok'}`}>
          {st.d ? <AlertTriangle size={15} /> : <Check size={15} />}
          <span className="grow"><b>Stand heute:</b> {st.d || st.t}
            {changed.includes('status') && <span className="chg">geändert</span>}</span>
          {!editStatus && (
            <button type="button" className="btn quiet" onClick={() => setEditStatus(true)} data-testid="katalog-status-edit">ändern</button>
          )}
        </div>
        {editStatus && (
          <div className="fld">
            <label htmlFor="okat-status">Stand, wie es heute in der App ist</label>
            <textarea id="okat-status" className="txtbox st" value={draft.status} onChange={set('status')} rows={2}
                      data-testid="katalog-status" />
            <span className="hint">Beginnt mit „bereit“, „teilweise – …“, „Dienstleistung“ oder „geplant – …“.</span>
          </div>
        )}

        {KPKG[item.key] && a && b && (
          <div className="fld"><span className="lb">Zusammengesetzt aus</span>
            <div className="costs">
              <div className="cr"><span><Monitor size={14} />Software „{a.name}“</span><span>{eur0(a.price)}</span></div>
              <div className="cr"><span><Globe size={14} />Website</span><span>{eur0(b.price)}</span></div>
              <div className="cr sub"><span>Einzeln, ohne Rechner</span><span>{eur0(sum)}</span></div>
              <div className="cr rq"><span><Calculator size={14} />Anfragen-Rechner, Einrichtung gratis</span>
                <span>{live.price - sum >= 0 ? '+ ' : '− '}{eur0(Math.abs(live.price - sum))}</span></div>
              <div className="cr tot"><span>{item.name}</span><span>{eur0(live.price)}</span></div>
            </div>
          </div>
        )}

        <div className="fld"><span className="lb">Kosten und Marge</span><Costs item={live} own={own} /></div>

        <div className="fld"><span className="lb">Leistungen</span>
          <ul className="kincl">
            {(item.includes || []).length
              ? item.includes.map((x) => {
                // An entry is a text or {text, status}; "geplant" entries are not sold yet
                // (the plan page leaves them out), so they are marked here.
                const text = typeof x === 'string' ? x : x?.text || '';
                const planned = typeof x === 'object' && /^\s*geplant/i.test(x?.status || '');
                return (
                  <li key={text} className={planned ? 'planned' : undefined} title={planned ? x.status : undefined}>
                    <Check size={15} /><span>{text}{planned && <em className="kplan"> · geplant</em>}</span>
                  </li>
                );
              })
              : <li><span>Noch keine Leistungen festgelegt.</span></li>}
          </ul>
        </div>
        {item.excludes && (
          <div className="fld"><span className="lb">Nicht enthalten</span>
            <ul className="kincl no">{item.excludes.map((x) => {
              const text = typeof x === 'string' ? x : x?.text || '';
              return <li key={text}><X size={15} /><span>{text}</span></li>;
            })}</ul>
          </div>
        )}
        {item.caveat && <div className="rule warn"><AlertTriangle size={15} /><span>{item.caveat}</span></div>}

        <div className="fld">
          <label htmlFor="okat-text">Text für Angebot, Brief und E-Mail{changed.includes('offer_text') && <span className="chg">geändert</span>}</label>
          <textarea id="okat-text" className="txtbox" value={draft.offer_text} onChange={set('offer_text')} rows={6}
                    placeholder="Noch kein Text." data-testid="katalog-text" />
          <span className="hint">{'{{…}}'} wird beim Versand ersetzt, z. B. durch den Preis.</span>
        </div>

        {item.anchor && (
          <details className="kanc">
            <summary><Tag size={13} /><span><b>Marktanker</b> · {item.anchor}</span></summary>
            <Scale item={live} />
            <p className="cap">Marktrecherche Stand {seen} · Mitbewerberpreise ohne Gewähr</p>
          </details>
        )}
      </div>
      <div className="ef">
        {off && <div className="rule bad"><Ban size={15} /><span>In Vorbereitung – nicht verkaufen.</span></div>}
        <button type="button" className="btn primary" onClick={onSave} disabled={!dirty || saving || Number.isNaN(priceN)}
                data-testid="katalog-save">
          <Save size={16} />{saving ? 'Speichert …' : 'Speichern'}
        </button>
        <div className="row">
          <button type="button" className="btn secondary" onClick={copy} disabled={!draft.offer_text}><Copy size={16} />Text kopieren</button>
          <button type="button" className="btn secondary" onClick={onReset} disabled={saving || (!changed.length && !dirty)}
                  data-testid="katalog-reset">
            <RotateCcw size={16} />Vorschlag
          </button>
        </div>
      </div>
    </aside>
  );
}

export default function OwnerCatalogPage() {
  const [cat, setCat] = useState(null);
  // A Kleinunternehmer charges no VAT; the flag is the business profile's.
  const vat = cat?.small_business ? 'ohne USt (Kleinunternehmer)' : 'netto zzgl. USt';
  const [error, setError] = useState(null);
  const [cur, setCur] = useState('team_plus');
  const [drafts, setDrafts] = useState({});
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try { const { data } = await api.get('/api/owner/catalog'); setCat(data); }
    catch (e) { setError(e); }
  }, []);
  useEffect(() => { load(); }, [load]);

  const items = useMemo(() => (cat?.groups || []).flatMap((g) => g.items.map((i) => ({ ...i, gkey: g.key }))), [cat]);
  const byKey = useMemo(() => Object.fromEntries(items.map((i) => [i.key, i])), [items]);
  const item = byKey[cur];
  const draft = item ? (drafts[cur] || draftOf(item)) : null;
  const setDraft = (d) => setDrafts((all) => ({ ...all, [cur]: d }));

  const put = async (body, msg) => {
    setSaving(true);
    try {
      const { data } = await api.put(`/api/owner/catalog/items/${cur}`, body);
      const next = data.item;
      setCat((c) => ({
        ...c,
        groups: c.groups.map((g) => ({ ...g, items: g.items.map((i) => (i.key === next.key ? next : i)) })),
      }));
      setDrafts((all) => { const { [cur]: _drop, ...rest } = all; return rest; });
      toast.success(msg);
    } catch (e) {
      toast.error(formatError(e));
    } finally { setSaving(false); }
  };

  const save = () => {
    const d = item.default || {};
    const price = parsePrice(draft.price);
    const term = draft.term.trim();
    const status = draft.status.trim();
    const text = draft.offer_text.trim();
    put({
      price: price === null || price === d.price ? null : price,
      term: !term || term === d.term ? null : term,
      status: !status || status === d.status ? null : status,
      offer_text: !text || text === (KTXT[cur] || '') ? null : text,
    }, 'Gespeichert. Der Katalog bleibt ein Vorschlag, bis Sie ihn freigeben.');
  };
  const reset = () => put({ price: null, term: null, status: null, offer_text: null }, 'Auf den Vorschlag zurückgesetzt.');

  useUnsavedGuard(items.some((i) => drafts[i.key] && isChanged(drafts[i.key], i)));
  const box = useRef(null);
  const pick = (k) => {
    setCur(k);
    // One column: the editor is far below the list.
    if (window.matchMedia('(max-width: 1279px)').matches) {
      setTimeout(() => box.current?.querySelector('.ked')?.scrollIntoView({ block: 'start', behavior: 'smooth' }), 60);
    }
  };
  const add = [...ADD, ...((cat?.groups || []).find((g) => g.key === 'zusatz')?.items || []).map((i) => i.key)]
    .map((k) => byKey[k]).filter(Boolean);
  const planned = (cat?.groups || []).find((g) => g.key === 'geplant')?.items.map((i) => byKey[i.key]) || [];

  return (
    <div className="okat" data-testid="owner-catalog">
      <div className="page-h">
        <div>
          <p className="meta">Was Sie an Handwerksbetriebe verkaufen · {vat} · <span className="smp-tag">Vorschlag – von Ihnen freizugeben</span></p>
          <h1>Mein Katalog</h1>
        </div>
      </div>

      <div className="vstrip" aria-label="Kennzahlen">
        {['Aktive Kunden', 'Mit Anfragen-Rechner', 'Ø Umsatz je Kunde', 'Monatlich wiederkehrend'].map((l) => (
          <div className="vs" key={l}><span className="l">{l}</span><span className="v"><b>–</b><span>noch keine Daten</span></span></div>
        ))}
      </div>

      {error && (
        <LoadError error={error} onRetry={load} className="max-w-xl mb-4" />
      )}
      {!cat && !error && <div className="loadbox">Katalog wird geladen …</div>}

      {cat && item && (
        <div className="ka" ref={box}>
          <div className="kmain">
            <section className="kcard">
              <header className="kch"><div><b>Pakete</b>
                <small>Website, Solo und Team einzeln – oder als Plus mit Anfragen-Rechner. Antippen zum Bearbeiten.</small></div></header>
              <Ladder byKey={byKey} cur={cur} pick={pick} />
            </section>
            <div className="kadd">
              <section className="kcard">
                <header className="kch sm"><div><b>Dazu buchbar</b><small>zu jedem Paket</small></div></header>
                {add.map((i) => <Mini key={i.key} item={i} cur={cur} pick={pick} />)}
              </section>
              <section className="kcard">
                <header className="kch sm"><div><b>In Vorbereitung</b><small>nur für Sie – nicht im Brief, nicht im Angebot</small></div></header>
                {planned.map((i) => <Mini key={i.key} item={i} cur={cur} pick={pick} />)}
                <p className="cap kpad">Kundenzahlen und Umsätze erscheinen, sobald die Abrechnung angebunden ist. Marktanker im Editor unter „Marktanker“.</p>
              </section>
            </div>
          </div>
          <Editor key={cur} item={item} vat={vat} byKey={byKey} own={cat.own_costs || {}} seen={cat.seen}
                  draft={draft} setDraft={setDraft} onSave={save} onReset={reset} saving={saving} />
        </div>
      )}
    </div>
  );
}
