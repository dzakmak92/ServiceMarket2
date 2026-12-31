import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import api, { formatError, refreshSession, msSinceRefresh } from '../api/client';
import { setScopeUser } from '../utils/userScope';

// Renew a little before the 60-minute access token runs out, so downloads
// opened as plain links (PDFs) never meet an expired cookie.
const REFRESH_EVERY_MS = 45 * 60 * 1000;

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);      // null = loading, false = unauthenticated
  const [loading, setLoading] = useState(true);

  const checkAuth = useCallback(async () => {
    try {
      // validateStatus prevents Axios from throwing on 401 so we don't
      // pollute the browser console with expected "not logged in" errors.
      const opts = { validateStatus: (s) => s < 500 };
      let { data, status } = await api.get('/api/auth/me', opts);
      // Back after an hour away: the access cookie is gone but the refresh
      // cookie may still be good, so try it once before showing the login.
      if (status === 401 && await refreshSession()) {
        ({ data, status } = await api.get('/api/auth/me', opts));
      }
      // Before setUser, so the first render already reads this account's
      // drafts. `restored`: a session that was open before this page load.
      setScopeUser(status === 200 ? data?.id : null, { restored: true });
      setUser(status === 200 ? data : false);
    } catch {
      setScopeUser(null);
      setUser(false);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { checkAuth(); }, [checkAuth]);

  const signedIn = !!user;
  useEffect(() => {
    if (!signedIn) return undefined;
    const tick = () => {
      if (document.visibilityState === 'visible' && msSinceRefresh() >= REFRESH_EVERY_MS) {
        // A failed refresh is left to the next request's 401 handling.
        refreshSession();
      }
    };
    const id = setInterval(tick, 60 * 1000);
    document.addEventListener('visibilitychange', tick);
    return () => { clearInterval(id); document.removeEventListener('visibilitychange', tick); };
  }, [signedIn]);

  /* An admin with two-factor (W3-ADMINSEC) gets `{mfa_required, mfa_token}`
     instead of an account: no session yet, the sign-in page asks for the
     code and finishes with loginMfa. */
  const login = async (email, password) => {
    const { data } = await api.post('/api/auth/login', { email, password });
    if (data?.mfa_required) return data;
    setScopeUser(data?.id);
    setUser(data);
    return data;
  };

  const loginMfa = async (mfaToken, code) => {
    const { data } = await api.post('/api/auth/mfa/login', { mfa_token: mfaToken, code });
    setScopeUser(data?.id);
    setUser(data);
    return data;
  };

  const register = async (email, password, name, extra = {}) => {
    const { data } = await api.post('/api/auth/register', { email, password, name, ...extra });
    setScopeUser(data?.id);
    setUser(data);
    return data;
  };

  /* An invited employee set a password: the answer is the signed-in account. */
  const acceptInvite = async (body) => {
    const { data } = await api.post('/api/auth/staff-invite/accept', body);
    setScopeUser(data?.id);
    setUser(data);
    return data;
  };

  /* Signing out empties the per-account caches (utils/userScope): drafts,
     the pro's country, the weather and signed file URLs stay with their own
     account and are not shown to whoever signs in next on this browser.
     Unsent offline entries stay queued for this account (offline/queue). */
  const logout = async () => {
    await api.post('/api/auth/logout');
    setScopeUser(null);
    setUser(false);
  };

  const completeOnboarding = async (payload) => {
    // Accept either the new full payload (preferred) or legacy (role, country) positional args.
    const body = typeof payload === 'string'
      ? { role: payload, country: arguments[1] || 'AT' }
      : (payload || {});
    const { data } = await api.post('/api/auth/onboarding', body);
    setUser(data);
    return data;
  };

  const refreshUser = async () => {
    try {
      const { data } = await api.get('/api/auth/me');
      setScopeUser(data?.id);
      setUser(data);
      return data;
    } catch { return null; }
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, loginMfa, register, acceptInvite, logout, completeOnboarding, refreshUser, formatError }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
