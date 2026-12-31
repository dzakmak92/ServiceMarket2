/**
 * Sending a read catalogue to the server in pieces.
 *
 * The pieces are cut the same way every time (same files, same choices, same
 * pieces), numbered, and taken by the server in order. So an import that
 * stopped halfway goes on at the piece the server expects next, and a piece
 * whose answer got lost is simply sent again.
 */

/* What the server and the hosting take in one request: MAX_BATCH in
   backend/services/catalog_rows.py, and well below storage.UPLOAD_BODY_LIMIT. */
export const BATCH_ROWS = 2000;
export const BATCH_BYTES = 1500000;
/* Part of the fingerprint: change it when the rows or the cut change, so a
   half-sent import of an older version is not continued with other pieces. */
const CUT = 'v1';

const bytes = (s) => {
  let n = s.length;
  for (let i = 0; i < s.length; i += 1) if (s.charCodeAt(i) > 127) n += 2;
  return n;
};

export function makeBatches({ articles, renames = [] }, { rows = BATCH_ROWS, size = BATCH_BYTES } = {}) {
  const out = [];
  // New numbers first, in the order of the file, so changes find their article.
  for (let i = 0; i < renames.length; i += 500) out.push({ articles: [], renames: renames.slice(i, i + 500) });
  let cur = []; let len = 0;
  articles.forEach((a) => {
    const n = bytes(JSON.stringify(a)) + 1;
    if (cur.length && (cur.length >= rows || len + n > size)) { out.push({ articles: cur }); cur = []; len = 0; }
    cur.push(a); len += n;
  });
  if (cur.length) out.push({ articles: cur });
  return out;
}

/** What an import sends. Replacing starts from nothing: there is nothing to
 *  delete or renumber (datanorm.js has applied both within the files). */
export function forMode(data, mode) {
  if (mode !== 'replace') return data;
  return { ...data, renames: [], articles: data.articles.filter((a) => a.op !== 'd') };
}

const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('');

/** The same for the same files read with the same choices, else different. */
export async function fingerprint(files, choices) {
  const parts = [];
  for (const f of files) {
    const h = await crypto.subtle.digest('SHA-256', await f.arrayBuffer());
    parts.push(`${f.name}:${hex(h)}`);
  }
  const all = new TextEncoder().encode([CUT, ...parts, JSON.stringify(choices)].join('|'));
  return hex(await crypto.subtle.digest('SHA-256', all));
}

const wait = (ms) => new Promise((r) => { setTimeout(r, ms); });

/**
 * Run an import. `http` is the API client; `onProgress(done, total)` after
 * every piece; `signal.stop` ends it between two pieces (it can go on later).
 * Returns the finished import, or null when stopped.
 */
export async function sendImport(http, catalogId, data, {
  mode, files, print, restart = false, onProgress, signal = {}, pause = wait, tries = 4,
} = {}) {
  const rows = forMode(data, mode);
  const batches = makeBatches(rows);
  const base = `/api/catalogs/${catalogId}/imports`;
  // A lost connection or a busy server: again, after a while. A refusal
  // (4xx) is an answer and is passed on.
  const send = async (fn) => {
    for (let i = 1; ; i += 1) {
      try { return (await fn()).data; } catch (e) {
        const s = e?.response?.status;
        if (i >= tries || (s && s < 500 && s !== 408 && s !== 429)) throw e;
        await pause(1000 * 2 ** (i - 1));
      }
    }
  };
  const imp = await send(() => http.post(base, {
    mode, fingerprint: print, files: files.map((f) => ({ name: f.name.slice(0, 200), size: f.size })),
    total_batches: batches.length, articles: rows.articles.length,
    price_date: data.date || null, currency: data.currency || null, report: data.report, restart,
  }));
  onProgress?.(imp.next_seq, batches.length);
  for (let seq = imp.next_seq; seq < batches.length; seq += 1) {
    if (signal.stop) return null;
    await send(() => http.post(`${base}/${imp.id}/batches`, { seq, ...batches[seq] }));
    onProgress?.(seq + 1, batches.length);
  }
  if (signal.stop) return null;
  return send(() => http.post(`${base}/${imp.id}/finish`, { discounts: data.discounts }));
}
