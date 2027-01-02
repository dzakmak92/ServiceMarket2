import { toast } from 'sonner';
import { errorText, formatError } from '../api/client';

/**
 * An error the person sees wherever the page is scrolled to: a message above
 * the bottom bar (on a desktop top right). `fallback` is for an answer
 * without a reason of its own. Use it beside, not instead of, the red text
 * at a field. An ended login has its own window (components/SessionEnded.jsx).
 */
export function showError(e, fallback) {
  const text = typeof e === 'string' ? e : (fallback ? errorText(e, fallback) : formatError(e));
  if (!e?.asksSignIn) toast.error(text, { duration: 7000, id: text });
  return text;
}

/**
 * Brings the first wrong field into view and puts the cursor in it. Call it
 * after the errors were set; it waits for React to draw them.
 *
 * @param root  element or ref to search in; default the whole page
 * @param sel   what counts as wrong; default aria-invalid, [data-error], :invalid
 */
export function focusFirstError(root, sel = '[aria-invalid="true"], [data-error="true"], input:invalid, select:invalid, textarea:invalid') {
  setTimeout(() => {
    const el = (root?.current || root || document).querySelector(sel);
    if (!el) return;
    const field = el.matches('input, select, textarea') ? el : el.querySelector('input, select, textarea') || el;
    field.scrollIntoView({ block: 'center', behavior: 'smooth' });
    field.focus({ preventScroll: true });
  }, 50);
}
