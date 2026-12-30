/* Route-level code splitting: one place for how a page is loaded on demand.

   `createLazyPages(lazy, env)` returns `lazyPage(load, { preload })`, which
   wraps React.lazy, and `preloadAll()`, which fetches every page marked for
   preloading in the background (App.js calls it once a pro is signed in, so
   the job screen and its offline diary still open in a cellar after the
   dashboard loaded).

   After a deploy, a tab still holding the old index asks for chunk names
   that no longer exist. The first such failure reloads the page once, which
   picks up the new build, instead of showing the error screen. A
   session-storage stamp stops a reload loop: a second failure within
   RELOAD_WINDOW_MS goes to the error boundary. Offline a reload would only
   swap the app for the browser's error page, so a failed chunk is then left
   to the error boundary too. Without session storage (private mode in some
   browsers) there is no guard, so there is no reload either.

   Plain JS with its environment passed in, so lazyPage.test.mjs can run it
   under node. */

export const CHUNK_RELOAD_KEY = 'sm_chunk_reload';
export const RELOAD_WINDOW_MS = 60 * 1000;

function browserEnv() {
  return {
    storage: typeof window !== 'undefined' ? window.sessionStorage : null,
    online: () => (typeof navigator === 'undefined' ? true : navigator.onLine !== false),
    reload: () => window.location.reload(),
    now: () => Date.now(),
  };
}

/* `load` wrapped so that a failure reloads the page once (see above). The
   returned promise never settles when a reload is under way, so React keeps
   the fallback on screen until the page goes. */
export function withChunkReload(load, env = browserEnv()) {
  return () => load().then((mod) => {
    try { env.storage && env.storage.removeItem(CHUNK_RELOAD_KEY); } catch { /* private mode */ }
    return mod;
  }, (err) => {
    let mayReload = false;
    try {
      if (env.storage) {
        const last = Number(env.storage.getItem(CHUNK_RELOAD_KEY) || 0);
        const now = env.now();
        // No stamp, an old one, or a clock that went backwards.
        mayReload = !last || now - last >= RELOAD_WINDOW_MS || now < last;
        if (mayReload) env.storage.setItem(CHUNK_RELOAD_KEY, String(now));
      }
    } catch { mayReload = false; /* storage refused: no guard, so no reload */ }
    if (mayReload && env.online()) {
      env.reload();
      return new Promise(() => {});
    }
    throw err;
  });
}

export function createLazyPages(lazy, env) {
  const preload = [];
  const lazyPage = (load, opts = {}) => {
    const guarded = withChunkReload(load, env);
    if (opts.preload !== false) preload.push(load);
    return lazy(guarded);
  };
  /* Background fetch only: a failure here is silent, the route itself
     decides what to do when it is opened. */
  const preloadAll = () => preload.forEach((load) => { load().catch(() => {}); });
  return { lazyPage, preloadAll, preloadCount: () => preload.length };
}
