import React from 'react';
import { CloudOff, Loader2, RotateCw } from 'lucide-react';
import { fmtDate } from '../../utils/money';
import { clockOf } from '../../utils/staff';

/**
 * The state of one answer of offline/useMyWork: loading, not loaded with a
 * way to try again, or shown from the phone with the time it is from.
 * `never` is the sentence for "no connection, and never loaded here".
 */
export default function Stale({ res, t, never, testid }) {
  if (!res.data) {
    if (res.loading) {
      return (
        <p className="flex items-center gap-2 text-[15px] text-ink-soft py-6" data-testid={`${testid}-loading`}>
          <Loader2 size={18} className="animate-spin" aria-hidden="true" /> {t('loading')}
        </p>
      );
    }
    return (
      <div className="rounded-[14px] border border-sm-border bg-paper p-4 mt-3" role="alert" data-testid={`${testid}-error`}>
        <p className="text-[15px] text-ink">{res.gone ? t('b5st_job_gone') : res.offline ? never : res.error}</p>
        {!res.gone && (
          <button type="button" className="btn-secondary mt-3 !min-h-[52px] !text-[15px]" onClick={res.reload} data-testid={`${testid}-retry`}>
            <RotateCw size={16} aria-hidden="true" />{t('ui_retry')}</button>
        )}
      </div>
    );
  }
  if (!res.error || res.loading) return null;
  return (
    <p className="flex items-center gap-2 text-[13.5px] text-ink-soft mt-1.5" role="status" data-testid={`${testid}-stale`}>
      {res.offline && <CloudOff size={15} className="flex-none" aria-hidden="true" />}
      <span>{t('b5wo_as_of', { time: `${fmtDate(res.at)}, ${clockOf(new Date(res.at))}` })}</span>
      <button type="button" onClick={res.reload} className="min-h-[44px] px-1 font-semibold text-teal underline underline-offset-2">{t('ui_retry')}</button>
    </p>
  );
}
