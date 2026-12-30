import React, { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import api from '../../api/client';
import './campaign-open.css';
import { OPTIN_TEXT, stateOf } from './optinState';

/**
 * /einwilligung/<token>: the link of the confirmation mail for an e-mail
 * consent (double opt-in, migration 105). Opening the page redeems nothing
 * (mail scanners open links too); the business confirms with a click. The
 * link works once, until the time the mail names, and only for the address
 * the consent was given for. Not indexed.
 */
const OPEN = '/api/campaign-open/optin';

export default function OptinConfirmPage() {
  const { token } = useParams();
  const [info, setInfo] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const m = document.createElement('meta');
    m.name = 'robots';
    m.content = 'noindex, nofollow';
    document.head.appendChild(m);
    return () => m.remove();
  }, []);
  const [error, setError] = useState(false);
  const load = () => {
    setError(false);
    setInfo(null);
    api.get(`${OPEN}/${encodeURIComponent(token)}`).then(({ data }) => setInfo(data)).catch((e) => {
      const st = stateOf(e);
      if (st === 'error') setError(true); else setInfo({ state: st });
    });
  };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(load, [token]);
  const confirm = async () => {
    setBusy(true);
    setError(false);
    try {
      const { data } = await api.post(`${OPEN}/${encodeURIComponent(token)}`, { confirm: true });
      setInfo((x) => ({ ...x, ...data }));
    } catch (e) {
      const st = stateOf(e);
      if (st === 'error') setError(true); else setInfo((x) => ({ ...x, state: st }));
    } finally { setBusy(false); }
  };
  if (error && !info) {
    return (
      <main className="vopen vgone" data-testid="optin-error">
        <h1>Das hat gerade nicht geklappt</h1>
        <p>Die Seite konnte nicht geladen werden. Ihr Link ist davon nicht betroffen – bitte versuchen Sie es noch einmal.</p>
        <div className="vacts"><button type="button" onClick={load}>Noch einmal versuchen</button></div>
      </main>
    );
  }
  if (!info) return <main className="vopen"><p className="vmuted">Lädt …</p></main>;
  if (info.state !== 'pending') {
    const [h, p] = OPTIN_TEXT[info.state] || OPTIN_TEXT.invalid;
    return <main className="vopen vgone" data-testid={`optin-${info.state}`}><h1>{h}</h1><p>{p}</p></main>;
  }
  const until = info.expires_at ? new Date(info.expires_at).toLocaleString('de-AT', { dateStyle: 'short', timeStyle: 'short' }) : null;
  return (
    <main className="vopen vgone" data-testid="optin-pending">
      <h1>E-Mails bestätigen</h1>
      <p>{info.business ? `Für ${info.business} wurde erlaubt` : 'Es wurde erlaubt'}, dass wir E-Mails an <b>{info.address}</b> schicken. Bitte bestätigen Sie das mit einem Klick{until ? ` (gültig bis ${until})` : ''}.</p>
      <p className="vfine">Wenn Sie das nicht waren, schließen Sie diese Seite einfach: ohne Bestätigung schicken wir keine E-Mails.</p>
      {error && <p className="vfine" role="alert" data-testid="optin-retry">Das hat gerade nicht geklappt – bitte noch einmal versuchen. Der Link gilt weiter.</p>}
      <div className="vacts">
        <button type="button" onClick={confirm} disabled={busy} data-testid="optin-confirm">{busy ? 'Wird gespeichert …' : 'Ja, E-Mails bestätigen'}</button>
      </div>
    </main>
  );
}
