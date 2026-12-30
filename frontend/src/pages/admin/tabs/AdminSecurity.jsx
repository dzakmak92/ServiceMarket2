import React, { useState } from 'react';
import { Download, KeyRound, Loader2, RefreshCw, ShieldCheck, ShieldAlert } from 'lucide-react';
import api, { formatError } from '../../../api/client';
import { useLang } from '../../../contexts/LangContext';
import { ACard, AdmHead, ATag, FRow, Loading } from '../ui';
import { cleanLoginCode, cleanTotp, codeReady, mfaUnavailableKey, recoveryText } from '../security';

/* Sicherheit (W3-ADMINSEC): the admin's own two-factor login.
   Set-up shows the secret, the otpauth link and its QR code; the first code
   switches it on and shows the ten recovery codes once. Switched on: how
   many recovery codes are left, a new set (needs a code from the app), and
   switching off (password and code). Server: routes/mfa_routes.py. */

function downloadCodes(codes) {
  const blob = new Blob([recoveryText(codes, new Date().toLocaleDateString('de-AT'))], { type: 'text/plain' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'servicemarket-wiederherstellungscodes.txt';
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function CodeInput({ value, onChange, testid, recovery = false, label }) {
  return (
    <input className="admin-input w-40 font-mono tracking-widest" inputMode={recovery ? 'text' : 'numeric'}
           autoComplete="one-time-code" value={value} aria-label={label} placeholder={recovery ? '123456 / ABCDE-FGHJK' : '123456'}
           onChange={(e) => onChange(recovery ? cleanLoginCode(e.target.value) : cleanTotp(e.target.value))}
           data-testid={testid} />
  );
}

export function RecoveryCodes({ codes, onDone, t }) {
  return (
    <ACard title={t('w3a_codes_title')} testid="mfa-recovery-codes">
      <p className="meta mb-2">{t('w3a_codes_once')}</p>
      <ul className="grid grid-cols-2 gap-1.5 font-mono text-[14px] mb-3" data-testid="mfa-recovery-list">
        {codes.map((c) => <li key={c} className="px-2 py-1 rounded bg-[color:var(--d-bg-2,#f4f1ea)]">{c}</li>)}
      </ul>
      <div className="flex gap-2 flex-wrap">
        <button type="button" className="admin-btn admin-btn-ghost admin-btn-sm" onClick={() => downloadCodes(codes)}
                data-testid="mfa-codes-download"><Download size={13} />{t('w3a_codes_download')}</button>
        <button type="button" className="admin-btn admin-btn-sm" onClick={onDone} data-testid="mfa-codes-done">
          {t('w3a_codes_saved')}
        </button>
      </div>
    </ACard>
  );
}

/** The two-factor status could not be loaded (network, server error): say
 *  so, keep the sections closed, offer to try again. */
export function MfaStatusError({ onRetry, t }) {
  return (
    <ACard title={t('w3a_card_title')} testid="mfa-status-error">
      <p className="errbox mb-3" role="alert">{t('w3a_status_error')}</p>
      <button type="button" className="admin-btn admin-btn-sm" onClick={onRetry} data-testid="mfa-status-retry">
        <RefreshCw size={13} />{t('w3a_retry')}
      </button>
    </ACard>
  );
}

/** The code prompt for a session that was not confirmed (step-up). */
export function MfaStepUp({ onDone, t }) {
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true); setError('');
    try {
      await api.post('/api/auth/mfa/verify', { code });
      onDone?.();
    } catch (err) {
      setError(formatError(err));
      setCode('');
    } finally { setBusy(false); }
  };
  return (
    <ACard title={t('w3a_stepup_title')} testid="mfa-step-up">
      <p className="meta mb-3">{t('w3a_stepup_body')}</p>
      <form className="flex items-center gap-2 flex-wrap" onSubmit={submit}>
        <CodeInput value={code} onChange={setCode} recovery label={t('w3a_code')} testid="mfa-step-up-code" />
        <button type="submit" className="admin-btn admin-btn-sm" disabled={busy || !codeReady(code)}
                data-testid="mfa-step-up-submit">
          {busy && <Loader2 size={12} className="animate-spin" />}{t('w3a_confirm')}
        </button>
      </form>
      {error && <p className="errbox mt-2" role="alert">{error}</p>}
    </ACard>
  );
}

export default function AdminSecurity({ status, reload, flash }) {
  const { t } = useLang();
  const [setup, setSetup] = useState(null);
  const [code, setCode] = useState('');
  const [codes, setCodes] = useState(null);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [pw, setPw] = useState('');
  const [offCode, setOffCode] = useState('');
  const [newCode, setNewCode] = useState('');

  const run = async (what, fn) => {
    setBusy(what); setError('');
    try { await fn(); } catch (e) { setError(formatError(e)); } finally { setBusy(''); }
  };

  const start = () => run('setup', async () => {
    const { data } = await api.post('/api/auth/mfa/setup');
    setSetup(data); setCode('');
  });
  const enable = (e) => {
    e.preventDefault();
    run('enable', async () => {
      const { data } = await api.post('/api/auth/mfa/enable', { code });
      setSetup(null); setCode(''); setCodes(data.recovery_codes || []);
      flash?.(t('w3a_enabled_flash'));
      await reload?.();
    });
  };
  const regenerate = (e) => {
    e.preventDefault();
    run('regen', async () => {
      const { data } = await api.post('/api/auth/mfa/recovery-codes', { code: newCode });
      setNewCode(''); setCodes(data.recovery_codes || []);
      await reload?.();
    });
  };
  const disable = (e) => {
    e.preventDefault();
    if (!window.confirm(t('w3a_off_confirm'))) return;
    run('off', async () => {
      await api.post('/api/auth/mfa/disable', { password: pw, code: offCode });
      setPw(''); setOffCode('');
      flash?.(t('w3a_disabled_flash'));
      await reload?.();
    });
  };

  if (!status) return <Loading />;

  return (
    <div className="contents" data-testid="admin-security">
      <AdmHead title={t('w3a_sec_title')} sub={t('w3a_sec_sub')} />
      {status.required && !status.enabled && (
        <p className="errbox" role="alert" data-testid="mfa-required-banner">
          <ShieldAlert size={14} className="inline mr-1" />{t('w3a_required_banner')}
        </p>
      )}
      {error && <p className="errbox" role="alert" data-testid="mfa-error">{error}</p>}

      {codes && <RecoveryCodes codes={codes} onDone={() => setCodes(null)} t={t} />}

      <ACard title={t('w3a_card_title')} testid="mfa-card"
             right={status.enabled
               ? <ATag tone="ok" testid="mfa-state"><ShieldCheck size={12} className="inline mr-1" />{t('w3a_on')}</ATag>
               : <ATag tone={status.required ? 'bad' : 'muted'} testid="mfa-state">{t('w3a_off')}</ATag>}>
        {!status.available ? (
          <p className="meta" data-testid="mfa-unavailable">
            {t(mfaUnavailableKey(status))}
          </p>
        ) : !status.enabled ? (
          !setup ? (
            <div className="flex items-start gap-3 flex-wrap">
              <p className="meta flex-1 min-w-[220px]">{t('w3a_intro')}</p>
              <button type="button" className="admin-btn admin-btn-sm" onClick={start} disabled={!!busy}
                      data-testid="mfa-setup-start">
                {busy === 'setup' ? <Loader2 size={12} className="animate-spin" /> : <KeyRound size={13} />}
                {t('w3a_setup')}
              </button>
            </div>
          ) : (
            <div className="space-y-3" data-testid="mfa-setup">
              <p className="meta">{t('w3a_scan')}</p>
              <div className="flex gap-4 flex-wrap items-start">
                {setup.qr_svg && (
                  <img src={setup.qr_svg} alt={t('w3a_qr_alt')} width={180} height={180}
                       className="border rounded bg-white" data-testid="mfa-qr" />
                )}
                <div className="min-w-0 flex-1 space-y-2">
                  <FRow label={t('w3a_secret')} hint={t('w3a_secret_hint')}>
                    <code className="font-mono text-[13px] break-all select-all" data-testid="mfa-secret">
                      {(setup.secret || '').replace(/(.{4})/g, '$1 ').trim()}
                    </code>
                  </FRow>
                  <a href={setup.otpauth_uri} className="text-[13px] underline" data-testid="mfa-otpauth">
                    {t('w3a_open_app')}
                  </a>
                </div>
              </div>
              <form className="flex items-center gap-2 flex-wrap" onSubmit={enable}>
                <CodeInput value={code} onChange={setCode} label={t('w3a_code')} testid="mfa-enable-code" />
                <button type="submit" className="admin-btn admin-btn-sm" disabled={!!busy || code.length !== 6}
                        data-testid="mfa-enable-submit">
                  {busy === 'enable' && <Loader2 size={12} className="animate-spin" />}{t('w3a_enable')}
                </button>
                <button type="button" className="admin-btn admin-btn-ghost admin-btn-sm" onClick={() => setSetup(null)}>
                  {t('w3a_cancel')}
                </button>
              </form>
            </div>
          )
        ) : (
          <div className="space-y-4">
            <p className="meta" data-testid="mfa-codes-left">
              {t('w3a_codes_left', { n: status.recovery_codes_left })}
            </p>
            <form className="flex items-center gap-2 flex-wrap" onSubmit={regenerate}>
              <span className="text-[13px] font-semibold min-w-[160px]">{t('w3a_new_codes')}</span>
              <CodeInput value={newCode} onChange={setNewCode} label={t('w3a_code')} testid="mfa-regen-code" />
              <button type="submit" className="admin-btn admin-btn-ghost admin-btn-sm"
                      disabled={!!busy || newCode.length !== 6} data-testid="mfa-regen-submit">
                {busy === 'regen' && <Loader2 size={12} className="animate-spin" />}{t('w3a_new_codes_btn')}
              </button>
            </form>
            <form className="flex items-center gap-2 flex-wrap" onSubmit={disable}>
              <span className="text-[13px] font-semibold min-w-[160px]">{t('w3a_off_title')}</span>
              <input type="password" className="admin-input w-44" value={pw} onChange={(e) => setPw(e.target.value)}
                     autoComplete="current-password" placeholder={t('w3a_password')} aria-label={t('w3a_password')}
                     data-testid="mfa-off-password" />
              <CodeInput value={offCode} onChange={setOffCode} recovery label={t('w3a_code')} testid="mfa-off-code" />
              <button type="submit" className="admin-btn admin-btn-ghost admin-btn-sm"
                      disabled={!!busy || !pw || !codeReady(offCode)} data-testid="mfa-off-submit">
                {busy === 'off' && <Loader2 size={12} className="animate-spin" />}{t('w3a_off_btn')}
              </button>
            </form>
            {status.required && <p className="meta">{t('w3a_off_required_note')}</p>}
          </div>
        )}
      </ACard>
    </div>
  );
}
