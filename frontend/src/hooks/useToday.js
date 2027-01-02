import { useEffect, useRef, useState } from 'react';
import { keyOf } from '../utils/board';

/**
 * Today's key ('YYYY-MM-DD'), kept right while the app stays open.
 *
 * An installed app is resumed, not loaded again: left open overnight it
 * showed yesterday as today. Coming back to it moves the day on and calls
 * `onReturn` to load again (at most every 5 seconds, because a desktop
 * browser gains focus with every click into it).
 */
export default function useToday(onReturn) {
  const [today, setToday] = useState(() => keyOf(new Date()));
  const latest = useRef(onReturn);
  latest.current = onReturn;

  useEffect(() => {
    let last = Date.now();
    const tick = () => setToday(keyOf(new Date()));
    const back = () => {
      if (document.visibilityState === 'hidden') return;
      tick();
      if (Math.abs(Date.now() - last) < 5000) return;
      last = Date.now();
      latest.current?.();
    };
    const id = setInterval(tick, 60000);
    document.addEventListener('visibilitychange', back);
    window.addEventListener('focus', back);
    return () => {
      clearInterval(id);
      document.removeEventListener('visibilitychange', back);
      window.removeEventListener('focus', back);
    };
  }, []);

  return today;
}
