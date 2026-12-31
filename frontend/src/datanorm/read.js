/** Files from the file picker to rows: which kind they are, their encoding,
 *  and reading them in pieces so the page stays usable. */
import { detectEncoding, makeDecoder } from './encoding.js';
import { newCatalogue, readFile, finish, fileOrder, ReadError } from './datanorm.js';

const PIECE = 1 << 20;
export const MAX_FILE = 300 * 1024 * 1024;

export const isCsv = (name) => /\.(csv|tsv|txt)$/i.test(name);
export const isArchive = (name) => /\.(zip|rar|7z|xlsx?|pdf)$/i.test(name);

/** `{kind: 'csv'|'datanorm', encoding}` for a choice of files. */
export async function inspect(files) {
  if (!files.length) throw new ReadError('no_file');
  const odd = files.find((f) => isArchive(f.name));
  if (odd) throw new ReadError('archive', { file: odd.name });
  const big = files.find((f) => f.size > MAX_FILE);
  if (big) throw new ReadError('too_big', { file: big.name });
  const csv = files.filter((f) => isCsv(f.name));
  if (csv.length && files.length > 1) throw new ReadError('csv_alone');
  // Umlauts may come late: look at the beginning, the middle and the end of
  // the largest file.
  const f = files.reduce((a, b) => (b.size > a.size ? b : a));
  const at = [0, Math.floor(f.size / 2), Math.max(0, f.size - PIECE)];
  const looks = f.size <= 3 * PIECE ? [await f.arrayBuffer()]
    : await Promise.all(at.map((x) => f.slice(x, x + PIECE).arrayBuffer()));
  const found = looks.map((b) => detectEncoding(new Uint8Array(b)));
  return { kind: csv.length ? 'csv' : 'datanorm', encoding: found.find((e) => e !== 'cp850') || 'cp850' };
}

async function* pieces(file, encoding, breathe) {
  const dec = makeDecoder(encoding);
  for (let i = 0; i < file.size || i === 0; i += PIECE) {
    const buf = await file.slice(i, i + PIECE).arrayBuffer();
    yield dec.decode(new Uint8Array(buf), i + PIECE >= file.size);
    await breathe();
  }
}

const nextTick = () => new Promise((r) => { setTimeout(r, 0); });

export async function readText(file, encoding) {
  let out = '';
  for await (const p of pieces(file, encoding, nextTick)) out += p;
  return out.replace(/^\ufeff/, '');
}

/** All DATANORM files of one delivery, as rows. `onProgress(0..1)`. */
export async function readDatanorm(files, encoding, onProgress, breathe = nextTick) {
  const cat = newCatalogue();
  const total = files.reduce((n, f) => n + f.size, 0) || 1;
  let done = 0;
  const byName = new Map(files.map((f) => [f.name, f]));
  for (const name of fileOrder([...byName.keys()])) {
    const f = byName.get(name);
    await readFile(cat, name, pieces(f, encoding, async () => {
      done += Math.min(PIECE, f.size);
      onProgress?.(Math.min(1, done / total));
      await breathe();
    }));
  }
  return finish(cat);
}
