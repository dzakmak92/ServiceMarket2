import React, { useState } from 'react';
import { MailWarning, Loader2 } from 'lucide-react';
import api, { formatError } from '../api/client';
import { useAuth } from '../contexts/AuthContext';
import { useLang } from '../contexts/LangContext';
import { needsEmailVerification, resendOutcome } from '../utils/speedToLead';

/* One line under the app's top bar while the account's address is not
   confirmed (migration 100): until then enquiries arrive in the app only
   (the mail carries no personal data) and the website widget cannot be
   switched on. "Bestätigungs-Mail erneut senden" is limited by the server
   (a few an hour); its refusal is shown as it comes. */
export default function EmailVerifyBanner() {
  const { user, refreshUser } = useAuth();
  const { t } = useLang();
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState('');
  const [tone, setTone] = useState('info');
  if (!needsEmailVerification(user)) return null;

  const resend = async () => {
    setBusy(true); setNote('');
    try {
      const res = await api.post('/api/auth/resend-verification', null, { validateStatus: (s) => s < 500 });
      const out = resendOutcome(res.status, res.data);
      if (out === 'already') { await refreshUser(); return; }
      if (out === 'too_many') { setTone('warn'); setNote(formatError({ response: res })); return; }
      setTone(out === 'sent' ? 'info' : 'warn');
      setNote(t(out === 'sent' ? 'w2l_banner_sent' : 'w2l_banner_not_sent'));
    } catch (e) {
      setTone('warn'); setNote(formatError(e));
    } finally { setBusy(false); }
  };

  return (
    <div className="border-b bg-[#fbeee0] text-[#7a4a10] border-[#ecd2ad]" role="status" data-testid="email-verify-banner">
      <div className="page-container py-2 flex items-center gap-2 flex-wrap text-[13px] leading-5">
        <MailWarning size={15} aria-hidden="true" />
        <span className="font-semibold">{t('w2l_banner_text', { email: user.email })}</span>
        <button type="button" onClick={resend} disabled={busy}
                className="ml-auto inline-flex items-center gap-1 font-semibold underline underline-offset-2 disabled:opacity-60"
                data-testid="email-verify-resend">
          {busy && <Loader2 size={13} className="animate-spin" aria-hidden="true" />}
          {busy ? t('w2l_banner_sending') : t('w2l_banner_resend')}
        </button>
        {note && (
          <span className={`basis-full ${tone === 'warn' ? 'text-red-text' : ''}`} role="alert" data-testid="email-verify-note">
            {note}
          </span>
        )}
      </div>
    </div>
  );
}
