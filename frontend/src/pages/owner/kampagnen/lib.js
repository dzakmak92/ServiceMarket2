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
  optin_pending: 'Einwilligung noch nicht bestätigt: der Betrieb hat den Link an diese Adresse noch nicht geklickt (Double-Opt-in)',
  optin_pending_invite: 'Einwilligung noch nicht über den Bestätigungslink bestätigt – Link kopieren und selbst weitergeben',
  optin_recent: 'Der Bestätigungslink ging erst vor Kurzem raus – bitte etwas später erneut senden',
  confirmed: 'Die Einwilligung ist schon bestätigt',
  no_campaign_sender: 'Kein eigener Kampagnen-Absender eingerichtet (CAMPAIGN_MAIL_FROM) – E-Mail-Versand für Kampagnen nicht möglich',
  no_sender: 'Kein eigener Kampagnen-Absender eingerichtet (CAMPAIGN_MAIL_FROM)',
  no_mailer: 'Auf diesem Server ist kein Mail-Versand eingerichtet',
  email_unclear: 'Versand unklar: der Mail-Dienst hat nicht bestätigt, ob die E-Mail rausging',
  letter_returned: 'Brief kam zurück – keine Post mehr, bis die Adresse im Prospector korrigiert ist',
  no_consent_address_invite: 'Keine E-Mail-Adresse mit Einwilligung – Link kopieren und selbst weitergeben',
  mail_off: 'Der Mail-Versand ist nicht eingerichtet – Link kopieren und selbst weitergeben',
  email_off_invite: 'E-Mail-Versand für Kampagnen ist ausgeschaltet – Link kopieren und selbst weitergeben',
  not_sendable: 'An diese Adresse darf gerade keine E-Mail gehen (Widerspruch, Einwilligung für eine andere Adresse oder Sperrliste)',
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
   gave its consent for and confirmed through the link sent there (backend
   cmp.email_to); with no such address, an unconfirmed consent, or no mail
   service, the reason is shown and the link can be copied instead. */
export function inviteSendBlock(r, mailOk, emailOn = true) {
  if (!canInvite(r)) return 'not_allowed';
  if (!(r.consent_email_at && r.email_consent_address)) return 'no_consent_address_invite';
  if (!r.email_optin_confirmed_at) return 'optin_pending_invite';
  if (!emailOn) return 'email_off_invite';
  if (!mailOk) return 'mail_off';
  return null;
}

/* An invite link is open (made and not yet used or expired). Only its hash
   is stored, so it cannot be shown again: a new link replaces it, and the
   business's link (for example from the e-mail) stops working. */
export const inviteOpen = (r, now = new Date()) => !!r?.invite_expires_at && new Date(r.invite_expires_at) > now;

/* The question before an open invite is replaced, with its end date. */
export const replaceQuestion = (until) => `Eine Einladung ist noch offen bis ${fmtDate(until)}. `
  + 'Ein neuer Link ersetzt sie: der Link, den der Betrieb schon hat (zum Beispiel aus der E-Mail), funktioniert danach nicht mehr. Trotzdem fortfahren?';

/* The server refused because an invite is open (409 invite_open): its end
   date, else null. */
export function openInviteUntil(e) {
  const det = e?.response?.data?.detail;
  return e?.response?.status === 409 && det && typeof det === 'object' && det.code === 'invite_open'
    ? (det.expires_at || true) : null;
}

/* A letter to this business came back: every later letter and postcard
   stops, in every campaign, until the address is corrected. */
export const returned = (r) => !!r?.letter_returned_at;

/* "1 Betrieb" / "3 Betriebe" */
export const pl = (n, one, many) => `${n ?? 0} ${Number(n) === 1 ? one : many}`;

/* The double opt-in of an e-mail consent (migration 105), from the
   business's consent fields and its newest opt-in record: confirmed,
   pending (link sent, until when), expired, unsent (recorded, no link
   yet, e.g. while campaign e-mail is off), or none. */
export function optinState(r, o, now = new Date()) {
  if (!r?.consent_email_at || !r?.email_consent_address) return { code: 'none', text: '' };
  if (r.email_optin_confirmed_at) return { code: 'confirmed', text: `bestätigt am ${fmtDate(r.email_optin_confirmed_at)}` };
  if (o && !o.confirmed_at && !o.superseded_at && o.mail_sent_at) {
    if (o.expires_at && new Date(o.expires_at) <= now) return { code: 'expired', text: 'Bestätigungslink abgelaufen – neuen senden' };
    return { code: 'pending', text: `Bestätigungslink gesendet am ${fmtDate(o.mail_sent_at)}${o.expires_at ? `, gültig bis ${fmtDateTime(o.expires_at)}` : ''}` };
  }
  if (o && !o.confirmed_at && !o.superseded_at && o.mail_status === 'not_sendable') {
    return { code: 'blocked', text: 'noch nicht bestätigt – Adresse gesperrt, kein Bestätigungslink' };
  }
  return { code: 'unsent', text: 'noch nicht bestätigt – der Bestätigungslink geht beim nächsten „E-Mails jetzt senden“ raus, sobald der E-Mail-Versand an ist' };
}

/* What a bulk queue of preview builds costs, in words, from the server's
   figures only (outreach.build_cost): never a price of its own. */
export function buildCostText(cost) {
  if (!cost || !cost.n) return 'Keine Vorschau zu bauen.';
  if (!cost.paid) return `${cost.n} Vorschau${cost.n === 1 ? '' : 'en'} – Kosten werden hier nicht erfasst (Bau im Chat).`;
  const usd = (v) => `${Number(v).toFixed(2).replace('.', ',')} USD`;
  const parts = [];
  if (cost.max_usd != null) parts.push(`höchstens ${usd(cost.max_usd)} (Budget je Build ${usd(cost.per_build_usd)})`);
  if (cost.expected_usd != null) parts.push(`erwartet etwa ${usd(cost.expected_usd)} (Schnitt aus ${cost.finished} fertigen Builds)`);
  if (cost.left_usd != null) parts.push(`Monatsbudget frei: ${usd(cost.left_usd)} von ${usd(cost.monthly_usd)} – reicht für ${cost.fit} sofort`);
  return `${cost.n} Vorschau${cost.n === 1 ? '' : 'en'}: ${parts.join('; ')}.`;
}
