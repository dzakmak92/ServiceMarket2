/* node --test src/datanorm/datanorm.test.mjs  (from frontend/)
   All data is generated and marked as sample ("MUSTER"). */
import test from 'node:test';
import assert from 'node:assert/strict';
import { detectEncoding, makeDecoder } from './encoding.js';
import {
  readPrice, readPriceUnit, cutText, readFactor, readHeader, readUnit, guessVersion, fileOrder, LONG_TEXT,
} from './datanorm.js';
import { readDatanorm, inspect, readText } from './read.js';
import { parseCsv, guessSeparator, guessMapping, guessDecimal, readAmount, csvToRows } from './csv.js';
import { makeBatches, fingerprint, sendImport, BATCH_BYTES } from './batches.js';
import { header4, sample4, sample5, encode, sampleFile } from './sample.testdata.mjs';

const read = (files, enc = 'cp850') => readDatanorm(
  Object.entries(files).map(([n, t]) => sampleFile(n, t)), enc);
const v4 = (...lines) => [header4(), ...lines].join('\r\n');
const v5 = (...lines) => ['V;050;A;20270104;EUR;MUSTER;', ...lines].join('\n');
const by = (r) => Object.fromEntries(r.articles.map((a) => [a.no, a]));

test('encodings: found from the bytes, umlauts right in each', () => {
  const s = 'Dübel für Größe 5 m², weiß, Kästen; Öffnung Überputz Ärmel\n'.repeat(20);
  for (const enc of ['cp850', 'iso-8859-1', 'utf-8']) {
    const b = encode(s, enc);
    assert.equal(detectEncoding(b), enc);
    assert.equal(makeDecoder(enc).decode(b), s, enc);
  }
  // Where 437 and 850 agree nothing distinguishes them; the result is the same text.
  assert.equal(makeDecoder(detectEncoding(encode(s, 'cp437'))).decode(encode(s, 'cp437')), s);
  assert.equal(makeDecoder('cp850').decode(Uint8Array.of(0x9d, 0xb5, 0xd5)), 'ØÁı');
  assert.equal(makeDecoder('cp437').decode(Uint8Array.of(0x9d, 0xb5, 0xe3)), '¥╡π');
  assert.equal(detectEncoding(Uint8Array.of(65, 66)), 'cp850');
  assert.equal(detectEncoding(Uint8Array.of(0xef, 0xbb, 0xbf, 65)), 'utf-8');
});

test('prices, price units, discounts', () => {
  assert.equal(readPrice('129900'), 1299);
  assert.equal(readPrice('12,5'), 12.5);
  assert.equal(readPrice('12.50'), 12.5);
  assert.equal(readPrice(''), null);
  for (const bad of ['12a', '1.234,50', '-5', '1 000']) assert.ok(Number.isNaN(readPrice(bad)), bad);
  assert.deepEqual(['0', '1', '2', '3', ''].map((x) => readPriceUnit(x, 4)), [1, 10, 100, 1000, 1]);
  assert.ok(Number.isNaN(readPriceUnit('100', 4)));
  assert.deepEqual(['1', '100', '0', ''].map((x) => readPriceUnit(x, 5)), [1, 100, 1, 1]);
  assert.equal(readFactor('1', '3500'), 0.65);
  assert.equal(readFactor('1', '4050'), 0.595);
  assert.equal(readFactor('1', '35,5'), 0.645);
  for (const [v, f] of [['0850', 0.85], ['0650', 0.65], ['1000', 1], ['0300', 0.3], ['0.850', 0.85]]) assert.equal(readFactor('2', v), f, v);
  assert.equal(readFactor('2', '0,6'), 0.6);
  assert.equal(readFactor('1', '0000'), null);
  for (const [k, v] of [['1', '35'], ['1', '10000'], ['1', '99900'], ['3', '1000'], ['2', '9999'], ['2', '0085'], ['2', '0150'], ['2', '8,5'], ['1', 'x']]) {
    assert.ok(Number.isNaN(readFactor(k, v)), `${k} ${v}`);
  }
  assert.equal(readUnit('PCE'), 'Stk'); assert.equal(readUnit('Rolle'), 'Rolle'); assert.equal(readUnit(' '), undefined);
});

test('headers of 4 (fixed and cut short) and 5', () => {
  assert.deepEqual(readHeader(header4()), { version: 4, date: '2027-01-04', currency: 'EUR' });
  assert.deepEqual(readHeader('V 040127MUSTER                04EUR'), { version: 4, date: '2027-01-04', currency: 'EUR' });
  assert.deepEqual(readHeader('V;050;A;20270104;EUR;X'), { version: 5, date: '2027-01-04', currency: 'EUR' });
  assert.equal(readHeader('V;050;A;20271304;EUR;X').date, null);
});

test('version 4: article, second record, long text, price unit, markers', async () => {
  const r = await read({ 'DATANORM.001': v4(
    'A;N;MU1;4;Dübel 8x40;grau;1;2;Stk;340;R1;H1;T1;',
    'B;N;MU1;DUEB;T-1;12;0;9900000000017;;W1;0;1;;;',
    'A;N;MU2;0;Kabel;;2;0;m;1,25;;;;',
    'B;N;MU2;KAB;;;0;0;0;9900000000024;;W1;0;1;;;',
    'A;N;MU3;0;Auf Anfrage;;9;0;Stk;0;;;;',
    'T;N;T1;;1;;Erste Zeile;2;;Zweite Zeile;',
    'D;N;MU2;1;F;Maß 3 mm;;',
    'D;N;MU2;2;T;;T1;'),
  'DATANORM.WRG': v4('S;;H1;Befestigung;W1;Dübel;'),
  'DATANORM.RAB': v4('R;;R1;1;3500;Dübel und Schrauben;', 'R;;R2;2;0850;Kabel;') });
  const a = by(r);
  assert.equal(r.version, 4); assert.equal(r.date, '2027-01-04'); assert.equal(r.currency, 'EUR');
  assert.deepEqual(a.MU1, { op: 'u', no: 'MU1', n: 'Dübel 8x40 grau', lt: 'Erste Zeile\nZweite Zeile', ean: '9900000000017',
    mc: 'DUEB', mk: 'T-1', un: 'Stk', dg: 'R1', gn: 'Dübel', pm: 1, lp: 3.4, pu: 100 });
  assert.equal(a.MU2.np, 1.25); assert.equal(a.MU2.lp, undefined); assert.equal(a.MU2.ean, '9900000000024');
  assert.equal(a.MU2.lt, 'Maß 3 mm\nErste Zeile\nZweite Zeile');
  assert.equal(a.MU3.rq, true); assert.equal(a.MU3.lp, undefined);
  assert.deepEqual(r.discounts, [{ code: 'R1', label: 'Dübel und Schrauben', factor: 0.65 }, { code: 'R2', label: 'Kabel', factor: 0.85 }]);
  assert.deepEqual(r.report, {});
});

test('DATPREIS: blocks of nine, net price beside the list price, order of files does not matter', async () => {
  const r = await read({
    'DATPREIS.001': v4('P;A;MU1;1;870;1;5450;;;;;MU2;1;2010;1;4050;1;1000;;;MU9;2;700;;;;;;;',
      'P;A;MU3;2;500;;;;;;;', 'P;A;MU4;1;100;1;35;;;;;', 'P;A;MU5;2;100;1;3500;;;;;'),
    'DATANORM.001': v4(...[1, 2, 3, 4, 5].map((i) => `A;N;MU${i};0;Muster ${i};;1;0;Stk;999;;;;`)) });
  const a = by(r);
  assert.equal(a.MU1.lp, 8.7); assert.equal(a.MU1.f, 0.455);
  assert.equal(a.MU2.f, 0.5355, 'two discounts one after the other');
  assert.equal(a.MU3.lp, 9.99); assert.equal(a.MU3.np, 5); assert.equal(a.MU3.pm, 1);
  assert.deepEqual(a.MU9, { op: 'p', no: 'MU9', pm: 2, np: 7 }, 'an article of an earlier delivery: only the price');
  assert.equal(a.MU4.lp, 9.99, 'a discount nobody can read: the price is not taken');
  assert.equal(a.MU5.np, undefined);
  assert.deepEqual(r.report, { discount_unclear: 2 });
});

test('changed, deleted and renumbered records', async () => {
  const r = await read({ 'X.001': v5(
    'A;N;MU1;Eins;;PCE;1;1;1000;;;;;;;;;;;', 'A;A;MU1;;;;1;1;1200;;;;;;;;;;;', 'A;A;MU2;;Neu;;;;;;;;;;;;;;;',
    'B;L;MU3;;;', 'B;X;MU1;MU1-NEU;', 'A;X;MU4;;;;;;;', 'P;MU5;1;100;4500;R1;', 'A;L;MU6;;') });
  const a = by(r);
  assert.deepEqual(a['MU1-NEU'], { op: 'u', no: 'MU1-NEU', n: 'Eins', un: 'Stk', pm: 1, lp: 12, pu: 1 });
  assert.equal(a.MU1, undefined);
  assert.deepEqual(a.MU2, { op: 'c', no: 'MU2', n: 'Neu' });
  assert.deepEqual(a.MU3, { op: 'd', no: 'MU3' }); assert.deepEqual(a.MU6, { op: 'd', no: 'MU6' });
  assert.deepEqual(a.MU5, { op: 'p', no: 'MU5', dg: 'R1', pm: 1, lp: 45, pu: 100 });
  assert.deepEqual(r.renames, [['MU1', 'MU1-NEU']]);
  assert.deepEqual(r.report, { flag_x: 1 });
});

test('version 5: EAN, maker, group; discounts with a second rate are not guessed', async () => {
  const r = await read({ 'DATANORM.001': v5('A;N;MU1;Rohr;verzinkt;MTR;1;100;12345;R1;H1;W1;ROHR;;;MU;T-9;;9900000000017;;1;;1;K1;;;;;;', 'T;N;K1;;1;Langer Text;'),
    'DATANORM.WRG': v5('S;H1;W1;Stahlrohre;Rohre;'), 'DATANORM.RAB': v5('R;R1;1;3000;Rohre;', 'R;R2;1;3000;Winkel;1;500;', 'R;R3;3;1000;Aufschlag;') });
  assert.deepEqual(r.articles[0], { op: 'u', no: 'MU1', n: 'Rohr verzinkt', lt: 'Langer Text', ean: '9900000000017', mc: 'ROHR',
    mk: 'T-9', un: 'm', dg: 'R1', gn: 'Stahlrohre', pm: 1, lp: 123.45, pu: 100 });
  assert.deepEqual(r.discounts, [{ code: 'R1', label: 'Rohre', factor: 0.7 }, { code: 'R2', label: 'Winkel' }, { code: 'R3', label: 'Aufschlag' }]);
  assert.equal(r.report.discount_unclear, 2);
});

test('broken lines are counted with their place, never thrown', async () => {
  const r = await read({ 'M.001': v4(
    'A;N;MU1;0;Gut;;1;0;Stk;100;;;;', 'völliger Unsinn', 'A', 'A;N', 'A;N;;0;Ohne Nummer;;1;0;Stk;100;;;;',
    'A;N;MU2;0;Schlechter Preis;;1;0;Stk;12x;;;;', 'A;N;MU3;0;Streckenpreis;;3;0;Stk;100;;;;', 'A;N;MU4;0;;;1;0;Stk;100;;;;',
    'A;Q;MU5;0;Flag;;1;0;Stk;100;;;;', 'Z;N;MU1;1;2;3;', 'J;N;MU1;', 'A;N;MU6;0;Nullpreis;;1;0;Stk;0;;;;',
    'A;N;MU7;0;Einheit;;1;9;Stk;100;;;;', 'P;A;', 'R;;', 'T;;;;', 'D;N;MU1;x;F;y', ';;;;', '\u0000\u0001') });
  const a = by(r);
  assert.equal(a.MU1.lp, 1);
  assert.equal(a.MU2.n, 'Schlechter Preis'); assert.equal(a.MU2.lp, undefined, 'the article stays, its price does not');
  assert.equal(a.MU3.lp, undefined); assert.equal(a.MU4, undefined); assert.equal(a.MU7.lp, undefined);
  assert.equal(r.report.no_number, 2); assert.equal(r.report.bad_price, 2); assert.equal(r.report.price_marker, 1);
  assert.equal(r.report.no_text, 1); assert.equal(r.report.bad_flag, 1); assert.equal(r.report.record_z, 1);
  assert.equal(r.report.record_j, 1); assert.equal(r.report.price_zero, 1); assert.ok(r.report.bad_line >= 5);
  assert.deepEqual(r.problems[0], { file: 'M.001', line: 3, reason: 'bad_line', text: 'völliger Unsinn' });
});

test('any rubbish ends in a report or a clear refusal', async () => {
  let seed = 7;
  const rnd = (n) => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed % n; };
  const chars = 'ANLXBTDPRSEV;;;;;;;0123,.\n\r ä';
  for (let k = 0; k < 300; k += 1) {
    const s = Array.from({ length: 400 }, () => chars[rnd(chars.length)]).join('');
    try { const r = await read({ 'M.001': s }); assert.ok(Array.isArray(r.articles)); } catch (e) { assert.ok(e.code, String(e.stack)); }
  }
});

test('files that cannot be used are refused with a reason', async () => {
  await assert.rejects(read({ 'M.001': `${header4().slice(0, 123)}03EUR\nA;N;1;` }), { code: 'version3' });
  await assert.rejects(read({ 'M.001': `${header4('040127', 'CHF')}\nA;N;1;` }), { code: 'currency' });
  await assert.rejects(read({ 'M.001': 'Ein Brief\nohne Artikel' }), { code: 'not_datanorm' });
  await assert.rejects(inspect([sampleFile('katalog.zip', 'x')]), { code: 'archive' });
  await assert.rejects(inspect([sampleFile('a.csv', 'x'), sampleFile('b.001', 'x')]), { code: 'csv_alone' });
  assert.deepEqual(await inspect([sampleFile('DATANORM.001', sample4(50))]), { kind: 'datanorm', encoding: 'cp850' });
});

test('without a header the shape decides, and it is said', async () => {
  assert.equal(guessVersion(['A;N;MU1;0;Rohr;;1;0;m;100;;;;']), 4);
  assert.equal(guessVersion(['A;N;MU1;Rohr;;MTR;1;1;100;;;;']), 5);
  assert.equal(guessVersion(['R;;R1;1;3500;Text;']), 4);
  assert.equal(guessVersion(['R;R1;1;3500;Text;']), 5);
  const r = await read({ 'M.001': 'A;N;MU1;Rohr;;MTR;1;1;100;;;;' });
  assert.equal(r.articles[0].n, 'Rohr'); assert.equal(r.report.no_header, 1);
});

test('long texts are cut and counted; files are read in the right order', async () => {
  const lines = Array.from({ length: 60 }, (_, i) => `T;N;T1;;${i + 1};${'x'.repeat(60)};`);
  const r = await read({ 'M.001': v5('A;N;MU1;Rohr;;MTR;1;1;100;;;;;;;;;;;;;;1;T1;', ...lines) });
  assert.equal(r.articles[0].lt.length, LONG_TEXT); assert.equal(r.report.text_cut, 1);
  assert.deepEqual(fileOrder(['DATPREIS.001', 'DATANORM.RAB', 'DATANORM.010', 'DATANORM.WRG', 'DATANORM.002']),
    ['DATANORM.002', 'DATANORM.010', 'DATANORM.WRG', 'DATANORM.RAB', 'DATPREIS.001']);
});

test('lines and characters cut by the reading pieces survive', async () => {
  const n = 16000;
  for (const enc of ['cp850', 'utf-8']) {
    const f = sampleFile('M.001', encode(sample4(n), enc));
    assert.ok(f.size > 2 << 20);
    const seen = [];
    const r = await readDatanorm([f], enc, (p) => seen.push(p));
    assert.equal(r.articles.length, n); assert.deepEqual(r.report, {});
    assert.ok(r.articles.every((a) => a.n.includes('Ausführung') && a.ean.length === 13));
    assert.equal(seen.at(-1), 1);
  }
  assert.equal((await read({ 'M.001': sample5(500) })).articles.length, 500);
});

test('CSV: separator, headings, notation, quotes', async () => {
  const text = 'Artikelnummer;Bezeichnung;EAN;Einheit;Listenpreis;Netto;Preiseinheit;Rabattgruppe\n'
    + 'MU1;"Rohr; verzinkt ""A""";9900000000017;m;1.234,50;;1;R1\nMU2;Winkel;;Stk;;3,40 €;100;\nMU3;Falsch;;Stk;12.5.1;;1;\n;Ohne;;;;;;\n';
  assert.equal(guessSeparator(text), ';');
  const rows = parseCsv(text, ';');
  const map = guessMapping(rows[0]);
  assert.deepEqual(map, { no: 0, n: 1, ean: 2, un: 3, lp: 4, np: 5, pu: 6, dg: 7 });
  assert.equal(guessDecimal(rows.slice(1), map, ';'), ',');
  const r = csvToRows(rows, map, { decimal: ',' });
  assert.deepEqual(r.articles[0], { op: 'u', no: 'MU1', n: 'Rohr; verzinkt "A"', ean: '9900000000017', un: 'm', dg: 'R1', pm: 1, pu: 1, lp: 1234.5 });
  assert.deepEqual(r.articles[1], { op: 'u', no: 'MU2', n: 'Winkel', un: 'Stk', pm: 1, pu: 100, np: 3.4 });
  assert.equal(r.articles[2].lp, undefined); assert.deepEqual(r.report, { bad_price: 1, no_number: 1 });
  assert.equal(guessDecimal([['1.50'], ['2.25']], { lp: 0 }, ','), '.');
  assert.equal(readAmount('3.405', '.'), 3.405); assert.equal(readAmount('3.405', ','), 3405);
  assert.ok(Number.isNaN(readAmount('3,4', '.')));
  assert.equal(await readText(sampleFile('a.csv', encode('\ufeffÄ;b', 'utf-8')), 'utf-8'), 'Ä;b');
});

test('pieces: same cut every time, by number and by size, renames first', () => {
  const articles = Array.from({ length: 4500 }, (_, i) => ({ op: 'u', no: `MU${i}`, n: 'Müster' }));
  const b = makeBatches({ articles, renames: [['a', 'b']] });
  assert.deepEqual(b.map((x) => x.articles.length), [0, 2000, 2000, 500]);
  assert.deepEqual(b[0].renames, [['a', 'b']]);
  assert.deepEqual(makeBatches({ articles, renames: [['a', 'b']] }), b);
  const heavy = makeBatches({ articles: articles.map((a) => ({ ...a, lt: 'ä'.repeat(2000) })) });
  assert.ok(heavy.length > 3 && heavy.every((x) => Buffer.byteLength(JSON.stringify(x.articles)) <= BATCH_BYTES + 100));
  assert.equal(heavy.reduce((s, x) => s + x.articles.length, 0), 4500);
});

test('the fingerprint follows the content and the choices', async () => {
  const f = (t, n = 'M.001') => [sampleFile(n, t)];
  const a = await fingerprint(f('abc'), { mode: 'replace' });
  assert.equal(a.length, 64);
  assert.equal(a, await fingerprint(f('abc'), { mode: 'replace' }));
  assert.notEqual(a, await fingerprint(f('abd'), { mode: 'replace' }));
  assert.notEqual(a, await fingerprint(f('abc'), { mode: 'update' }));
});

function server({ next = 0, failAt = {} } = {}) {
  const calls = [];
  return {
    calls,
    async post(url, body) {
      calls.push([url, body]);
      const n = calls.length;
      if (failAt[n]) throw failAt[n];
      if (url.endsWith('/imports')) return { data: { id: 'i1', next_seq: next } };
      if (url.endsWith('/finish')) return { data: { status: 'done' } };
      return { data: {} };
    },
  };
}
const DATA = { articles: Array.from({ length: 6000 }, (_, i) => ({ op: 'u', no: `${i}`, n: 'x' })), renames: [], discounts: [{ code: 'R' }], report: {}, date: null };
const opt = (o) => ({ mode: 'replace', files: [{ name: 'M', size: 1 }], print: 'x'.repeat(64), pause: async () => {}, ...o });

test('sending: in order, goes on where the server is, repeats after a lost connection', async () => {
  let s = server(); const seen = [];
  const r = await sendImport(s, 'c', DATA, opt({ onProgress: (d, t) => seen.push([d, t]) }));
  assert.equal(r.status, 'done');
  assert.deepEqual(s.calls.slice(1, 4).map((c) => c[1].seq), [0, 1, 2]);
  assert.deepEqual(seen, [[0, 3], [1, 3], [2, 3], [3, 3]]);
  assert.deepEqual(s.calls.at(-1)[1], { discounts: [{ code: 'R' }] });
  s = server({ next: 2 });
  await sendImport(s, 'c', DATA, opt());
  assert.deepEqual(s.calls.map((c) => c[1].seq), [undefined, 2, undefined]);
  s = server({ failAt: { 3: new Error('Network Error') } });
  await sendImport(s, 'c', DATA, opt());
  assert.deepEqual(s.calls.map((c) => c[1].seq), [undefined, 0, 1, 1, 2, undefined], 'the same piece again');
  const no = Object.assign(new Error('x'), { response: { status: 413 } });
  s = server({ failAt: { 2: no } });
  await assert.rejects(sendImport(s, 'c', DATA, opt()), no);
  assert.equal(s.calls.length, 2, 'a refusal is not repeated');
});

test('replacing sends neither deletions nor new numbers', async () => {
  const data = { ...DATA, articles: [{ op: 'd', no: 'a' }, { op: 'u', no: 'b', n: 'x' }], renames: [['c', 'd']] };
  let s = server(); await sendImport(s, 'c', data, opt());
  assert.equal(s.calls[0][1].articles, 1); assert.deepEqual(s.calls[1][1], { seq: 0, articles: [data.articles[1]] });
  s = server(); await sendImport(s, 'c', data, opt({ mode: 'update' }));
  assert.deepEqual(s.calls[1][1].renames, [['c', 'd']]); assert.equal(s.calls[2][1].articles.length, 2);
});

test('stopping leaves the rest for later', async () => {
  const signal = {}; const s = server();
  const r = await sendImport(s, 'c', DATA, opt({ signal, onProgress: (d) => { if (d === 1) signal.stop = true; } }));
  assert.equal(r, null);
  assert.equal(s.calls.length, 2);
});

test('a text is never cut in the middle of a character', () => {
  assert.equal(cutText(`${'x'.repeat(4)}\u{1F4A1}`, 5), 'xxxx');
  assert.equal(cutText(`${'x'.repeat(4)}\u{1F4A1}`, 6), 'xxxx\u{1F4A1}');
});
