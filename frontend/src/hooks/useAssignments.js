import { useCallback, useEffect, useRef, useState } from 'react';
import api from '../api/client';

/* Who is on which job (GET /api/assignments), for one job or for a range of
   days, and the people to choose from. Every place that changes one tells
   the others, so the calendar behind a job sheet is right when it closes. */
const CHANGED = 'sm:assignments-changed';
export const assignmentsChanged = () => window.dispatchEvent(new Event(CHANGED));

/** The names, for choosing and filtering. null while loading. */
export function usePeople() {
  const [people, setPeople] = useState(null);
  useEffect(() => {
    let live = true;
    api.get('/api/assignments/people')
      .then((r) => { if (live) setPeople(r.data?.people || []); })
      .catch(() => { if (live) setPeople([]); });
    return () => { live = false; };
  }, []);
  return people;
}

/** `query` is {job_id} or {start, days}; null loads nothing. */
export default function useAssignments(query) {
  const [rows, setRows] = useState(null);
  const [failed, setFailed] = useState(false);
  const seq = useRef(0);
  const key = query ? JSON.stringify(query) : '';

  const load = useCallback(() => {
    const mine = ++seq.current;
    if (!key) { setRows([]); return; }
    api.get('/api/assignments', { params: JSON.parse(key) })
      .then((r) => {
        if (mine !== seq.current) return;           // a newer request won
        setRows(r.data?.assignments || []);
        setFailed(false);
      })
      .catch(() => {
        if (mine !== seq.current) return;
        setRows([]);
        setFailed(true);
      });
  }, [key]);

  useEffect(() => {
    load();
    window.addEventListener(CHANGED, load);
    return () => { seq.current += 1; window.removeEventListener(CHANGED, load); };
  }, [load]);

  return { assignments: rows || [], loading: rows === null, failed, reload: load };
}
