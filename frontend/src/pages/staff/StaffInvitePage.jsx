import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Hammer, KeyRound, Loader2 } from 'lucide-react';
import api, { formatError } from '../../api/client';
import { useAuth } from '../../contexts/AuthContext';
import { useLang } from '../../contexts/LangContext';
import { LANGUAGES } from '../../components/Header';
import { homeFor } from '../../utils/staff';

/**
 * /einladung?token=…: an invited employee sets a password and is signed in.
 *
 * Public, because whoever opens it has no account yet. Which business and
 * which name is only told to the holder of the link. The link works once;
 * afterwards the person signs in on the normal page.
 */
export default function StaffInvitePage() {
  const { t, lang, changeLang } = useLang();
  const { user, acceptInvite } = useAuth();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const token = (params.get('token') || '').trim();
  const [invite, setInvite] = useState(null);
  const [checking, setChecking] = useState(!!token);
  const [bad, setBad] = useState(null);             // { text, again }
  const [tries, setTries] = useState(0);
  const [email, setEmail] = useState('');
  const [pw, setPw] = useState('');
  const [again, setAgain] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!token) return undefined;
    let live = true;
    setChecking(true); setBad(null);
    api.post('/api/auth/staff-invite/check', { token })
      .then((r) => { if (live) setInvite(r.data); })
      .catch((e) => {
        if (!live) return;
        // Too short to be a link of ours (422) reads as an invalid one.
        const s = e?.response?.status;
        setBad(s === 422 ? { text: null } : { text: formatError(e), again: !s || s >= 500 });
      })
      .finally(() => { if (live) setChecking(false); });
    return () => { live = false; };
  }, [token, tries]);

  const submit = async (e) => {
    e.preventDefault();
    if (pw.length < 8) { setError(t('pw_too_short')); return; }
    if (pw !== again) { setError(t('pw_mismatch')); return; }
    setBusy(true); setError('');
    try {
      const me = await acceptInvite({ token, password: pw, lang, ...(invite.email ? {} : { email: email.trim().toLowerCase() }) });
      navigate(homeFor(me), { replace: true });
    } catch (x) {
      setError(formatError(x));
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-cream flex items-center justify-center p-6">
      <div className="w-full max-w-md" data-testid="staff-invite-page">
        <div className="flex items-center gap-2 mb-6 justify-center">
          <div className="w-8 h-8 bg-teal rounded-[14px] flex items-center justify-center">
            <Hammer size={16} className="text-paper" strokeWidth={1.5} />
          </div>
          <span className="font-headings font-bold text-lg text-ink">
            Service<span className="text-teal">Market</span>
          </span>
        </div>

        <div className="card-lg">
          {checking ? (
            <p className="flex items-center justify-center gap-2 py-6 text-sm text-ink-muted" data-testid="staff-invite-loading">
              <Loader2 size={16} className="animate-spin" /> {t('loading')}
            </p>
          ) : !invite ? (
            <div className="text-center py-4" data-testid="staff-invite-bad">
              <h1 className="font-headings font-bold text-ink text-xl">{t('b5st_inv_bad_title')}</h1>
              <p className="text-sm text-ink-muted mt-2">{bad?.text || t('b5st_inv_invalid')}</p>
              {bad?.again && (
                <button type="button" className="btn-secondary mt-4" onClick={() => setTries((n) => n + 1)}>{t('ui_retry')}</button>
              )}
              <Link to="/auth" className="btn-ghost text-sm mt-4 inline-flex">{t('auth_back_to_signin')}</Link>
            </div>
          ) : (
            <form onSubmit={submit} className="space-y-4" data-testid="staff-invite-accept">
              <div>
                <h1 className="font-headings font-bold text-ink text-2xl break-words">
                  {t('b5st_inv_hello', { name: invite.name })}
                </h1>
                <p className="text-sm text-ink-muted mt-1">{t('b5st_inv_intro', { business: invite.business_name })}</p>
                <p className="text-sm text-ink-muted mt-1">{t(`b5st_inv_role_${invite.role}`)}</p>
              </div>
              {user && (
                <p className="text-sm rounded-xl p-3 bg-[#fbebcb] text-amber-text" data-testid="staff-invite-signed-in">
                  {t('b5st_inv_signed_in', { name: user.name || user.email })}
                </p>
              )}
              <div>
                <label htmlFor="inv-email" className="block text-sm font-medium text-ink mb-1.5">{t('email')}</label>
                <input id="inv-email" type="email" autoComplete="username" required readOnly={!!invite.email}
                       className={`sm-input w-full ${invite.email ? 'opacity-70' : ''}`} value={invite.email || email}
                       onChange={(e) => setEmail(e.target.value)} data-testid="staff-invite-email" />
                {!invite.email && <p className="text-xs text-ink-muted mt-1">{t('b5st_inv_email_help')}</p>}
              </div>
              <div>
                <label htmlFor="inv-pw" className="block text-sm font-medium text-ink mb-1.5">{t('b5st_inv_pw')}</label>
                <input id="inv-pw" type="password" autoComplete="new-password" required className="sm-input w-full"
                       value={pw} onChange={(e) => setPw(e.target.value)} data-testid="staff-invite-pw" />
              </div>
              <div>
                <label htmlFor="inv-pw2" className="block text-sm font-medium text-ink mb-1.5">{t('pw_repeat')}</label>
                <input id="inv-pw2" type="password" autoComplete="new-password" required className="sm-input w-full"
                       value={again} onChange={(e) => setAgain(e.target.value)} data-testid="staff-invite-pw2" />
              </div>
              {error && <p className="text-sm text-red-warn" role="alert" data-testid="staff-invite-error">{error}</p>}
              <button type="submit" disabled={busy} className="btn-primary w-full py-3" data-testid="staff-invite-submit">
                {busy ? <Loader2 size={16} className="animate-spin" /> : <KeyRound size={16} />}
                {t('b5st_inv_submit')}
              </button>
              <p className="text-xs text-ink-muted">
                {t('b5st_inv_privacy')} <Link to="/privacy" className="underline">{t('b5st_inv_privacy_link')}</Link>
              </p>
            </form>
          )}
        </div>

        <div className="flex justify-center gap-1 mt-4" role="group" aria-label={t('lang_label')}>
          {LANGUAGES.map((l) => (
            <button key={l.code} type="button" onClick={() => changeLang(l.code)} aria-pressed={lang === l.code} title={l.name}
                    className={`min-h-[40px] min-w-[44px] rounded-full text-[13px] font-semibold ${lang === l.code ? 'bg-teal text-paper' : 'text-ink-soft'}`}>
              {l.label}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
