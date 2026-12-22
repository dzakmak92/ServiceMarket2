import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import { Radar, ArrowLeft, RefreshCw, Plus, Search, KanbanSquare, CalendarClock, Download, ShieldCheck } from 'lucide-react';
import api, { formatError } from '../../api/client';
import { EMPTY_FILTERS, toParams, useDebounced, fmt, pct, WEB } from './lib';
import FilterBar from './FilterBar';
import ProspectMap from './ProspectMap';
import ProspectTable from './ProspectTable';
import ProspectDrawer from './ProspectDrawer';
import { PipelineTab, FollowUpsTab, SourcingTab, ComplianceTab } from './Tabs';

/* The owner's prospecting workbench. One set of filters drives the map, the
   table, the numbers and the export, so they always describe the same list. */

const TABS = [['find', 'Find', Search], ['pipeline', 'Pipeline', KanbanSquare], ['followups', 'Follow-ups', CalendarClock], ['sourcing', 'Sourcing', Download], ['compliance', 'Compliance', ShieldCheck]];
const PER_PAGE = 50;
const REFRESH_MS = 60000;

function loadSaved() {
  try { return { ...EMPTY_FILTERS, ...JSON.parse(localStorage.getItem('prospector.filters') || '{}') }; } catch { return { ...EMPTY_FILTERS }; }
}

const Kpi = ({ label, value, sub, onClick, tone }) => (
  <button onClick={onClick} disabled={!onClick}
    className={`text-left bg-paper rounded-[14px] border border-sm-border px-3.5 py-2.5 ${onClick ? 'hover:border-teal cursor-pointer' : 'cursor-default'}`}>
    <div className="text-[11px] text-ink-muted font-semibold">{label}</div>
    <div className={`font-headings font-bold text-xl tabular-nums ${tone || 'text-ink'}`}>{value}</div>
    {sub && <div className="text-[11px] text-ink-soft">{sub}</div>}
  </button>
);

export default function ProspectorPage() {
  const [tab, setTab] = useState('find');
  const [meta, setMeta] = useState(null);
  const [filters, setFilters] = useState(loadSaved);
  const debounced = useDebounced(filters, 350);
  const [stats, setStats] = useState(null);
  const [view, setView] = useState(null);
  const debouncedView = useDebounced(view, 300);
  const [mapData, setMapData] = useState(null);
  const [mapLoading, setMapLoading] = useState(false);
  const [layer, setLayer] = useState('auto');
  const [list, setList] = useState(null);
  const [listLoading, setListLoading] = useState(false);
  const [sort, setSort] = useState('fit');
  const [page, setPage] = useState(1);
  const [areaOnly, setAreaOnly] = useState(false);
  const [checked, setChecked] = useState([]);
  const [selected, setSelected] = useState(null);
  const [flyTo, setFlyTo] = useState(null);
  const [views, setViews] = useState([]);
  const [version, setVersion] = useState(0);
  const [exporting, setExporting] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const mapSeq = useRef(0);
  const listSeq = useRef(0);
  const mapRef = useRef(null);

  const bump = useCallback(() => setVersion((v) => v + 1), []);
  const listRef = useRef(null);
  const goPage = useCallback((n) => {
    if (n === page) return;
    setPage(n);
    listRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, [page]);
  const catMap = useMemo(() => Object.fromEntries((meta?.categories || []).map((c) => [c.key, c.label])), [meta]);
  const catLabel = useCallback((k) => catMap[k] || k, [catMap]);
  const params = useMemo(() => toParams(debounced), [debounced]);

  useEffect(() => {
    api.get('/api/prospector/meta').then(({ data }) => setMeta(data)).catch((e) => toast.error(formatError(e)));
    api.get('/api/prospector/views').then(({ data }) => setViews(data.rows)).catch(() => {});
  }, []);
  useEffect(() => { try { localStorage.setItem('prospector.filters', JSON.stringify(filters)); } catch { /* private mode */ } }, [filters]);
  useEffect(() => { setPage(1); setChecked([]); }, [debounced, areaOnly]);

  // Picking a country, region or town moves the map to that area. Only the
  // place filters do this: choosing a trade or a stage leaves the map alone.
  const placeKey = `${debounced.country}|${debounced.region}|${(debounced.city || '').trim()}`;
  const lastPlace = useRef(null);
  useEffect(() => {
    const first = lastPlace.current === null;
    if (lastPlace.current === placeKey) return;
    lastPlace.current = placeKey;
    const { country, region } = debounced;
    const city = (debounced.city || '').trim();
    if (!country && !region && city.length < 2) {
      if (!first) setFlyTo({ key: `all-${Date.now()}`, bounds: [[46.2, 5.9], [55.0, 17.1]] });
      return;
    }
    let live = true;
    api.get('/api/prospector/bounds', { params: toParams({ country, region, city }) })
      .then(({ data }) => {
        if (!live || !data) return;
        // A single business (or one street) is a point: give it some room.
        const pad = 0.01;
        setFlyTo({ key: `area-${placeKey}`, bounds: [[data.south - pad, data.west - pad], [data.north + pad, data.east + pad]] });
      })
      .catch(() => {});
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [placeKey]);

  // Live: everything re-reads on a timer while the tab is visible.
  useEffect(() => {
    const t = setInterval(() => { if (!document.hidden) bump(); }, REFRESH_MS);
    return () => clearInterval(t);
  }, [bump]);

  useEffect(() => {
    let live = true;
    setRefreshing(true);
    api.get('/api/prospector/stats', { params }).then(({ data }) => { if (live) setStats(data); })
      .catch((e) => toast.error(formatError(e))).finally(() => live && setRefreshing(false));
    return () => { live = false; };
  }, [params, version]);

  useEffect(() => {
    if (!debouncedView || tab !== 'find') return;
    const seq = ++mapSeq.current;
    setMapLoading(true);
    api.get('/api/prospector/map', { params: { ...params, zoom: debouncedView.zoom, bbox: debouncedView.bbox } })
      .then(({ data }) => { if (seq === mapSeq.current) setMapData(data); })
      .catch((e) => toast.error(formatError(e)))
      .finally(() => { if (seq === mapSeq.current) setMapLoading(false); });
  }, [params, debouncedView, version, tab]);

  const listBbox = areaOnly ? debouncedView?.bbox : undefined;
  useEffect(() => {
    if (tab !== 'find') return;
    const seq = ++listSeq.current;
    setListLoading(true);
    api.get('/api/prospector/list', { params: { ...params, sort, page, per_page: PER_PAGE, ...(listBbox ? { bbox: listBbox } : {}) } })
      .then(({ data }) => { if (seq === listSeq.current) setList(data); })
      .catch((e) => toast.error(formatError(e)))
      .finally(() => { if (seq === listSeq.current) setListLoading(false); });
  }, [params, sort, page, listBbox, version, tab]);

  const onBulk = async (change) => {
    if (change.status === 'do_not_contact' && !window.confirm(`Mark ${checked.length} businesses as do-not-contact?`)) return;
    try {
      const { data } = await api.post('/api/prospector/bulk', { ids: checked, ...change });
      toast.success(`${data.updated} updated${data.skipped_blocked ? ` · ${data.skipped_blocked} objected, left blocked` : ''}`); setChecked([]); bump();
    } catch (e) { toast.error(formatError(e)); }
  };
  const saveView = async () => {
    const name = window.prompt('Name this view');
    if (!name) return;
    try {
      await api.post('/api/prospector/views', { name, filters: toParamsKeep(filters) });
      const { data } = await api.get('/api/prospector/views'); setViews(data.rows); toast.success('View saved');
    } catch (e) { toast.error(formatError(e)); }
  };
  const deleteView = async (id) => { await api.delete(`/api/prospector/views/${id}`); setViews((v) => v.filter((x) => x.id !== id)); };
  const exportCsv = async () => {
    setExporting(true);
    try {
      const res = await api.get('/api/prospector/export.csv', { params, responseType: 'blob' });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement('a');
      a.href = url; a.download = `prospects-${new Date().toISOString().slice(0, 10)}.csv`; a.click();
      URL.revokeObjectURL(url);
    } catch (e) { toast.error(formatError(e)); } finally { setExporting(false); }
  };
  const addManual = async () => {
    const name = window.prompt('Business name');
    if (!name) return;
    const city = window.prompt('Town') || null;
    try {
      const { data } = await api.post('/api/prospector', { name, city, category_key: filters.category[0] || 'maler', country: filters.country || 'AT' });
      bump(); setSelected(data.id);
    } catch (e) { toast.error(formatError(e)); }
  };

  const web = stats?.by_web || {};
  const weak = (web.none || 0) + (web.bad || 0) + (web.lacking || 0);
  const inWork = stats ? ['researched', 'contacted', 'replied', 'demo', 'trial'].reduce((s, k) => s + (stats.by_status[k] || 0), 0) : 0;

  return (
    <div className="min-h-screen bg-cream" data-testid="prospector-page">
      <header className="admin-header">
        <div className="max-w-[1500px] mx-auto px-4 sm:px-6 h-14 flex items-center gap-3">
          <Link to="/admin" className="text-ink-soft hover:text-ink" aria-label="Back to admin"><ArrowLeft size={18} /></Link>
          <span className="admin-logo-mark"><Radar size={18} strokeWidth={1.75} /></span>
          <span className="font-headings font-bold text-ink text-lg">Prospector</span>
          <span className="admin-badge hidden sm:inline-flex">owner only</span>
          <nav className="flex-1 hidden md:flex gap-0.5 ml-2">
            {TABS.map(([k, l]) => (
              <button key={k} onClick={() => setTab(k)} data-testid={`tab-${k}`}
                className={`px-3 h-9 rounded-full text-[13px] font-semibold whitespace-nowrap ${tab === k ? 'bg-ink text-paper' : 'text-ink-soft hover:text-ink'}`}>
                {l}{k === 'followups' && stats?.follow_due ? <span className="ml-1.5 bg-red-warn text-paper rounded-full px-1.5 text-[10px]">{stats.follow_due}</span> : null}
              </button>
            ))}
          </nav>
          <div className="flex-1 md:hidden" />
          <button onClick={addManual} className="hidden md:inline-flex h-9 px-3 rounded-full border border-sm-border bg-paper text-[13px] font-medium text-ink items-center gap-1.5 hover:border-ink-muted"><Plus size={14} />Add</button>
          <button onClick={bump} className="w-9 h-9 rounded-full hover:bg-cream-deep flex items-center justify-center text-ink-soft" aria-label="Refresh" title="Refreshes by itself every minute">
            <RefreshCw size={15} className={refreshing ? 'animate-spin' : ''} />
          </button>
        </div>
      </header>

      <main className="max-w-[1500px] mx-auto px-3 sm:px-6 py-4 pb-24 md:pb-6 space-y-4">
        {tab !== 'followups' && tab !== 'compliance' && (
          <FilterBar filters={filters} setFilters={setFilters} meta={meta} views={views}
            onSaveView={saveView} onDeleteView={deleteView} onExport={exportCsv} exporting={exporting} />
        )}

        {tab === 'find' && (
          <>
            <div className="grid gap-3 grid-cols-2 md:grid-cols-3 xl:grid-cols-6" data-testid="prospector-kpis">
              <Kpi label="Businesses" value={fmt(stats?.total)} sub={stats ? `${fmt(stats.at)} AT · ${fmt(stats.de)} DE` : ''} />
              <Kpi label="Weak web presence" value={fmt(weak)} sub={stats ? `${pct(weak, stats.total)} · none, bad or lacking` : ''} tone="text-red-warn"
                onClick={() => setFilters((f) => ({ ...f, web: ['none', 'bad', 'lacking'] }))} />
              <Kpi label="With phone" value={fmt(stats?.with_phone)} sub={stats ? pct(stats.with_phone, stats.total) : ''} onClick={() => setFilters((f) => ({ ...f, has_phone: true }))} />
              <Kpi label="With e-mail" value={fmt(stats?.with_email)} sub={stats ? pct(stats.with_email, stats.total) : ''} onClick={() => setFilters((f) => ({ ...f, has_email: true }))} />
              <Kpi label="In work" value={fmt(inWork)} sub={stats ? `${fmt(stats.by_status.customer || 0)} customers` : ''} onClick={() => setTab('pipeline')} />
              <Kpi label="Follow-ups due" value={fmt(stats?.follow_due)} sub={`average fit ${stats?.avg_fit ?? '–'}`} tone={stats?.follow_due ? 'text-red-warn' : undefined} onClick={() => setTab('followups')} />
            </div>

            {stats && stats.total > 0 && (
              <div className="bg-paper rounded-[14px] border border-sm-border px-3.5 py-2.5 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[12px]">
                <span className="font-semibold text-ink">Website rating</span>
                <div className="flex h-2.5 flex-1 min-w-[160px] rounded-full overflow-hidden bg-cream-deep">
                  {Object.keys(WEB).map((k) => (web[k] ? <div key={k} style={{ width: `${(web[k] / stats.total) * 100}%`, background: WEB[k].color }} title={`${WEB[k].label}: ${fmt(web[k])}`} /> : null))}
                </div>
                {Object.keys(WEB).map((k) => (web[k] ? (
                  <button key={k} onClick={() => setFilters((f) => ({ ...f, web: [k] }))} className="inline-flex items-center gap-1 text-ink-soft hover:text-ink">
                    <span className="w-2 h-2 rounded-full" style={{ background: WEB[k].color }} />{WEB[k].label} <b className="text-ink tabular-nums">{fmt(web[k])}</b>
                  </button>
                ) : null))}
              </div>
            )}

            <div ref={mapRef} className="scroll-mt-16">
            <ProspectMap data={mapData} loading={mapLoading} onView={setView} onPick={setSelected} selectedId={selected}
              flyTo={flyTo} layer={layer} setLayer={setLayer} catLabel={catLabel} />
            </div>
            <div ref={listRef} className="scroll-mt-16">
            <ProspectTable data={list} loading={listLoading} sort={sort} setSort={setSort} page={page} setPage={goPage} perPage={PER_PAGE}
              catLabel={catLabel} onPick={setSelected} selectedId={selected} checked={checked} setChecked={setChecked} onBulk={onBulk}
              areaOnly={areaOnly} setAreaOnly={setAreaOnly} />
            </div>
          </>
        )}
        {tab === 'pipeline' && <PipelineTab stats={stats} catLabel={catLabel} onPick={setSelected} version={version} />}
        {tab === 'followups' && <FollowUpsTab catLabel={catLabel} onPick={setSelected} version={version} />}
        {tab === 'sourcing' && <SourcingTab meta={meta} catLabel={catLabel} stats={stats} onChanged={bump} params={params} />}
        {tab === 'compliance' && <ComplianceTab stats={stats} onChanged={bump} />}
      </main>

      {selected && (
        <>
          <div className="fixed inset-0 bg-ink/20 z-[1050] sm:hidden" onClick={() => setSelected(null)} />
          <ProspectDrawer id={selected} onClose={() => setSelected(null)} onChanged={bump} catLabel={catLabel}
            onLocate={(p) => {
              setTab('find');
              setFlyTo({ key: `${p.id}-${Date.now()}`, lat: p.lat, lng: p.lng, zoom: 16 });
              // On a phone the panel covers the map, so close it to show the spot.
              if (window.innerWidth < 640) setSelected(null);
              setTimeout(() => mapRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50);
            }} />
        </>
      )}

      {/* Phones: the sections live in a bar at the bottom, in thumb reach. */}
      <nav className="md:hidden fixed bottom-0 inset-x-0 z-[1000] bg-paper border-t border-sm-border grid grid-cols-5 pb-[env(safe-area-inset-bottom)]" data-testid="prospector-bottom-nav">
        {TABS.map(([k, l, Icon]) => (
          <button key={k} onClick={() => { setTab(k); window.scrollTo({ top: 0 }); }} data-testid={`mtab-${k}`}
            className={`relative flex flex-col items-center justify-center gap-0.5 h-14 text-[10.5px] font-semibold ${tab === k ? 'text-teal' : 'text-ink-muted'}`}>
            <Icon size={19} strokeWidth={tab === k ? 2.2 : 1.8} />
            {l}
            {k === 'followups' && stats?.follow_due ? <span className="absolute top-1.5 right-[22%] bg-red-warn text-paper rounded-full px-1 min-w-[16px] text-[9.5px] leading-4">{stats.follow_due}</span> : null}
          </button>
        ))}
      </nav>
    </div>
  );
}

/* Saved views keep arrays as arrays, so they load back into the filter state. */
function toParamsKeep(f) {
  const out = {};
  Object.entries(f).forEach(([k, v]) => {
    if (v === null || v === '' || v === false || v === 0 || (Array.isArray(v) && !v.length)) return;
    out[k] = v;
  });
  return out;
}
