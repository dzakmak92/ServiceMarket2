import { useEffect, useState } from 'react';

/** Ref for a bar that is docked over the tab bar. Its height is published as
 *  --dock-h, so messages (App.js) stay above the bar and not on its button. */
export default function useDockHeight() {
  const [el, setEl] = useState(null);
  useEffect(() => {
    if (!el || !window.ResizeObserver) return undefined;
    const root = document.documentElement.style;
    const ro = new ResizeObserver(() => root.setProperty('--dock-h', `${el.offsetHeight}px`));
    ro.observe(el);
    return () => { ro.disconnect(); root.removeProperty('--dock-h'); };
  }, [el]);
  return setEl;
}
