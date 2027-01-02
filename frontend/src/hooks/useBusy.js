import { useCallback, useEffect, useRef, useState } from 'react';

/**
 * One tap, one request. `disabled={busy}` alone is too late: a second tap
 * arrives before React has drawn the button grey, and booked an invoice
 * twice on a slow connection. The lock here is set at once.
 *
 *   const [busy, once] = useBusy();
 *   <button disabled={busy} onClick={() => once(async () => { … })}>
 *
 * A second call while the first runs does nothing and returns undefined.
 */
export default function useBusy() {
  const lock = useRef(false);
  const alive = useRef(true);
  const [busy, setBusy] = useState(false);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);

  const once = useCallback(async (fn) => {
    if (lock.current) return undefined;
    lock.current = true;
    setBusy(true);
    try {
      return await fn();
    } finally {
      lock.current = false;
      if (alive.current) setBusy(false);
    }
  }, []);

  return [busy, once];
}
