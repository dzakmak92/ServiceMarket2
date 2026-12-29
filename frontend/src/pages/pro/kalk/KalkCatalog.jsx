import React, { useState } from 'react';
import { Check, ChevronDown, Plus } from 'lucide-react';
import { LINE } from '../arbeit/ui';

/**
 * The catalogue column of the desktop calculator (design screen 06, left):
 * this trade's templates under their sections, or the search's matches as
 * one list. A click puts the template into the calculation (ticked and
 * opened in the middle column) or, when it is already in, shows it there.
 * Nothing is priced here; `onPick` is EstimateCards' own toggle/open.
 *
 * `groups`: [{ key, label, rows: [job] }]; `ticked(jobKey)`: in the
 * calculation; `tradeTag(job)`: the trade's name when it is not this one.
 */
export default function KalkCatalog({ head, groups, ticked, onPick, tradeTag, unit, t,
                                      searching = false }) {
  const [shut, setShut] = useState(() => new Set());
  const flip = (k) => setShut((s) => {
    const n = new Set(s);
    if (n.has(k)) n.delete(k); else n.add(k);
    return n;
  });
  const rows = groups.reduce((n, g) => n + g.rows.length, 0);
  return (
    <aside className="bg-paper rounded-xl overflow-hidden flex flex-col lg:sticky lg:top-[80px] lg:max-h-[calc(100vh-96px)]"
           style={{ border: `1px solid ${LINE}` }} data-testid="rsk-catalog">
      <div className="p-3 grid grid-cols-[minmax(0,1fr)] gap-2 flex-none" style={{ borderBottom: `1px solid ${LINE}` }}>{head}</div>
      <div className="overflow-y-auto pb-1.5 [scrollbar-width:thin]">
        {searching && rows === 0 && (
          <p className="px-3 py-4 text-[12.5px] text-ink-muted" data-testid="estimate-search-none">
            {t('est_search_none')}
          </p>
        )}
        {groups.map((g) => {
          const open = !shut.has(g.key);
          const named = g.key !== '_all' && g.key !== '_match';
          return (
            <div key={g.key} style={{ borderBottom: `1px solid ${LINE}` }} data-testid={`rsk-cat-group-${g.key}`}>
              {named && (
                <button type="button" onClick={() => flip(g.key)} aria-expanded={open}
                        className="w-full flex items-center justify-between gap-1.5 px-3 py-2 text-left text-[12.5px] font-semibold text-ink hover:bg-[#fcf6ea]">
                  <span className="min-w-0 truncate">{g.label}</span>
                  <span className="flex items-center gap-1 text-[11.5px] font-medium text-ink-muted shrink-0">
                    {g.rows.length}
                    <ChevronDown size={14} aria-hidden="true"
                                 className={`transition-transform duration-ui ${open ? 'rotate-180' : ''}`} />
                  </span>
                </button>
              )}
              {open && g.rows.map((j) => {
                const on = ticked(j.key);
                const tag = tradeTag(j);
                return (
                  <button key={`${g.key}/${j.key}`} type="button" onClick={() => onPick(j)}
                          data-testid={`rsk-cat-${j.key}`} data-on={on ? '1' : '0'}
                          title={on ? t('rsk_cat_in') : t('rsk_cat_add')}
                          className={`w-full grid grid-cols-[14px_minmax(0,1fr)] items-start gap-x-[7px] gap-y-px px-3 py-[5px] text-left text-[12.5px] leading-4 hover:bg-[#f7ead2] ${
                            on ? 'text-ink-muted' : 'text-ink'}`}>
                    {on
                      ? <Check size={14} className="mt-px text-green-pos" aria-hidden="true" />
                      : <Plus size={14} className="mt-px text-teal" aria-hidden="true" />}
                    <span className="min-w-0 font-medium">
                      {j.label || j.label_de}
                      {tag && (
                        <span className="ml-1 inline-flex items-center rounded bg-teal/10 px-1 text-[10.5px] font-semibold text-teal-deep">{tag}</span>
                      )}
                    </span>
                    <span className="col-start-2 text-[11.5px] text-ink-muted tabular-nums whitespace-nowrap truncate">
                      {j.market_band ? `${j.market_band[0]}–${j.market_band[1]} €/${unit(j.unit)}` : ''}
                      {j.site_visit_required && <span className="text-red-warn"> · {t('est_site_visit')}</span>}
                    </span>
                  </button>
                );
              })}
            </div>
          );
        })}
      </div>
    </aside>
  );
}
