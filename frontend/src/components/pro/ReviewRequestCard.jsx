import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Loader2, Star } from 'lucide-react';
import api from '../../api/client';
import useIsBoss from '../../hooks/useIsBoss';
import ReviewRequestDialog, { ReviewLog } from './ReviewRequestDialog';
import { failureOf, reasonText, reviewStep, showsReview } from './followupLogic';

/**
 * "Bewertung" in the job file, once the work is finished: ask for a review,
 * or what is missing for it (the acceptance, the link in the settings).
 * `onChanged` is told after the acceptance was recorded.
 */
export default function ReviewRequestCard({ job, t, onChanged, className = '' }) {
  const [draft, setDraft] = useState(null);
  const [failed, setFailed] = useState(null);
  const [open, setOpen] = useState(false);
  const boss = useIsBoss();
  const show = showsReview(job);
  const id = job?.id;

  const load = useCallback(async () => {
    setFailed(null);
    try { setDraft((await api.get(`/api/jobs/${id}/review-request`)).data); } catch (e) { setFailed(failureOf(e)); }
  }, [id]);
  useEffect(() => { setDraft(null); if (show) load(); }, [show, load, job?.abnahme_at]);

  // Before the migration ran there is nothing to offer.
  if (!show || failed?.code === 'not_ready') return null;
  const step = reviewStep(draft);

  return (
    <section className={`bg-paper rounded-2xl border border-sm-border px-4 py-3.5 grid gap-2.5 ${className}`} data-testid="review-card">
      <h2 className="flex items-center gap-2 text-[14px] font-semibold text-ink">
        <Star size={16} className="text-teal shrink-0" aria-hidden="true" />{t('b5jo_rev_card')}
      </h2>
      {failed && (
        <p role="alert" className="text-[13px] text-red-text">
          {reasonText(failed, t)}{' '}
          <button type="button" onClick={load} className="font-semibold underline underline-offset-2">{t('ui_retry')}</button>
        </p>
      )}
      {!draft && !failed && <Loader2 size={18} className="text-teal animate-spin" />}
      {draft && step === 'accept' && <Accept jobId={id} t={t} onDone={() => { load(); onChanged?.(); }} />}
      {draft && step === 'link' && (
        <p className="text-[13px] text-ink-muted">
          {/* The settings are the owner's; office staff is told who does it. */}
          {boss ? (
            <>
              {t('b5jo_ref_no_link')}{' '}
              <Link to="/settings?tab=about_me" className="font-semibold text-teal" data-testid="review-to-settings">{t('b5jo_to_settings')}</Link>
            </>
          ) : t('b5wo_review_link_owner')}
        </p>
      )}
      {draft && step === 'wait' && <p className="text-[13px] text-ink-muted">{reasonText(draft.refusal, t)}</p>}
      {draft && (step === 'ask' || step === 'asked') && (
        <>
          {draft.requests.length > 0
            ? <ReviewLog rows={draft.requests} t={t} />
            : <p className="text-[13px] text-ink-muted">{t('b5jo_rev_intro')}</p>}
          <button type="button" onClick={() => setOpen(true)} data-testid="review-open"
                  className="btn-secondary h-11 px-4 text-[14px] justify-self-start">
            {t(step === 'asked' ? 'b5jo_rev_again' : 'b5jo_rev_ask')}
          </button>
        </>
      )}
      {open && <ReviewRequestDialog jobId={id} t={t} onAsked={load} onClose={() => setOpen(false)} />}
    </section>
  );
}

/** Records the acceptance (POST /api/jobs/{id}/abnahme) when the customer
    did not sign online. */
function Accept({ jobId, t, onDone }) {
  const [name, setName] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const save = async (e) => {
    e.preventDefault();
    if (busy || name.trim().length < 2) return;
    setBusy(true); setError(null);
    try {
      await api.post(`/api/jobs/${jobId}/abnahme`, { signed_by: name.trim() });
      onDone();
    } catch (e2) { setError(failureOf(e2)); } finally { setBusy(false); }
  };
  return (
    <form onSubmit={save} className="grid gap-2" data-testid="review-accept">
      <p className="text-[13px] text-ink-muted">{t('b5jo_acc_intro')}</p>
      <div className="flex items-end gap-2">
        <label className="grid gap-1 min-w-0 flex-1 text-[13px] font-semibold text-ink-muted">
          {t('b5jo_acc_name')}
          <input className="input font-normal text-[15px]" value={name} maxLength={200} onChange={(e) => setName(e.target.value)} data-testid="review-accept-name" />
        </label>
        <button type="submit" className="btn-secondary h-11 px-4 text-[14px]" disabled={busy || name.trim().length < 2} data-testid="review-accept-save">
          {busy ? <Loader2 size={15} className="animate-spin" /> : t('b5jo_acc_save')}
        </button>
      </div>
      {error && <p role="alert" className="text-[13px] text-red-text">{reasonText(error, t)}</p>}
    </form>
  );
}
