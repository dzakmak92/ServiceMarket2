import React from 'react';
import { Phone, Mail, Globe, ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight, ArrowDown, Star, CalendarClock, UserRound, LayoutTemplate } from 'lucide-react';
import { WebBadge, StatusBadge, FitPill, fmt, fmtDate, STATUS, isoDay } from './lib';

const SORTS = [
  ['fit', 'Best fit'], ['web', 'Weakest website'], ['reviews', 'Most reviews'], ['rating', 'Best rated'],
  ['name', 'Name'], ['city', 'Town'], ['follow_up', 'Follow-up date'], ['activity', 'Last activity'], ['newest', 'Newest'],
  ['priority', 'Priority'],
];

/* Page numbers around the current one, with the first and last always in
   reach: 1 … 4 5 [6] 7 8 … 85 */
function pageList(page, pages) {
  const out = [];
  const from = Math.max(1, page - 2);
  const to = Math.min(pages, page + 2);
  if (from > 1) out.push(1);
  if (from > 2) out.push('…a');
  for (let i = from; i <= to; i += 1) out.push(i);
  if (to < pages - 1) out.push('…b');
  if (to < pages) out.push(pages);
  return out;
}

function Pager({ page, pages, total, perPage, setPage, testid }) {
  if (!total) return null;
  const first = (page - 1) * perPage + 1;
  const last = Math.min(total, page * perPage);
  const btn = 'h-9 min-w-[36px] px-2 rounded-full border text-[12.5px] font-semibold inline-flex items-center justify-center disabled:opacity-30';
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2.5 text-[12.5px] text-ink-soft" data-testid={testid}>
      <span><b className="text-ink tabular-nums">{fmt(first)}–{fmt(last)}</b> of {fmt(total)}</span>
      {pages > 1 && (
        <div className="flex items-center gap-1">
          <button disabled={page <= 1} onClick={() => setPage(1)} aria-label="First page" className={`${btn} hidden sm:inline-flex border-sm-border hover:border-ink-muted`}><ChevronsLeft size={15} /></button>
          <button disabled={page <= 1} onClick={() => setPage(page - 1)} aria-label="Previous page" className={`${btn} border-sm-border hover:border-ink-muted`}><ChevronLeft size={15} /><span className="hidden sm:inline ml-0.5">Back</span></button>
          {pageList(page, pages).map((n) => (typeof n === 'string'
            ? <span key={n} className="px-0.5 text-ink-muted">…</span>
            : (
              <button key={n} onClick={() => setPage(n)} aria-current={n === page ? 'page' : undefined}
                className={`${btn} tabular-nums ${n === page ? 'bg-ink text-paper border-ink' : 'border-sm-border text-ink hover:border-ink-muted'} ${Math.abs(n - page) > 1 && n !== 1 && n !== pages ? 'hidden sm:inline-flex' : ''}`}>{fmt(n)}</button>
            )))}
          <button disabled={page >= pages} onClick={() => setPage(page + 1)} aria-label="Next page" className={`${btn} border-sm-border hover:border-ink-muted`}><span className="hidden sm:inline mr-0.5">Next</span><ChevronRight size={15} /></button>
          <button disabled={page >= pages} onClick={() => setPage(pages)} aria-label="Last page" className={`${btn} hidden sm:inline-flex border-sm-border hover:border-ink-muted`}><ChevronsRight size={15} /></button>
        </div>
      )}
    </div>
  );
}

export default function ProspectTable({
  data, loading, sort, setSort, page, setPage, perPage, catLabel, onPick, selectedId,
  checked, setChecked, onBulk, areaOnly, setAreaOnly,
}) {
  const rows = data?.rows || [];
  const total = data?.total || 0;
  const pages = Math.max(1, Math.ceil(total / perPage));
  const allOn = rows.length > 0 && rows.every((r) => checked.includes(r.id));
  const toggleAll = () => setChecked(allOn ? checked.filter((id) => !rows.some((r) => r.id === id)) : [...new Set([...checked, ...rows.map((r) => r.id)])]);
  const toggle = (id) => setChecked(checked.includes(id) ? checked.filter((x) => x !== id) : [...checked, id]);

  return (
    <div className="bg-paper rounded-[16px] border border-sm-border overflow-hidden" data-testid="prospector-table">
      <div className="px-3 py-2.5 border-b border-sm-border space-y-2">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
          <div className="text-[13px] text-ink">
            <span className="font-bold tabular-nums">{fmt(total)}</span> <span className="text-ink-soft">businesses</span>
          </div>
          <label className="inline-flex items-center gap-1.5 text-[12px] text-ink-soft cursor-pointer" title="Only list what the map is showing right now">
            <input type="checkbox" checked={areaOnly} onChange={() => setAreaOnly(!areaOnly)} className="accent-[#2d6a7f] w-4 h-4" />
            Only what's on the map
          </label>
          <div className="flex-1" />
          <label className="inline-flex items-center gap-1.5 text-[12px] text-ink-soft">
            <ArrowDown size={13} />Sort
            <select value={sort} onChange={(e) => { setSort(e.target.value); setPage(1); }} data-testid="prospector-sort"
              className="h-9 rounded-full border border-sm-border bg-paper px-2.5 text-ink text-[12.5px] font-medium">
              {SORTS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
            </select>
          </label>
        </div>
        {checked.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 text-[12px] rounded-[12px] bg-teal-tint/40 px-2.5 py-2" data-testid="bulk-bar">
            <span className="font-semibold text-ink mr-1">{checked.length} selected – change all:</span>
            <select defaultValue="" onChange={(e) => { if (e.target.value) { onBulk({ status: e.target.value }); e.target.value = ''; } }}
              className="h-8 rounded-full border border-sm-border bg-paper px-2 text-ink">
              <option value="">Stage…</option>
              {Object.entries(STATUS).map(([k, st]) => <option key={k} value={k}>{st.label}</option>)}
            </select>
            <select defaultValue="" onChange={(e) => { if (e.target.value !== '') { onBulk({ priority: Number(e.target.value) }); e.target.value = ''; } }}
              className="h-8 rounded-full border border-sm-border bg-paper px-2 text-ink">
              <option value="">Priority…</option><option value="3">High ★★★</option><option value="2">Medium ★★</option><option value="1">Low ★</option><option value="0">None</option>
            </select>
            <select defaultValue="" onChange={(e) => { if (e.target.value) { onBulk(e.target.value === 'clear' ? { clear_follow_up: true } : { next_follow_up: isoDay(Number(e.target.value)) }); e.target.value = ''; } }}
              className="h-8 rounded-full border border-sm-border bg-paper px-2 text-ink">
              <option value="">Follow up…</option><option value="1">Tomorrow</option><option value="3">In 3 days</option>
              <option value="7">In a week</option><option value="14">In 2 weeks</option><option value="clear">Clear date</option>
            </select>
            <button className="h-8 px-2.5 rounded-full text-ink-soft hover:text-ink font-semibold" onClick={() => setChecked([])}>Unselect</button>
          </div>
        )}
      </div>

      <div className="border-b border-sm-border"><Pager page={page} pages={pages} total={total} perPage={perPage} setPage={setPage} testid="pager-top" /></div>

      {/* Phones: one card per business, nothing scrolls sideways. */}
      <ul className={`md:hidden divide-y divide-sm-border ${loading ? 'opacity-50' : ''}`} data-testid="prospect-cards">
        {rows.map((r) => {
          const due = r.next_follow_up && r.next_follow_up <= isoDay();
          return (
            <li key={r.id} className={`flex gap-2.5 px-3 py-3 ${r.id === selectedId ? 'bg-teal-tint/40' : ''} ${r.do_not_contact ? 'opacity-50' : ''}`}>
              <input type="checkbox" checked={checked.includes(r.id)} onChange={() => toggle(r.id)} className="accent-[#2d6a7f] w-4 h-4 mt-1 shrink-0" aria-label={`Select ${r.name}`} />
              <button onClick={() => onPick(r.id)} className="flex-1 min-w-0 text-left" data-testid="prospect-card">
                <div className="flex items-start gap-2">
                  <div className="flex-1 min-w-0">
                    <div className="font-semibold text-ink text-[14px] leading-snug break-words">
                      {r.priority > 0 && <span className="text-amber-deep text-[11px] mr-1">{'★'.repeat(r.priority)}</span>}
                      {r.name}
                    </div>
                    <div className="text-[12px] text-ink-muted truncate">{r.ref_code && <span className="font-mono text-[10.5px] text-ink-muted bg-cream-soft border border-sm-border rounded px-1 py-px mr-1 whitespace-nowrap" data-testid="ref-code">{r.ref_code}</span>}{catLabel(r.category_key)} · {r.city || '–'} {r.country}</div>
                  </div>
                  <span className="flex flex-col items-center shrink-0" title="How well they fit ServiceMarket, 0–100">
                    <FitPill fit={r.fit} /><span className="text-[9.5px] uppercase tracking-wider text-ink-muted mt-0.5">fit</span>
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-1.5 mt-1.5">
                  <StatusBadge status={r.status} />
                  <WebBadge label={r.web_label} score={r.web_score} small />
                  {r.rating ? <span className="text-[11px] text-ink-soft inline-flex items-center gap-0.5"><Star size={10} className="text-amber-deep" fill="currentColor" />{r.rating.toFixed(1)} ({fmt(r.review_count)})</span> : null}
                  {r.has_demo && <span className="text-[11px] text-amber-text font-semibold inline-flex items-center gap-0.5"><LayoutTemplate size={11} />Demo</span>}
                  {r.next_follow_up && <span className={`text-[11px] inline-flex items-center gap-0.5 ${due ? 'text-red-warn font-semibold' : 'text-ink-soft'}`}><CalendarClock size={11} />{fmtDate(r.next_follow_up)}</span>}
                </div>
              </button>
            </li>
          );
        })}
        {!loading && rows.length === 0 && <li className="px-4 py-10 text-center text-ink-muted text-[13px]">Nothing matches these filters.</li>}
      </ul>

      <div className="hidden md:block">
        <table className="w-full text-[13px] table-fixed">
          <thead>
            <tr className="text-left text-[10px] uppercase tracking-wider text-ink-muted bg-cream-soft">
              <th className="pl-3 pr-1 py-2 w-8"><input type="checkbox" checked={allOn} onChange={toggleAll} className="accent-[#2d6a7f]" aria-label="Select page" /></th>
              <th className="px-2 py-2 w-12" title="How well they fit ServiceMarket, 0–100">Fit</th>
              <th className="px-2 py-2">Business</th>
              <th className="px-2 py-2 w-[150px] hidden xl:table-cell">Trade</th>
              <th className="px-2 py-2 w-[130px]">Town</th>
              <th className="px-2 py-2 w-[120px]">Website</th>
              <th className="px-2 py-2 w-[92px] hidden lg:table-cell" title="Phone · e-mail · website · demo">Has</th>
              <th className="px-2 py-2 w-[110px] text-right hidden lg:table-cell">Reviews</th>
              <th className="px-2 py-2 w-[110px]">Stage</th>
              <th className="px-2 py-2 w-[110px] hidden lg:table-cell">Follow-up</th>
            </tr>
          </thead>
          <tbody className={loading ? 'opacity-50' : ''}>
            {rows.map((r) => (
              <tr key={r.id} onClick={() => onPick(r.id)} data-testid="prospect-row"
                className={`border-t border-sm-border cursor-pointer hover:bg-cream-soft ${r.id === selectedId ? 'bg-teal-tint/40' : ''} ${r.do_not_contact ? 'opacity-50' : ''}`}>
                <td className="pl-3 pr-1 py-2" onClick={(e) => e.stopPropagation()}>
                  <input type="checkbox" checked={checked.includes(r.id)} onChange={() => toggle(r.id)} className="accent-[#2d6a7f]" aria-label={`Select ${r.name}`} />
                </td>
                <td className="px-2 py-2"><FitPill fit={r.fit} /></td>
                <td className="px-2 py-2">
                  <div className="font-semibold text-ink truncate flex items-center gap-1">
                    {r.priority > 0 && <span className="text-amber-deep text-[11px] shrink-0">{'★'.repeat(r.priority)}</span>}
                    <span className="truncate">{r.name}</span>
                    {r.sole_proprietor && <UserRound size={12} className="text-ink-muted shrink-0" aria-label="Sole proprietor" />}
                  </div>
                  <div className="text-[11px] text-ink-muted truncate">{r.ref_code && <span className="font-mono text-[10.5px] text-ink-muted bg-cream-soft border border-sm-border rounded px-1 py-px mr-1 whitespace-nowrap" data-testid="ref-code">{r.ref_code}</span>}<span className="xl:hidden">{catLabel(r.category_key)}{r.domain ? ' · ' : ''}</span>{r.domain}</div>
                </td>
                <td className="px-2 py-2 text-ink-soft truncate hidden xl:table-cell">{catLabel(r.category_key)}</td>
                <td className="px-2 py-2 text-ink-soft truncate">
                  {r.city || '–'} <span className="text-[10px] text-ink-muted">{r.country}</span>
                </td>
                <td className="px-2 py-2"><WebBadge label={r.web_label} score={r.web_score} /></td>
                <td className="px-2 py-2 hidden lg:table-cell">
                  <div className="flex items-center gap-1.5">
                    <Phone size={13} className={r.phone ? 'text-teal' : 'text-ink-muted/30'} aria-label={r.phone ? 'Has phone' : 'No phone'} />
                    <Mail size={13} className={r.email ? 'text-teal' : 'text-ink-muted/30'} aria-label={r.email ? 'Has e-mail' : 'No e-mail'} />
                    <Globe size={13} className={r.website ? 'text-teal' : 'text-ink-muted/30'} aria-label={r.website ? 'Has website' : 'No website'} />
                    {r.has_demo && <span title="Demo website built"><LayoutTemplate size={13} className="text-amber-deep" aria-label="Demo website built" /></span>}
                  </div>
                </td>
                <td className="px-2 py-2 text-right whitespace-nowrap tabular-nums text-ink-soft hidden lg:table-cell">
                  {r.rating ? <><Star size={11} className="inline -mt-0.5 text-amber-deep" fill="currentColor" /> {r.rating.toFixed(1)} <span className="text-ink-muted">({fmt(r.review_count)})</span></> : '–'}
                </td>
                <td className="px-2 py-2"><StatusBadge status={r.status} /></td>
                <td className="px-2 py-2 whitespace-nowrap text-ink-soft hidden lg:table-cell">
                  {r.next_follow_up
                    ? <span className={`inline-flex items-center gap-1 ${r.next_follow_up <= isoDay() ? 'text-red-warn font-semibold' : ''}`}><CalendarClock size={12} />{fmtDate(r.next_follow_up)}</span>
                    : ''}
                </td>
              </tr>
            ))}
            {!loading && rows.length === 0 && (
              <tr><td colSpan={10} className="px-4 py-10 text-center text-ink-muted">Nothing matches these filters.</td></tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="border-t border-sm-border"><Pager page={page} pages={pages} total={total} perPage={perPage} setPage={setPage} testid="pager-bottom" /></div>
    </div>
  );
}
