import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet.heat';
import 'leaflet/dist/leaflet.css';
import { MapContainer, TileLayer, CircleMarker, Marker, Tooltip, Popup, useMap, useMapEvents } from 'react-leaflet';
import { Search, X, Plus, Minus, MapPin, Loader2, Star, Phone, LayoutTemplate } from 'lucide-react';
import { fmt } from './lib';
import { pinGroup, legendCounts, PIN_COLOR } from './prospectorLogic';
import { StageTag, WebChip, Ref } from './ui';

/* The map, made to work like Google Maps (screen 22): a street map filling
   the card, a floating search box, a map/density switch, zoom buttons, one
   pin per business in the colour of its stage, and an info bubble with a
   link to the details. Zoomed out, the server's density cells show instead
   of pins (the map never loads every business of a country as pins). */

// Hover labels only where there is a mouse; on a phone a tap opens the bubble.
const CAN_HOVER = typeof window !== 'undefined' && window.matchMedia && window.matchMedia('(hover: hover)').matches;

/* Teardrop pin, tip at 0,0, head of radius r centred at 0,-c (the design's pinP). */
const pinPath = (r, c) => `M0 0C${(-r * 0.35).toFixed(1)} ${(-c * 0.42).toFixed(1)} ${-r} ${(-c + r * 0.8).toFixed(1)} ${-r} ${-c}A${r} ${r} 0 1 1 ${r} ${-c}C${r} ${(-c + r * 0.8).toFixed(1)} ${(r * 0.35).toFixed(1)} ${(-c * 0.42).toFixed(1)} 0 0Z`;
const ICONS = {};
function pinIcon(group, sel, ck) {
  const key = `${group}|${sel ? 1 : 0}|${ck ? 1 : 0}`;
  if (ICONS[key]) return ICONS[key];
  const r = sel ? 10.5 : 7; const c = sel ? 21 : 14;
  const w = 2 * r + 4; const h = c + r + 5;
  const mark = ck
    ? `<path d="${sel ? 'M-4.6 -21 L-1.4 -17.6 L4.8 -24.6' : 'M-3.3 -14 L-1 -11.5 L3.4 -16.6'}" fill="none" stroke="#fff" stroke-width="${sel ? 2.4 : 1.9}" stroke-linecap="round" stroke-linejoin="round"/>`
    : `<circle cx="0" cy="${-c}" r="${sel ? 4 : 2.6}" fill="#fff"/>`;
  const svg = `<svg width="${w}" height="${h}" viewBox="${-r - 2} ${-c - r - 2} ${w} ${h}" aria-hidden="true">`
    + `<ellipse cx="0" cy="0" rx="${sel ? 6 : 4}" ry="${sel ? 2.2 : 1.6}" fill="rgba(0,0,0,.22)"/>`
    + `<path d="${pinPath(r, c)}" fill="${PIN_COLOR[group]}" stroke="${ck ? '#1A3A52' : '#fff'}" stroke-width="${ck ? 1.6 : sel ? 1.8 : 1.3}"/>`
    + `${mark}</svg>`;
  ICONS[key] = L.divIcon({
    className: `rsp-pin${sel ? ' sel' : ''}`, html: svg, iconSize: [w, h], iconAnchor: [r + 2, c + r + 2], popupAnchor: [0, -(c + r)],
  });
  return ICONS[key];
}

/* Density, binned by the server. The weight is logarithmic: Vienna holds a
   hundred times the businesses of a market town, and a linear scale would
   paint one red dot on an otherwise empty map. */
function HeatLayer({ cells }) {
  const map = useMap();
  useEffect(() => {
    if (!cells.length) return undefined;
    let max = 1;
    for (let i = 0; i < cells.length; i += 1) if (cells[i][2] > max) max = cells[i][2];
    const denom = Math.log(1 + max);
    const layer = L.heatLayer(
      cells.map(([lat, lng, n]) => [lat, lng, Math.max(0.12, Math.log(1 + n) / denom)]),
      { radius: 17, blur: 15, minOpacity: 0.3, max: 1.0,
        gradient: { 0.25: '#5b8fb0', 0.5: '#2d6a7f', 0.7: '#f5a623', 0.88: '#e8941a', 1.0: '#c14655' } },
    ).addTo(map);
    return () => { map.removeLayer(layer); };
  }, [cells, map]);
  return null;
}

function ViewWatcher({ onView }) {
  const map = useMap();
  const report = useCallback(() => {
    const b = map.getBounds().pad(0.05);
    onView({
      zoom: map.getZoom(),
      bbox: [b.getSouth(), b.getWest(), b.getNorth(), b.getEast()].map((x) => x.toFixed(4)).join(','),
    });
  }, [map, onView]);
  useMapEvents({ moveend: report, zoomend: report });
  useEffect(() => { report(); }, [report]);
  return null;
}

function FlyTo({ target }) {
  const map = useMap();
  const last = useRef(null);
  useEffect(() => {
    if (target && target.key !== last.current) {
      last.current = target.key;
      if (target.bounds) map.flyToBounds(target.bounds, { padding: [24, 24], maxZoom: 14, duration: 0.8 });
      else map.flyTo([target.lat, target.lng], target.zoom || 15, { duration: 0.6 });
    }
  }, [target, map]);
  return null;
}

/* Hands the Leaflet map to the chrome outside it, and adds the scale bar. */
function Bridge({ onMap }) {
  const map = useMap();
  useEffect(() => {
    onMap(map);
    const scale = L.control.scale({ imperial: false, position: 'bottomleft', maxWidth: 90 }).addTo(map);
    return () => { scale.remove(); };
  }, [map, onMap]);
  return null;
}

/* The info bubble: enough to decide whether the details are worth a look. */
function Bubble({ p, t, catLabel, onOpen }) {
  return (
    <div data-testid="map-popup">
      <div className="nm">{p.name}</div>
      <div className="mt">{[p.city, t(`rsp_st_${p.do_not_contact ? 'do_not_contact' : (p.status || 'new')}`), `${t('rsp_fit')} ${p.fit}`].filter(Boolean).join(' · ')}</div>
      <div className="mt flex items-center gap-1.5 mt-0.5 min-w-0">
        <Ref code={p.ref_code} />
        <span className="truncate min-w-0">{catLabel ? catLabel(p.category_key) : p.category_key}</span>
      </div>
      <div className="mt mt-1 space-y-px">
        {p.rating
          ? <div className="inline-flex items-center gap-1"><Star size={11} className="rsp-star" fill="currentColor" />{p.rating.toFixed(1).replace('.', ',')} · {t('rsp_n_reviews', { n: p.review_count || 0 })}</div>
          : <div>{t('rsp_no_reviews')}</div>}
        {p.phone && <div className="flex items-center gap-1 tabular-nums"><Phone size={11} />{p.phone}</div>}
        {p.domain && <div className="truncate">{p.domain}</div>}
        {p.has_demo && <div className="flex items-center gap-1 text-[#5A3E8A] font-semibold"><LayoutTemplate size={11} />{t('rsp_demo_ready')}</div>}
        {p.do_not_contact && <div className="text-red-text font-semibold">{t('rsp_objected')}</div>}
      </div>
      <div className="pr">
        <WebChip label={p.web_label} t={t} />
        <button type="button" onClick={() => onOpen(p.id)} data-testid="map-popup-open">{t('rsp_details')}</button>
      </div>
    </div>
  );
}

export default function ProspectMap({
  t, data, loading, onView, onPick, onOpen, selectedId, checked, flyTo, layer, setLayer, catLabel, q, setQ,
}) {
  const [map, setMap] = useState(null);
  const markers = useRef({});
  const cells = data?.cells || [];
  const points = useMemo(() => data?.points || [], [data]);
  const showPoints = layer !== 'heat' && points.length > 0;
  const showHeat = layer === 'heat' || points.length === 0;
  const counts = useMemo(() => legendCounts(points), [points]);
  const ck = useMemo(() => new Set(checked || []), [checked]);

  /* The business picked in the table gets its bubble on the map, as a
     pin picked on the map does. */
  useEffect(() => {
    if (!selectedId || !showPoints) return;
    const m = markers.current[selectedId];
    if (m && !m.isPopupOpen()) m.openPopup();
  }, [selectedId, showPoints, points]);

  const LEG = [['new', counts.new], ['kon', counts.kon], ['demo', counts.demo], ['kunde', counts.kunde], ['off', counts.off]];

  return (
    <>
      <div className="rsp-leg" data-testid="map-legend">
        <span className="lg-t">
          <MapPin size={15} aria-hidden="true" />
          {loading && !data ? t('rsp_loading') : <><b>{t('rsp_n_businesses', { n: fmt(data?.total ?? 0) })}</b><span className="hidden xl:inline">{t('rsp_on_map')}</span></>}
        </span>
        {showPoints ? (
          <ul>
            {LEG.filter(([g, n]) => n > 0 || ['new', 'kon', 'demo', 'kunde'].includes(g)).map(([g, n]) => (
              <li key={g}><i className="rsp-lp" style={{ '--c': PIN_COLOR[g] }} />{t(`rsp_pin_${g}`)} <b>{n}</b></li>
            ))}
            {counts.dnc > 0 && <li><i className="rsp-lp sp" />{t('rsp_pin_dnc')} <b>{counts.dnc}</b></li>}
            {ck.size > 0 && <li><i className="rsp-lp" style={{ '--c': '#1A3A52' }} />{t('rsp_pin_checked')}</li>}
          </ul>
        ) : (
          <span className="rsp-heatkey ml-auto">{t('rsp_few')}<i />{t('rsp_many')}</span>
        )}
      </div>
      <div className="rsp-map" data-testid="prospector-map">
        <MapContainer center={[49.4, 12.2]} zoom={6} minZoom={5} maxZoom={18} preferCanvas scrollWheelZoom zoomControl={false}
          style={{ height: '100%', width: '100%' }}>
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            className="rsp-tiles"
          />
          <Bridge onMap={setMap} />
          <ViewWatcher onView={onView} />
          <FlyTo target={flyTo} />
          {showHeat && <HeatLayer cells={cells} />}
          {showPoints && points.filter((p) => p.do_not_contact).map((p) => (
            <CircleMarker key={p.id} center={[p.lat, p.lng]} radius={4.5} bubblingMouseEvents={false}
              pathOptions={{ color: '#8A9BAA', weight: 1.6, fillColor: '#fff', fillOpacity: 1 }}
              ref={(m) => { if (m) markers.current[p.id] = m; else delete markers.current[p.id]; }}
              eventHandlers={{ click: () => onPick(p.id) }}>
              {CAN_HOVER && <Tooltip direction="top" offset={[0, -4]}>{p.name} · {t('rsp_pin_dnc_hint')}</Tooltip>}
              <Popup className="rsp-bubble" maxWidth={260} minWidth={220} autoPanPaddingTopLeft={[16, 60]} autoPanPaddingBottomRight={[56, 24]}>
                <Bubble p={p} t={t} catLabel={catLabel} onOpen={onOpen} />
              </Popup>
            </CircleMarker>
          ))}
          {showPoints && points.filter((p) => !p.do_not_contact).map((p) => {
            const sel = p.id === selectedId;
            return (
              <Marker key={p.id} position={[p.lat, p.lng]} icon={pinIcon(pinGroup(p.status), sel, ck.has(p.id))}
                zIndexOffset={sel ? 1000 : 0} bubblingMouseEvents={false} keyboard
                title={CAN_HOVER ? undefined : p.name}
                ref={(m) => { if (m) markers.current[p.id] = m; else delete markers.current[p.id]; }}
                eventHandlers={{ click: () => onPick(p.id) }}>
                {CAN_HOVER && (
                  <Tooltip direction="top" offset={[0, sel ? -30 : -20]}>
                    <span className="font-semibold">{p.name}</span><br />
                    {t(`rsp_st_${p.status || 'new'}`)} · {t('rsp_web_short')}: {t(`rsp_web_${p.web_label || 'pending'}`)}
                  </Tooltip>
                )}
                <Popup className="rsp-bubble" maxWidth={260} minWidth={220} autoPanPaddingTopLeft={[16, 60]} autoPanPaddingBottomRight={[56, 24]}>
                  <Bubble p={p} t={t} catLabel={catLabel} onOpen={onOpen} />
                </Popup>
              </Marker>
            );
          })}
        </MapContainer>

        <div className="rsp-chrome">
          <label className="rsp-msearch">
            <Search size={16} aria-hidden="true" className="shrink-0" />
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t('rsp_map_search')} aria-label={t('rsp_map_search')}
              title={t('rsp_search_ph')} autoComplete="off" data-testid="prospector-search" />
            {q && <button type="button" onClick={() => setQ('')} aria-label={t('rsp_clear_search')}><X size={15} /></button>}
          </label>
          <div className="rsp-mtype" role="group" aria-label={t('rsp_map_view')}>
            {[['auto', t('rsp_layer_auto')], ['heat', t('rsp_layer_heat')], ['markers', t('rsp_layer_pins')]].map(([k, l]) => (
              <button type="button" key={k} onClick={() => setLayer(k)} className={layer === k ? 'on' : ''} aria-pressed={layer === k}
                data-testid={`map-layer-${k}`}>{l}</button>
            ))}
          </div>
          <div className="rsp-mzoom">
            <button type="button" onClick={() => map?.zoomIn()} aria-label={t('rsp_zoom_in')} data-testid="map-zoom-in"><Plus size={18} /></button>
            <button type="button" onClick={() => map?.zoomOut()} aria-label={t('rsp_zoom_out')} data-testid="map-zoom-out"><Minus size={18} /></button>
          </div>
          {loading && <span className="rsp-mload"><Loader2 size={13} className="animate-spin" />{t('rsp_loading')}</span>}
          {!showPoints && !loading && (
            <span className="rsp-mhint">{layer === 'heat' && points.length ? t('rsp_heat_on') : t('rsp_zoom_hint')}</span>
          )}
        </div>
      </div>
    </>
  );
}
