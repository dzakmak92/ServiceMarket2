import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import api, { formatError, refreshSession, msSinceRefresh } from '../api/client';
import { setScopeUser } from '../utils/userScope';
import { isStaff } from '../utils/staff';
import seen from '../offline/seen';

// Renew a little before the 60-minute access token runs out, so downloads
// opened as plain links (PDFs) never meet an expired cookie.
const REFRESH_EVERY_MS = 45 * 60 * 1000;

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);      // null = loading, false = unauthenticated
  const [loading, setLoading] = useState(true);

  /* The one place that says who is signed in. An employee's account and the
     own work seen so far stay on the phone for a site without a connection
     (offline/seen.js); for everybody else, and for nobody, they are cleared. */
  const adopt = useCallback((account, opts) => {
    if (isStaff(account)) seen.open(account); else seen.clear();
    // Before setUser, so the first render already reads this account's
    // drafts. `restored`: a session that was open before this page load.
    setScopeUser(account ? account.id : null, opts);
    setUser(account || false);
  }, []);

  /* No answer from the server: an employee goes on with what the phone
     knows. The next answer decides again. */
  const goOnOffline = useCallback(() => {
    const known = seen.account();
    if (!isStaff(known)) return false;
    seen.open(known);
    setScopeUser(known.id, { restored: true });
    setUser((u) => (u?.id === known.id ? u : { ...known, offline: true }));
    return true;
  }, []);

  const checkAuth = useCallback(async () => {
    if (seen.signOutPending()) {
      // Signed out on this phone without a connection: end that session
      // first, so it does not come back to life.
      try {
        await api.post('/api/auth/logout');
        seen.setSignOutPending(false);
      } catch {
        adopt(null, { restored: true });
        setLoading(false);
        return;
      }
    }
    try {
      // validateStatus prevents Axios from throwing on 401 so we don't
      // pollute the browser console with expected "not logged in" errors.
      const opts = { validateStatus: (s) => s < 500 };
      let { data, status } = await api.get('/api/auth/me', opts);
      // Back after an hour away: the access cookie is gone but the refresh
      // cookie may still be good, so try it once before showing the login.
      if (status === 401) {
        const renewed = await refreshSession();
        if (renewed) ({ data, status } = await api.get('/api/auth/me', opts));
        else if (renewed === null && goOnOffline()) return;
      }
      adopt(status === 200 ? data : null, { restored: true });
    } catch {
      if (!goOnOffline()) adopt(null);
    } finally {
      setLoading(false);
    }
  }, [adopt, goOnOffline]);

  useEffect(() => { checkAuth(); }, [checkAuth]);

  /* Opened without a connection: ask again once there is one. */
  const offline = !!user?.offline;
  useEffect(() => {
    if (!offline) return undefined;
    const ask = () => { if (document.visibilityState === 'visible') checkAuth(); };
    window.addEventListener('online', ask);
    document.addEventListener('visibilitychange', ask);
    const id = setInterval(ask, 45 * 1000);
    return () => {
      window.removeEventListener('online', ask);
      document.removeEventListener('visibilitychange', ask);
      clearInterval(id);
    };
  }, [offline, checkAuth]);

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

  const signedInAs = (account) => {
    seen.setSignOutPending(false);          // the new session replaced it
    adopt(account);
  };

  /* An admin with two-factor (W3-ADMINSEC) gets `{mfa_required, mfa_token}`
     instead of an account: no session yet, the sign-in page asks for the
     code and finishes with loginMfa. */
  const login = async (email, password) => {
    const { data } = await api.post('/api/auth/login', { email, password });
    if (data?.mfa_required) return data;
    signedInAs(data);
    return data;
  };

  const loginMfa = async (mfaToken, code) => {
    const { data } = await api.post('/api/auth/mfa/login', { mfa_token: mfaToken, code });
    signedInAs(data);
    return data;
  };

  const register = async (email, password, name, extra = {}) => {
    const { data } = await api.post('/api/auth/register', { email, password, name, ...extra });
    signedInAs(data);
    return data;
  };

  /* An invited employee set a password: the answer is the signed-in account. */
  const acceptInvite = async (body) => {
    const { data } = await api.post('/api/auth/staff-invite/accept', body);
    signedInAs(data);
    return data;
  };

  /* Signing out empties the per-account caches (utils/userScope): drafts,
     the pro's country, the weather and signed file URLs stay with their own
     account and are not shown to whoever signs in next on this browser.
     Unsent offline entries stay queued for this account (offline/queue).
     It also works without a connection: the phone forgets the account at
     once, and the server is told as soon as it can be reached. */
  const logout = async () => {
    try {
      await api.post('/api/auth/logout');
      seen.setSignOutPending(false);
    } catch (e) {
      if (e?.response) throw e;
      seen.setSignOutPending(true);
    }
    adopt(null);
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
      adopt(data);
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
