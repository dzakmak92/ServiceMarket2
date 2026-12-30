import { useEffect, useState } from 'react';
import api from '../api/client';

/* Public holidays between two YYYY-MM-DD keys, as a Map key → [holiday]
   (GET /api/calendar/holidays: Austria or Germany by the business's country,
   plus its Bundesland when one is set in the calendar settings). A failure
   leaves the map empty; the calendar works without it. */
const cache = new Map();

export function holidayMap(list) {
  const m = new Map();
  (list || []).forEach((h) => {
    if (!m.has(h.date)) m.set(h.date, []);
    m.get(h.date).push(h);
  });
  return m;
}

/** After the Bundesland changed: forget what was fetched, and tell every
    calendar on the page to fetch again. */
export function clearHolidayCache() {
  cache.clear();
  if (typeof window !== 'undefined') window.dispatchEvent(new Event('sm:holidays-changed'));
}

export default function useHolidays(startKey, endKey) {
  const id = `${startKey}|${endKey}`;
  const [map, setMap] = useState(() => cache.get(id) || new Map());
  const [rev, setRev] = useState(0);
  useEffect(() => {
    const bump = () => setRev((r) => r + 1);
    window.addEventListener('sm:holidays-changed', bump);
    return () => window.removeEventListener('sm:holidays-changed', bump);
  }, []);
  useEffect(() => {
    if (!startKey || !endKey) return undefined;
    let live = true;
    if (cache.has(id)) { setMap(cache.get(id)); return undefined; }
    api.get('/api/calendar/holidays', { params: { start: startKey, end: endKey } })
      .then(({ data }) => {
        const m = holidayMap(data?.holidays);
        cache.set(id, m);
        if (live) setMap(m);
      })
      .catch(() => { if (live) setMap(new Map()); });
    return () => { live = false; };
  }, [id, startKey, endKey, rev]);
  return map;
}
