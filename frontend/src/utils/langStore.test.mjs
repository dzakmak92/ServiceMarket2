/* Turkish and Spanish on demand (W3 performance): the build step that cuts
   one language out of translations/index.js, and the store LangContext
   keeps them in.
   Run: node --test src/utils/langStore.test.mjs  (from frontend/) */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import vm from 'node:vm';
import { createLangStore, createLangSwitcher } from './langStore.js';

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

test('anything besides the one object and its export fails the build', () => {
  const obj = 'const t = {\n  de: { a: "A" },\n  en: { a: "B" },\n};\n';
  const ok = `${obj}\nexport default t;\n`;
  assert.match(loader.splitLanguages(ok, ['de']), /de: \{ a: "A" \}/);
  for (const [why, src] of [
    ['an import', `import x from './x';\n${ok}`],
    ['a helper constant', `const BRAND = "S";\n${ok}`],
    ['a patch after the object', `${obj}t.de.b = "C";\nexport default t;\n`],
    ['a second export', `${ok}export const more = 1;\n`],
    ['another name exported', `${obj}const u = t;\nexport default u;\n`],
    ['no export', obj],
    ['two declarators', 'const t = { de: {} }, u = 1;\nexport default t;\n'],
  ]) {
    assert.throws(() => loader.splitLanguages(src, ['de']), /lang-split/, why);
  }
  // Comments are fine: they are not statements.
  assert.doesNotThrow(() => loader.splitLanguages(`/* header */\n${ok}// end\n`, ['de']));
});

test('@babel/parser, which the loader needs, is a declared dependency', () => {
  const pkg = JSON.parse(readFileSync(new URL('../../package.json', import.meta.url), 'utf8'));
  assert.ok(pkg.devDependencies['@babel/parser'] || pkg.dependencies['@babel/parser']);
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

/* The switcher LangContext drives: what is on screen when a fetch fails. */
function memStorage(init = {}) {
  const m = new Map(Object.entries(init));
  return {
    getItem: (k) => (m.has(k) ? m.get(k) : null),
    setItem: (k, v) => m.set(k, String(v)),
    removeItem: (k) => m.delete(k),
    m,
  };
}

function flakyStore(failures = { tr: 1 }) {
  const left = { ...failures };
  return createLangStore({ de: { a: 'A' }, en: { a: 'A-en' } }, {
    tr: () => (left.tr-- > 0 ? Promise.reject(new Error('Loading chunk lang-tr failed'))
      : Promise.resolve({ default: { tr: { a: 'A-tr' } } })),
    es: () => Promise.resolve({ default: { es: { a: 'A-es' } } }),
  });
}

test('switcher: a failed switch keeps the language on screen and the saved choice', async () => {
  const shows = []; const fails = [];
  const storage = memStorage({ sm_lang: 'de' });
  const sw = createLangSwitcher(flakyStore(), {
    initial: 'de', storage, show: (l) => shows.push(l), failed: (l) => fails.push(l),
  });
  assert.equal(await sw.choose('tr', { save: true }), 'failed');
  assert.deepEqual(shows, []);            // never switched to an empty Turkish
  assert.deepEqual(fails, ['tr']);        // the user is told
  assert.equal(sw.shown(), 'de');
  assert.equal(sw.wanted(), 'de');
  assert.equal(storage.getItem('sm_lang'), 'de');   // device choice put back
});

test('switcher: fail, then choose the same language again, and the UI switches', async () => {
  const shows = [];
  const storage = memStorage();
  const sw = createLangSwitcher(flakyStore(), { initial: 'de', storage, show: (l) => shows.push(l) });
  assert.equal(await sw.choose('tr', { save: true }), 'failed');
  assert.equal(storage.getItem('sm_lang'), null);   // there was no choice before
  assert.equal(await sw.choose('tr', { save: true }), 'shown');
  assert.deepEqual(shows, ['tr']);
  assert.equal(storage.getItem('sm_lang'), 'tr');
});

test('switcher: first visit in a language whose fetch fails shows English, a retry switches', async () => {
  const shows = []; const fails = [];
  const sw = createLangSwitcher(flakyStore(), {
    initial: 'tr', show: (l) => shows.push(l), failed: (l) => fails.push(l),
  });
  assert.equal(sw.shown(), null);
  assert.equal(await sw.choose('tr'), 'failed');
  assert.deepEqual(shows, ['en']);
  assert.deepEqual(fails, ['tr']);
  assert.equal(sw.shown(), 'en');
  assert.equal(await sw.choose('tr'), 'shown');     // back online
  assert.deepEqual(shows, ['en', 'tr']);
});

test('switcher: show runs again for the language already on screen', async () => {
  // React re-renders on it even when the language code is unchanged.
  const shows = [];
  const sw = createLangSwitcher(flakyStore({ tr: 0 }), { initial: 'de', show: (l) => shows.push(l) });
  await sw.choose('de');
  await sw.choose('de');
  assert.deepEqual(shows, ['de', 'de']);
});

test('switcher: the last choice wins, and a late failure of an older one is ignored', async () => {
  const shows = []; const fails = [];
  const storage = memStorage({ sm_lang: 'de' });
  const sw = createLangSwitcher(flakyStore(), {
    initial: 'de', storage, show: (l) => shows.push(l), failed: (l) => fails.push(l),
  });
  const a = sw.choose('tr', { save: true });
  const b = sw.choose('es', { save: true });
  assert.deepEqual([await a, await b], ['superseded', 'shown']);
  assert.deepEqual(shows, ['es']);
  assert.deepEqual(fails, []);
  assert.equal(storage.getItem('sm_lang'), 'es');
});

test('LangContext: language chunks go through the reload guard; t re-renders on a dictionary', () => {
  const ctx = readFileSync(new URL('../contexts/LangContext.js', import.meta.url), 'utf8');
  for (const l of ['tr', 'es']) {
    assert.match(ctx, new RegExp(`${l}: withChunkReload\\(\\(\\) => import\\(`), `${l} loader guarded`);
  }
  assert.match(ctx, /\}, \[lang, dictVersion\]\);/);
  assert.match(ctx, /createLangSwitcher\(/);
  assert.doesNotMatch(ctx, /localStorage\.setItem\('sm_lang'/);  // only through the switcher
});
