/* Turkish and Spanish on demand (W3 performance): the build step that cuts
   one language out of translations/index.js, and the store LangContext
   keeps them in.
   Run: node --test src/utils/langStore.test.mjs  (from frontend/) */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import vm from 'node:vm';
import { createLangStore } from './langStore.js';

const require = createRequire(import.meta.url);
const loader = require('../../plugins/lang-split/loader.js');
const SRC = readFileSync(new URL('../translations/index.js', import.meta.url), 'utf8');

/* Evaluate a translations module (const t = {...}; export default t;). */
const evalModule = (code) => {
  const box = { module: { exports: null } };
  vm.runInNewContext(code.replace(/export default t;\s*$/, 'module.exports = t;'), box);
  // Plain objects of this realm, so deepEqual compares content only.
  return JSON.parse(JSON.stringify(box.module.exports));
};
const run = (query) => loader.call({ resourceQuery: query }, SRC);
const FULL = evalModule(SRC);

test('without ?only= the file passes through untouched', () => {
  assert.equal(run(''), SRC);
});

test('?only=de,en keeps exactly German and English, every key intact', () => {
  const out = evalModule(run('?only=de,en'));
  assert.deepEqual(Object.keys(out).sort(), ['de', 'en']);
  assert.deepEqual(out.de, FULL.de);
  assert.deepEqual(out.en, FULL.en);
});

test('?only=tr and ?only=es each hold one complete language', () => {
  for (const l of ['tr', 'es']) {
    const out = evalModule(run(`?only=${l}`));
    assert.deepEqual(Object.keys(out), [l]);
    assert.deepEqual(out[l], FULL[l]);
  }
});

test('the four languages together are the whole file', () => {
  assert.deepEqual(Object.keys(FULL).sort(), ['de', 'en', 'es', 'tr']);
});

test('a bad query or an unknown language fails the build', () => {
  assert.throws(() => run('?only=xx'), /not in the file/);
  assert.throws(() => run('?only=../x'), /bad/);
  assert.throws(() => loader.splitLanguages('export default 1;', ['de']), /no `const t/);
});

test('the main bundle part is well under the whole file', () => {
  const base = run('?only=de,en').length;
  assert.ok(base < SRC.length * 0.6, `${base} of ${SRC.length}`);
});

test('store: base languages are there at once, others load once', async () => {
  let calls = 0;
  const store = createLangStore({ de: { a: 'A' }, en: { a: 'A-en' } }, {
    tr: () => { calls += 1; return Promise.resolve({ default: { tr: { a: 'A-tr' } } }); },
  });
  assert.equal(store.has('de'), true);
  assert.equal(store.has('tr'), false);
  assert.equal(store.canLoad('tr'), true);
  assert.equal(store.canLoad('fr'), false);
  const [x, y] = await Promise.all([store.load('tr'), store.load('tr')]);
  assert.deepEqual(x, { a: 'A-tr' });
  assert.equal(x, y);
  assert.equal(calls, 1);
  assert.equal(store.get('tr').a, 'A-tr');
  await store.load('tr');
  assert.equal(calls, 1);
  assert.equal(await store.load('fr'), null);
});

test('store: a failed fetch is forgotten and retried next time', async () => {
  let fail = true;
  const store = createLangStore({ en: {} }, {
    es: () => (fail ? Promise.reject(new Error('offline')) : Promise.resolve({ default: { es: { k: 'v' } } })),
  });
  await assert.rejects(store.load('es'), /offline/);
  assert.equal(store.has('es'), false);
  fail = false;
  assert.deepEqual(await store.load('es'), { k: 'v' });
});

test('store: a chunk without its language is an error, not an empty language', async () => {
  const store = createLangStore({}, { tr: () => Promise.resolve({ default: { es: {} } }) });
  await assert.rejects(store.load('tr'), /missing/);
  assert.equal(store.has('tr'), false);
});
