import { useEffect, useState } from 'react';
import api from '../api/client';
import { dayKey, overlaps } from '../utils/schedule';
import { blocksOf, blocksIn, daysOf } from '../utils/board';

/**
 * What a planned time would sit on top of, for the forms that have no
 * calendar beside them. Every appointment once, with its first shared block.
 * Without an answer from the server the form says nothing; it still saves.
 */
export default function useClashes(start, end, jobId) {
  const [list, setList] = useState([]);
  const a = start ? +start : 0;
  const b = end ? +end : 0;
  useEffect(() => {
    if (!a || !(b > a)) { setList([]); return undefined; }
    let live = true;
    const from = new Date(a);
    const days = Math.min(daysOf(from, new Date(b)), 45);
    const wait = setTimeout(() => {
      api.get('/api/jobs/appointments', { params: { day: dayKey(from), days, span: true } })
        .then(({ data }) => {
          if (!live) return;
          const mine = blocksOf({ start: from, end: new Date(b) });
          const rows = (data?.appointments || []).filter((x) => x.id !== jobId).map((x) => ({
            ...x, start: new Date(x.scheduled_start), end: new Date(x.scheduled_end || x.scheduled_start) }));
          const seen = new Set();
          setList(blocksIn(rows, from, days).filter((x) => {
            if (seen.has(x.id) || !mine.some((m) => overlaps(m, x))) return false;
            seen.add(x.id);
            return true;
          }));
        })
        .catch(() => { if (live) setList([]); });
    }, 250);
    return () => { live = false; clearTimeout(wait); };
  }, [a, b, jobId]);
  return list;
}
