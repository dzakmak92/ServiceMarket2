import React, { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import api from '../../api/client';
import './campaign-open.css';

/**
 * /einwilligung/<token>: the link of the confirmation mail for an e-mail
 * consent (double opt-in, migration 105). Opening the page redeems nothing
 * (mail scanners open links too); the business confirms with a click. The
 * link works once, until the time the mail names, and only for the address
 * the consent was given for. Not indexed.
 */
const OPEN = '/api/campaign-open/optin';

export const OPTIN_TEXT = {
  invalid: ['Dieser Link ist nicht gültig', 'Er wurde schon verwendet, durch einen neueren ersetzt oder nie ausgestellt. Wenn Sie E-Mails von uns möchten, fragen Sie gern einen neuen Link an.'],
  expired: ['Dieser Link ist abgelaufen', 'Er galt nur für kurze Zeit. Wenn Sie E-Mails von uns möchten, fragen Sie gern einen neuen Link an.'],
  wrong_address: ['Dieser Link passt nicht mehr', 'Die Einwilligung gilt inzwischen für eine andere Adresse oder wurde zurückgenommen. Es wurde nichts bestätigt.'],
  confirmed: ['Danke – bestätigt', 'Ihre Einwilligung zu E-Mails ist bestätigt. Sie können sie jederzeit widerrufen, zum Beispiel über den Abmelde-Link in jeder E-Mail.'],
};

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
  useEffect(() => {
    api.get(`${OPEN}/${encodeURIComponent(token)}`).then(({ data }) => setInfo(data)).catch(() => setInfo({ state: 'invalid' }));
  }, [token]);
  const confirm = async () => {
    setBusy(true);
    try {
      const { data } = await api.post(`${OPEN}/${encodeURIComponent(token)}`, { confirm: true });
      setInfo((x) => ({ ...x, ...data }));
    } catch (e) {
      setInfo((x) => ({ ...x, state: e?.response?.data?.state || 'invalid' }));
    } finally { setBusy(false); }
  };
  if (!info) return <main className="vopen"><p className="vmuted">Lädt …</p></main>;
  if (info.state !== 'pending') {
    const [h, p] = OPTIN_TEXT[info.state] || OPTIN_TEXT.invalid;
    return <main className="vopen vgone" data-testid={`optin-${info.state}`}><h1>{h}</h1><p>{p}</p></main>;
  }
  const until = info.expires_at ? new Date(info.expires_at).toLocaleString('de-AT', { dateStyle: 'short', timeStyle: 'short' }) : null;
  return (
    <main className="vopen vgone" data-testid="optin-pending">
      <h1>E-Mails bestätigen</h1>
      <p>Sie haben {info.business ? `${info.business} ` : ''}erlaubt, Ihnen E-Mails an <b>{info.address}</b> zu schicken. Bitte bestätigen Sie das mit einem Klick{until ? ` (gültig bis ${until})` : ''}.</p>
      <p className="vfine">Wenn Sie das nicht waren, schließen Sie diese Seite einfach: ohne Bestätigung schicken wir keine E-Mails.</p>
      <div className="vacts">
        <button type="button" onClick={confirm} disabled={busy} data-testid="optin-confirm">{busy ? 'Wird gespeichert …' : 'Ja, E-Mails bestätigen'}</button>
      </div>
    </main>
  );
}
