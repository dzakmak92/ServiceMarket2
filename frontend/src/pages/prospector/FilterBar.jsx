import React, { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Search, X, ChevronDown, SlidersHorizontal, Bookmark, Trash2, Download } from 'lucide-react';
import { STATUS, WEB, WEB_ORDER, EMPTY_FILTERS, countActive, fmt } from './lib';
import { pillValue, moreCount as countMore, WEAK } from './prospectorLogic';

/* The filter bar of the design: one row of pills "Name  value ▾", each
   opening its list, and the count on the right. The same filters drive the
   map, the table, the figures and the export. */

function Pill({ k, value, valueCls, count, on, children, width = 288, testid, right, icon }) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  useEffect(() => {
    const h = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false); };
    document.addEventListener('mousedown', h);
    return () => document.removeEventListener('mousedown', h);
  }, []);
  // Keep the open list on screen: on a narrow phone a pill near the right edge
  // would otherwise push its list past the screen edge.
  const pop = useRef(null);
  useLayoutEffect(() => {
    const el = pop.current;
    if (!open || !el) return;
    el.style.transform = '';
    const r = el.getBoundingClientRect();
    const vw = document.documentElement.clientWidth;
    const shift = r.right > vw - 8 ? r.right - (vw - 8) : r.left < 8 ? r.left - 8 : 0;
    if (shift) el.style.transform = `translateX(${-shift}px)`;
  }, [open]);
  return (
    <div className="relative" ref={ref}>
      <button type="button" onClick={() => setOpen((o) => !o)} data-testid={testid} aria-expanded={open}
        className={`rsp-pf ${count || on ? 'on' : ''}`}>
        {icon}
        {k && <span className="k">{k}</span>}
        {value != null && <b className={valueCls}>{value}</b>}
        {count && (value == null || count > 1) ? <span className="rounded-full bg-paper px-1.5 text-[12px] lg:text-[11px] font-semibold text-ink">{count}</span> : null}
        <ChevronDown />
      </button>
      {open && (
        <div ref={pop} className={`rsp-pop ${right ? 'right' : ''}`} style={{ width }}>
          {typeof children === 'function' ? children(() => setOpen(false)) : children}
        </div>
      )}
    </div>
  );
}

const Check = ({ on, onChange, children, dot, testid }) => (
  <label className="flex items-center gap-2 py-1 px-1.5 rounded-md hover:bg-cream-soft cursor-pointer text-[13px] text-ink" data-testid={testid}>
    <input type="checkbox" checked={on} onChange={onChange} className="rsp-chk !w-4 !h-4" />
    {dot && <span className="w-2 h-2 rounded-full shrink-0" style={{ background: dot }} />}
    <span className="flex-1 min-w-0 truncate">{children}</span>
  </label>
);

const Tri = ({ label, value, onChange, t }) => (
  <div className="flex items-center justify-between gap-2 py-1 text-[13px] text-ink">
    <span>{label}</span>
    <div className="flex rounded-lg border border-[#e6d6b8] p-0.5 text-[12px] lg:text-[11.5px] font-semibold shrink-0">
      {[[null, t('rsp_any')], [true, t('rsp_yes')], [false, t('rsp_no')]].map(([v, l]) => (
        <button type="button" key={l} onClick={() => onChange(v)}
          className={`px-2 py-0.5 rounded-md ${value === v ? 'bg-ink text-paper' : 'text-ink-soft'}`}>{l}</button>
      ))}
    </div>
  </div>
);

const fieldCls = 'mt-0.5 rsp-in !h-8 text-[13px]';

export default function FilterBar({
  t, filters, setFilters, meta, views, onSaveView, onDeleteView, onExport, exporting, total, webCounts, showSearch,
}) {
  const set = (patch) => setFilters((f) => ({ ...f, ...patch }));
  const toggle = (key, v) => setFilters((f) => ({ ...f, [key]: f[key].includes(v) ? f[key].filter((x) => x !== v) : [...f[key], v] }));
  const cats = meta?.categories || [];
  const catLabel = (k) => cats.find((c) => c.key === k)?.label || k;
  const regions = (meta?.regions || []).filter((r) => !filters.country || r.country === filters.country);
  const more = countMore(filters);
  const active = countActive(filters);
  const show = ([key, vars]) => (key ? t(key, vars) : vars.text);
  const countryText = { '': 'AT + DE', AT: t('rsp_country_at'), DE: t('rsp_country_de') }[filters.country || ''];
  const webAll = WEB_ORDER.reduce((s, k) => s + ((webCounts || {})[k] || 0), 0);

  return (
    <div className="rsp-fbar" data-testid="prospector-filters">
      {showSearch && (
        <label className="rsp-search">
          <Search aria-hidden="true" />
          <input value={filters.q} onChange={(e) => set({ q: e.target.value })} placeholder={t('rsp_search_ph')}
            aria-label={t('rsp_search_ph')} data-testid="prospector-search" />
        </label>
      )}

      <Pill k={t('rsp_f_country')} value={countryText} testid="f-country" width={200}>
        {(close) => [['', 'AT + DE'], ['AT', t('rsp_country_at')], ['DE', t('rsp_country_de')]].map(([v, l]) => (
          <label key={l} className="flex items-center gap-2 py-1 px-1.5 rounded-md hover:bg-cream-soft cursor-pointer text-[13px] text-ink">
            <input type="radio" name="rsp-country" checked={(filters.country || '') === v} className="accent-[#2d6a7f]"
              onChange={() => { set({ country: v, region: '' }); close(); }} />{l}
          </label>
        ))}
      </Pill>

      <Pill k={t('rsp_f_region')} value={show(pillValue(filters.region))} count={filters.region ? filters.region.split(',').length : 0} testid="f-region">
        {regions.length === 0 && <div className="text-[13px] text-ink-muted">{t('rsp_no_regions')}</div>}
        {regions.map((r) => {
          const sel = filters.region ? filters.region.split(',') : [];
          const on = sel.includes(r.region);
          return (
            <Check key={r.country + r.region} on={on}
              onChange={() => set({ region: (on ? sel.filter((x) => x !== r.region) : [...sel, r.region]).join(',') })}>
              {r.region} <span className="text-ink-muted">· {r.country} · {fmt(r.n)}</span>
            </Check>
          );
        })}
      </Pill>

      <Pill k={t('rsp_f_trade')} value={show(pillValue(filters.category, catLabel))} count={filters.category.length} width={330} testid="f-trade">
        {[1, 2, 9].map((w) => (
          <div key={w} className="mb-2">
            <div className="flex items-center justify-between px-1.5 mb-0.5">
              <span className="text-[12px] lg:text-[11px] font-semibold uppercase tracking-[0.05em] text-ink-muted">{t(`rsp_wave_${w}`)}</span>
              <button type="button" className="text-[12px] text-teal font-semibold"
                onClick={() => {
                  const keys = cats.filter((c) => c.wave === w).map((c) => c.key);
                  const all = keys.every((k) => filters.category.includes(k));
                  set({ category: all ? filters.category.filter((k) => !keys.includes(k)) : [...new Set([...filters.category, ...keys])] });
                }}>{t('rsp_toggle_all')}</button>
            </div>
            <div className="grid grid-cols-2 gap-x-1">
              {cats.filter((c) => c.wave === w).map((c) => (
                <Check key={c.key} on={filters.category.includes(c.key)} onChange={() => toggle('category', c.key)}>{c.label}</Check>
              ))}
            </div>
          </div>
        ))}
      </Pill>

      <Pill k={t('rsp_f_web')} value={show(pillValue(filters.web, (k) => t(`rsp_web_${k}`)))} count={filters.web.length} width={280} testid="f-web">
        {webAll > 0 && (
          <div className="flex h-2 rounded-full overflow-hidden bg-cream-deep mb-2" data-testid="web-rating-bar" aria-hidden="true">
            {WEB_ORDER.map((k) => (webCounts[k] ? <div key={k} style={{ width: `${(webCounts[k] / webAll) * 100}%`, background: WEB[k].color }} /> : null))}
          </div>
        )}
        {WEB_ORDER.map((k) => (
          <div key={k} className="flex items-center gap-1">
            <div className="flex-1 min-w-0">
              <Check on={filters.web.includes(k)} onChange={() => toggle('web', k)} dot={WEB[k].color}>
                {t(`rsp_web_${k}`)}
              </Check>
            </div>
            {webCounts && <span className="text-[12px] tabular-nums text-ink-muted w-10 text-right">{fmt(webCounts[k] || 0)}</span>}
            <button type="button" onClick={() => set({ web: [k] })} className="text-[12px] lg:text-[11.5px] font-semibold text-teal px-1.5 hover:underline"
              title={t('rsp_only_this')} data-testid={`web-only-${k}`}>{t('rsp_only')}</button>
          </div>
        ))}
        <button type="button" className="mt-2 w-full rsp-mini justify-center" onClick={() => set({ web: [...WEAK] })}>{t('rsp_web_weak_only')}</button>
      </Pill>

      <Pill k={t('rsp_f_status')} value={show(pillValue(filters.status, (k) => t(`rsp_st_${k}`)))} count={filters.status.length} width={230} testid="f-status">
        {Object.entries(STATUS).filter(([k]) => k !== 'do_not_contact').map(([k, s]) => (
          <Check key={k} on={filters.status.includes(k)} onChange={() => toggle('status', k)} dot={s.color}>{t(`rsp_st_${k}`)}</Check>
        ))}
      </Pill>

      <Pill k={t('rsp_more')} value={null} icon={<SlidersHorizontal />} count={more} width={320} testid="f-more">
        <Tri t={t} label={t('rsp_has_phone')} value={filters.has_phone} onChange={(v) => set({ has_phone: v })} />
        <Tri t={t} label={t('rsp_has_email')} value={filters.has_email} onChange={(v) => set({ has_email: v })} />
        <Tri t={t} label={t('rsp_has_website')} value={filters.has_website} onChange={(v) => set({ has_website: v })} />
        <Tri t={t} label={t('rsp_sole')} value={filters.sole} onChange={(v) => set({ sole: v })} />
        <div className="py-1.5 text-[13px] text-ink">
          <div className="flex justify-between"><span>{t('rsp_min_fit')}</span><span className="font-semibold tabular-nums">{filters.min_fit || t('rsp_any')}</span></div>
          <input type="range" min="0" max="100" step="5" value={filters.min_fit} onChange={(e) => set({ min_fit: Number(e.target.value) })}
            className="w-full accent-[#2d6a7f]" aria-label={t('rsp_min_fit')} />
        </div>
        <div className="grid grid-cols-2 gap-2 py-1 text-[12px] text-ink-soft">
          <label>{t('rsp_min_rating')}
            <input type="number" min="1" max="5" step="0.1" value={filters.min_rating} onChange={(e) => set({ min_rating: e.target.value })} className={fieldCls} />
          </label>
          <label>{t('rsp_max_reviews')}
            <input type="number" min="0" value={filters.max_reviews} onChange={(e) => set({ max_reviews: e.target.value })} className={fieldCls} />
          </label>
          <label>{t('rsp_town_or_zip')}
            <input value={filters.city} onChange={(e) => set({ city: e.target.value })} className={fieldCls} data-testid="f-city" />
          </label>
          <label>{t('rsp_follow_up')}
            <select value={filters.follow_up} onChange={(e) => set({ follow_up: e.target.value })} className={fieldCls}>
              <option value="">{t('rsp_any')}</option><option value="due">{t('rsp_fu_due')}</option>
              <option value="week">{t('rsp_fu_week')}</option><option value="any">{t('rsp_fu_any')}</option><option value="none">{t('rsp_fu_none')}</option>
            </select>
          </label>
          <label className="col-span-2">{t('rsp_source')}
            <select value={filters.source} onChange={(e) => set({ source: e.target.value })} className={fieldCls}>
              <option value="">{t('rsp_src_all')}</option><option value="google_maps">Google Maps</option>
              <option value="osm">OpenStreetMap</option><option value="manual">{t('rsp_src_manual')}</option>
            </select>
          </label>
        </div>
        <Check on={filters.include_dnc} onChange={() => set({ include_dnc: !filters.include_dnc })} testid="f-include-dnc">{t('rsp_show_dnc')}</Check>
      </Pill>

      {active > 0 && (
        <button type="button" onClick={() => setFilters({ ...EMPTY_FILTERS })} data-testid="f-clear" className="rsp-pf ghost" title={t('rsp_clear')}>
          <X /><span className="lg:max-[1535px]:sr-only">{t('rsp_clear')}</span>
        </button>
      )}

      <span className="rsp-pfn" data-testid="filter-count"><b>{fmt(total)}</b> {t('rsp_businesses')}</span>

      <Pill k={null} value={t('rsp_views')} valueCls="lg:max-[1535px]:sr-only" icon={<Bookmark />} count={0} width={260} testid="f-views" right>
        {(close) => (<>
        {views.length === 0 && <div className="text-[13px] text-ink-muted mb-2">{t('rsp_no_views')}</div>}
        {views.map((v) => (
          <div key={v.id} className="flex items-center gap-1 py-0.5">
            <button type="button" className="flex-1 text-left text-[13px] text-ink px-1.5 py-1 rounded-md hover:bg-cream-soft truncate"
              onClick={() => { setFilters({ ...EMPTY_FILTERS, ...v.filters }); close(); }}>{v.name}</button>
            <button type="button" className="tap-44 p-1 text-ink-muted hover:text-red-warn" onClick={() => onDeleteView(v.id)} aria-label={t('rsp_delete_view')}><Trash2 size={13} /></button>
          </div>
        ))}
        <button type="button" disabled={!active} onClick={onSaveView} className="mt-2 w-full rsp-mini primary justify-center">{t('rsp_save_view')}</button>
        </>)}
      </Pill>

      <button type="button" onClick={onExport} disabled={exporting} data-testid="prospector-export" className="rsp-pf" title={t('rsp_csv_hint')}>
        <Download />{exporting ? t('rsp_exporting') : 'CSV'}
      </button>
    </div>
  );
}
