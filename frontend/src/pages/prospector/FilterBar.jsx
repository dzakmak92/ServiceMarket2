import React, { useEffect, useRef, useState } from 'react';
import { Search, X, ChevronDown, SlidersHorizontal, Bookmark, Trash2, Download } from 'lucide-react';
import { STATUS, WEB, WEB_ORDER, WAVE, EMPTY_FILTERS, countActive } from './lib';

function Popover({ label, count, children, width = 'w-72', testid }) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  useEffect(() => {
    const h = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false); };
    document.addEventListener('mousedown', h);
    return () => document.removeEventListener('mousedown', h);
  }, []);
  return (
    <div className="relative" ref={ref}>
      <button onClick={() => setOpen((o) => !o)} data-testid={testid}
        className={`h-9 px-3 rounded-full border text-[13px] font-medium inline-flex items-center gap-1.5 whitespace-nowrap transition-colors ${count ? 'bg-ink text-paper border-ink' : 'bg-paper text-ink border-sm-border hover:border-ink-muted'}`}>
        {label}{count ? <span className="bg-paper/25 rounded-full px-1.5 text-[11px]">{count}</span> : null}
        <ChevronDown size={14} />
      </button>
      {open && (
        <div className={`absolute left-0 top-full mt-1.5 ${width} max-w-[92vw] max-h-[70vh] overflow-auto bg-paper rounded-[14px] shadow-2xl border border-sm-border z-[900] p-3`}>
          {children}
        </div>
      )}
    </div>
  );
}

const Check = ({ on, onChange, children, dot }) => (
  <label className="flex items-center gap-2 py-1 px-1.5 rounded-md hover:bg-cream-soft cursor-pointer text-[13px] text-ink">
    <input type="checkbox" checked={on} onChange={onChange} className="accent-[#2d6a7f] w-3.5 h-3.5" />
    {dot && <span className="w-2 h-2 rounded-full shrink-0" style={{ background: dot }} />}
    <span className="flex-1 min-w-0 truncate">{children}</span>
  </label>
);

const Tri = ({ label, value, onChange }) => (
  <div className="flex items-center justify-between py-1 text-[13px] text-ink">
    <span>{label}</span>
    <div className="flex rounded-full border border-sm-border p-0.5 text-[11px] font-semibold">
      {[[null, 'Any'], [true, 'Yes'], [false, 'No']].map(([v, l]) => (
        <button key={l} onClick={() => onChange(v)}
          className={`px-2 py-0.5 rounded-full ${value === v ? 'bg-ink text-paper' : 'text-ink-soft'}`}>{l}</button>
      ))}
    </div>
  </div>
);

export default function FilterBar({ filters, setFilters, meta, views, onSaveView, onDeleteView, onExport, exporting }) {
  const set = (patch) => setFilters((f) => ({ ...f, ...patch }));
  const toggle = (key, v) => setFilters((f) => ({ ...f, [key]: f[key].includes(v) ? f[key].filter((x) => x !== v) : [...f[key], v] }));
  const cats = meta?.categories || [];
  const regions = (meta?.regions || []).filter((r) => !filters.country || r.country === filters.country);
  const moreCount = ['has_phone', 'has_email', 'has_website', 'sole'].filter((k) => filters[k] !== null).length
    + (filters.min_fit ? 1 : 0) + (filters.min_rating ? 1 : 0) + (filters.max_reviews ? 1 : 0)
    + (filters.follow_up ? 1 : 0) + (filters.include_dnc ? 1 : 0) + (filters.city ? 1 : 0) + (filters.source ? 1 : 0);
  const active = countActive(filters);

  return (
    <div className="flex flex-wrap items-center gap-2" data-testid="prospector-filters">
      <div className="relative">
        <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-ink-muted" />
        <input value={filters.q} onChange={(e) => set({ q: e.target.value })} placeholder="Name, number, town, domain, phone"
          data-testid="prospector-search"
          className="h-9 w-56 pl-8 pr-3 rounded-full border border-sm-border bg-paper text-[13px] text-ink placeholder:text-ink-muted focus:outline-none focus:border-teal" />
      </div>

      <div className="flex rounded-full border border-sm-border bg-paper p-0.5 text-[13px] font-medium">
        {[['', 'AT + DE'], ['AT', 'Austria'], ['DE', 'Germany']].map(([v, l]) => (
          <button key={l} onClick={() => set({ country: v, region: '' })}
            className={`px-3 h-8 rounded-full ${filters.country === v ? 'bg-ink text-paper' : 'text-ink-soft hover:text-ink'}`}>{l}</button>
        ))}
      </div>

      <Popover label="Region" count={filters.region ? filters.region.split(',').length : 0} testid="f-region">
        {regions.length === 0 && <div className="text-[13px] text-ink-muted">No regions yet.</div>}
        {regions.map((r) => {
          const sel = filters.region ? filters.region.split(',') : [];
          const on = sel.includes(r.region);
          return (
            <Check key={r.country + r.region} on={on}
              onChange={() => set({ region: (on ? sel.filter((x) => x !== r.region) : [...sel, r.region]).join(',') })}>
              {r.region} <span className="text-ink-muted">· {r.country} · {r.n.toLocaleString('de-AT')}</span>
            </Check>
          );
        })}
      </Popover>

      <Popover label="Trade" count={filters.category.length} width="w-80" testid="f-trade">
        {[1, 2, 9].map((w) => (
          <div key={w} className="mb-2">
            <div className="flex items-center justify-between px-1.5 mb-0.5">
              <span className="text-[10px] font-bold uppercase tracking-wider text-ink-muted">{WAVE[w]}</span>
              <button className="text-[11px] text-teal font-semibold"
                onClick={() => {
                  const keys = cats.filter((c) => c.wave === w).map((c) => c.key);
                  const all = keys.every((k) => filters.category.includes(k));
                  set({ category: all ? filters.category.filter((k) => !keys.includes(k)) : [...new Set([...filters.category, ...keys])] });
                }}>toggle all</button>
            </div>
            <div className="grid grid-cols-2 gap-x-1">
              {cats.filter((c) => c.wave === w).map((c) => (
                <Check key={c.key} on={filters.category.includes(c.key)} onChange={() => toggle('category', c.key)}>{c.label}</Check>
              ))}
            </div>
          </div>
        ))}
      </Popover>

      <Popover label="Website" count={filters.web.length} width="w-64" testid="f-web">
        {WEB_ORDER.map((k) => (
          <Check key={k} on={filters.web.includes(k)} onChange={() => toggle('web', k)} dot={WEB[k].color}>
            {WEB[k].label}
          </Check>
        ))}
        <button className="mt-2 w-full text-[12px] font-semibold text-teal border border-teal/30 rounded-full py-1 hover:bg-teal/5"
          onClick={() => set({ web: ['none', 'bad', 'lacking'] })}>Weak web presence only</button>
      </Popover>

      <Popover label="Stage" count={filters.status.length} width="w-56" testid="f-status">
        {Object.entries(STATUS).filter(([k]) => k !== 'do_not_contact').map(([k, s]) => (
          <Check key={k} on={filters.status.includes(k)} onChange={() => toggle('status', k)} dot={s.color}>{s.label}</Check>
        ))}
      </Popover>

      <Popover label={<><SlidersHorizontal size={13} /> More</>} count={moreCount} width="w-80" testid="f-more">
        <Tri label="Phone number" value={filters.has_phone} onChange={(v) => set({ has_phone: v })} />
        <Tri label="E-mail address" value={filters.has_email} onChange={(v) => set({ has_email: v })} />
        <Tri label="Website" value={filters.has_website} onChange={(v) => set({ has_website: v })} />
        <Tri label="Sole proprietor (personal data)" value={filters.sole} onChange={(v) => set({ sole: v })} />
        <div className="py-1.5 text-[13px] text-ink">
          <div className="flex justify-between"><span>Minimum fit</span><span className="font-semibold tabular-nums">{filters.min_fit || 'any'}</span></div>
          <input type="range" min="0" max="100" step="5" value={filters.min_fit} onChange={(e) => set({ min_fit: Number(e.target.value) })}
            className="w-full accent-[#2d6a7f]" />
        </div>
        <div className="grid grid-cols-2 gap-2 py-1 text-[12px] text-ink-soft">
          <label>Min. rating
            <input type="number" min="1" max="5" step="0.1" value={filters.min_rating} onChange={(e) => set({ min_rating: e.target.value })}
              className="mt-0.5 w-full h-8 px-2 rounded-md border border-sm-border text-ink text-[13px]" />
          </label>
          <label>Max. reviews
            <input type="number" min="0" value={filters.max_reviews} onChange={(e) => set({ max_reviews: e.target.value })}
              className="mt-0.5 w-full h-8 px-2 rounded-md border border-sm-border text-ink text-[13px]" />
          </label>
          <label>Town or postcode
            <input value={filters.city} onChange={(e) => set({ city: e.target.value })}
              className="mt-0.5 w-full h-8 px-2 rounded-md border border-sm-border text-ink text-[13px]" />
          </label>
          <label>Follow-up
            <select value={filters.follow_up} onChange={(e) => set({ follow_up: e.target.value })}
              className="mt-0.5 w-full h-8 px-1 rounded-md border border-sm-border text-ink text-[13px] bg-paper">
              <option value="">any</option><option value="due">due now</option>
              <option value="week">within 7 days</option><option value="any">scheduled</option><option value="none">none set</option>
            </select>
          </label>
          <label className="col-span-2">Source
            <select value={filters.source} onChange={(e) => set({ source: e.target.value })}
              className="mt-0.5 w-full h-8 px-1 rounded-md border border-sm-border text-ink text-[13px] bg-paper">
              <option value="">all sources</option><option value="google_maps">Google Maps</option>
              <option value="osm">OpenStreetMap</option><option value="manual">Added by hand</option>
            </select>
          </label>
        </div>
        <Check on={filters.include_dnc} onChange={() => set({ include_dnc: !filters.include_dnc })}>Show “do not contact” entries</Check>
      </Popover>

      {active > 0 && (
        <button onClick={() => setFilters({ ...EMPTY_FILTERS })} data-testid="f-clear"
          className="h-9 px-2.5 rounded-full text-[13px] text-ink-soft hover:text-ink inline-flex items-center gap-1">
          <X size={14} /> Clear
        </button>
      )}

      <div className="flex-1" />

      <Popover label={<><Bookmark size={13} /> Views</>} count={0} width="w-64" testid="f-views">
        {views.length === 0 && <div className="text-[13px] text-ink-muted mb-2">No saved views yet.</div>}
        {views.map((v) => (
          <div key={v.id} className="flex items-center gap-1 py-0.5">
            <button className="flex-1 text-left text-[13px] text-ink px-1.5 py-1 rounded-md hover:bg-cream-soft truncate"
              onClick={() => setFilters({ ...EMPTY_FILTERS, ...v.filters })}>{v.name}</button>
            <button className="p-1 text-ink-muted hover:text-red-warn" onClick={() => onDeleteView(v.id)} aria-label="Delete view"><Trash2 size={13} /></button>
          </div>
        ))}
        <button disabled={!active} onClick={onSaveView}
          className="mt-2 w-full text-[12px] font-semibold text-paper bg-teal rounded-full py-1.5 disabled:opacity-40">Save current filters</button>
      </Popover>

      <button onClick={onExport} disabled={exporting} data-testid="prospector-export"
        className="h-9 px-3 rounded-full border border-sm-border bg-paper text-[13px] font-medium text-ink inline-flex items-center gap-1.5 hover:border-ink-muted disabled:opacity-50">
        <Download size={14} /> {exporting ? 'Exporting…' : 'CSV'}
      </button>
    </div>
  );
}
