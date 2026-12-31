import React from 'react';
import { useNavigate } from 'react-router-dom';
import { LogOut } from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import { useLang } from '../../contexts/LangContext';
import { LANGUAGES } from '../../components/Header';
import { ChangePassword, LogoutEverywhere } from '../pro/einstellungen/AccountSecurity';
import { SetBox } from '../pro/einstellungen/ui';
import { count as queuedCount } from '../../offline/queue';
import { areaOf } from '../../utils/staff';

/* The own account of an employee: who and for whom, password, language and
   signing out. Name, role, phone and the end of the access belong to the
   business. */
export default function MeinKontoPage() {
  const { user, logout } = useAuth();
  const { t, lang, changeLang } = useLang();
  const navigate = useNavigate();
  const signOut = async () => {
    const waiting = await queuedCount(user?.id);
    if (waiting > 0 && !window.confirm(t('offline_logout_confirm', { n: waiting }))) return;
    await logout();
    navigate('/auth');
  };
  return (
    <div className="page-container max-w-2xl py-5 space-y-4" data-testid="staff-account">
      <h1 className="font-headings font-bold text-ink text-[26px] leading-8">{t('b5st_account')}</h1>
      <SetBox title={t('account')}>
        <p className="text-[15px] font-semibold text-ink break-words">{user?.staff?.name || user?.name}</p>
        <p className="text-[13.5px] text-ink-muted break-words">{user?.email}</p>
        <p className="text-[13.5px] text-ink-muted mt-1">
          {[t(`b5st_role_${areaOf(user)}`), user?.staff?.business_name].filter(Boolean).join(' · ')}
        </p>
        <p className="text-[12.5px] leading-[17px] text-ink-muted mt-2">{t('b5st_account_help')}</p>
      </SetBox>
      <SetBox title={t('side_language')}>
        <div className="flex flex-wrap gap-2" role="group" aria-label={t('side_language')}>
          {LANGUAGES.map((l) => (
            <button key={l.code} type="button" onClick={() => changeLang(l.code)} aria-pressed={lang === l.code}
                    data-testid={`staff-lang-${l.code}`}
                    className={`min-h-[56px] px-4 rounded-[12px] border text-[14px] font-semibold
                      ${lang === l.code ? 'bg-teal text-paper border-teal' : 'bg-paper text-ink-soft border-sm-border'}`}>
              {l.name}
            </button>
          ))}
        </div>
      </SetBox>
      <SetBox title={t('rse_box_security')}>
        <div className="space-y-4">
          <ChangePassword t={t} />
          <div className="pt-4 border-t border-sm-border"><LogoutEverywhere t={t} /></div>
          <div className="pt-4 border-t border-sm-border">
            <button type="button" className="btn-secondary !min-h-[56px] !text-[16px]" onClick={signOut} data-testid="staff-sign-out">
              <LogOut size={15} aria-hidden="true" />{t('nav_sign_out')}
            </button>
          </div>
        </div>
      </SetBox>
    </div>
  );
}
