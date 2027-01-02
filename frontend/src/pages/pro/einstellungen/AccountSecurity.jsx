import React, { useState } from 'react';
import { KeyRound, Loader2, LogOut } from 'lucide-react';
import api, { errorText, formatError } from '../../../api/client';
import useUnsavedGuard from '../../../hooks/useUnsavedGuard';
import { useAuth } from '../../../contexts/AuthContext';

/* Moved here from ProSettingsPage unchanged in behaviour. */

/* For the lost phone or the shared computer: ends every session of this
   account, this one included, by bumping its token version on the server. */
export function LogoutEverywhere({ t }) {
  const { logout } = useAuth();
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const run = async () => {
    setBusy(true);
    setError('');
    try {
      await api.post('/api/auth/logout-all');
      await logout().catch(() => {});
      window.location.assign('/auth');
    } catch (e) {
      setError(formatError(e) || t('generic_error'));
      setBusy(false);
    }
  };

  return (
    <div data-testid="logout-everywhere">
      <p className="text-[13px] leading-[18px] text-ink-muted mb-2">{t('sec_logout_all_hint')}</p>
      {!confirming ? (
        <button type="button" className="btn-ghost" onClick={() => setConfirming(true)}
                data-testid="logout-everywhere-open">
          <LogOut size={14} /> {t('sec_logout_all')}
        </button>
      ) : (
        <div className="flex flex-wrap gap-2">
          <button type="button" className="btn-primary" disabled={busy} onClick={run}
                  data-testid="logout-everywhere-confirm">
            {busy ? <Loader2 size={14} className="animate-spin" /> : <LogOut size={14} />}
            {t('sec_logout_all_confirm')}
          </button>
          <button type="button" className="btn-ghost" disabled={busy} onClick={() => setConfirming(false)}>
            {t('cancel')}
          </button>
        </div>
      )}
      {error && <p className="mt-2 text-xs text-red-warn" role="alert">{error}</p>}
    </div>
  );
}

/**
 * Change your own password.
 *
 * There was no way to do this and no way to reset a forgotten one: no
 * endpoint, no token, nothing on any screen. A password could never be
 * rotated after a leak, and forgetting it meant permanent lockout from your
 * own invoices, tax year and customers.
 *
 * Password reset still does not exist, because it needs an email rail to
 * deliver the token and there is not one yet. This covers the case that can
 * be covered today: you are logged in and want a different password.
 */
export function ChangePassword({ t }) {
  const [open, setOpen] = useState(false);
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [again, setAgain] = useState('');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  useUnsavedGuard(open && !!(current || next || again));

  const submit = async () => {
    setMsg(null);
    if (next.length < 8) return setMsg({ bad: true, text: t('pw_too_short') });
    if (next !== again) return setMsg({ bad: true, text: t('pw_mismatch') });
    setBusy(true);
    try {
      const { data } = await api.post('/api/auth/change-password', {
        current_password: current, new_password: next,
      });
      // The server ends every other session on a change; say so in the
      // reader's language rather than echoing its German note.
      setMsg({ bad: false, text: data.other_sessions_ended
        ? `${t('pw_changed')} ${t('sec_pw_others_signed_out')}`
        : t('pw_changed') });
      setCurrent(''); setNext(''); setAgain('');
    } catch (e) {
      setMsg({ bad: true, text: errorText(e, t('generic_error')) });
    } finally { setBusy(false); }
  };

  return (
    <div data-testid="change-password">
      {!open ? (
        <button type="button" className="btn-ghost" onClick={() => setOpen(true)}
                data-testid="change-password-open">
          <KeyRound size={14} /> {t('pw_change')}
        </button>
      ) : (
        <div className="space-y-3">
          <p className="text-sm font-semibold text-ink">{t('pw_change')}</p>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {[['pw-current', t('pw_current'), current, setCurrent, 'current-password'],
              ['pw-new', t('pw_new'), next, setNext, 'new-password'],
              ['pw-again', t('pw_repeat'), again, setAgain, 'new-password']].map(
              ([id, label, val, set, ac]) => (
                <div key={id} className="min-w-0">
                  <label htmlFor={id} className="block text-[12.5px] font-semibold text-ink-muted mb-1">
                    {label}
                  </label>
                  <input id={id} type="password" autoComplete={ac} className="sm-input w-full"
                         value={val} onChange={(e) => set(e.target.value)}
                         data-testid={id} />
                </div>
              ))}
          </div>
          {msg && (
            <p role={msg.bad ? 'alert' : 'status'} className={`text-[13px] ${msg.bad ? 'text-red-warn' : 'text-green-text'}`}
               data-testid="change-password-msg">{msg.text}</p>
          )}
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn-primary" disabled={busy || !current || !next}
                    onClick={submit} data-testid="change-password-submit">
              {busy ? <Loader2 size={14} className="animate-spin" /> : <KeyRound size={14} />}
              {t('btn_save')}
            </button>
            <button type="button" className="btn-ghost" onClick={() => { setOpen(false); setMsg(null); setCurrent(''); setNext(''); setAgain(''); }}>
              {t('cancel')}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
