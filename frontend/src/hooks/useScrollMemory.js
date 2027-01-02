import { useEffect, useRef } from 'react';
import { useLocation, useNavigationType } from 'react-router-dom';

/**
 * Going back returns to the place where you were.
 *
 * The browser restores the position at once, while a page that loads is
 * still short, and ends up further up. `ready` is true once the page has its
 * full height; the place is set then, and remembered from then on.
 */
const places = new Map();

export default function useScrollMemory(ready) {
  const { key, pathname } = useLocation();
  const nav = useNavigationType();
  const first = useRef(nav);
  const id = `${pathname} ${key}`;

  useEffect(() => {
    if (!ready) return undefined;
    const y = places.get(id);
    if (first.current === 'POP' && y > window.scrollY) window.scrollTo(0, y);
    first.current = null;
    const keep = () => places.set(id, window.scrollY);
    keep();
    window.addEventListener('scroll', keep, { passive: true });
    return () => window.removeEventListener('scroll', keep);
  }, [ready, id]);
}
