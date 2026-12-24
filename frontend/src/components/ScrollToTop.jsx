import { useEffect, useRef } from 'react';
import { useLocation, useNavigationType } from 'react-router-dom';

/**
 * A new page opens at its top (ph-06).
 *
 * The app shell never reset the scroll position, so every route change kept
 * the previous page's: "Zu den Angeboten" after creating a quote opened
 * /quotes 1.440 px down, with the new quote off screen above, and Werkzeuge
 * opened at 455 px with its first card hidden.
 *
 *  · A push or replace to a new pathname scrolls to the top.
 *  · An address with a #hash scrolls to that element instead, once it is
 *    there (pages are lazy-loaded, so it is looked for over a few frames).
 *  · Back and forward (POP) are left alone: the browser restores where the
 *    pro was on the page they return to.
 *  · Switching trade on the calculator (/estimate/a → /estimate/b) is not a
 *    new page — the trade row and the dial the pro just used are on screen —
 *    so it keeps its position.
 *
 * Renders nothing.
 */
const samePage = (a, b) => a.startsWith('/estimate/') && b.startsWith('/estimate/');

export default function ScrollToTop() {
  const { pathname, hash } = useLocation();
  const nav = useNavigationType();
  const last = useRef(pathname);

  useEffect(() => {
    const prev = last.current;
    last.current = pathname;
    if (nav === 'POP') return undefined;
    if (hash) {
      let tries = 0;
      let raf = 0;
      const find = () => {
        const el = document.getElementById(decodeURIComponent(hash.slice(1)));
        if (el) { el.scrollIntoView(); return; }
        if (tries++ < 30) raf = requestAnimationFrame(find);
      };
      find();
      return () => cancelAnimationFrame(raf);
    }
    if (prev !== pathname && !samePage(prev, pathname)) window.scrollTo(0, 0);
    return undefined;
  }, [pathname, hash, nav]);

  return null;
}
