/* Shared vocabulary for the Prospector: one place for the labels and colours
   so the map, the table, the card and the charts never disagree. */
import { useEffect, useState } from 'react';

export const STATUS = {
  new:            { label: 'New',            color: '#94a3b8' },
  researched:     { label: 'Researched',     color: '#5b8fb0' },
  contacted:      { label: 'Contacted',      color: '#2d6a7f' },
  replied:        { label: 'Replied',        color: '#e8941a' },
  demo:           { label: 'Demo',           color: '#b7791f' },
  trial:          { label: 'Trial',          color: '#6b8e23' },
  customer:       { label: 'Customer',       color: '#3b6f32' },
  not_interested: { label: 'Not interested', color: '#7b8794' },
  do_not_contact: { label: 'Do not contact', color: '#c14655' },
};
export const PIPELINE = ['researched', 'contacted', 'replied', 'demo', 'trial', 'customer'];

/* Website rating. Colour always travels with the word, never alone. */
export const WEB = {
  none:        { label: 'No website',  color: '#475569', hint: 'No site of their own (or only a social / directory page)' },
  bad:         { label: 'Bad',         color: '#c14655', hint: 'Dated or broken: not mobile-ready, no HTTPS, placeholder' },
  lacking:     { label: 'Lacking',     color: '#d98310', hint: 'Works, but untended or missing the basics' },
  good:        { label: 'Good',        color: '#3b6f32', hint: 'Current, mobile-ready and looked after' },
  unreachable: { label: 'Unreachable', color: '#7c6f9b', hint: 'Did not answer, or blocked the check' },
  pending:     { label: 'Not checked', color: '#94a3b8', hint: 'Waiting for the website check' },
};
export const WEB_ORDER = ['none', 'bad', 'lacking', 'good', 'unreachable', 'pending'];

export const WAVE = { 1: 'Calculator live', 2: 'Same workflow', 9: 'On hold' };

export const WEB_PARTS = [
  ['mobile', 'Mobile layout', 18], ['modern', 'Modern markup', 16], ['content', 'Content', 12],
  ['contact', 'Contact options', 12], ['engage', 'Booking, chat, tracking', 10], ['https', 'HTTPS', 8],
  ['fresh', 'Up to date', 8], ['legal', 'Imprint & privacy', 8], ['meta', 'Search & sharing', 8],
];

export const EMPTY_FILTERS = {
  country: '', region: '', city: '', category: [], wave: [], web: [], status: [], q: '',
  has_phone: null, has_email: null, has_website: null, sole: null,
  min_fit: 0, min_rating: '', max_reviews: '', follow_up: '', source: '',
  include_dnc: false,
};

/** Filters → query params, leaving out everything that is not set. */
export function toParams(f, extra = {}) {
  const p = {};
  Object.entries({ ...f, ...extra }).forEach(([k, v]) => {
    if (v === null || v === undefined || v === '' || v === false || v === 0) return;
    if (Array.isArray(v)) { if (v.length) p[k] = v.join(','); return; }
    p[k] = v;
  });
  return p;
}

export function countActive(f) {
  return Object.keys(toParams(f)).length;
}

export function useDebounced(value, ms = 350) {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}

export const fmt = (n) => (n === null || n === undefined ? '–' : Number(n).toLocaleString('de-AT'));
export const pct = (a, b) => (b ? `${Math.round((a / b) * 100)} %` : '–');
export const fmtDate = (d) => (d ? new Date(d).toLocaleDateString('de-AT', { day: '2-digit', month: '2-digit', year: 'numeric' }) : '–');
export const fmtDateTime = (d) => (d ? new Date(d).toLocaleString('de-AT', { day: '2-digit', month: '2-digit', year: '2-digit', hour: '2-digit', minute: '2-digit' }) : '–');
export const isoDay = (offset = 0) => {
  const d = new Date(); d.setDate(d.getDate() + offset);
  return d.toISOString().slice(0, 10);
};

/** The same arithmetic as the `fit` column, itemised for the card. */
export function fitParts(p) {
  const web = { none: 25, bad: 25, lacking: 20, unreachable: 15, pending: 10 }[p.web_label] ?? 8;
  const rc = p.review_count;
  return [
    ['Trade', p.wave === 1 ? 30 : p.wave === 2 ? 20 : 5, 30, WAVE[p.wave] || ''],
    ['Website gap', web, 25, WEB[p.web_label]?.label || ''],
    ['Phone', p.phone ? 10 : 0, 10, p.phone ? 'listed' : 'none'],
    ['E-mail', p.email ? 10 : 0, 10, p.email ? 'published' : 'none'],
    ['Size', rc == null || rc < 5 ? 8 : rc <= 150 ? 15 : 5, 15, rc == null ? 'no reviews' : `${rc} reviews`],
    ['Reputation', p.rating >= 4.3 ? 10 : p.rating >= 3.5 ? 5 : 0, 10, p.rating ? `${p.rating} ★` : 'unrated'],
  ];
}

/* Google's documented Maps URL. `query` is required; `query_place_id` pins
   the exact listing. The older `/maps/place/?q=place_id:` form is not
   supported and opens Maps without a location, above all in the phone app. */
export function mapsUrl(p) {
  const text = [p.name, p.address || [p.street, [p.postal_code, p.city].filter(Boolean).join(' ')].filter(Boolean).join(', ')]
    .filter(Boolean).join(', ');
  const q = text || (p.lat && p.lng ? `${p.lat},${p.lng}` : '');
  const base = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(q)}`;
  return p.place_id ? `${base}&query_place_id=${encodeURIComponent(p.place_id)}` : base;
}

export function WebBadge({ label, score, small }) {
  const w = WEB[label] || WEB.pending;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full font-semibold whitespace-nowrap ${small ? 'text-[10px] px-1.5 py-0.5' : 'text-[11px] px-2 py-0.5'}`}
      style={{ background: `${w.color}1a`, color: w.color }}
      title={w.hint}
    >
      <span className="w-1.5 h-1.5 rounded-full" style={{ background: w.color }} />
      {w.label}{score != null && ['bad', 'lacking', 'good'].includes(label) ? ` · ${score}` : ''}
    </span>
  );
}

export function StatusBadge({ status }) {
  const s = STATUS[status] || STATUS.new;
  return (
    <span className="inline-flex items-center gap-1 rounded-full text-[11px] font-semibold px-2 py-0.5 whitespace-nowrap"
      style={{ background: `${s.color}1f`, color: s.color === '#94a3b8' ? '#566c7e' : s.color }}>
      {s.label}
    </span>
  );
}

export function FitPill({ fit }) {
  const tone = fit >= 80 ? 'bg-teal text-paper' : fit >= 65 ? 'bg-teal-tint text-teal-deep' : 'bg-cream-deep text-ink-soft';
  return <span className={`inline-flex justify-center min-w-[30px] rounded-md text-[11px] font-bold px-1.5 py-0.5 tabular-nums ${tone}`}>{fit}</span>;
}
