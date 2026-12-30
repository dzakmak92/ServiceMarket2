import React, { useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import api, { formatError } from '../api/client';
import { useAuth } from '../contexts/AuthContext';
import { useLang } from '../contexts/LangContext';
import { verifyOutcome, verifyToken } from '../utils/speedToLead';
import { Hammer, Loader2, MailCheck, AlertCircle } from 'lucide-react';

/**
 * The page the confirmation mail links to (`/verify?token=…`, migration 100).
 *
 * It works with or without a session: the token alone confirms the address
 * it was sent to (an admin address needs a session of its own account). It
 * is redeemed once, on arrival; opened again (a reload, a mail scanner, a
 * second device) the server answers "already confirmed", and with a session
 * open a confirmed account reads as success too (utils/speedToLead
 * verifyOutcome). When a session is open, the account is refreshed so the
 * banner goes away.
 */
export default function VerifyEmailPage() {
  const { t } = useLang();
  const { user, refreshUser } = useAuth();
  const { search } = useLocation();
  const token = verifyToken(search);
  const [state, setState] = useState(token ? 'busy' : 'invalid');
  const [error, setError] = useState('');
  const sent = useRef(false);

  useEffect(() => {
    if (!token || sent.current) return;
    sent.current = true;
    api.post('/api/auth/verify-email', { token })
      .then(({ status, data }) => { setState(verifyOutcome(status, data)); return refreshUser?.(); })
      .catch(async (e) => {
        // No session: /me answers 401 and refreshUser gives null.
        const account = await refreshUser?.();
        const outcome = verifyOutcome(e?.response?.status, e?.response?.data, account);
        setState(outcome);
        if (outcome !== 'done') setError(formatError(e));
      });
  }, [token, refreshUser]);

  return (
    <div className="min-h-screen bg-cream flex items-center justify-center p-6">
      <div className="w-full max-w-md">
        <div className="flex items-center gap-2 mb-8 justify-center">
          <div className="w-8 h-8 bg-teal rounded-[14px] flex items-center justify-center">
            <Hammer size={16} className="text-paper" strokeWidth={1.5} />
          </div>
          <span className="font-headings font-bold text-lg text-ink">
            Service<span className="text-teal">Market</span>
          </span>
        </div>
        <div className="card-lg text-center space-y-4" data-testid="verify-page" aria-live="polite">
          {state === 'busy' && (
            <p className="text-sm text-ink-muted flex items-center justify-center gap-2">
              <Loader2 size={16} className="animate-spin text-teal" aria-hidden="true" />{t('w2l_verify_busy')}
            </p>
          )}
          {state === 'done' && (
            <>
              <MailCheck size={32} className="text-teal mx-auto" aria-hidden="true" />
              <h1 className="font-headings font-bold text-ink text-2xl">{t('w2l_verify_done_title')}</h1>
              <p className="text-sm text-ink-muted">{t('w2l_verify_done_text')}</p>
            </>
          )}
          {state === 'invalid' && (
            <>
              <AlertCircle size={32} className="text-red-warn mx-auto" aria-hidden="true" />
              <h1 className="font-headings font-bold text-ink text-2xl">{t('w2l_verify_bad_title')}</h1>
              <p className="text-sm text-ink-muted" data-testid="verify-error">{error || t('w2l_verify_bad_text')}</p>
              <p className="text-sm text-ink-muted">{t('w2l_verify_bad_hint')}</p>
            </>
          )}
          {state === 'needs_session' && (
            <>
              <AlertCircle size={32} className="text-amber-text mx-auto" aria-hidden="true" />
              <h1 className="font-headings font-bold text-ink text-2xl">{t('w2l_verify_session_title')}</h1>
              <p className="text-sm text-ink-muted" data-testid="verify-error">{error || t('w2l_verify_session_text')}</p>
            </>
          )}
          {state !== 'busy' && (
            <Link to={user ? '/' : '/auth'} className="btn-primary inline-flex" data-testid="verify-continue">
              {user ? t('w2l_verify_to_app') : t('w2l_verify_to_login')}
            </Link>
          )}
        </div>
      </div>
    </div>
  );
}
