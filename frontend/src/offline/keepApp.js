/* Hands the service worker (public/sw.js) the files this page runs on, so an
   employee can open "Meine Arbeit" without a connection. Called again on
   every visit with a connection, which is how a new version gets there. */

/** The script and style files with their content in the name, from the page
 *  and from what it has loaded since. Without the hashed main file (the
 *  development server) nothing: those names never change. */
export function appFiles(doc, perf, origin) {
  const named = [
    ...[...doc.querySelectorAll('script[src], link[href]')].map((n) => n.src || n.href),
    ...perf.getEntriesByType('resource').map((e) => e.name),
  ];
  const files = [...new Set(named)].filter((u) => u.startsWith(`${origin}/static/`) && !u.endsWith('.map'));
  return files.some((u) => /\/static\/js\/main\.[0-9a-f]+\.js$/.test(u)) ? files : [];
}

/** `loadPages` fetches the pages that are loaded on demand. */
export async function keepApp(loadPages) {
  if (typeof navigator === 'undefined' || !('serviceWorker' in navigator)) return;
  try {
    await navigator.serviceWorker.register('/sw.js', { scope: '/' });
    const reg = await navigator.serviceWorker.ready;
    await loadPages();
    const files = appFiles(document, performance, window.location.origin);
    if (files.length) reg.active?.postMessage({ type: 'sm-keep-app', files });
    /* Asks the browser not to clear this phone's unsent entries when space
       runs low. It decides by itself; there is nothing to do on a no. */
    await navigator.storage?.persist?.();
  } catch { /* no service worker here: everything works, only not without a connection */ }
}
