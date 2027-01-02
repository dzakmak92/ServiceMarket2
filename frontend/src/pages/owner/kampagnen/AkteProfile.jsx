import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import {
  AlertTriangle, CalendarDays, Check, ChevronLeft, ChevronRight, Copy, ExternalLink, Flag, Mail, MailX, MessageSquare, Phone, Star,
  UserCheck, UserPlus, X,
} from 'lucide-react';
import api from '../../../api/client';
import {
  API, CHANNEL, HINT, REASON, STATE, canInvite, consentTxt, errText, fmtDate, fmtDateTime, fromLocalInput, inviteOpen, inviteSendBlock,
  openInviteUntil, optinState, presumedCall, replaceQuestion, returned, toLocalInput,
} from './lib';
import { Cancel, Field, Modal, Seg, Tag } from './parts';
import useBusy from '../../../hooks/useBusy';
import useUnsavedGuard from '../../../hooks/useUnsavedGuard';

/* The right column of the campaign file: the selected business, what may be
   done with it (from the Prospector's contact rules), each step for it, and
   the actions the owner logs (call, answer, appointment, outcome). */

export function recTag(r, draft) {
  if (r.do_not_contact) return <Tag l="gesperrt" c="t-bad" />;
  if (draft) return r.ready.state === 'ready' ? <Tag l="bereit" c="t-ok" /> : <Tag l="Hinweis" c="t-progress" />;
  const s = STATE[r.state] || STATE.active;
  return <Tag l={r.state === 'termin' && r.termin_at ? `Termin ${fmtDate(r.termin_at, { year: undefined })}` : s[0]} c={s[1]} />;
}

const scoreCls = (s) => (s == null ? 'bad' : s < 40 ? 'bad' : s < 60 ? 'warn' : 'ok');

export default function AkteProfile({ d, rec: r, list, onStep, onChanged, site }) {
  const c = d.campaign;
  const draft = c.status === 'draft';
  /* Rücklauf zurücknehmen: entered by mistake (wrong business), taken back
     without touching the address; logged on the business's timeline. */
  const [undoing, setUndoing] = useState(false);
  const undoReturned = async () => {
    if (!window.confirm(`Rücklauf für ${r.name} zurücknehmen? Briefe und Postkarten gehen danach wieder an dieselbe Adresse.`)) return;
    setUndoing(true);
    try {
      await api.delete(`/api/prospector/${r.prospect_id}/letter-returned`);
      toast.success('Rücklauf zurückgenommen');
      onChanged();
    } catch (e) { toast.error(errText(e)); } finally { setUndoing(false); }
  };
  const closed = c.status === 'done';
  /* Double opt-in (migration 105): send the confirmation link (again) to
     the consented address; only while campaign e-mail may go out. */
  const optin = optinState(r, r.optin);
  const [sendingOptin, setSendingOptin] = useState(false);
  const sendOptin = async () => {
    if (!window.confirm(`Bestätigungslink an ${r.email_consent_address} senden? Ein früherer Link funktioniert danach nicht mehr.`)) return;
    setSendingOptin(true);
    try {
      const { data } = await api.post(`/api/outreach/prospects/${r.prospect_id}/optin-mail`);
      if (data.ok) toast.success(`Bestätigungslink an ${data.to} gesendet`);
      else toast.warning('Versand des Bestätigungslinks unklar oder fehlgeschlagen – bitte später erneut versuchen');
      onChanged();
    } catch (e) { toast.error(errText(e)); } finally { setSendingOptin(false); }
  };
  const [reviewing, setReviewing] = useState(false);
  const reviewed = async () => {
    if (!window.confirm('Als geprüft markieren? Die Sperre für Werbung bleibt, die Kundendaten bleiben.')) return;
    setReviewing(true);
    try {
      await api.post(`/api/outreach/prospects/${r.prospect_id}/objection-review`);
      toast.success('Als geprüft markiert');
      onChanged();
    } catch (e) { toast.error(errText(e)); } finally { setReviewing(false); }
  };
  const [act, setAct] = useState(null);
  const [owner, setOwner] = useState(null);
  const idx = list.findIndex((x) => x.id === r.id);
  const url = `${site}/v/${r.code}`;
  const [busy, once] = useBusy();
  useUnsavedGuard(owner !== null && owner !== (r.owner_name || ''));
  const saveOwner = () => once(async () => {
    try {
      await api.patch(`/api/prospector/${r.prospect_id}`, { owner_name: owner.trim() || null });
      toast.success('Inhaber gespeichert');
      setOwner(null);
      onChanged();
    } catch (e) { toast.error(errText(e)); }
  });
  const remove = () => once(async () => {
    if (!window.confirm(`${r.name} aus der Kampagne entfernen?`)) return;
    try { await api.delete(`${API}/${c.id}/recipients/${r.id}`); toast.success('Entfernt'); onChanged(); } catch (e) { toast.error(errText(e)); }
  });
  const phoneOk = r.rules.phone.allowed || r.state === 'callback';
  const steps = d.steps;
  return (
    <>
      <section className="akbox akp" data-testid="akte-profile">
        <div className="akp-h">
          <div className="tg">{recTag(r, draft)}
            {r.consent_phone_at || r.consent_email_at ? <Tag l="Einwilligung: ja" c="t-ok" /> : null}
            {list.length > 1 && (
              <span className="rsw">
                <button type="button" onClick={() => onStep(-1)} aria-label="Vorheriger Betrieb"><ChevronLeft className="i s16" /></button>
                <span>{idx + 1} von {list.length}</span>
                <button type="button" onClick={() => onStep(1)} aria-label="Nächster Betrieb"><ChevronRight className="i s16" /></button>
              </span>
            )}
          </div>
          <h3>{r.name}</h3>
          <p className="meta">
            {r.owner_name || <span className="wtx">Inhaber unbekannt</span>}{r.legal_form ? ` · ${r.legal_form}` : ''} · {r.city || '–'}
            {!r.do_not_contact && (owner === null
              ? <> · <button type="button" className="btn quiet sm" style={{ height: 22, padding: '0 4px' }} onClick={() => setOwner(r.owner_name || '')}>ändern</button></>
              : null)}
          </p>
          {owner !== null && (
            <div className="okacts" style={{ marginTop: 6 }}>
              <input className="okin" style={{ flex: 1, minHeight: 32 }} value={owner} onChange={(e) => setOwner(e.target.value)} maxLength={120}
                placeholder="Vor- und Nachname, für die Anrede" aria-label="Inhaber" onKeyDown={(e) => { if (e.key === 'Enter') saveOwner(); }} />
              <button type="button" className="btn primary sm" disabled={busy} onClick={saveOwner}>Speichern</button>
              <button type="button" className="btn secondary sm" onClick={() => setOwner(null)}>Abbrechen</button>
            </div>
          )}
          {!r.do_not_contact && !closed && (
            <div className="akp-a">
              <button className="btn secondary" type="button" disabled={draft || !r.phone || !phoneOk}
                title={draft ? 'Ab dem Start' : !r.phone ? 'Keine Telefonnummer' : !phoneOk ? REASON[r.rules.phone.code] : ''}
                onClick={() => setAct('call')} data-testid="act-call"><Phone className="i s16" />Anruf eintragen</button>
              <button className="btn secondary" type="button" disabled={draft} onClick={() => setAct('reply')} data-testid="act-reply">
                <MessageSquare className="i s16" />Antwort / Notiz</button>
              <button className="btn secondary" type="button" disabled={draft} onClick={() => setAct('termin')} data-testid="act-termin">
                <CalendarDays className="i s16" />Termin</button>
              <button className="btn secondary" type="button" disabled={draft} onClick={() => setAct('outcome')} data-testid="act-outcome">
                <Flag className="i s16" />Ergebnis</button>
              <button className="btn secondary" type="button" disabled={draft || returned(r)} onClick={() => setAct('returned')}
                title={returned(r) ? 'Rücklauf ist schon eingetragen' : 'Brief oder Postkarte kam zurück'} data-testid="act-returned">
                <MailX className="i s16" />Rücklauf</button>
            </div>
          )}
        </div>
        {r.do_not_contact && <div className="okbad" style={{ margin: '0 16px 12px' }}><AlertTriangle className="i s16" /><span>{HINT.objected}
          {r.objection_erase_after && <><br />Die Daten werden am {fmtDate(r.objection_erase_after)} gelöscht.</>}</span></div>}
        {r.objection_review_at && (
          <div className="okwarn" style={{ margin: '0 16px 12px' }} data-testid="akte-objection-review"><AlertTriangle className="i s16" />
            <span><b>Widerspruch prüfen</b> · {fmtDateTime(r.objection_review_at)}<br />{r.objection_review_note}<br />
              <Link to={`/prospector?p=${r.prospect_id}`}>Im Prospector öffnen</Link>
              {' · '}<button type="button" className="btn quiet sm" style={{ height: 22, padding: '0 6px' }} onClick={reviewed} disabled={reviewing}
                data-testid="act-objection-reviewed">Geprüft</button></span></div>
        )}
        {!r.do_not_contact && returned(r) && (
          <div className="okwarn" style={{ margin: '0 16px 12px' }} data-testid="akte-returned"><MailX className="i s16" />
            <span><b>Rücklauf</b> · {fmtDateTime(r.letter_returned_at)}{r.letter_returned_note ? <><br />{r.letter_returned_note}</> : null}<br />
              Weitere Briefe und Postkarten an diesen Betrieb sind gestoppt – in dieser und jeder anderen Kampagne –, bis die Adresse
              (Straße, PLZ, Ort oder Land) korrigiert ist.{' '}
              <Link to={`/prospector?p=${r.prospect_id}`}>Adresse im Prospector korrigieren</Link>
              {' · '}<button type="button" className="btn quiet sm" style={{ height: 22, padding: '0 6px' }} onClick={undoReturned} disabled={undoing}
                data-testid="act-returned-undo">Rücklauf zurücknehmen</button></span></div>
        )}
        {r.state === 'callback' && r.callback_note && (
          <div className="okwarn" style={{ margin: '0 16px 12px' }}><Phone className="i s16" />
            <span><b>Rückruf gewünscht</b> · {fmtDateTime(r.callback_at)}<br />{r.callback_note}</span></div>
        )}
        <dl className="akp-f">
          <dt>Telefon</dt><dd className="num">{r.phone || <span className="mut">keine bekannt</span>}</dd>
          <dt>E-Mail</dt><dd>{r.email || <span className="mut">keine bekannt</span>}</dd>
          <dt>Adresse</dt><dd>{[r.street || r.address, [r.postal_code, r.city].filter(Boolean).join(' ')].filter(Boolean).join(', ') || <span className="mut">fehlt</span>}</dd>
          <dt>Website</dt><dd>{r.website || r.web_score != null
            ? <><span className={`note ${scoreCls(r.web_score)}`}>{r.web_score != null ? `${r.web_score} / 100` : 'keine'}</span>{r.web_label && <small>{r.web_label}</small>}</>
            : <span className="note bad">keine</span>}</dd>
          {r.rating != null && <><dt>Google</dt><dd><Star className="i s16" style={{ color: '#E0A526', verticalAlign: -3 }} /> {String(r.rating).replace('.', ',')} · {r.review_count || 0} Bewertungen</dd></>}
          <dt>Quelle</dt><dd><small className="nm">{r.source || '–'}</small></dd>
          <dt>Einwilligung</dt><dd><small>E-Mail: {consentTxt(r.consent_email_at)}
            {r.consent_email_at && (r.email_consent_address
              ? <> für <b>{r.email_consent_address}</b>{r.email && r.email.toLowerCase() !== r.email_consent_address.toLowerCase() ? ' (Kampagnen-E-Mails gehen nur an diese Adresse)' : ''}</>
              : ' – ohne Adresse erfasst, daher keine Kampagnen-E-Mail')}
            {optin.code !== 'none' && (
              <span style={{ display: 'block' }} data-testid="akte-optin">
                <span className={`okdot ${optin.code === 'confirmed' ? 'ok' : 'warn'}`} /> Bestätigung: {optin.text}
                {optin.code !== 'confirmed' && !r.do_not_contact && (
                  <>{' · '}<button type="button" className="btn quiet sm" style={{ height: 22, padding: '0 6px' }}
                    onClick={sendOptin} disabled={sendingOptin || !d.email_effective}
                    title={d.email_effective ? '' : (d.email_block_reason || REASON.email_off)}
                    data-testid="act-optin-send">Bestätigungslink senden</button></>
                )}
              </span>
            )}
            <br />Telefon: {consentTxt(r.consent_phone_at)}</small></dd>
          <dt>Erlaubt</dt><dd><small>
            {['letter', 'email', 'phone'].map((k) => (
              <span key={k} style={{ display: 'block' }}>
                <span className={`okdot ${r.rules[k].allowed ? (r.rules[k].caution ? 'warn' : 'ok') : 'bad'}`} /> {k === 'letter' ? 'Brief' : k === 'email' ? 'E-Mail' : 'Anruf'}: {r.rules[k].allowed ? (r.rules[k].caution ? 'mit Vorsicht (mutmaßliche Einwilligung, § 7 UWG – nur mit konkretem Anlass, der protokolliert wird)' : 'ja') : REASON[r.rules[k].code] || r.rules[k].why}
              </span>
            ))}</small></dd>
        </dl>
        {draft && r.ready.hints.length > 0 && !r.do_not_contact && (
          <div className="akhint"><AlertTriangle className="i s16" /><span>{r.ready.hints.map((h) => HINT[h]).join(' · ')}</span></div>
        )}
        {!draft && !r.do_not_contact && r.state !== 'removed' && !closed && (
          <div className="akp-k"><button className="btn quiet sm danger-q" type="button" disabled={busy} onClick={remove}><X className="i s16" />Aus Kampagne entfernen</button></div>
        )}
        {draft && !r.do_not_contact && (
          <div className="akp-k"><button className="btn quiet sm danger-q" type="button" disabled={busy} onClick={remove} data-testid="remove-rec"><X className="i s16" />Aus Kampagne entfernen</button></div>
        )}
      </section>

      <section className="akbox">
        <div className="sl">Schritte für diesen Betrieb</div>
        <ul className="vsteps tl2">
          {steps.map((s) => {
            const x = r.steps[s.n] || r.steps[String(s.n)] || {};
            const cls = x.state === 'done' ? 'done' : x.state === 'due' ? 'now' : '';
            return (
              <li key={s.n} className={cls}><span className="d">{x.state === 'done' && <Check className="i" />}{x.state === 'unclear' && <AlertTriangle className="i" />}</span>
                <span className="n"><b>Tag {s.day_offset} · {CHANNEL[s.channel].l}</b><small>{REASON[x.reason] || x.reason || ''}</small>
                  {x.state === 'unclear' && <UnclearMail c={c} r={r} n={s.n} onChanged={onChanged} />}</span>
                <span className="w">{s.date ? fmtDate(s.date, { year: undefined }) : ''}</span></li>
            );
          })}
        </ul>
      </section>

      <section className="akbox akd">
        <div className="sl">Vorschau-Seite</div>
        {r.demo_id && r.demo_kept ? (
          <p className="meta" data-testid="akte-demo-kept">Die Vorschau-Seite bleibt für die Website-Übergabe erhalten
            (Konto oder Kunde). Ihr öffentlicher Link ist nach den 60 Tagen geschlossen; ansehen können Sie sie im Prospector.
            {r.visits ? ` ${r.visits}× geöffnet, zuletzt ${fmtDateTime(r.last_visit_at)}.` : ''}</p>
        ) : r.demo_id ? (
          <>
            <p className="meta">online bis {fmtDate(r.demo_until)} · {r.visits ? `${r.visits}× geöffnet, zuletzt ${fmtDateTime(r.last_visit_at)}` : 'noch nicht geöffnet'}</p>
            <div className="okacts" style={{ marginTop: 8 }}>
              <a className="btn secondary sm" href={url} target="_blank" rel="noreferrer"><ExternalLink className="i s16" />Ansehen</a>
              <button className="btn secondary sm" type="button" onClick={() => copyText(url)}>
                <Copy className="i s16" />Link kopieren</button>
            </div>
            <p className="cap" style={{ marginTop: 6 }}>{url} · Ihr eigener Besuch wird nicht gezählt, solange Sie angemeldet sind.</p>
          </>
        ) : (
          <p className="meta">Keine Vorschau-Seite. Briefe an diesen Betrieb warten, bis eine da ist.{' '}
            <Link to={`/prospector?p=${r.prospect_id}`}>Im Prospector hochladen</Link></p>
        )}
        <p className="cap" style={{ marginTop: 8 }}><Link to={`/prospector?p=${r.prospect_id}`}>Im Prospector öffnen</Link></p>
      </section>

      {r.user_id ? <AccountBox r={r} /> : canInvite(r) && <InviteBox key={r.id} d={d} r={r} onChanged={onChanged} />}

      {act && <ActionDialog mode={act} d={d} r={r} onClose={() => setAct(null)} onDone={() => { setAct(null); onChanged(); }} />}
    </>
  );
}

/* Copies a link and says so only when it worked. When the browser refuses
   (no clipboard API, no permission), the link field (if any) is selected
   for copying by hand. */
export async function copyText(text, fieldTestId) {
  try {
    if (!navigator.clipboard?.writeText) throw new Error('no clipboard');
    await navigator.clipboard.writeText(text);
    toast.success('Link kopiert');
  } catch {
    const el = fieldTestId && document.querySelector(`[data-testid="${fieldTestId}"]`);
    if (el) { el.focus(); el.select(); }
    toast.error(el ? 'Kopieren nicht möglich – der Link ist markiert, bitte mit Strg+C kopieren.' : `Kopieren nicht möglich. Link: ${text}`);
  }
}

/* An e-mail whose sending is unclear (the mail service did not confirm it,
   or the run stopped half way). Nothing sends it again by itself unless the
   service can rule out a second delivery; the owner decides here. */
function UnclearMail({ c, r, n, onChanged }) {
  const [busy, setBusy] = useState(false);
  const go = async (action) => {
    if (action === 'release' && !window.confirm('Die E-Mail ist nicht angekommen? Sie wird beim nächsten Lauf erneut gesendet.')) return;
    setBusy(true);
    try {
      await api.post(`${API}/${c.id}/recipients/${r.id}/email/${n}`, { action });
      toast.success(action === 'confirm' ? 'Als gesendet vermerkt' : 'Wird erneut gesendet');
      onChanged();
    } catch (e) { toast.error(errText(e)); } finally { setBusy(false); }
  };
  return (
    <span className="okacts" style={{ marginTop: 4 }} data-testid={`unclear-${n}`}>
      <button className="btn quiet sm" type="button" disabled={busy} onClick={() => go('confirm')}>Ist angekommen</button>
      <button className="btn quiet sm" type="button" disabled={busy} onClick={() => go('release')}>Erneut senden</button>
    </span>
  );
}

/* The business opened its account. Through an invite (migration 102):
   when, and the trade taken from the prospect while it waits for the admin
   (until then the business has no calculator for it). Linked by hand in the
   Prospector: only that. */
const TRADE_STATUS = { pending: 'wartet auf Ihre Bestätigung', approved: 'bestätigt', declined: 'nicht bestätigt', withdrawn: 'zurückgezogen' };

function AccountBox({ r }) {
  const h = r.handover;
  return (
    <section className="akbox akd" data-testid="akte-account">
      <div className="sl">Konto</div>
      <p className="meta"><UserCheck className="i s16" style={{ verticalAlign: -3 }} /> Konto eröffnet
        {h ? ` über die Einladung am ${fmtDate(h.linked_at)}` : r.linked_at ? ` am ${fmtDate(r.linked_at)} (im Prospector verknüpft)` : ''}.
        {h ? ' Die Vorschau-Seite bleibt für die Website-Übergabe erhalten; Herkunft und Vorbefüllung stehen in der Verwaltung beim Betrieb.' : ''}</p>
      {h && !h.onboarded && <p className="cap" style={{ marginTop: 6 }}>Der Betrieb hat das Onboarding noch nicht abgeschlossen.</p>}
      {h && h.trade_status && (
        <p className={h.trade_status === 'pending' ? 'okwarn' : 'meta'} style={{ marginTop: 8 }} data-testid="akte-account-trade">
          <span>Gewerk aus der Einladung ({h.trades.join(', ') || '–'}): <b>{TRADE_STATUS[h.trade_status] || h.trade_status}</b>
            {h.trade_status === 'pending' && <>. Bis dahin hat der Betrieb dafür keine Kalkulation.{' '}
              <a href="/admin?tab=trades">Unter Gewerke bestätigen</a></>}</span></p>
      )}
    </section>
  );
}

/* Einladung: the Prospector's invite link (sign-up pre-filled from this
   business and linked to it), for a business that showed interest. Two ways:
   "Einladung senden" e-mails it to the address the business gave its consent
   for; "Einladungslink kopieren" makes the link to pass on by hand. Either is
   in the campaign log and on the business's timeline. While an invite is
   open, both ask first, with its end date: a new link replaces it, and the
   link the business already has stops working. */
function InviteBox({ d, r, onChanged }) {
  const c = d.campaign;
  const [inv, setInv] = useState(null);
  const [busy, setBusy] = useState(false);
  const block = inviteSendBlock(r, !!d.mailer, d.email_effective ?? d.email_enabled !== false);
  const open = inviteOpen(r);
  /* Posts once; when an invite is open (known here, or found by the server),
     asks before repeating it with replace. */
  const post = async (path, question) => {
    let replace = false;
    if (open) {
      if (!window.confirm(question(r.invite_expires_at))) return null;
      replace = true;
    }
    try {
      return (await api.post(`${API}/${c.id}/recipients/${r.id}/${path}`, null, { params: replace ? { replace: true } : {} })).data;
    } catch (e) {
      const until = openInviteUntil(e);
      if (!until || replace || !window.confirm(question(until))) throw e;
      return (await api.post(`${API}/${c.id}/recipients/${r.id}/${path}`, null, { params: { replace: true } })).data;
    }
  };
  const copyLink = async () => {
    setBusy(true);
    try {
      const data = await post('invite', replaceQuestion);
      if (!data) return;
      setInv({ ...data, sent: false });
      await copyText(data.url, 'invite-url');
      onChanged();
    } catch (e) { toast.error(errText(e)); } finally { setBusy(false); }
  };
  const send = async () => {
    if (!open && !window.confirm(`Einladung per E-Mail an ${r.email_consent_address} senden?`)) return;
    setBusy(true);
    try {
      const data = await post('invite/send', (until) => `Einladung per E-Mail an ${r.email_consent_address} senden? ${replaceQuestion(until)}`);
      if (!data) return;
      setInv(data);
      if (data.sent) toast.success(`Einladung an ${data.to} gesendet`);
      else toast.error('Die E-Mail ging nicht sicher raus – bitte den Link kopieren und selbst weitergeben.');
      onChanged();
    } catch (e) { toast.error(errText(e)); } finally { setBusy(false); }
  };
  return (
    <section className="akbox akd" data-testid="akte-invite">
      <div className="sl">Einladung</div>
      <p className="meta">{r.state === 'customer' ? 'Kunde geworden' : r.termin_at ? 'Termin vereinbart' : 'Rückruf gewünscht'} – noch kein Konto.
        {open && !inv ? ` Eine Einladung ist offen bis ${fmtDate(r.invite_expires_at)}${r.invite_created_at ? ` (erstellt ${fmtDate(r.invite_created_at)})` : ''}; ein neuer Link ersetzt sie.` : ''}</p>
      {inv && (
        <>
          <p className="meta" style={{ marginTop: 6 }} data-testid="invite-result">
            {inv.sent ? <>Per E-Mail an <b>{inv.to}</b> gesendet · </> : null}gültig bis {fmtDate(inv.expires_at)}. Ein früherer Einladungslink funktioniert nicht mehr.</p>
          <div className="okacts" style={{ marginTop: 8, alignItems: 'center' }}>
            <input className="okin" style={{ flex: 1, minHeight: 32 }} readOnly value={inv.url} aria-label="Einladungslink"
              onFocus={(e) => e.target.select()} data-testid="invite-url" />
            <button className="btn secondary sm" type="button" onClick={() => copyText(inv.url, 'invite-url')}><Copy className="i s16" />Kopieren</button>
          </div>
        </>
      )}
      <div className="okacts" style={{ marginTop: 8 }}>
        <button className="btn secondary sm" type="button" disabled={busy || !!block} onClick={send}
          title={block ? REASON[block] || '' : `an ${r.email_consent_address}`} data-testid="invite-send">
          <Mail className="i s16" />Einladung senden</button>
        <button className="btn secondary sm" type="button" disabled={busy} onClick={copyLink} data-testid="invite-make">
          <UserPlus className="i s16" />{open && !inv ? 'Neuen Einladungslink erstellen' : 'Einladungslink kopieren'}</button>
      </div>
      {block && block !== 'not_allowed' && <p className="cap" style={{ marginTop: 6 }} data-testid="invite-send-why">{REASON[block]}</p>}
      <p className="cap" style={{ marginTop: 6 }}>Wer sich über den Link registriert, findet Name, Adresse, Telefon, Website und Gewerk vorausgefüllt und bestätigt jedes Feld; das Gewerk geben Sie danach unter Gewerke frei (Sie bekommen dazu eine Nachricht). Das Konto ist mit diesem Betrieb verknüpft.</p>
    </section>
  );
}

function ActionDialog({ mode, d, r, onClose, onDone }) {
  const c = d.campaign;
  const callStep = d.steps.find((s) => s.channel === 'call' && (r.steps[s.n] || r.steps[String(s.n)])?.state === 'due');
  const [f, setF] = useState({ outcome: 'reached', kind: 'reply', body: '', at: toLocalInput(new Date(Date.now() + 2 * 864e5)), state: 'customer' });
  const [busy, setBusy] = useState(false);
  const run = async (fn) => {
    setBusy(true);
    try { await fn(); toast.success('Gespeichert'); onDone(); } catch (e) { toast.error(errText(e)); setBusy(false); }
  };
  const set = (k) => (v) => setF((x) => ({ ...x, [k]: v?.target ? v.target.value : v }));
  let title; let body; let go;
  const presumed = presumedCall(r);
  if (mode === 'call') {
    title = `Anruf bei ${r.name}`;
    body = (
      <div className="okform">
        <p className="meta"><Phone className="i s16" style={{ verticalAlign: -3 }} /> {r.phone}</p>
        {presumed && (
          <div className="okwarn"><AlertTriangle className="i s16" />
            <span>Deutschland, mutmaßliche Einwilligung (§ 7 UWG): Tragen Sie den konkreten Anlass ein, warum dieser Betrieb den Anruf wollen würde. Er wird mit dem Anruf protokolliert.</span></div>
        )}
        <Field label="Ergebnis"><Seg sm value={f.outcome} onChange={set('outcome')} label="Ergebnis"
          items={[['reached', 'erreicht'], ['not_reached', 'nicht erreicht'], ['voicemail', 'Mailbox']]} /></Field>
        <Field label={presumed ? 'Anlass des Anrufs (Pflicht) und Notiz' : 'Notiz zum Gespräch'} htmlFor="ad-b"><textarea id="ad-b" rows={3} value={f.body} onChange={set('body')} maxLength={5000}
          placeholder={presumed ? 'z. B. „Hat auf der Messe nach einer neuen Website gefragt“' : 'z. B. „Sohn macht die Website, nach dem 20. wieder melden“'} /></Field>
        <p className="cap">{callStep ? `Zählt als Schritt ${callStep.n} (Anruf).` : 'Kein Anruf-Schritt fällig – wird als zusätzlicher Anruf eingetragen.'} Ergebnis wie Termin oder Kein Interesse danach unter „Ergebnis“.</p>
      </div>
    );
    go = () => api.post(`${API}/${c.id}/recipients/${r.id}/events`, { kind: 'call', outcome: f.outcome, body: f.body || null, step_n: callStep?.n || null });
  } else if (mode === 'reply') {
    title = `Antwort oder Notiz · ${r.name}`;
    body = (
      <div className="okform">
        <Seg sm value={f.kind} onChange={set('kind')} label="Art"
          items={[['reply', 'Antwort eingegangen'], ['note', 'Notiz']]} />
        <Field label="Text" htmlFor="ad-t"><textarea id="ad-t" rows={4} value={f.body} onChange={set('body')} maxLength={5000}
          placeholder={f.kind === 'reply' ? 'z. B. „Hat per E-Mail geantwortet, möchte einen Termin im Februar“' : ''} /></Field>
      </div>
    );
    go = () => api.post(`${API}/${c.id}/recipients/${r.id}/events`, { kind: f.kind, body: f.body || null });
  } else if (mode === 'returned') {
    title = `Rücklauf · ${r.name}`;
    body = (
      <div className="okform">
        <p className="meta">Brief oder Postkarte kam zurück an: {[r.street || r.address, [r.postal_code, r.city].filter(Boolean).join(' ')].filter(Boolean).join(', ') || '–'}</p>
        <Field label="Grund (z. B. Vermerk der Post)" htmlFor="ad-rt"><input id="ad-rt" value={f.body} onChange={set('body')} maxLength={1000}
          placeholder="z. B. „Empfänger unbekannt verzogen“" /></Field>
        <p className="cap">Danach geht an diesen Betrieb kein Brief und keine Postkarte mehr – in dieser und in jeder späteren Kampagne –, bis die Adresse im Prospector korrigiert ist. Anrufe und E-Mails sind davon nicht betroffen.</p>
      </div>
    );
    go = () => api.post(`${API}/${c.id}/recipients/${r.id}/events`, { kind: 'returned', body: f.body || null });
  } else if (mode === 'termin') {
    title = `Termin mit ${r.name}`;
    body = (
      <div className="okform">
        <Field label="Datum und Uhrzeit" htmlFor="ad-at"><input id="ad-at" type="datetime-local" value={f.at} onChange={set('at')} /></Field>
        <Field label="Notiz" htmlFor="ad-n"><input id="ad-n" value={f.body} onChange={set('body')} maxLength={2000} placeholder="z. B. 20 Minuten am Bildschirm" /></Field>
        {d.campaign.end_on.includes('termin') && <p className="cap">Mit dem Termin endet die Kampagne für diesen Betrieb (Einstellung im Ablauf).</p>}
      </div>
    );
    go = () => api.patch(`${API}/${c.id}/recipients/${r.id}`, { state: 'termin', termin_at: fromLocalInput(f.at), note: f.body || null });
  } else {
    title = `Ergebnis · ${r.name}`;
    body = (
      <div className="okform">
        {[['customer', 'Kunde geworden', 'zählt als Kunde dieser Kampagne'], ['no_interest', 'Kein Interesse', 'keine weiteren Schritte'],
          ['unreachable', 'Nicht erreichbar', 'z. B. Betrieb aufgelöst, Nummer falsch'], ['active', 'Wieder offen', 'Ergebnis zurücknehmen']].map(([k, l, s]) => (
          <label className="check okrad" key={k}><input type="radio" name="oc" checked={f.state === k} onChange={() => set('state')(k)} />
            <span><b>{l}</b><small>{s}</small></span></label>
        ))}
        <Field label="Notiz" htmlFor="ad-o"><input id="ad-o" value={f.body} onChange={set('body')} maxLength={2000} /></Field>
        <p className="cap">Widerspricht ein Betrieb am Telefon, tragen Sie das im Prospector ein („Nicht kontaktieren“) – dann gilt die Sperre für alle Kampagnen.</p>
      </div>
    );
    go = () => api.patch(`${API}/${c.id}/recipients/${r.id}`, { state: f.state, note: f.body || null });
  }
  return (
    <Modal title={title} onClose={onClose} testid={`dlg-${mode}`}
      foot={<><Cancel />
        <button type="button" className="btn primary" disabled={busy || (mode === 'call' && presumed && !f.body.trim())} onClick={() => run(go)} data-testid="dlg-save">Speichern</button></>}>
      {body}
    </Modal>
  );
}
