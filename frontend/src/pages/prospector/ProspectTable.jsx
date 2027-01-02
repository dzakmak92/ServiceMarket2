import React from 'react';
import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight, CalendarClock, UserRound, LayoutTemplate, Mail } from 'lucide-react';
import { fmt, fmtDate, isoDay } from './lib';
import { HEADER_SORT, shortDay } from './prospectorLogic';
import { StageTag, WebChip, Ref, SortMark } from './ui';

const SORTS = ['fit', 'web', 'reviews', 'rating', 'name', 'city', 'follow_up', 'activity', 'newest', 'priority'];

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

function Pager({ t, page, pages, total, perPage, setPage, testid }) {
  if (!total) return null;
  const first = (page - 1) * perPage + 1;
  const last = Math.min(total, page * perPage);
  return (
    <div className="rsp-pager" data-testid={testid}>
      <span>{t('rsp_range', { a: fmt(first), b: fmt(last), n: fmt(total) })}</span>
      {pages > 1 && (
        <div className="flex items-center gap-1">
          <button type="button" disabled={page <= 1} onClick={() => setPage(1)} aria-label={t('rsp_first_page')} className="!hidden sm:!inline-flex"><ChevronsLeft size={15} /></button>
          <button type="button" disabled={page <= 1} onClick={() => setPage(page - 1)} aria-label={t('rsp_prev_page')}><ChevronLeft size={15} /><span className="hidden sm:inline ml-0.5">{t('rsp_back')}</span></button>
          {pageList(page, pages).map((n) => (typeof n === 'string'
            ? <span key={n} className="px-0.5 text-ink-muted">…</span>
            : (
              <button type="button" key={n} onClick={() => setPage(n)} aria-current={n === page ? 'page' : undefined}
                className={`tabular-nums ${Math.abs(n - page) > 1 && n !== 1 && n !== pages ? '!hidden sm:!inline-flex' : ''}`}>{fmt(n)}</button>
            )))}
          <button type="button" disabled={page >= pages} onClick={() => setPage(page + 1)} aria-label={t('rsp_next_page')}><span className="hidden sm:inline mr-0.5">{t('rsp_next')}</span><ChevronRight size={15} /></button>
          <button type="button" disabled={page >= pages} onClick={() => setPage(pages)} aria-label={t('rsp_last_page')} className="!hidden sm:!inline-flex"><ChevronsRight size={15} /></button>
        </div>
      )}
    </div>
  );
}

const Rating = ({ r, t }) => (r.rating
  ? <><span className="rsp-star">★</span> {r.rating.toFixed(1).replace('.', ',')} <span className="text-ink-muted">({fmt(r.review_count)})</span></>
  : <span className="text-ink-muted" title={t('rsp_no_reviews')}>–</span>);

export default function ProspectTable({
  t, data, loading, sort, setSort, page, setPage, perPage, catLabel, onPick, selectedId,
  checked, setChecked, areaOnly, setAreaOnly,
}) {
  const rows = data?.rows || [];
  const total = data?.total || 0;
  const pages = Math.max(1, Math.ceil(total / perPage));
  const allOn = rows.length > 0 && rows.every((r) => checked.includes(r.id));
  const toggleAll = () => setChecked(allOn ? checked.filter((id) => !rows.some((r) => r.id === id)) : [...new Set([...checked, ...rows.map((r) => r.id)])]);
  const toggle = (id) => setChecked(checked.includes(id) ? checked.filter((x) => x !== id) : [...checked, id]);
  const today = isoDay();

  const Th = ({ k, children, title, w, cls }) => (
    <th title={title} style={w ? { width: w } : undefined} className={cls}>
      <button type="button" onClick={() => { setSort(HEADER_SORT[k]); setPage(1); }} className={sort === HEADER_SORT[k] ? 'on' : ''}
        aria-label={t('rsp_sort_by', { col: typeof children === 'string' ? children : title })} data-testid={`th-sort-${k}`}>
        <span className="truncate">{children}</span><SortMark />
      </button>
    </th>
  );

  return (
    <div data-testid="prospector-table">
      <div className="rsp-tbar">
        <span><b className="text-ink tabular-nums">{fmt(total)}</b> {t('rsp_in_list')}</span>
        <label className="inline-flex items-center gap-1.5 cursor-pointer" title={t('rsp_area_only_hint')}>
          <input type="checkbox" checked={areaOnly} onChange={() => setAreaOnly(!areaOnly)} className="rsp-chk !w-4 !h-4" data-testid="area-only" />
          {t('rsp_area_only')}
        </label>
        <label className="inline-flex items-center gap-1.5 ml-auto">
          {t('rsp_sort')}
          <select value={sort} onChange={(e) => { setSort(e.target.value); setPage(1); }} data-testid="prospector-sort">
            {SORTS.map((k) => <option key={k} value={k}>{t(`rsp_sort_${k}`)}</option>)}
          </select>
        </label>
      </div>

      {pages > 1 && <div style={{ borderBottom: '1px solid var(--d-line)' }}><Pager t={t} page={page} pages={pages} total={total} perPage={perPage} setPage={setPage} testid="pager-top" /></div>}

      {/* Phones: one card per business, nothing scrolls sideways. */}
      <ul className={`md:hidden ${loading ? 'opacity-50' : ''}`} data-testid="prospect-cards">
        {rows.map((r) => {
          const due = r.next_follow_up && r.next_follow_up <= today;
          return (
            <li key={r.id} className={`flex gap-2.5 px-3.5 py-3 ${r.id === selectedId ? 'bg-[#d9e7eb]' : checked.includes(r.id) ? 'bg-[#eef4f5]' : ''} ${r.do_not_contact ? 'opacity-60' : ''}`}
              style={{ borderBottom: '1px solid var(--d-line)' }}>
              <label className="shrink-0 -ml-3.5 -my-3 -mr-2.5 pl-3.5 py-3 pr-3 cursor-pointer">
                <input type="checkbox" checked={checked.includes(r.id)} onChange={() => toggle(r.id)} className="rsp-chk mt-0.5 block" aria-label={t('rsp_pick_one', { name: r.name })} />
              </label>
              <button type="button" onClick={() => onPick(r.id)} className="flex-1 min-w-0 text-left" data-testid="prospect-card">
                <div className="flex items-start gap-2">
                  <div className="flex-1 min-w-0">
                    <div className="font-semibold text-ink text-[14px] leading-snug break-words">
                      {r.priority > 0 && <span className="rsp-star text-[12px] lg:text-[11px] mr-1">{'★'.repeat(r.priority)}</span>}
                      {r.name}
                    </div>
                    <div className="text-[12px] text-ink-muted truncate flex items-center gap-1"><Ref code={r.ref_code} />{catLabel(r.category_key)} · {r.city || '–'} {r.country}</div>
                  </div>
                  <span className="text-[12px] lg:text-[11px] font-semibold text-ink-muted tabular-nums shrink-0" title={t('rsp_fit_hint')}>{t('rsp_fit')} {r.fit}</span>
                </div>
                <div className="flex flex-wrap items-center gap-1.5 mt-1.5 text-[12px]">
                  <StageTag status={r.status} dnc={r.do_not_contact} t={t} />
                  <WebChip label={r.web_label} score={r.web_score} t={t} />
                  {r.rating ? <span className="text-ink-soft"><Rating r={r} t={t} /></span> : null}
                  {r.has_demo && <span className="text-[#5A3E8A] font-semibold inline-flex items-center gap-0.5"><LayoutTemplate size={11} />{t('rsp_demo')}</span>}
                  {r.next_follow_up && <span className={`inline-flex items-center gap-0.5 ${due ? 'text-red-warn font-semibold' : 'text-ink-soft'}`}><CalendarClock size={11} />{fmtDate(r.next_follow_up)}</span>}
                </div>
              </button>
            </li>
          );
        })}
        {!loading && rows.length === 0 && <li className="px-4 py-10 text-center text-ink-muted text-[13px]">{t('rsp_nothing')}</li>}
      </ul>

      <div className="hidden md:block rsp-twrap">
        <table className="rsp-t">
          <thead>
            <tr>
              <th style={{ width: 40 }}><input type="checkbox" checked={allOn} onChange={toggleAll} className="rsp-chk align-middle" aria-label={t('rsp_pick_page')} data-testid="pick-page" /></th>
              <Th k="fit" w={84} cls="fitc" title={t('rsp_fit_hint')}>{t('rsp_fit')}</Th>
              <Th k="name">{t('rsp_col_business')}</Th>
              <Th k="city" w={100}>{t('rsp_col_town')}</Th>
              <th style={{ width: 118 }}>{t('rsp_col_phone')}</th>
              <Th k="web" w={88} title={t('rsp_col_web_hint')}>{t('rsp_col_web')}</Th>
              <Th k="rating" w={104}>{t('rsp_col_rating')}</Th>
              <th style={{ width: 108 }}>{t('rsp_col_status')}</th>
              <Th k="contact" w={128} title={t('rsp_col_contact_hint')}>{t('rsp_col_contact')}</Th>
            </tr>
          </thead>
          <tbody className={loading ? 'opacity-50' : ''}>
            {rows.map((r) => {
              const isChk = checked.includes(r.id);
              const due = r.next_follow_up && r.next_follow_up <= today;
              return (
                <tr key={r.id} onClick={() => onPick(r.id)} data-testid="prospect-row" aria-selected={r.id === selectedId}
                  className={`${isChk ? 'chk' : ''} ${r.id === selectedId ? 'sel' : ''} ${r.do_not_contact ? 'off' : ''}`}>
                  <td onClick={(e) => e.stopPropagation()}>
                    <input type="checkbox" checked={isChk} onChange={() => toggle(r.id)} className="rsp-chk align-middle" aria-label={t('rsp_pick_one', { name: r.name })} />
                  </td>
                  <td className="fitc num text-[12.5px] font-semibold text-ink-soft" title={t('rsp_fit_hint')}>{r.fit}</td>
                  <td title={r.name}>
                    <span className="nm">
                      {r.priority > 0 && <span className="rsp-star text-[12px] lg:text-[11px] mr-1" title={t('rsp_priority')}>{'★'.repeat(r.priority)}</span>}
                      {r.name}
                      {r.sole_proprietor && <UserRound size={12} className="inline ml-1 -mt-0.5 text-ink-muted" aria-label={t('rsp_sole_short')} />}
                    </span>
                    <small className="flex items-center gap-1">
                      <Ref code={r.ref_code} />
                      <span className="fiti shrink-0 tabular-nums font-semibold" title={t('rsp_fit_hint')}>{r.fit}</span>
                      <span className="truncate">{catLabel(r.category_key)}{r.domain ? ` · ${r.domain}` : ''}</span>
                      {r.email && <Mail size={11} className="shrink-0 text-teal" aria-label={t('rsp_has_email')} />}
                      {r.has_demo && <LayoutTemplate size={11} className="shrink-0 text-[#7A5BB5]" aria-label={t('rsp_demo_ready')} />}
                    </small>
                  </td>
                  <td title={r.city || ''}>{r.city || '–'}<small>{r.country}</small></td>
                  <td className="num text-[13px]">{r.phone || <span className="text-ink-muted">–</span>}</td>
                  <td><WebChip label={r.web_label} score={r.web_score} t={t} compact /></td>
                  <td className="text-[13px]"><Rating r={r} t={t} /></td>
                  <td><StageTag status={r.status} dnc={r.do_not_contact} t={t} /></td>
                  <td className="num">
                    {r.last_activity_at ? shortDay(r.last_activity_at) : <span className="text-ink-muted">–</span>}
                    {r.next_follow_up && (
                      <small className={due ? '!text-red-warn !font-semibold' : ''} title={t('rsp_follow_up_on', { date: fmtDate(r.next_follow_up) })}>
                        <CalendarClock size={11} className="inline -mt-0.5 mr-0.5" />{shortDay(r.next_follow_up)}
                      </small>
                    )}
                  </td>
                </tr>
              );
            })}
            {!loading && rows.length === 0 && (
              <tr><td colSpan={9} className="!h-auto px-4 py-10 text-center text-ink-muted !whitespace-normal">{t('rsp_nothing')}</td></tr>
            )}
          </tbody>
        </table>
      </div>

      <Pager t={t} page={page} pages={pages} total={total} perPage={perPage} setPage={setPage} testid="pager-bottom" />
    </div>
  );
}

