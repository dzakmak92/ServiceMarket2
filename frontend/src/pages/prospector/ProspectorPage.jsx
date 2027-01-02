import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import ToCampaignDialog from '../owner/kampagnen/ToCampaignDialog';
import { toast } from 'sonner';
import { Radar, ArrowLeft, RefreshCw, Plus, Search, KanbanSquare, CalendarClock, Download, ShieldCheck, Lock, MousePointerClick } from 'lucide-react';
import api, { formatError } from '../../api/client';
import LoadError from '../../components/LoadError';
import useUnsavedGuard from '../../hooks/useUnsavedGuard';
import { useLang } from '../../contexts/LangContext';
import useEscapeKey from '../../hooks/useEscapeKey';
import { Chips, useWide } from '../pro/arbeit/ui';
import { EMPTY_FILTERS, toParams, useDebounced, fmt, pct, STATUS, isoDay } from './lib';
import { pickedNames } from './prospectorLogic';
import FilterBar from './FilterBar';
import ProspectMap from './ProspectMap';
import ProspectTable from './ProspectTable';
import ProspectDrawer from './ProspectDrawer';
import AddProspectDialog from './AddProspectDialog';
import { PipelineTab, FollowUpsTab, SourcingTab, ComplianceTab } from './Tabs';
import './prospector.css';

/* The owner's prospecting workbench. One set of filters drives the map, the
   table, the numbers and the export, so they always describe the same list.

   Desk (≥ 1024 px, inside the app's sidebar shell): the design's screens 22
   and 23 — figures, filter pills, a Google-Maps-like map with the table
   under it, the chosen business on the right, and a bar for the ticked
   ones. Phone: its own header and bottom bar, map, cards, and the business
   sliding in over the page. */

const TABS = [['find', Search], ['pipeline', KanbanSquare], ['followups', CalendarClock], ['sourcing', Download], ['compliance', ShieldCheck]];
const PER_PAGE = 50;
const REFRESH_MS = 60000;

function loadSaved() {
  try { return { ...EMPTY_FILTERS, ...JSON.parse(localStorage.getItem('prospector.filters') || '{}') }; } catch { return { ...EMPTY_FILTERS }; }
}

/* One cell of the figures strip; a cell with onClick narrows the list. */
const Fig = ({ label, value, sub, onClick, tone, testid }) => {
  const El = onClick ? 'button' : 'div';
  return (
    <El type={onClick ? 'button' : undefined} onClick={onClick} className={`v ${tone || ''}`} data-testid={testid}>
      <span className="l">{label}</span>
      <span className="n"><b>{value}</b>{sub && <small>{sub}</small>}</span>
    </El>
  );
};

export default function ProspectorPage() {
  const { t } = useLang();
  const wide = useWide();
  /* ?tab= and ?p= open a tab or a business directly (links from Kampagnen). */
  const [address, setAddress] = useSearchParams();
  const asked = address.get('tab');
  const tab = TABS.some(([key]) => key === asked) ? asked : 'find';
  // A tab is a step in the history, so that back returns to the one before.
  const setTab = useCallback((k) => {
    const now = new URLSearchParams(window.location.search).get('tab') || 'find';
    if (k !== now) setAddress(k === 'find' ? {} : { tab: k });
  }, [setAddress]);
  // Desktop: the detail panel belongs to the Find tab, so leaving it lets go of
  // the open business instead of popping it up again as an overlay.
  const goTab = (k) => { if (k !== tab) { if (selected && !mayLeave()) return; setSelected(null); } setTab(k); };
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
  const [selected, setSelected] = useState(() => new URLSearchParams(window.location.search).get('p'));
  const [toCampaign, setToCampaign] = useState(false);
  const [unsaved, setUnsaved] = useState(false);
  const [failed, setFailed] = useState(null);
  useUnsavedGuard(unsaved);
  const [flash, setFlash] = useState(0);
  const [flyTo, setFlyTo] = useState(null);
  const [views, setViews] = useState([]);
  const [version, setVersion] = useState(0);
  const [exporting, setExporting] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [adding, setAdding] = useState(false);
  const mapSeq = useRef(0);
  const listSeq = useRef(0);
  const mapRef = useRef(null);
  const names = useRef({});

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

  /* These read again every minute: one line with a retry, not a new toast each time. */
  const hasMeta = !!meta;
  useEffect(() => {
    if (!hasMeta) api.get('/api/prospector/meta').then(({ data }) => setMeta(data)).catch(setFailed);
  }, [version, hasMeta]);
  useEffect(() => {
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
    const id = setInterval(() => { if (!document.hidden) bump(); }, REFRESH_MS);
    return () => clearInterval(id);
  }, [bump]);

  useEffect(() => {
    let live = true;
    setRefreshing(true);
    api.get('/api/prospector/stats', { params }).then(({ data }) => { if (live) { setStats(data); setFailed(null); } })
      .catch((e) => { if (live) setFailed(e); }).finally(() => live && setRefreshing(false));
    return () => { live = false; };
  }, [params, version]);

  useEffect(() => {
    if (!debouncedView || tab !== 'find') return;
    const seq = ++mapSeq.current;
    setMapLoading(true);
    api.get('/api/prospector/map', { params: { ...params, zoom: debouncedView.zoom, bbox: debouncedView.bbox } })
      .then(({ data }) => {
        if (seq !== mapSeq.current) return;
        (data.points || []).forEach((p) => { names.current[p.id] = p.name; });
        setMapData(data);
      })
      .catch((e) => { if (seq === mapSeq.current) setFailed(e); })
      .finally(() => { if (seq === mapSeq.current) setMapLoading(false); });
  }, [params, debouncedView, version, tab]);

  const listBbox = areaOnly ? debouncedView?.bbox : undefined;
  useEffect(() => {
    if (tab !== 'find') return;
    const seq = ++listSeq.current;
    setListLoading(true);
    api.get('/api/prospector/list', { params: { ...params, sort, page, per_page: PER_PAGE, ...(listBbox ? { bbox: listBbox } : {}) } })
      .then(({ data }) => {
        if (seq !== listSeq.current) return;
        (data.rows || []).forEach((r) => { names.current[r.id] = r.name; });
        setList(data);
      })
      .catch((e) => { if (seq === listSeq.current) setFailed(e); })
      .finally(() => { if (seq === listSeq.current) setListLoading(false); });
  }, [params, sort, page, listBbox, version, tab]);

  const bulking = useRef(false);
  const onBulk = async (change) => {
    if (bulking.current) return;
    if (change.status === 'do_not_contact' && !window.confirm(t('rsp_bulk_dnc_confirm', { n: checked.length }))) return;
    bulking.current = true;
    try {
      const { data } = await api.post('/api/prospector/bulk', { ids: checked, ...change });
      toast.success(data.skipped_blocked ? t('rsp_bulk_done_skipped', { n: data.updated, m: data.skipped_blocked }) : t('rsp_bulk_done', { n: data.updated }));
      setChecked([]); bump();
    } catch (e) { toast.error(formatError(e)); } finally { bulking.current = false; }
  };
  const saveView = async () => {
    const name = window.prompt(t('rsp_view_name'));
    if (!name) return;
    try {
      await api.post('/api/prospector/views', { name, filters: toParamsKeep(filters) });
      const { data } = await api.get('/api/prospector/views'); setViews(data.rows); toast.success(t('rsp_view_saved'));
    } catch (e) { toast.error(formatError(e)); }
  };
  const deleteView = async (id) => {
    try { await api.delete(`/api/prospector/views/${id}`); setViews((v) => v.filter((x) => x.id !== id)); } catch (e) { toast.error(formatError(e)); }
  };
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
  const addManual = () => setAdding(true);
  const setQ = useCallback((q) => setFilters((f) => ({ ...f, q })), []);
  const togglePick = useCallback((id, name) => {
    if (name) names.current[id] = name;
    setChecked((c) => (c.includes(id) ? c.filter((x) => x !== id) : [...c, id]));
  }, []);
  /* A pin on the desk shows its business on the right at once; on a phone
     the bubble comes first and "Details" opens the business. */
  const now = useRef({});
  now.current = { selected, unsaved, t };
  const mayLeave = useCallback(() => !now.current.unsaved || window.confirm(now.current.t('sh_discard')), []);
  const pick = useCallback((id) => { if (id === now.current.selected || mayLeave()) setSelected(id); }, [mayLeave]);
  const pickOnMap = useCallback((id) => { if (wide) pick(id); }, [wide, pick]);
  const openDetails = useCallback((id) => { pick(id); setFlash(Date.now()); }, [pick]);
  const gone = useCallback(() => setSelected(null), []);
  const over = !!selected && (!wide || tab !== 'find');
  const closeOver = useEscapeKey(over, gone, { dirty: unsaved });
  const closeBeside = useCallback(() => { if (mayLeave()) setSelected(null); }, [mayLeave]);
  const closeDetails = over ? closeOver : closeBeside;
  const locate = useCallback((p) => {
    setTab('find');
    setFlyTo({ key: `${p.id}-${Date.now()}`, lat: p.lat, lng: p.lng, zoom: 16 });
    // On a phone the panel covers the map, so close it to show the spot.
    if (window.innerWidth < 640) setSelected(null);
    setTimeout(() => mapRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50);
  }, [setTab]);

  const web = stats?.by_web || {};
  const weak = (web.none || 0) + (web.bad || 0) + (web.lacking || 0);
  const inWork = stats ? ['researched', 'contacted', 'replied', 'demo', 'trial'].reduce((s, k) => s + (stats.by_status[k] || 0), 0) : 0;
  const tabLabel = (k) => t(`rsp_tab_${k}`);

  const figures = tab === 'find' && (
    <div className="rsp-strip" data-testid="prospector-kpis">
      <Fig testid="kpi-total" label={t('rsp_kpi_total')} value={fmt(stats?.total)} sub={stats ? `${fmt(stats.at)} AT · ${fmt(stats.de)} DE` : ''} />
      <Fig testid="kpi-weak" label={t('rsp_kpi_weak')} value={fmt(weak)} tone="bad" sub={stats ? `${pct(weak, stats.total)} · ${t('rsp_kpi_weak_sub')}` : ''}
        onClick={() => setFilters((f) => ({ ...f, web: ['none', 'bad', 'lacking'] }))} />
      <Fig testid="kpi-phone" label={t('rsp_kpi_phone')} value={fmt(stats?.with_phone)} sub={stats ? pct(stats.with_phone, stats.total) : ''}
        onClick={() => setFilters((f) => ({ ...f, has_phone: true }))} />
      <Fig testid="kpi-email" label={t('rsp_kpi_email')} value={fmt(stats?.with_email)} sub={stats ? pct(stats.with_email, stats.total) : ''}
        onClick={() => setFilters((f) => ({ ...f, has_email: true }))} />
      <Fig testid="kpi-work" label={t('rsp_kpi_work')} value={fmt(inWork)} tone="ok" sub={stats ? t('rsp_kpi_customers', { n: fmt(stats.by_status.customer || 0) }) : ''}
        onClick={() => goTab('pipeline')} />
      <Fig testid="kpi-due" label={t('rsp_kpi_due')} value={fmt(stats?.follow_due)} tone={stats?.follow_due ? 'warn' : ''} sub={t('rsp_kpi_avg_fit', { n: stats?.avg_fit ?? '–' })}
        onClick={() => goTab('followups')} />
    </div>
  );

  const filterBar = tab !== 'followups' && tab !== 'compliance' && (
    <FilterBar t={t} filters={filters} setFilters={setFilters} meta={meta} views={views} total={stats?.total} webCounts={stats?.by_web}
      onSaveView={saveView} onDeleteView={deleteView} onExport={exportCsv} exporting={exporting} showSearch={tab !== 'find'} />
  );

  const map = (
    <div ref={mapRef} className="scroll-mt-20">
      <ProspectMap t={t} data={mapData} loading={mapLoading} onView={setView} onPick={pickOnMap} onOpen={openDetails} selectedId={selected}
        checked={checked} flyTo={flyTo} layer={layer} setLayer={setLayer} catLabel={catLabel} q={filters.q} setQ={setQ} />
    </div>
  );
  const table = (
    <div ref={listRef} className="scroll-mt-20">
      <ProspectTable t={t} data={list} loading={listLoading} sort={sort} setSort={setSort} page={page} setPage={goPage} perPage={PER_PAGE}
        catLabel={catLabel} onPick={pick} selectedId={selected} checked={checked} setChecked={setChecked}
        areaOnly={areaOnly} setAreaOnly={setAreaOnly} />
    </div>
  );
  const picked = pickedNames(checked, names.current);
  const selbar = checked.length > 0 && (
    <div className="rsp-selbar" data-testid="bulk-bar">
      <span className="sb-n"><b>{t('rsp_n_picked_bar', { n: checked.length })}</b>
        <span className="who">{picked.names.join(' · ')}{picked.unknown ? ` · ${t('rsp_n_more', { n: picked.unknown })}` : ''}</span></span>
      <select defaultValue="" aria-label={t('rsp_bulk_stage')} data-testid="bulk-stage"
        onChange={(e) => { if (e.target.value) { onBulk({ status: e.target.value }); e.target.value = ''; } }}>
        <option value="">{t('rsp_bulk_stage')}</option>
        {Object.keys(STATUS).map((k) => <option key={k} value={k}>{t(`rsp_st_${k}`)}</option>)}
      </select>
      <select defaultValue="" aria-label={t('rsp_bulk_prio')} data-testid="bulk-prio"
        onChange={(e) => { if (e.target.value !== '') { onBulk({ priority: Number(e.target.value) }); e.target.value = ''; } }}>
        <option value="">{t('rsp_bulk_prio')}</option>
        <option value="3">{t('rsp_prio_3')} ★★★</option><option value="2">{t('rsp_prio_2')} ★★</option><option value="1">{t('rsp_prio_1')} ★</option><option value="0">{t('rsp_prio_0')}</option>
      </select>
      <select defaultValue="" aria-label={t('rsp_bulk_follow')} data-testid="bulk-follow"
        onChange={(e) => { if (e.target.value) { onBulk(e.target.value === 'clear' ? { clear_follow_up: true } : { next_follow_up: isoDay(Number(e.target.value)) }); e.target.value = ''; } }}>
        <option value="">{t('rsp_bulk_follow')}</option><option value="1">{t('rsp_fu_1')}</option><option value="3">{t('rsp_fu_3')}</option>
        <option value="7">{t('rsp_fu_7')}</option><option value="14">{t('rsp_fu_14')}</option><option value="clear">{t('rsp_fu_clear')}</option>
      </select>
      <button type="button" className="q2" onClick={() => setToCampaign(true)} data-testid="bulk-campaign">{t('rsp_to_campaign')}</button>
      <button type="button" className="q2" onClick={() => setChecked([])} data-testid="bulk-clear">{t('rsp_unpick')}</button>
    </div>
  );

  const drawerProps = {
    id: selected, onClose: closeDetails, onGone: gone, onUnsaved: setUnsaved, onChanged: bump, catLabel, onLocate: locate,
    picked: checked.includes(selected), onTogglePick: togglePick,
  };

  return (
    <div className="rsp min-h-screen bg-cream" data-testid="prospector-page">
      {!wide && (
        <header className="admin-header">
          <div className="px-4 h-14 flex items-center gap-3">
            <Link to="/admin" className="tap-44 text-ink-soft hover:text-ink" aria-label={t('rsp_back_admin')}><ArrowLeft size={18} /></Link>
            <span className="admin-logo-mark"><Radar size={18} strokeWidth={1.75} /></span>
            <span className="font-headings font-bold text-ink text-lg">Prospector</span>
            <span className="admin-badge hidden sm:inline-flex"><Lock size={11} className="mr-1" />{t('rsp_owner_badge')}</span>
            <div className="flex-1" />
            <button type="button" onClick={addManual} className="tap-44 h-9 px-3 rounded-[10px] border border-[#9c8866] bg-paper text-[13px] font-semibold text-ink inline-flex items-center gap-1.5" data-testid="add-prospect-phone"><Plus size={14} />{t('rsp_add_short')}</button>
            <button type="button" onClick={bump} className="tap-44 w-9 h-9 rounded-full hover:bg-cream-deep flex items-center justify-center text-ink-soft" aria-label={t('rsp_refresh')} title={t('rsp_refresh_hint')}>
              <RefreshCw size={15} className={refreshing ? 'animate-spin' : ''} />
            </button>
          </div>
        </header>
      )}

      <main className={wide ? 'px-6 xl:px-8 py-6 max-w-[1680px] mx-auto' : 'px-3 py-4 pb-24'}>
        {wide && (
          <>
            <div className="rsp-head">
              <div className="min-w-0">
                <p className="meta"><span>{t('rsp_intro')} ·</span>
                  <span className="inline-flex items-center gap-1" data-testid="owner-only"><Lock size={13} aria-hidden="true" />{t('rsp_owner_only')}</span></p>
                <h1>Prospector</h1>
              </div>
              <div className="rsp-acts">
                <button type="button" className="rsp-btn" onClick={() => goTab('compliance')} data-testid="open-blocklist"><ShieldCheck size={17} />{t('rsp_blocklist')}</button>
                <button type="button" className="rsp-btn" onClick={addManual} data-testid="add-prospect"><Plus size={17} />{t('rsp_add')}</button>
                <button type="button" className="rsp-btn icon" onClick={bump} aria-label={t('rsp_refresh')} title={t('rsp_refresh_hint')} data-testid="refresh">
                  <RefreshCw size={16} className={refreshing ? 'animate-spin' : ''} />
                </button>
              </div>
            </div>
            <div className="mb-3.5 w-[640px] max-w-full">
              <Chips value={tab} onChange={goTab} testid="tab" options={TABS.map(([k]) => ({
                key: k, label: tabLabel(k), count: k === 'followups' && stats?.follow_due ? stats.follow_due : null,
              }))} />
            </div>
          </>
        )}

        {failed && <LoadError error={failed} compact className="mb-3" onRetry={() => { setFailed(null); bump(); }} />}
        {figures}
        {filterBar}

        {tab === 'find' && (wide ? (
          <div className="rsp-grid">
            <div className="min-w-0">
              <div className="rsp-card">{map}{table}</div>
              <p className="text-[12px] leading-4 text-ink-muted mt-2 mx-0.5">{t('rsp_data_note')}</p>
              {selbar}
            </div>
            {selected
              ? <ProspectDrawer key="det" inline flash={flash} {...drawerProps} />
              : (
                <aside className="rsp-det" data-testid="det-none">
                  <div className="rsp-det-empty">
                    <MousePointerClick size={26} className="mx-auto mb-2 opacity-60" aria-hidden="true" />
                    <p>{t('rsp_pick_hint')}</p>
                    {stats?.follow_due > 0 && (
                      <button type="button" className="rsp-btn sm mt-4" onClick={() => goTab('followups')}><CalendarClock size={15} />{t('rsp_due_n', { n: stats.follow_due })}</button>
                    )}
                  </div>
                </aside>
              )}
          </div>
        ) : (
          <div className="space-y-3">
            <div className="rsp-card">{map}</div>
            <div className="rsp-card">{table}</div>
            {selbar}
          </div>
        ))}
        {tab === 'pipeline' && <PipelineTab stats={stats} catLabel={catLabel} onPick={setSelected} version={version} />}
        {tab === 'followups' && <FollowUpsTab catLabel={catLabel} onPick={setSelected} version={version} />}
        {tab === 'sourcing' && <SourcingTab meta={meta} catLabel={catLabel} stats={stats} onChanged={bump} params={params} />}
        {tab === 'compliance' && <ComplianceTab stats={stats} onChanged={bump} />}
      </main>

      {toCampaign && checked.length > 0 && <ToCampaignDialog ids={checked} onClose={() => setToCampaign(false)} />}

      {adding && (
        <AddProspectDialog meta={meta} defaultCategory={filters.category[0] || ''} onClose={() => setAdding(false)}
          onCreated={(id) => { setAdding(false); bump(); setSelected(id); }} />
      )}

      {/* The business over the page: always on a phone, and on a desk when
          it was opened from a tab that has no right column. */}
      {selected && (!wide || tab !== 'find') && (
        <>
          <div className={`fixed inset-0 bg-ink/20 z-[1050] ${wide ? '' : 'sm:hidden'}`} onClick={closeDetails} />
          <ProspectDrawer {...drawerProps} />
        </>
      )}

      {/* Phones: the sections live in a bar at the bottom, in thumb reach. */}
      {!wide && (
        <nav className="fixed bottom-0 inset-x-0 z-[1000] bg-paper border-t border-[#e6d6b8] grid grid-cols-5 pb-[env(safe-area-inset-bottom)]" data-testid="prospector-bottom-nav">
          {TABS.map(([k, Icon]) => (
            <button type="button" key={k} onClick={() => { setTab(k); window.scrollTo({ top: 0 }); }} data-testid={`mtab-${k}`}
              className={`relative flex flex-col items-center justify-center gap-0.5 h-14 text-[12px] tracking-[-0.01em] font-semibold ${tab === k ? 'text-teal' : 'text-ink-muted'}`}>
              <Icon size={19} strokeWidth={tab === k ? 2.2 : 1.8} />
              <span className="truncate max-w-full px-0.5">{t(`rsp_mtab_${k}`)}</span>
              {k === 'followups' && stats?.follow_due ? <span className="absolute top-1.5 right-[22%] bg-red-warn text-paper rounded-full px-1 min-w-[18px] text-[12px] leading-[18px]">{stats.follow_due}</span> : null}
            </button>
          ))}
        </nav>
      )}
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
