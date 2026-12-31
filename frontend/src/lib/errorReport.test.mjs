/* node --test src/lib/errorReport.test.mjs
   errorReport.js is ESM without "type": "module"; imported as a data: URL
   like the other *.test.mjs files. */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import assert from 'node:assert/strict';

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, 'errorReport.js'), 'utf8');
const m = await import(`data:text/javascript;base64,${Buffer.from(src).toString('base64')}`);

function memoryStorage() {
  const d = new Map();
  return { getItem: (k) => (d.has(k) ? d.get(k) : null), setItem: (k, v) => d.set(k, String(v)) };
}

test('chunk-load errors are recognised', () => {
  const e = new Error('Loading chunk 812 failed. (error: https://x/static/js/812.abc.chunk.js)');
  assert.equal(m.isChunkError(e), true);
  const named = new Error('x');
  named.name = 'ChunkLoadError';
  assert.equal(m.isChunkError(named), true);
  assert.equal(m.isChunkError(new Error('Loading CSS chunk 3 failed')), true);
  assert.equal(m.isChunkError(new TypeError('Failed to fetch dynamically imported module: /x.js')), true);
  assert.equal(m.isChunkError(new TypeError('x is undefined')), false);
  assert.equal(m.isChunkError(null), false);
});

test('a chunk error reloads once, is then reported once, then ignored', () => {
  const s = memoryStorage();
  assert.equal(m.chunkDecision({ storage: s }), 'reload');
  assert.equal(m.chunkDecision({ storage: s }), 'report');
  assert.equal(m.chunkDecision({ storage: s }), 'ignore');
  assert.equal(m.chunkDecision({ storage: s }), 'ignore');
});

test('offline, a chunk error does not reload', () => {
  const s = memoryStorage();
  assert.equal(m.chunkDecision({ storage: s, online: false }), 'report');
});

test('without storage nothing reloads (no loop guard, no reload)', () => {
  const broken = { getItem() { throw new Error('private mode'); }, setItem() { throw new Error('x'); } };
  assert.equal(m.chunkDecision({ storage: broken }), 'report');
});

test('routes lose query and fragment', () => {
  assert.equal(m.cleanRoute('/reset?token=abc#x'), '/reset');
  assert.equal(m.cleanRoute(''), '/');
  assert.equal(m.cleanRoute('/jobs/7#akte'), '/jobs/7');
});

test('URLs in stacks lose their query strings', () => {
  const out = m.cleanText('at f (https://a.example/static/js/main.js?v=1&token=zz:2:3)', 500);
  assert.equal(out, 'at f (https://a.example/static/js/main.js:2:3)');
  assert.equal(m.cleanText('x'.repeat(50), 10).length, 10);
});

test('a report is small and plain', () => {
  const e = new TypeError('x is undefined');
  const r = m.buildReport(e, { kind: 'boundary', route: '/jobs/1?tab=a' });
  assert.deepEqual(Object.keys(r).sort(), ['kind', 'message', 'route', 'stack', 'type']);
  assert.equal(r.type, 'TypeError');
  assert.equal(r.kind, 'boundary');
  assert.equal(r.route, '/jobs/1');
  assert.ok(r.stack.length <= 4000);
  const rej = m.buildReport({ code: 42 }, { kind: 'rejection' });
  assert.equal(rej.type, 'UnhandledRejection');
  assert.equal(rej.message, 'Non-Error object with keys: code', 'the shape, not the values');
  const long = m.buildReport(new Error('y'.repeat(5000)));
  assert.equal(long.message.length, 1000);
  const withComponents = m.buildReport('plain', { componentStack: '\n  in Row\n  in Table' });
  assert.equal(withComponents.message, 'plain');
  assert.match(withComponents.stack, /in Row/);
});

test('the page gate: the same error once, a few in all', () => {
  const gate = m.makeGate(3);
  const a = m.buildReport(new Error('a'));
  assert.equal(gate(a), true);
  assert.equal(gate({ ...a }), false, 'the same error again');
  assert.equal(gate(m.buildReport(new Error('b'))), true);
  assert.equal(gate(m.buildReport(new Error('c'))), true);
  assert.equal(gate(m.buildReport(new Error('d'))), false, 'over the page limit');
});

test('reportError never throws, even without a window', () => {
  assert.doesNotThrow(() => m.reportError(new Error('no window here')));
  assert.doesNotThrow(() => m.reportError(undefined));
});

test('a rejection that is not an Error is described by its shape, not its contents', () => {
  const r = m.buildReport({ name: 'Hans Huber', street: 'Hauptstrasse 5' }, { kind: 'rejection' });
  assert.equal(r.message, 'Non-Error object with keys: name, street');
  assert.ok(!r.message.includes('Huber'));
  assert.equal(m.buildReport({ response: { status: 402, data: { email: 'x' } } }).message, 'HTTP 402');
  assert.equal(m.buildReport(42).message, 'Non-Error number');
  assert.equal(m.buildReport(null, { kind: 'rejection' }).message, 'Non-Error null');
  assert.equal(m.buildReport({ message: 'boom' }).message, 'boom');
});
