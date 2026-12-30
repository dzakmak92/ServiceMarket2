/* Kampagnen: labels and small helpers shared by the screens.

   The owner's campaign screens and the public preview page are in German
   only: the owner works in German and every business written to is in
   Austria or Germany (like Mein Katalog). The reason codes come from
   backend services/campaigns.decide() and prospector_routes.channels(). */

export const API = '/api/campaigns';

export const STATUS = {
  draft: ['Entwurf', 't-neutral'],
  scheduled: ['geplant', 't-info'],
  running: ['läuft', 't-progress'],
  paused: ['pausiert', 't-neutral'],
  done: ['abgeschlossen', 't-ok'],
};

export const CHANNEL = {
  letter: { l: 'Brief', s: 'Sie drucken und versenden' },
  postcard: { l: 'Postkarte', s: 'Sie drucken und versenden' },
  email: { l: 'E-Mail', s: 'automatisch' },
  call: { l: 'Anruf', s: 'Sie rufen an' },
};

export const AUDIENCE = {
  all: ['alle', 'alle Empfänger'],
  no_visit: ['ohne Besuch', 'alle, die die Vorschau noch nicht geöffnet haben'],
  no_reply: ['ohne Antwort', 'alle ohne Antwort, Rückruf oder Ergebnis'],
};

export const STATE = {
  active: ['offen', 't-neutral'],
  callback: ['Rückruf offen', 't-progress'],
  termin: ['Termin', 't-progress'],
  customer: ['Kunde', 't-ok'],
  no_interest: ['kein Interesse', 't-neutral'],
  unreachable: ['nicht erreichbar', 't-neutral'],
  removed: ['entfernt', 't-neutral'],
  ended: ['beendet', 't-neutral'],
};

export const END_OPTIONS = [
  ['termin', 'Termin vereinbart'],
  ['customer', 'Kunde geworden'],
  ['no_interest', 'Kein Interesse'],
];

/* Why a step does not go to a business (decide() reason codes). */
export const REASON = {
  done: 'erledigt',
  objected: 'Widerspruch – wird nie kontaktiert',
  step_off: 'Schritt ausgeschaltet',
  no_address: 'keine vollständige Postanschrift',
  no_email: 'keine E-Mail-Adresse',
  no_phone: 'keine Telefonnummer',
  at_email: 'Österreich: E-Mail nur mit Einwilligung (§ 174 TKG)',
  de_email: 'Deutschland: E-Mail nur mit ausdrücklicher Einwilligung (§ 7 UWG)',
  at_phone: 'Österreich: Werbeanruf nur mit Einwilligung (§ 174 TKG)',
  de_phone_consent: 'Deutschland: Werbeanruf nur mit Einwilligung (Ihre Regel – mutmaßliche Einwilligung ist ausgeschaltet)',
  de_phone: 'Deutschland: mutmaßliche Einwilligung – nur mit konkretem Anlass, der protokolliert wird (§ 7 UWG)',
  email_off: 'E-Mail-Versand für Kampagnen ist ausgeschaltet',
  no_consent_address: 'keine E-Mail-Adresse, für die eine Einwilligung vorliegt',
  email_unclear: 'Versand unklar: der Mail-Dienst hat nicht bestätigt, ob die E-Mail rausging',
  letter_returned: 'Brief kam zurück – keine Post mehr, bis die Adresse im Prospector korrigiert ist',
  no_consent_address_invite: 'Keine E-Mail-Adresse mit Einwilligung – Link kopieren und selbst weitergeben',
  mail_off: 'Der Mail-Versand ist nicht eingerichtet – Link kopieren und selbst weitergeben',
  visited: 'hat die Vorschau schon geöffnet',
  answered: 'hat schon geantwortet',
  not_yet: 'noch nicht dran',
  no_demo: 'wartet auf die Vorschau-Seite',
  due: 'jetzt fällig',
  termin: 'beendet: Termin',
  customer: 'beendet: Kunde',
  no_interest: 'beendet: kein Interesse',
  removed: 'aus der Kampagne entfernt',
  ended: 'beendet',
};

export const HINT = {
  no_address: 'Postanschrift fehlt – kein Brief möglich',
  no_demo: 'Vorschau-Seite fehlt – der Brief wartet, bis sie da ist',
  no_owner: 'Inhaber unbekannt – Anrede „Sehr geehrte Damen und Herren“',
  objected: 'Widerspruch – wird nie kontaktiert',
  letter_returned: 'Brief kam zurück – Briefe und Postkarten gestoppt, bis die Adresse korrigiert ist',
};

export const PROBLEM = {
  no_recipients: 'Noch keine Empfänger.',
  all_blocked: 'Alle Empfänger sind gesperrt.',
  no_steps: 'Kein Schritt eingeschaltet.',
  step_without_text: 'Ein Schritt hat keine Vorlage.',
  no_sender: 'Absender fehlt (Name und Postanschrift für den Brief).',
  no_start: 'Startdatum fehlt.',
};

const TZ = 'Europe/Vienna';
const d = (v) => (v ? new Date(v) : null);

export function fmtDate(v, opts = {}) {
  const x = typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v) ? new Date(v + 'T12:00:00Z') : d(v);
  if (!x || Number.isNaN(+x)) return '–';
  return x.toLocaleDateString('de-AT', { day: '2-digit', month: '2-digit', year: 'numeric', timeZone: TZ, ...opts });
}

export function fmtDay(v) {
  const x = typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v) ? new Date(v + 'T12:00:00Z') : d(v);
  if (!x || Number.isNaN(+x)) return '–';
  return x.toLocaleDateString('de-AT', { weekday: 'short', day: '2-digit', month: '2-digit', timeZone: TZ });
}

export function fmtTime(v) {
  const x = d(v);
  if (!x || Number.isNaN(+x)) return '';
  return x.toLocaleTimeString('de-AT', { hour: '2-digit', minute: '2-digit', timeZone: TZ });
}

export function fmtDateTime(v) {
  const x = d(v);
  if (!x || Number.isNaN(+x)) return '–';
  return `${fmtDate(x)}, ${fmtTime(x)}`;
}

/* "Mo 23.11., 09:12" for today-ish feeds */
export function fmtWhen(v) {
  const x = d(v);
  if (!x || Number.isNaN(+x)) return '';
  const today = new Date().toLocaleDateString('de-AT', { timeZone: TZ });
  const same = x.toLocaleDateString('de-AT', { timeZone: TZ }) === today;
  return same ? `heute ${fmtTime(x)}` : `${fmtDate(x, { year: undefined })} ${fmtTime(x)}`;
}

export const pct = (v) => (v == null ? '–' : `${String(v).replace('.', ',')} %`);
export const nf = (v) => (v == null ? '–' : Number(v).toLocaleString('de-AT'));

/* Local date + time inputs <-> ISO with the Vienna offset the browser knows. */
export function toLocalInput(v) {
  const x = d(v) || new Date();
  const p = (n) => String(n).padStart(2, '0');
  return `${x.getFullYear()}-${p(x.getMonth() + 1)}-${p(x.getDate())}T${p(x.getHours())}:${p(x.getMinutes())}`;
}

export function fromLocalInput(s) {
  if (!s) return null;
  const x = new Date(s);
  return Number.isNaN(+x) ? null : x.toISOString();
}

/* The next working day at 08:30, the default start. */
export function nextStart() {
  const x = new Date();
  x.setDate(x.getDate() + 1);
  while (x.getDay() === 0 || x.getDay() === 6) x.setDate(x.getDate() + 1);
  x.setHours(8, 30, 0, 0);
  return x;
}

export function errText(e) {
  const det = e?.response?.data?.detail;
  if (det && typeof det === 'object') {
    if (det.problems) return det.problems.map((p) => PROBLEM[p] || p).join(' ');
    if (det.code && REASON[det.code]) return REASON[det.code];
    return det.detail || JSON.stringify(det);
  }
  return det || e?.message || 'Fehler';
}

/* Which channels this business can get, from channels() + its data. */
export function reach(r) {
  const postal = !!((r.street || r.address) && r.postal_code && r.city);
  return {
    letter: r.rules?.letter?.allowed && postal,
    email: r.rules?.email?.allowed && !!r.email_consent_address,
    phone: (r.rules?.phone?.allowed || r.state === 'callback') && !!r.phone,
  };
}

export const consentTxt = (at) => (at ? `ja, seit ${fmtDate(at)}` : 'nicht erteilt');

/* A call that rests on presumed consent (German business, owner's setting
   on, no call-back request): it needs its concrete reason in the note. */
export const presumedCall = (r) => !!(r?.rules?.phone?.presumed && r.state !== 'callback');

/* "Einladung erstellen" in the campaign file: for a business that showed
   interest (call-back, appointment) or became a customer, has no account
   yet and did not object. */
export function canInvite(r) {
  if (!r || r.do_not_contact || r.user_id) return false;
  return ['callback', 'termin', 'customer'].includes(r.state) || !!r.termin_at;
}

/* "Einladung senden" goes by e-mail, and only to the address the business
   gave its consent for (backend cmp.email_to); with no such address, or no
   mail service, the reason is shown and the link can be copied instead. */
export function inviteSendBlock(r, mailOk) {
  if (!canInvite(r)) return 'not_allowed';
  if (!(r.consent_email_at && r.email_consent_address)) return 'no_consent_address_invite';
  if (!mailOk) return 'mail_off';
  return null;
}

/* A letter to this business came back: every later letter and postcard
   stops, in every campaign, until the address is corrected. */
export const returned = (r) => !!r?.letter_returned_at;

/* "1 Betrieb" / "3 Betriebe" */
export const pl = (n, one, many) => `${n ?? 0} ${Number(n) === 1 ? one : many}`;
