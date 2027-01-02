/**
 * The UID / USt-IdNr. shape check, the same rule as the server's
 * clean_vat_id (backend/routes/profile_routes.py): spaces, dots and hyphens
 * dropped, upper case, then a two-letter country prefix and 2-13 characters;
 * Austria and Germany have one fixed length each.
 * Whether the number is live is a VIES question, not this one.
 */
export function normalizeVatId(v) {
  return String(v || '').replace(/[\s.-]/g, '').toUpperCase();
}

/** What is wrong with it, as a translation key, or null. Empty is fine. */
export function vatIdProblem(v) {
  const clean = normalizeVatId(v);
  if (!clean) return null;
  if (clean.startsWith('AT')) return /^ATU\d{8}$/.test(clean) ? null : 'sf_err_vat_at';
  if (clean.startsWith('DE')) return /^DE\d{9}$/.test(clean) ? null : 'sf_err_vat_de';
  return /^[A-Z]{2}[0-9A-Z+*]{2,13}$/.test(clean) ? null : 'w1s_vat_id_invalid';
}

/** True when empty (the field is optional) or shaped like a VAT ID. */
export const isVatIdShapeOk = (v) => !vatIdProblem(v);
