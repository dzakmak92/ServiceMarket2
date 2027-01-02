import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createLayers } from './layers.js';

/* A browser history in miniature: moving is asynchronous and fires popstate
   on the capture listeners first, like the real one. `router` stands for
   react-router's part: it counts `idx` and hears only what gets through. */
function world(reloaded) {
  const entries = reloaded || [{ state: null, url: '/a' }];
  let at = entries.length - 1;
  const cap = [];
  const win = {
    setTimeout, clearTimeout,
    location: { get href() { return entries[at].url; } },
    addEventListener: (type, fn, c) => { if (type === 'popstate' && c) cap.push(fn); },
    removeEventListener: () => {},
    history: {
      get state() { return entries[at].state; },
      pushState(state, _t, url) { entries.splice(at + 1); entries.push({ state, url: url || entries[at].url }); at += 1; },
      replaceState(state, _t, url) { entries[at] = { state, url: url || entries[at].url }; },
      go(n) {
        setTimeout(() => {
          if (!entries[at + n]) return;
          at += n;
          let stopped = false;
          const e = { stopImmediatePropagation: () => { stopped = true; } };
          cap.forEach((f) => f(e));
          if (!stopped) router.seen.push(entries[at].url);
        }, 2);
      },
    },
  };
  const press = win.history.go.bind(win.history);      // the person's own button
  const layers = createLayers(win);
  const idx = () => win.history.state?.idx ?? 0;
  const router = {
    seen: [],
    push: (url) => win.history.pushState({ idx: idx() + 1 }, '', url),
    replace: (url) => win.history.replaceState({ idx: idx() }, '', url),
  };
  if (!reloaded) { win.history.replaceState({ idx: 0 }, ''); router.push('/b'); }
  const list = () => entries.map((x) => x.url + (x.state?.smLayer ? '*' : ''));
  /* A sheet as the hook runs it: closing takes the layer away. */
  const sheet = (opts = {}) => {
    const s = { open: true };
    const remove = layers.open({ key: s, ...opts, close: () => { if (opts.stuck) return; s.hide(); } });
    s.hide = () => { s.open = false; remove(); };
    return s;
  };
  const rest = (ms = 30) => new Promise((r) => { setTimeout(r, ms); });
  return { win, layers, router, press, sheet, list, rest, url: () => entries[at].url, where: () => at };
}

test('back closes the sheet, the page stays, the next back leaves', async () => {
  const w = world(); const s = w.sheet(); await w.rest();
  assert.deepEqual(w.list(), ['/a', '/b', '/b*']);
  w.press(-1); await w.rest();
  assert.equal(s.open, false); assert.equal(w.url(), '/b'); assert.deepEqual(w.router.seen, []);
  w.press(-1); await w.rest();
  assert.deepEqual(w.router.seen, ['/a']);
});

test('closed by X: one back leaves the page', async () => {
  const w = world(); const s = w.sheet(); await w.rest();
  s.hide(); await w.rest();
  assert.equal(w.where(), 1);
  w.press(-1); await w.rest();
  assert.deepEqual(w.router.seen, ['/a']);
});

test('nested: one layer per back', async () => {
  const w = world(); const a = w.sheet(); await w.rest(); const b = w.sheet(); await w.rest();
  w.press(-1); await w.rest();
  assert.deepEqual([a.open, b.open], [true, false]);
  w.press(-1); await w.rest();
  assert.deepEqual([a.open, w.url(), w.router.seen.length], [false, '/b', 0]);
});

test('one sheet swaps for the next without touching the history', async () => {
  const w = world(); const a = w.sheet(); await w.rest();
  a.hide(); const b = w.sheet(); await w.rest();
  assert.deepEqual(w.list(), ['/a', '/b', '/b*']);
  w.press(-1); await w.rest(); assert.equal(b.open, false);
});

test('closing that leads to another page leaves no dead entry', async () => {
  const w = world(); const s = w.sheet(); await w.rest();
  w.router.push('/c'); s.hide(); await w.rest();
  assert.deepEqual(w.list(), ['/a', '/b', '/c']);
  w.press(-1); await w.rest(); assert.deepEqual(w.router.seen, ['/b']);
});

test('navigation while the sheet is taking its entry out', async () => {
  const w = world(); const s = w.sheet(); await w.rest();
  s.hide(); await w.rest(1); w.router.push('/c'); await w.rest();
  assert.equal(w.url(), '/c'); assert.deepEqual(w.router.seen, []);
  w.press(-1); await w.rest(); assert.deepEqual(w.router.seen, ['/b']);
});

test('navigation out of two nested sheets: back goes straight to the page', async () => {
  const w = world(); const a = w.sheet(); await w.rest(); const b = w.sheet(); await w.rest();
  w.router.push('/c'); b.hide(); a.hide(); await w.rest();
  w.press(-1); await w.rest(60);
  assert.equal(w.where(), 1); assert.deepEqual(w.router.seen, ['/b']);
});

test('the address changed by replace while open stays after closing', async () => {
  const w = world(); const s = w.sheet(); await w.rest();
  w.router.replace('/b?tab=2'); s.hide(); await w.rest();
  assert.equal(w.url(), '/b?tab=2'); assert.equal(w.where(), 1);
});

test('navigate(-1) from inside a sheet leaves the page', async () => {
  const w = world(); const s = w.sheet(); await w.rest();
  w.win.history.go(-1); await w.rest();
  assert.equal(s.open, false); assert.deepEqual(w.router.seen, ['/a']);
});

test('a refused close keeps the sheet and asks again next time', async () => {
  const w = world(); let yes = false; let asked = 0;
  const s = w.sheet({ ask: () => { asked += 1; return yes; } }); await w.rest();
  w.press(-1); await w.rest();
  assert.equal(s.open, true); assert.deepEqual(w.list(), ['/a', '/b', '/b*']);
  yes = true; w.press(-1); await w.rest();
  assert.deepEqual([s.open, asked, w.url()], [false, 2, '/b']);
});

test('a sheet that ignores back gets its entry again', async () => {
  const w = world(); w.sheet({ stuck: true }); await w.rest();
  w.press(-1); await w.rest(700);
  assert.deepEqual(w.list(), ['/a', '/b', '/b*']);
});

test('unsaved page: back asks; staying undoes it, leaving goes on', async () => {
  const w = world(); let yes = false;
  w.layers.guard({ ask: () => yes });
  w.press(-1); await w.rest();
  assert.equal(w.url(), '/b'); assert.deepEqual(w.router.seen, []);
  yes = true; w.press(-1); await w.rest();
  assert.deepEqual(w.router.seen, ['/a']);
});

test('reloaded with a sheet open: the extra entry goes', async () => {
  const w = world([{ state: { idx: 0 }, url: '/a' }, { state: { idx: 1 }, url: '/b' },
    { state: { idx: 1, smLayer: 1 }, url: '/b' }]);
  await w.rest();
  assert.equal(w.where(), 1);
});
