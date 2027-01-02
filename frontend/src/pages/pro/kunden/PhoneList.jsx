import React, { useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import { Tag } from '../arbeit/ui';
import { fmtEur, fmtEur0 } from '../../../utils/money';
import { AZ, initials, firstLetter, taxOf, ago, figOf, sums } from './kundenLogic';
import { nextText } from './FileView';
import { OutlineTag } from './ui';
import ContactStrip from './ContactStrip';
import { FROM_LIST } from './ListBack';

/** Jump to the first customer under a letter. */
export const toLetter = (l) => {
  const el = document.querySelector(`[data-letter="${l}"]`);
  if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
};

/* The rail ends where the bottom bar begins, also while the list still
   starts below the figures; where it gets too short it scrolls. */
function useRail() {
  const ref = useRef(null);
  useEffect(() => {
    const fit = () => {
      const el = ref.current;
      if (!el) return;
      const bar = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--tabbar-h')) || 0;
      el.style.height = `${Math.max(140, window.innerHeight - bar - 8 - Math.max(72, el.getBoundingClientRect().top))}px`;
    };
    fit();
    window.addEventListener('scroll', fit, { passive: true });
    window.addEventListener('resize', fit);
    return () => { window.removeEventListener('scroll', fit); window.removeEventListener('resize', fit); };
  });
  return ref;
}

/**
 * The phone list: one card per customer, A–Z with letter heads, what they
 * owe and what is next, four ways to reach them and "Kalkulation", and the
 * alphabet rail on the right, which stays on screen while the list scrolls.
 */
export default function PhoneList({ shown, figs, year, letters, t, onEstimate }) {
  const foot = sums(shown, figs);
  const rail = useRail();
  return (
    <div className="flex gap-1" data-testid="customer-list">
      <div className="min-w-0 flex-1">
        {shown.map((c, i) => {
          const tax = taxOf(c);
          const letter = firstLetter(c);
          const heads = i === 0 || firstLetter(shown[i - 1]) !== letter;
          const title = c.company_name || c.name;
          const f = figOf(figs, c.id);
          const next = nextText(f, t);
          const jobs = c.jobs_count ?? 0;
          return (
            <React.Fragment key={c.id}>
              {heads && (
                <p data-letter={letter}
                   className="mb-1.5 ml-1 scroll-mt-20 text-[12px] font-extrabold tracking-[.08em] text-teal">
                  {letter}
                </p>
              )}
              <div data-testid="customer-row"
                   className="mb-3 overflow-hidden rounded-[14px] border-[1.5px]
                              border-[#9dbcd8] bg-paper">
                <Link to={`/customers/${c.id}`} state={FROM_LIST} data-testid="customer-open"
                      className="flex items-start gap-3 px-3 pb-2.5 pt-3">
                  {/* A closed ring, not a gauge. The colour is the tax
                      treatment and nothing else, so it reads as a state
                      rather than as a proportion of something. */}
                  <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-full
                                    border-2 bg-paper text-[12.5px] font-extrabold
                                    ${tax.warn ? 'border-amber-text text-amber-text'
                                               : 'border-teal text-teal'}`}>
                    {initials(c)}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="flex items-center gap-2">
                      <b className="min-w-0 flex-1 truncate text-[14px] font-extrabold text-ink">{title}</b>
                      <span className={`shrink-0 rounded-full px-1.5 py-[2px] text-[12px] leading-4
                                        font-extrabold
                                        ${tax.warn ? 'bg-amber/20 text-amber-text'
                                                   : 'bg-green-pos/15 text-green-text'}`}>
                        {tax.label}
                      </span>
                    </span>
                    <span className="block truncate text-[12px] leading-[17px] text-ink-muted">
                      {[jobs === 1 ? t('contacts_job_one') : t('contacts_jobs', { n: jobs }),
                        Number(c.lifetime_value) > 0 ? fmtEur0(c.lifetime_value) : null,
                        ago(c.last_job_at, t)].filter(Boolean).join(' · ')}
                    </span>
                    {f.open > 0 && (
                      <span className={`block text-[12.5px] leading-[18px] font-bold ${f.overdue > 0 ? 'text-[#ab3c4a]' : 'text-ink'}`}
                            data-testid="customer-row-open">
                        {t('rsc_col_open')} {fmtEur(f.open)}{f.overdue > 0 && ` · ${t('rsc_overdue')}`}
                      </span>
                    )}
                    {(f.running > 0 || f.paid_year > 0) && (
                      <span className="block text-[12px] leading-[17px] text-ink-muted">
                        {[f.running > 0 ? `${t('rsc_col_running')} ${fmtEur(f.running)}` : null,
                          f.paid_year > 0 ? `${t('rsc_k_paid', { y: year })}: ${fmtEur(f.paid_year)}` : null]
                          .filter(Boolean).join(' · ')}
                      </span>
                    )}
                    {next && next.tone !== 'bad' && (
                      <span className="mt-1 flex items-center gap-1.5 min-w-0">
                        {next.tone === 'outline' ? <OutlineTag className="shrink-0">{next.label}</OutlineTag> : <Tag tone={next.tone} className="shrink-0">{next.label}</Tag>}
                        {next.sub && <span className="truncate text-[12px] text-ink-muted">{next.sub}</span>}
                      </span>
                    )}
                  </span>
                </Link>
                <ContactStrip c={c} t={t} onEstimate={onEstimate}
                              className="border-t border-[#b9d0e4] bg-row px-3 py-2" />
              </div>
            </React.Fragment>
          );
        })}
        {(foot.open > 0 || foot.running > 0 || foot.paid > 0) && (
          <div className="rounded-[14px] border border-rule bg-row px-3 py-2.5 text-[12.5px] text-ink" data-testid="kunden-sum">
            <b className="block mb-1">{t('rsc_sum', { n: shown.length })}</b>
            {[['rsc_col_open', foot.open], ['rsc_col_running', foot.running], [null, foot.paid]].map(([k, v]) => (
              <span key={k || 'paid'} className="flex justify-between gap-2 leading-5">
                <span>{k ? t(k) : t('rsc_k_paid', { y: year })}</span><b className="tabular-nums">{fmtEur(v)}</b>
              </span>
            ))}
          </div>
        )}
      </div>

      <nav ref={rail} className="sticky top-[72px] -mr-4 flex w-8 shrink-0 flex-col self-start overflow-y-auto overscroll-contain"
           style={{ scrollbarWidth: 'none' }}
           aria-label={t('rsc_az')} data-testid="contacts-rail">
        {AZ.map((l) => (
          <button key={l} type="button" onClick={() => toLetter(l)}
                  disabled={!letters.has(l)}
                  className={`w-8 shrink-0 grow basis-[18px] text-[12px] font-extrabold leading-none
                              ${letters.has(l) ? 'text-teal' : 'text-ink-faint/60'}`}>
            {l}
          </button>
        ))}
      </nav>
    </div>
  );
}
