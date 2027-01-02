import React, { useState } from 'react';
import { Link, useSearchParams, useNavigate } from 'react-router-dom';
import api, { fieldErrors, formatError } from '../api/client';
import { useLang } from '../contexts/LangContext';
import useBusy from '../hooks/useBusy';
import { Hammer, Loader2, MailCheck, KeyRound, ArrowLeft } from 'lucide-react';

/**
 * Ask for a reset link, and redeem one.
 *
 * Both halves live here because they are the same screen to a user: the mail
 * they receive lands back on this URL with `?token=`, and splitting it across
 * two routes would mean two near-identical pages.
 *
 * The request half deliberately shows the same confirmation whether or not
 * the address has an account. Any difference in wording, status or timing
 * would make this a way to discover who is registered, and these are
 * tradespeople whose business address is their livelihood.
 */
export default function ForgotPasswordPage() {
  const { t } = useLang();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const token = params.get('token');

  const [email, setEmail] = useState('');
  const [pw, setPw] = useState('');
  const [again, setAgain] = useState('');
  const [busy, once] = useBusy();
  const [dead, setDead] = useState(false);   // the link was used or has run out
  const [sent, setSent] = useState(false);
  const [error, setError] = useState('');

  const request = (e) => { e.preventDefault(); once(askLink); };
  const askLink = async () => {
    setError('');
    try {
      await api.post('/api/auth/forgot-password', { email: email.trim().toLowerCase() });
      setSent(true);
    } catch (err) {
      setError(formatError(err));
    }
  };

  const reset = (e) => {
    e.preventDefault();
    if (pw.length < 8) { setError(t('pw_too_short')); return; }
    if (pw !== again) { setError(t('pw_mismatch')); return; }
    once(redeem);
  };
  const redeem = async () => {
    setError('');
    try {
      const { data } = await api.post('/api/auth/reset-password', { token, new_password: pw });
      // The endpoint signs the session in, so there is nowhere to send them
      // but into the app. An admin with two-factor gets no session from the
      // link (W3-ADMINSEC): they sign in with the new password and the code.
      navigate(data?.mfa_required ? '/auth' : '/', { replace: true });
    } catch (err) {
      setError(formatError(err));
      const said = err?.response?.data?.server_detail || err?.response?.data?.detail;
      // A link the mail program cut off fails the length check (422) before it
      // is looked up: dead all the same.
      setDead(!!fieldErrors(err).token || /link is no longer valid|Dieser Link ist abgelaufen/i.test(String(said)));
    }
  };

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

        <div className="card-lg">
          {token ? (
            <form onSubmit={reset} className="space-y-4" data-testid="reset-form">
              <div>
                <h1 className="font-headings font-bold text-ink text-2xl">
                  {t('auth_reset_title')}
                </h1>
                <p className="text-sm text-ink-muted mt-1">{t('auth_reset_help')}</p>
              </div>
              <div>
                <label htmlFor="pw" className="block text-sm font-medium text-ink mb-1.5">
                  {t('pw_new')}
                </label>
                <input id="pw" type="password" autoComplete="new-password" required
                       className="sm-input w-full" value={pw}
                       onChange={(e) => setPw(e.target.value)} data-testid="reset-pw" />
              </div>
              <div>
                <label htmlFor="pw2" className="block text-sm font-medium text-ink mb-1.5">
                  {t('pw_repeat')}
                </label>
                <input id="pw2" type="password" autoComplete="new-password" required
                       className="sm-input w-full" value={again}
                       onChange={(e) => setAgain(e.target.value)} data-testid="reset-pw2" />
              </div>
              {error && <p className="text-sm text-red-warn" role="alert" data-testid="reset-error">{error}</p>}
              {dead && (
                <Link to="/forgot-password" className="btn-primary w-full py-3" data-testid="reset-new-link"
                      onClick={() => { setDead(false); setError(''); setPw(''); setAgain(''); }}>
                  {t('sf_reset_new')}
                </Link>
              )}
              <button type="submit" disabled={busy} className={`${dead ? 'btn-ghost' : 'btn-primary'} w-full py-3`}
                      data-testid="reset-submit">
                {busy ? <Loader2 size={16} className="animate-spin" /> : <KeyRound size={16} />}
                {t('auth_reset_submit')}
              </button>
              <Link to="/auth" className="flex items-center justify-center min-h-[44px] text-[13px] text-ink-muted hover:text-teal" data-testid="reset-login">
                {t('auth_back_to_signin')}
              </Link>
            </form>
          ) : sent ? (
            <div className="text-center py-4" data-testid="forgot-sent">
              <MailCheck size={32} className="mx-auto text-green-text mb-3" />
              <h1 className="font-headings font-bold text-ink text-xl">
                {t('auth_forgot_sent_title')}
              </h1>
              <p className="text-sm text-ink-muted mt-2">{t('auth_forgot_sent_help')}</p>
              <Link to="/auth" className="btn-ghost text-sm mt-5 inline-flex">
                <ArrowLeft size={14} /> {t('auth_back_to_signin')}
              </Link>
            </div>
          ) : (
            <form onSubmit={request} className="space-y-4" data-testid="forgot-form">
              <div>
                <h1 className="font-headings font-bold text-ink text-2xl">
                  {t('auth_forgot_title')}
                </h1>
                <p className="text-sm text-ink-muted mt-1">{t('auth_forgot_help')}</p>
              </div>
              <div>
                <label htmlFor="fp-email" className="block text-sm font-medium text-ink mb-1.5">
                  {t('email')}
                </label>
                <input id="fp-email" name="email" type="email" required autoFocus autoComplete="username" autoCapitalize="none"
                       className="sm-input w-full" value={email}
                       onChange={(e) => setEmail(e.target.value)}
                       placeholder="you@example.com" data-testid="forgot-email" />
              </div>
              {error && <p className="text-sm text-red-warn" role="alert">{error}</p>}
              <button type="submit" disabled={busy || !email.trim()}
                      className="btn-primary w-full py-3" data-testid="forgot-submit">
                {busy ? <Loader2 size={16} className="animate-spin" /> : null}
                {t('auth_forgot_submit')}
              </button>
              <Link to="/auth" className="flex items-center justify-center min-h-[44px] text-[13px] text-ink-muted hover:text-teal">
                {t('auth_back_to_signin')}
              </Link>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
