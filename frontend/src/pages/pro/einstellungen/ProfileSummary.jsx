import React from 'react';
import { CheckCircle2, Star } from 'lucide-react';
import { Tag } from '../arbeit/ui';
import { LINE } from './ui';

/**
 * The business at a glance, at the top of "Betrieb": logo or initial, name,
 * PRO badge, trade and contact person, rating, the verified / licensed /
 * insured badges and three figures. It was the profile card of the old
 * left column; the figures are the same ones.
 */
export default function ProfileSummary({ t, name, sub, logoUrl, isPro, proProfile, testid = 'settings-profile-card' }) {
  const rating = Number(proProfile?.rating_avg) || 0;
  const reviewsCount = proProfile?.reviews_count || 0;
  const jobsDone = proProfile?.completed_jobs_count || 0;
  const yrs = proProfile?.years_experience || 0;
  const hr = proProfile?.hourly_rate || 0;
  const figs = [
    { k: 'done', label: t('done_short'), value: jobsDone },
    { k: 'exp', label: t('exp_short'), value: `${yrs} y` },
    { k: 'hr', label: t('hr_short'), value: `€${hr}` },
  ];
  return (
    <section className="bg-paper rounded-2xl min-w-0 flex flex-col md:flex-row md:items-stretch overflow-hidden"
             style={{ border: `1px solid ${LINE}` }} data-testid={testid}>
      <div className="flex items-center gap-4 px-[18px] py-4 flex-1 min-w-0">
        <span className="w-14 h-14 rounded-xl bg-[#f7ead2] grid place-items-center overflow-hidden shrink-0"
              style={{ border: `1px solid ${LINE}` }}>
          {logoUrl
            ? <img src={logoUrl} alt="" className="max-w-full max-h-full object-contain" />
            : <span className="text-ink font-headings font-bold text-2xl" aria-hidden="true">{(name || '?')[0]?.toUpperCase()}</span>}
        </span>
        <div className="min-w-0">
          <p className="flex items-center gap-2 flex-wrap">
            <b className="font-headings font-semibold text-[19px] leading-6 text-ink">{name || 'Your Business'}</b>
            {isPro && <span className="pro-badge">PRO</span>}
          </p>
          {sub && <p className="text-[13px] leading-[18px] text-ink-muted truncate">{sub}</p>}
          {(rating > 0 || proProfile?.is_verified || proProfile?.is_licensed || proProfile?.is_insured) && (
            <div className="flex items-center gap-1.5 mt-1.5 flex-wrap">
              {rating > 0 && (
                <span className="inline-flex items-center gap-1 text-[13px] mr-1">
                  <Star size={13} className="text-amber fill-amber" aria-hidden="true" />
                  <b className="font-semibold text-ink">{rating.toFixed(1)}</b>
                  <span className="text-ink-muted">({reviewsCount} {t('reviews_word')})</span>
                </span>
              )}
              {proProfile?.is_verified && <Tag tone="info"><CheckCircle2 size={11} className="inline -mt-px mr-1" />{t('pro_verified')}</Tag>}
              {proProfile?.is_licensed && <Tag tone="warn">{t('pro_licensed')}</Tag>}
              {proProfile?.is_insured && <Tag tone="ok">{t('pro_insured')}</Tag>}
            </div>
          )}
        </div>
      </div>
      <dl className="grid grid-cols-3 shrink-0 md:w-[330px] border-t md:border-t-0 md:border-l border-[#e6d6b8]">
        {figs.map((f) => (
          <div key={f.k} className="flex flex-col justify-center gap-px px-4 py-3 min-w-0 border-[#e6d6b8] [&:not(:first-child)]:border-l">
            <dt className="text-[12px] font-semibold text-ink-muted truncate">{f.label}</dt>
            <dd className="font-headings font-semibold text-[19px] leading-6 tabular-nums text-ink">{f.value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
