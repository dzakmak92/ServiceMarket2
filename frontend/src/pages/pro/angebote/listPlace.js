/* Where the pro was in the Angebote list: the address (tab, search) and how
   far down. The quote's "Angebote" link and the back button return there. */
const URL_KEY = 'sm_quotes_url';
const Y_KEY = 'sm_quotes_y';
const get = (k) => { try { return sessionStorage.getItem(k); } catch { return null; } };
const set = (k, v) => { try { sessionStorage.setItem(k, v); } catch { /* private mode */ } };

export const listHref = () => {
  const u = get(URL_KEY);
  return u && /^\/quotes(\?|$)/.test(u) ? u : '/quotes';
};

/** Remembers the place while the list is on screen. Returns the clean-up. */
export function trackPlace() {
  const save = () => {
    // The page is still listening for a moment after the address has changed.
    if (window.location.pathname !== '/quotes') return;
    set(URL_KEY, window.location.pathname + window.location.search);
    set(Y_KEY, String(Math.round(window.scrollY)));
  };
  window.addEventListener('scroll', save, { passive: true });
  return () => window.removeEventListener('scroll', save);
}
export const rememberUrl = () => set(URL_KEY, window.location.pathname + window.location.search);
export const savedScroll = () => (listHref() === window.location.pathname + window.location.search ? Number(get(Y_KEY) || 0) : 0);
