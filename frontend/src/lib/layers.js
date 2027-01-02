/**
 * The back button and everything that lies on top of a page.
 *
 * Each open sheet or window ("layer") puts one extra entry into the browser
 * history, marked `smLayer` and with the page's own address. Back then lands
 * on the page's entry: the layer closes and the router hears nothing. Closed
 * by its X, the layer takes its entry out again. Sheets that swap within one
 * click (one closes, the next opens) keep the entry: the two sides are
 * compared a tick later, not on every change.
 *
 * The router (react-router, BrowserRouter) writes to the same history, so
 * its calls pass through here:
 *   push    with a layer open: the marked entry becomes the new page, so
 *           going back from there does not stop at a dead entry.
 *   replace with a layer open: also applied to the page's entry below.
 *   go(-n)  the marked entries are counted in.
 *
 * `guards` are pages with unsaved changes (hooks/useUnsavedGuard.js). The
 * router version in use has no blocker outside a data router, so a back
 * press is undone when the person decides to stay.
 *
 * No React here: layers.test.mjs runs it with a small history of its own.
 */
export function createLayers(win) {
  const h = win.history;
  const nat = {
    push: h.pushState.bind(h), replace: h.replaceState.bind(h), go: h.go.bind(h),
  };
  const layers = [];
  const guards = new Set();
  let pending = null;            // a step back or forward made here, not by the person
  let carry = null;              // a replace to repeat on the page's entry
  let routeIdx = h.state?.idx ?? 0;
  let timer = 0;

  const depth = () => h.state?.smLayer || 0;
  const wanted = () => layers.filter((l) => !l.closing).length;

  const schedule = () => { win.clearTimeout(timer); timer = win.setTimeout(reconcile, 0); };

  function travel(n, opts = {}) {
    const mine = { n, ...opts };
    pending = mine;
    nat.go(n);
    // A step the browser never made must not block the next back press.
    win.setTimeout(() => { if (pending === mine) { pending = null; reconcile(); } }, 1000);
  }

  function applyCarry() {
    if (!carry || depth() > 0) return;
    nat.replace(carry.state, '', carry.url);
    carry = null;
  }

  function reconcile() {
    if (pending) return;
    applyCarry();
    const want = wanted();
    const have = depth();
    if (have > want) { travel(want - have); return; }
    for (let i = have + 1; i <= want; i += 1) nat.push({ ...h.state, smLayer: i }, '');
  }

  const mayClose = (l) => !l.ask || l.ask();

  /* Close down to `left` layers, the newest first, until one is refused. */
  function closeTo(left, force) {
    for (let open = layers.filter((l) => !l.closing); open.length > left; open = layers.filter((l) => !l.closing)) {
      const l = open[open.length - 1];
      if (!force && !mayClose(l)) break;
      l.closing = true;
      l.close();
      // A sheet that ignores the request (it is saving) is still on screen
      // and needs its entry back. Exit animations take up to 300 ms.
      win.setTimeout(() => { if (layers.includes(l)) { l.closing = false; schedule(); } }, 600);
    }
    schedule();
  }

  function mayLeave() {
    for (const g of [...guards]) {
      if (!guards.has(g)) continue;
      if (!g.ask()) return false;
    }
    guards.clear();
    syncUnload();
    return true;
  }

  function onPop(e) {
    const stop = () => e.stopImmediatePropagation();
    const idx = h.state?.idx ?? null;

    if (pending) {
      const p = pending;
      pending = null;
      if (p.then) { stop(); nat.go(p.then); return; }
      if (p.pass) { routeIdx = idx; schedule(); return; }
      stop();
      if (p.redo) { travel(-p.n); return; }
      if (p.until != null && idx != null && idx !== p.until) { travel(Math.sign(p.until - idx), { until: p.until }); return; }
      reconcile();
      return;
    }
    if (idx === null) return;            // not one of the app's entries

    if (idx === routeIdx) {
      stop();
      applyCarry();
      if (depth() < wanted()) closeTo(depth());
      else reconcile();
      return;
    }
    if (guards.size && !mayLeave()) {
      stop();
      travel(routeIdx - idx, { until: routeIdx });
      return;
    }
    carry = null;
    closeTo(0, true);
    // The left-over entry of a layer on another page: on to the page itself.
    if (depth() > 0) { stop(); win.clearTimeout(timer); travel(-depth(), { pass: true }); return; }
    routeIdx = idx;
  }

  h.pushState = (state, title, url) => {
    if (depth() > 0) {
      nat.replace(state, title, url);
      carry = null;
      if (pending) pending.redo = true;
    } else nat.push(state, title, url);
    routeIdx = state?.idx ?? routeIdx;
    schedule();
  };
  h.replaceState = (state, title, url) => {
    const d = depth();
    if (d > 0) {
      nat.replace({ ...state, smLayer: d }, title, url);
      carry = { state, url: win.location.href };
    } else nat.replace(state, title, url);
    routeIdx = state?.idx ?? routeIdx;
  };
  h.go = (n) => {
    if (!(n < 0)) { nat.go(n); return; }
    if (pending) { pending.then = n; return; }
    nat.go(n - depth());
  };
  h.back = () => h.go(-1);

  const unsaved = () => guards.size > 0 || layers.some((l) => l.isDirty?.());
  const onUnload = (e) => { if (unsaved()) { e.preventDefault(); e.returnValue = ''; } };
  let watching = false;
  /* Only while there is something to lose: a page with this listener is not
     kept in the back-forward cache by every browser. */
  function syncUnload() {
    const need = guards.size > 0 || layers.length > 0;
    if (need === watching) return;
    watching = need;
    win[need ? 'addEventListener' : 'removeEventListener']('beforeunload', onUnload);
  }

  win.addEventListener('popstate', onPop, true);
  if (depth() > 0) schedule();           // reloaded with a sheet open

  return {
    /** @returns the function that takes the layer away again */
    open(layer) {
      const l = { ...layer, closing: false };
      layers.push(l);
      syncUnload();
      schedule();
      return () => {
        const i = layers.indexOf(l);
        if (i >= 0) layers.splice(i, 1);
        syncUnload();
        schedule();
      };
    },
    isTop: (key) => layers.length > 0 && layers[layers.length - 1].key === key,
    guard(g) {
      guards.add(g);
      syncUnload();
      return () => { guards.delete(g); syncUnload(); };
    },
    mayLeave,
    /** Leave without a question: the app itself sends the person away. */
    release() {
      guards.clear();
      layers.forEach((l) => { l.isDirty = null; });
      syncUnload();
    },
  };
}

const layers = typeof window !== 'undefined' && window.history ? createLayers(window) : null;
export default layers;
