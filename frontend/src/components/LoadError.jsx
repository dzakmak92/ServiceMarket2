import React, { useEffect, useRef } from 'react';
import { CloudOff, RefreshCw } from 'lucide-react';
import { formatError, isOffline } from '../api/client';
import { useLang } from '../contexts/LangContext';

/**
 * Shown in place of a list or a figure that could not be loaded, so that a
 * failure never reads as a fact ("Heute ist frei", "Nichts überfällig", € 0).
 * It tries again by itself once the connection or the login is back.
 *
 * @param error    the error of the failed request
 * @param onRetry  loads again
 * @param title    what is missing; default "Das konnte nicht geladen werden."
 * @param compact  one line, for inside a card
 */
export default function LoadError({ error, onRetry, title, compact = false, className = '' }) {
  const { t } = useLang();
  const retry = useRef(onRetry);
  retry.current = onRetry;
  useEffect(() => {
    const again = () => retry.current?.();
    window.addEventListener('online', again);
    window.addEventListener('sm:session-back', again);
    return () => {
      window.removeEventListener('online', again);
      window.removeEventListener('sm:session-back', again);
    };
  }, []);

  const text = isOffline(error) ? t('sh_load_offline') : formatError(error);
  return (
    <div role="alert" data-testid="load-error"
         className={`${compact ? 'flex items-center gap-3 flex-wrap py-2' : 'card flex flex-col items-center text-center gap-2 py-6'} ${className}`}>
      {!compact && <CloudOff size={22} className="text-ink-muted" aria-hidden="true" />}
      <div className={compact ? 'flex-1 min-w-[12rem]' : ''}>
        <p className="font-semibold text-ink text-[15px]">{title || t('sh_load_title')}</p>
        <p className="text-[14px] text-ink-soft mt-0.5">{text}</p>
      </div>
      {onRetry && (
        <button type="button" onClick={() => onRetry()} className="btn-ghost !px-4 !py-2 min-h-[44px]" data-testid="load-retry">
          <RefreshCw size={15} aria-hidden="true" /> {t('sh_retry')}
        </button>
      )}
    </div>
  );
}
