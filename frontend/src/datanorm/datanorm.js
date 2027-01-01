/**
 * DATANORM 4 and 5: article files (.001 ...), product groups (.WRG), discount
 * groups (.RAB) and price changes (DATPREIS).
 *
 * The specification is a book that is sold, not published. This reader follows
 * what is publicly documented:
 *
 *   https://www.datanorm.de/DATANORM/DATANORM5
 *   https://www.datanorm.de/DATANORM/DATANORM-Versionen
 *   https://www.datanorm.de/Hilfe/Anfragen
 *   https://hilfe.comtech.at/ce/773/html/datanorm_datei.htm   (4: A, B, P)
 *   https://www.mohr-it.de/Hilfe/DatanormStudio/maximalefeldlangen.html
 *   https://www.datanorm-writer.de/AufbauExcelDatei           (price marker, unit)
 *   https://docs.solutioo.de/datanorm-item-import/einleitung/unterstuetzte-datanorm-versionen
 *   https://flace.de/?p=577                                   (4: DATPREIS blocks)
 *   https://www.4master.de/software/handwerk/OnlineHilfe/datanorm.html  (discounts)
 *   https://github.com/mheers/datanorm-golang  SPEC.md        (5: reconstruction)
 *
 * What they do not document, or disagree on, is not guessed: the record or the
 * price is left out and counted in `report` under its reason. That concerns
 * the records Z, J, C, G, K (and E in 4), price markers 3, 4 and 5, surcharges
 * as a discount kind, and discounts with one or two digits and no decimal
 * separator. DATANORM 3 is not read.
 *
 * Nothing here touches the DOM, so node tests it (datanorm.test.mjs).
 */

export const MAX_PROBLEMS = 100;
export const LONG_TEXT = 2000;
const NOT_READ = new Set(['Z', 'J', 'C', 'G', 'K']);

/** Raised where nothing of a file can be used; `code` has a sentence (b5da_err_*). */
export class ReadError extends Error {
  constructor(code, data = {}) { super(code); this.code = code; this.data = data; }
}

/** What one import collects over all its files. */
export function newCatalogue() {
  return {
    version: null, currency: null, date: null, lines: 0,
    articles: new Map(), renames: [], prices: new Map(),
    texts: new Map(), dims: new Map(), groups: new Map(), discounts: new Map(),
    report: {}, problems: [],
  };
}

function note(cat, reason, where) {
  cat.report[reason] = (cat.report[reason] || 0) + 1;
  if (where && cat.problems.length < MAX_PROBLEMS) {
    cat.problems.push({ file: where.file, line: where.line, reason, text: String(where.text || '').slice(0, 120) });
  }
}

// ── values ────────────────────────────────────────────────────────────

const INT = /^\d+$/;
const DEC = /^\d+[.,]\d+$/;

/** A price in euros: whole numbers are cents, a separator makes it euros.
 *  null when empty, NaN when it is neither. */
export function readPrice(raw) {
  const s = String(raw ?? '').trim();
  if (!s) return null;
  if (INT.test(s)) return Number(s) / 100;
  if (DEC.test(s)) return Number(s.replace(',', '.'));
  return NaN;
}

/** The quantity a price is for. Version 4 sends a code (0, 1, 2, 3 for 1, 10,
 *  100, 1000), version 5 the number itself. NaN when it is neither. */
export function readPriceUnit(raw, version) {
  const s = String(raw ?? '').trim();
  if (!s) return 1;
  if (!INT.test(s)) return NaN;
  const n = Number(s);
  if (version === 4) return n <= 3 ? 10 ** n : NaN;
  if (n === 0) return 1;
  return n <= 1000000 ? n : NaN;
}

const MAX_FACTOR = 2;

/** Text of at most `n` characters, never half a character: an emoji cut in two
 *  is a text the database refuses. */
export const cutText = (v, n) => {
  const s = String(v).slice(0, n);
  return /[\uD800-\uDBFF]$/.test(s) ? s.slice(0, -1) : s;
};

/** A discount as the factor the list price is multiplied with. A whole-number
 *  percentage has two implied decimals: 3500 of kind 1 is 35,00 % and gives
 *  0.65. null: no discount. NaN: unclear, the caller reports it.
 *
 *  For a whole-number multiplier (kind 2) the public descriptions do not agree
 *  with what a reader would guess: one states three implied decimals, others
 *  none at all. So it counts only where two decimals cannot be meant (0850 is
 *  0.850, because 8.5 times the list price is no purchase price). 0085 could
 *  be 0.85 or 0.085 and is unclear. A purchase price more than double the list
 *  price is never taken either. */
export function readFactor(kind, raw) {
  const s = String(raw ?? '').trim();
  if (!s || /^0+([.,]0+)?$/.test(s)) return null;
  if (kind !== '1' && kind !== '2') return NaN;
  const whole = /^\d{3,}$/.test(s);
  if (!whole && !DEC.test(s)) return NaN;
  const n = Number(s.replace(',', '.'));
  let f;
  if (kind === '1') f = 1 - (whole ? n / 100 : n) / 100;
  else if (!whole) f = n;
  else f = n / 100 > MAX_FACTOR ? n / 1000 : NaN;
  if (!(f > 0) || f > MAX_FACTOR) return NaN;
  return Math.round(f * 1e6) / 1e6;
}

const UNITS = {
  ST: 'Stk', STK: 'Stk', STCK: 'Stk', PCE: 'Stk', M: 'm', MTR: 'm', M2: 'm²', QM: 'm²', MTK: 'm²',
  M3: 'm³', CBM: 'm³', MTQ: 'm³', KG: 'kg', KGM: 'kg', L: 'l', LTR: 'l', SET: 'Set',
};
export const readUnit = (raw) => {
  const s = String(raw ?? '').trim();
  return s ? (UNITS[s.toUpperCase()] || cutText(s, 12)) : undefined;
};

const pad = (n) => String(n).padStart(2, '0');
function isoDate(y, m, d) {
  const t = new Date(Date.UTC(y, m - 1, d));
  return t.getUTCFullYear() === y && t.getUTCMonth() === m - 1 && t.getUTCDate() === d
    ? `${y}-${pad(m)}-${pad(d)}` : null;
}

// ── the header ────────────────────────────────────────────────────────

/** `{version, date, currency}` of a V record, or null if the line is none. */
export function readHeader(line) {
  if (line[0] !== 'V') return null;
  if (line[1] === ';') {
    const f = line.split(';').map((s) => s.trim());
    const version = /^0?5/.test(f[1]) ? 5 : /^0?4/.test(f[1]) ? 4 : /^0?3/.test(f[1]) ? 3 : null;
    const d = f.find((s, i) => i > 1 && i < 5 && /^\d{8}$/.test(s));
    return {
      version,
      date: d ? isoDate(+d.slice(0, 4), +d.slice(4, 6), +d.slice(6, 8)) : null,
      currency: (f.slice(3, 6).find((s) => /^[A-Z]{3}$/.test(s))) || null,
    };
  }
  // Version 4 (and 3): 128 characters without separators. The version stands
  // before the currency at the end; writers that cut the blanks move it.
  const s = line.replace(/\s+$/, '');
  const end = /(0[1-9])\s*([A-Z]{3})?$/.exec(s);
  const fixed = line.slice(123, 125);
  const v = /^0\d$/.test(fixed) ? Number(fixed) : end ? Number(end[1]) : null;
  const d = /^V\s?(\d{2})(\d{2})(\d{2})/.exec(line);
  const cur = line.slice(125, 128).trim() || (end && end[2]) || null;
  return {
    version: v,
    // Two-digit years: the format is from 1986, and no price list is older.
    date: d ? isoDate(+d[3] + (+d[3] >= 86 ? 1900 : 2000), +d[2], +d[1]) : null,
    currency: cur && /^[A-Z]{3}$/.test(cur) ? cur : null,
  };
}

// ── records ───────────────────────────────────────────────────────────

const val = (f, i) => {
  const s = f[i] === undefined ? '' : f[i].trim();
  return s || undefined;
};

function goodNumber(no) { return !!no && no.length <= 40; }

/** The entry of an article after a record with this flag. */
function entry(cat, no, flag) {
  const had = cat.articles.get(no);
  if (flag === 'L') { const e = { op: 'd', no }; cat.articles.set(no, e); return e; }
  if (flag === 'A') {
    if (had && had.op !== 'd') return had;
    const e = { op: 'c', no }; cat.articles.set(no, e); return e;
  }
  const e = { op: 'u', no }; cat.articles.set(no, e); return e;
}

/** Marker, unit and price belong together; what is not usable is counted. */
function setPrice(cat, e, marker, unitRaw, priceRaw, version, where) {
  const price = readPrice(priceRaw);
  if (marker === '9') { Object.assign(e, { pm: 1, rq: true, lp: undefined, np: undefined, f: undefined }); return; }
  if (price === null) return;
  const pu = unitRaw === undefined && version === null ? undefined : readPriceUnit(unitRaw, version);
  if (Number.isNaN(price) || Number.isNaN(pu)) { note(cat, 'bad_price', where); return; }
  if (price === 0) { note(cat, 'price_zero'); return; }
  if (marker !== '1' && marker !== '2') { note(cat, marker ? 'price_marker' : 'price_no_marker', where); return; }
  // A net price from a price file leaves the list price as it is (2).
  e.pm = e.op === 'p' && marker === '2' ? 2 : 1; e.rq = false; e.f = undefined;
  if (pu !== undefined) e.pu = pu;
  e.lp = marker === '1' ? price : undefined;
  e.np = marker === '2' ? price : undefined;
}

function put(e, fields) {
  Object.entries(fields).forEach(([k, v]) => { if (v !== undefined) e[k] = v; });
}

function flagOf(cat, raw, where) {
  const fl = (raw || 'N').trim().toUpperCase() || 'N';
  if (fl === 'N' || fl === 'A' || fl === 'L') return fl;
  // X: renumbering. Where version 4 puts the new number is not documented.
  note(cat, fl === 'X' ? 'flag_x' : 'bad_flag', where);
  return null;
}

function recA(cat, f, v, where) {
  const flag = flagOf(cat, f[1], where);
  if (!flag) return;
  const no = val(f, 2);
  if (!goodNumber(no)) { note(cat, 'no_number', where); return; }
  const e = entry(cat, no, flag);
  if (flag === 'L') return;
  if (v === 4) {
    put(e, { tm: val(f, 3), s1: val(f, 4), s2: val(f, 5), un: readUnit(f[8]), dg: val(f, 10), hg: val(f, 11), tk: val(f, 12) });
    setPrice(cat, e, val(f, 6), f[7], f[9], 4, where);
  } else {
    put(e, {
      s1: val(f, 3), s2: val(f, 4), un: readUnit(f[5]), dg: val(f, 9), hg: val(f, 10), wg: val(f, 11),
      mc: val(f, 12), mk: val(f, 16) || val(f, 17), ean: val(f, 18), tm: val(f, 22), tk: val(f, 23),
    });
    setPrice(cat, e, val(f, 6), f[7], f[8], 5, where);
  }
  if (flag === 'N' && !e.s1 && !e.s2 && !e.tk) { cat.articles.delete(no); note(cat, 'no_text', where); }
}

function recB(cat, f, v, where) {
  if (v === 5) {
    const fl = (val(f, 1) || '').toUpperCase();
    const no = val(f, 2);
    if (!goodNumber(no)) { note(cat, 'no_number', where); return; }
    if (fl === 'L') { entry(cat, no, 'L'); return; }
    const to = val(f, 3);
    if (fl !== 'X' || !goodNumber(to)) { note(cat, 'bad_flag', where); return; }
    const e = cat.articles.get(no);
    if (e && !cat.articles.has(to)) { cat.articles.delete(no); e.no = to; cat.articles.set(to, e); }
    cat.renames.push([no, to]);
    return;
  }
  const flag = flagOf(cat, f[1], where);
  if (!flag) return;
  const no = val(f, 2);
  if (!goodNumber(no)) { note(cat, 'no_number', where); return; }
  if (flag === 'L') { if (!cat.articles.has(no)) note(cat, 'b_deleted', where); return; }
  // Longer records have two copper fields before the EAN.
  const at = f.length >= 16 ? 2 : 0;
  const e = cat.articles.get(no) || entry(cat, no, 'A');
  if (e.op === 'd') return;
  const ean = val(f, 7 + at);
  put(e, { mc: val(f, 3), mk: val(f, 4), wg: val(f, 9 + at), ean: ean && /^\d{6,14}$/.test(ean) && Number(ean) ? ean : undefined });
}

function recT(cat, f, v) {
  const key = val(f, 2);
  if (!key) return;
  let lines = cat.texts.get(key);
  if (!lines) { lines = new Map(); cat.texts.set(key, lines); }
  const add = (no, text) => {
    const n = Number(no);
    // A line sent twice (the same block in two files): the first one counts.
    if (Number.isFinite(n) && no !== undefined && !lines.has(n)) lines.set(n, (text || '').trimEnd());
  };
  if (v === 4) {
    add(val(f, 4), f[6]);
    if (val(f, 7)) add(val(f, 7), f[9]);
  } else add(val(f, 4), f[5]);
}

function recD(cat, f, where) {
  const no = val(f, 2);
  if (!goodNumber(no)) { note(cat, 'no_number', where); return; }
  let lines = cat.dims.get(no);
  if (!lines) { lines = new Map(); cat.dims.set(no, lines); }
  const n = Number(val(f, 3));
  const type = (val(f, 4) || 'F').toUpperCase();
  if (!Number.isFinite(n) || lines.has(n)) return;
  if (type === 'T') lines.set(n, { key: val(f, 6) || val(f, 5) });
  else lines.set(n, { text: (val(f, 6) || val(f, 5) || '') });
}

function recP(cat, f, v, where) {
  if (v === 5) {
    // Seen in files, not officially documented: with or without a flag.
    const at = /^[NAP]$/.test(val(f, 1) || '') ? 1 : 0;
    const no = val(f, 1 + at);
    if ((val(f, 1) || '') === 'L' || !goodNumber(no)) { note(cat, 'bad_line', where); return; }
    const e = { op: 'p', no };
    setPrice(cat, e, val(f, 2 + at), f[3 + at], f[4 + at], 5, where);
    if (e.pm) { put(e, { dg: val(f, 5 + at) }); cat.prices.set(no, e); }
    return;
  }
  // Up to three articles in a line, nine fields each, from the third field on.
  for (let i = 2; i < f.length; i += 9) {
    const no = val(f, i);
    if (!no) continue;                                   // eslint-disable-line no-continue
    if (no.length > 40) { note(cat, 'no_number', where); continue; } // eslint-disable-line no-continue
    const e = { op: 'p', no };
    setPrice(cat, e, val(f, i + 1), undefined, f[i + 2], null, where);
    let factor = 1; let clear = true; let any = false;
    for (let d = 0; d < 3; d += 1) {
      const kind = val(f, i + 3 + d * 2); const value = val(f, i + 4 + d * 2);
      if (value === undefined || kind === undefined) continue; // eslint-disable-line no-continue
      if (kind === '0') { e.dg = value; continue; }      // eslint-disable-line no-continue
      const x = readFactor(kind, value);
      if (Number.isNaN(x)) clear = false;
      else if (x !== null) { factor *= x; any = true; }
    }
    if (!e.pm) continue;                                 // eslint-disable-line no-continue
    // A net price with a discount on top, or a discount nobody can read: a
    // price that may be wrong is worse than none.
    if (!clear || (any && e.np !== undefined)) { note(cat, 'discount_unclear', where); continue; } // eslint-disable-line no-continue
    if (any) e.f = Math.round(factor * 1e6) / 1e6;
    cat.prices.set(no, e);
  }
}

function recR(cat, f, v, where) {
  const at = v === 4 ? 1 : 0;
  const code = val(f, 1 + at);
  if (!code || code.length > 20) { note(cat, 'bad_line', where); return; }
  const kind = val(f, 2 + at); const raw = val(f, 3 + at);
  const label = val(f, 4 + at);
  let factor = null;
  if (kind !== undefined) {
    const more = f.slice(5 + at).some((s) => s.trim() && !/^0+([.,]0+)?$/.test(s.trim()));
    factor = v === 5 && more ? NaN : readFactor(kind, raw);
    if (Number.isNaN(factor)) { note(cat, 'discount_unclear', where); factor = null; }
  }
  cat.discounts.set(code, { label, factor });
}

function recS(cat, f, v) {
  const [main, mainText, sub, subText] = v === 4
    ? [val(f, 2), val(f, 3), val(f, 4), val(f, 5)]
    : [val(f, 1), val(f, 4), val(f, 2), val(f, 3)];
  if (main && mainText) cat.groups.set(main, mainText);
  if (sub && subText) cat.groups.set(`${main || ''}|${sub}`, subText);
}

/** One line of a file. */
export function readLine(cat, version, line, where) {
  cat.lines += 1;
  const f = line.split(';');
  const kind = f[0].trim();
  if (kind.length > 1 || (f.length < 2 && kind !== 'E')) { note(cat, 'bad_line', where); return; }
  if (kind === 'A') recA(cat, f, version, where);
  else if (kind === 'B') recB(cat, f, version, where);
  else if (kind === 'T') recT(cat, f, version);
  else if (kind === 'D') recD(cat, f, where);
  else if (kind === 'P') recP(cat, f, version, where);
  else if (kind === 'R') recR(cat, f, version, where);
  else if (kind === 'S') recS(cat, f, version);
  else if (kind === 'E') { if (version === 4) note(cat, 'record_e', where); } // 5: end of file
  else if (NOT_READ.has(kind)) note(cat, `record_${kind.toLowerCase()}`, where);
  else note(cat, 'bad_line', where);
}

/** The version of a file without a header, from the shape of its records. */
export function guessVersion(lines) {
  for (const line of lines) {
    const f = line.split(';');
    // The fourth field is the text marker (a digit) in 4, the name in 5.
    if (f[0] === 'A') return /^\d?$/.test((f[3] || '').trim()) ? 4 : 5;
    if (f[0] === 'R' || f[0] === 'S') return f[1].trim() === '' ? 4 : 5;
    if (f[0] === 'P') return f.length > 10 || /^[AP]$/.test(f[1]) ? 4 : 5;
  }
  return null;
}

/**
 * Read one file into `cat`. `chunks` yields the decoded text in pieces; between
 * pieces the caller lets the page breathe. A file of an unusable kind throws
 * ReadError, a broken line never does.
 */
export async function readFile(cat, fileName, chunks, { onLines } = {}) {
  let rest = ''; let version = null; let n = 0; let started = false;
  const early = [];
  const take = (line) => {
    n += 1;
    // 0x1A ends a DOS file; a byte order mark may begin one.
    const l = line.replace(/[\u001a\r]+$/, '').replace(/^\ufeff/, '');
    if (!l.trim()) return;
    if (l[0] === 'V' && (l[1] === ';' || l[1] === ' ' || /^V\d{6}/.test(l))) {
      const h = readHeader(l);
      cat.lines += 1;
      if (h.version === 3) throw new ReadError('version3', { file: fileName });
      if (h.version && h.version !== 4 && h.version !== 5) throw new ReadError('version', { file: fileName });
      if (h.currency && h.currency !== 'EUR') throw new ReadError('currency', { file: fileName, currency: h.currency });
      if (h.version) { version = h.version; cat.version = cat.version || h.version; }
      if (h.currency) cat.currency = h.currency;
      if (h.date && (!cat.date || h.date > cat.date)) cat.date = h.date;
      return;
    }
    const where = { file: fileName, line: n, text: l };
    if (!version) {
      version = cat.version || guessVersion([l]);
      if (!version) { early.push([l, where]); if (early.length > 200) throw new ReadError('not_datanorm', { file: fileName }); return; }
      note(cat, 'no_header');
    }
    started = true;
    while (early.length) { const [el, ew] = early.shift(); readLine(cat, version, el, ew); }
    readLine(cat, version, l, where);
  };
  for await (const chunk of chunks) {
    const parts = (rest + chunk).split('\n');
    rest = parts.pop();
    parts.forEach(take);
    onLines?.(n);
  }
  if (rest) take(rest);
  if (!started && early.length) throw new ReadError('not_datanorm', { file: fileName });
  return cat;
}

// ── putting it together ───────────────────────────────────────────────

function blockText(lines, texts) {
  return [...lines.entries()].sort((a, b) => a[0] - b[0]).flatMap(([, l]) => {
    if (typeof l === 'string') return [l];
    if (l.text !== undefined) return [l.text];
    const t = l.key && texts.get(l.key);
    return t ? [blockText(t, texts)] : [];
  }).join('\n');
}

/**
 * The rows the server takes: `{articles, renames, discounts, report, ...}`.
 * Prices of a DATPREIS file go onto the article of the same import, or stand
 * alone for an article that is already in the catalogue.
 */
export function finish(cat) {
  for (const [no, p] of cat.prices) {
    const e = cat.articles.get(no);
    if (!e) cat.articles.set(no, p);
    else if (e.op !== 'd') {
      // A net price beside a list price: both are kept, the net price counts.
      const list = p.np !== undefined && e.lp !== undefined ? e.lp : p.lp;
      put(e, { dg: p.dg, pu: p.pu });
      Object.assign(e, { pm: p.pm === 2 && list === undefined ? 2 : 1, lp: list, np: p.np, f: p.f, rq: p.rq });
    } else note(cat, 'price_deleted');
  }
  const articles = [];
  let cut = 0;
  for (const e of cat.articles.values()) {
    if (e.op === 'd') { articles.push({ op: 'd', no: e.no }); continue; } // eslint-disable-line no-continue
    const row = { op: e.op, no: e.no };
    const long = e.tk && cat.texts.get(e.tk) ? blockText(cat.texts.get(e.tk), cat.texts) : '';
    const dim = cat.dims.has(e.no) ? blockText(cat.dims.get(e.no), cat.texts) : '';
    const full = [long, dim].map((s) => s.trim()).filter(Boolean).join('\n');
    // Text marker 3: the article is described by its long text alone.
    const name = [e.s1, e.s2].filter(Boolean).join(' ') || (e.op === 'u' ? full.split('\n')[0] : '');
    if (name) row.n = cutText(name, 300);
    if (full) {
      if (full.length > LONG_TEXT) cut += 1;
      row.lt = cutText(full, LONG_TEXT);
    }
    const group = cat.groups.get(`${e.hg || ''}|${e.wg}`) || cat.groups.get(e.hg);
    put(row, { ean: e.ean && cutText(e.ean, 20), mc: e.mc && cutText(e.mc, 40), mk: e.mk && cutText(e.mk, 60), un: e.un, dg: e.dg && cutText(e.dg, 20), gn: group && cutText(group, 120) });
    if (e.pm) {
      row.pm = e.pm;
      put(row, { lp: e.lp, np: e.np, f: e.f, pu: e.pu });
      if (e.rq) row.rq = true;
    }
    if (row.op === 'u' && !row.n) { note(cat, 'no_text'); continue; } // eslint-disable-line no-continue
    articles.push(row);
  }
  if (cut) cat.report.text_cut = cut;
  return {
    kind: 'datanorm', version: cat.version, date: cat.date, currency: cat.currency, lines: cat.lines,
    articles, renames: cat.renames,
    discounts: [...cat.discounts].map(([code, d]) => ({ code, ...(d.label ? { label: cutText(d.label, 120) } : {}), ...(d.factor ? { factor: d.factor } : {}) })),
    report: cat.report, problems: cat.problems,
  };
}

/** Article files first, then groups, discounts and prices; by name within. */
export function fileOrder(names) {
  const rank = (n) => (/\.wrg$/i.test(n) ? 1 : /\.rab$/i.test(n) ? 2 : /^datpreis/i.test(n) ? 3 : 0);
  return [...names].sort((a, b) => rank(a) - rank(b) || a.localeCompare(b, 'en', { numeric: true }));
}
