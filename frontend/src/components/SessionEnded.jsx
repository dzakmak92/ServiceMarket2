import React, { useCallback, useEffect, useRef, useState } from 'react';
import { toast } from 'sonner';
import api, { formatError, goToLogin, typedHere } from '../api/client';
import { useAuth } from '../contexts/AuthContext';
import { useLang } from '../contexts/LangContext';
import useSheetModal from '../hooks/useSheetModal';
import useBusy from '../hooks/useBusy';
import layers from '../lib/layers';

/* The login ended while something was being typed or saved (api/client.js
   fires 'sm:session-ended'). Asked for here, on top of the page, so that the
   page and everything in it stays. Somebody else signing in starts afresh. */
export default function SessionEnded() {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const signedIn = !!user;

  useEffect(() => {
    if (!signedIn) return undefined;
    const h = (e) => { e.preventDefault(); setOpen(true); };
    window.addEventListener('sm:session-ended', h);
    return () => window.removeEventListener('sm:session-ended', h);
  }, [signedIn]);

  const close = useCallback(() => setOpen(false), []);
  return open && user ? <SignIn user={user} onClose={close} /> : null;
}

function SignIn({ user, onClose }) {
  const { t } = useLang();
  const [password, setPassword] = useState('');
  const [ticket, setTicket] = useState('');       // two-factor: the second step
  const [code, setCode] = useState('');
  const [error, setError] = useState('');
  const [busy, once] = useBusy();
  const field = useRef(null);
  const { panel, dialogProps } = useSheetModal(true, onClose, { label: t('sh_ended_title'), initialFocus: field });

  /* Pages with a toast of their own said the same a moment ago. */
  useEffect(() => {
    toast.getToasts().filter((x) => x.title === t('pa_err_session')).forEach((x) => toast.dismiss(x.id));
  }, [t]);

  // The sign-in page is a new page load: what was typed here is gone then.
  const toPage = () => { if (!typedHere() || window.confirm(t('sh_leave'))) goToLogin(); };

  const submit = (e) => {
    e.preventDefault();
    once(async () => {
      setError('');
      try {
        const { data } = ticket
          ? await api.post('/api/auth/mfa/login', { mfa_token: ticket, code })
          : await api.post('/api/auth/login', { email: user.email, password });
        if (data?.mfa_required) { setTicket(data.mfa_token); return; }
        if (data.id !== user.id) { layers?.release(); window.location.assign('/'); return; }
        window.dispatchEvent(new Event('sm:session-back'));
        toast.success(t('sh_ended_back'), { duration: 6000 });
        onClose();
      } catch (err) {
        setError(formatError(err));
      }
    });
  };

  return (
    <div className="fixed inset-0 z-[2000] bg-black/40 flex items-end sm:items-center justify-center p-4" {...dialogProps}
         data-testid="session-ended">
      <form ref={panel} onSubmit={submit} className="w-full max-w-md rounded-2xl bg-paper shadow-xl border border-sm-border p-5 space-y-3">
        <h2 className="font-headings font-semibold text-[18px] leading-6 text-ink">{t('sh_ended_title')}</h2>
        <p className="text-[14px] leading-5 text-ink-soft">{t('sh_ended_body')}</p>
        <input type="email" className="sm-input" value={user.email || ''} readOnly autoComplete="username" aria-label={t('auth_email')} />
        {ticket ? (
          <input ref={field} className="sm-input" value={code} onChange={(e) => setCode(e.target.value)} autoFocus
                 autoComplete="one-time-code" aria-label={t('w3a_code')} placeholder={t('w3a_code')} />
        ) : (
          <input ref={field} type="password" className="sm-input" value={password} onChange={(e) => setPassword(e.target.value)}
                 autoComplete="current-password" aria-label={t('auth_password')} placeholder={t('auth_password')}
                 data-testid="session-ended-password" />
        )}
        {error && <p role="alert" className="text-[14px] text-red-warn">{error}</p>}
        <div className="flex flex-wrap gap-2 justify-end pt-1">
          <button type="button" className="btn-ghost" onClick={toPage} data-testid="session-ended-page">{t('sh_ended_page')}</button>
          <button type="submit" className="btn-primary" disabled={busy || !(ticket ? code : password)} data-testid="session-ended-submit">
            {busy ? t('auth_signing_in') : t('auth_sign_in')}
          </button>
        </div>
      </form>
    </div>
  );
}
