import { useEffect, useRef } from 'react';
import { useLocation, useNavigationType } from 'react-router-dom';

const KEY = 'sm:scroll:';

/**
 * Back to a list that loads itself: where the person was, not the top. The
 * browser tries this while the page is still empty and gives up.
 *
 * @param ready  true once the list is drawn at its full height
 */
export default function useScrollBack(ready) {
  const { key, pathname } = useLocation();
  const nav = useNavigationType();
  const store = KEY + pathname;
  const at = useRef(null);
  if (at.current === null) {
    let saved = null;
    try { saved = JSON.parse(sessionStorage.getItem(store)); } catch { /* nothing kept */ }
    at.current = nav === 'POP' && saved?.key === key ? saved.y : 0;
  }
  const done = useRef(false);

  useEffect(() => {
    if (!ready || done.current) return undefined;
    done.current = true;
    if (!at.current) return undefined;
    const id = requestAnimationFrame(() => window.scrollTo(0, at.current));
    return () => cancelAnimationFrame(id);
  }, [ready]);

  useEffect(() => {
    const save = () => {
      if (!done.current || window.location.pathname !== pathname) return;
      try { sessionStorage.setItem(store, JSON.stringify({ key, y: window.scrollY })); } catch { /* private mode */ }
    };
    save();
    window.addEventListener('scroll', save, { passive: true });
    return () => window.removeEventListener('scroll', save);
  }, [key, pathname, store]);
}
