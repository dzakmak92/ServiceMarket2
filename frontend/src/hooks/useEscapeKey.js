import useOverlay from './useOverlay';

/**
 * Escape closes the thing on top.
 *
 * Nothing in this app closed on Escape — not the invoice preview, the share
 * sheet, the payments sheet, the storno dialog, the new-quote panel, the PM
 * template modals, the notification panel or the mobile "More" sheet. A
 * keyboard user could open any of them and had only the mouse to get out.
 *
 * Deliberately smaller than a focus trap: the sheets in the calendar use
 * `useSheetModal`, which also moves and traps focus. This is the minimum for
 * the overlays that are not full dialogs, and it can be dropped into a
 * component in one line.
 *
 * The phone's back button is the same wish, so it does the same, and the page
 * behind stays still (useOverlay). `opts` are useOverlay's: `dirty`/`typed`
 * ask before typed data is lost, `lock: false` is for a small popover.
 * Returns the `close` that asks, for the X and the backdrop.
 */
export default function useEscapeKey(active, onClose, opts) {
  return useOverlay(!!active && !!onClose, onClose, opts);
}
