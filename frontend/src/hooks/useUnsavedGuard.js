import { useCallback, useContext, useEffect, useRef } from 'react';
import { UNSAFE_NavigationContext as NavigationContext } from 'react-router-dom';
import layers from '../lib/layers';
import { useLang } from '../contexts/LangContext';

const wrapped = new WeakSet();

/* Links and navigate() all end in navigator.push / replace. Another page
   asks first; the same page with other parameters (a tab, a filter) not. */
function watch(navigator) {
  if (wrapped.has(navigator)) return;
  wrapped.add(navigator);
  for (const how of ['push', 'replace']) {
    const go = navigator[how];
    navigator[how] = (to, ...rest) => {
      const path = typeof to === 'string' ? new URL(to, window.location.href).pathname : to?.pathname;
      if (path && path !== window.location.pathname && !layers.mayLeave()) return;
      go(to, ...rest);
    };
  }
}

/**
 * Asks before unsaved changes are lost: by a link, the back button, or a
 * reload (there the browser shows its own question).
 *
 *   const leave = useUnsavedGuard(dirty);
 *   await api.put(…); leave(); navigate('/quotes');
 *
 * @param dirty  true while something on the page is not saved
 * @returns leave()  call it before a navigate() that follows a save, because
 *                   `dirty` is still true at that moment
 */
export default function useUnsavedGuard(dirty) {
  const { navigator } = useContext(NavigationContext);
  const { t } = useLang();
  const now = useRef(t);
  now.current = t;
  const off = useRef(null);

  useEffect(() => {
    if (!dirty) return undefined;
    watch(navigator);
    const remove = layers.guard({ ask: () => window.confirm(now.current('sh_leave')) });
    off.current = remove;
    return remove;
  }, [dirty, navigator]);

  return useCallback(() => off.current?.(), []);
}
