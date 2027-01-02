import { useCallback, useEffect, useRef, useState } from 'react';

/**
 * Loads something and keeps "failed" apart from "empty".
 *
 *   const jobs = useLoad(() => api.get('/api/jobs').then((r) => r.data), []);
 *   if (jobs.error && !jobs.data) return <LoadError error={jobs.error} onRetry={jobs.reload} />;
 *   if (jobs.loading && !jobs.data) return <Spinner />;
 *   return jobs.data.length ? <List … /> : <Empty />;     // really empty
 *
 * `data` is null until the first answer and stays the last good answer when a
 * later reload fails. An answer that arrives after a newer request, or after
 * the deps changed, is dropped; new deps start from null.
 */
export default function useLoad(fn, deps) {
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const run = useRef(0);
  const latest = useRef(fn);
  latest.current = fn;

  const reload = useCallback(async () => {
    run.current += 1;
    const mine = run.current;
    setState((s) => ({ ...s, loading: true }));
    try {
      const data = await latest.current();
      if (run.current === mine) setState({ data, error: null, loading: false });
    } catch (error) {
      if (run.current === mine) setState((s) => ({ ...s, error, loading: false }));
    }
  }, []);

  useEffect(() => {
    setState({ data: null, error: null, loading: true });
    reload();
    return () => { run.current += 1; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  return { ...state, reload };
}
