/**
 * The UID / USt-IdNr. shape check, the same rule as the server's
 * clean_vat_id (backend/routes/profile_routes.py): spaces, dots and hyphens
 * dropped, upper case, then a two-letter country prefix and 2-13 characters.
 * Whether the number is live is a VIES question, not this one.
 */
export function normalizeVatId(v) {
  return String(v || '').replace(/[\s.-]/g, '').toUpperCase();
}

/** True when empty (the field is optional) or shaped like a VAT ID. */
export function isVatIdShapeOk(v) {
  const clean = normalizeVatId(v);
  return !clean || /^[A-Z]{2}[0-9A-Z+*]{2,13}$/.test(clean);
}
