import { useEffect, useState } from 'react';

/**
 * True while the window is at least `px` wide.
 *
 * For the screens that have a desk layout and a phone layout which are
 * different components, not the same one restyled — rendering both and hiding
 * one with CSS would mount every request and every test id twice.
 */
export default function useMinWidth(px) {
  const query = `(min-width: ${px}px)`;
  const read = () => typeof window !== 'undefined' && !!window.matchMedia?.(query).matches;
  const [on, setOn] = useState(read);
  useEffect(() => {
    const mq = window.matchMedia?.(query);
    if (!mq) return undefined;
    const fn = () => setOn(mq.matches);
    fn();
    mq.addEventListener?.('change', fn);
    return () => mq.removeEventListener?.('change', fn);
  }, [query]);
  return on;
}
