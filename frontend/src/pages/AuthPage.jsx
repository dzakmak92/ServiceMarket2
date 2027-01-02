import React, { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { useLang } from '../contexts/LangContext';
import { Hammer, Eye, EyeOff, ArrowRight } from 'lucide-react';
import { POLICY_VERSION } from './legal/policyVersion';
import api from '../api/client';
import { toast } from 'sonner';
import { nextFrom } from '../utils/authNext';
import { MAIL as CONTACT_MAIL } from './legal/content/privacy.en';
import useBusy from '../hooks/useBusy';
import { cleanLoginCode, codeReady } from './admin/security';

export default function AuthPage() {
  const [mode, setMode] = useState('login'); // login | register
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [name, setName] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [loading, once] = useBusy();
  const [error, setError] = useState('');
  // GDPR / Austrian-law consent
  const [acceptedTerms, setAcceptedTerms] = useState(false);
  const [acceptedPrivacy, setAcceptedPrivacy] = useState(false);
  const [marketingOptIn, setMarketingOptIn] = useState(false);

  const { login, loginMfa, register, formatError } = useAuth();
  /* The second step of an admin's sign-in with two-factor (W3-ADMINSEC):
     the password was right, the code from the authenticator app (or a
     recovery code) finishes it. */
  const [mfaToken, setMfaToken] = useState('');
  const [mfaCode, setMfaCode] = useState('');
  const { t } = useLang();
  const navigate = useNavigate();
  /* Where the visitor was going before the sign-in (an e-mailed
     /anfragen/<id>, an expired session): back there afterwards. */
  const location = useLocation();
  const [next] = useState(() => nextFrom(location.state, location.search));

  /* A Prospector invite (/auth?invite=…): open on sign-up with the
     business's e-mail filled in; the token links the new account to it. */
  const [invite] = useState(() => new URLSearchParams(window.location.search).get('invite') || '');
  const [invitedAs, setInvitedAs] = useState(null);
  const [inviteBad, setInviteBad] = useState(false);
  useEffect(() => {
    if (!invite) return;
    setMode('register');
    api.get(`/api/prospector-open/invite/${encodeURIComponent(invite)}`)
      .then(({ data }) => { setInvitedAs(data.business_name); if (data.email) setEmail((e) => e || data.email); })
      .catch((e) => { if (e?.response?.status === 404) setInviteBad(true); });
  }, [invite]);

  /* Sign-up is open to anyone unless the server says it is by invitation
     (REGISTRATION_MODE=invite, GET /api/auth/registration, a public value
     without secrets). Until it answers, and if it cannot, the form is shown:
     open is the default, and in invite mode the server refuses a sign-up
     without a valid invite anyway. */
  const [regMode, setRegMode] = useState('open');
  useEffect(() => {
    let alive = true;
    api.get('/api/auth/registration')
      .then(({ data }) => { if (alive && data?.mode) setRegMode(data.mode); })
      .catch(() => {});
    return () => { alive = false; };
  }, []);
  const canRegister = regMode === 'open' || (!!invite && !inviteBad);
  const showForm = mode === 'login' || canRegister;

  const handleSubmit = (e) => { e.preventDefault(); once(signIn); };
  const signIn = async () => {
    setError('');
    try {
      let user;
      if (mode === 'login') {
        user = await login(email, password);
        if (user?.mfa_required) {
          setMfaToken(user.mfa_token);
          setMfaCode('');
          return;
        }
      } else {
        if (!name.trim()) { setError(t('auth_name_required')); return; }
        /* The server requires eight and answers a shorter one with a
           Pydantic array in English. Caught here so the requirement is
           stated in the pro's language, before the round trip. */
        if (password.length < 8) { setError(t('pw_too_short')); return; }
        if (!acceptedTerms || !acceptedPrivacy) {
          setError(t('auth_consent_required'));
          return;
        }
        user = await register(email, password, name, {
          accepted_terms: true,
          accepted_privacy: true,
          marketing_opt_in: marketingOptIn,
          policy_version: POLICY_VERSION,
          ...(invite ? { invite } : {}),
        });
        /* Open sign-up with an invite that could not be used (spent,
           expired): the account exists, only the link to the invitation
           is missing. Said once, on the way to the onboarding. */
        if (user?.invite_status === 'invalid') toast(t('w1t_invite_unused'));
      }
      if (!user.onboarding_complete) {
        navigate('/onboarding');
      } else {
        navigate(next || '/', { replace: !!next });
      }
    } catch (e) {
      setError(formatError(e));
    }
  };

  const submitMfa = (e) => { e.preventDefault(); once(sendCode); };
  const sendCode = async () => {
    setError('');
    try {
      const user = await loginMfa(mfaToken, mfaCode);
      if (user?.mfa_recovery_used) toast(t('w3a_recovery_used'));
      navigate(user?.onboarding_complete ? (next || '/') : '/onboarding', { replace: !!next });
    } catch (err) {
      /* An expired ticket (five minutes): back to the password. */
      if (err?.response?.status === 401 && /abgelaufen/.test(String(err?.response?.data?.detail || ''))) {
        setMfaToken('');
      }
      setError(formatError(err));
      setMfaCode('');
    }
  };

  return (
    <div className="min-h-screen bg-cream flex">
      {/* Left panel - branding */}
      <div className="hidden lg:flex lg:w-1/2 bg-teal-deep flex-col justify-between p-12 relative overflow-hidden">
        <div className="absolute inset-0 opacity-10">
          {[...Array(6)].map((_, i) => (
            <div key={i} className="absolute rounded-full border border-paper"
              style={{ width: `${(i+1)*120}px`, height: `${(i+1)*120}px`, top: '50%', left: '50%', transform: 'translate(-50%,-50%)' }} />
          ))}
        </div>
        <div className="relative flex items-center gap-3">
          <div className="w-10 h-10 bg-paper/20 rounded-[14px] flex items-center justify-center">
            <Hammer size={20} className="text-paper" strokeWidth={1.5} />
          </div>
          <span className="text-paper font-headings font-bold text-xl">ServiceMarket</span>
        </div>
        <div className="relative">
          {/* Was marketplace copy — "Europe's marketplace for local
              tradespeople" — beside three invented figures (50K+ verified
              pros, 200K+ jobs done, 4.8 average rating) and "Trusted by 200K+
              users". None of them are measurements of anything; they are the
              first thing a prospective customer reads, and they are not true.
              Replaced with what the product actually does. */}
          <h2 className="text-paper font-headings font-bold text-4xl leading-tight">
            {t('auth_hero_title')}
          </h2>
          <p className="text-paper/70 mt-4 text-lg">
            {t('auth_hero_subtitle')}
          </p>
          <ul className="mt-8 space-y-2 text-paper/70">
            {['auth_hero_point_1', 'auth_hero_point_2', 'einv_hero_point_3'].map((k) => (
              <li key={k} className="flex items-start gap-2">
                <span className="text-amber mt-0.5">·</span>{t(k)}
              </li>
            ))}
          </ul>
        </div>
        <p className="text-paper/40 text-xs relative">{t('auth_hero_footer')}</p>
      </div>

      {/* Right panel - form */}
      <div className="flex-1 flex items-center justify-center p-6">
        <div className="w-full max-w-md animate-slide-up">
          {/* Mobile logo */}
          <div className="flex items-center gap-2 mb-8 lg:hidden">
            <div className="w-8 h-8 bg-teal rounded-[14px] flex items-center justify-center">
              <Hammer size={16} className="text-paper" strokeWidth={1.5} />
            </div>
            <span className="font-headings font-bold text-lg text-ink">ServiceMarket</span>
          </div>

          <h1 className="text-3xl font-headings font-bold text-ink mb-1">
            {mode === 'login' ? t('auth_welcome') : t('auth_create_account')}
          </h1>
          {invitedAs && (
            <p className="mb-3 rounded-[12px] bg-teal-tint/50 border border-teal/20 px-3 py-2 text-[13px] text-teal-deep" data-testid="invite-banner">
              {t('pr_invite_banner').replace('{name}', invitedAs)}
            </p>
          )}
          <p className="text-ink-muted mb-8">
            {mode === 'login' ? t('auth_no_account') : t('auth_have_account')} {' '}
            <button
              type="button"
              onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setError(''); }}
              className="tap-44 text-teal font-semibold hover:underline"
              data-testid="toggle-auth-mode"
            >
              {mode === 'login' ? t('auth_sign_up') : t('auth_sign_in')}
            </button>
          </p>

          {mode === 'login' && location.search.includes('ended=1') && (
            <p role="status" className="mb-5 rounded-[14px] border border-sm-border bg-cream-soft px-4 py-3 text-sm text-ink" data-testid="session-ended-note">
              {t('sh_ended_note')}
            </p>
          )}

          {!showForm && (
            <div className="rounded-[14px] border border-sm-border bg-cream-soft p-4 space-y-2" data-testid="invite-only-note">
              <p className="font-semibold text-ink">{t('w1s_invite_only_title')}</p>
              {inviteBad && <p className="text-sm text-red-warn" data-testid="invite-invalid">{t('w1s_invite_invalid')}</p>}
              <p className="text-sm text-ink-soft leading-relaxed">{t('w1s_invite_only_body')}</p>
              <p className="text-sm">
                <a href={`mailto:${CONTACT_MAIL}`} className="text-teal font-semibold hover:underline" data-testid="invite-contact">
                  {t('w1s_invite_contact')}: {CONTACT_MAIL}
                </a>
              </p>
              <p className="text-xs text-ink-muted">{t('w1s_invite_have_link')}</p>
            </div>
          )}

          {showForm && mode === 'register' && regMode === 'open' && inviteBad && (
            <p className="mb-4 rounded-[12px] border border-sm-border bg-cream-soft px-3 py-2 text-[13px] text-ink-soft" data-testid="invite-invalid-open">
              {t('w1t_invite_bad_open')}
            </p>
          )}

          {mfaToken && (
            <form onSubmit={submitMfa} className="space-y-4" data-testid="mfa-login-form">
              <div>
                <p className="font-semibold text-ink">{t('w3a_login_title')}</p>
                <p className="text-sm text-ink-muted mt-1">{t('w3a_login_help')}</p>
              </div>
              <div>
                <label htmlFor="mfa-code" className="block text-sm font-medium text-ink mb-1.5">{t('w3a_code')}</label>
                <input id="mfa-code" className="sm-input font-mono tracking-widest" inputMode="text"
                       autoComplete="one-time-code" autoFocus value={mfaCode}
                       onChange={(e) => setMfaCode(cleanLoginCode(e.target.value))}
                       placeholder="123456" data-testid="mfa-login-code" />
              </div>
              {error && (
                <div className="bg-red-50 border border-red-200 rounded-[14px] px-4 py-3 text-sm text-red-warn" role="alert" data-testid="auth-error">
                  {error}
                </div>
              )}
              <button type="submit" disabled={loading || !codeReady(mfaCode)} className="btn-primary w-full py-3.5 mt-2"
                      data-testid="mfa-login-submit">
                {loading ? t('auth_signing_in') : t('auth_sign_in')}
                {!loading && <ArrowRight size={16} />}
              </button>
              <button type="button" className="block w-full min-h-[44px] text-center text-[13px] text-ink-muted hover:text-teal mt-1"
                      onClick={() => { setMfaToken(''); setMfaCode(''); setError(''); }} data-testid="mfa-login-back">
                {t('w3a_login_back')}
              </button>
            </form>
          )}

          {showForm && !mfaToken && (
          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === 'register' && (
              <div>
                <label className="block text-sm font-medium text-ink mb-1.5" htmlFor="auth-name">{t('auth_name')}</label>
                <input
                  id="auth-name" name="name" autoComplete="name"
                  type="text"
                  value={name}
                  onChange={e => setName(e.target.value)}
                  placeholder="Anna Müller"
                  className="sm-input"
                  required
                  data-testid="register-name-input"
                />
              </div>
            )}

            <div>
              <label className="block text-sm font-medium text-ink mb-1.5" htmlFor="auth-email">{t('auth_email')}</label>
              <input
                id="auth-email" name="email" autoComplete={mode === 'login' ? 'username' : 'email'} inputMode="email"
                autoCapitalize="none" autoCorrect="off" spellCheck={false}
                type="email"
                value={email}
                onChange={e => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="sm-input"
                required
                data-testid="auth-email-input"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-ink mb-1.5" htmlFor="auth-password">{t('auth_password')}</label>
              <div className="relative">
                <input
                  id="auth-password" name="password" autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                  autoCapitalize="none" autoCorrect="off" spellCheck={false}
                  type={showPw ? 'text' : 'password'}
                  value={password}
                  onChange={e => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="sm-input pr-12"
                  required
                  minLength={8}
                  aria-describedby={mode === 'register' ? 'pw-rule' : undefined}
                  data-testid="auth-password-input"
                />
                <button type="button" onClick={() => setShowPw(!showPw)}
                  aria-label={t(showPw ? 'sf_hide_pw' : 'sf_show_pw')} aria-pressed={showPw} data-testid="auth-show-password"
                  className="absolute right-1 top-1/2 -translate-y-1/2 w-11 h-11 grid place-items-center text-ink-muted hover:text-ink">
                  {showPw ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
              {mode === 'register' && (
                <p id="pw-rule" className="text-[12.5px] text-ink-muted mt-1">{t('pw_too_short')}</p>
              )}
            </div>

            {error && (
              <div className="bg-red-50 border border-red-200 rounded-[14px] px-4 py-3 text-sm text-red-warn" role="alert" data-testid="auth-error">
                {error}
              </div>
            )}

            {/* GDPR consent — required for registration only */}
            {mode === 'register' && (
              <div className="space-y-2.5 pt-2" data-testid="consent-checkboxes">
                <label className="flex items-start gap-2.5 min-h-[44px] py-1 text-[13px] text-ink-soft leading-relaxed cursor-pointer">
                  <input
                    type="checkbox"
                    checked={acceptedTerms}
                    onChange={(e) => setAcceptedTerms(e.target.checked)}
                    className="mt-0.5 h-5 w-5 accent-teal flex-shrink-0"
                    data-testid="consent-terms"
                  />
                  <span>
                    {t('auth_accept_prefix')}{' '}
                    <a href="/terms" target="_blank" rel="noopener noreferrer" className="tap-44 text-teal hover:underline font-medium">
                      {t('auth_terms_full')}
                    </a> *
                  </span>
                </label>
                <label className="flex items-start gap-2.5 min-h-[44px] py-1 text-[13px] text-ink-soft leading-relaxed cursor-pointer">
                  <input
                    type="checkbox"
                    checked={acceptedPrivacy}
                    onChange={(e) => setAcceptedPrivacy(e.target.checked)}
                    className="mt-0.5 h-5 w-5 accent-teal flex-shrink-0"
                    data-testid="consent-privacy"
                  />
                  <span>
                    {t('auth_accept_prefix')}{' '}
                    <a href="/privacy" target="_blank" rel="noopener noreferrer" className="tap-44 text-teal hover:underline font-medium">
                      {t('auth_privacy_full')}
                    </a> *
                  </span>
                </label>
                <label className="flex items-start gap-2.5 min-h-[44px] py-1 text-[13px] text-ink-soft leading-relaxed cursor-pointer">
                  <input
                    type="checkbox"
                    checked={marketingOptIn}
                    onChange={(e) => setMarketingOptIn(e.target.checked)}
                    className="mt-0.5 h-5 w-5 accent-teal flex-shrink-0"
                    data-testid="consent-marketing"
                  />
                  <span>{t('pa_marketing_optin')}</span>
                </label>
              </div>
            )}

            <button
              type="submit"
              disabled={loading || (mode === 'register' && (!acceptedTerms || !acceptedPrivacy))}
              className="btn-primary w-full py-3.5 mt-2"
              data-testid="auth-submit-button"
            >
              {loading
                ? (mode === 'login' ? t('auth_signing_in') : t('auth_creating'))
                : (mode === 'login' ? t('auth_sign_in') : t('auth_sign_up'))
              }
              {!loading && <ArrowRight size={16} />}
            </button>

            {/* There was no way back into an account at all: no reset, no
                token, and not even a link telling a locked-out user that
                recovery exists. */}
            {mode === 'login' && (
              <Link to="/forgot-password"
                    className="flex items-center justify-center min-h-[44px] text-[13px] text-ink-muted hover:text-teal mt-1"
                    data-testid="auth-forgot-link">
                {t('auth_forgot')}
              </Link>
            )}
          </form>
          )}

          {/* Demo credentials — development builds only.
              This shipped to production: three working logins printed on the
              public sign-in page, one of them an admin account. CRA sets
              NODE_ENV=production for `build`, so the block is compiled out of
              every deployed bundle rather than merely hidden. */}
          {process.env.NODE_ENV !== 'production' && (
            <div className="mt-6 p-4 bg-cream-soft rounded-[14px] border border-sm-border">
              <p className="text-xs font-semibold text-ink-muted mb-2 uppercase tracking-wide">{t('auth_demo_accounts')}</p>
              <div className="space-y-1 text-xs text-ink-soft">
                <p><span className="font-medium">Homeowner:</span> homeowner@test.com · Test123!</p>
                <p><span className="font-medium">Pro:</span> pro@test.com · Test123!</p>
              </div>
            </div>
          )}

          <p className="text-center text-[12.5px] leading-6 text-ink-muted mt-6">
            {t('auth_signup_agree')}{' '}
            <a href="/terms" target="_blank" rel="noopener noreferrer" className="tap-44 underline hover:text-ink">{t('auth_terms_link')}</a>{' '}{t('word_and')}{' '}
            <a href="/privacy" target="_blank" rel="noopener noreferrer" className="tap-44 underline hover:text-ink">{t('auth_privacy_link')}</a>
          </p>
        </div>
      </div>
    </div>
  );
}
