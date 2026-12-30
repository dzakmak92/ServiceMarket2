/* The interface languages held in memory, and the ones fetched on demand.

   `base` is what the main bundle carries (German and English: the default
   and the fallback every `t()` falls back to). `loaders` fetch the others,
   each from its own chunk (contexts/LangContext.js, and the build step in
   plugins/lang-split/loader.js). A language is fetched once; a failed fetch
   is forgotten, so the next attempt tries again.

   Plain JS so langStore.test.mjs can run it under node. */
export function createLangStore(base, loaders = {}) {
  const dicts = { ...base };
  const pending = {};
  return {
    has: (lang) => Boolean(dicts[lang]),
    get: (lang) => dicts[lang],
    canLoad: (lang) => Boolean(dicts[lang] || loaders[lang]),
    load(lang) {
      if (dicts[lang]) return Promise.resolve(dicts[lang]);
      if (!loaders[lang]) return Promise.resolve(null);
      if (!pending[lang]) {
        pending[lang] = Promise.resolve()
          .then(() => loaders[lang]())
          .then((mod) => {
            const all = (mod && mod.default) || mod || {};
            if (!all[lang]) throw new Error(`language ${lang} missing from its chunk`);
            dicts[lang] = all[lang];
            return dicts[lang];
          })
          .finally(() => { delete pending[lang]; });
      }
      return pending[lang];
    },
  };
}

/* Which language is on screen, and switching to one that may first have to
   be fetched (contexts/LangContext.js keeps React state in step through
   `show`).

   * A language that is held switches at once.
   * One that has to be fetched switches when it arrives, unless another
     choice came after it (the last choice wins).
   * A failed fetch keeps the language on screen and calls `failed`. Only
     when nothing is on screen yet (the first visit, in a language that is
     not in the main bundle) does it show `fallback`, the language `t()`
     falls back to anyway.
   * `save: true` (a choice from the menu) writes the device's choice to
     `storage` before the fetch, so a page reloaded by the chunk guard
     (utils/lazyPage.withChunkReload) comes back in the chosen language,
     and puts the earlier value back if the fetch fails.

   `choose` resolves to 'shown', 'superseded' or 'failed'. `show` is called
   every time a language is shown, even the one already on screen: React
   must re-render when a dictionary arrived for it. */
export function createLangSwitcher(store, {
  initial, fallback = 'en', show, failed = () => {}, storage = null, key = 'sm_lang',
}) {
  let shown = store.has(initial) ? initial : null;
  let wanted = initial;
  const put = (v) => {
    try {
      if (!storage) return;
      if (v == null) storage.removeItem(key); else storage.setItem(key, v);
    } catch { /* storage refused: the choice lasts for this visit */ }
  };
  const read = () => { try { return storage ? storage.getItem(key) : null; } catch { return null; } };
  const display = (l) => { shown = l; show(l); };
  return {
    shown: () => shown,
    wanted: () => wanted,
    choose(next, { save = false } = {}) {
      wanted = next;
      const before = save ? read() : null;
      if (save) put(next);
      if (store.has(next)) { display(next); return Promise.resolve('shown'); }
      return store.load(next).then((dict) => {
        if (!dict) throw new Error(`no loader for ${next}`);
        if (wanted !== next) return 'superseded';
        display(next);
        return 'shown';
      }).catch((err) => {
        if (wanted !== next) return 'superseded';
        // Back to what is on screen, and to what the device had chosen.
        if (save && read() === next) put(before);
        if (shown == null) display(fallback);
        wanted = shown;
        failed(next, err);
        return 'failed';
      });
    },
  };
}
