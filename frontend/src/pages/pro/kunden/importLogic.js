/* Customer CSV import: the pure part of the dialog (no React), so
   importLogic.test.mjs runs it under plain node.

   The server reads the file and suggests a mapping (POST
   /api/customers/import/preview); the dialog lets the pro change it, choose
   what happens to duplicates, and then sends the same file with the mapping
   to POST /api/customers/import. */

export const MAX_BYTES = 2 * 1024 * 1024;

/** The fields a column can be mapped to, in the order the select lists them. */
export const FIELD_ORDER = [
  'name', 'first_name', 'last_name', 'company_name', 'contact_person', 'type',
  'email', 'phone', 'address', 'postal_code', 'city', 'country', 'vat_id', 'notes', 'tags',
];

/** The mapping with column `i` set to `field`; a field taken by another
    column is taken off it (one column per field, as the server requires). */
export function setColumn(mapping, i, field) {
  const f = field || null;
  return mapping.map((m, j) => {
    if (j === i) return f;
    return f && m === f ? null : m;
  });
}

/** Whether the mapping names someone: a name, a surname, a first name or a company. */
export function hasName(mapping) {
  return mapping.some((m) => ['name', 'first_name', 'last_name', 'company_name'].includes(m));
}

/** A file the browser can refuse before uploading: '' when fine, else a key. */
export function fileProblem(file) {
  if (!file) return 'w3d_imp_err_nofile';
  if (file.size > MAX_BYTES) return 'w3d_imp_err_size';
  if (file.size === 0) return 'w3d_imp_err_empty';
  return '';
}

/** The rows the pro should look at: refused ones, duplicates, and any row
    the pro already chose for (so the choice can be taken back), by row. */
export function attentionRows(rows, choices = {}) {
  return (rows || []).filter((r) => r.action === 'invalid' || r.match || r.file_duplicate_of || choices[r.row])
    .sort((a, b) => a.row - b.row);
}

/** The per-row choices to send: every one the pro made for a row that is in
    the file. A choice equal to today's default is still sent, because the
    default can move (a row chosen as "create" is no longer an in-file
    duplicate, and would fall back to "skip" without it). */
export function rowActionsFor(choices, rows) {
  const present = new Set((rows || []).map((r) => String(r.row)));
  const out = {};
  Object.entries(choices || {}).forEach(([row, c]) => {
    if (c && present.has(String(row))) out[row] = c;
  });
  return out;
}

/** What the import will do, from the preview summary. */
export function willWrite(summary) {
  const s = summary || {};
  return (s.create || 0) + (s.merge || 0);
}

/** The match reasons as translation keys. */
export const REASON_KEY = {
  email: 'w3d_imp_reason_email',
  phone: 'w3d_imp_reason_phone',
  name_postcode: 'w3d_imp_reason_name_postcode',
};
