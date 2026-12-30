/* "Bereit zum Rechnungen schreiben": which rows the Heute card shows.

   The server decides what is missing (GET /api/profile/pro/readiness,
   backend/services/invoice_readiness.py); this only turns its answer into
   rows. Kept free of React so readiness.test.mjs runs it under plain node. */

/** The label key of one missing item. A Gewerbeschein that is uploaded and
    waiting for the review asks nothing of the pro, so it says so. */
export function itemLabel(item) {
  if (item.key === 'licence' && item.status === 'pending') return 'w1s_item_licence_pending';
  return `w1s_item_${item.key}`;
}

/** The rows to draw: every missing item, required ones first, or none at
    all once nothing required is missing (a business without a logo is
    still ready, and a card it can never clear would be noise). */
export function cardRows(data) {
  if (!data || data.ready || !Array.isArray(data.missing)) return [];
  const rows = data.missing.map((it) => ({
    key: it.key, to: it.to || '/settings?tab=invoice_details', optional: !!it.optional,
    waiting: it.key === 'licence' && it.status === 'pending', label: itemLabel(it),
  }));
  return [...rows.filter((r) => !r.optional), ...rows.filter((r) => r.optional)];
}
