import React, { useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import PMProjectsPage from './PMProjectsPage';

/**
 * Aufträge — placeholder until the redesigned page lands.
 *
 * Shows today's job list (the plain jobs, `?mode=simple`, the same list the
 * home screen's Auftrag tile opens), so the sidebar entry and the route
 * /auftraege work now. PMProjectsPage reads its mode from the URL; it is
 * mounted only once the mode is there, so it loads its list once.
 */
export default function AuftraegePage() {
  const [params, setParams] = useSearchParams();
  const ready = params.get('mode') === 'simple';
  useEffect(() => {
    if (!ready) {
      const next = new URLSearchParams(params);
      next.set('mode', 'simple');
      setParams(next, { replace: true });
    }
  }, [ready, params, setParams]);
  return ready ? <PMProjectsPage /> : null;
}
