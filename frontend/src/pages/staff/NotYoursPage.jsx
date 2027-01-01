import React from 'react';
import { Link } from 'react-router-dom';
import { Lock } from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import { useLang } from '../../contexts/LangContext';
import { homeFor } from '../../utils/staff';

/* A page of the business an employee has no access to, by a link or an old
   bookmark. It says so instead of jumping to the start page. */
export default function NotYoursPage() {
  const { t } = useLang();
  const { user } = useAuth();
  return (
    <div className="page-container max-w-md py-16 text-center" data-testid="staff-not-yours">
      <Lock size={28} className="mx-auto text-ink-muted" aria-hidden="true" />
      <h1 className="font-headings font-bold text-ink text-xl mt-3">{t('b5st_not_yours_title')}</h1>
      <p className="text-sm text-ink-muted mt-2">{t('b5st_err_not_allowed')}</p>
      <Link to={homeFor(user)} className="btn-primary inline-flex mt-5">{t('b5st_go_home')}</Link>
    </div>
  );
}
