/**
 * A plain article list as CSV: which column is what is chosen on the screen,
 * guessed from the headings to begin with. Gives the same rows as a DATANORM
 * file (datanorm.js `finish`).
 */

import { cutText } from './datanorm.js';

export const CSV_FIELDS = ['no', 'n', 'ean', 'un', 'lp', 'np', 'pu', 'dg', 'mk', 'gn', 'lt'];
export const CSV_REQUIRED = ['no', 'n'];

const HEADINGS = {
  no: /^(artikel-?\s?(nr|nummer|no)|art\.?-?\s?nr|artnr|nummer|sku|item ?(no|number)|article ?(no|number))/i,
  ean: /^(ean|gtin|barcode)/i,
  mk: /hersteller-?\s?(nr|nummer|art)|werks-?\s?(nr|nummer)|manufacturer/i,
  un: /^(einheit|mengeneinheit|me|vpe-einheit|unit)$/i,
  pu: /preiseinheit|preis ?je|^pe$|price ?unit|per ?qty/i,
  np: /netto|^ek|einkauf|net ?price|purchase/i,
  lp: /brutto|listen|^preis$|^uvp$|list ?price|^price$/i,
  dg: /rabattgruppe|rabatt-?\s?gr|discount ?group/i,
  gn: /warengruppe|hauptgruppe|kategorie|category|product ?group/i,
  lt: /langtext|beschreibung|long ?text|description/i,
  n: /^(bezeichnung|kurztext|artikel$|name|text|artikelbezeichnung|title)/i,
};

const SEPARATORS = [';', '\t', ',', '|'];

/** The separator that cuts the first lines into the most equal columns. */
export function guessSeparator(text) {
  const lines = text.split(/\r?\n/).filter((l) => l.trim()).slice(0, 20);
  let best = ';'; let top = 0;
  SEPARATORS.forEach((sep) => {
    const n = lines.map((l) => parseCsv(l, sep)[0]?.length || 0);
    const same = n.filter((x) => x === n[0]).length;
    const score = n[0] > 1 ? same * 100 + n[0] : 0;
    if (score > top) { top = score; best = sep; }
  });
  return best;
}

/** Rows of cells; quotes as in RFC 4180. */
export function parseCsv(text, sep) {
  const rows = []; let row = []; let cell = ''; let quoted = false;
  for (let i = 0; i < text.length; i += 1) {
    const ch = text[i];
    if (quoted) {
      if (ch !== '"') cell += ch;
      else if (text[i + 1] === '"') { cell += '"'; i += 1; } else quoted = false;
    } else if (ch === '"' && cell === '') quoted = true;
    else if (ch === sep) { row.push(cell); cell = ''; } else if (ch === '\n') {
      row.push(cell); rows.push(row); row = []; cell = '';
    } else if (ch !== '\r') cell += ch;
  }
  if (cell !== '' || row.length) { row.push(cell); rows.push(row); }
  return rows.filter((r) => r.some((c) => c.trim()));
}

/** `{no: 0, n: 1, ...}`: the column of each field, as far as the headings say. */
export function guessMapping(header) {
  const map = {}; const used = new Set();
  ['no', 'ean', 'mk', 'pu', 'un', 'np', 'lp', 'dg', 'gn', 'n', 'lt'].forEach((field) => {
    const i = header.findIndex((h, x) => !used.has(x) && HEADINGS[field].test(h.trim()));
    if (i >= 0) { map[field] = i; used.add(i); }
  });
  return map;
}

/** Comma or point: what the prices themselves show, else what goes with the separator. */
export function guessDecimal(rows, mapping, sep) {
  let comma = 0; let point = 0;
  rows.slice(0, 500).forEach((r) => ['lp', 'np'].forEach((f) => {
    const s = (r[mapping[f]] || '').replace(/[^\d.,]/g, '');
    if (/,\d{1,2}$/.test(s) || /\.\d{3},/.test(s)) comma += 1;
    else if (/\.\d{1,2}$/.test(s) || /,\d{3}\./.test(s)) point += 1;
  }));
  if (comma !== point) return comma > point ? ',' : '.';
  return sep === ',' ? '.' : ',';
}

/** A price; null when empty, NaN when it is not one in this notation. */
export function readAmount(raw, decimal) {
  const s = String(raw ?? '').replace(/€|EUR/gi, '').replace(/[\s\u00a0']/g, '');
  if (!s) return null;
  const group = decimal === ',' ? '.' : ',';
  const shape = new RegExp(`^(\\d{1,3}(\\${group}\\d{3})+|\\d+)(\\${decimal}\\d+)?$`);
  if (!shape.test(s)) return NaN;
  return Number(s.split(group).join('').replace(decimal, '.'));
}

export function csvToRows(rows, mapping, { header = true, decimal = ',', fileName = '' } = {}) {
  const report = {}; const problems = [];
  const note = (reason, line, r) => {
    report[reason] = (report[reason] || 0) + 1;
    if (problems.length < 100) problems.push({ file: fileName, line, reason, text: r.join(' · ').slice(0, 120) });
  };
  const get = (r, f) => (mapping[f] === undefined || mapping[f] === null ? '' : (r[mapping[f]] || '').trim());
  const out = new Map();
  (header ? rows.slice(1) : rows).forEach((r, i) => {
    const line = i + (header ? 2 : 1);
    const no = get(r, 'no'); const name = get(r, 'n').replace(/\s+/g, ' ');
    if (!no || no.length > 40) { note('no_number', line, r); return; }
    if (!name) { note('no_text', line, r); return; }
    const row = { op: 'u', no, n: cutText(name, 300) };
    const add = (k, max) => { const v = get(r, k); if (v) row[k] = cutText(v, max); };
    add('ean', 20); add('un', 12); add('dg', 20); add('mk', 60); add('gn', 120); add('lt', 2000);
    const lp = readAmount(get(r, 'lp'), decimal); const np = readAmount(get(r, 'np'), decimal);
    const puRaw = get(r, 'pu'); const pu = puRaw ? Number(puRaw.replace(/^(je|per)\s*/i, '')) : 1;
    if (Number.isNaN(lp) || Number.isNaN(np) || !Number.isInteger(pu) || pu < 1 || pu > 1000000) note('bad_price', line, r);
    else {
      if (lp === 0 || np === 0) report.price_zero = (report.price_zero || 0) + 1;
      if (lp || np) { row.pm = 1; row.pu = pu; if (lp) row.lp = lp; if (np) row.np = np; }
    }
    if (out.has(no)) note('twice', line, r);
    out.set(no, row);
  });
  return {
    kind: 'csv', version: null, date: null, currency: null, lines: rows.length,
    articles: [...out.values()], renames: [], discounts: [], report, problems,
  };
}
