import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';
import api from '../api/client';
import { useAuth } from './AuthContext';

/* The business's plan (GET /api/plan): status, days left, features, usage
   per section and held enquiries. Loaded once a tradesperson is signed in
   and onboarded, again on 'sm:plan-refresh' (the API client fires it after
   every 402, pages after creating a document) and when the page changes,
   at most once a minute. The server enforces; this only shows. */

const PlanContext = createContext({ plan: null, loading: false, error: false, refresh: () => {} });

const STALE_MS = 60 * 1000;

export function PlanProvider({ children }) {
  const { user } = useAuth();
  const location = useLocation();
  const active = user?.role === 'tradesperson' && !!user?.onboarding_complete;
  const [state, setState] = useState({ plan: null, loading: false, error: false });
  const loadedAt = useRef(0);
  const live = useRef(true);

  const refresh = useCallback(async () => {
    if (!active) {
      setState({ plan: null, loading: false, error: false });
      return;
    }
    setState((s) => ({ ...s, loading: true }));
    // One quiet retry after a short pause (a pool timeout answers 503 and
    // the next try usually works); then the banner says it failed.
    for (let attempt = 0; attempt < 2; attempt += 1) {
      try {
        const { data } = await api.get('/api/plan');
        loadedAt.current = Date.now();
        if (live.current) setState({ plan: data, loading: false, error: false });
        return;
      } catch {
        if (attempt === 0) await new Promise((r) => setTimeout(r, 1500));
      }
    }
    if (live.current) setState((s) => ({ ...s, loading: false, error: true }));
  }, [active]);

  useEffect(() => {
    live.current = true;
    return () => { live.current = false; };
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  useEffect(() => {
    const h = () => refresh();
    window.addEventListener('sm:plan-refresh', h);
    return () => window.removeEventListener('sm:plan-refresh', h);
  }, [refresh]);

  useEffect(() => {
    if (active && Date.now() - loadedAt.current > STALE_MS) refresh();
    // Only the path matters; refresh is stable while `active` is.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.pathname]);

  return (
    <PlanContext.Provider value={{ ...state, refresh }}>
      {children}
    </PlanContext.Provider>
  );
}

export function usePlan() {
  return useContext(PlanContext);
}

/** After a page created a document: the usage figures follow. */
export function planChanged() {
  if (typeof window !== 'undefined') window.dispatchEvent(new Event('sm:plan-refresh'));
}
