import React from 'react';
import { Phone, Mail, Globe, ChevronLeft, ChevronRight, ArrowDown, Star, CalendarClock, UserRound, LayoutTemplate } from 'lucide-react';
import { WebBadge, StatusBadge, FitPill, fmt, fmtDate, STATUS, isoDay } from './lib';

const SORTS = [
  ['fit', 'Best fit'], ['web', 'Weakest website'], ['reviews', 'Most reviews'], ['rating', 'Best rated'],
  ['name', 'Name'], ['city', 'Town'], ['follow_up', 'Follow-up date'], ['activity', 'Last activity'], ['newest', 'Newest'],
  ['priority', 'Priority'],
];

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
      <div className="flex flex-wrap items-center gap-2 px-3 py-2.5 border-b border-sm-border">
        <div className="text-[13px] text-ink">
          <span className="font-bold tabular-nums">{fmt(total)}</span> <span className="text-ink-soft">businesses</span>
        </div>
        <label className="inline-flex items-center gap-1.5 text-[12px] text-ink-soft cursor-pointer ml-1">
          <input type="checkbox" checked={areaOnly} onChange={() => setAreaOnly(!areaOnly)} className="accent-[#2d6a7f]" />
          only the map area
        </label>
        <div className="flex-1" />
        {checked.length > 0 && (
          <div className="flex items-center gap-1.5 text-[12px]" data-testid="bulk-bar">
            <span className="font-semibold text-ink">{checked.length} selected</span>
            <select defaultValue="" onChange={(e) => { if (e.target.value) { onBulk({ status: e.target.value }); e.target.value = ''; } }}
              className="h-8 rounded-full border border-sm-border bg-paper px-2 text-ink">
              <option value="">Set stage…</option>
              {Object.entries(STATUS).map(([k, s]) => <option key={k} value={k}>{s.label}</option>)}
            </select>
            <select defaultValue="" onChange={(e) => { if (e.target.value !== '') { onBulk({ priority: Number(e.target.value) }); e.target.value = ''; } }}
              className="h-8 rounded-full border border-sm-border bg-paper px-2 text-ink">
              <option value="">Priority…</option><option value="3">★★★</option><option value="2">★★</option><option value="1">★</option><option value="0">none</option>
            </select>
            <select defaultValue="" onChange={(e) => { if (e.target.value) { onBulk(e.target.value === 'clear' ? { clear_follow_up: true } : { next_follow_up: isoDay(Number(e.target.value)) }); e.target.value = ''; } }}
              className="h-8 rounded-full border border-sm-border bg-paper px-2 text-ink">
              <option value="">Follow up…</option><option value="1">tomorrow</option><option value="3">in 3 days</option>
              <option value="7">in a week</option><option value="14">in 2 weeks</option><option value="clear">clear</option>
            </select>
            <button className="text-ink-soft hover:text-ink px-1" onClick={() => setChecked([])}>clear</button>
          </div>
        )}
        <label className="inline-flex items-center gap-1 text-[12px] text-ink-soft">
          <ArrowDown size={13} />
          <select value={sort} onChange={(e) => { setSort(e.target.value); setPage(1); }} data-testid="prospector-sort"
            className="h-8 rounded-full border border-sm-border bg-paper px-2 text-ink text-[12px]">
            {SORTS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
          </select>
        </label>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-[13px]">
          <thead>
            <tr className="text-left text-[10px] uppercase tracking-wider text-ink-muted bg-cream-soft">
              <th className="pl-3 pr-1 py-2 w-8"><input type="checkbox" checked={allOn} onChange={toggleAll} className="accent-[#2d6a7f]" aria-label="Select page" /></th>
              <th className="px-2 py-2 w-10">Fit</th>
              <th className="px-2 py-2">Business</th>
              <th className="px-2 py-2">Trade</th>
              <th className="px-2 py-2">Town</th>
              <th className="px-2 py-2">Website</th>
              <th className="px-2 py-2">Contact</th>
              <th className="px-2 py-2 text-right">Reviews</th>
              <th className="px-2 py-2">Stage</th>
              <th className="px-2 py-2">Follow-up</th>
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
                <td className="px-2 py-2 max-w-[260px]">
                  <div className="font-semibold text-ink truncate flex items-center gap-1">
                    {r.priority > 0 && <span className="text-amber-deep text-[11px] shrink-0">{'★'.repeat(r.priority)}</span>}
                    <span className="truncate">{r.name}</span>
                    {r.sole_proprietor && <UserRound size={12} className="text-ink-muted shrink-0" aria-label="Sole proprietor" />}
                  </div>
                  {r.domain && <div className="text-[11px] text-ink-muted truncate">{r.domain}</div>}
                </td>
                <td className="px-2 py-2 text-ink-soft whitespace-nowrap">{catLabel(r.category_key)}</td>
                <td className="px-2 py-2 text-ink-soft whitespace-nowrap">
                  {r.city || '–'} <span className="text-[10px] text-ink-muted">{r.country}</span>
                </td>
                <td className="px-2 py-2"><WebBadge label={r.web_label} score={r.web_score} /></td>
                <td className="px-2 py-2">
                  <div className="flex items-center gap-1.5">
                    <Phone size={13} className={r.phone ? 'text-teal' : 'text-ink-muted/30'} aria-label={r.phone ? 'Has phone' : 'No phone'} />
                    <Mail size={13} className={r.email ? 'text-teal' : 'text-ink-muted/30'} aria-label={r.email ? 'Has e-mail' : 'No e-mail'} />
                    <Globe size={13} className={r.website ? 'text-teal' : 'text-ink-muted/30'} aria-label={r.website ? 'Has website' : 'No website'} />
                    {r.has_demo && <span title="Demo website built"><LayoutTemplate size={13} className="text-amber-deep" aria-label="Demo website built" /></span>}
                  </div>
                </td>
                <td className="px-2 py-2 text-right whitespace-nowrap tabular-nums text-ink-soft">
                  {r.rating ? <><Star size={11} className="inline -mt-0.5 text-amber-deep" fill="currentColor" /> {r.rating.toFixed(1)} <span className="text-ink-muted">({fmt(r.review_count)})</span></> : '–'}
                </td>
                <td className="px-2 py-2"><StatusBadge status={r.status} /></td>
                <td className="px-2 py-2 whitespace-nowrap text-ink-soft">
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

      <div className="flex items-center justify-between px-3 py-2 border-t border-sm-border text-[12px] text-ink-soft">
        <span>Page {page} of {fmt(pages)}</span>
        <div className="flex gap-1">
          <button disabled={page <= 1} onClick={() => setPage(page - 1)} aria-label="Previous page"
            className="w-8 h-8 rounded-full border border-sm-border flex items-center justify-center disabled:opacity-30 hover:border-ink-muted"><ChevronLeft size={15} /></button>
          <button disabled={page >= pages} onClick={() => setPage(page + 1)} aria-label="Next page"
            className="w-8 h-8 rounded-full border border-sm-border flex items-center justify-center disabled:opacity-30 hover:border-ink-muted"><ChevronRight size={15} /></button>
        </div>
      </div>
    </div>
  );
}
