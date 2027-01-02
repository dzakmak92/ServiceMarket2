import { useCallback, useEffect, useRef } from 'react';
import layers from '../lib/layers';
import { useLang } from '../contexts/LangContext';

/* Counted, because sheets open and close in any order: with the previous
   value kept per sheet, two of them swapping left the page locked. */
let locks = 0;
let before = '';
function lockPage() {
  if (locks === 0) { before = document.body.style.overflow; document.body.style.overflow = 'hidden'; }
  locks += 1;
  return () => {
    locks -= 1;
    if (locks === 0) document.body.style.overflow = before;
  };
}

/**
 * What every sheet, window and popover shares: the back button and Escape
 * close the one on top, and the page behind does not scroll.
 *
 * Most screens use it through useSheetModal (a full dialog with focus) or
 * useEscapeKey (one line for the rest).
 *
 * @param open     whether it is on screen
 * @param onClose  closes it, without a question
 * @param opts.dirty  true: closing asks first, because typed data would go
 * @param opts.typed  the same, found out here: true once anything was typed
 *                    or chosen while it is on top (search fields excepted)
 * @param opts.lock   false for a small popover that leaves the page usable
 * @returns close()   for the X, "Abbrechen" and the backdrop: asks if needed
 */
export default function useOverlay(open, onClose, { dirty = false, typed = false, lock = true } = {}) {
  const { t } = useLang();
  const now = useRef({});
  now.current = { onClose, dirty, t };
  const touched = useRef(false);

  const isDirty = useCallback(() => !!now.current.dirty || touched.current, []);
  const ask = useCallback(() => !isDirty() || window.confirm(now.current.t('sh_discard')), [isDirty]);
  const close = useCallback(() => { if (ask()) now.current.onClose?.(); }, [ask]);

  useEffect(() => {
    if (!open) return undefined;
    touched.current = false;
    const key = {};
    const remove = layers.open({ key, ask, isDirty, close: () => now.current.onClose?.() });
    const unlock = lock ? lockPage() : null;
    const onKey = (e) => {
      if (e.key !== 'Escape' || !layers.isTop(key)) return;
      e.stopImmediatePropagation();
      close();
    };
    const onInput = (e) => {
      if (layers.isTop(key) && e.target?.type !== 'search') touched.current = true;
    };
    document.addEventListener('keydown', onKey, true);
    if (typed) document.addEventListener('input', onInput, true);
    return () => {
      document.removeEventListener('keydown', onKey, true);
      document.removeEventListener('input', onInput, true);
      unlock?.();
      remove();
    };
  }, [open, typed, lock, ask, isDirty, close]);

  return close;
}
