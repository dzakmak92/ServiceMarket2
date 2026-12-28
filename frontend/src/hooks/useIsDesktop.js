import { useEffect, useState } from 'react';

/* True from 1024 px: the width at which the app swaps its top navigation
   for the left sidebar. Read synchronously on first render, so a desktop
   never flashes the phone header first. */
const QUERY = '(min-width: 1024px)';

const matches = () => (typeof window !== 'undefined' && typeof window.matchMedia === 'function'
  ? window.matchMedia(QUERY).matches : false);

export default function useIsDesktop() {
  const [desktop, setDesktop] = useState(matches);
  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return undefined;
    const mq = window.matchMedia(QUERY);
    const on = () => setDesktop(mq.matches);
    on();
    if (mq.addEventListener) mq.addEventListener('change', on); else mq.addListener(on);
    return () => { if (mq.removeEventListener) mq.removeEventListener('change', on); else mq.removeListener(on); };
  }, []);
  return desktop;
}
