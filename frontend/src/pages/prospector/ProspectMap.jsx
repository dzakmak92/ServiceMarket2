import React, { useCallback, useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet.heat';
import 'leaflet/dist/leaflet.css';
import { MapContainer, TileLayer, CircleMarker, Tooltip, Popup, useMap, useMapEvents } from 'react-leaflet';
import { Star, Phone, ArrowRight, LayoutTemplate } from 'lucide-react';
import { WEB, WEB_ORDER, STATUS } from './lib';

// Hover labels only where there is a mouse; on a phone a tap opens the popup.
const CAN_HOVER = typeof window !== 'undefined' && window.matchMedia && window.matchMedia('(hover: hover)').matches;

/* The small card a tapped dot opens: enough to decide whether the full
   profile is worth opening. */
function PointCard({ p, catLabel, onOpen }) {
  const w = WEB[p.web_label] || WEB.pending;
  const s = STATUS[p.status] || STATUS.new;
  return (
    <div className="w-[230px] font-body" data-testid="map-popup">
      <div className="text-[11px] text-ink-muted font-semibold truncate">{p.ref_code && <span className="font-mono text-[10.5px] text-ink-muted bg-cream-soft border border-sm-border rounded px-1 py-px mr-1 whitespace-nowrap" data-testid="ref-code">{p.ref_code}</span>}{catLabel ? catLabel(p.category_key) : p.category_key}{p.city ? ` · ${p.city}` : ''}</div>
      <div className="font-headings font-bold text-ink text-[14.5px] leading-snug mt-0.5 break-words">{p.name}</div>
      <div className="flex flex-wrap items-center gap-1.5 mt-1.5 text-[11px]">
        <span className="inline-flex items-center gap-1 rounded-full px-1.5 py-0.5 font-semibold" style={{ background: `${s.color}1f`, color: s.color === '#94a3b8' ? '#566c7e' : s.color }}>
          <span className="w-1.5 h-1.5 rounded-full" style={{ background: s.color }} />{s.label}</span>
        <span className="inline-flex items-center gap-1 text-ink-soft"><span className="w-2 h-2 rounded-full" style={{ background: w.color }} />Website: {w.label}</span>
        <span className="text-ink-soft">Fit {p.fit}</span>
      </div>
      <div className="mt-1.5 space-y-0.5 text-[12px] text-ink-soft">
        {p.rating ? <div className="inline-flex items-center gap-1"><Star size={11} className="text-amber-deep" fill="currentColor" />{p.rating.toFixed(1)} · {p.review_count || 0} reviews</div> : <div>No Google reviews</div>}
        {p.phone && <div className="flex items-center gap-1"><Phone size={11} />{p.phone}</div>}
        {p.domain && <div className="truncate">{p.domain}</div>}
        {p.has_demo && <div className="flex items-center gap-1 text-amber-text font-semibold"><LayoutTemplate size={11} />Demo website ready</div>}
        {p.do_not_contact && <div className="text-red-text font-semibold">Objected – do not contact</div>}
      </div>
      <button onClick={() => onOpen(p.id)} data-testid="map-popup-open"
        className="mt-2.5 w-full h-9 rounded-full bg-teal text-paper text-[12.5px] font-semibold inline-flex items-center justify-center gap-1.5 hover:bg-teal-deep">
        Open profile <ArrowRight size={14} />
      </button>
    </div>
  );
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

export default function ProspectMap({ data, loading, onView, onPick, selectedId, flyTo, layer, setLayer, catLabel }) {
  const cells = data?.cells || [];
  const points = data?.points || [];
  const showPoints = layer !== 'heat' && points.length > 0;
  const showHeat = layer === 'heat' || points.length === 0;
  return (
    <div className="relative rounded-[16px] overflow-hidden border border-sm-border bg-paper z-0 h-[420px] lg:h-[560px]" data-testid="prospector-map">
      <MapContainer center={[49.4, 12.2]} zoom={6} minZoom={5} maxZoom={18} preferCanvas scrollWheelZoom
        style={{ height: '100%', width: '100%' }}>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          className="prospector-tiles"
        />
        <ViewWatcher onView={onView} />
        <FlyTo target={flyTo} />
        {showHeat && <HeatLayer cells={cells} />}
        {showPoints && points.map((p) => {
          const w = WEB[p.web_label] || WEB.pending;
          const sel = p.id === selectedId;
          return (
            <CircleMarker key={p.id} center={[p.lat, p.lng]} radius={sel ? 9 : 6}
              pathOptions={{ color: sel ? '#1a3a52' : '#ffffff', weight: sel ? 3 : 1.5, fillColor: w.color, fillOpacity: 0.92 }}
              bubblingMouseEvents={false}>
              {CAN_HOVER && (
                <Tooltip direction="top" offset={[0, -6]}>
                  <span className="font-semibold">{p.name}</span><br />
                  {w.label} · fit {p.fit} · click for details
                </Tooltip>
              )}
              <Popup offset={[0, -4]} maxWidth={260} minWidth={230} autoPanPaddingTopLeft={[16, 60]} autoPanPaddingBottomRight={[16, 24]} className="prospect-popup">
                <PointCard p={p} catLabel={catLabel} onOpen={onPick} />
              </Popup>
            </CircleMarker>
          );
        })}
      </MapContainer>

      <div className="absolute top-3 right-3 z-[500] flex rounded-full bg-paper/95 shadow border border-sm-border p-0.5 text-[11px] font-semibold">
        {[['auto', 'Auto'], ['heat', 'Heat'], ['markers', 'Markers']].map(([k, l]) => (
          <button key={k} onClick={() => setLayer(k)}
            className={`px-2.5 py-1 rounded-full ${layer === k ? 'bg-ink text-paper' : 'text-ink-soft hover:text-ink'}`}>{l}</button>
        ))}
      </div>

      <div className="absolute bottom-3 left-3 z-[500] rounded-[12px] bg-paper/95 shadow border border-sm-border px-3 py-2 text-[11px] text-ink-soft max-w-[270px]">
        <div className="font-semibold text-ink mb-1">
          {loading ? 'Loading…' : `${(data?.total ?? 0).toLocaleString('de-AT')} businesses in view`}
        </div>
        {showPoints ? (
          <div className="flex flex-wrap gap-x-2.5 gap-y-1">
            {WEB_ORDER.slice(0, 5).map((k) => (
              <span key={k} className="inline-flex items-center gap-1">
                <span className="w-2 h-2 rounded-full" style={{ background: WEB[k].color }} />{WEB[k].label}
              </span>
            ))}
          </div>
        ) : (
          <div>
            <div className="h-1.5 rounded-full" style={{ background: 'linear-gradient(90deg,#5b8fb0,#2d6a7f,#f5a623,#e8941a,#c14655)' }} />
            <div className="flex justify-between mt-0.5"><span>few</span><span>many</span></div>
            <div className="mt-1 text-ink-muted">Zoom in to see single businesses, then tap a dot.</div>
          </div>
        )}
      </div>
    </div>
  );
}
