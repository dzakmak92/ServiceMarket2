import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { appFiles } from './keepApp.js';

const code = fs.readFileSync(new URL('../../public/sw.js', import.meta.url), 'utf8');
const ORIGIN = 'https://app.example';
const html = (n) => `<script src="/static/js/main.${n}.js"></script><link href="/static/css/main.${n}.css">`;

/* public/sw.js in a small stand-in of a browser. `site.files` is what the
   server has; anything else is answered with the page, as on Vercel. */
function browser() {
  const on = {};
  const stores = new Map();
  const site = { up: true, build: 'aaa', files: new Set() };
  const key = (k) => new URL(k.url || k, ORIGIN).href;
  const open = async (n) => {
    if (!stores.has(n)) stores.set(n, new Map());
    const m = stores.get(n);
    return {
      match: async (k) => m.get(key(k))?.clone(), put: async (k, r) => { m.set(key(k), r); },
      keys: async () => [...m.keys()].map((url) => ({ url })), delete: async (k) => m.delete(key(k)),
    };
  };
  const fetch = async (r) => {
    const path = new URL(r.url || r, ORIGIN).pathname;
    if (!site.up) throw new TypeError('Failed to fetch');
    if (site.files.has(path)) return new Response(path, { headers: { 'content-type': 'text/javascript' } });
    return new Response(html(site.build), { headers: { 'content-type': 'text/html' } });
  };
  const self = { addEventListener: (n, f) => { on[n] = f; }, location: { origin: ORIGIN }, clients: {}, registration: {}, skipWaiting() {} };
  vm.runInNewContext(code, { self, caches: { open }, fetch, Response, URL, Set, Promise, setTimeout: (f, ms) => setTimeout(f, ms).unref(), console });
  const deploy = (n) => { site.build = n; site.files = new Set([`/static/js/main.${n}.js`, `/static/css/main.${n}.css`, `/static/js/1.${n}.chunk.js`]); };
  deploy('aaa');
  return {
    site, deploy, kept: () => [...(stores.get('sm-shell-v1') || new Map()).keys()].map((u) => new URL(u).pathname).sort(),
    async keep(files) { let p; on.message({ data: { type: 'sm-keep-app', files: files.map((f) => ORIGIN + f) }, waitUntil: (x) => { p = x; } }); await p; },
    async get(path, mode = 'navigate', method = 'GET') {
      let p = null;
      on.fetch({ request: { url: ORIGIN + path, mode, method }, respondWith: (x) => { p = x; } });
      return p && (await p).text();
    },
  };
}
const filesOf = (n) => [`/static/js/main.${n}.js`, `/static/css/main.${n}.css`, `/static/js/1.${n}.chunk.js`];

test('the worker pages open without a connection, with their scripts', async () => {
  const b = browser();
  await b.keep(filesOf('aaa'));
  b.site.up = false;
  assert.match(await b.get('/meine-arbeit/123'), /main\.aaa/);
  assert.match(await b.get('/'), /main\.aaa/);
  assert.equal(await b.get('/static/js/main.aaa.js', 'no-cors'), '/static/js/main.aaa.js');
});

test('with a connection the new version is shown at once', async () => {
  const b = browser();
  await b.keep(filesOf('aaa'));
  b.deploy('bbb');
  assert.match(await b.get('/meine-arbeit'), /main\.bbb/);
});

test('a new build replaces the kept one as a whole', async () => {
  const b = browser();
  await b.keep(filesOf('aaa'));
  b.deploy('bbb');
  await b.keep(filesOf('aaa'));                       // an old page still open
  assert.ok(b.kept().includes('/static/js/main.aaa.js'));
  await b.keep(filesOf('bbb'));
  assert.deepEqual(b.kept(), ['/index.html', ...filesOf('bbb')].sort());
});

test('a file that is missing keeps the old state complete', async () => {
  const b = browser();
  await b.keep(filesOf('aaa'));
  b.deploy('bbb');
  b.site.files.delete('/static/js/1.bbb.chunk.js');
  await b.keep(filesOf('bbb'));
  b.site.up = false;
  assert.match(await b.get('/meine-arbeit'), /main\.aaa/);
});

test('answers of the API, other pages and writes are left alone', async () => {
  const b = browser();
  for (const [path, mode, method] of [['/api/my-work', 'cors'], ['/quotes', 'navigate'], ['/meine-arbeit', 'navigate', 'POST']]) {
    // eslint-disable-next-line no-await-in-loop
    assert.equal(await b.get(path, mode, method), null, path);
  }
});

test('the files of the page; none on the development server', () => {
  const doc = (list) => ({ querySelectorAll: () => list.map((src) => ({ src })) });
  const perf = { getEntriesByType: () => [{ name: `${ORIGIN}/static/js/7.abc.chunk.js` }, { name: `${ORIGIN}/api/my-work` }] };
  assert.deepEqual(appFiles(doc([`${ORIGIN}/static/js/main.abc123.js`, 'https://other.example/x.js']), perf, ORIGIN),
    [`${ORIGIN}/static/js/main.abc123.js`, `${ORIGIN}/static/js/7.abc.chunk.js`]);
  assert.deepEqual(appFiles(doc([`${ORIGIN}/static/js/bundle.js`]), perf, ORIGIN), []);
});
