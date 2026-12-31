/* Route-level code splitting (W3 performance): which pages are lazy, and
   the one-reload recovery after a deploy.
   Run: node --test src/utils/lazyPage.test.mjs  (from frontend/) */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  withChunkReload, createLazyPages, CHUNK_RELOAD_KEY,
} from './lazyPage.js';

const APP = readFileSync(new URL('../App.js', import.meta.url), 'utf8');

/* Static `import X from "./pages/..."` in App.js: only these two stay in the
   main bundle, the first screen signed out and the first screen signed in. */
const EAGER_PAGES = ['./pages/AuthPage', './pages/pro/ProHomePage'];

/* Heavy or rarely used pages that must never come back into the main
   bundle: owner area, admin, Prospector, catalogue tools, tax and
   accounting, PDF / chart heavy pages, and the public link pages. */
const MUST_BE_LAZY = [
  './pages/admin/AdminPage',
  './pages/prospector/ProspectorPage',
  './pages/owner/OwnerCatalogPage',
  './pages/owner/kampagnen/KampagnenPage',
  './pages/owner/kampagnen/KampagneAktePage',
  './pages/owner/kampagnen/VorlagenPage',
  './pages/owner/websites/WebsitesPage',
  './pages/owner/websites/WebsiteAktePage',
  './pages/pro/TaxToolkitPage',
  './pages/pro/EstimatePage',
  './pages/pro/ToolsPage',
  './pages/pro/MyInvoicesPage',
  './pages/pro/ProInvoiceEditorPage',
  './pages/pro/QuoteEditorPage',
  './pages/pro/PMProjectsPage',
  './pages/pro/PMProjectDetailPage',
  './pages/pro/ProDashboardPage',
  './pages/pro/ProSettingsPage',
  './pages/pro/AnfragenRechnerPage',
  './pages/pro/QuotesPage',
  './pages/pro/CustomersPage',
  './pages/pro/OverduePage',
  './pages/OnboardingPage',
  './pages/PMPublicStatusPage',
  './pages/SubContractorPage',
  './pages/AccountantSharePage',
  './pages/campaign/CampaignOpenPage',
  './pages/legal/TermsPage',
  './pages/legal/PrivacyPolicyPage',
  './pages/legal/DpaPage',
];

/* Never fetched in the background for a pro: the owner's screens and the
   pages a stranger opens from a link. */
const NOT_PRELOADED = [
  './pages/admin/AdminPage', './pages/prospector/ProspectorPage', './pages/owner/OwnerCatalogPage',
  './pages/owner/kampagnen/KampagnenPage', './pages/owner/websites/WebsitesPage',
  './pages/campaign/CampaignOpenPage', './pages/PMPublicStatusPage', './pages/SubContractorPage',
  './pages/AccountantSharePage',
];

const staticPageImports = [...APP.matchAll(/^import\s+\w+\s+from\s+"(\.\/pages\/[^"]+)";/gm)].map((m) => m[1]);
const lazyDecl = (path) => APP.match(new RegExp(
  `lazyPage\\(\\(\\) => import\\("${path.replace(/[./]/g, (c) => `\\${c}`)}"\\)(, \\{ preload: false \\})?\\)`));

test('only the sign-in page and Heute are imported statically', () => {
  assert.deepEqual(staticPageImports.sort(), [...EAGER_PAGES].sort());
});

test('every heavy or rarely used page is a lazy route', () => {
  for (const p of MUST_BE_LAZY) {
    assert.ok(lazyDecl(p), `${p} should be declared with lazyPage(() => import("${p}"))`);
  }
});

test('owner and public link pages are not preloaded for a pro', () => {
  for (const p of NOT_PRELOADED) {
    const m = lazyDecl(p);
    assert.ok(m && m[1], `${p} should carry { preload: false }`);
  }
  // The pro's own pages are preloaded (offline use after the dashboard loaded).
  for (const p of ['./pages/pro/PMProjectDetailPage', './pages/pro/EstimatePage', './pages/legal/ImprintPage']) {
    const m = lazyDecl(p);
    assert.ok(m && !m[1], `${p} should be preloaded`);
  }
});

test('every lazy page is used in a route, and the routes sit under one Suspense', () => {
  const names = [...APP.matchAll(/^const (\w+) = lazyPage\(/gm)].map((m) => m[1]);
  assert.ok(names.length >= MUST_BE_LAZY.length);
  for (const n of names) assert.ok(APP.includes(`<${n}`), `${n} is declared but never rendered`);
  assert.match(APP, /<Suspense fallback=\{<PageLoader \/>\}>/);
});

function fakeEnv({ online = true, storage = true, now = 1_000_000 } = {}) {
  const data = new Map();
  const env = {
    reloads: 0,
    t: now,
    storage: storage ? {
      getItem: (k) => (data.has(k) ? data.get(k) : null),
      setItem: (k, v) => data.set(k, String(v)),
      removeItem: (k) => data.delete(k),
    } : {
      getItem: () => { throw new Error('denied'); },
      setItem: () => { throw new Error('denied'); },
      removeItem: () => { throw new Error('denied'); },
    },
    online: () => online,
    reload: () => { env.reloads += 1; },
    now: () => env.t,
    data,
  };
  return env;
}

const chunkError = () => Object.assign(new Error('Loading chunk 42 failed.'), { name: 'ChunkLoadError' });
const settledWithin = (p, ms = 20) => Promise.race([
  p.then(() => 'resolved', () => 'rejected'),
  new Promise((r) => setTimeout(() => r('pending'), ms)),
]);

test('a chunk that fails after a deploy reloads the page once and never settles', async () => {
  const env = fakeEnv();
  const load = withChunkReload(() => Promise.reject(chunkError()), env);
  assert.equal(await settledWithin(load()), 'pending');
  assert.equal(env.reloads, 1);
  assert.equal(env.data.get(CHUNK_RELOAD_KEY), String(env.t));
});

test('a second failure right after the reload goes to the error boundary', async () => {
  const env = fakeEnv();
  env.data.set(CHUNK_RELOAD_KEY, String(env.t - 1000));
  const load = withChunkReload(() => Promise.reject(chunkError()), env);
  await assert.rejects(load(), /Loading chunk/);
  assert.equal(env.reloads, 0);
});

test('a hanging chunk that fails long after the reload does not reload again', async () => {
  // webpack gives up on a chunk after 120 s; the old 60 s window let every
  // such timeout reload the page once more.
  const env = fakeEnv();
  const load = withChunkReload(() => Promise.reject(chunkError()), env);
  assert.equal(await settledWithin(load()), 'pending');
  assert.equal(env.reloads, 1);
  for (const later of [61_000, 125_000, 3_600_000]) {
    env.t += later;
    await assert.rejects(withChunkReload(() => Promise.reject(chunkError()), env)(), /Loading chunk/);
  }
  assert.equal(env.reloads, 1);
  // The stamp the old code wrote ("1") also counts.
  const env2 = fakeEnv();
  env2.data.set(CHUNK_RELOAD_KEY, '1');
  await assert.rejects(withChunkReload(() => Promise.reject(chunkError()), env2)(), /Loading chunk/);
  assert.equal(env2.reloads, 0);
});

test('a later deploy may reload again once a chunk has loaded since', async () => {
  const env = fakeEnv();
  env.data.set(CHUNK_RELOAD_KEY, String(env.t));
  await withChunkReload(() => Promise.resolve({ default: 1 }), env)();
  assert.equal(env.data.has(CHUNK_RELOAD_KEY), false);
  const load = withChunkReload(() => Promise.reject(chunkError()), env);
  assert.equal(await settledWithin(load()), 'pending');
  assert.equal(env.reloads, 1);
});

test('a successful background preload also resets the guard', async () => {
  const env = fakeEnv();
  env.data.set(CHUNK_RELOAD_KEY, String(env.t));
  const { lazyPage, preloadAll } = createLazyPages((fn) => fn, env);
  lazyPage(() => Promise.resolve({ default: 1 }));
  preloadAll();
  await new Promise((r) => setTimeout(r, 5));
  assert.equal(env.data.has(CHUNK_RELOAD_KEY), false);
});

test('offline: no reload, the error boundary shows', async () => {
  const env = fakeEnv({ online: false });
  await assert.rejects(withChunkReload(() => Promise.reject(chunkError()), env)(), /Loading chunk/);
  assert.equal(env.reloads, 0);
});

test('without session storage there is no guard, so no reload', async () => {
  const env = fakeEnv({ storage: false });
  await assert.rejects(withChunkReload(() => Promise.reject(chunkError()), env)(), /Loading chunk/);
  assert.equal(env.reloads, 0);
});

test('a successful load clears the stamp and passes the module through', async () => {
  const env = fakeEnv();
  env.data.set(CHUNK_RELOAD_KEY, String(env.t));
  const mod = { default: () => null };
  assert.equal(await withChunkReload(() => Promise.resolve(mod), env)(), mod);
  assert.equal(env.data.has(CHUNK_RELOAD_KEY), false);
});

test('createLazyPages: lazy gets the guarded loader, preload skips opted-out pages', async () => {
  const env = fakeEnv();
  const given = [];
  const { lazyPage, preloadAll, preloadCount } = createLazyPages((fn) => { given.push(fn); return fn; }, env);
  let a = 0; let b = 0;
  lazyPage(() => { a += 1; return Promise.resolve({ default: 1 }); });
  lazyPage(() => { b += 1; return Promise.resolve({ default: 2 }); }, { preload: false });
  lazyPage(() => Promise.reject(chunkError()));
  assert.equal(given.length, 3);
  assert.equal(preloadCount(), 2);
  preloadAll();
  await new Promise((r) => setTimeout(r, 5));
  assert.equal(a, 1);
  assert.equal(b, 0);
  // A failed background preload is silent: no reload.
  assert.equal(env.reloads, 0);
  assert.deepEqual(await given[0](), { default: 1 });
});
