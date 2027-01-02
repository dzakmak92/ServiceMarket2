import React, { useEffect, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import api from '../../api/client';
import './campaign-open.css';

/**
 * The page a campaign letter's QR code and link open: /v/<code>.
 *  - shows the business its website preview (the sandboxed demo),
 *  - lets it ask for a call back (that lands in the campaign file and
 *    notifies the owner),
 *  - and /v/<code>/stop is the objection the letter promises: one click
 *    blocks the business for good; its data is deleted at once, after the
 *    grace period the server names, or (a customer, an account) kept for
 *    the owner to check.
 * An e-mail consent ticked here counts only once confirmed through the
 * link sent to that address (/einwilligung/<token>, OptinConfirmPage).
 * Not indexed; the owner's own visit is not counted.
 */
const OPEN = '/api/campaign-open';
// The words next to the e-mail tick of pages served before the server named
// its version (consent wording v1); the server's own text wins.
const CONSENT_EMAIL_V1 = 'Sie dürfen mir dazu E-Mails schicken.';
const DEMO_SANDBOX = 'allow-scripts allow-forms allow-popups';

function useNoindex() {
  useEffect(() => {
    const m = document.createElement('meta');
    m.name = 'robots';
    m.content = 'noindex, nofollow';
    document.head.appendChild(m);
    const before = document.title;
    return () => { m.remove(); document.title = before; };
  }, []);
}

const errOf = (e) => {
  const d = e?.response?.data?.detail;
  if (typeof d === 'string') return d;
  if (Array.isArray(d)) return 'Bitte prüfen Sie Ihre Angaben.';
  if (e?.response?.status === 429) return 'Zu viele Anfragen – bitte später noch einmal versuchen.';
  return 'Das hat nicht geklappt. Bitte versuchen Sie es noch einmal oder rufen Sie uns an.';
};

export default function CampaignOpenPage({ stop = false }) {
  const { code } = useParams();
  useNoindex();
  const [info, setInfo] = useState(null);
  const [gone, setGone] = useState(false);
  const [failed, setFailed] = useState(false);
  const load = () => {
    setFailed(false);
    setGone(false);
    api.get(`${OPEN}/${encodeURIComponent(code)}`, { params: stop ? { peek: true } : {} }).then(({ data }) => {
      setInfo(data);
      document.title = `Vorschau für ${data.business}`;
    }).catch((e) => {
      // Only the server can say that the link is gone; anything else is a failure.
      if ([404, 410].includes(e?.response?.status)) setGone(true); else setFailed(true);
    });
  };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(load, [code, stop]);
  if (failed && !info) {
    return (
      <main className="vopen vgone" data-testid="open-failed">
        <h1>Gerade nicht erreichbar</h1>
        <p>Die Seite konnte nicht geladen werden. Ihr Link ist davon nicht betroffen – bitte versuchen Sie es noch einmal.</p>
        <div className="vacts vretry"><button type="button" onClick={load} data-testid="open-retry">Noch einmal versuchen</button></div>
      </main>
    );
  }
  if (gone) {
    return (
      <main className="vopen vgone">
        <h1>Dieser Link ist nicht mehr gültig</h1>
        <p>Entweder ist die Vorschau abgelaufen, oder Sie haben der Kontaktaufnahme widersprochen – dann sind Ihre Daten gelöscht und Sie werden nicht mehr kontaktiert.</p>
      </main>
    );
  }
  if (!info) return <main className="vopen"><p className="vmuted">Lädt …</p></main>;
  return stop ? <Objection code={code} info={info} /> : <Preview code={code} info={info} />;
}

function Sender({ s }) {
  const who = [s.name, s.company].filter(Boolean).join(' · ');
  return (
    <p className="vsender">{who || 'ServiceMarket'}{s.phone && <> · <a href={`tel:${s.phone.replace(/[^\d+]/g, '')}`}>{s.phone}</a></>}
      {s.email && <> · <a href={`mailto:${s.email}`}>{s.email}</a></>}</p>
  );
}

function Preview({ code, info }) {
  const until = info.valid_until ? new Date(info.valid_until).toLocaleDateString('de-AT', { day: '2-digit', month: '2-digit', year: 'numeric' }) : null;
  return (
    <main className="vopen">
      {info.owner_view && <div className="vowner">Sie sind als Inhaber angemeldet: dieser Besuch wird nicht gezählt, Formular und Widerspruch funktionieren aber echt.</div>}
      <header className="vhead">
        <div>
          <h1>Vorschau: so könnte die Website von {info.business} aussehen</h1>
          <p>Ein unverbindlicher Entwurf{until ? `, online bis ${until}` : ''}. Gefällt er Ihnen, rufen wir Sie zurück.</p>
        </div>
        <Sender s={info.sender} />
      </header>
      <div className="vgrid">
        <section className="vframe" aria-label="Website-Vorschau">
          {info.demo ? (
            /* The demo's own scripts run (its instant price, its menu), but
               without allow-same-origin the frame has an opaque origin: no
               access to this page, the app's cookies or its API. The demo's
               response sets the same sandbox as its CSP. */
            <iframe title={`Vorschau ${info.business}`} src={`${OPEN}/${encodeURIComponent(code)}/demo`}
              sandbox={DEMO_SANDBOX} referrerPolicy="no-referrer" loading="lazy" />
          ) : <div className="vnodemo"><p>Die Vorschau wird gerade vorbereitet. Fordern Sie trotzdem gerne einen Rückruf an.</p></div>}
          <p className="vfine">Ein Entwurf aus öffentlich verfügbaren Angaben zu Ihrem Betrieb. Er ist nicht veröffentlicht und nur über diesen Link erreichbar.</p>
        </section>
        <aside className="vside"><Callback code={code} info={info} /></aside>
      </div>
      <footer className="vfoot">
        <p>Sie möchten nicht mehr kontaktiert werden? <Link to={`/v/${code}/stop`} data-testid="stop-link">Hier widersprechen</Link> – dann löschen wir Ihre Daten und schreiben Ihnen nicht mehr.</p>
      </footer>
    </main>
  );
}

/* Cloudflare Turnstile, only when the server has a site key. */
function useTurnstile(siteKey, box) {
  const [token, setToken] = useState('');
  const [nonce, setNonce] = useState(0);
  useEffect(() => {
    if (!siteKey || !box.current) return undefined;
    let id = null;
    let gone = false;
    const render = () => {
      if (gone || !window.turnstile || !box.current) return;
      id = window.turnstile.render(box.current, { sitekey: siteKey, callback: setToken, 'expired-callback': () => setToken(''), language: 'de' });
    };
    if (window.turnstile) render();
    else {
      let s = document.querySelector('script[data-turnstile]');
      if (!s) {
        s = document.createElement('script');
        s.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
        s.async = true;
        s.dataset.turnstile = '1';
        document.head.appendChild(s);
      }
      s.addEventListener('load', render);
    }
    return () => { gone = true; if (id != null && window.turnstile) window.turnstile.remove(id); };
  }, [siteKey, box, nonce]);
  return [token, () => { setToken(''); setNonce((n) => n + 1); }];
}

function Callback({ code, info }) {
  const [f, setF] = useState({ name: '', phone: '', email: '', when: '', message: '', consent_phone: false, consent_email: false, website: '' });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const [done, setDone] = useState(info.callback_requested ? 'again' : null);
  const [optinMail, setOptinMail] = useState(false);
  const box = useRef(null);
  const [token, resetToken] = useTurnstile(done === 'sent' ? null : info.turnstile_site_key, box);
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value }));
  const send = async (e) => {
    e.preventDefault();
    setErr('');
    if (!f.name.trim()) { setErr('Bitte geben Sie Ihren Namen an.'); return; }
    if (!f.phone.trim() && !f.email.trim()) { setErr('Bitte geben Sie eine Telefonnummer oder eine E-Mail-Adresse an.'); return; }
    if (info.turnstile_site_key && !token) { setErr('Bitte bestätigen Sie zuerst die Sicherheitsprüfung.'); return; }
    setBusy(true);
    try {
      const { data } = await api.post(`${OPEN}/${encodeURIComponent(code)}/callback`, {
        ...f, turnstile_token: token || null,
        consent_wording_version: f.consent_email ? (info.consent_wording_version || null) : null,
      });
      setOptinMail(!!data?.optin_mail);
      setDone('sent');
    } catch (x) { setErr(errOf(x)); resetToken(); } finally { setBusy(false); }
  };
  if (done === 'sent') {
    return (
      <div className="vcard vok" role="status" data-testid="callback-done">
        <h2>Danke, {f.name.trim().split(' ')[0]}!</h2>
        <p>Wir melden uns {f.when.trim() ? `wie gewünscht (${f.when.trim()})` : 'in den nächsten Werktagen'}{f.phone.trim() ? ` unter ${f.phone.trim()}` : ` per E-Mail an ${f.email.trim()}`}.</p>
        {f.consent_email && (
          <p data-testid="callback-optin">{optinMail
            ? `Bitte bestätigen Sie noch Ihre Einwilligung zu E-Mails: Wir haben Ihnen dazu einen Link an ${f.email.trim()} geschickt. Erst danach schicken wir Ihnen E-Mails.`
            : `Ihre Einwilligung zu E-Mails ist vermerkt. Sie gilt erst, wenn Sie sie über einen Link bestätigen; den schicken wir an ${f.email.trim()}, sobald unser E-Mail-Versand läuft. Bis dahin schicken wir Ihnen dazu keine E-Mails.`}</p>
        )}
      </div>
    );
  }
  return (
    <form className="vcard" onSubmit={send} noValidate data-testid="callback-form">
      <h2>Rückruf anfordern</h2>
      {done === 'again' && <p className="vnote">Sie haben schon einen Rückruf angefordert – wir melden uns. Sie können hier noch etwas ergänzen.</p>}
      <label htmlFor="cb-n">Ihr Name</label>
      <input id="cb-n" value={f.name} onChange={set('name')} autoComplete="name" maxLength={120} required />
      <label htmlFor="cb-p">Telefon</label>
      <input id="cb-p" type="tel" value={f.phone} onChange={set('phone')} autoComplete="tel" maxLength={60} />
      <label htmlFor="cb-e">oder E-Mail</label>
      <input id="cb-e" type="email" value={f.email} onChange={set('email')} autoComplete="email" maxLength={200} />
      <label htmlFor="cb-w">Wann passt es? <span>(optional)</span></label>
      <input id="cb-w" value={f.when} onChange={set('when')} maxLength={80} placeholder="z. B. vormittags, ab 16 Uhr" />
      <label htmlFor="cb-m">Nachricht <span>(optional)</span></label>
      <textarea id="cb-m" rows={3} value={f.message} onChange={set('message')} maxLength={1000} />
      <div className="vhp" aria-hidden="true"><label htmlFor="cb-web">Website</label><input id="cb-web" tabIndex={-1} autoComplete="off" value={f.website} onChange={set('website')} /></div>
      <label className="vcheck"><input type="checkbox" checked={f.consent_phone} onChange={set('consent_phone')} disabled={!f.phone.trim()} />
        <span>Sie dürfen mich zu diesem Angebot auch später telefonisch kontaktieren.</span></label>
      {/* Offered only while the confirmation mail its words promise can go
          out (the server's email_consent; an older server sends none). */}
      {info.email_consent !== false && (
        <label className="vcheck"><input type="checkbox" checked={f.consent_email} onChange={set('consent_email')} disabled={!f.email.trim()} />
          <span>{info.consent_email_text || CONSENT_EMAIL_V1}</span></label>
      )}
      <p className="vfine">Freiwillig und jederzeit widerrufbar. Ohne Häkchen rufen wir nur dieses eine Mal zurück.</p>
      {info.turnstile_site_key && <div ref={box} className="vts" />}
      {err && <p className="verr" role="alert">{err}</p>}
      <button type="submit" disabled={busy} data-testid="callback-send">{busy ? 'Wird gesendet …' : 'Rückruf anfordern'}</button>
      <p className="vfine">Mit dem Absenden verarbeiten wir Ihre Angaben, um Sie zurückzurufen (<Link to="/privacy">Datenschutz</Link>).</p>
    </form>
  );
}

function Objection({ code, info }) {
  const [state, setState] = useState('ask');
  const [res, setRes] = useState(null);
  const [err, setErr] = useState('');
  const grace = info.objection_grace_days;
  const go = async () => {
    setErr('');
    setState('busy');
    try {
      const { data } = await api.post(`${OPEN}/${encodeURIComponent(code)}/objection`, { confirm: true });
      setRes(data);
      setState('done');
    } catch (x) { setErr(errOf(x)); setState('ask'); }
  };
  if (state === 'done') {
    const day = res?.erase_on ? new Date(`${res.erase_on}T12:00:00`).toLocaleDateString('de-AT') : null;
    return (
      <main className="vopen vgone" data-testid="objection-done">
        <h1>Erledigt</h1>
        {res?.kept ? (
          <p>{info.business} bekommt ab sofort keine Werbung mehr von uns. Weil Ihr Betrieb bei uns Kunde ist oder ein Konto hat, bleiben die Kundendaten (zum Beispiel Vertrag und Rechnungen) bestehen.</p>
        ) : day ? (
          <p>{info.business} wird ab sofort nicht mehr kontaktiert. Die Daten zu Ihrem Betrieb werden am {day} gelöscht; danach bleibt nur ein Sperrvermerk, damit Sie auch künftig nicht angeschrieben werden.</p>
        ) : (
          <p>{info.business} wird nicht mehr kontaktiert. Wir haben die Daten zu Ihrem Betrieb gelöscht; nur ein Sperrvermerk bleibt, damit Sie auch künftig nicht angeschrieben werden.</p>
        )}
      </main>
    );
  }
  return (
    <main className="vopen vgone">
      <h1>Kontaktaufnahme widersprechen</h1>
      <p>Wir haben {info.business}{info.city ? ` in ${info.city}` : ''} angeschrieben, weil die Angaben zu Ihrem Betrieb öffentlich verfügbar sind. Mit einem Klick widersprechen Sie (Art. 21 DSGVO):</p>
      <ul>
        <li>Sie werden nicht mehr kontaktiert – weder per Brief noch telefonisch oder per E-Mail.</li>
        <li>Wir löschen die gespeicherten Angaben zu Ihrem Betrieb und die Vorschau-Seite{grace ? ` – nach ${grace} Tagen` : ''}.</li>
        <li>Es bleibt nur ein Sperrvermerk ohne Klardaten, damit Sie nicht erneut angeschrieben werden.</li>
      </ul>
      {err && <p className="verr" role="alert">{err}</p>}
      <div className="vacts">
        <button type="button" onClick={go} disabled={state === 'busy'} data-testid="objection-confirm">{state === 'busy' ? 'Wird gespeichert …' : 'Ja, widersprechen und Daten löschen'}</button>
        <Link to={`/v/${code}`}>Zurück zur Vorschau</Link>
      </div>
      <Sender s={info.sender} />
    </main>
  );
}
