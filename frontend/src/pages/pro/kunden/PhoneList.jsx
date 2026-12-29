import React from 'react';
import { Link } from 'react-router-dom';
import { Mail, Phone, MapPin, MessageCircle, Plus } from 'lucide-react';
import { AZ, initials, firstLetter, taxOf, ago } from './kundenLogic';
import { mapsHref } from './contact';

const fmtEur = (n) => (Number(n) || 0).toLocaleString('de-AT', { maximumFractionDigits: 0 });

/** Jump to the first customer under a letter. */
export const toLetter = (l) => {
  const el = document.querySelector(`[data-letter="${l}"]`);
  if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
};

/**
 * The phone list as it was before the desk layout: one card per customer,
 * A–Z with letter heads, four ways to reach them and "Zur Kalkulation",
 * and the alphabet rail on the right.
 */
export default function PhoneList({ shown, letters, t, onEstimate }) {
  return (
    <div className="flex gap-1.5" data-testid="customer-list">
      <div className="min-w-0 flex-1">
        {shown.map((c, i) => {
          const tax = taxOf(c);
          const letter = firstLetter(c);
          const heads = i === 0 || firstLetter(shown[i - 1]) !== letter;
          const title = c.company_name || c.name;
          const maps = mapsHref(c);
          return (
            <React.Fragment key={c.id}>
              {heads && (
                <p data-letter={letter}
                   className="mb-1.5 ml-1 text-[10px] font-extrabold tracking-[.08em] text-teal">
                  {letter}
                </p>
              )}
              <div data-testid="customer-row"
                   className="mb-3 overflow-hidden rounded-[14px] border-[1.5px]
                              border-[#9dbcd8] bg-paper">
                <div className="flex items-center gap-3 px-3 pb-2.5 pt-3">
                  {/* A closed ring, not a gauge. The colour is the tax
                      treatment and nothing else, so it reads as a state
                      rather than as a proportion of something. */}
                  <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-full
                                    border-2 bg-paper text-[12.5px] font-extrabold
                                    ${tax.warn ? 'border-amber-text text-amber-text'
                                               : 'border-teal text-teal'}`}>
                    {initials(c)}
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <Link to={`/customers/${c.id}`} data-testid="customer-open"
                            className="min-w-0 flex-1 truncate text-[13.5px] font-extrabold
                                       text-ink hover:text-teal">
                        {title}
                      </Link>
                      <span className={`shrink-0 rounded-full px-1.5 py-[3px] text-[8.5px]
                                        font-extrabold
                                        ${tax.warn ? 'bg-amber/20 text-amber-text'
                                                   : 'bg-green-pos/15 text-green-text'}`}>
                        {tax.label}
                      </span>
                    </div>
                    <p className="truncate text-[10.5px] text-ink-muted">
                      {[t('contacts_jobs', { n: c.jobs_count ?? 0 }),
                        Number(c.lifetime_value) > 0
                          ? `${fmtEur(c.lifetime_value)} €` : null,
                        ago(c.last_job_at, t)].filter(Boolean).join(' · ')}
                    </p>
                  </div>
                </div>

                {/* Four ways to reach them, then the reason this screen
                    exists. The washes are 14 % — the strength /quotes
                    already draws its tabs at — so the action at the end
                    stays the strongest thing in the strip. */}
                <div className="flex items-center gap-1.5 border-t border-[#b9d0e4]
                                bg-row px-3 py-2">
                  <a href={c.phone ? `tel:${c.phone}` : undefined}
                     aria-disabled={!c.phone} aria-label={t('phone')}
                     className={`grid h-8 w-8 place-items-center rounded-full
                                 bg-green-pos/[.14] text-green-text
                                 ${c.phone ? '' : 'pointer-events-none opacity-40'}`}>
                    <Phone size={14} />
                  </a>
                  <a href={c.phone ? `sms:${c.phone}` : undefined}
                     aria-disabled={!c.phone} aria-label={t('contacts_message')}
                     className={`grid h-8 w-8 place-items-center rounded-full
                                 bg-teal/[.14] text-teal-deep
                                 ${c.phone ? '' : 'pointer-events-none opacity-40'}`}>
                    <MessageCircle size={14} />
                  </a>
                  <a href={c.email ? `mailto:${c.email}` : undefined}
                     aria-disabled={!c.email} aria-label={t('email')}
                     className={`grid h-8 w-8 place-items-center rounded-full
                                 bg-navy/[.14] text-navy
                                 ${c.email ? '' : 'pointer-events-none opacity-40'}`}>
                    <Mail size={14} />
                  </a>
                  <a href={maps}
                     target="_blank" rel="noreferrer"
                     aria-label={t('contacts_route')}
                     className={`grid h-8 w-8 place-items-center rounded-full
                                 bg-red-warn/[.14] text-[#8f2f3b]
                                 ${c.city || c.address ? '' : 'pointer-events-none opacity-40'}`}>
                    <MapPin size={14} />
                  </a>
                  <button type="button"
                          onClick={() => onEstimate(c)}
                          data-testid={`customer-to-estimate-${c.id}`}
                          className="ml-auto inline-flex h-9 items-center gap-1.5 rounded-full
                                     bg-teal/[.14] px-3.5 text-[10.5px] font-extrabold
                                     text-teal">
                    <Plus size={13} /> {t('contacts_to_estimate')}
                  </button>
                </div>
              </div>
            </React.Fragment>
          );
        })}
      </div>

      <div className="flex w-[17px] shrink-0 flex-col items-center justify-between py-0.5"
           data-testid="contacts-rail">
        {AZ.map((l) => (
          <button key={l} type="button" onClick={() => toLetter(l)}
                  disabled={!letters.has(l)}
                  className={`w-[17px] text-[9px] font-extrabold leading-none
                              ${letters.has(l) ? 'text-teal' : 'text-ink-faint/40'}`}>
            {l}
          </button>
        ))}
      </div>
    </div>
  );
}
